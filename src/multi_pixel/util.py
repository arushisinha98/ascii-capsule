__all__ = ['DEFAULTS', 'FONTS', 'DEFAULT_CELL_W', 'DEFAULT_CELL_H', 'DEFAULT_FONT', 'DEFAULT_FONT_SIZE', 'DEFAULT_CHARSET',
           'Circle', 'make_sampling_circles', 'sample_circles']

from typing import Union
import numpy as np
from dataclasses import dataclass
from pathlib import Path

FONTS_DIR = Path(__file__).parent / 'fonts'
FONTS = {
    'nds': FONTS_DIR / 'libnds-default-font.bin'
}

DEFAULT_CELL_W = 16
DEFAULT_CELL_H = 16
DEFAULT_FONT = 'nds'
DEFAULT_FONT_PATH = FONTS[DEFAULT_FONT]
DEFAULT_FONT_SIZE = 24  # ignored for binary fonts
DEFAULT_CHARSET = "".join(chr(c) for c in range(32, 127))

@dataclass
class Circle:
    x: Union[int, float]
    y: Union[int, float]
    r: Union[int, float]

DEFAULT_CELL_SHAPE = (DEFAULT_CELL_W, DEFAULT_CELL_H)

def make_sampling_circles(cell_shape: tuple, n:int = 2, stagger: bool = True) -> np.ndarray:
    '''
    Returns an array of shape (n//2, 2) of Circle objects, representing the sampling circles for each character cell.
    Note only n=2 and n=6 are supported. For n=6 the circles are arranged in a 3x2 grid (staggered or not).

    Parameters
    ----------
    cell_shape : tuple
        A tuple (cell_w, cell_h) representing the width and height of the character cell
    n: int
        Number of sampling circles to use (2 or 6).
    stagger: bool
        Whether to stagger the circles in the 3x2 grid. Only applies for n=6.

    Returns
    -------
    np.ndarray
        An array of shape (n//2, 2) of Circle objects, representing the sampling circles for each character cell.
    '''

    cell_w, cell_h = cell_shape

    if n == 2:
        r = cell_h / 4.0
        return np.array([
                Circle(x=cell_w/2, y=cell_h/4, r=r),
                Circle(x=cell_w/2, y=cell_h/4*3, r=r)
            ], dtype=object)
    elif n == 6:
        if stagger:
            mult = 1.2
            vadd = cell_h/(12*mult) # 2*6 (12 looks better than 6)
            x1 = mult*cell_w/4
            x2 = cell_w - mult*cell_w/4
            r = min(cell_h / 6.0, cell_w / 4.0) * mult
            return np.array([
                    Circle(x=x1, y=cell_h/6, r=r), Circle(x=x2, y=cell_h/6 - vadd, r=r),
                    Circle(x=x1, y=cell_h/6*3, r=r), Circle(x=x2, y=cell_h/6*3 - vadd, r=r),
                    Circle(x=x1, y=cell_h/6*5, r=r), Circle(x=x2, y=cell_h/6*5 - vadd, r=r)
                ], dtype=object)
        else:
            r = min(cell_h / 6.0, cell_w / 4.0)
            return np.array([
                    Circle(x=cell_w/4, y=cell_h/6, r=r), Circle(x=cell_w/4*3, y=cell_h/6, r=r),
                    Circle(x=cell_w/4, y=cell_h/6*3, r=r), Circle(x=cell_w/4*3, y=cell_h/6*3, r=r),
                    Circle(x=cell_w/4, y=cell_h/6*5, r=r), Circle(x=cell_w/4*3, y=cell_h/6*5, r=r)
                ], dtype=object)
    else:
        raise ValueError(f"Unsupported n={n}")
    
def sample_circles(bitmap: np.ndarray, circle: Circle|np.ndarray) -> float:
    """Average lightness of pixels inside the given circle(s)."""

    if isinstance(circle, np.ndarray):
        out = np.zeros(circle.shape, dtype=np.float32)
        for idx, circ in np.ndenumerate(circle):
            if not isinstance(circ, Circle):
                raise ValueError(f"Expected Circle object, got {type(circ)}")
            out[idx] = sample_circles(bitmap, circ)
        return out
    
    h, w = bitmap.shape
    # Build pixel coordinate grids
    ys, xs = np.mgrid[0:h, 0:w]
    # Pixel centres are at (x + 0.5, y + 0.5)
    dx = (xs + 0.5) - circle.x
    dy = (ys + 0.5) - circle.y
    inside = (dx**2 + dy**2) <= circle.r**2
    pixels = bitmap[inside]
    return float(pixels.mean()) if pixels.size > 0 else 0.0

