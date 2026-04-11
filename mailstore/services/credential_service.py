"""Encrypted credential vault with optional master password.

Dual mode:
  - Plaintext: credentials.json (no encryption, always unlocked)
  - Encrypted: credentials.enc (Argon2id + XChaCha20-Poly1305)

File format for credentials.enc (binary):
  offset  size  field
  0       8     magic "MSLCRED1"
  8       16    salt for Argon2id
  24      4     argon_m_kib (uint32 LE)
  28      4     argon_t (uint32 LE)
  32      4     argon_p (uint32 LE)
  36      24    nonce for XChaCha20-Poly1305
  60      ...   ciphertext (JSON encoded credentials, AEAD tag appended)

Plaintext JSON (credentials.json):
  {
    "version": 1,
    "credentials": [
      {"account_id": <int>, "username": <str>, "password": <str>},
      ...
    ]
  }
"""

from __future__ import annotations

import contextlib
import json
import os
import secrets
import struct
from pathlib import Path

from argon2.low_level import Type, hash_secret_raw
from nacl.bindings import (
    crypto_aead_xchacha20poly1305_ietf_decrypt,
    crypto_aead_xchacha20poly1305_ietf_encrypt,
)

MAGIC = b"MSLCRED1"
HEADER_LEN = 60
ARGON_M_KIB = 64 * 1024  # 64 MiB
ARGON_T = 3
ARGON_P = 4
KEY_LEN = 32


class InvalidMasterPassword(Exception):  # noqa: N818
    pass


