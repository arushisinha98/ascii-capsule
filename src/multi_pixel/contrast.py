__all__ = ['make_external_circles', 'im_to_external_vectors', 'apply_directional_contrast']

import numpy as np

from .util import Circle, sample_circles

def make_external_circles(
    cell_shape: tuple[int, int], *, n_circles: int = 6
) -> tuple[list[Circle], list[list[int]]]:
    """
    Returns 10 external sampling circles (in padded-patch coordinates where the
    target cell occupies [cell_h:2*cell_h, cell_w:2*cell_w]) and the
    AFFECTING_EXTERNAL_INDICES mapping from each internal circle to the external
    circles that influence it.

    External circle layout (n=6):
         [0]    [1]          <- above cell
    [2]  [ 0 ] [ 1 ]  [3]  <- left/right, upper row
    [4]  [ 2 ] [ 3 ]  [5]  <- left/right, mid row
    [6]  [ 4 ] [ 5 ]  [7]  <- left/right, lower row
          [8]   [9]          <- below cell

    External circle layout (n=2):
        [0] [1]          <- above cell
    [2]  [ 0 ]  [3]  <- left/right, upper row
    [4]         [5]  <- left/right, mid row
    [6]  [ 1 ]  [7]  <- left/right, lower row
        [8] [9]          <- below cell

    Parameters
    ----------
    cell_shape : tuple[int, int]
        The shape of the character cell in pixels (cell_w, cell_h).
    n_circles : int, optional
        Number of internal sampling circles (2 or 6), by default 6.

    Returns
    -------
    tuple[list[Circle], list[list[int]]]
        A tuple containing the external circles and the affecting indices.
    """
    cell_w, cell_h = cell_shape
    mult = 1.2
    vadd = cell_h / (12 * mult)
    r = min(cell_h / 6.0, cell_w / 4.0) * mult

    # Match the x-positions from make_sampling_circles (staggered=True)
    x1 = mult * cell_w / 4
    x2 = cell_w - mult * cell_w / 4

    # Match the y-positions of internal circles (left column un-staggered, right staggered up)
    y_top_l = cell_h / 6
    y_top_r = cell_h / 6 - vadd
    y_mid_l = cell_h / 6 * 3
    y_mid_r = cell_h / 6 * 3 - vadd
    y_bot_l = cell_h / 6 * 5
    y_bot_r = cell_h / 6 * 5 - vadd

    # Origin of the target cell within the padded patch
    ox, oy = cell_w, cell_h

    ext_circles = [
        Circle(x=ox + x1,           y=oy - r,             r=r),  # 0: above, left x
        Circle(x=ox + x2,           y=oy - r,             r=r),  # 1: above, right x
        Circle(x=ox - r,            y=oy + y_top_l,       r=r),  # 2: left,  top y
        Circle(x=ox + cell_w + r,   y=oy + y_top_r,       r=r),  # 3: right, top y
        Circle(x=ox - r,            y=oy + y_mid_l,       r=r),  # 4: left,  mid y
        Circle(x=ox + cell_w + r,   y=oy + y_mid_r,       r=r),  # 5: right, mid y
        Circle(x=ox - r,            y=oy + y_bot_l,       r=r),  # 6: left,  bot y
        Circle(x=ox + cell_w + r,   y=oy + y_bot_r,       r=r),  # 7: right, bot y
        Circle(x=ox + x1,           y=oy + cell_h + r,    r=r),  # 8: below, left x
        Circle(x=ox + x2,           y=oy + cell_h + r,    r=r),  # 9: below, right x
    ]
    if n_circles == 6:
        affecting: list[list[int]] = [
            [0, 1, 2, 4],   # internal 0: top-left
            [0, 1, 3, 5],   # internal 1: top-right
            [2, 4, 6],      # internal 2: mid-left
            [3, 5, 7],      # internal 3: mid-right
            [4, 6, 8, 9],   # internal 4: bot-left
            [5, 7, 8, 9],   # internal 5: bot-right
        ]
    elif n_circles == 2:
        affecting: list[list[int]] = [
            [0, 1, 2, 3, 4, 5],   # internal 0: top-left
            [4, 5, 6, 7, 8, 9],   # internal 1: top-right
        ]
    return ext_circles, affecting


