"""Settings dialog."""

from __future__ import annotations

import copy
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QShowEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from vo_takes.audio.devices import (
    list_input_devices,
    list_output_devices,
    resolve_device_index,
    resolve_output_device_index,
)
from vo_takes.audio.recorder import Recorder
from vo_takes.config import (
    BIT_DEPTH_OPTIONS,
    DEFAULT_CLIENT_NAME,
    DEFAULT_PROJECT_NAME,
    GAIN_OPTIONS_DB,
    SAMPLE_RATE_OPTIONS,
    Settings,
    filename_preview,
    normalize_bit_depth,
    normalize_channels,
    normalize_input_gain_db,
    normalize_sample_rate,
    sanitize_client_name,
    sanitize_folder_name,
)
from vo_takes.session.clients import (
    ClientPathConflictError,
    create_client_dir,
    client_path_is_file,
    find_client_dir,
    is_client_folder_under_root,
)
from vo_takes.session.layout import session_date_str

_MAX_LENGTH_CONTROL_HEIGHT = 34
_MAX_LENGTH_SECONDS_STYLE = """
QFrame#maxLengthSecondsFrame {
    background-color: #2b2b2b;
    border: 1px solid #404040;
    border-radius: 4px;
}
QSpinBox#maxLengthSpin {
    background-color: transparent;
    border: none;
    padding: 4px 8px;
    min-height: 0;
}
QPushButton#maxLengthStepUp, QPushButton#maxLengthStepDown {
    color: #ffffff;
    font-weight: bold;
    font-size: 14px;
    background-color: #454545;
    border: none;
    border-left: 1px solid #404040;
    border-radius: 0;
    padding: 0;
    margin: 0;
}
QPushButton#maxLengthStepUp:hover, QPushButton#maxLengthStepDown:hover {
    background-color: #5a5a5a;
}
QPushButton#maxLengthStepUp:pressed, QPushButton#maxLengthStepDown:pressed {
    background-color: #353535;
}
QPushButton#maxLengthStepUp {
    border-bottom: 1px solid #404040;
}
"""


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(520)
        self._original = settings
        self._draft = copy.deepcopy(settings)
        self._content_container: QWidget | None = None
        self._scroll: QScrollArea | None = None
        self._buttons: QDialogButtonBox | None = None
        self._client_field_at_load = ""
        self._client_chosen_via_browse = False
        self._build_ui()
        self._load_values()
        self._fit_to_content()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._fit_to_content()

    def result_settings(self) -> Settings:
        return self._draft

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        container = QWidget()
        layout = QVBoxLayout(container)

        layout.addWidget(self._build_audio_group())
        layout.addWidget(self._build_recording_group())
        layout.addWidget(self._build_playback_group())
        layout.addWidget(self._build_general_group())

        scroll.setWidget(container)
        root.addWidget(scroll)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self._scroll = scroll
        self._content_container = container
        self._buttons = buttons

    def _fit_to_content(self) -> None:
        if self._content_container is None or self._scroll is None or self._buttons is None:
            return

        root_layout = self.layout()
        if root_layout is None:
            return

        self._content_container.adjustSize()
        content_size = self._content_container.sizeHint()
        buttons_size = self._buttons.sizeHint()
        margins = root_layout.contentsMargins()
        spacing = root_layout.spacing()

        width = max(
            520,
            content_size.width() + margins.left() + margins.right() + 32,
        )
        content_height = content_size.height()
        height = (
            content_height
            + buttons_size.height()
            + margins.top()
            + margins.bottom()
            + spacing
        )

        max_width = width
        max_height = height
        screen = QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            max_width = min(width, int(available.width() * 0.9))
            max_height = min(height, int(available.height() * 0.9))

        if height <= max_height:
            self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self._scroll.setMinimumHeight(content_height)
            self._scroll.setMaximumHeight(content_height)
            self.resize(max_width, height)
        else:
            scroll_height = max_height - (
                buttons_size.height() + margins.top() + margins.bottom() + spacing
            )
            self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            self._scroll.setMinimumHeight(scroll_height)
            self._scroll.setMaximumHeight(scroll_height)
            self.resize(max_width, max_height)

        self.setMinimumSize(min(520, max_width), min(height, max_height))
        self.setMaximumSize(max_width, max_height)

    def _build_audio_group(self) -> QGroupBox:
        group = QGroupBox("Audio")
        form = QFormLayout(group)

        self.input_device_combo = QComboBox()
        form.addRow("Recording Device:", self.input_device_combo)

        self.channel_combo = QComboBox()
        self.channel_combo.addItem("Mono", 1)
        self.channel_combo.addItem("Stereo", 2)
        form.addRow("Recording Channel:", self.channel_combo)

        self.sample_rate_combo = QComboBox()
        for rate in SAMPLE_RATE_OPTIONS:
            self.sample_rate_combo.addItem(f"{rate} Hz", rate)
        form.addRow("Sample Rate:", self.sample_rate_combo)

        self.bit_depth_combo = QComboBox()
        for depth in BIT_DEPTH_OPTIONS:
            self.bit_depth_combo.addItem(f"{depth}-bit", depth)
        form.addRow("Bit Depth:", self.bit_depth_combo)

        self.gain_combo = QComboBox()
        for gain_db in GAIN_OPTIONS_DB:
            label = "0 dB" if gain_db == 0 else f"+{gain_db} dB"
            self.gain_combo.addItem(label, gain_db)
        form.addRow("Input Gain:", self.gain_combo)

        self.test_button = QPushButton("Test Recording Device")
        self.test_button.clicked.connect(self._test_recording_device)
        form.addRow("", self.test_button)

        return group

    def _build_recording_group(self) -> QGroupBox:
        group = QGroupBox("Recording")
        form = QFormLayout(group)

        client_row = QHBoxLayout()
        self.client_name_edit = QLineEdit()
        self.client_name_edit.textChanged.connect(self._on_client_name_edited)
        client_row.addWidget(self.client_name_edit)
        client_browse_btn = QPushButton("Browse…")
        client_browse_btn.clicked.connect(self._browse_client_folder)
        client_row.addWidget(client_browse_btn)
        form.addRow("Client:", client_row)

        self.project_name_edit = QLineEdit()
        self.project_name_edit.textChanged.connect(self._update_filename_preview)
        form.addRow("Project:", self.project_name_edit)

        self.session_date_label = QLabel()
        self.session_date_label.setObjectName("sessionLabel")
        form.addRow("Session:", self.session_date_label)

        self.filename_preview_label = QLabel()
        self.filename_preview_label.setObjectName("sessionLabel")
        form.addRow("Filename Preview:", self.filename_preview_label)

        self.auto_increment_check = QCheckBox("Auto increment filenames")
        self.auto_increment_check.toggled.connect(self._update_filename_preview)
        form.addRow("", self.auto_increment_check)

        max_row = QHBoxLayout()
        max_row.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        max_row.setSpacing(8)
        self.max_length_mode_combo = QComboBox()
        self.max_length_mode_combo.addItem("Unlimited", 0)
        self.max_length_mode_combo.addItem("User Defined", 1)
        self.max_length_mode_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.max_length_mode_combo.setMinimumContentsLength(
            max(len(self.max_length_mode_combo.itemText(i)) for i in range(2))
        )
        self.max_length_mode_combo.setFixedHeight(_MAX_LENGTH_CONTROL_HEIGHT)
        self.max_length_mode_combo.currentIndexChanged.connect(self._on_max_length_mode_changed)
        max_row.addWidget(self.max_length_mode_combo)

        self.max_length_seconds_frame = QFrame()
        self.max_length_seconds_frame.setObjectName("maxLengthSecondsFrame")
        self.max_length_seconds_frame.setStyleSheet(_MAX_LENGTH_SECONDS_STYLE)
        self.max_length_seconds_frame.setFixedHeight(_MAX_LENGTH_CONTROL_HEIGHT)
        self.max_length_seconds_frame.setFixedWidth(132)

        seconds_layout = QHBoxLayout(self.max_length_seconds_frame)
        seconds_layout.setContentsMargins(0, 0, 0, 0)
        seconds_layout.setSpacing(0)

        self.max_length_spin = QSpinBox()
        self.max_length_spin.setObjectName("maxLengthSpin")
        self.max_length_spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.max_length_spin.setRange(1, 3600)
        self.max_length_spin.setSuffix(" sec")
        self.max_length_spin.setValue(300)
        self.max_length_spin.setFixedHeight(_MAX_LENGTH_CONTROL_HEIGHT)
        seconds_layout.addWidget(self.max_length_spin, 1)

        step_col = QVBoxLayout()
        step_col.setContentsMargins(0, 0, 0, 0)
        step_col.setSpacing(0)
        step_button_height = _MAX_LENGTH_CONTROL_HEIGHT // 2
        self.max_length_step_up = QPushButton("+")
        self.max_length_step_up.setObjectName("maxLengthStepUp")
        self.max_length_step_down = QPushButton("\u2212")
        self.max_length_step_down.setObjectName("maxLengthStepDown")
        for btn in (self.max_length_step_up, self.max_length_step_down):
            btn.setFixedWidth(26)
            btn.setFixedHeight(step_button_height)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.max_length_step_up.clicked.connect(self.max_length_spin.stepUp)
        self.max_length_step_down.clicked.connect(self.max_length_spin.stepDown)
        step_col.addWidget(self.max_length_step_up)
        step_col.addWidget(self.max_length_step_down)
        seconds_layout.addLayout(step_col)

        self.max_length_spin_slot = QWidget()
        spin_slot_layout = QHBoxLayout(self.max_length_spin_slot)
        spin_slot_layout.setContentsMargins(0, 0, 0, 0)
        spin_slot_layout.setSpacing(0)
        spin_slot_layout.addWidget(self.max_length_seconds_frame)
        self.max_length_spin_slot.setFixedHeight(_MAX_LENGTH_CONTROL_HEIGHT)
        self.max_length_spin_slot.setFixedWidth(132)

        max_row.addWidget(self.max_length_spin_slot)
        max_row.addStretch(1)
        form.addRow("Maximum Recording Length:", max_row)

        folder_row = QHBoxLayout()
        self.save_folder_edit = QLineEdit()
        folder_row.addWidget(self.save_folder_edit)
        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self._browse_save_folder)
        folder_row.addWidget(browse_btn)
        form.addRow("Recordings Root Folder:", folder_row)

        return group

    def _build_playback_group(self) -> QGroupBox:
        group = QGroupBox("Playback")
        form = QFormLayout(group)

        self.output_device_combo = QComboBox()
        form.addRow("Playback Device:", self.output_device_combo)

        return group

    def _build_general_group(self) -> QGroupBox:
        group = QGroupBox("General")
        form = QFormLayout(group)

        self.launch_startup_check = QCheckBox("Launch recorder on startup")
        form.addRow("", self.launch_startup_check)

        self.remember_project_check = QCheckBox("Remember last project")
        form.addRow("", self.remember_project_check)

        self.open_folder_check = QCheckBox("Open current client folder on exit")
        form.addRow("", self.open_folder_check)

        self.confirm_overwrite_check = QCheckBox("Confirm before overwriting files")
        form.addRow("", self.confirm_overwrite_check)

        self.show_logo_check = QCheckBox("Show logo on startup")
        form.addRow("", self.show_logo_check)

        return group

    def _load_values(self) -> None:
        self._populate_input_devices(self._draft.device_index)
        self._populate_output_devices(self._draft.playback_device_index)

        self._set_combo_data(self.channel_combo, normalize_channels(self._draft.recording_channels))
        self._set_combo_data(self.sample_rate_combo, normalize_sample_rate(self._draft.sample_rate))
        self._set_combo_data(self.bit_depth_combo, normalize_bit_depth(self._draft.bit_depth))
        self._set_combo_data(self.gain_combo, normalize_input_gain_db(self._draft.input_gain_db))

        self.save_folder_edit.setText(str(Path(self._draft.output_root).expanduser()))
        self.client_name_edit.blockSignals(True)
        self.client_name_edit.setText(self._draft.client_name)
        self.client_name_edit.blockSignals(False)
        self._client_field_at_load = self._draft.client_name
        self._client_chosen_via_browse = False
        self.project_name_edit.setText(self._draft.project_name)
        session_date = self._draft.session_date or session_date_str()
        self.session_date_label.setText(f"{session_date}  (automatic)")
        self.auto_increment_check.setChecked(self._draft.auto_increment_filenames)

        self.max_length_mode_combo.blockSignals(True)
        if self._draft.max_recording_seconds > 0:
            self.max_length_mode_combo.setCurrentIndex(1)
            self.max_length_spin.setValue(self._draft.max_recording_seconds)
        else:
            self.max_length_mode_combo.setCurrentIndex(0)
        self.max_length_mode_combo.blockSignals(False)
        self._apply_max_length_mode_visibility()

        self.launch_startup_check.setChecked(self._draft.launch_on_startup)
        self.remember_project_check.setChecked(self._draft.remember_last_project)
        self.open_folder_check.setChecked(self._draft.open_save_folder_on_exit)
        self.confirm_overwrite_check.setChecked(self._draft.confirm_before_overwrite)
        self.show_logo_check.setChecked(self._draft.show_logo_on_startup)

        self._update_filename_preview()

    def _populate_input_devices(self, preferred: int | None) -> None:
        self.input_device_combo.clear()
        self.input_device_combo.addItem("Default System Input", None)
        for device in list_input_devices():
            self.input_device_combo.addItem(device.label, device.index)

        if preferred is None:
            self.input_device_combo.setCurrentIndex(0)
            return

        for idx in range(self.input_device_combo.count()):
            if self.input_device_combo.itemData(idx) == preferred:
                self.input_device_combo.setCurrentIndex(idx)
                return

    def _populate_output_devices(self, preferred: int | None) -> None:
        self.output_device_combo.clear()
        self.output_device_combo.addItem("Default System Output", None)
        for device in list_output_devices():
            self.output_device_combo.addItem(device.label, device.index)

        if preferred is None:
            self.output_device_combo.setCurrentIndex(0)
            return

        for idx in range(self.output_device_combo.count()):
            if self.output_device_combo.itemData(idx) == preferred:
                self.output_device_combo.setCurrentIndex(idx)
                return

    def _set_combo_data(self, combo: QComboBox, value) -> None:
        for idx in range(combo.count()):
            if combo.itemData(idx) == value:
                combo.setCurrentIndex(idx)
                return

    def _on_max_length_mode_changed(self) -> None:
        self._apply_max_length_mode_visibility()

    def _apply_max_length_mode_visibility(self) -> None:
        user_defined = self.max_length_mode_combo.currentData() == 1
        self.max_length_seconds_frame.setVisible(user_defined)

    def _update_filename_preview(self) -> None:
        project_name = sanitize_folder_name(
            self.project_name_edit.text(),
            DEFAULT_PROJECT_NAME,
        )
        auto_increment = self.auto_increment_check.isChecked()
        preview = replace(
            self._draft,
            project_name=project_name,
            auto_increment_filenames=auto_increment,
        )
        self.filename_preview_label.setText(
            filename_preview(
                project_name,
                auto_increment,
            )
        )

    def _selected_gain_db(self) -> int:
        data = self.gain_combo.currentData()
        if data is not None:
            return normalize_input_gain_db(data)
        index = self.gain_combo.currentIndex()
        if 0 <= index < len(GAIN_OPTIONS_DB):
            return GAIN_OPTIONS_DB[index]
        return normalize_input_gain_db(None)

    def _browse_save_folder(self) -> None:
        current = Path(self.save_folder_edit.text()).expanduser()
        start = str(current if current.exists() else Path.home())
        folder = QFileDialog.getExistingDirectory(
            self,
            "Select Recordings Root Folder",
            start,
        )
        if folder:
            self.save_folder_edit.setText(folder)

    def _on_client_name_edited(self) -> None:
        self._client_chosen_via_browse = False

    def _recordings_root_path(self) -> Path:
        return Path(self.save_folder_edit.text().strip()).expanduser()

    def _browse_client_folder(self) -> None:
        root = self._recordings_root_path()
        if not root.is_dir():
            QMessageBox.warning(
                self,
                "Settings",
                "Set a valid Recordings Root Folder before choosing a client.",
            )
            return

        folder = QFileDialog.getExistingDirectory(
            self,
            "Select Client Folder",
            str(root),
            QFileDialog.Option.ShowDirsOnly | QFileDialog.Option.DontResolveSymlinks,
        )
        if not folder:
            return

        selected = Path(folder)
        if not is_client_folder_under_root(root, selected):
            QMessageBox.warning(
                self,
                "Settings",
                "Choose a client folder directly under the Recordings Root Folder "
                "(not a project or session folder).",
            )
            return

        self.client_name_edit.setText(selected.name)
        self._client_chosen_via_browse = True

    def _resolve_client_for_save(self, recordings_root: Path, client_input: str) -> str | None:
        """Return canonical client folder name, or None if the user cancelled."""
        client_name = sanitize_client_name(client_input)
        if not client_name:
            QMessageBox.warning(self, "Settings", "Client cannot be empty.")
            return None

        if client_path_is_file(recordings_root, client_name):
            QMessageBox.warning(
                self,
                "Settings",
                f'Cannot use "{client_name}": a file already exists at that path.',
            )
            return None

        existing = find_client_dir(recordings_root, client_name)
        if existing is not None:
            field_text = self.client_name_edit.text().strip()
            unchanged = field_text == self._client_field_at_load
            if not unchanged and not self._client_chosen_via_browse:
                reply = QMessageBox.question(
                    self,
                    "Client Exists",
                    f'Client folder "{existing.name}" already exists.\n'
                    "Use this existing client?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes,
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return None
            return existing.name

        try:
            created = create_client_dir(recordings_root, client_name)
        except ClientPathConflictError as exc:
            QMessageBox.warning(self, "Settings", str(exc))
            return None
        except OSError as exc:
            QMessageBox.critical(
                self,
                "Settings",
                f"Could not create client folder:\n{exc}",
            )
            return None
        return created.name

    def _test_recording_device(self) -> None:
        device_data = self.input_device_combo.currentData()
        try:
            device_index = (
                resolve_device_index(int(device_data))
                if device_data is not None
                else resolve_device_index(None)
            )
            channels = normalize_channels(self.channel_combo.currentData())
            sample_rate = normalize_sample_rate(self.sample_rate_combo.currentData())
            gain_db = normalize_input_gain_db(self.gain_combo.currentData())
        except RuntimeError as exc:
            QMessageBox.critical(self, "Test Recording Device", str(exc))
            return

        recorder = Recorder()
        self.test_button.setEnabled(False)
        try:
            recorder.start(
                device_index,
                sample_rate,
                channels=channels,
                gain_db=gain_db,
            )
            time.sleep(1.5)
            audio = recorder.stop()
        except Exception as exc:
            QMessageBox.critical(self, "Test Recording Device", f"Test failed: {exc}")
            return
        finally:
            self.test_button.setEnabled(True)

        if audio.size == 0:
            QMessageBox.warning(self, "Test Recording Device", "No audio was captured.")
            return

        peak = float(np.max(np.abs(audio)))
        QMessageBox.information(
            self,
            "Test Recording Device",
            f"Device test succeeded.\nPeak level: {peak * 100:.1f}%",
        )

    def _accept(self) -> None:
        save_folder = self.save_folder_edit.text().strip()
        if not save_folder:
            QMessageBox.warning(self, "Settings", "Recordings root folder cannot be empty.")
            return

        recordings_root = Path(save_folder).expanduser()
        client_name = self._resolve_client_for_save(
            recordings_root,
            self.client_name_edit.text(),
        )
        if client_name is None:
            return

        project_name = sanitize_folder_name(
            self.project_name_edit.text(),
            DEFAULT_PROJECT_NAME,
        )
        if not project_name:
            QMessageBox.warning(self, "Settings", "Project cannot be empty.")
            return

        max_seconds = (
            self.max_length_spin.value()
            if self.max_length_mode_combo.currentData() == 1
            else 0
        )

        self._draft = replace(
            self._draft,
            device_index=self.input_device_combo.currentData(),
            recording_channels=normalize_channels(self.channel_combo.currentData()),
            sample_rate=normalize_sample_rate(self.sample_rate_combo.currentData()),
            bit_depth=normalize_bit_depth(self.bit_depth_combo.currentData()),
            input_gain_db=self._selected_gain_db(),
            output_root=str(Path(save_folder).expanduser()),
            client_name=client_name,
            project_name=project_name,
            auto_increment_filenames=self.auto_increment_check.isChecked(),
            max_recording_seconds=max_seconds,
            playback_device_index=self.output_device_combo.currentData(),
            launch_on_startup=self.launch_startup_check.isChecked(),
            remember_last_project=self.remember_project_check.isChecked(),
            open_save_folder_on_exit=self.open_folder_check.isChecked(),
            confirm_before_overwrite=self.confirm_overwrite_check.isChecked(),
            show_logo_on_startup=self.show_logo_check.isChecked(),
        )
        self.accept()
