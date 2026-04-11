from mailstore.imap.canonicalize import canonicalize_eml, content_hash

SAMPLE = (
    b"Received: from foo by bar; Mon, 1 Apr 2024 10:00:00 +0000\r\n"
    b"From: alice@example.com\r\n"
    b"To: bob@example.com\r\n"
    b"Subject: hello\r\n"
    b"Message-ID: <abc@example.com>\r\n"
    b"Date: Mon, 1 Apr 2024 09:59:00 +0000\r\n"
    b"\r\n"
    b"body\r\n"
)


def test_canonicalize_strips_received_header():
    out = canonicalize_eml(SAMPLE)
    assert b"Received:" not in out


def test_canonicalize_normalises_line_endings():
    out = canonicalize_eml(SAMPLE.replace(b"\r\n", b"\n"))
    assert b"\r\n" in out  # output uses CRLF


def test_canonicalize_is_idempotent():
    once = canonicalize_eml(SAMPLE)
    twice = canonicalize_eml(once)
    assert once == twice


def test_two_copies_with_different_received_headers_have_same_hash():
    a = (
        b"Received: from server1; Mon, 1 Apr 2024 10:00:00 +0000\r\n"
        b"From: alice@example.com\r\n"
        b"Subject: hi\r\n"
        b"\r\n"
        b"hello\r\n"
    )
    b = (
        b"Received: from server2; Tue, 2 Apr 2024 10:00:00 +0000\r\n"
        b"From: alice@example.com\r\n"
        b"Subject: hi\r\n"
        b"\r\n"
        b"hello\r\n"
    )
    assert content_hash(a) == content_hash(b)


def test_content_hash_is_64_hex_chars():
    h = content_hash(SAMPLE)
    assert len(h) == 64
    assert all(c in "0123456789abcdef" for c in h)
