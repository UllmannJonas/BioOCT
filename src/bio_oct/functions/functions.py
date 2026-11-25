"""## Processing functions"""

from __future__ import annotations

# python native imports
from pathlib import Path
from typing import Literal

import numpy as np

# local imports
from .._shared_utility import THRESHOLD_METHODS
from ._function_helpers import (
    _calc_bv_map,
    _calc_height_map,
    _calc_metrics,
    _convert_to_8bit,
    _get_color_id,
    _is_same_shape,
    _is_uint8,
    _map_coords_to3D,
    _plot_bv_map,
    _plot_height_map,
    _roi_to_volume,
    _save_or_append_metrics,
    _threshold_methods,
    _threshold_values,
    _untilt,
)
from ._registry import register, store_roi_metadata


@register(output="image", after=store_roi_metadata)
def define_roi(
    image: np.ndarray,
    roi_corner_points: list[tuple[int, int]] | np.ndarray,
) -> np.ndarray:
    """Create a 3D region of interest (ROI) in an OCT image.

    The four corner points outline a 4-point polygon in the top-down view of the
    image. The ROI extends through the full axial depth, so it selects the same
    area in every depth slice. Image values inside the ROI are preserved; values
    outside it are set to zero. This can be used to focus later analysis on a
    selected part of the image.

    Args:
        image (np.ndarray): A 3D OCT image with axes ordered as B-scans, axial depth, and
            lateral position.
        roi_corner_points (list[tuple[int, int]] | np.ndarray): Exactly four ``(b_scan, lateral)`` voxel-index pairs
            that define the ROI boundary. List the corners in order around the
            4-point polygon. A list of pairs or a NumPy array is accepted.

    Returns:
        np.ndarray: A new image with the same shape and data type as ``image``. Values
        inside the ROI match the input image; all other values are zero.

    Raises:
        ValueError: If ``roi_corner_points`` does not contain exactly four
            coordinate pairs.
    """

    mask3d = _roi_to_volume(roi_corner_points, shape=image.shape)

    roi_image = np.where(mask3d, image, 0).astype(image.dtype)

    return roi_image


@register(output="image")
def median_filter(image: np.ndarray, kernel_size: int = 1) -> np.ndarray:
    """Applies a Median filter to an image.

    A Median filter works by replacing each pixel value with the median
    value of the neighboring pixels defined by the kernel size. This has the
    effect of smoothing the image while preserving edges, since the replacement-value
    is dependent on the local pixel intensity values.
    The median filter is applied to each B-scan (2D slice) of the
    OCT image independently.

    Args:
        image (np.ndarray): An OCT image.
        kernel_size (int, optional): The size of the kernel for median filtering.
            The kernel_size must be odd, since a single center pixel is required.
            A kernel size of 1 means no filtering is applied. Larger kernel sizes will
            result in more smoothing of the image, which can help reduce noise but
            may also blur fine details.
            Defaults to 1.

    Returns:
        np.ndarray: The median-filtered image data.
    """

    import cv2

    _is_uint8(image)

    filtered = np.empty_like(image)
    for b_scan in range(image.shape[0]):
        filtered[b_scan, :, :] = cv2.medianBlur(image[b_scan, :, :], kernel_size)
    return filtered


@register(output="image")
def gaussian_filter(image: np.ndarray, sigma: float = 0.0) -> np.ndarray:
    """Apply a Gaussian filter to an image.

    A Gaussian filter works by convolving the image with a Gaussian kernel
    (normal distribution curve). This has the effect of smoothing the image
    independent of local pixel intensity values.
    The Gaussian filter is applied to each B-scan (2D slice) of the
    OCT image independently.

    Args:
        image (np.ndarray): An OCT image.
        sigma (float, optional): The standard deviation for the Gaussian kernel.
            The standard deviation controls the amount of smoothing applied to the
            image data. A sigma of 0 means no smoothing is applied.
            A larger sigma results in more smoothing.
            Defaults to 0.0.

    Returns:
        np.ndarray: The Gaussian-filtered image data.
    """

    import cv2

    _is_uint8(image)

    filtered = np.empty_like(image)
    for b_scan in range(image.shape[0]):
        filtered[b_scan, :, :] = cv2.GaussianBlur(
            image[b_scan, :, :], ksize=(0, 0), sigmaX=sigma, sigmaY=sigma
        )
    return filtered