class CredentialService:
    def __init__(self, data_dir: Path) -> None:
        self._data_dir = Path(data_dir)
        self._enc_path = self._data_dir / "credentials.enc"
        self._json_path = self._data_dir / "credentials.json"
        self._key: bytes | None = None
        self._creds: dict[int, dict[str, str]] = {}
        self._encrypted = self._enc_path.is_file()
        # Auto-load plaintext credentials if available
        if not self._encrypted and self._json_path.is_file():
            self._load_json()

    # ----- state -----

    @property
    def is_encrypted(self) -> bool:
        return self._encrypted

    def exists(self) -> bool:
        return self._enc_path.is_file() or self._json_path.is_file()

    def is_unlocked(self) -> bool:
        if self._encrypted:
            return self._key is not None
        return True

    def lock(self) -> None:
        self._key = None
        self._creds.clear()

    def load(self) -> None:
        """Load plaintext credentials from disk. No-op if encrypted or no file."""
        if not self._encrypted and self._json_path.is_file():
            self._load_json()

    # ----- public ops: credentials -----

    def get_password(self, account_id: int) -> str:
        if not self.is_unlocked():
            raise InvalidMasterPassword("vault is locked")
        if account_id not in self._creds:
            raise KeyError(f"no credentials for account {account_id}")
        return self._creds[account_id]["password"]

    def set_password(self, account_id: int, username: str, password: str) -> None:
        if not self.is_unlocked():
            raise InvalidMasterPassword("vault is locked")
        self._creds[account_id] = {"username": username, "password": password}
        self._save()

    def remove_password(self, account_id: int) -> None:
        if not self.is_unlocked():
            raise InvalidMasterPassword("vault is locked")
        self._creds.pop(account_id, None)
        self._save()

    # ----- public ops: master password -----

    def unlock(self, password: str) -> bool:
        if not self._enc_path.is_file():
            return False
        try:
            with open(self._enc_path, "rb") as fp:
                header = fp.read(HEADER_LEN)
                ciphertext = fp.read()
            if header[:8] != MAGIC:
                return False
            salt = header[8:24]
            argon_m, argon_t, argon_p = struct.unpack("<III", header[24:36])
            nonce = header[36:60]
            key = self._derive(password, salt, m=argon_m, t=argon_t, p=argon_p)
            plaintext = crypto_aead_xchacha20poly1305_ietf_decrypt(
                ciphertext, None, nonce, key
            )
        except Exception:
            return False
        try:
            payload = json.loads(plaintext.decode("utf-8"))
        except Exception:
            return False
        self._key = key
        self._creds = {
            int(c["account_id"]): {
                "username": c["username"],
                "password": c["password"],
            }
            for c in payload.get("credentials", [])
        }
        self._encrypted = True
        return True

    def set_master_password(self, password: str) -> None:
        """Enable encryption. Migrates existing plaintext creds to encrypted vault."""
        if self._enc_path.is_file():
            raise RuntimeError("encrypted vault already exists; use change_master_password")
        salt = secrets.token_bytes(16)
        key = self._derive(password, salt)
        self._key = key
        self._encrypted = True
        self._save_enc(salt=salt)
        # Remove plaintext file if it exists
        with contextlib.suppress(FileNotFoundError):
            self._json_path.unlink()

    def remove_master_password(self, password: str) -> None:
        """Disable encryption. Decrypts vault to plaintext JSON."""
        if not self._encrypted:
            return
        if not self.is_unlocked():
            if not self.unlock(password):
                raise InvalidMasterPassword("password is wrong")
        else:
            # Verify password is correct by trying to unlock a fresh instance
            test = CredentialService.__new__(CredentialService)
            test._data_dir = self._data_dir
            test._enc_path = self._enc_path
            test._json_path = self._json_path
            test._key = None
            test._creds = {}
            test._encrypted = True
            if not test.unlock(password):
                raise InvalidMasterPassword("password is wrong")
        self._key = None
        self._encrypted = False
        self._save_json()
        with contextlib.suppress(FileNotFoundError):
            self._enc_path.unlink()

    def change_master_password(self, old: str, new: str) -> None:
        if not self.unlock(old):
            raise InvalidMasterPassword("old password is wrong")
        salt = secrets.token_bytes(16)
        self._key = self._derive(new, salt)
        self._save_enc(salt=salt)

    # ----- internals -----

    @staticmethod
    def _derive(
        password: str,
        salt: bytes,
        *,
        m: int = ARGON_M_KIB,
        t: int = ARGON_T,
        p: int = ARGON_P,
    ) -> bytes:
        return hash_secret_raw(
            password.encode("utf-8"),
            salt,
            time_cost=t,
            memory_cost=m,
            parallelism=p,
            hash_len=KEY_LEN,
            type=Type.ID,
        )

    def _payload_dict(self) -> dict:
        return {
            "version": 1,
            "credentials": [
                {"account_id": aid, **info}
                for aid, info in sorted(self._creds.items())
            ],
        }

    def _save(self) -> None:
        if self._encrypted:
            self._save_enc()
        else:
            self._save_json()

    def _save_json(self) -> None:
        tmp = self._json_path.with_suffix(".json.tmp")
        with open(tmp, "w") as fp:
            json.dump(self._payload_dict(), fp, indent=2)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp, self._json_path)
        with contextlib.suppress(FileNotFoundError):
            tmp.unlink()

    def _save_enc(self, *, salt: bytes | None = None) -> None:
        assert self._key is not None
        if salt is None:
            with open(self._enc_path, "rb") as fp:
                header = fp.read(HEADER_LEN)
            salt = header[8:24]
        nonce = secrets.token_bytes(24)
        payload = json.dumps(self._payload_dict()).encode("utf-8")
        ciphertext = crypto_aead_xchacha20poly1305_ietf_encrypt(
            payload, None, nonce, self._key
        )
        header = (
            MAGIC
            + salt
            + struct.pack("<III", ARGON_M_KIB, ARGON_T, ARGON_P)
            + nonce
        )
        tmp = self._enc_path.with_suffix(".enc.tmp")
        with open(tmp, "wb") as fp:
            fp.write(header)
            fp.write(ciphertext)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp, self._enc_path)
        with contextlib.suppress(FileNotFoundError):
            tmp.unlink()

    def _load_json(self) -> None:
        try:
            data = json.loads(self._json_path.read_text())
            self._creds = {
                int(c["account_id"]): {
                    "username": c["username"],
                    "password": c["password"],
                }
                for c in data.get("credentials", [])
            }
        except Exception:
            self._creds = {}
