"""Tests for Database.get_setting / set_setting."""

import sqlite3
import pytest
from mailstore.storage.database import Database


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "test.db"
    return Database.open(path)


def test_get_setting_returns_none_for_missing_key(db):
    assert db.get_setting("nonexistent") is None


def test_get_setting_returns_default_for_missing_key(db):
    assert db.get_setting("nonexistent", "fallback") == "fallback"


def test_set_and_get_setting(db):
    db.set_setting("theme", "dark")
    assert db.get_setting("theme") == "dark"


def test_set_setting_overwrites(db):
    db.set_setting("theme", "dark")
    db.set_setting("theme", "light")
    assert db.get_setting("theme") == "light"