@register(output="image")
def sobel_filter(image: np.ndarray) -> np.ndarray:
    """Apply a Sobel filter to an image.

    The Sobel filter is used to detect edges inthe image, which can be
    useful for identifying boundaries between different structures in
    the OCT image. It works by calculating the gradient (first derivative)
    of the image intensity data, highlighting areas where the intensity changes
    rapidly. It is applied only in the axial direction (vertical), based on the
    assumption that the most relevant edges in OCT images are oriented horizontally.
    The sobel filter is applied to each B-scan (2D slice) of the
    OCT image independently.

    Args:
        image (np.ndarray): An OCT image.

    Returns:
        np.ndarray: The sobel-filtered image data.
    """

    import cv2

    _is_uint8(image)

    magnitude = np.zeros_like(image, dtype=np.float32)
    for b_scan in range(image.shape[0]):
        sobel_axial = cv2.Sobel(
            image[b_scan, :, :], ddepth=cv2.CV_32F, dx=0, dy=1, ksize=3
        )
        magnitude[b_scan, :, :] = np.abs(sobel_axial)

    magnitude = _convert_to_8bit(magnitude)
    return magnitude


@register(output="labels")
def locate_surface(
    image: np.ndarray,
    upper_bound: int,
    lower_bound: int,
    axial_offset: int = 0,
    color_id: int = 1,
) -> np.ndarray:
    """Locate a horizontal surface based on maximum intensity within a specified search window.

    Within the OCT image data, for every A-scan (vertical column of pixels),
    the function searches for the pixel with the maximum intensity value
    inside the specified vertical range (between ``upper_bound`` and ``lower_bound``).

    Args:
        image (np.ndarray): An OCT image.
        upper_bound (int): The upper bound of the search window.
        lower_bound (int): The lower bound of the search window.
        axial_offset (int, optional): The offset applied to the search results in the axial direction. Defaults to 0.
        color_id (int, optional): The color ID for the located surface.
            Used for layer rendering in napari. Defaults to 1.

    Raises:
        ValueError: If the upper bound is not less than the lower bound.
        ValueError: If the search window is out of bounds.

    Returns:
        np.ndarray: The located surface mapped to an empty 3D array of the
            same shape as ``image`` for correct spatial visualization in napari.
    """

    ymin = upper_bound
    ymax = lower_bound

    if ymin >= ymax:
        raise ValueError(f"ymin must be less than ymax.\nymin={ymin}\nymax={ymax}")
    if ymin < 0 or ymax > image.shape[1]:
        raise ValueError("Index out of bounds.")

    search = image[:, ymin:ymax, :]
    valid = np.any(search > 0, axis=1)  # Exclude A-scans with no signal in search area

    y_coords = np.argmax(search, axis=1)
    y_coords = y_coords + ymin + axial_offset

    return _map_coords_to3D(y_coords, image.shape, color_id, valid=valid)


@register(output="labels")
def remove_small_objects(labels: np.ndarray, max_object_size: int = 0) -> np.ndarray:
    """Remove small connected regions from a label image.

    The image is treated as a binary mask and processed one B-scan at a time.
    Connected regions up to the selected pixel-size limit are removed. This can
    clean isolated specks from a segmentation before measurement. The foreground
    label value is preserved in the result.

    Args:
        labels (np.ndarray): A 3D binary label image with axes ordered as
            B-scans, axial depth, and lateral position.
        max_object_size (int, optional): Maximum connected-region size in pixels
            to remove. A value of 0 leaves the image unchanged. Defaults to 0.

    Returns:
        np.ndarray: The cleaned label image, with the same shape as ``labels``.

    Raises:
        ValueError: If ``labels`` is not a binary image.
    """
    from skimage import morphology

    color_id = _get_color_id(labels)

    b_scans = labels.shape[0]
    bool_image = labels.astype(bool)
    output = np.empty_like(labels, dtype=bool)

    for bscan in range(b_scans):
        output[bscan, :, :] = morphology.remove_small_objects(
            bool_image[bscan, :, :], max_size=max_object_size, connectivity=2
        )

    output = output.astype(np.uint8) * color_id
    return output


