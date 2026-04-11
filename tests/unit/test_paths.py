

from mailstore.paths import resolve_data_dir


def test_resolve_data_dir_uses_env_override(tmp_path, monkeypatch):
    custom = tmp_path / "custom-data"
    monkeypatch.setenv("MAILSTORE_DATA_DIR", str(custom))
    assert resolve_data_dir() == custom
    assert custom.exists()


def test_resolve_data_dir_default_relative_to_argv0(tmp_path, monkeypatch):
    fake_exe = tmp_path / "MailStoreLinux.AppImage"
    fake_exe.write_text("fake")
    monkeypatch.delenv("MAILSTORE_DATA_DIR", raising=False)
    monkeypatch.setattr("sys.argv", [str(fake_exe)])
    monkeypatch.setattr("sys.executable", str(fake_exe))
    result = resolve_data_dir()
    assert result == tmp_path / "data"
    assert result.exists()


def test_resolve_data_dir_creates_subdirs(tmp_path, monkeypatch):
    monkeypatch.setenv("MAILSTORE_DATA_DIR", str(tmp_path / "d"))
    data = resolve_data_dir()
    assert (data / "archives").exists()
    assert (data / ".tmp").exists()
