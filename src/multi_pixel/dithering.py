__all__ = ['dither']

import numpy as np


METHOD_ALIASES = {
    'floyd-steinberg': 'floyd-steinberg',
    'fs': 'floyd-steinberg',
    'floyd': 'floyd-steinberg',

    'jarvis-judice-ninke': 'jarvis-judice-ninke',
    'jjn': 'jarvis-judice-ninke',
    'jarvis': 'jarvis-judice-ninke',

    'atkinson': 'atkinson',
    'atk': 'atkinson',

    'stucki': 'stucki',
    's': 'stucki',

    'sierra': 'sierra',
    'sierra-2-row': 'sierra-2-row',
    'sierra-two-row': 'sierra-2-row',
    'sierra-lite': 'sierra-lite',

    # 'bayer-4': 'bayer-4',
    # 'b4': 'bayer-4',
    # 'bayer-8': 'bayer-8',
    # 'b8': 'bayer-8',

    # 'blue-noise': 'blue-noise',
    # 'bn': 'blue-noise'

}

KERNELS = {
        'floyd-steinberg': np.array([[0, 0, 7/16], [3/16, 5/16, 1/16]]),
        'jarvis-judice-ninke': np.array([[0, 0, 0, 7/48, 5/48], [3/48, 5/48, 7/48, 5/48, 3/48], [1/48, 3/48, 5/48, 3/48, 1/48]]),
        'atkinson': np.array([[0, 0, 1/8, 1/8], [1/8, 1/8, 1/8, 0], [0, 1/8, 0, 0]]),
        'stucki': np.array([[0, 0, 0, 8/42, 4/42], [2/42, 4/42, 8/42, 4/42, 2/42], [1/42, 2/42, 4/42, 2/42, 1/42]]),
        'sierra': np.array([[0, 0, 0, 5/32, 3/32], [2/32, 4/32, 5/32, 4/32, 2/32], [0, 2/32, 3/32, 2/32, 0]]),
        'sierra-2-row': np.array([[0, 0, 0, 4/16, 3/16], [1/16, 2/16, 3/16, 2/16, 1/16]]),
        'sierra-lite': np.array([[0, 0, 2/4], [1/4, 1/4, 0]]),
        #'bayer-4': np.array([[, , ], [, , ], [, , ]]),
        #'bayer-8': np.array([[, , , ], [, , , ], [, , , ], [, , , ]]),
        #'blue-noise': np.array([[0, 0, 0, 0, 7/16], [3/16, 5/16, 1/16, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]]) ??
    }


def dither(
        im_vecs: np.ndarray,            # (rows, cols, 6)
        char_vecs: dict[str, np.ndarray],
        *,
        method: str = 'floyd-steinberg',
        strength: float = 1.0,   # 0 = no dithering,
        empty_threshold: float = 0.0
    ) -> np.ndarray:


    if method not in METHOD_ALIASES:
        raise ValueError(f"Unsupported dithering method '{method}'. Supported methods are: {list(METHOD_ALIASES.keys())}")

    method = METHOD_ALIASES[method]
    kernel = KERNELS[method]
    offset = 1 - (kernel[0] == 0).sum()  # always have one 0 for current position, and offsets are always negative (i.e., relative to current position)

    rows, cols, dims = im_vecs.shape
    ls_chars = list(char_vecs.keys())
    char_matrix = np.stack(list(char_vecs.values()))  # (num_chars, dims)

    # Working buffer — we'll add error into this in-place
    buf = im_vecs.astype(np.float32).copy()
    out = np.empty((rows, cols), dtype=object)

    for i in range(rows):
        for j in range(cols):

            # Clip before lookup — buf can drift outside [0,1] due to error
            v = np.clip(buf[i, j], 0.0, 1.0)
            if v.mean() < empty_threshold and ' ' in char_vecs:
                out[i, j] = ' '
                continue

            # Nearest character - least-squares distance
            dists = np.sum((char_matrix - v) ** 2, axis=1)
            best = int(np.argmin(dists))
            out[i, j] = ls_chars[best]

            # Error = what we wanted minus what we got
            err = (buf[i, j] - char_matrix[best]) * strength

            # Apply diffusion kernel

            # get indices of considered region
            min_i = i
            max_i = min(rows, i + kernel.shape[0])

            buf_col_start  = max(0, j + offset)
            buf_col_end    = min(cols, j + offset + kernel.shape[1])
            kern_col_start = buf_col_start - (j + offset)   # > 0 only when clipped on the left
            kern_col_end   = kern_col_start + (buf_col_end - buf_col_start)
            kern_row_end   = max_i - min_i

            buf[min_i:max_i, buf_col_start:buf_col_end] += (
                err[np.newaxis, np.newaxis, :] * kernel[:kern_row_end, kern_col_start:kern_col_end, np.newaxis]  # new axes for broadcasting
            )

    return out
