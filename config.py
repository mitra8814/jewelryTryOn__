"""
Configuration for the Jewelry Virtual Try-On Platform.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env file from project directory
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

# ── Base Paths ──────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "output"
CATALOG_DIR = BASE_DIR / "catalog"
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

# Ensure directories exist
for d in [UPLOAD_DIR, OUTPUT_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ── Server Settings ─────────────────────────────────────────────────────────
HOST = os.getenv("JEWELRY_HOST", "0.0.0.0")
PORT = int(os.getenv("JEWELRY_PORT", "8000"))
DEBUG = os.getenv("JEWELRY_DEBUG", "true").lower() == "true"

# ── Detection Settings ──────────────────────────────────────────────────────
HAND_DETECTION_CONFIDENCE = 0.7
HAND_TRACKING_CONFIDENCE = 0.6
FACE_DETECTION_CONFIDENCE = 0.7
FACE_MESH_CONFIDENCE = 0.7
POSE_DETECTION_CONFIDENCE = 0.6
POSE_TRACKING_CONFIDENCE = 0.5

# ── Jewelry Categories ──────────────────────────────────────────────────────
JEWELRY_CATEGORIES = ["rings", "bracelets", "necklaces", "earrings"]

# ── Supported Image Formats ─────────────────────────────────────────────────
SUPPORTED_IMAGE_FORMATS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_SIZE_MB = 10
MAX_IMAGE_DIMENSION = 2048

# ── Output Settings ─────────────────────────────────────────────────────────
OUTPUT_QUALITY = 95
OUTPUT_FORMAT = "PNG"

# ── Blending Settings ───────────────────────────────────────────────────────
FEATHER_RADIUS = 15
SHADOW_OPACITY = 0.3
SHADOW_BLUR = 5
REFLECTION_OPACITY = 0.15

# ── Placement Defaults ──────────────────────────────────────────────────────
RING_SCALE_FACTOR = 1.0
BRACELET_SCALE_FACTOR = 1.0
NECKLACE_SCALE_FACTOR = 1.0
EARRING_SCALE_FACTOR = 1.0

# ── AI Settings ──────────────────────────────────────────────────────────────
AI_API_KEY = os.getenv("AI_API_KEY", "")
AI_MODEL = os.getenv("AI_MODEL", "google/gemini-3.1-flash-image-preview")

# ── Try-On Engine ───────────────────────────────────────────────────────────
# "ai" = use AI image generation (requires API key), "mediapipe" = use local detection
TRYON_ENGINE = os.getenv("TRYON_ENGINE", "ai")

# ── Logging ─────────────────────────────────────────────────────────────────
LOG_LEVEL = os.getenv("JEWELRY_LOG_LEVEL", "INFO")
