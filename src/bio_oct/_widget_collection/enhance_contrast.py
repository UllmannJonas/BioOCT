from typing import TYPE_CHECKING

from numpy import asarray
from qtpy.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .._shared_utility import copy_layer_properties, derive_name
from ..functions import functions as fn
from ._widget_helpers import _get_napari_image_class, _run_and_record_action

if TYPE_CHECKING:
    import napari.viewer


class EnhanceContrastWidget(QWidget):
    def __init__(self, viewer: "napari.viewer.Viewer", parent=None):
        super().__init__(parent)
        self.viewer = viewer

        self.image_label = QLabel("Image:")
        self.image_combo = QComboBox()
        self.image_combo.setMinimumWidth(160)
        self.image_combo.addItem("None")
        self._refresh_image_combo()

        image_row = QHBoxLayout()
        image_row.addWidget(self.image_label)
        image_row.addWidget(self.image_combo, stretch=1)

        self.method_label = QLabel("Method:")
        self.method_combo = QComboBox()
        self.method_combo.addItems(("gamma", "clip", "clahe"))

        method_row = QHBoxLayout()
        method_row.addWidget(self.method_label)
        method_row.addWidget(self.method_combo, stretch=1)

        self.gamma_spin = QDoubleSpinBox()
        self.gamma_spin.setRange(0.1, 99.99)
        self.gamma_spin.setSingleStep(0.1)
        self.gamma_spin.setValue(1.0)
        self.gamma_row = self._parameter_row(
            "Gamma:",
            self.gamma_spin,
            "Gamma value for nonlinear brightness adjustment.",
        )

        self.clip_low_pct_spin = QDoubleSpinBox()
        self.clip_low_pct_spin.setRange(0.0, 100.0)
        self.clip_low_pct_spin.setSingleStep(0.1)
        self.clip_low_pct_spin.setValue(1.0)
        self.clip_low_pct_row = self._parameter_row(
            "Clip Low [%]:",
            self.clip_low_pct_spin,
            "Lower histogram percentile to clip for contrast stretching.",
        )

        self.clip_high_pct_spin = QDoubleSpinBox()
        self.clip_high_pct_spin.setRange(0.0, 100.0)
        self.clip_high_pct_spin.setSingleStep(0.1)
        self.clip_high_pct_spin.setValue(99.0)
        self.clip_high_pct_row = self._parameter_row(
            "Clip High [%]:",
            self.clip_high_pct_spin,
            "Upper histogram percentile to clip for contrast stretching.",
        )

        self.clahe_clip_limit_spin = QDoubleSpinBox()
        self.clahe_clip_limit_spin.setRange(0.1, 10.0)
        self.clahe_clip_limit_spin.setSingleStep(0.1)
        self.clahe_clip_limit_spin.setValue(2.0)
        self.clahe_clip_limit_row = self._parameter_row(
            "CLAHE Clip Limit:",
            self.clahe_clip_limit_spin,
            "Larger values increase local contrast but may amplify noise.",
        )

        self.clahe_tile_size_spin = QSpinBox()
        self.clahe_tile_size_spin.setRange(1, 64)
        self.clahe_tile_size_spin.setValue(8)
        self.clahe_tile_size_row = self._parameter_row(
            "CLAHE Tile Size:",
            self.clahe_tile_size_spin,
            "Size of local regions for CLAHE. Smaller tiles increase local detail.",
        )

        self.parameters_group = QGroupBox("Method-specific parameters")
        parameters_layout = QVBoxLayout()
        parameters_layout.addWidget(self.clip_low_pct_row)
        parameters_layout.addWidget(self.clip_high_pct_row)
        parameters_layout.addWidget(self.clahe_clip_limit_row)
        parameters_layout.addWidget(self.clahe_tile_size_row)
        self.parameters_group.setLayout(parameters_layout)

        self.apply_btn = QPushButton("Enhance Contrast")

        layout = QVBoxLayout()
        layout.addLayout(image_row)
        layout.addLayout(method_row)
        layout.addWidget(self.gamma_row)
        layout.addWidget(self.parameters_group)
        layout.addWidget(self.apply_btn)
        layout.addStretch()
        self.setLayout(layout)

        viewer.layers.events.inserted.connect(self._refresh_image_combo)
        viewer.layers.events.removed.connect(self._refresh_image_combo)
        self.method_combo.currentTextChanged.connect(self._on_method_changed)
        self.apply_btn.clicked.connect(self._on_apply)

        self._on_method_changed(self.method_combo.currentText())

    @staticmethod
    def _parameter_row(label: str, control: QWidget, tooltip: str) -> QWidget:
        row = QWidget()
        row_layout = QHBoxLayout()
        row_layout.addWidget(QLabel(label))
        row_layout.addWidget(control)
        row.setLayout(row_layout)
        row.setToolTip(tooltip)
        control.setToolTip(tooltip)
        return row

    def _refresh_image_combo(self, _event=None):
        current = self.image_combo.currentText()
        self.image_combo.blockSignals(True)
        self.image_combo.clear()
        self.image_combo.addItem("None")
        for layer in self.viewer.layers:
            if isinstance(layer, _get_napari_image_class()):
                self.image_combo.addItem(layer.name)
        index = self.image_combo.findText(current)
        self.image_combo.setCurrentIndex(max(index, 0))
        self.image_combo.blockSignals(False)

    def _on_method_changed(self, method: str):
        self.gamma_row.setVisible(method == "gamma")
        self.clip_low_pct_row.setVisible(method == "clip")
        self.clip_high_pct_row.setVisible(method == "clip")
        self.clahe_clip_limit_row.setVisible(method == "clahe")
        self.clahe_tile_size_row.setVisible(method == "clahe")
        self.parameters_group.setVisible(method in ("clip", "clahe"))

    def _get_selected_image_layer(self):
        name = self.image_combo.currentText()
        if not name or name == "None":
            return None
        try:
            layer = self.viewer.layers[name]
            return layer if isinstance(layer, _get_napari_image_class()) else None
        except KeyError:
            return None

    def _on_apply(self):
        image_layer = self._get_selected_image_layer()
        if image_layer is None:
            return

        method = self.method_combo.currentText()
        params: dict[str, str | float | int] = {"method": method}
        if method == "gamma":
            params["gamma"] = self.gamma_spin.value()
        elif method == "clip":
            params["clip_low_pct"] = self.clip_low_pct_spin.value()
            params["clip_high_pct"] = self.clip_high_pct_spin.value()
        elif method == "clahe":
            params["clahe_clip_limit"] = self.clahe_clip_limit_spin.value()
            params["clahe_tile_size"] = self.clahe_tile_size_spin.value()

        output_name = derive_name(image_layer.name, "enhanced")
        data = _run_and_record_action(
            func=fn.enhance_contrast,
            inputs={"image": asarray(image_layer.data)},
            input_layers={"image": image_layer.name},
            output_layer=output_name,
            params=params,
        )

        existing = [layer.name for layer in self.viewer.layers]
        if output_name in existing:
            output_layer = self.viewer.layers[output_name]
            output_layer.data = data
            output_layer.refresh()
        else:
            self.viewer.add_image(
                data,
                name=output_name,
                **copy_layer_properties(image_layer, include_opacity=True),
            )