def im_to_external_vectors(
    im: np.ndarray,
    cell_shape: tuple[int, int],
    ext_circles: list[Circle],
) -> np.ndarray:
    """
    For every cell in the image, compute the 10-D external sampling vector by
    sampling circles placed in neighbouring cell regions.

    Returns an array of shape (num_cells_y, num_cells_x, 10).

    Parameters
    ----------
    im : np.ndarray
        Input image as a numpy array.
    cell_shape : tuple[int, int]
        The shape of each cell in the image (cell_w, cell_h).
    ext_circles : list[Circle]
        A list of Circle objects representing the external sampling circles.

    Returns
    -------
    np.ndarray
        An array of shape (num_cells_y, num_cells_x, 10) containing the external sampling vectors for each cell.
    """
    # Greyscale — same logic as slice_image
    if len(im.shape) > 2:
        if im.shape[2] == 4:
            im = im[:, :, :3]
        if im.shape[2] == 3:
            im = 0.2125 * im[:, :, 0] + 0.7154 * im[:, :, 1] + 0.0721 * im[:, :, 2]

    cell_w, cell_h = cell_shape
    h, w = im.shape
    num_cells_y = h // cell_h
    num_cells_x = w // cell_w

    # Same centre-crop as slice_image
    top  = (h - num_cells_y * cell_h) // 2
    left = (w - num_cells_x * cell_w) // 2
    im_cropped = im[top : top + num_cells_y * cell_h,
                    left : left + num_cells_x * cell_w]

    # Pad by one full cell on every side; black = no ink outside the image
    im_padded = np.pad(
        im_cropped,
        pad_width=((cell_h, cell_h), (cell_w, cell_w)),
        mode="constant",
        constant_values=0.0,
    )

    n_ext = len(ext_circles)
    out = np.zeros((num_cells_y, num_cells_x, n_ext), dtype=np.float32)

    for i in range(num_cells_y):
        for j in range(num_cells_x):
            # Extract a 3×3-cell patch centred on cell (i, j).
            # In im_padded, cell (i, j) starts at (i*cell_h + cell_h, j*cell_w + cell_w),
            # so the patch that covers it plus its immediate neighbours starts at
            # (i*cell_h, j*cell_w) and is 3 cells tall/wide.
            patch = im_padded[
                i * cell_h : (i + 3) * cell_h,
                j * cell_w : (j + 3) * cell_w,
            ]
            for k, circ in enumerate(ext_circles):
                out[i, j, k] = sample_circles(patch, circ)

    return out


def apply_directional_contrast(
    im_vecs: np.ndarray,           # (rows, cols, 6)
    ext_vecs: np.ndarray,          # (rows, cols, 10)
    affecting: list[list[int]],    # from make_external_circles
    exponent: float = 4.0,
) -> np.ndarray:
    """
    Apply directional contrast enhancement to the image vectors based on the
    external vectors. 
    
    For each internal circle, the maximum value of the
    corresponding external circles is used to normalize the internal circle's
    value, and then the normalized value is raised to the given exponent.

    Parameters
    ----------
    im_vecs : np.ndarray
        The internal image vectors of shape (rows, cols, 6).
    ext_vecs : np.ndarray
        The external image vectors of shape (rows, cols, 10).
    affecting : list[list[int]]
        A list of lists where each sublist contains the indices of the external
        circles that affect the corresponding internal circle.
    exponent : float, optional
        The exponent to which the normalized internal circle values are raised,
        by default 4.0.
    
    Returns
    -------
    np.ndarray
        The contrast-enhanced image vectors of shape (rows, cols, 6).
    """
    out = im_vecs.copy()

    for i, ext_indices in enumerate(affecting):
        # Max over the affecting external dims, shape (rows, cols)
        max_ext = ext_vecs[:, :, ext_indices].max(axis=2)
        max_val = np.maximum(im_vecs[:, :, i], max_ext)

        safe_max = np.where(max_val > 0.0, max_val, 1.0)
        normalised = im_vecs[:, :, i] / safe_max
        out[:, :, i] = np.power(normalised, exponent) * safe_max

    return out