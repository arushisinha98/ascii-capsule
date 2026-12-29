__all__ = ['img_to_ascii', 'vecs_to_chars']

import numpy as np
from PIL import Image, ImageFile
from typing import Union, Optional

from .dithering import dither
from .util import DEFAULT_FONT_PATH, DEFAULT_FONT_SIZE, DEFAULT_CHARSET, DEFAULT_CELL_SHAPE, make_sampling_circles
from .contrast import make_external_circles, im_to_external_vectors, apply_directional_contrast
from .images import im_to_vectors
from .characters import chars_to_vectors


def vecs_to_chars(
        im_vecs: np.ndarray, char_vecs: dict[str, np.ndarray], 
        *, 
        dithering: Optional[str] = 'floyd-steinberg', dither_strength: float = 1.0, 
        join: bool = True, 
        empty_threshold: float = 0.0
    ) -> np.ndarray| str:
    '''
    Convert the given image vectors to an ascii representation using a nearest-neighbour
    search against the given character vectors. Optionally applies dithering.

    Parameters
    ----------
    im_vecs : np.ndarray
        The image vectors to convert, of shape (rows, cols, n_circles).
    char_vecs : dict[str, np.ndarray]
        A dictionary mapping characters to their corresponding vectors.
    dithering : str, optional
        The dithering algorithm to use. If None (or 'none'), no dithering is applied.
    dither_strength : float, optional
        The strength of the dithering effect as a float between 0 and 1. Defaults to 1.0.
    join : bool, optional
        Whether to join the resulting characters into a single string, by default True.
    empty_threshold : float, optional
        The threshold below which a cell is considered empty, by default 0.0.

    Returns
    -------
    np.ndarray | str
        The ascii representation of the image, either as a 2D array of characters or a single string if `join` is True.
    '''
    if dithering is not None and dithering.lower() != 'none':
        char_rep_arr = dither(im_vecs, char_vecs, method=dithering, strength=dither_strength, empty_threshold=empty_threshold)
    else:
        out = np.empty(im_vecs.shape[:2], dtype=object)
        for i in range(im_vecs.shape[0]):
            for j in range(im_vecs.shape[1]):
                vec = im_vecs[i, j]
                if vec.mean() < empty_threshold:
                    out[i, j] = ' '
                else:
                    # find nearest neighbour
                    distances = {char: np.linalg.norm(vec - char_vec) for char, char_vec in char_vecs.items()}
                    nearest_char = min(distances, key=distances.get)
                    out[i, j] = nearest_char
        char_rep_arr = out

    if join:
        return '\n'.join(np.apply_along_axis(lambda row: ''.join(row), axis=1, arr=char_rep_arr))
    else:
        return char_rep_arr
    


def img_to_ascii(
        im: Union[np.ndarray, str], 
        *, 
        invert: bool = False,
        cell_shape: tuple[int, int] = DEFAULT_CELL_SHAPE,
        font_path: str = DEFAULT_FONT_PATH, font_size: int = DEFAULT_FONT_SIZE, 
        charset: str = DEFAULT_CHARSET, 
        n_circles: int = 6, stagger_circles: bool = True,
        dithering: Optional[str] = 'floyd-steinberg', dither_strength: Optional[float] = 1.0,
        contrast: bool = True, contrast_exponent: float = 4.0,
        empty_threshold: float = 0.0
    ) -> str:
    '''
    Convert an image into an ascii string.

    Parameters
    ----------
    im : Union[np.ndarray, str]
        Input image, either as a numpy array/PIL ImageFile or a file path.
    invert : bool
        If True, will set im = 1-im, effectively inverting the image. Useful for darkmode representations.
    cell_shape : tuple[int, int]
        The shape of the character cell in pixels (cell_w, cell_h).
    font_path : str
        Path to the .ttf file containing the font to use for rendering characters.
    font_size : int
        Font size to use for rendering characters.
    charset : str
        String of characters to use in the output. Should be a subset of the characters supported by the chosen font.
    n_circles : int
        Number of sampling circles to use for each character cell (2 or 6).
    stagger_circles : bool
        Whether to stagger the circles in the 3x2 grid (only applies if n_circles=6). Defaults to True.
    dithering : str
        Dithering algorithm to use. If None (or 'none'), no dithering is applied.
        See `dithering.dither()`.
    dither_strength : float
        Strength of the dithering effect. See `dithering.dither()`.
    contrast : bool
        Whether to apply directional contrast enhancement to the image vectors before 
        mapping to characters. Only applies if n_circles = 6.
    contrast_exponent : float
        Exponent applied to internal values during contrasting. 
        See `contrast.apply_directional_contrast()`. Defaults to 4.0.
    empty_threshold : float, optional
        The threshold below which a cell is considered empty, by default 0.0 (no threshold).


    Returns
    -------
    str
        The input image represented as a string of characters.
    '''

    # Step 0: Load image if required, and invert
    if isinstance(im, str):
        im = np.asarray(Image.open(im), dtype=np.float32) / 255.0
    elif isinstance(im, Image.Image):
        im = np.asarray(im, dtype = np.float32) / 255.0

    if invert:
        im = 1-im

    # Step 1: Create sampling circles used to map chars/image cells into the vector space.
    circles = make_sampling_circles(cell_shape, n=n_circles, stagger=stagger_circles)

    # Step 2: Sample image and charset using the created circles to produce arrays of brightness values ('vectors')
    char_vecs = chars_to_vectors(
        charset, circles, 
        font_path=font_path, fontsize=font_size, 
        cell_shape=cell_shape, 
        norm=True, return_norm=False
    )
    im_vecs = im_to_vectors(
        im, 
        cell_shape=cell_shape, 
        circles=circles,
        # norm_min=norm_min, norm_spread=norm_spread
    )

    # Step 3: Apply contrast using external vectors (if requested)
    if contrast and n_circles == 6:
        ext_circles, affecting = make_external_circles(cell_shape, n_circles=n_circles)
        ext_vecs = im_to_external_vectors(im, cell_shape, ext_circles)  # (rows, cols, 10)
        im_vecs  = apply_directional_contrast(im_vecs, ext_vecs, affecting, contrast_exponent)

    # Step 4: Use nearest-neighbour search of vectors to map the image cells to characters. Optionally applies dithering.
    return vecs_to_chars(im_vecs, char_vecs, join=True, dithering=dithering, dither_strength=dither_strength, empty_threshold=empty_threshold)

