"""材料文件复制，使用内存中的 Win32 替身，不改系统剪贴板。"""
import ctypes
import sys
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tidoc.api import Api


def copy(path):
    api = SimpleNamespace(_api_lock=RLock(), attachments={1: {"abs_path": str(path)}})
    return Api.copy_attachment_to_clipboard(api, 1)


@pytest.mark.parametrize("fail_second", [False, True])
def test_windows_file_clipboard(tmp_path, monkeypatch, fail_second):
    path = tmp_path / "发票 ①.pdf"
    path.touch()
    win = Mock()
    memory = {}
    published = []

    def alloc(flags, size):
        assert flags == 2
        handle = 2**33 + len(memory)
        memory[handle] = ctypes.create_string_buffer(size)
        return handle

    def publish(fmt, handle):
        published.append((fmt, memory[handle].raw))
        return 0 if fail_second and fmt == 50000 else handle

    win.GlobalAlloc.side_effect = alloc
    win.GlobalLock.side_effect = lambda h: ctypes.addressof(memory[h])
    win.GlobalUnlock.return_value = 0
    win.RegisterClipboardFormatW.return_value = 50000
    win.CreateWindowExW.return_value = 123
    win.SetClipboardData.side_effect = publish
    monkeypatch.setattr(ctypes, "WinDLL", lambda *a, **kw: win, raising=False)
    monkeypatch.setattr(sys, "platform", "win32")
    result = copy(path)
    assert result["ok"] == (not fail_second), result
    win.RegisterClipboardFormatW.assert_called_once_with("Preferred DropEffect")
    win.OpenClipboard.assert_called_once_with(123)
    assert published == [
        (15, b"\x14" + bytes(15) + b"\x01\0\0\0" + str(path).encode("utf-16-le") + bytes(4)),
        (50000, b"\x01\0\0\0"),
    ]
    names = [call[0] for call in win.method_calls]
    assert names == [
        "RegisterClipboardFormatW", "CreateWindowExW",
        "GlobalAlloc", "GlobalLock", "GlobalUnlock",
        "GlobalAlloc", "GlobalLock", "GlobalUnlock",
        "OpenClipboard", "EmptyClipboard", "SetClipboardData", "SetClipboardData",
        "CloseClipboard", *(["GlobalFree"] if fail_second else []), "DestroyWindow",
    ]
    if fail_second:
        win.GlobalFree.assert_called_once_with(2**33 + 1)


def test_missing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    assert "文件不存在" in copy(tmp_path / "missing.pdf")["error"]


def test_unsupported_platform(tmp_path, monkeypatch):
    path = tmp_path / "test.pdf"
    path.touch()
    monkeypatch.setattr(sys, "platform", "linux")
    assert "不支持" in copy(path)["error"]


@pytest.mark.parametrize("returncode", [0, 1])
def test_macos_passes_file_as_argument_and_reports_failure(tmp_path, monkeypatch, returncode):
    path = tmp_path / "材料 '测试'.pdf"
    path.touch()
    run = Mock(return_value=SimpleNamespace(returncode=returncode))
    monkeypatch.setattr("tidoc.api.subprocess.run", run)
    monkeypatch.setattr(sys, "platform", "darwin")
    result = copy(path)
    command, = run.call_args.args
    assert command[:2] == ["osascript", "-e"]
    assert str(path) not in command[2]
    assert command[3:] == [str(path)]
    assert result["ok"] == (returncode == 0)
