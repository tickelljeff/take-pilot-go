"""Audio device enumeration and validation."""

from __future__ import annotations

from dataclasses import dataclass

import sounddevice as sd

VIRTUAL_DEVICE_NAMES = frozenset({"pipewire", "default"})


@dataclass(frozen=True)
class AudioDevice:
    index: int
    name: str
    max_input_channels: int
    max_output_channels: int
    default_samplerate: float

    @property
    def label(self) -> str:
        return f"{self.name} ({self.index})"


def is_virtual_device(name: str) -> bool:
    return name.strip().lower() in VIRTUAL_DEVICE_NAMES


def is_monitor_source(name: str) -> bool:
    lowered = name.lower()
    return "monitor" in lowered or "loopback" in lowered


def _query_devices() -> list[dict]:
    return list(sd.query_devices())


def list_input_devices() -> list[AudioDevice]:
    devices: list[AudioDevice] = []
    for index, info in enumerate(_query_devices()):
        name = info["name"]
        if info["max_input_channels"] > 0 and not is_monitor_source(name):
            devices.append(
                AudioDevice(
                    index=index,
                    name=name,
                    max_input_channels=int(info["max_input_channels"]),
                    max_output_channels=int(info["max_output_channels"]),
                    default_samplerate=float(info["default_samplerate"]),
                )
            )
    return devices


def list_output_devices() -> list[AudioDevice]:
    devices: list[AudioDevice] = []
    for index, info in enumerate(_query_devices()):
        name = info["name"]
        if info["max_output_channels"] > 0 and not is_monitor_source(name):
            devices.append(
                AudioDevice(
                    index=index,
                    name=name,
                    max_input_channels=int(info["max_input_channels"]),
                    max_output_channels=int(info["max_output_channels"]),
                    default_samplerate=float(info["default_samplerate"]),
                )
            )
    return devices


def resolve_device_index(preferred: int | None) -> int:
    devices = list_input_devices()
    if not devices:
        raise RuntimeError("No input devices found.")

    if preferred is not None:
        for device in devices:
            if device.index == preferred:
                return device.index

    try:
        default = sd.default.device[0]
        if default is not None and int(default) >= 0:
            return int(default)
    except (TypeError, ValueError, IndexError):
        pass

    return devices[0].index


def resolve_output_device_index(
    preferred: int | None,
    recording_device_index: int | None = None,
) -> int | None:
    devices = list_output_devices()
    if not devices:
        return None

    if preferred is not None:
        for device in devices:
            if device.index == preferred:
                return device.index

    if _recording_uses_virtual_device(recording_device_index):
        virtual_output = default_output_device_index()
        if virtual_output is not None:
            return virtual_output

    paired = _paired_hardware_output(recording_device_index)
    if paired is not None:
        return paired

    virtual_output = default_output_device_index()
    if virtual_output is not None:
        return virtual_output

    hardware = _preferred_hardware_output(None)
    if hardware is not None:
        return hardware

    return devices[0].index


def default_output_device_index() -> int | None:
    try:
        default = sd.default.device[1]
        if default is not None and int(default) >= 0:
            return int(default)
    except (TypeError, ValueError, IndexError):
        pass

    for device in list_output_devices():
        if is_virtual_device(device.name):
            return device.index
    return None


def playback_device_candidates(preferred: int | None) -> list[int | None]:
    candidates: list[int | None] = []
    seen: set[int | None] = set()

    def add(device_index: int | None) -> None:
        if device_index in seen:
            return
        seen.add(device_index)
        candidates.append(device_index)

    add(preferred)
    add(default_output_device_index())
    add(None)
    return candidates


def _recording_uses_virtual_device(recording_device_index: int | None) -> bool:
    if recording_device_index is None:
        return True
    try:
        name = str(sd.query_devices(recording_device_index)["name"])
    except Exception:
        return True
    return is_virtual_device(name)


def output_channels_for_device(device_index: int | None, source_channels: int = 1) -> int:
    if device_index is None:
        return 2 if source_channels == 1 else source_channels

    info = sd.query_devices(device_index)
    max_output = int(info["max_output_channels"])
    if source_channels == 1:
        return 2 if max_output >= 2 else 1
    return min(source_channels, max_output)


def _paired_hardware_output(recording_device_index: int | None) -> int | None:
    if recording_device_index is None:
        return None

    recording_name = str(sd.query_devices(recording_device_index)["name"]).lower()
    if is_virtual_device(recording_name):
        recording_name = _infer_capture_interface_name() or recording_name

    tokens = _interface_tokens(recording_name)
    if not tokens:
        return None

    candidates = [
        device
        for device in list_output_devices()
        if not is_virtual_device(device.name)
        and int(device.max_output_channels) > 0
        and _interfaces_match(tokens, device.name)
    ]
    if not candidates:
        return None

    return max(candidates, key=_output_device_priority).index


def _infer_capture_interface_name() -> str | None:
    try:
        from vo_takes.platform import get_platform

        return get_platform().default_capture_interface_name()
    except Exception:
        return None


def _interface_tokens(name: str) -> set[str]:
    lowered = name.lower()
    tokens: set[str] = set()
    for token in ("scarlett", "focusrite", "solo", "usb audio"):
        if token in lowered:
            tokens.add(token)
    return tokens


def _interfaces_match(tokens: set[str], device_name: str) -> bool:
    lowered = device_name.lower()
    return any(token in lowered for token in tokens)


def _preferred_hardware_output(preferred: int | None) -> int | None:
    if preferred is not None:
        info = sd.query_devices(preferred)
        name = str(info["name"])
        if not is_monitor_source(name) and int(info["max_output_channels"]) > 0:
            if not is_virtual_device(name):
                return preferred

    candidates = [
        device
        for device in list_output_devices()
        if not is_virtual_device(device.name)
    ]
    if not candidates:
        return None

    return max(candidates, key=_output_device_priority).index


def _output_device_priority(device: AudioDevice) -> int:
    name = device.name.lower()
    if any(token in name for token in ("scarlett", "focusrite", "usb audio")):
        return 4
    if "usb" in name:
        return 3
    if "analog" in name or "pch" in name:
        return 2
    if "hdmi" in name:
        return 0
    return 1


def get_input_device(index: int) -> AudioDevice:
    for device in list_input_devices():
        if device.index == index:
            return device
    raise RuntimeError(f"Input device {index} is no longer available.")
