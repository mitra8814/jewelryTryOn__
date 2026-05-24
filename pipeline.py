"""
Main Try-On Pipeline Orchestrator.

Simplified architecture:
1. Detect hand/face/pose via MediaPipe (to know WHERE the jewelry goes)
2. Extract finger/landmark info for prompt context
3. Send user photo + jewelry image + prompt to AI model
4. Return AI-generated try-on image

NOTE: Proprietary AI integration details have been removed for portfolio purposes.
The pipeline architecture and orchestration logic are preserved.
"""

import os
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np
from dotenv import load_dotenv
from loguru import logger

# Load .env from the project directory
_env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=_env_path, override=True)

from catalog.manager import CatalogManager
from config import OUTPUT_DIR, OUTPUT_FORMAT, OUTPUT_QUALITY, UPLOAD_DIR
from detection.body_detector import BodyDetector
from ai_try_on.ai_tryon import AITryOn

# Read these AFTER loading .env
AI_API_KEY = os.getenv("AI_API_KEY", "") or os.getenv("OPENROUTER_API_KEY", "")
AI_MODEL = os.getenv("AI_MODEL", "black-forest-labs/flux.2-max")

from models import (
    BodyDetections,
    JewelryCategory,
    TryOnRequest,
    TryOnResult,
    TryOnStatus,
)
from utils.image_utils import (
    ensure_bgr,
    load_image,
    resize_for_processing,
    save_image,
    validate_image_file,
)


