"""Tests for resolving the current user's Discovery Service."""

from __future__ import annotations

import contextlib
import json
import os
import pathlib
import sys
from collections.abc import Generator
from typing import Any
from unittest.mock import Mock

import pytest
from pytest_mock import MockerFixture

from ni.measurementlink.discovery.v1.client._support import (
    _get_discovery_service_address,
    _get_key_file_directory,
    _get_key_file_path,
    _get_legacy_key_file_directory,
    _open_key_file,
    _start_service,
)

if sys.platform == "win32":
    import win32con
    import win32file

pytestmark = pytest.mark.skipif(
    sys.platform != "win32", reason="Discovery Service key files are only supported on Windows."
)

_SUPPORT_MODULE = "ni.measurementlink.discovery.v1.client._support"
_REGISTRATION_FILE_CONTENT = {"discovery": {"path": "Discovery/NI.Discovery.V1.Service.exe"}}


class _KeyFilePublisher:
    """Publish key files the way the Discovery Service does.

    The Discovery Service writes key files with a UTF-8 byte order mark and keeps them open without
    write sharing, which is how clients tell a running instance from a stale key file.
    """

    def __init__(self) -> None:
        self._handles: list[Any] = []

    def publish(
        self,
        path: pathlib.Path,
        insecure_port: str,
        *,
        per_user_service: bool = True,
        bom: bool = True,
    ) -> None:
        content: dict[str, Any] = {
            "InsecurePort": insecure_port,
            "SecurePort": "",
            "Http1ProxyPort": "1",
        }
        if per_user_service:
            content.update({"ProcessId": 1234, "StartTime": "2026-11-17T18:00:00.0000000Z"})
        self.publish_raw(path, json.dumps(content), bom=bom)

    def publish_raw(self, path: pathlib.Path, content: str, *, bom: bool = True) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8-sig" if bom else "utf-8"))
        if sys.platform == "win32":
            self._handles.append(
                win32file.CreateFile(
                    str(path),
                    win32file.GENERIC_READ | win32file.GENERIC_WRITE,
                    win32file.FILE_SHARE_READ | win32file.FILE_SHARE_DELETE,
                    None,
                    win32con.OPEN_EXISTING,
                    0,
                    None,
                )
            )
        else:
            pytest.skip("Windows-only test")

    def close(self) -> None:
        for handle in self._handles:
            handle.Close()
        self._handles.clear()


@pytest.fixture
def key_files() -> Generator[_KeyFilePublisher]:
    with contextlib.closing(_KeyFilePublisher()) as publisher:
        yield publisher


@pytest.fixture
def per_user_directory(tmp_path: pathlib.Path, mocker: MockerFixture) -> pathlib.Path:
    directory = tmp_path / "LocalAppData" / "Discovery" / "v1"
    mocker.patch(f"{_SUPPORT_MODULE}._get_key_file_directory", return_value=directory)
    return directory


@pytest.fixture
def legacy_directory(tmp_path: pathlib.Path, mocker: MockerFixture) -> pathlib.Path:
    directory = tmp_path / "ProgramData" / "Discovery" / "v1"
    mocker.patch(f"{_SUPPORT_MODULE}._get_legacy_key_file_directory", return_value=directory)
    return directory