@register(output="labels", context=("roi_corner_points",))
def interpolate_gaps(
    surface: np.ndarray,
    roi_corner_points: list[tuple[int, int]] | np.ndarray | None = None,
) -> np.ndarray:
    """Fill missing points in a surface-coordinate label image.

    For each B-scan and lateral position, the function reads the axial position
    marked by the input labels. It estimates missing positions by linear
    interpolation across the B-scan and lateral axes, using nearest points where
    linear interpolation cannot provide a value (e.g. near the edges of the image). When corner points are supplied,
    interpolation is limited to the area inside that top-down ROI; otherwise it
    covers the full image. This is useful for completing an incomplete surface
    before using it as a representation of a boundary.

    Args:
        surface (np.ndarray): A 3D label image containing the known surface
            coordinates.
        roi_corner_points (list[tuple[int, int]] | np.ndarray | None, optional):
            Four ``(b_scan, lateral)`` voxel-index pairs defining an ROI. Missing
            coordinates are filled only within this area. If ``None``, the full
            image is used. Defaults to ``None``.

    Returns:
        np.ndarray: A 3D label image containing the original and interpolated
            surface coordinates. Positions outside a supplied ROI remain zero.

    Raises:
        ValueError: If ``surface`` is not a binary label image, no surface
            coordinates are available in the selected area, or the ROI does not
            contain exactly four coordinate pairs.
    """
    from scipy.interpolate import griddata

    color_id = _get_color_id(surface)
    shape_3D = surface.shape

    """
    # ! 2D support, needs testing after v0.4.0
    # 2D case (single B-scan): griddata needs at least 2 points in different positions
    # to triangulate — with shape[0]==1 we only have a 1D problem (lateral axis only),
    # so we use 1D linear interpolation via numpy instead.
    if shape_3D[0] == 1:
        surface_1d = np.argmax(surface[0], axis=0).astype(np.float32)  # (lateral,)
        has_signal = np.any(surface[0] > 0, axis=0)                    # (lateral,)
        gaps = ~has_signal

        if not has_signal.any():
            raise ValueError(
                "No surface points available for interpolation. "
                "Ensure the layer contains coordinate labels inside the ROI."
            )

        if gaps.any():
            x = np.arange(shape_3D[2])
            surface_1d[gaps] = np.interp(x[gaps], x[has_signal], surface_1d[has_signal])

        surface_2D = surface_1d[np.newaxis, :]  # (1, lateral)
        return _map_coords_to3D(surface_2D, shape_3D, color_id, valid=has_signal[np.newaxis, :])
    """

    if roi_corner_points is not None:
        pts = np.asarray(roi_corner_points, dtype=np.int32)
        roi_mask = _roi_to_volume(pts, shape=shape_3D)
        in_roi = np.any(roi_mask, axis=1)  # only include A-scans in ROI
    else:
        in_roi = np.ones((shape_3D[0], shape_3D[2]), dtype=bool)  # include all A-scans

    src_mask = in_roi & np.any(surface > 0, axis=1)  # all points with labels inside roi
    gaps_to_fill = in_roi & ~np.any(
        surface > 0, axis=1
    )  # all points without labels inside roi

    surface_2D = np.argmax(surface, axis=1).astype(np.float32)  # hight coordinates
    surface_2D[~in_roi] = np.nan  # ~ means "not"
    surface_2D[gaps_to_fill] = np.nan

    src_points = np.column_stack(np.where(src_mask))
    values = surface_2D[src_mask]

    if src_points.shape[0] == 0:
        raise ValueError(
            "No surface points available for interpolation. "
            "Ensure the layer contains coordinate labels inside the ROI."
        )

    if not np.any(gaps_to_fill):
        return _map_coords_to3D(surface_2D, shape_3D, color_id, valid=src_mask)

    gap_points = np.column_stack(np.where(gaps_to_fill))
    filled = griddata(src_points, values, gap_points, method="linear")

    if np.isnan(filled).any():
        nearest = griddata(src_points, values, gap_points, method="nearest")
        filled[np.isnan(filled)] = nearest[np.isnan(filled)]

    gap_rows, gap_cols = np.where(gaps_to_fill)
    surface_2D[gap_rows, gap_cols] = filled

    return _map_coords_to3D(surface_2D, shape_3D, color_id, valid=in_roi)


