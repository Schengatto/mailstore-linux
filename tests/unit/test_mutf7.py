from mailstore.imap.mutf7 import decode_mutf7, encode_mutf7


def test_ascii_passthrough():
    assert encode_mutf7("INBOX") == "INBOX"
    assert decode_mutf7("INBOX") == "INBOX"


def test_italian_chars_roundtrip():
    original = "Posta inviata"
    enc = encode_mutf7(original)
    assert decode_mutf7(enc) == original


def test_special_unicode_decoded():
    # Real example from a Tiscali server
    assert decode_mutf7("Posta &-archiviata") == "Posta &archiviata"
    assert decode_mutf7("&AOk-") == "é"
    assert encode_mutf7("é") == "&AOk-"


def test_ampersand_escaped():
    assert encode_mutf7("R&D") == "R&-D"
    assert decode_mutf7("R&-D") == "R&D"
