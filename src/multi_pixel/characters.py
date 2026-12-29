__all__ = ['render_char', 'char_to_vector', 'chars_to_vectors']

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from functools import lru_cache
from pathlib import Path

from .util import DEFAULT_FONT_PATH, sample_circles, DEFAULT_FONT_SIZE, DEFAULT_CHARSET, DEFAULT_CELL_SHAPE


@lru_cache(maxsize=64)
def _charset_bbox(font_path: str, fontsize: int, charset: str) -> tuple[float, float, float, float]:
    '''
    Return a global bounding box for the given charset which ensures each character's bitmap
    has the same size.

    Parameters
    ----------
    font_path : str
        Path to the .ttf file containing the font to render the characters in.
    fontsize : int
        Size to render the font in.
    charset : str
        All characters to consider when making the bounding box. Provided as a continuous string with no
        separation (e.g. 'abcedfghi...').
    
    Returns
    -------
    tuple of floats
        left, top, right, bottom bounding box.
    '''
    f = ImageFont.truetype(font_path, fontsize)
    boxes = [f.getbbox(ch, anchor="ls") for ch in charset]
    boxes = [b for b in boxes if b is not None]
    if not boxes:
        return (0, 0, 1, 1)

    left = min(b[0] for b in boxes)
    top = min(b[1] for b in boxes)
    right = max(b[2] for b in boxes)
    bottom = max(b[3] for b in boxes)
    return (left, top, right, bottom)

def render_chars(
        charset: str = DEFAULT_CHARSET,
        *,
        binary: bool = True,
        threshold: float = 0.5,
        font_path: Path = DEFAULT_FONT_PATH,
        fontsize: int = DEFAULT_FONT_SIZE,
        cell_shape: tuple[int, int] = DEFAULT_CELL_SHAPE
    ) -> dict[str, np.ndarray]:
    """
    Render the given characters as numpy array bitmaps.
    Renders with consistent scaling across all characters in `charset`, so all characters keep their
    relative size.

    Parameters
    ----------
    charset : str
        The character set to render. Must be a string of characters, e.g. 'abcdef...'.
    binary : bool
        If true, array values >= `threshold` will be set to 1.0, and values < `threshold` will be set to 0.0.
        Otherwise, values freely take values between 0.0 and 1.0.
    threshold : float
        The threshold for `binary` - see description for `binary`. Ignored if `binary`=False.
    font_path : str
        Path to the .ttf file corresponding to the font to render `char` in.
    fontsize : int
        The font size to render `char` in, passed to `ImageFont.truetype(size=)`.
    cell_shape : tuple[int, int]
        The shape of the output bitmap (cell_w, cell_h) in pixels.
    
    Raises
    ------
    ValueError
        If the font file is not a .ttf or .bin file.
    ValueError
        If the cell shape is not supported for the given font.

    Returns
    -------
    dict[str, np.ndarray]
        A dictionary mapping each character in the input `charset` to its corresponding bitmap as a numpy array.
    """

    cell_w, cell_h = cell_shape

    out = {}
    if font_path.suffix == '.ttf':
        f = ImageFont.truetype(font_path, fontsize)
        left, top, right, bottom = _charset_bbox(font_path, fontsize, charset)

        box_w = max(1, right - left)
        box_h = max(1, bottom - top)

        pad = 2
        for char in charset:
            img = Image.new("L", (box_w + 2 * pad, box_h + 2 * pad), color=0)
            draw = ImageDraw.Draw(img)

            # shared origin for all chars
            origin_x = pad - left
            origin_y = pad - top
            draw.text((origin_x, origin_y), char, fill=255, font=f, anchor="ls")

            # no per-character tight crop
            glyph = img.resize((cell_w, cell_h), resample=Image.Resampling.BOX)
            arr = np.asarray(glyph, dtype=np.float32) / 255.0

            if binary:
                arr = (arr >= threshold).astype(np.float32)

            out[char] = arr
    elif font_path.suffix == '.bin':
        # only binary font is libnds' font, which is 8x8 chars
        raw = np.fromfile(font_path, dtype=np.uint8).reshape(256, 8)   # 256 chars, 8 rows each
        chars = np.unpackbits(raw, axis=1, bitorder='little').reshape(256, 8, 8).astype(np.float32)
        if cell_w != cell_h:
            raise ValueError(f"Binary font only supports square cells, got {cell_w}x{cell_h}")
        if cell_w % 8 != 0:
            raise ValueError(f"Binary font only supports cell sizes that are multiples of 8, got {cell_w}x{cell_h}")
        if cell_w != 8:
            scale = cell_w // 8
            chars = np.repeat(np.repeat(chars, scale, axis=1), scale, axis=2)
        out = {char: chars[ord(char)] for char in charset}
    else:
        raise ValueError(f"Unsupported font format: {font_path.suffix}")

    return out

def chars_to_vectors(
        charset: str, 
        circles: np.ndarray, 
        font_path: str, fontsize: int, 
        cell_shape: tuple[int, int] = DEFAULT_CELL_SHAPE,
        norm: bool = True, return_norm: bool = True
    ) -> tuple[dict[str, np.ndarray], np.ndarray | None, np.ndarray | None] | dict:
    '''
    Convert the given characters to vectors based on the given circles.

    Parameters
    ----------
    chars : str
        The characters to convert, as a continuous string with no separation (e.g. 'abcedfghi...').
    circles : np.ndarray
        An array of Circle objects representing the sampling circles to use for each character.
    font_path : str
        Path to the .ttf file corresponding to the font to render `chars` in.
    fontsize : int
        The font size to render `chars` in, passed to `ImageFont.truetype(size=)`.
    cell_shape : tuple[int, int]
        The shape of the bitmap render of the characters in pixels (cell_w, cell_h). Passed to `render_char`.
    norm : bool, optional
        Whether to normalize the output vectors, by default True.
    return_norm : bool, optional
        Whether to return the normalization parameters, by default True.
    
    Returns
    -------
    dict[str, np.ndarray]
        A dictionary mapping each character to its corresponding vector.
    np.ndarray | None
        The minimum values for each dimension of the vectors, if `norm` and `return_norm` are True. Otherwise, None.
    np.ndarray | None
        The spread (max - min) for each dimension of the vectors, if `norm` and `return_norm` are True. Otherwise, None.
    '''
    out = render_chars(
        charset=charset, 
        binary=True, font_path=font_path, fontsize=fontsize,
        cell_shape=cell_shape
    )
    out = {char: sample_circles(arr, circles) for char, arr in out.items()}
    if norm:
        vecs = np.stack([v for c, v in out.items() if c != ' '])  # shape (num_chars -1 , num_circles) - note this excludes ' '
        max_per_dim = vecs.max(axis=0)       # shape (num_circles,)
        min_per_dim = vecs.min(axis=0)       # shape (num_circles,)
        spread = max_per_dim - min_per_dim
        spread[spread == 0] = 1.0                # thou shalt not divide by zero
        out = {char: (vec - min_per_dim) / spread for char, vec in out.items()}
        if ' ' in out: out[' '] = out[' '] * 0.
        if return_norm:
            return out, min_per_dim, spread
        return out
    
    if return_norm:
        return out, None, None
    return out