@register(output="image")
def zero_out_area(
    image: np.ndarray, surface_coords: np.ndarray, direction: Literal["above", "below"]
) -> np.ndarray:
    """Replace image values with zeros above or below a boundary.

    The axial position of the surface is read at each B-scan and lateral
    position. Depending on ``direction``, values above or below (including the surface itself)
    that position are set to zero. The opposite side is retained. This can remove
    signal outside a region of interest relative to a detected interface.

    Args:
        image (np.ndarray): A 3D OCT image with axes ordered as B-scans, axial
            depth, and lateral position.
        surface_coords (np.ndarray): A surface-coordinate label image with the
            same shape as ``image``.
        direction (Literal["above", "below"]): Which side of the surface to
            zero. ``"above"`` zeros the surface and smaller axial indices;
            ``"below"`` zeros the surface and larger axial indices.

    Returns:
        np.ndarray: A copy of ``image`` with the selected side of the surface
            set to zero.

    Raises:
        ValueError: If ``image`` and ``surface_coords`` have different shapes.
    """
    _is_same_shape(image, surface_coords)

    yy = np.arange(image.shape[1])  # Create a range for y-coordinates
    yy = yy.reshape(1, -1, 1)  # Reshape to ensure it can be broadcasted

    surface = np.argmax(surface_coords, axis=1)

    copy = image.copy()

    if direction == "below":
        # Set pixels below and equal to the coords to zero
        copy[yy >= surface[:, np.newaxis, :]] = 0
    elif direction == "above":
        # Set pixels above and equal to the coords to zero
        copy[yy <= surface[:, np.newaxis, :]] = 0

    return copy


@register(output="image")
def replace_reflection(
    image: np.ndarray,
    reflection: np.ndarray,
    axial_padding: int = 1,
    axial_offset: int = 5,
) -> np.ndarray:
    """Replace a reflection band with nearby image data.

    The reflection labels identify an axial position for each B-scan and lateral
    position. Values within ``axial_padding`` pixels of that position are
    replaced with values sampled from ``axial_offset`` pixels farther along the axial
    direction. This can eliminate a strong reflection while retaining
    nearby signal. Sampling positions at the image boundary are clipped to the
    available axial range.

    Args:
        image (np.ndarray): A 3D OCT image with axes ordered as B-scans, axial
            depth, and lateral position.
        reflection (np.ndarray): A label image marking the reflection location,
            with the same shape as ``image``.
        axial_padding (int, optional): Width above and below the reflection in pixels to
            replace. Defaults to 1.
        axial_offset (int, optional): Distance in axial pixels from the
            reflection band to the replacement samples. It must be greater than
            ``2 * axial_padding + 1`` so the sampling and replacement regions do
            not overlap. Defaults to 5.

    Returns:
        np.ndarray: A copy of ``image`` with the reflection band replaced.

    Raises:
        ValueError: If the input shapes differ or if ``axial_offset`` is not
            greater than ``2 * axial_padding + 1``.
    """
    _is_same_shape(image, reflection)

    if (axial_padding * 2 + 1) >= axial_offset:
        raise ValueError(
            "Offset must be at least padding*2 + 1 to avoid overlap of replacement area."
        )

    result = image.copy()

    reflection_surface = np.argmax(reflection, axis=1)

    z_coords, x_coords = np.meshgrid(
        np.arange(image.shape[0]), np.arange(image.shape[2]), indexing="ij"
    )

    for shift in range(-axial_padding, axial_padding + 1):
        source_y = np.clip(
            reflection_surface + axial_offset + shift, 0, image.shape[1] - 1
        )
        target_y = np.clip(reflection_surface + shift, 0, image.shape[1] - 1)
        result[z_coords, target_y, x_coords] = image[z_coords, source_y, x_coords]

    return result


@register(output="image")
def untilt(image: np.ndarray, substratum_coords: np.ndarray | None) -> np.ndarray:
    """Align the image relative to the traced substratum.

    Each A-scan is shifted according to the axial position of its substratum
    label so the resulting substratum is aligned horizontally at the bottom
    of the image. This can reduce
    the effect of a sloping or uneven substratum when comparing biofilm
    measurements. If no substratum is supplied, the input image is returned
    unchanged.
    **Caution:** This function alters the position of image data, breaking
    the spatial relationship to the original image data, making it unusable for
    machine learning training data. **It should be used only for visualization purposes.**

    Args:
        image (np.ndarray): A 3D image with axes ordered as B-scans, axial depth,
            and lateral position.
        substratum_coords (np.ndarray | None): A label image marking the
            substratum, with the same shape as ``image``. If ``None``, no
            alignment is performed.

    Returns:
        np.ndarray: The aligned image, with the same shape and data type as
            ``image``.

    Raises:
        ValueError: If ``substratum_coords`` and ``image`` have different shapes.
    """
    return _untilt(image, substratum_coords)