class TryOnPipeline:
    """
    Orchestrates virtual try-on: MediaPipe detection → AI image generation.

    1. MediaPipe detects hand landmarks to identify finger position
    2. User photo + jewelry image + prompt sent to AI model
    3. AI generates photorealistic try-on image
    """

    def __init__(self):
        key_preview = AI_API_KEY[:20] + "..." if AI_API_KEY else "(empty)"
        logger.info(f"API Key loaded: {key_preview}")
        logger.info(f"AI Model: {AI_MODEL}")

        self.ai = AITryOn(api_key=AI_API_KEY, model=AI_MODEL)
        if self.ai.available:
            logger.info("AI engine: AVAILABLE")
        else:
            logger.warning("AI engine: NOT AVAILABLE")

        self.detector = BodyDetector()
        self.catalog = CatalogManager()
        logger.info("TryOnPipeline initialized")

    @property
    def active_engine(self) -> str:
        if self.ai.available:
            return AI_MODEL
        return "none"

    def get_catalog(self) -> CatalogManager:
        """Get the catalog manager instance."""
        return self.catalog

    def close(self):
        """Release resources."""
        if self.detector:
            self.detector.close()

    def process(self, request: TryOnRequest, image_path: str) -> TryOnResult:
        """
        Process a virtual try-on request.

        Args:
            request: The try-on request parameters
            image_path: Path to the uploaded user image

        Returns:
            TryOnResult with the output image path or error
        """
        start_time = time.time()
        result_id = str(uuid.uuid4())[:12]

        result = TryOnResult(
            id=result_id,
            status=TryOnStatus.PENDING,
            input_image_path=image_path,
            jewelry_category=request.jewelry_category,
            jewelry_id=request.jewelry_id,
        )

        try:
            # ── Step 1: Load and validate image ────────────────────────
            logger.info(f"[{result_id}] Loading image: {image_path}")
            if not validate_image_file(image_path):
                raise ValueError(f"Invalid image file: {image_path}")

            base_image = load_image(image_path)
            base_image = ensure_bgr(base_image)
            base_image, scale_factor = resize_for_processing(base_image, 2048)
            logger.info(
                f"[{result_id}] Image loaded: {base_image.shape[1]}x{base_image.shape[0]}, "
                f"scale={scale_factor:.2f}"
            )

            # ── Step 2: Get jewelry item ───────────────────────────────
            jewelry_item = self.catalog.get_item(
                request.jewelry_category.value, request.jewelry_id
            )
            if not jewelry_item:
                raise ValueError(
                    f"Jewelry item not found: {request.jewelry_category.value}/{request.jewelry_id}"
                )

            jewelry_image = self.catalog.load_jewelry_image(jewelry_item)
            logger.info(
                f"[{result_id}] Jewelry loaded: {jewelry_item.name} "
                f"({jewelry_image.shape[1]}x{jewelry_image.shape[0]})"
            )

            # ── Step 3: Detect body parts (MediaPipe) ─────────────────
            result.status = TryOnStatus.DETECTING
            detections = self.detector.detect(base_image)
            result.detections = detections

            # Validate that the required body parts are in the photo
            validation_result = self._validate_detections(detections, request.jewelry_category)
            if not validation_result["valid"]:
                raise ValueError(validation_result["message"])

            # ── Step 4: Extract finger info for prompt ─────────────────
            finger_info = self._get_finger_info(detections, request.finger)
            logger.info(f"[{result_id}] Finger info: {finger_info}")

            # ── Step 5: Override dimensions if user specified ──────────
            if request.width_mm is not None:
                jewelry_item.metadata["width_mm"] = request.width_mm
                jewelry_item.width_mm = request.width_mm
            if request.height_mm is not None:
                jewelry_item.metadata["height_mm"] = request.height_mm
                jewelry_item.height_mm = request.height_mm
            if request.band_width_mm is not None:
                jewelry_item.metadata["band_width_mm"] = request.band_width_mm
                jewelry_item.band_width_mm = request.band_width_mm

            # ── Step 6: AI try-on processing ──────────────────────────
            result.status = TryOnStatus.COMPOSITING

            output_image = self.ai.try_on(
                user_image=base_image,
                jewelry_image=jewelry_image,
                jewelry_item=jewelry_item,
                detections=detections,
                finger=request.finger,
                ear=request.ear,
                finger_info=finger_info,
            )

            if output_image is None:
                raise ValueError("AI model failed to generate try-on image")

            engine_used = AI_MODEL
            logger.info(f"[{result_id}] Try-on composite successful")

            # ── Step 7: Save output ────────────────────────────────────
            ext = ".png" if OUTPUT_FORMAT == "PNG" else ".jpg"
            output_filename = f"tryon_{result_id}{ext}"
            output_path = str(OUTPUT_DIR / output_filename)
            save_image(output_image, output_path, OUTPUT_QUALITY)

            result.output_image_path = output_path
            result.status = TryOnStatus.COMPLETED
            result.completed_at = datetime.utcnow()

            elapsed_ms = (time.time() - start_time) * 1000
            result.processing_time_ms = elapsed_ms

            logger.info(
                f"[{result_id}] Try-on completed in {elapsed_ms:.0f}ms "
                f"(engine: {engine_used}) -> {output_path}"
            )

        except Exception as e:
            result.status = TryOnStatus.FAILED
            result.error = str(e)
            result.completed_at = datetime.utcnow()
            elapsed_ms = (time.time() - start_time) * 1000
            result.processing_time_ms = elapsed_ms
            logger.error(f"[{result_id}] Try-on failed: {e}")

        return result

    def _get_finger_info(self, detections: BodyDetections, finger: str) -> str:
        """
        Extract finger position info from MediaPipe detections.
        Returns a human-readable description for the AI prompt.
        """
        if not detections.has_hands():
            return "no hand detected"

        hand = detections.hands[0]
        finger_names = {
            "index": "index finger",
            "middle": "middle finger",
            "ring": "ring finger (fourth finger)",
            "pinky": "pinky finger",
            "thumb": "thumb",
        }
        finger_name = finger_names.get(finger, finger)

        base = hand.get_finger_base(finger)
        tip = hand.get_finger_tip(finger)

        if base and tip:
            return (
                f"{finger_name} on the {'left' if hand.handedness == 'Left' else 'right'} hand, "
                f"base at ({base.x:.2f}, {base.y:.2f}), tip at ({tip.x:.2f}, {tip.y:.2f})"
            )

        return f"{finger_name} on the {'left' if hand.handedness == 'Left' else 'right'} hand"

    def _validate_detections(
        self, detections: BodyDetections, category: JewelryCategory
    ) -> dict:
        """Validate that required body parts were detected.

        Requirements per category:
        - Ring: at least one hand with visible fingers
        - Bracelet: wrist must be clearly visible
        - Necklace: neck must be fully visible
        - Earring: at least one ear must be visible
        """
        if category == JewelryCategory.RING:
            if not detections.has_hands():
                return {
                    "valid": False,
                    "message": "No hand detected. Please upload a photo showing your hand with fingers visible.",
                }

        elif category == JewelryCategory.BRACELET:
            if not detections.has_hands() and not detections.has_pose():
                return {
                    "valid": False,
                    "message": "No wrist detected. Please upload a photo showing your wrist clearly.",
                }

        elif category == JewelryCategory.NECKLACE:
            if not detections.has_face() and not detections.has_pose():
                return {
                    "valid": False,
                    "message": "No neck detected. Please upload a photo showing your neck and upper body.",
                }

        elif category == JewelryCategory.EARRING:
            if not detections.has_face():
                return {
                    "valid": False,
                    "message": "No face detected. Please upload a photo showing your face and ears clearly.",
                }

        return {"valid": True, "message": "OK"}
