"""Tests for CredentialService — plaintext and encrypted modes."""

from __future__ import annotations

import json

import pytest

from mailstore.services.credential_service import (
    CredentialService,
    InvalidMasterPassword,
)

# ── Plaintext mode ──────────────────────────────────────────────


def test_plaintext_new_service_is_unlocked(tmp_path):
    """A fresh service with no files is in plaintext mode and unlocked."""
    svc = CredentialService(tmp_path)
    assert not svc.is_encrypted
    assert svc.is_unlocked()


def test_plaintext_exists_false_when_no_files(tmp_path):
    svc = CredentialService(tmp_path)
    assert not svc.exists()


def test_plaintext_set_get_password(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_password(1, "user@tiscali.it", "secret123")
    assert svc.get_password(1) == "secret123"
    assert svc.exists()


def test_plaintext_persists_across_instances(tmp_path):
    svc1 = CredentialService(tmp_path)
    svc1.set_password(1, "u", "p1")
    svc2 = CredentialService(tmp_path)
    assert svc2.get_password(1) == "p1"


def test_plaintext_load_after_file_appears(tmp_path):
    """load() picks up a file that was created after the service was instantiated."""
    svc = CredentialService(tmp_path)
    assert not svc.exists()
    # Another process writes the file after svc was created
    (tmp_path / "credentials.json").write_text(
        json.dumps({"version": 1, "credentials": [{"account_id": 1, "username": "u", "password": "late"}]})
    )
    svc.load()
    assert svc.get_password(1) == "late"


def test_plaintext_remove_password(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_password(1, "u", "p")
    svc.remove_password(1)
    with pytest.raises(KeyError):
        svc.get_password(1)


def test_plaintext_json_format(tmp_path):
    """The plaintext file is valid JSON with the expected schema."""
    svc = CredentialService(tmp_path)
    svc.set_password(1, "u@x.it", "pw")
    data = json.loads((tmp_path / "credentials.json").read_text())
    assert data["version"] == 1
    assert len(data["credentials"]) == 1
    assert data["credentials"][0]["account_id"] == 1


# ── Encrypted mode (existing behaviour) ────────────────────────


def test_encrypted_set_master_creates_enc(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_master_password("hunter2hunter2")
    assert svc.is_encrypted
    assert svc.exists()
    assert svc.is_unlocked()
    assert (tmp_path / "credentials.enc").is_file()


def test_encrypted_unlock_correct(tmp_path):
    svc1 = CredentialService(tmp_path)
    svc1.set_master_password("hunter2hunter2")
    svc1.lock()
    svc2 = CredentialService(tmp_path)
    assert svc2.unlock("hunter2hunter2") is True
    assert svc2.is_unlocked()


def test_encrypted_unlock_wrong(tmp_path):
    svc1 = CredentialService(tmp_path)
    svc1.set_master_password("hunter2hunter2")
    svc1.lock()
    svc2 = CredentialService(tmp_path)
    assert svc2.unlock("wrong-password") is False


def test_encrypted_get_password_when_locked_raises(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_master_password("pw12345678")
    svc.lock()
    svc2 = CredentialService(tmp_path)
    with pytest.raises(InvalidMasterPassword):
        svc2.get_password(1)


def test_encrypted_set_get_roundtrip(tmp_path):
    svc1 = CredentialService(tmp_path)
    svc1.set_master_password("masterpw_xyz")
    svc1.set_password(1, "me@tiscali.it", "secret123")
    svc1.lock()
    svc2 = CredentialService(tmp_path)
    assert svc2.unlock("masterpw_xyz")
    assert svc2.get_password(1) == "secret123"


def test_encrypted_change_master_password(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_master_password("oldoldold")
    svc.set_password(1, "u", "secret-1")
    svc.change_master_password("oldoldold", "newnewnew")
    svc.lock()
    svc2 = CredentialService(tmp_path)
    assert svc2.unlock("newnewnew")
    assert svc2.get_password(1) == "secret-1"
    svc2.lock()
    svc3 = CredentialService(tmp_path)
    assert svc3.unlock("oldoldold") is False


def test_encrypted_change_master_wrong_old_raises(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_master_password("realreal")
    with pytest.raises(InvalidMasterPassword):
        svc.change_master_password("wrong123", "new12345")


def test_encrypted_remove_password(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_master_password("pw12345678")
    svc.set_password(1, "u", "p")
    svc.remove_password(1)
    with pytest.raises(KeyError):
        svc.get_password(1)


# ── Migration: plaintext → encrypted ───────────────────────────


def test_migrate_plaintext_to_encrypted(tmp_path):
    """set_master_password migrates existing plaintext creds to encrypted."""
    svc = CredentialService(tmp_path)
    svc.set_password(1, "u@x.it", "pw1")
    svc.set_master_password("newmaster1")
    assert svc.is_encrypted
    assert not (tmp_path / "credentials.json").exists()
    assert (tmp_path / "credentials.enc").is_file()
    assert svc.get_password(1) == "pw1"


# ── Migration: encrypted → plaintext ───────────────────────────


def test_migrate_encrypted_to_plaintext(tmp_path):
    """remove_master_password decrypts vault back to plaintext JSON."""
    svc = CredentialService(tmp_path)
    svc.set_master_password("master123")
    svc.set_password(1, "u@x.it", "pw1")
    svc.remove_master_password("master123")
    assert not svc.is_encrypted
    assert not (tmp_path / "credentials.enc").exists()
    assert (tmp_path / "credentials.json").is_file()
    assert svc.get_password(1) == "pw1"


def test_remove_master_password_wrong_raises(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_master_password("realreal")
    with pytest.raises(InvalidMasterPassword):
        svc.remove_master_password("wrong123")


# ── Priority: encrypted wins if both files exist ────────────────


def test_encrypted_takes_priority(tmp_path):
    """If both files exist, encrypted mode takes priority."""
    svc = CredentialService(tmp_path)
    svc.set_password(1, "u", "plain_pw")
    # Now also create an encrypted vault
    svc2 = CredentialService(tmp_path)
    svc2.set_master_password("enc12345")
    svc2.set_password(2, "u2", "enc_pw")
    # Plaintext file may still be around
    (tmp_path / "credentials.json").write_text('{"version":1,"credentials":[]}')
    svc3 = CredentialService(tmp_path)
    assert svc3.is_encrypted