@register(output="image")
def enhance_contrast(
    image: np.ndarray,
    method: Literal["gamma", "clip", "clahe"],
    gamma: float = 1.0,
    clip_low_pct: float = 1.0,  # 1%
    clip_high_pct: float = 99.0,  # 99%
    clahe_clip_limit: float = 2.0,
    clahe_tile_size: int = 8,
) -> np.ndarray:
    """Enhance contrast in an OCT image.

    Choose one of three methods: gamma correction adjusts brightness
    nonlinearly, percentile clipping stretches the intensity range, or CLAHE
    enhances local contrast in each B-scan. Higher contrast helps with visualization,
    and - more importantly - separates histogram peaks, resulting in better thresholding.

    Args:
        image (np.ndarray): A 3D OCT image.
        method (Literal["gamma", "clip", "clahe"]): Contrast adjustment method.
        gamma (float, optional): Brightness-curve exponent used by ``"gamma"``.
            Values below 1 brighten the image; values above 1 darken it; setting it to 1 leaves the image unchanged.
            Defaults to 1.0.
        clip_low_pct (float, optional): Lower intensity percentile used by
            ``"clip"`` as the black point. Defaults to 1.0.
        clip_high_pct (float, optional): Upper intensity percentile used by
            ``"clip"`` as the white point. Defaults to 99.0.
        clahe_clip_limit (float, optional): Contrast limit used by ``"clahe"``
            to control local histogram enhancement. Defaults to 2.0.
        clahe_tile_size (int, optional): Width and height in pixels of the
            square tiles used by ``"clahe"``. Defaults to 8.

    Returns:
        np.ndarray: The contrast-adjusted image, with the same shape as
            ``image``.

    Raises:
        ValueError: If ``image`` is not 8-bit unsigned integer data, or if the
            clipping percentiles do not produce a valid intensity range.
    """
    import cv2

    _is_uint8(image)

    copy = image.copy()
    b_scans = copy.shape[0]

    if method == "gamma":
        # Zero doesnt get scaled so no need to handle it
        # Create LookUpTable for gamma correction
        table = np.array(
            [((i / 255.0) ** gamma) * 255 for i in range(256)], dtype=np.uint8
        )
        # Apply LUT slice by slice
        for bscan in range(b_scans):
            copy[bscan] = cv2.LUT(copy[bscan], table)

    elif method == "clip":
        # ignore zero values for percentile calc
        hist = np.bincount(image.ravel(), minlength=256)
        hist[0] = 0
        cumulative = np.cumsum(hist)
        total = cumulative[-1]

        low = int(np.searchsorted(cumulative, total * (clip_low_pct / 100.0)))
        high = int(np.searchsorted(cumulative, total * (clip_high_pct / 100.0)))
        if high <= low:
            raise ValueError(
                f"Invalid clip percentiles: low={clip_low_pct}, high={clip_high_pct}. "
                "Ensure that low < high and that the image has sufficient dynamic range."
            )

        lut = (
            np.clip((np.arange(256, dtype=np.float32) - low) / (high - low), 0, 1) * 255
        )
        lut = lut.astype(np.uint8)
        lut[0] = 0

        return lut[image]

    elif method == "clahe":
        clahe = cv2.createCLAHE(
            clipLimit=clahe_clip_limit, tileGridSize=(clahe_tile_size, clahe_tile_size)
        )
        for bscan in range(b_scans):
            copy[bscan] = clahe.apply(copy[bscan])

    return _convert_to_8bit(copy)