@pytest.fixture(autouse=True)
def no_cluster_id(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("NIDiscovery_ClusterId", "ClusterId"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def mock_popen(mocker: MockerFixture, tmp_path: pathlib.Path) -> Mock:
    registration_json_path = tmp_path / "NIServices.json"
    registration_json_path.write_text(json.dumps(_REGISTRATION_FILE_CONTENT))
    mocker.patch(
        f"{_SUPPORT_MODULE}._get_registration_json_file_path",
        return_value=registration_json_path,
    )
    return mocker.patch("subprocess.Popen")


@pytest.mark.parametrize("cluster_id_env_var", ["NIDiscovery_ClusterId", "ClusterId"])
def test___cluster_selected___get_discovery_service_address___returns_cluster_address(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    monkeypatch: pytest.MonkeyPatch,
    mock_popen: Mock,
    cluster_id_env_var: str,
) -> None:
    monkeypatch.setenv(cluster_id_env_var, "cluster")
    key_files.publish(per_user_directory / "DiscoveryService_cluster.json", "50001")
    key_files.publish(per_user_directory / "DiscoveryService.json", "50002")
    key_files.publish(legacy_directory / "DiscoveryService.json", "42000", per_user_service=False)

    address = _get_discovery_service_address()

    assert address == "localhost:50001"
    mock_popen.assert_not_called()


def test___cluster_selected_with_older_discovery_service___get_discovery_service_address___returns_legacy_cluster_address(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    monkeypatch: pytest.MonkeyPatch,
    mock_popen: Mock,
) -> None:
    monkeypatch.setenv("NIDiscovery_ClusterId", "cluster")
    key_files.publish(per_user_directory / "DiscoveryService.json", "50002")
    key_files.publish(
        legacy_directory / "DiscoveryService_cluster.json", "50003", per_user_service=False
    )

    address = _get_discovery_service_address()

    assert address == "localhost:50003"
    mock_popen.assert_not_called()


def test___empty_cluster_id___get_discovery_service_address___returns_per_user_address(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    monkeypatch: pytest.MonkeyPatch,
    mock_popen: Mock,
) -> None:
    monkeypatch.setenv("ClusterId", "")
    key_files.publish(per_user_directory / "DiscoveryService.json", "50002")

    address = _get_discovery_service_address()

    assert address == "localhost:50002"
    mock_popen.assert_not_called()


def test___per_user_and_legacy_key_files___get_discovery_service_address___returns_per_user_address(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    mock_popen: Mock,
) -> None:
    key_files.publish(per_user_directory / "DiscoveryService.json", "50002")
    key_files.publish(legacy_directory / "DiscoveryService.json", "42000")

    address = _get_discovery_service_address()

    assert address == "localhost:50002"
    mock_popen.assert_not_called()


@pytest.mark.parametrize("bom", [True, False])
def test___older_discovery_service_running___get_discovery_service_address___returns_legacy_address(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    mock_popen: Mock,
    bom: bool,
) -> None:
    key_files.publish(
        legacy_directory / "DiscoveryService.json", "42000", per_user_service=False, bom=bom
    )

    address = _get_discovery_service_address()

    assert address == "localhost:42000"
    mock_popen.assert_not_called()


def test___key_file_with_extra_fields___get_discovery_service_address___returns_insecure_port(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    mock_popen: Mock,
) -> None:
    key_files.publish_raw(
        per_user_directory / "DiscoveryService.json",
        '{"InsecurePort":"50002","SecurePort":"50004","Http1ProxyPort":"50005",'
        '"ProcessId":1234,"StartTime":"2026-11-17T18:00:00.0000000Z","Unknown":{"a":[1]}}',
    )

    address = _get_discovery_service_address()

    assert address == "localhost:50002"
    mock_popen.assert_not_called()


def test___only_another_users_compatibility_key_file___get_discovery_service_address___starts_and_returns_per_user_service(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    mock_popen: Mock,
) -> None:
    key_files.publish(legacy_directory / "DiscoveryService.json", "42000")
    mock_popen.side_effect = lambda *args, **kwargs: key_files.publish(
        per_user_directory / "DiscoveryService.json", "50002"
    )

    address = _get_discovery_service_address()

    assert address == "localhost:50002"
    mock_popen.assert_called_once()


@pytest.mark.parametrize(
    "content",
    ["", '{"InsecurePort":"42000","ProcessId":', '["InsecurePort"]', '{"SecurePort":""}'],
    ids=["empty", "partially_written", "not_an_object", "missing_insecure_port"],
)
def test___unparseable_compatibility_key_file___get_discovery_service_address___starts_and_returns_per_user_service(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    mock_popen: Mock,
    content: str,
) -> None:
    key_files.publish_raw(legacy_directory / "DiscoveryService.json", content)
    mock_popen.side_effect = lambda *args, **kwargs: key_files.publish(
        per_user_directory / "DiscoveryService.json", "50002"
    )

    address = _get_discovery_service_address()

    assert address == "localhost:50002"
    mock_popen.assert_called_once()


def test___compatibility_key_file_replaces_older_key_file_after_check___get_discovery_service_address___raises_runtime_error(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    mock_popen: Mock,
    mocker: MockerFixture,
) -> None:
    legacy_key_file_path = legacy_directory / "DiscoveryService.json"
    key_files.publish(legacy_key_file_path, "42000", per_user_service=False)

    def replace_with_compatibility_key_file(path: str) -> Any:
        key_files.close()
        key_files.publish(legacy_key_file_path, "43000")
        return _open_key_file(path)

    mocker.patch(
        f"{_SUPPORT_MODULE}._ensure_discovery_service_started",
        return_value=legacy_key_file_path,
    )
    mocker.patch(
        f"{_SUPPORT_MODULE}._open_key_file", side_effect=replace_with_compatibility_key_file
    )

    with pytest.raises(RuntimeError):
        _get_discovery_service_address()


def test___no_key_files_and_older_discovery_service_installed___get_discovery_service_address___starts_and_returns_legacy_service(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    mock_popen: Mock,
) -> None:
    mock_popen.side_effect = lambda *args, **kwargs: key_files.publish(
        legacy_directory / "DiscoveryService.json", "42000", per_user_service=False
    )

    address = _get_discovery_service_address()

    assert address == "localhost:42000"
    mock_popen.assert_called_once()


def test___per_user_service_never_starts_with_compatibility_key_file___get_discovery_service_address___raises_timeout_error(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    mock_popen: Mock,
    mocker: MockerFixture,
) -> None:
    mocker.patch(f"{_SUPPORT_MODULE}._START_SERVICE_TIMEOUT", 0.3)
    key_files.publish(legacy_directory / "DiscoveryService.json", "42000")

    with pytest.raises(TimeoutError):
        _get_discovery_service_address()

    mock_popen.assert_called_once()


def test___stale_key_files___get_discovery_service_address___deletes_only_per_user_key_file_and_starts_service(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    mock_popen: Mock,
) -> None:
    per_user_directory.mkdir(parents=True)
    legacy_directory.mkdir(parents=True)
    stale_per_user_key_file = per_user_directory / "DiscoveryService.json"
    stale_legacy_key_file = legacy_directory / "DiscoveryService.json"
    stale_per_user_key_file.write_text('{"InsecurePort": "1"}')
    stale_legacy_key_file.write_text('{"InsecurePort": "2"}')

    def start_service(*args: Any, **kwargs: Any) -> None:
        # Publishing fails if the client left the stale key file in place.
        assert not stale_per_user_key_file.exists()
        key_files.publish(stale_per_user_key_file, "50002")

    mock_popen.side_effect = start_service

    address = _get_discovery_service_address()

    assert address == "localhost:50002"
    mock_popen.assert_called_once()
    # The machine-wide key file may belong to another user's instance, so it is never deleted.
    assert stale_legacy_key_file.exists()


def test___legacy_directory_unavailable___get_discovery_service_address___starts_and_returns_per_user_service(
    per_user_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    mock_popen: Mock,
    mocker: MockerFixture,
) -> None:
    mocker.patch(f"{_SUPPORT_MODULE}._get_nipath", side_effect=FileNotFoundError)
    mock_popen.side_effect = lambda *args, **kwargs: key_files.publish(
        per_user_directory / "DiscoveryService.json", "50002"
    )

    address = _get_discovery_service_address()

    assert address == "localhost:50002"


@pytest.mark.parametrize(
    "content,bom",
    [("", False), ("", True), ('{"InsecurePort":', True)],
    ids=["empty", "bom_only", "partially_written"],
)
def test___started_service_publishes_incomplete_key_file___get_discovery_service_address___keeps_waiting_and_ignores_stale_legacy_key_file(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    mock_popen: Mock,
    mocker: MockerFixture,
    content: str,
    bom: bool,
) -> None:
    mocker.patch(f"{_SUPPORT_MODULE}._START_SERVICE_TIMEOUT", 0.3)
    legacy_directory.mkdir(parents=True)
    (legacy_directory / "DiscoveryService.json").write_text('{"InsecurePort": "42000"}')
    mock_popen.side_effect = lambda *args, **kwargs: key_files.publish_raw(
        per_user_directory / "DiscoveryService.json", content, bom=bom
    )

    with pytest.raises(TimeoutError):
        _get_discovery_service_address()


def test___older_discovery_service___start_service_with_per_user_key_file_path___waits_for_legacy_key_file(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    mock_popen: Mock,
    tmp_path: pathlib.Path,
) -> None:
    mock_popen.side_effect = lambda *args, **kwargs: key_files.publish(
        legacy_directory / "DiscoveryService.json", "42000", per_user_service=False
    )

    _start_service(tmp_path / "Discovery" / "NI.Discovery.V1.Service.exe", _get_key_file_path())

    mock_popen.assert_called_once()


def test___older_discovery_service___start_service_with_machine_wide_key_file_path___waits_for_legacy_key_file(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    mock_popen: Mock,
    tmp_path: pathlib.Path,
) -> None:
    legacy_key_file_path = legacy_directory / "DiscoveryService.json"
    mock_popen.side_effect = lambda *args, **kwargs: key_files.publish(
        legacy_key_file_path, "42000", per_user_service=False
    )

    _start_service(tmp_path / "Discovery" / "NI.Discovery.V1.Service.exe", legacy_key_file_path)

    mock_popen.assert_called_once()


@pytest.mark.parametrize("held", [True, False])
def test___machine_wide_key_file_not_from_older_service___start_service_with_machine_wide_key_file_path___raises_timeout_error(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    key_files: _KeyFilePublisher,
    mock_popen: Mock,
    mocker: MockerFixture,
    tmp_path: pathlib.Path,
    held: bool,
) -> None:
    mocker.patch(f"{_SUPPORT_MODULE}._START_SERVICE_TIMEOUT", 0.3)
    legacy_key_file_path = legacy_directory / "DiscoveryService.json"
    if held:
        # Another user's per-user Discovery Service in compatibility mode.
        key_files.publish(legacy_key_file_path, "42000")
    else:
        legacy_directory.mkdir(parents=True)
        legacy_key_file_path.write_text('{"InsecurePort": "42000"}')

    with pytest.raises(TimeoutError):
        _start_service(tmp_path / "Discovery" / "NI.Discovery.V1.Service.exe", legacy_key_file_path)


def test___windows___get_key_file_directories___returns_per_user_and_machine_wide_directories(
    mocker: MockerFixture,
) -> None:
    mocker.patch(
        f"{_SUPPORT_MODULE}._get_nipath",
        return_value=pathlib.Path(r"C:\ProgramData\National Instruments"),
    )

    per_user_directory = _get_key_file_directory()
    legacy_directory = _get_legacy_key_file_directory()

    assert per_user_directory == pathlib.Path(
        os.environ["LOCALAPPDATA"], "National Instruments", "MeasurementLink", "Discovery", "v1"
    )
    assert legacy_directory == pathlib.Path(
        r"C:\ProgramData\National Instruments\MeasurementLink\Discovery\v1"
    )


def test___no_discovery_service_starts___get_discovery_service_address___raises_timeout_error(
    per_user_directory: pathlib.Path,
    legacy_directory: pathlib.Path,
    mock_popen: Mock,
    mocker: MockerFixture,
) -> None:
    mocker.patch(f"{_SUPPORT_MODULE}._START_SERVICE_TIMEOUT", 0.3)

    with pytest.raises(TimeoutError):
        _get_discovery_service_address()
