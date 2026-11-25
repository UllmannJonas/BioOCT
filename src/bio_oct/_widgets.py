"""Napari widget facade for the BioOCT plugin.

This module imports widget classes and factory callables that are
registered in the napari manifest. The goal is to keep the manifest entry points
centralized.
"""

# ruff: noqa: F401

from ._widget_collection._dev import expand_coords, print_metadata
from ._widget_collection.define_roi import DefineRoiWidget
from ._widget_collection.enhance_contrast import (
    EnhanceContrastWidget as enhance_contrast_widget,
)
from ._widget_collection.exports import export_to_nifti_widget, export_to_tiff_widget
from ._widget_collection.filters import (
    gaussian_filter_widget,
    median_filter_widget,
    remove_small_objects_widget,
    sobel_filter_widget,
)
from ._widget_collection.isolate import replace_reflection_widget, zero_out_area_widget
from ._widget_collection.locate_surface import (
    LocateSurfaceWidget,
    interpolate_gaps_widget,
)
from ._widget_collection.metrics import (
    calculate_metrics_widget,
    create_bv_map_widget,
    create_height_map_widget,
)
from ._widget_collection.spacing import set_spacing_widget
from ._widget_collection.threshold import ThresholdWidget
from ._widget_collection.visualize import untilt_widget