@register(output="labels")
def threshold(
    image: np.ndarray,
    method: str,  # choices set in THRESHOLD_METHODS
    manual_threshold: int = 128,
    ignore_black: bool = True,
    ignore_white: bool = True,
    color_id: int = 9,
) -> np.ndarray:
    """Convert image intensities into a binary label image.

    The selected threshold method determines which intensities are classified as biofilm/scaling:
    All pixels strictly greater than the threshold receive ``color_id`` and all
    others receive zero. ``"manual"`` uses the supplied threshold directly;
    automatic methods calculate a threshold from the image data. The ignore options
    affect the values used to calculate an automatic threshold.

    Args:
        image (np.ndarray): An OCT image to classify.
        method (str): Threshold method: ``"manual"``, ``"otsu"``, ``"yen"``,
            ``"li"``, ``"mean"``, ``"isodata"``, or ``"triangle"``.
        manual_threshold (int, optional): Intensity threshold used when
            ``method`` is ``"manual"``. Defaults to 128.
        ignore_black (bool, optional): Exclude zero-valued pixels when
            calculating an automatic threshold. Defaults to ``True``.
        ignore_white (bool, optional): Exclude maximum-valued pixels when
            calculating an automatic threshold. Defaults to ``True``.
        color_id (int, optional): Nonzero label value assigned to foreground
            pixels. Used for color rendering in napari. Defaults to 9 (yellow).

    Returns:
        np.ndarray: A 3D label image with the same shape as ``image`` and values
            of zero or ``color_id``.

    Raises:
        ValueError: If ``method`` is unknown, or if the image data type is not
            supported for the selected automatic threshold settings.
    """
    if method == "manual":
        t = float(manual_threshold)
        binary = (image > t).astype(np.uint8)
        return binary * color_id

    if method not in THRESHOLD_METHODS:
        raise ValueError(f"Unknown threshold method: {method}")

    values = _threshold_values(image, ignore_black, ignore_white)
    t = float(_threshold_methods()[method](values))
    binary = (image.copy() > t).astype(np.uint8)
    return binary * color_id


@register(output=None)
def export_to_tiff(image: np.ndarray, spacing: np.ndarray, path: Path) -> None:
    """Save an image volume as an ImageJ-compatible TIFF file.

    The voxel data and spatial calibration are written to a TIFF, with the
    lateral and axial pixel resolutions and B-scan spacing stored in the
    metadata. If the requested path already exists, a numbered suffix is added
    rather than overwriting the existing file.

    Args:
        image (np.ndarray): A 3D image volume with axes ordered as B-scans,
            axial depth, and lateral position.
        spacing (np.ndarray): Voxel spacing in millimetres, ordered as
            B-scan, axial, and lateral spacing.
        path (Path): Destination file path, ending in ``.tiff``.

    Returns:
        None: The image is written to disk.
    """
    import tifffile as tiff

    bscans_spacing = spacing[0] * 1000.0
    lateral_res = 1.0 / (spacing[2] * 1000)
    axial_res = 1.0 / (spacing[1] * 1000)

    dims = 3
    direction = np.eye(3)
    origin = np.zeros(3)
    affine = np.eye(4)
    affine[:dims, :dims] = direction @ np.diag(spacing)
    affine[:dims, dims] = origin

    dir = path.parent
    filename = path.stem

    i = 1
    while path.exists():
        path = dir / f"{filename}_{i}.tiff"
        i += 1

    tiff.imwrite(
        str(path),
        data=image,
        imagej=True,
        resolution=(lateral_res, axial_res),
        metadata={
            "spacing": bscans_spacing,  # for b_scans axis
            "unit": "um",  # for all data
            "affine": affine.tolist(),
        },
    )


@register(output=None)
def export_to_nifti(
    image: np.ndarray,
    affine: np.ndarray | None = None,
    path: Path | None = None,
    *,
    scale: np.ndarray | list[float] | tuple[float, ...] | None = None,
) -> None:
    """Save an image volume as a NIfTI file.

    The image data and affine transform describing its voxel geometry are
    stored in the NIfTI file. Supply ``scale`` for new exports, or ``affine``
    to replay legacy pipelines. If the requested path already exists, a
    numbered suffix is added rather than overwriting it.

    Args:
        image (np.ndarray): A 3D image volume to save.
        affine (np.ndarray | None): A legacy 4 by 4 transform mapping voxel
            coordinates to physical coordinates.
        path (Path | None): Destination file path, ending in ``.nii.gz``.
        scale (np.ndarray | list[float] | tuple[float, ...] | None): Scale
            for each of the 3 image axes.

    Returns:
        None: The image is written to disk.
    """
    from medvol import MedVol

    if path is None:
        raise TypeError("path is required")
    if affine is not None and scale is not None:
        raise ValueError("Supply either affine or scale, not both")
    if affine is None:
        if scale is None:
            raise ValueError("Either affine or scale is required")
        scale_values = np.asarray(scale)
        if scale_values.shape != (3,):
            raise ValueError(
                f"Expected a 3-element scale for 3D data, got {scale_values.shape}"
            )
        affine = np.eye(4)
        # 3D images are assumed scale-only: no rotation or translation.
        affine[:3, :3] = np.diag(scale_values)

    # remove .gz so that path.stem works correctly
    tmp_path = Path(str(path).replace(".gz", ""))

    dir = tmp_path.parent
    filename = tmp_path.stem

    i = 1
    while path.exists():
        path = dir / f"{filename}_{i}.nii.gz"
        i += 1

    nifti = MedVol(image, affine=affine)  # type: ignore
    nifti.save(path)


