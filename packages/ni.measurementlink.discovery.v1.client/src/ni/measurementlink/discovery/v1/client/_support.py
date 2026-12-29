"""Support functions for the NI Discovery Service."""

from __future__ import annotations

import json
import logging
import os
import pathlib
import subprocess  # nosec: B404
import sys
import time
import typing
from typing import Any

from ni.measurementlink.discovery.v1 import discovery_service_pb2

if sys.platform == "win32":
    import msvcrt
    import winreg

    import win32con
    import win32file
    import winerror
    from win32com.shell import shell, shellcon

_logger = logging.getLogger(__name__)
# Save Popen object to avoid "ResourceWarning: subprocess N is still running"
_discovery_service_subprocess: subprocess.Popen[Any] | None = None

_START_SERVICE_TIMEOUT = 30.0
_START_SERVICE_POLLING_INTERVAL = 100e-3

_DISCOVERY_SERVICE_ENV_VAR_PREFIX = "NIDiscovery_"
_DISCOVERY_SERVICE_CLUSTER_ID_ENV_VAR = "ClusterId"

# Discovery Service versions that run a per-user instance record the publishing process in every key
# file they write, including the machine-wide key file they publish in compatibility mode.
_KEY_FILE_PROCESS_ID_PROPERTY = "ProcessId"


def _get_discovery_service_address() -> str:
    """Get the address of the current user's Discovery Service, starting it if necessary.

    On Windows, each user runs their own Discovery Service, which publishes its key file under
    %LOCALAPPDATA%. The cluster ID from the ``NIDiscovery_ClusterId`` or ``ClusterId`` environment
    variable selects the cluster's key file; an empty cluster ID selects the default instance.

    An older Discovery Service that predates per-user instances publishes only a machine-wide key
    file under %ProgramData%. That file is used only while such a service holds it: newer
    versions also publish it in compatibility mode, and then it may belong to another user's
    instance.
    """
    # To support operating systems other than Windows (and match Discovery Service behavior),
    # we would likely want to make this check case-insensitive.
    cluster_id = os.environ.get(
        _DISCOVERY_SERVICE_ENV_VAR_PREFIX + _DISCOVERY_SERVICE_CLUSTER_ID_ENV_VAR
    )
    if not cluster_id:
        cluster_id = os.environ.get(_DISCOVERY_SERVICE_CLUSTER_ID_ENV_VAR)
    per_user_key_file_path = _get_key_file_path(cluster_id)
    key_file_path = _ensure_discovery_service_started(per_user_key_file_path)
    _logger.debug("Discovery service key file path: %s", key_file_path)
    with _open_key_file(str(key_file_path)) as key_file:
        key_json = json.load(key_file)
    # The machine-wide key file was checked before this read. Don't use it if another user's
    # instance replaced it in between.
    if key_file_path != per_user_key_file_path and _is_per_user_service_key_file(key_json):
        raise RuntimeError(
            f"The Discovery Service key file {key_file_path} changed while it was being read."
        )
    return "localhost:" + str(key_json["InsecurePort"])


def _ensure_discovery_service_started(key_file_path: pathlib.Path) -> pathlib.Path:
    """Start the Discovery Service if it isn't running, and return the path of its key file.

    This is ``key_file_path``, or the machine-wide key file of an older Discovery Service.
    """
    if _service_already_running(key_file_path):
        return key_file_path

    legacy_key_file_path = _get_legacy_key_file_path(key_file_path)
    if legacy_key_file_path is not None and _is_legacy_service_running(legacy_key_file_path):
        return legacy_key_file_path

    exe_file_path = _get_discovery_service_location()
    global _discovery_service_subprocess  # save Popen object to avoid ResourceWarning
    _discovery_service_subprocess = _start_service(exe_file_path, key_file_path)
    if (
        legacy_key_file_path is not None
        and not _is_key_file_complete(key_file_path)
        and _is_legacy_service_running(legacy_key_file_path)
    ):
        return legacy_key_file_path
    return key_file_path


def _get_discovery_service_location() -> pathlib.PurePath:
    """Get the location of the discovery service process executable."""
    registration_json_path = _get_registration_json_file_path()
    registration_json_obj = json.loads(registration_json_path.read_text())
    return registration_json_path.parent / str(registration_json_obj["discovery"]["path"])


def _get_registration_json_file_path() -> pathlib.Path:
    if sys.platform == "win32":
        json_path = _get_nipath("NISHAREDDIR64") / "Services" / "NIServices.json"
        if not json_path.exists():
            json_path = (
                _get_nipath("NISHAREDDIR64") / "MeasurementLink" / "MeasurementLinkServices.json"
            )
        return json_path
    else:
        raise NotImplementedError(
            f"Platform not supported: {sys.platform}. Supported platforms: win32."
        )


