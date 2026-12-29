"""
ASCII Art Image Converter Module

This module handles the core logic for converting images to ASCII art.
It processes images by resizing, converting to grayscale, and mapping
pixel brightness to ASCII characters.
"""

from PIL import Image
import numpy as np
from typing import Literal, Tuple, Optional

from .multi_pixel.util import DEFAULT_CELL_SHAPE
from .multi_pixel.convert import img_to_ascii as multi_pixel_img_to_ascii


class ASCIIConverter:
    """
    Converts images to ASCII art representation.
    
    The converter uses a character set ordered by visual density (darkness)
    to map pixel brightness values to appropriate ASCII characters.
    """
    
    # ASCII characters ordered from darkest to lightest based on visual density
    ASCII_CHARS = "@%#*+=-:. "

    # Extended ASCII characters
    EXTENDED_CHARS = ASCII_CHARS
    
    def __init__(self, charset: str = None):
        """
        Initialise the converter with character set choice.
        
        Args:
            charset: Character set string to use (None for default)
        """
        if charset:
            self.chars = charset
        else:
            self.chars = self.ASCII_CHARS
    
    def validate_image(self, image_path: str) -> bool:
        """
        Validate that the image has a supported extension.
        
        Args:
            image_path: Path to the image file
            
        Returns:
            True if extension is supported, False otherwise
        """
        supported_extensions = {'.jpg', '.jpeg', '.png', '.webp', '.tiff', '.tif'}
        extension = image_path.lower().split('.')[-1]
        return f'.{extension}' in supported_extensions
    
    def clamp_size(self, size: Optional[int]) -> int:
        """
        Clamp the size value between 8 and 80.
        
        Args:
            size: Desired output width in characters (or None for default)
            
        Returns:
            Clamped size value between 8 and 80
        """
        if size is None:
            return 80
        return max(8, min(80, size))
    
    def calculate_dimensions(self, img: Image.Image, target_width: int) -> Tuple[int, int]:
        """
        Calculate output dimensions maintaining aspect ratio.
        
        ASCII characters are typically taller than wide (roughly 2:1 ratio),
        so we adjust the height to compensate and maintain image proportions.
        
        Args:
            img: PIL Image object
            target_width: Desired width in characters
            
        Returns:
            Tuple of (width, height) in characters
        """
        aspect_ratio = img.height / img.width
        # Characters are ~2x taller than wide, so we compensate
        target_height = int(target_width * aspect_ratio * 0.55)
        return target_width, target_height
    
    def resize_image(self, img: Image.Image, new_width: int, new_height: int) -> Image.Image:
        """
        Resize image to target dimensions.
        
        Args:
            img: PIL Image object
            new_width: Target width in pixels (characters)
            new_height: Target height in pixels (characters)
            
        Returns:
            Resized PIL Image object
        """
        return img.resize((new_width, new_height), Image.Resampling.LANCZOS)
    
    def to_grayscale(self, img: Image.Image) -> Image.Image:
        """
        Convert image to grayscale.
        
        Args:
            img: PIL Image object
            
        Returns:
            Grayscale PIL Image object
        """
        return img.convert('L')
    
    def pixels_to_ascii(self, img: Image.Image, method: Literal['per-pixel', 'multi-pixel']='per-pixel', cell_shape: tuple = DEFAULT_CELL_SHAPE) -> str:
        """
        Convert image pixels to ASCII characters.
        
        Each pixel's brightness (0-255) is mapped to a character from
        the character set, with darker pixels mapping to denser characters.
        
        Args:
            img: Grayscale PIL Image object
            method: Conversion method to use ('per-pixel' or 'multi-pixel')
            cell_shape: Tuple representing the width and height of each cell in pixels. Only relevant for 'multi-pixel' method. 
                        Default is (16, 16).

        Returns:
            String containing ASCII art with newlines
        """
        if method == 'per-pixel':
            return self._per_pixel_conversion(img)
        elif method == 'multi-pixel':
            return self._multi_pixel_conversion(img, cell_shape)
        else:
            raise ValueError("Invalid method. Choose 'per-pixel' or 'multi-pixel'.")

    def _per_pixel_conversion(self, img: Image.Image) -> str:
        """
        Convert image to ASCII art using per-pixel mapping.

        Args:
            img: Grayscale PIL Image object
        
        Returns:
            String containing ASCII art with newlines
        """
        # Convert image to numpy array for efficient processing
        pixels = np.array(img)
        
        # Normalise pixel values to character index range
        # 0 (black) maps to densest char, 255 (white) maps to lightest char
        char_indices = ((pixels / 255) * (len(self.chars) - 1)).astype(int)
        
        # Build ASCII art string row by row
        ascii_art = []
        for row in char_indices:
            ascii_row = ''.join(self.chars[idx] for idx in row)
            ascii_art.append(ascii_row)
        
        return '\n'.join(ascii_art)

    def _multi_pixel_conversion(self, img: Image.Image, cell_shape: tuple = DEFAULT_CELL_SHAPE) -> str:
        """
        Convert image to ASCII art using multi-pixel mapping. 
        Maps blocks of pixels to characters based on their corresponding bitmaps, the surrouding
        pixel blocks, and dithering to produce a more visually accurate representation.
        For more simple images, this method may produce worse results than per-pixel mapping,
        but is usually better for complex images with gradients and textures.

        Args:
            img: Grayscale PIL Image object
            cell_shape: Tuple representing the width and height of each cell in pixels. Default is (16, 16).

        Returns:
            String containing ASCII art with newlines
        """
        return multi_pixel_img_to_ascii(img, cell_shape=cell_shape)
    
    def convert_image_to_ascii(self, image_path: str, size: Optional[int] = None, method: Literal['per-pixel', 'multi-pixel'] = 'per-pixel', cell_shape=DEFAULT_CELL_SHAPE) -> str:
        """
        Main conversion function that orchestrates the entire process.
        
        Args:
            image_path: Path to input image
            size: Desired width in characters (None for default 80)
            method: Conversion method to use ('per-pixel' or 'multi-pixel')
                - 'per-pixel': Maps each pixel directly to a character based on brightness.
                - 'multi-pixel': Uses multiple pixels per character, matching the character's density.
            cell_shape: Tuple representing the width and height of each cell in pixels. Only relevant for 'multi-pixel' method. 
                        Default is (16, 16).
            
        Returns:
            ASCII art as string
            
        Raises:
            ValueError: If image format is not supported
            FileNotFoundError: If image file doesn't exist
        """
        if method not in ['per-pixel', 'multi-pixel']:
            raise ValueError("Invalid method. Choose 'per-pixel' or 'multi-pixel'.")

        # Step 1: Validate image extension
        if not self.validate_image(image_path):
            raise ValueError(
                f"Unsupported image format. "
                f"Supported formats: JPEG, JPG, PNG, WEBP, TIFF, TIF"
            )
        
        # Step 2: Clamp size to valid range
        width = self.clamp_size(size)
        
        # Step 3: Read image
        try:
            img = Image.open(image_path)
        except FileNotFoundError:
            raise FileNotFoundError(f"Image file not found: {image_path}")
        except Exception as e:
            raise ValueError(f"Error reading image: {str(e)}")
        
        # Step 4: Calculate dimensions maintaining aspect ratio
        new_width, new_height = self.calculate_dimensions(img, width)

        if method == 'multi-pixel':
            # each char needs a cell's worth of pixels in the multi-pixel method. multiply for consistency with per-pixel method.
            cell_w, cell_h = cell_shape
            new_width *= cell_w
            new_height *= cell_h
        
        # Step 5: Pixelate (resize) image to target resolution
        img = self.resize_image(img, new_width, new_height)
        
        # Step 6: Convert to grayscale
        img = self.to_grayscale(img)
        
        # Step 7: Convert pixels to ASCII art
        ascii_art = self.pixels_to_ascii(img, method=method, cell_shape=cell_shape)
        
        return ascii_art