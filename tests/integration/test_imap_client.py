import pytest

from mailstore.imap.client import ImapClient
from tests.fakes.fake_imap import FakeFolder, FakeImap, FakeMessage


@pytest.fixture
def folders():
    return {
        "INBOX": FakeFolder(
            "INBOX",
            uidvalidity=42,
            messages=[
                FakeMessage(uid=1, raw=b"From: a\r\nSubject: one\r\n\r\nbody1\r\n"),
                FakeMessage(uid=2, raw=b"From: b\r\nSubject: two\r\n\r\nbody2\r\n"),
            ],
        ),
        "Sent": FakeFolder(
            "Sent",
            uidvalidity=7,
            messages=[
                FakeMessage(uid=10, raw=b"From: c\r\nSubject: sent\r\n\r\nbody3\r\n"),
            ],
        ),
    }


def test_login_logout(folders):
    fake = FakeImap(folders)
    client = ImapClient.from_existing(fake)
    client.login("user", "pass")
    assert fake.logged_in is True
    client.logout()
    assert fake.logged_in is False


def test_login_wrong_password_raises(folders):
    fake = FakeImap(folders)
    client = ImapClient.from_existing(fake)
    with pytest.raises(RuntimeError):
        client.login("user", "wrong")


def test_list_folders(folders):
    fake = FakeImap(folders)
    client = ImapClient.from_existing(fake)
    client.login("u", "p")
    discovered = client.list_folders()
    names = [f.path for f in discovered]
    assert set(names) == {"INBOX", "Sent"}


def test_list_folders_handles_unquoted_atom_names():
    # Some IMAP servers (notably Courier-IMAP) return simple ASCII mailbox
    # names as unquoted atoms: '(\HasNoChildren) "." INBOX'. The parser must
    # accept both quoted and atom forms.
    fake = FakeImap(
        {
            "INBOX": FakeFolder("INBOX", delimiter=".", quote_name=False),
            "INBOX.Sent": FakeFolder("INBOX.Sent", delimiter=".", quote_name=True),
        }
    )
    client = ImapClient.from_existing(fake)
    client.login("u", "p")
    discovered = client.list_folders()
    names = {f.path for f in discovered}
    assert "INBOX" in names
    assert "INBOX/Sent" in names


def test_examine_returns_uid_state(folders):
    fake = FakeImap(folders)
    client = ImapClient.from_existing(fake)
    client.login("u", "p")
    state = client.examine_folder("INBOX")
    assert state.uidvalidity == 42
    assert state.uidnext == 3
    assert state.exists == 2


def test_client_only_calls_methods_that_exist_on_real_imaplib():
    # Regression guard: for months examine_folder() called
    # `self._imap.examine(mailbox)`, which does not exist on imaplib.IMAP4
    # (the real API is `select(mailbox, readonly=True)`). Unit tests passed
    # only because FakeImap provided its own .examine(). We drive the client
    # against a mock speced to imaplib.IMAP4 so any method that does not
    # exist on the real class blows up loudly.
    import imaplib
    from unittest.mock import create_autospec

    mock = create_autospec(imaplib.IMAP4, instance=True)
    mock.login.return_value = ("OK", [b"logged in"])
    mock.list.return_value = ("OK", [b'(\\HasNoChildren) "/" "INBOX"'])
    mock.select.return_value = ("OK", [b"3"])
    mock.response.side_effect = lambda code: {
        "UIDVALIDITY": ("OK", [b"11"]),
        "UIDNEXT": ("OK", [b"4"]),
    }[code]

    client = ImapClient.from_existing(mock)
    client.login("u", "p")
    folders = client.list_folders()
    assert [f.path for f in folders] == ["INBOX"]
    state = client.examine_folder("INBOX")
    assert state.exists == 3
    assert state.uidvalidity == 11
    assert state.uidnext == 4
    # Verify it used the canonical read-only SELECT, not a non-existent
    # .examine() method.
    mock.select.assert_called_once_with("INBOX", readonly=True)


def test_search_uids_returns_all(folders):
    fake = FakeImap(folders)
    client = ImapClient.from_existing(fake)
    client.login("u", "p")
    client.examine_folder("INBOX")
    uids = list(client.search_uids_chunked(low=1, high=None, chunk_size=5000))
    assert sorted(uids) == [1, 2]


def test_search_uids_paginates():
    msgs = [FakeMessage(uid=i, raw=b"x") for i in range(1, 21)]
    fake = FakeImap({"INBOX": FakeFolder("INBOX", messages=msgs)})
    client = ImapClient.from_existing(fake)
    client.login("u", "p")
    client.examine_folder("INBOX")
    uids = list(client.search_uids_chunked(low=1, high=None, chunk_size=7))
    assert sorted(uids) == list(range(1, 21))


def test_fetch_message_returns_raw_bytes(folders):
    fake = FakeImap(folders)
    client = ImapClient.from_existing(fake)
    client.login("u", "p")
    client.examine_folder("INBOX")
    msg = client.fetch_message(uid=1)
    assert msg.uid == 1
    assert b"Subject: one" in msg.raw
    assert isinstance(msg.flags, list)


@pytest.mark.skipif(
    "MAILSTORE_NETWORK_TEST_HOST" not in __import__("os").environ,
    reason="set MAILSTORE_NETWORK_TEST_HOST/PORT/USER/PASS to run",
)
def test_real_imap_smoke():
    import os

    client = ImapClient.connect(
        host=os.environ["MAILSTORE_NETWORK_TEST_HOST"],
        port=int(os.environ.get("MAILSTORE_NETWORK_TEST_PORT", "993")),
        use_ssl=True,
    )
    client.login(
        os.environ["MAILSTORE_NETWORK_TEST_USER"],
        os.environ["MAILSTORE_NETWORK_TEST_PASS"],
    )
    folders = client.list_folders()
    assert any(f.path == "INBOX" for f in folders)
    state = client.examine_folder("INBOX")
    assert state.uidvalidity > 0
    client.logout()
