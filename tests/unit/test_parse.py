from mailstore.imap.parse import parse_message

SAMPLE = (
    b"From: Mario Rossi <mario@example.com>\r\n"
    b"To: tu@tiscali.it\r\n"
    b"Cc: c1@example.com, c2@example.com\r\n"
    b"Subject: Riunione di lunedi\r\n"
    b"Date: Mon, 1 Apr 2024 09:30:00 +0000\r\n"
    b"Message-ID: <abc@example.com>\r\n"
    b"Content-Type: text/plain; charset=utf-8\r\n"
    b"\r\n"
    b"Ciao, ci vediamo lunedi alle 10.\r\n"
)


def test_parse_basic_fields():
    msg = parse_message(SAMPLE)
    assert msg.subject == "Riunione di lunedi"
    assert msg.from_addr == "Mario Rossi <mario@example.com>"
    assert msg.to_addrs == ["tu@tiscali.it"]
    assert msg.cc_addrs == ["c1@example.com", "c2@example.com"]
    assert msg.message_id == "<abc@example.com>"
    assert msg.date_sent is not None
    assert msg.body_text.strip() == "Ciao, ci vediamo lunedi alle 10."
    assert msg.has_attachments is False
    assert msg.attachments == []


def test_parse_multipart_with_attachment():
    multipart = (
        b"From: a@b\r\n"
        b"Subject: with attach\r\n"
        b'Content-Type: multipart/mixed; boundary="bnd"\r\n'
        b"\r\n"
        b"--bnd\r\n"
        b"Content-Type: text/plain\r\n"
        b"\r\n"
        b"hello body\r\n"
        b"--bnd\r\n"
        b"Content-Type: application/pdf; name=report.pdf\r\n"
        b'Content-Disposition: attachment; filename="report.pdf"\r\n'
        b"Content-Transfer-Encoding: base64\r\n"
        b"\r\n"
        b"JVBERi0xLjQK\r\n"
        b"--bnd--\r\n"
    )
    msg = parse_message(multipart)
    assert msg.has_attachments is True
    assert len(msg.attachments) == 1
    assert msg.attachments[0].filename == "report.pdf"
    assert msg.attachments[0].content_type == "application/pdf"
    assert "hello body" in msg.body_text
