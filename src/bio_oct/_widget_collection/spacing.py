from typing import TYPE_CHECKING

import numpy as np
from magicgui import magic_factory

if TYPE_CHECKING:
    import napari.layers


@magic_factory(
    call_button="Set Spacing",
    layer={"label": "Layer"},
    spacing_bscans={
        "label": "B-Scan Spacing [mm]",
        "widget_type": "LineEdit",
    },
    spacing_axial={"label": "Axial Spacing [mm]", "widget_type": "LineEdit"},
    spacing_lateral={
        "label": "Lateral Spacing [mm]",
        "widget_type": "LineEdit",
    },
)
def set_spacing_widget(
    layer: "napari.layers.Layer",
    spacing_bscans: str,
    spacing_axial: str,
    spacing_lateral: str,
) -> None:
    spacing = np.asarray([spacing_bscans, spacing_axial, spacing_lateral], dtype=float)
    if not np.all(np.isfinite(spacing)) or np.any(spacing <= 0):
        raise ValueError("Spacing values must be finite and greater than zero.")

    layer.metadata["spacing"] = spacing.tolist()
    layer.scale = spacing
    layer.refresh()