@register(output=None)
def create_height_map(
    segmentation: np.ndarray,
    substratum: np.ndarray | None = None,
    spacing: np.ndarray | None = None,
    max_height_um: int = 0,
    colorbar: bool = False,
    scalebar: bool = False,
    preview: bool = False,
    axes: bool = False,
    path: Path | None = None,
) -> None:
    """Display or save a height map of a segmentation.

    The height at each B-scan and lateral position is calculated from the
    segmentation, optionally relative to a substratum. When voxel
    spacing is supplied, heights are expressed in micrometres; otherwise they
    remain in pixels. The result is shown as a preview or saved as a high-
    resolution TIFF plot. This map helps visualize how biofilm height varies
    across the imaged surface. For e.g., biofilms, it is used to represent the bulk-biofilm boundary height.

    Args:
        segmentation (np.ndarray): A 3D binary segmentation with axes ordered as
            B-scans, axial depth, and lateral position.
        substratum (np.ndarray | None, optional): Optional label image marking
            the substratum used to align the segmentation before measuring.
            Defaults to ``None``.
        spacing (np.ndarray | None, optional): Voxel spacing in millimetres,
            ordered as B-scan, axial, and lateral spacing. Defaults to ``None``.
        max_height_um (int, optional): Upper limit for the height-map plot scale
            in micrometres. Useful for normalizing the display range for a given data set. Defaults to 0.
        colorbar (bool, optional): Whether to show a height colorbar. Defaults
            to ``False``.
        scalebar (bool, optional): Whether to show a 1 mm scale bar. It is shown
            only when spacing is available. Defaults to ``False``.
        preview (bool, optional): If ``True``, display the plot instead of
            saving it. Defaults to ``False``.
        axes (bool, optional): Whether to label the plot axes. Axis labels are
            shown only when spacing is available. Defaults to ``False``.
        path (Path | None, optional): Destination TIFF path when ``preview`` is
            ``False``. A numbered suffix is added if the path already exists.
            Defaults to ``None``.

    Returns:
        None: The plot is displayed or saved to disk.

    Raises:
        ValueError: If ``segmentation`` is not binary, the substratum shape
            differs from the segmentation, or saving is requested without a
            ``path``.
    """
    import matplotlib.pyplot as plt

    height_map = _calc_height_map(
        binary=segmentation,
        substratum=substratum,
        axial_spacing=spacing[1] if spacing is not None else None,
    )

    fig = _plot_height_map(
        height_map=height_map,
        spacing=spacing,
        max_h=max_height_um,
        colorbar=colorbar,
        scalebar=scalebar,
        axes=axes,
    )

    if preview:
        fig.set_dpi(300)
        plt.show(block=False)
    else:
        if path is None:
            raise ValueError("path must be provided if preview is not selected.")

        dir = path.parent
        filename = path.stem  # includes _Hmap
        i = 1
        while path.exists():
            path = dir / f"{filename}_{i}.tiff"
            i += 1
        fig.savefig(path, dpi=1200)


