from mailstore.imap.providers import PROVIDERS, get_provider


def test_all_provider_ids_unique():
    ids = [p.id for p in PROVIDERS]
    assert len(ids) == len(set(ids))


def test_known_providers_present():
    ids = {p.id for p in PROVIDERS}
    assert {
        "tiscali",
        "libero",
        "virgilio",
        "alice",
        "outlook",
        "yahoo",
        "gmail",
        "generic_imap",
    } <= ids


def test_tiscali_settings():
    p = get_provider("tiscali")
    assert p.imap_host == "imap.tiscali.it"
    assert p.imap_port == 993
    assert p.use_ssl is True
    assert p.auth_type == "password"


def test_gmail_uses_app_password():
    p = get_provider("gmail")
    assert p.auth_type == "app_password"


def test_generic_imap_has_no_host():
    p = get_provider("generic_imap")
    assert p.imap_host is None


def test_get_provider_unknown_raises():
    import pytest
    with pytest.raises(KeyError):
        get_provider("nonexistent")


def test_provider_brand_color_optional_defaults_none():
    from mailstore.imap.providers import Provider

    p = Provider(
        id="x",
        display_name="X",
        imap_host="h",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/x.md",
    )
    assert p.brand_color is None


def test_provider_brand_color_can_be_set():
    from mailstore.imap.providers import Provider

    p = Provider(
        id="y",
        display_name="Y",
        imap_host="h",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/y.md",
        brand_color="#DB4437",
    )
    assert p.brand_color == "#DB4437"
