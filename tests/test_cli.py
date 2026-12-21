import pytest

from siloprompts import cli


def test_version_flag(monkeypatch, capsys):
    monkeypatch.setattr('sys.argv', ['siloprompts', '--version'])
    cli.main()
    assert capsys.readouterr().out.startswith('siloprompts ')


def test_read_only_filesystem_exits_with_clear_message(monkeypatch):
    import errno

    def boom(*args, **kwargs):
        raise OSError(errno.EROFS, 'Read-only file system', '/ro/path')

    monkeypatch.setattr('sys.argv', ['siloprompts', '--prompts', '/ro/path'])
    monkeypatch.setattr('siloprompts.web.create_app', boom)
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert '/ro/path' in str(exc.value)


def test_other_os_errors_are_not_swallowed(monkeypatch):
    import errno

    def boom(*args, **kwargs):
        raise OSError(errno.ENOSPC, 'No space left on device', '/x')

    monkeypatch.setattr('sys.argv', ['siloprompts', '--prompts', '/x'])
    monkeypatch.setattr('siloprompts.web.create_app', boom)
    with pytest.raises(OSError):
        cli.main()


def test_permission_error_exits_with_clear_message(monkeypatch):
    def boom(*args, **kwargs):
        raise PermissionError(13, 'Permission denied', '/no/access')

    monkeypatch.setattr('sys.argv', ['siloprompts', '--prompts', '/no/access'])
    monkeypatch.setattr('siloprompts.web.create_app', boom)
    with pytest.raises(SystemExit) as exc:
        cli.main()
    message = str(exc.value)
    assert '/no/access' in message
    assert '--prompts' in message