@register(output=None)
def create_bv_map(
    segmentation: np.ndarray,
    substratum: np.ndarray | None = None,
    spacing: np.ndarray | None = None,
    max_height_um: int = 0,
    colorbar: bool = False,
    scalebar: bool = False,
    preview: bool = False,
    axes: bool = False,
    path: Path | None = None,
) -> None:
    """Display or save a biovolume-thickness map of a segmented layer.

    The number of segmented voxels along each A-scan is calculated, optionally
    after aligning the segmentation to a substratum. When voxel spacing is
    supplied, the values are converted to micrometres. The resulting map is
    shown as a preview or saved as a high-resolution TIFF plot. This plot represents
    the spatial distribution of biovolume across the imaged surface.

    Args:
        segmentation (np.ndarray): A 3D binary segmentation with axes ordered as
            B-scans, axial depth, and lateral position.
        substratum (np.ndarray | None, optional): Optional label image marking
            the substratum used to align the segmentation before measuring.
            Defaults to ``None``.
        spacing (np.ndarray | None, optional): Voxel spacing in millimetres,
            ordered as B-scan, axial, and lateral spacing. Defaults to ``None``.
        max_height_um (int, optional): Upper limit for the map's plot scale in
            micrometres. Useful for normalizing the display range for a given data set. Defaults to 0.
        colorbar (bool, optional): Whether to show a thickness colorbar.
            Defaults to ``False``.
        scalebar (bool, optional): Whether to show a 1 mm scale bar. It is shown
            only when spacing is available. Defaults to ``False``.
        preview (bool, optional): If ``True``, display the plot instead of
            saving it. Defaults to ``False``.
        axes (bool, optional): Whether to label the plot axes. Axis labels are
            shown only when spacing is available. Defaults to ``False``.
        path (Path | None, optional): Destination TIFF path when ``preview`` is
            ``False``. A numbered suffix is added if the path already exists.
            Defaults to ``None``.

    Returns:
        None: The plot is displayed or saved to disk.

    Raises:
        ValueError: If ``segmentation`` is not binary, the substratum shape
            differs from the segmentation, or saving is requested without a
            ``path``.
    """
    import matplotlib.pyplot as plt

    bv_map = _calc_bv_map(
        binary=segmentation,
        substratum=substratum,
        spacing=spacing if spacing is not None else None,
    )

    fig = _plot_bv_map(
        bv_map,
        spacing=spacing,
        max_h=max_height_um,
        colorbar=colorbar,
        scalebar=scalebar,
        axes=axes,
    )

    if preview:
        fig.set_dpi(300)
        plt.show(block=False)
    else:
        if path is None:
            raise ValueError("path must be provided if preview is not selected.")

        dir = path.parent
        filename = path.stem  # includes BVmap
        i = 1
        while path.exists():
            path = dir / f"{filename}_{i}.tiff"
            i += 1
        fig.savefig(path, dpi=1200)


@register(
    output=None,
    context=("layername", "roi_corner_points"),
)
def calculate_metrics(
    segmentation: np.ndarray,
    layername: str,
    path: Path,
    spacing: np.ndarray,
    substratum: np.ndarray | None = None,
    roi_corner_points: list[tuple[int, int]] | np.ndarray | None = None,
) -> None:
    """Calculate segmentation metrics and save them to a CSV file.

    The function measures area, dense and porous biovolume, coverage, height,
    and surface roughness from a binary segmentation. Optional substratum labels
    provide a reference for aligning the measurements, and optional ROI corners
    restrict them to a selected top-down area. The results are saved as a row in
    a semicolon-separated CSV file; if that file already exists, the row is
    appended.

    Args:
        segmentation (np.ndarray): A 3D binary segmentation with axes ordered as
            B-scans, axial depth, and lateral position.
        layername (str): Name of the segmented layer, recorded with its metrics.
        path (Path): Destination CSV file. Existing metric rows are preserved
            and the new result is appended.
        spacing (np.ndarray): Voxel spacing in millimetres, ordered as
            B-scan, axial, and lateral spacing.
        substratum (np.ndarray | None, optional): Optional label image marking
            the substratum, used to align measurements. Defaults to ``None``.
        roi_corner_points (list[tuple[int, int]] | np.ndarray | None, optional):
            Four ``(b_scan, lateral)`` voxel-index pairs defining the area to
            measure. If ``None``, the whole image is measured. Defaults to
            ``None``.

    Returns:
        None: The metrics are written to ``path``.

    Raises:
        ValueError: If the segmentation is not binary, the substratum shape
            differs from the segmentation, the ROI contains no A-scans, or the
            ROI does not contain exactly four coordinate pairs, or the existing
            CSV columns do not match the metrics being written.
    """
    results = _calc_metrics(
        segmentation,
        layername,
        spacing,
        substratum,
        roi_corner_points=roi_corner_points,
    )

    _save_or_append_metrics(results, path)
