"""
# BioOCT behind the scenes

BioOCT is a napari plugin for quantitative analysis of 3D optical coherence tomography (OCT) images.
Image processing is performed by a set of core functions, which are wrapped in napari widgets for intuitive use.

## Processing functions

The functions are the backbone of BioOCT's image processing.
They work with image data in the form of NumPy arrays.
Each function usually
1. takes one or more image array as input,
2. together with a set of parameters,
3. performs a processing task, and
4. returns an output array, or performs other actions such as saving a file.

Either jump to the

**full function reference: `bio_oct.functions.functions`**

or directly to a specific function:

| Functions |
|---|
| **Define a region of interest**<br>`bio_oct.functions.functions.define_roi` |
| **Median filter**<br>`bio_oct.functions.functions.median_filter` |
| **Gaussian filter**<br>`bio_oct.functions.functions.gaussian_filter` |
| **Sobel edge filter**<br>`bio_oct.functions.functions.sobel_filter` |
| **Locate a surface**<br>`bio_oct.functions.functions.locate_surface` |
| **Remove small objects**<br>`bio_oct.functions.functions.remove_small_objects` |
| **Interpolate gaps**<br>`bio_oct.functions.functions.interpolate_gaps` |
| **Zero out an area**<br>`bio_oct.functions.functions.zero_out_area` |
| **Replace a reflection**<br>`bio_oct.functions.functions.replace_reflection` |
| **Align image to substratum**<br>`bio_oct.functions.functions.untilt` |
| **Enhance contrast**<br>`bio_oct.functions.functions.enhance_contrast` |
| **Threshold an image**<br>`bio_oct.functions.functions.threshold` |
| **Export as TIFF**<br>`bio_oct.functions.functions.export_to_tiff` |
| **Export as NIfTI**<br>`bio_oct.functions.functions.export_to_nifti` |
| **Create a height map**<br>`bio_oct.functions.functions.create_height_map` |
| **Create a biovolume map**<br>`bio_oct.functions.functions.create_bv_map` |
| **Calculate metrics**<br>`bio_oct.functions.functions.calculate_metrics` |

## Widgets

BioOCT's widgets provide an intuitive interface for processing OCT
images by wrapping the underlying functions in a user-friendly format.

Generally, a widget combines the following tasks:
- Collect user inputs, such as image layers, options, and parameters.
- Validate and preprocess the inputs if necessary.
- Execute the corresponding core function with the provided inputs.
- Format and pass the results back to napari for visualization.
- Handle layer metadata, such as naming, colors, and affine matrices.
- Record a processing step if recording is enabled via the Pipeline Manager.

## Reproducibility

Replaying a pipeline.yaml file directly calls the processing functions with the recorded parameters.
Since it imitates the same sequence of operations based on exact parameters,
the results are reproducible and consistent with the original processing session.
"""

#  Register funcions in the REGISTRY upon plugin loading
from .functions import functions  # noqa: F401
