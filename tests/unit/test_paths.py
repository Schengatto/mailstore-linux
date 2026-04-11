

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
    monkeypatch.delenv("APPIMAGE", raising=False)
    monkeypatch.setattr("sys.argv", [str(fake_exe)])
    monkeypatch.setattr("sys.executable", str(fake_exe))
    result = resolve_data_dir()
    assert result == tmp_path / "data"
    assert result.exists()


def test_resolve_data_dir_uses_appimage_env_when_running_in_appimage(
    tmp_path, monkeypatch
):
    # Regression: when running inside an AppImage, sys.executable points to
    # the Python binary inside the read-only squashfs FUSE mount. The only
    # trustworthy anchor is the $APPIMAGE env var, which the AppImage
    # runtime sets to the absolute path of the .AppImage file.
    appimage_file = tmp_path / "MailStoreLinux-0.1.0-x86_64.AppImage"
    appimage_file.write_text("fake appimage")
    fuse_mount = tmp_path / "fuse" / "opt" / "python3.12" / "bin"
    fuse_mount.mkdir(parents=True)
    fake_python = fuse_mount / "python3.12"
    fake_python.write_text("")
    monkeypatch.delenv("MAILSTORE_DATA_DIR", raising=False)
    monkeypatch.setenv("APPIMAGE", str(appimage_file))
    monkeypatch.setattr("sys.executable", str(fake_python))
    result = resolve_data_dir()
    assert result == tmp_path / "data"
    assert (result / "archives").exists()
    # Critically, the data dir must NOT be placed inside the FUSE mount.
    assert "fuse" not in result.parts


def test_resolve_data_dir_creates_subdirs(tmp_path, monkeypatch):
    monkeypatch.setenv("MAILSTORE_DATA_DIR", str(tmp_path / "d"))
    data = resolve_data_dir()
    assert (data / "archives").exists()
    assert (data / ".tmp").exists()