def _key_file_exists(key_file_path: pathlib.Path) -> bool:
    return key_file_path.is_file() and key_file_path.stat().st_size > 0


def _start_service(
    exe_file_path: pathlib.PurePath, key_file_path: pathlib.Path
) -> subprocess.Popen[Any]:
    """Start the Discovery Service at the specified path and wait for it to publish a key file.

    What the wait accepts depends on where ``key_file_path`` is:

    - In the current user's key file directory: ``key_file_path`` once it is complete, or its
      machine-wide counterpart once an older Discovery Service holds it.
    - In the machine-wide key file directory: ``key_file_path`` once an older Discovery Service
      holds it.
    - Anywhere else, such as a temporary key file in a test: ``key_file_path`` once it is
      complete.

    A key file is complete once it contains a JSON object with ``InsecurePort``. Raise
    TimeoutError if no accepted key file is ready within 30 seconds.
    """
    kwargs: dict[str, Any] = {}
    if sys.platform == "win32":
        # Terminating the measurement service should not terminate the discovery service.
        kwargs["creationflags"] = subprocess.CREATE_BREAKAWAY_FROM_JOB | subprocess.DETACHED_PROCESS
    # The EXE file path comes from the registration JSON, which is installed in
    # a trusted location (e.g. NISHAREDDIR64).
    discovery_service_subprocess = subprocess.Popen(  # nosec: B603
        [exe_file_path],
        cwd=exe_file_path.parent,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **kwargs,
    )

    per_user_key_file_directory = _try_get_key_file_directory()
    legacy_key_file_directory = _try_get_legacy_key_file_directory()
    per_user_key_file_path: pathlib.Path | None = key_file_path
    legacy_key_file_path: pathlib.Path | None = None
    if key_file_path.parent == per_user_key_file_directory:
        if legacy_key_file_directory is not None:
            legacy_key_file_path = legacy_key_file_directory / key_file_path.name
    elif key_file_path.parent == legacy_key_file_directory:
        per_user_key_file_path = None
        legacy_key_file_path = key_file_path

    timeout_time = time.time() + _START_SERVICE_TIMEOUT
    while True:
        # The service may still be writing its key file, so wait until it can be read.
        if per_user_key_file_path is not None and _is_key_file_complete(per_user_key_file_path):
            return discovery_service_subprocess  # pyright: ignore[reportReturnType]
        # Newer Discovery Service versions also publish the machine-wide key file, possibly for
        # another user, so it shows that this service started only if an older version holds it.
        if legacy_key_file_path is not None and _is_legacy_service_running(legacy_key_file_path):
            return discovery_service_subprocess  # pyright: ignore[reportReturnType]
        if time.time() >= timeout_time:
            raise TimeoutError("Timed out waiting for discovery service to start")
        time.sleep(_START_SERVICE_POLLING_INTERVAL)


def _try_read_key_file(key_file_path: pathlib.Path) -> dict[str, Any] | None:
    """Return the key file's contents if they are a JSON object with a port, otherwise None.

    A key file may be empty, contain only a byte order mark, or be partially written while its
    service is publishing it.
    """
    try:
        with _open_key_file(str(key_file_path)) as key_file:
            key_json = json.load(key_file)
    except (OSError, ValueError):
        return None
    if not isinstance(key_json, dict) or "InsecurePort" not in key_json:
        return None
    return key_json


def _is_key_file_complete(key_file_path: pathlib.Path) -> bool:
    return _try_read_key_file(key_file_path) is not None


def _is_legacy_service_running(legacy_key_file_path: pathlib.Path) -> bool:
    """Return whether an older Discovery Service is running and holds the machine-wide key file.

    A key file that can't be read, or that records a ``ProcessId``, may belong to another user's
    per-user Discovery Service in compatibility mode, so it doesn't count.
    """
    if not _is_held_open(legacy_key_file_path):
        return False
    key_json = _try_read_key_file(legacy_key_file_path)
    return key_json is not None and not _is_per_user_service_key_file(key_json)


def _is_per_user_service_key_file(key_json: Any) -> bool:
    return isinstance(key_json, dict) and _KEY_FILE_PROCESS_ID_PROPERTY in key_json


def _is_held_open(key_file_path: pathlib.Path) -> bool:
    """Return whether a running Discovery Service holds the key file open, without changing it.

    A running Discovery Service keeps its key file open for writing without sharing write access,
    so opening it while refusing to share write access fails with a sharing violation.
    """
    if sys.platform == "win32":
        try:
            handle = win32file.CreateFile(
                str(key_file_path),
                win32file.GENERIC_READ,
                win32file.FILE_SHARE_READ | win32file.FILE_SHARE_DELETE,
                None,
                win32con.OPEN_EXISTING,
                0,
                None,
            )
        except win32file.error as e:
            return e.winerror == winerror.ERROR_SHARING_VIOLATION
        handle.Close()
    return False


