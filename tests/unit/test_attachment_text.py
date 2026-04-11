from mailstore.storage.attachment_text import extract_attachment_text


def test_txt_returns_decoded_text():
    out = extract_attachment_text("notes.txt", "text/plain", b"ciao perch\xc3\xa9")
    assert "perché" in out


def test_html_strips_tags():
    out = extract_attachment_text(
        "page.html",
        "text/html",
        b"<html><body><p>Ciao <b>mondo</b></p></body></html>",
    )
    assert "Ciao" in out
    assert "mondo" in out
    assert "<b>" not in out


def test_unknown_type_returns_empty():
    out = extract_attachment_text("foo.bin", "application/octet-stream", b"\x00\x01\x02")
    assert out == ""


def test_failing_extractor_returns_empty(monkeypatch):
    # Force pypdf to fail
    out = extract_attachment_text("bad.pdf", "application/pdf", b"not a real pdf")
    assert out == ""
