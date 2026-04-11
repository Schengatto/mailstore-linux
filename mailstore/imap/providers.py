"""Static catalog of IMAP provider presets shown in the AccountWizard.

Adding a new provider = adding a row here + a markdown help file in
docs/providers/<id>.md. No code changes elsewhere.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

AuthType = Literal["password", "app_password"]


@dataclass(frozen=True)
class Provider:
    id: str
    display_name: str
    imap_host: str | None      # None = ask user (generic IMAP)
    imap_port: int
    use_ssl: bool
    auth_type: AuthType
    setup_notes_path: str       # path to docs/providers/<id>.md
    requires_app_password: bool = False
    brand_color: str | None = None


PROVIDERS: list[Provider] = [
    Provider(
        id="tiscali",
        display_name="Tiscali",
        imap_host="imap.tiscali.it",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/tiscali.md",
        brand_color="#004aad",
    ),
    Provider(
        id="libero",
        display_name="Libero Mail",
        imap_host="imapmail.libero.it",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/libero.md",
        brand_color="#ff6600",
    ),
    Provider(
        id="virgilio",
        display_name="Virgilio Mail",
        imap_host="in.virgilio.it",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/virgilio.md",
        brand_color="#e4002b",
    ),
    Provider(
        id="alice",
        display_name="Alice / TIM",
        imap_host="imap.alice.it",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/alice.md",
        brand_color="#00457c",
    ),
    Provider(
        id="outlook",
        display_name="Outlook.com / Hotmail / Live",
        imap_host="outlook.office365.com",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/outlook.md",
        brand_color="#0078d4",
    ),
    Provider(
        id="yahoo",
        display_name="Yahoo Mail",
        imap_host="imap.mail.yahoo.com",
        imap_port=993,
        use_ssl=True,
        auth_type="app_password",
        setup_notes_path="docs/providers/yahoo.md",
        requires_app_password=True,
        brand_color="#6001d2",
    ),
    Provider(
        id="gmail",
        display_name="Gmail (con App Password)",
        imap_host="imap.gmail.com",
        imap_port=993,
        use_ssl=True,
        auth_type="app_password",
        setup_notes_path="docs/providers/gmail.md",
        requires_app_password=True,
        brand_color="#ea4335",
    ),
    Provider(
        id="generic_imap",
        display_name="Altro (IMAP generico)",
        imap_host=None,
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/generic_imap.md",
        brand_color="#666666",
    ),
]


def get_provider(provider_id: str) -> Provider:
    for p in PROVIDERS:
        if p.id == provider_id:
            return p
    raise KeyError(f"unknown provider: {provider_id}")
