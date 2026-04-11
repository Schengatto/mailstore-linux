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


def test_examine_returns_uid_state(folders):
    fake = FakeImap(folders)
    client = ImapClient.from_existing(fake)
    client.login("u", "p")
    state = client.examine_folder("INBOX")
    assert state.uidvalidity == 42
    assert state.uidnext == 3
    assert state.exists == 2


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
