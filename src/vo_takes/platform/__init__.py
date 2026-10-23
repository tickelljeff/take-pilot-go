"""Platform-specific services."""

from __future__ import annotations

import sys

from vo_takes.platform.base import PlatformServices
from vo_takes.platform.linux import LinuxPlatformServices

_platform: PlatformServices | None = None


def get_platform() -> PlatformServices:
    global _platform
    if _platform is not None:
        return _platform

    if sys.platform == "win32":
        from vo_takes.platform.windows import WindowsPlatformServices

        _platform = WindowsPlatformServices()
    elif sys.platform == "darwin":
        from vo_takes.platform.macos import MacOSPlatformServices

        _platform = MacOSPlatformServices()
    else:
        _platform = LinuxPlatformServices()

    return _platform
