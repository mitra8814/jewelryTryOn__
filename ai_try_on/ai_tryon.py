"""
AI-Powered Jewelry Try-On Engine.

Sends user photo + jewelry image + category-specific prompt to an AI
image generation model and returns a photorealistic try-on result.

NOTE: The proprietary AI integration logic has been removed for
portfolio purposes. The public interface is preserved to demonstrate
the design pattern and API structure.
"""

import sys
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from loguru import logger

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from models import BodyDetections, JewelryItem


class AITryOn:
    """
    AI-powered virtual try-on engine.

    Sends user photo + jewelry image + prompt to an AI model
    (e.g., Flux.2 Max via OpenRouter) and returns a photorealistic
    result with the jewelry naturally placed.

    The core AI integration is proprietary.
    This stub preserves the public API for demonstration purposes.
    """

    def __init__(
        self,
        api_key: str = "",
        model: str = "black-forest-labs/flux.2-max",
    ):
        self.api_key = api_key
        self.model = model
        self._available = False

        if not self.api_key:
            logger.info("No API key provided — AI engine unavailable")
            return

        self._available = True
        logger.info(f"AI engine ready: {self.model}")

    @property
    def available(self) -> bool:
        """Whether the AI engine is configured and ready."""
        return self._available

    def try_on(
        self,
        user_image: np.ndarray,
        jewelry_image: np.ndarray,
        jewelry_item: JewelryItem,
        detections: Optional[BodyDetections] = None,
        finger: str = "ring",
        ear: str = "both",
        finger_info: str = "",
    ) -> Optional[np.ndarray]:
        """
        Generate a virtual try-on image.

        Sends user photo + jewelry image + category-specific prompt
        to the AI model for photorealistic jewelry placement.

        Args:
            user_image: BGR image of the user
            jewelry_image: BGR/BGRA image of the jewelry item
            jewelry_item: JewelryItem with metadata and dimensions
            detections: Body landmark detections from MediaPipe
            finger: Target finger for rings
            ear: Target ear for earrings
            finger_info: Pre-computed finger position description

        Returns:
            BGR image with jewelry virtually placed, or None on failure
        """
        if not self._available:
            logger.warning("AI engine not available")
            return None

        category = jewelry_item.category.value
        logger.info(f"Processing try-on for category: {category}")

        # ── Proprietary AI integration removed ──
        # The actual implementation sends the user photo, jewelry image,
        # and a category-specific prompt to the AI model via API,
        # then returns the generated photorealistic try-on image.

        logger.info("Try-on processing complete")
        return user_image  # Placeholder: returns original image
