__all__ = ['slice_image', 'im_to_vectors']

import numpy as np
from typing import Optional

from .util import sample_circles, DEFAULT_CELL_SHAPE


def slice_image(image: np.ndarray, cell_shape: tuple = DEFAULT_CELL_SHAPE, greyscale: bool = True) -> np.ndarray:
    '''
    Slices the input image into non-overlapping cells of size cell_w x cell_h, and returns an array of shape (num_cells_y, num_cells_x, cell_h, cell_w).
    If the image dimensions are not perfectly divisible by the cell size, the remaining pixels on the right and bottom edges are discarded.
    '''
    # ensure greyscale
    if greyscale and len(image.shape) > 2:
        if image.shape[2] == 4:
            image = image[:, :, :3] # ignore alpha channel

        if image.shape[2] == 3:
            # 0.2125 R + 0.7154 G + 0.0721 B
            image = 0.2125 * image[:, :, 0] + 0.7154 * image[:, :, 1] + 0.0721 * image[:, :, 2]
    h = image.shape[0]
    w = image.shape[1]
    cell_w, cell_h = cell_shape
    num_cells_x = w // cell_w
    num_cells_y = h // cell_h

    return image[
       (h - num_cells_y * cell_h) // 2 : (h - num_cells_y * cell_h) // 2 + num_cells_y * cell_h,
       (w - num_cells_x * cell_w) // 2 : (w - num_cells_x * cell_w) // 2 + num_cells_x * cell_w,
    ].reshape(num_cells_y, cell_h, num_cells_x, cell_w).transpose(0, 2, 1, 3)

def im_to_vectors(
        im: np.ndarray, 
        *, 
        cell_shape: tuple = DEFAULT_CELL_SHAPE,
        circles: np.ndarray, 
        norm_min: Optional[np.ndarray] = None, norm_spread: Optional[np.ndarray] = None
    ) -> np.ndarray:
    '''
    Convert a given image to vectors by slicing into cells, then sampling each cell using sampling circles to produce vectors.

    Parameters
    ----------
    im : np.ndarray
        The image to convert, as a numpy array.
    cell_w : int
        The width of the character cell in pixels.
    cell_h : int
        The height of the character cell in pixels.
    circles : np.ndarray
        The sampling circles to use for sampling each cell.
    norm_min : Optional[np.ndarray]
        The minimum values for normalization. If provided, the output vectors will be normalized using these values.
    norm_spread : Optional[np.ndarray]
        The spread values for normalization. If provided, the output vectors will be normalized using these values

    Returns
    -------
    np.ndarray
        The input image represented as an array of vectors, one for each cell. Has shape (num_cells_y, num_cells_x, circles.size).
    '''
    im_sliced = slice_image(im, cell_shape, greyscale=True)
    num_cells_y, num_cells_x = im_sliced.shape[0], im_sliced.shape[1]
    out = np.zeros((num_cells_y, num_cells_x, circles.size), dtype=np.float32)
    for i in range(num_cells_y):
        for j in range(num_cells_x):
            out[i, j] = sample_circles(im_sliced[i, j], circles)
    if norm_min is not None and norm_spread is not None:
        out = (out - norm_min)/norm_spread
    return out