def _service_already_running(key_file_path: pathlib.Path) -> bool:
    try:
        _delete_existing_key_file(key_file_path)
    except OSError:
        return True
    return False


def _delete_existing_key_file(key_file_path: pathlib.Path) -> None:
    if _key_file_exists(key_file_path):
        with key_file_path.open("w") as _:
            pass
        key_file_path.unlink()


def _get_key_file_path(cluster_id: str | None = None) -> pathlib.Path:
    """Get the path of the key file that the current user's Discovery Service publishes."""
    # Like the Discovery Service, treat an empty cluster ID as the default instance.
    if cluster_id:
        return _get_key_file_directory() / f"DiscoveryService_{cluster_id}.json"
    return _get_key_file_directory() / "DiscoveryService.json"


def _get_legacy_key_file_path(key_file_path: pathlib.Path) -> pathlib.Path | None:
    """Get the machine-wide counterpart of a per-user key file, or None if there isn't one."""
    if key_file_path.parent != _try_get_key_file_directory():
        return None
    legacy_key_file_directory = _try_get_legacy_key_file_directory()
    if legacy_key_file_directory is None:
        return None
    return legacy_key_file_directory / key_file_path.name


def _try_get_key_file_directory() -> pathlib.Path | None:
    """Get the current user's key file directory, or None on platforms other than Windows."""
    try:
        return _get_key_file_directory()
    except NotImplementedError:
        return None


def _try_get_legacy_key_file_directory() -> pathlib.Path | None:
    """Get the machine-wide key file directory, or None if there isn't one.

    It exists only on Windows, and NIPUBAPPDATADIR may be missing, for example when no NI
    installer has run.
    """
    try:
        return _get_legacy_key_file_directory()
    except (NotImplementedError, OSError):
        return None


def _get_key_file_directory() -> pathlib.Path:
    """Get the current user's key file directory.

    On Windows, each user runs their own Discovery Service, which publishes its key files under
    %LOCALAPPDATA% rather than the machine-wide %ProgramData% directory that every user can write.
    """
    if sys.platform == "win32":
        local_app_data = pathlib.Path(shell.SHGetKnownFolderPath(shellcon.FOLDERID_LocalAppData))
        return (
            local_app_data
            / "National Instruments"
            / "MeasurementLink"
            / "Discovery"
            / _get_version()
        )
    else:
        raise NotImplementedError(
            f"Platform not supported: {sys.platform}. Supported platforms: win32."
        )


def _get_legacy_key_file_directory() -> pathlib.Path:
    """Get the machine-wide key file directory used by older Discovery Service versions."""
    if sys.platform == "win32":
        return _get_nipath("NIPUBAPPDATADIR") / "MeasurementLink" / "Discovery" / _get_version()
    else:
        raise NotImplementedError(
            f"Platform not supported: {sys.platform}. Supported platforms: win32."
        )


def _get_version() -> str:
    package = typing.cast(str, discovery_service_pb2.DESCRIPTOR.package)
    return package.split(".")[-1]


def _open_key_file(path: str) -> typing.TextIO:
    if sys.platform == "win32":
        # Use the Win32 API to specify the share mode. Otherwise, opening the file throws
        # PermissionError due to a sharing violation. This is a workaround for
        # https://github.com/python/cpython/issues/59449
        # (Support for opening files with FILE_SHARE_DELETE on Windows).
        try:
            win32_file_handle = win32file.CreateFile(
                path,
                win32file.GENERIC_READ,
                win32file.FILE_SHARE_READ
                | win32file.FILE_SHARE_WRITE
                | win32file.FILE_SHARE_DELETE,
                None,
                win32con.OPEN_EXISTING,
                0,
                None,
            )
        except win32file.error as e:
            raise OSError(None, e.strerror, path, e.winerror) from e

        # The CRT file descriptor takes ownership of the Win32 file handle.
        # os.O_TEXT is unnecessary because Python handles newline conversion.
        crt_file_descriptor = msvcrt.open_osfhandle(win32_file_handle.handle, os.O_RDONLY)
        win32_file_handle.Detach()

        # The Python file object takes ownership of the CRT file descriptor. Closing the Python
        # file object closes the underlying Win32 file handle.
        return os.fdopen(crt_file_descriptor, "r", encoding="utf-8-sig")
    else:
        return open(path)


def _get_nipath(name: str) -> pathlib.Path:
    if sys.platform == "win32":
        access: int = winreg.KEY_READ
        if "64" in name:
            access |= winreg.KEY_WOW64_64KEY
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\National Instruments\Common\Installer",
            access=access,
        ) as key:
            value, type = winreg.QueryValueEx(key, name)
            assert type == winreg.REG_SZ
            return pathlib.Path(value)
    else:
        raise NotImplementedError(
            f"Platform not supported: {sys.platform}. Supported platforms: win32."
        )
