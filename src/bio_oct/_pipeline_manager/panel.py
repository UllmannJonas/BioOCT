from pathlib import Path
from typing import TYPE_CHECKING

import yaml
from qtpy.QtGui import QFont
from qtpy.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ._recorder import recorder

if TYPE_CHECKING:
    import napari.viewer


def get_panel():
    return panel


class PipelineManager(QWidget):
    """Provide a graphical interface for recording and replaying pipelines.

    The panel can record processing steps, show the pipeline as YAML, and save
    or load pipeline files. It also lets users replay a pipeline on one viewer
    layer or in batch across OCT files, with options for choosing the output
    folder.
    """

    def __init__(self, viewer: "napari.viewer.Viewer", parent=None):
        """Create the pipeline manager panel for a napari viewer.

        **Note:** Use this panel only with a single napari viewer instance,
        as it relies on a global panel singleton to manage the pipeline recorder.
        Using it with multiple viewers will lead to unexpected behavior.

        Args:
            viewer (napari.viewer.Viewer): The napari viewer whose layers are
                available for single-layer replay and whose OCT data is used
                when replaying pipelines.
            parent (QWidget | None, optional): Parent Qt widget that owns this
                panel. Leave as ``None`` to create the panel without a parent.
                Defaults to ``None``.
        """
        super().__init__(parent)
        self._viewer = viewer
        global panel
        panel = self

        # --- Record Toggle ---
        self.record_toggle = QCheckBox("Record Pipeline")
        self.record_toggle.toggled.connect(self._on_toggle)

        # --- YAML Live-View ---
        self.text_view = QPlainTextEdit()
        self.text_view.setFont(QFont("Courier New", 8))
        self.text_view.setReadOnly(True)

        # --- IO Buttons ---
        self.save_btn = QPushButton("💾 Save")
        self.load_btn = QPushButton("📂 Load")
        self.save_btn.clicked.connect(self._on_save)
        self.load_btn.clicked.connect(self._on_load)

        io_row = QHBoxLayout()
        io_row.addWidget(self.load_btn)
        io_row.addWidget(self.save_btn)

        # --- Edit Buttons ---
        self.pop_btn = QPushButton("↩ Delete Last")
        self.clear_btn = QPushButton("🗑 Clear")
        self.pop_btn.clicked.connect(self._on_pop)
        self.clear_btn.clicked.connect(self._on_clear)

        edit_row = QHBoxLayout()
        edit_row.addWidget(self.pop_btn)
        edit_row.addWidget(self.clear_btn)

        # --- Single Replay ---
        single_group = QGroupBox("Single Replay")
        single_layout = QVBoxLayout()

        self.layer_label = QLabel("Apply to:")
        self.layer_combo = QComboBox()
        self.layer_combo.setMinimumWidth(160)
        self._refresh_layer_combo()
        # Keep combo up to date when new layers are added/removed in viewer
        viewer.layers.events.inserted.connect(self._refresh_layer_combo)
        viewer.layers.events.removed.connect(self._refresh_layer_combo)

        layer_row = QHBoxLayout()
        layer_row.addWidget(self.layer_label)
        layer_row.addWidget(self.layer_combo, stretch=1)

        self.replay_single_btn = QPushButton("▶ Replay Single")
        self.replay_single_btn.clicked.connect(self._on_replay_single)

        single_layout.addLayout(layer_row)
        single_layout.addWidget(self.replay_single_btn)
        single_group.setLayout(single_layout)

        # --- Batch Replay ---
        batch_group = QGroupBox("Batch Replay")
        batch_layout = QVBoxLayout()

        self.batch_folder_edit = QLineEdit()
        self.batch_folder_edit.setPlaceholderText("No folder selected...")
        self.batch_folder_edit.setReadOnly(True)
        self.batch_browse_btn = QPushButton("📁 Browse")
        self.batch_browse_btn.clicked.connect(self._on_batch_browse)

        folder_row = QHBoxLayout()
        folder_row.addWidget(self.batch_folder_edit, stretch=1)
        folder_row.addWidget(self.batch_browse_btn)

        self.replay_batch_btn = QPushButton("▶▶ Replay Batch")
        self.replay_batch_btn.clicked.connect(self._on_replay_batch)
        self.batch_progress_label = QLabel("Batch progress")
        self.batch_progress = QProgressBar()
        self.batch_progress.setRange(0, 1)

        # --- Optional Replay Output Folder ---
        output_group = QGroupBox("Replay Output")
        output_layout = QVBoxLayout()

        self.output_folder_edit = QLineEdit()
        self.output_folder_edit.setPlaceholderText("Dataset source folder (default)")
        self.output_folder_edit.setReadOnly(True)

        self.output_folder_browse_btn = QPushButton("📁 Browse")
        self.output_folder_browse_btn.clicked.connect(self._on_output_folder_browse)
        self.output_folder_clear_btn = QPushButton("Use default")
        self.output_folder_clear_btn.clicked.connect(self.output_folder_edit.clear)
        self.output_folder_clear_btn.setEnabled(False)
        self.output_folder_edit.textChanged.connect(
            lambda text: self.output_folder_clear_btn.setEnabled(bool(text))
        )

        btn_row = QHBoxLayout()
        btn_row.addWidget(self.output_folder_browse_btn)
        btn_row.addWidget(self.output_folder_clear_btn)

        output_layout.addWidget(self.output_folder_edit)
        output_layout.addLayout(btn_row)
        output_group.setLayout(output_layout)

        batch_layout.addLayout(folder_row)
        batch_layout.addWidget(self.replay_batch_btn)
        batch_layout.addWidget(self.batch_progress_label)
        batch_layout.addWidget(self.batch_progress)
        batch_group.setLayout(batch_layout)

        # --- Full Layout ---
        layout = QVBoxLayout()
        layout.addWidget(self.record_toggle)
        layout.addWidget(self.text_view)
        layout.addLayout(io_row)
        layout.addLayout(edit_row)
        layout.addWidget(output_group)
        layout.addWidget(single_group)
        layout.addWidget(batch_group)
        self.setLayout(layout)

    # --- Functions ---
    def _refresh_layer_combo(self, _event=None):
        """Put all current viewer layer names in Dropdown Menu."""
        current = self.layer_combo.currentText()
        self.layer_combo.blockSignals(True)
        self.layer_combo.clear()
        for layer in self._viewer.layers:
            self.layer_combo.addItem(layer.name)
        # Restore previous selection if still available
        idx = self.layer_combo.findText(current)
        if idx >= 0:
            self.layer_combo.setCurrentIndex(idx)
        self.layer_combo.blockSignals(False)

    def _on_toggle(self, checked: bool):
        recorder.active = checked

    def refresh(self):
        """@private"""
        self.text_view.setPlainText(
            yaml.dump(
                {"pipeline": recorder.steps},
                allow_unicode=True,
                sort_keys=False,
            )
        )

    def _on_pop(self):
        if recorder.steps:
            recorder.steps.pop()
            for i, step in enumerate(recorder.steps):
                step["step"] = i + 1
        self.refresh()

    def _on_clear(self):
        recorder.clear()
        self.refresh()

    def _on_save(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Pipeline", "", "YAML (*.yaml)"
        )
        if path:
            recorder.save(path)

    def _on_load(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load Pipeline", "", "YAML (*.yaml)"
        )
        if path:
            try:
                recorder.load(path)
            except (OSError, TypeError, ValueError, yaml.YAMLError) as exc:
                QMessageBox.warning(self, "Invalid pipeline", str(exc))
                return
            self.refresh()

    def _on_replay_single(self):
        from ._replay import PipelineDryRunError, replay_pipeline

        base_layer = self.layer_combo.currentText() or None
        try:
            replay_pipeline(
                recorder,
                self._viewer,
                base_layer_name=base_layer,
                output_folder=self._selected_output_folder(),
            )
        except PipelineDryRunError as exc:
            QMessageBox.warning(self, "Invalid pipeline", str(exc))
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid output folder", str(exc))

    def _on_batch_browse(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder with .oct Files")
        if folder:
            self.batch_folder_edit.setText(folder)

    def _on_output_folder_browse(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Replay Output Folder")
        if folder:
            self.output_folder_edit.setText(folder)

    def _selected_output_folder(self) -> Path | None:
        folder = self.output_folder_edit.text().strip()
        return Path(folder) if folder else None

    def _on_replay_batch(self):
        from ._replay import PipelineDryRunError, replay_on_batch

        folder_str = self.batch_folder_edit.text().strip()
        if not folder_str:
            return
        try:
            replay_on_batch(
                recorder,
                self._viewer,
                Path(folder_str),
                output_folder=self._selected_output_folder(),
                on_progress=self._on_batch_progress,
            )
        except PipelineDryRunError as exc:
            QMessageBox.warning(self, "Invalid pipeline", str(exc))
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid output folder", str(exc))

    def _on_batch_progress(self, completed: int, total: int, current_file: Path | None):
        self.batch_progress.setRange(0, max(total, 1))
        self.batch_progress.setValue(completed)
        if current_file is None:
            self.batch_progress_label.setText(
                "No .oct files found." if total == 0 else "Preparing batch..."
            )
        else:
            self.batch_progress_label.setText(
                f"❱ {current_file.name} ({completed}/{total})"
            )


panel = None
