"""
Image utility functions for the Jewelry Try-On platform.
"""

import io
import base64
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image


def load_image(path: str) -> np.ndarray:
    """Load an image from file path as BGR numpy array."""
    img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError(f"Could not load image: {path}")
    return img


def load_image_pil(path: str) -> Image.Image:
    """Load an image using PIL."""
    return Image.open(path).convert("RGBA")


def save_image(image: np.ndarray, path: str, quality: int = 95) -> str:
    """Save an image to file."""
    ext = Path(path).suffix.lower()
    if ext in (".jpg", ".jpeg"):
        cv2.imwrite(path, image, [cv2.IMWRITE_JPEG_QUALITY, quality])
    elif ext == ".png":
        cv2.imwrite(path, image, [cv2.IMWRITE_PNG_COMPRESSION, 3])
    elif ext == ".webp":
        cv2.imwrite(path, image, [cv2.IMWRITE_WEBP_QUALITY, quality])
    else:
        cv2.imwrite(path, image)
    return path


def image_to_base64(image: np.ndarray, format: str = ".png") -> str:
    """Convert numpy image to base64 string."""
    _, buffer = cv2.imencode(format, image)
    return base64.b64encode(buffer).decode("utf-8")


def base64_to_image(b64_string: str) -> np.ndarray:
    """Convert base64 string to numpy image."""
    # Remove data URL prefix if present
    if "," in b64_string:
        b64_string = b64_string.split(",", 1)[1]
    buffer = base64.b64decode(b64_string)
    nparr = np.frombuffer(buffer, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError("Could not decode base64 image")
    return img


def ensure_bgra(image: np.ndarray) -> np.ndarray:
    """Ensure image is in BGRA format (with alpha channel)."""
    if len(image.shape) == 2:
        # Grayscale
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGRA)
    elif image.shape[2] == 3:
        # BGR
        image = cv2.cvtColor(image, cv2.COLOR_BGR2BGRA)
    elif image.shape[2] == 4:
        # Already BGRA
        pass
    return image


def ensure_bgr(image: np.ndarray) -> np.ndarray:
    """Ensure image is in BGR format (no alpha channel)."""
    if len(image.shape) == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    elif image.shape[2] == 4:
        image = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
    elif image.shape[2] == 3:
        pass
    return image


def resize_for_processing(
    image: np.ndarray, max_dimension: int = 2048
) -> Tuple[np.ndarray, float]:
    """
    Resize image if it exceeds max dimension while maintaining aspect ratio.

    Returns:
        Tuple of (resized_image, scale_factor)
    """
    h, w = image.shape[:2]
    if max(h, w) <= max_dimension:
        return image, 1.0

    scale = max_dimension / max(h, w)
    new_w = int(w * scale)
    new_h = int(h * scale)
    resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
    return resized, scale


def create_jewelry_thumbnail(
    image: np.ndarray, size: Tuple[int, int] = (200, 200)
) -> np.ndarray:
    """Create a thumbnail of a jewelry item."""
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA)


def remove_background_simple(image: np.ndarray, threshold: int = 240) -> np.ndarray:
    """
    Remove background from jewelry image using GrabCut algorithm.
    Falls back to simple thresholding if GrabCut fails.
    """
    bgra = ensure_bgra(image)
    h, w = bgra.shape[:2]

    # Try GrabCut first (works for most backgrounds)
    try:
        mask = _grabcut_background_removal(bgra[:, :, :3], h, w)
        if mask is not None:
            # Smooth the mask edges
            mask = cv2.GaussianBlur(mask, (5, 5), 0)
            # Apply mask to alpha channel
            bgra[:, :, 3] = mask
            return bgra
    except Exception:
        pass

    # Fallback: simple thresholding for white/light backgrounds
    gray = cv2.cvtColor(bgra[:, :, :3], cv2.COLOR_BGR2GRAY)

    # Try Otsu's thresholding first
    _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # If Otsu makes almost everything transparent, try fixed threshold
    if np.sum(mask > 128) < (h * w * 0.05):
        _, mask = cv2.threshold(gray, threshold, 255, cv2.THRESH_BINARY_INV)

    # Clean up mask
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)

    # Smooth edges
    mask = cv2.GaussianBlur(mask, (3, 3), 0)

    bgra[:, :, 3] = mask
    return bgra


def _grabcut_background_removal(bgr: np.ndarray, h: int, w: int) -> Optional[np.ndarray]:
    """
    Use OpenCV GrabCut to remove background.
    Assumes the center of the image contains the foreground (jewelry).
    """
    # Initialize mask
    mask = np.zeros((h, w), np.uint8)

    # Define margin - assume jewelry is in the center 70% of the image
    margin_x = int(w * 0.15)
    margin_y = int(h * 0.15)

    # Create initial rect (foreground region)
    rect = (margin_x, margin_y, w - 2 * margin_x, h - 2 * margin_y)

    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)

    # Run GrabCut
    cv2.grabCut(bgr, mask, rect, bgd_model, fgd_model, 5, cv2.GC_INIT_WITH_RECT)

    # Create binary mask: foreground = 1, background = 0
    result_mask = np.where(
        (mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0
    ).astype(np.uint8)

    # If too little foreground detected, try with larger rect
    if np.sum(result_mask > 128) < (h * w * 0.05):
        rect = (int(w * 0.05), int(h * 0.05), int(w * 0.9), int(h * 0.9))
        mask2 = np.zeros((h, w), np.uint8)
        bgd_model2 = np.zeros((1, 65), np.float64)
        fgd_model2 = np.zeros((1, 65), np.float64)
        cv2.grabCut(bgr, mask2, rect, bgd_model2, fgd_model2, 5, cv2.GC_INIT_WITH_RECT)
        result_mask = np.where(
            (mask2 == cv2.GC_FGD) | (mask2 == cv2.GC_PR_FGD), 255, 0
        ).astype(np.uint8)

    # Morphological cleanup
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    result_mask = cv2.morphologyEx(result_mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    result_mask = cv2.morphologyEx(result_mask, cv2.MORPH_OPEN, kernel, iterations=1)

    return result_mask


def validate_image_file(filepath: str, max_size_mb: int = 10) -> bool:
    """Validate that an image file exists and is within size limits."""
    path = Path(filepath)
    if not path.exists():
        return False
    if not path.is_file():
        return False

    # Check file size
    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > max_size_mb:
        return False

    # Check if it's a valid image
    try:
        img = cv2.imread(str(path))
        if img is None:
            return False
    except Exception:
        return False

    return True
