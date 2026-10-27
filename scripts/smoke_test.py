#!/usr/bin/env python3
"""Automated smoke test for VO Quick Takes MVP acceptance checklist."""

from __future__ import annotations

import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def ok(label: str) -> None:
    print(f"  PASS  {label}")


def fail(label: str, detail: str = "") -> None:
    msg = f"  FAIL  {label}"
    if detail:
        msg += f" — {detail}"
    print(msg)
    raise SystemExit(1)


def main() -> int:
    print("VO Quick Takes — smoke test\n")

    print("[1] App launch time")
    t0 = time.perf_counter()
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv)
    from vo_takes.config import Settings
    from vo_takes.ui.main_window import AppState, MainWindow

    settings = Settings.load()
    settings.open_save_folder_on_launch = False
    settings.confirm_before_overwrite = False
    window = MainWindow(settings)
    window.show()
    app.processEvents()
    elapsed = time.perf_counter() - t0
    if elapsed >= 2.0:
        fail("App launch", f"{elapsed:.2f}s (target < 2s)")
    ok(f"Main window ready in {elapsed:.2f}s")

    print("\n[2] Input level monitor")
    if window.state != AppState.MONITORING:
        fail("Monitoring state on launch")
    if not window.level_monitor.is_active:
        fail("Level monitor not active")
    time.sleep(0.3)
    app.processEvents()
    peak = window.level_monitor.read_peak()
    ok(f"Level monitor active (peak sample={peak:.4f})")

    print("\n[3–4] Record / stop and auto-save")
    device_index = window._recording_device_index()

    window._start_recording()
    app.processEvents()
    if window.state != AppState.RECORDING:
        fail("Did not enter recording state")
    time.sleep(0.8)
    window._stop_recording()
    app.processEvents()
    if window.state != AppState.MONITORING:
        fail("Did not return to monitoring after stop")

    takes = window.session.list_takes()
    if not takes:
        fail("No take saved after recording")
    latest = takes[0]
    if not latest.path.exists():
        fail("Take file missing on disk")
    info = sf.info(latest.path)
    if info.samplerate != settings.sample_rate:
        fail("Sample rate", f"expected {settings.sample_rate}, got {info.samplerate}")
    expected_subtype = "PCM_24" if settings.bit_depth == 24 else "PCM_16"
    if info.subtype != expected_subtype:
        fail("Bit depth", f"expected {expected_subtype}, got {info.subtype}")
    if info.duration < 0.3:
        fail("Recording duration too short", f"{info.duration:.2f}s")
    ok(f"Saved {latest.name} ({info.duration:.1f}s)")

    print("\n[5] Playback")
    window._play_take_path(latest.path)
    deadline = time.time() + 10
    while time.time() < deadline:
        app.processEvents()
        if not window.player.is_playing and window.state == AppState.MONITORING:
            break
        time.sleep(0.05)
    else:
        window.player.stop()
        app.processEvents()
        fail("Playback did not finish within 10s")
    if window.state != AppState.MONITORING:
        fail("Did not return to monitoring after playback")
    ok("Playback completed without crash")

    print("\n[6] Delete take")
    count_before = len(window.session.list_takes())
    path = latest.path
    window.session.delete_take(latest)
    window._refresh_take_list()
    if path.exists():
        fail("Take file still exists after delete")
    if len(window.session.list_takes()) != count_before - 1:
        fail("Take list count after delete")
    ok("Take deleted from disk and list")

    print("\n[7] Settings persistence")
    original_device = settings.device_index
    original_root = settings.output_root
    original_last_session = settings.last_session_dir
    test_root = tempfile.mkdtemp(prefix="vo-smoke-")
    try:
        saved_device = device_index
        settings.device_index = saved_device
        settings.output_root = test_root
        settings.last_session_dir = None
        settings.save()

        reloaded = Settings.load()
        if reloaded.device_index != saved_device:
            fail("device_index not persisted")
        if reloaded.output_root != test_root:
            fail("output_root not persisted")
        ok(f"Settings persisted (device={saved_device})")
    finally:
        shutil.rmtree(test_root, ignore_errors=True)
        settings.device_index = original_device
        settings.output_root = original_root
        settings.last_session_dir = original_last_session
        settings.save()

    print("\n[8] Record / playback state switching")
    window._start_recording()
    time.sleep(0.4)
    window._stop_recording()
    app.processEvents()
    takes = window.session.list_takes()
    if not takes:
        fail("Second take not saved")
    window._play_take_path(takes[0].path)
    deadline = time.time() + 10
    while time.time() < deadline:
        app.processEvents()
        if not window.player.is_playing and window.state == AppState.MONITORING:
            break
        time.sleep(0.05)
    window._start_recording()
    time.sleep(0.3)
    window._stop_recording()
    app.processEvents()
    if len(window.session.list_takes()) < 2:
        fail("Third take not saved after record/play cycle")
    ok("Record → play → record cycle completed")

    print("\n[9] Space hotkey wiring")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    if window.state == AppState.RECORDING:
        window._stop_recording()
        app.processEvents()

    window.activateWindow()
    QTest.keyClick(window, Qt.Key.Key_Space)
    app.processEvents()
    if window.state != AppState.RECORDING:
        fail("Space did not start recording")
    QTest.keyClick(window, Qt.Key.Key_Space)
    app.processEvents()
    if window.state != AppState.MONITORING:
        fail("Space did not stop recording")
    ok("Space toggles record/stop")

    window.close()
    app.processEvents()

    print("\nAll smoke tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
