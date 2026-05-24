"""
Data models and schemas for the Jewelry Virtual Try-On Platform.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field, field_validator


# ── Enums ────────────────────────────────────────────────────────────────────

class JewelryCategory(str, Enum):
    RING = "rings"
    BRACELET = "bracelets"
    NECKLACE = "necklaces"
    EARRING = "earrings"


class ImageType(str, Enum):
    HAND = "hand"          # For rings, bracelets
    SELFIE = "selfie"      # For earrings, necklaces
    UPPER_BODY = "upper_body"  # For necklaces, earrings, bracelets


class TryOnStatus(str, Enum):
    PENDING = "pending"
    DETECTING = "detecting"
    PLACING = "placing"
    COMPOSITING = "compositing"
    COMPLETED = "completed"
    FAILED = "failed"


class FingerLandmark(str, Enum):
    THUMB_TIP = "thumb_tip"
    INDEX_TIP = "index_finger_tip"
    MIDDLE_TIP = "middle_finger_tip"
    RING_TIP = "ring_finger_tip"
    PINKY_TIP = "pinky_tip"
    INDEX_MCP = "index_mcp"
    MIDDLE_MCP = "middle_mcp"
    RING_MCP = "ring_mcp"
    PINKY_MCP = "pinky_mcp"
    WRIST = "wrist"


# ── Body Detection Models ───────────────────────────────────────────────────

class LandmarkPoint(BaseModel):
    """A single detected landmark point."""
    x: float  # Normalized [0, 1]
    y: float  # Normalized [0, 1]
    z: float = 0.0  # Depth
    visibility: float = 1.0
    name: str = ""

    def to_pixel(self, width: int, height: int) -> Tuple[int, int]:
        """Convert normalized coords to pixel coords."""
        return int(self.x * width), int(self.y * height)


class HandDetection(BaseModel):
    """Detected hand with landmarks."""
    landmarks: List[LandmarkPoint]
    handedness: str = "Right"  # Left or Right
    confidence: float = 0.0
    bbox: Optional[Tuple[int, int, int, int]] = None  # x, y, w, h

    def get_finger_base(self, finger: str) -> Optional[LandmarkPoint]:
        """Get the base landmark of a specific finger."""
        finger_map = {
            "index": 5, "middle": 9, "ring": 13, "pinky": 17, "thumb": 2
        }
        idx = finger_map.get(finger)
        if idx and idx < len(self.landmarks):
            return self.landmarks[idx]
        return None

    def get_finger_tip(self, finger: str) -> Optional[LandmarkPoint]:
        """Get the tip landmark of a specific finger."""
        finger_map = {
            "index": 8, "middle": 12, "ring": 16, "pinky": 20, "thumb": 4
        }
        idx = finger_map.get(finger)
        if idx and idx < len(self.landmarks):
            return self.landmarks[idx]
        return None

    def get_finger_pip(self, finger: str) -> Optional[LandmarkPoint]:
        """Get the PIP joint (proximal interphalangeal) of a finger."""
        finger_map = {
            "index": 6, "middle": 10, "ring": 14, "pinky": 18
        }
        idx = finger_map.get(finger)
        if idx and idx < len(self.landmarks):
            return self.landmarks[idx]
        return None

    def get_finger_dip(self, finger: str) -> Optional[LandmarkPoint]:
        """Get the DIP joint (distal interphalangeal) of a finger."""
        finger_map = {
            "index": 7, "middle": 11, "ring": 15, "pinky": 19
        }
        idx = finger_map.get(finger)
        if idx and idx < len(self.landmarks):
            return self.landmarks[idx]
        return None

    def get_wrist(self) -> Optional[LandmarkPoint]:
        """Get the wrist landmark."""
        if self.landmarks:
            return self.landmarks[0]
        return None


class FaceDetection(BaseModel):
    """Detected face with mesh landmarks."""
    landmarks: List[LandmarkPoint]
    confidence: float = 0.0
    bbox: Optional[Tuple[int, int, int, int]] = None

    def get_left_ear(self) -> Optional[LandmarkPoint]:
        """Get left ear landmark (index 234 from face mesh)."""
        idx = 234
        if idx < len(self.landmarks):
            return self.landmarks[idx]
        return None

    def get_right_ear(self) -> Optional[LandmarkPoint]:
        """Get right ear landmark (index 454 from face mesh)."""
        idx = 454
        if idx < len(self.landmarks):
            return self.landmarks[idx]
        return None

    def get_earlobe_left(self) -> Optional[LandmarkPoint]:
        """Approximate left earlobe position."""
        # Face mesh doesn't have earlobe directly; approximate from ear + jaw
        idx = 234
        if idx < len(self.landmarks):
            ear = self.landmarks[idx]
            # Offset downward
            return LandmarkPoint(
                x=ear.x,
                y=ear.y + 0.03,
                z=ear.z,
                name="left_earlobe"
            )
        return None

    def get_earlobe_right(self) -> Optional[LandmarkPoint]:
        """Approximate right earlobe position."""
        idx = 454
        if idx < len(self.landmarks):
            ear = self.landmarks[idx]
            return LandmarkPoint(
                x=ear.x,
                y=ear.y + 0.03,
                z=ear.z,
                name="right_earlobe"
            )
        return None

    def get_neck_top(self) -> Optional[LandmarkPoint]:
        """Get the top of the neck (chin area)."""
        # Chin is approximately index 152
        idx = 152
        if idx < len(self.landmarks):
            chin = self.landmarks[idx]
            return LandmarkPoint(
                x=chin.x,
                y=chin.y + 0.05,
                z=chin.z,
                name="neck_top"
            )
        return None

    def get_neck_edges(self) -> Tuple[Optional[LandmarkPoint], Optional[LandmarkPoint]]:
        """Get left and right neck edge points from jawline landmarks.

        Uses jawline landmarks 136 (right) and 365 (left) which are at the
        lower jaw near where the neck begins.
        Verified indices from MediaPipe Face Mesh (478 with refine=True):
          Right jaw (ear→chin):  93, 132, 58, 172, 136, 150, 149, 148
          Chin:                  152
          Left jaw  (chin→ear):  377, 378, 379, 365, 397, 288, 361, 323

        Returns (left_neck_edge, right_neck_edge) as LandmarkPoints.
        """
        right_idx = 136
        left_idx = 365

        left_edge = None
        right_edge = None

        if right_idx < len(self.landmarks):
            pt = self.landmarks[right_idx]
            right_edge = LandmarkPoint(
                x=pt.x,
                y=pt.y,
                z=pt.z,
                name="right_neck_edge"
            )

        if left_idx < len(self.landmarks):
            pt = self.landmarks[left_idx]
            left_edge = LandmarkPoint(
                x=pt.x,
                y=pt.y,
                z=pt.z,
                name="left_neck_edge"
            )

        return left_edge, right_edge


class PoseDetection(BaseModel):
    """Detected pose with landmarks."""
    landmarks: List[LandmarkPoint]
    confidence: float = 0.0

    def get_neck(self) -> Optional[LandmarkPoint]:
        """Get neck midpoint from shoulders."""
        left_shoulder = self._get_landmark(11)
        right_shoulder = self._get_landmark(12)
        if left_shoulder and right_shoulder:
            return LandmarkPoint(
                x=(left_shoulder.x + right_shoulder.x) / 2,
                y=(left_shoulder.y + right_shoulder.y) / 2,
                z=(left_shoulder.z + right_shoulder.z) / 2,
                name="neck_center"
            )
        return None

    def get_left_wrist(self) -> Optional[LandmarkPoint]:
        return self._get_landmark(15)

    def get_right_wrist(self) -> Optional[LandmarkPoint]:
        return self._get_landmark(16)

    def get_left_shoulder(self) -> Optional[LandmarkPoint]:
        return self._get_landmark(11)

    def get_right_shoulder(self) -> Optional[LandmarkPoint]:
        return self._get_landmark(12)

    def _get_landmark(self, idx: int) -> Optional[LandmarkPoint]:
        if 0 <= idx < len(self.landmarks):
            return self.landmarks[idx]
        return None


class BodyDetections(BaseModel):
    """All detections for a single image."""
    hands: List[HandDetection] = Field(default_factory=list)
    face: Optional[FaceDetection] = None
    pose: Optional[PoseDetection] = None
    image_width: int = 0
    image_height: int = 0

    def has_hands(self) -> bool:
        return len(self.hands) > 0

    def has_face(self) -> bool:
        return self.face is not None

    def has_pose(self) -> bool:
        return self.pose is not None


# ── Jewelry Catalog Models ──────────────────────────────────────────────────

class JewelryItem(BaseModel):
    """A jewelry item from the catalog."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str
    category: JewelryCategory
    description: str = ""
    image_path: str = ""  # Path to jewelry image (PNG with transparency)
    thumbnail_path: str = ""
    price: Optional[float] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    # Physical dimensions (for realistic scaling)
    width_mm: float = 10.0
    height_mm: float = 10.0
    band_width_mm: float = 2.0  # Ring band width (thickness along finger) in mm

    # Placement hints
    anchor_point: str = "auto"  # auto, or specific landmark name
    scale_override: Optional[float] = None
    rotation_offset: float = 0.0  # Degrees


class JewelryCatalog(BaseModel):
    """The complete jewelry catalog."""
    items: Dict[str, List[JewelryItem]] = Field(default_factory=lambda: {
        "rings": [],
        "bracelets": [],
        "necklaces": [],
        "earrings": [],
    })

    def get_item(self, category: str, item_id: str) -> Optional[JewelryItem]:
        for item in self.items.get(category, []):
            if item.id == item_id:
                return item
        return None

    def get_category(self, category: str) -> List[JewelryItem]:
        return self.items.get(category, [])


# ── Try-On Request / Response Models ────────────────────────────────────────

class TryOnRequest(BaseModel):
    """Request for a virtual try-on."""
    jewelry_category: JewelryCategory
    jewelry_id: str
    image_type: ImageType = ImageType.SELFIE
    finger: str = "ring"  # For rings: which finger
    ear: str = "both"  # For earrings: left, right, or both
    enable_shadow: bool = True
    enable_reflection: bool = True
    output_format: str = "PNG"

    # User-specified dimensions (override catalog defaults)
    width_mm: Optional[float] = None
    height_mm: Optional[float] = None
    band_width_mm: Optional[float] = None


class TryOnResult(BaseModel):
    """Result of a virtual try-on."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: TryOnStatus = TryOnStatus.PENDING
    input_image_path: str = ""
    output_image_path: str = ""
    jewelry_category: JewelryCategory
    jewelry_id: str
    detections: Optional[BodyDetections] = None
    error: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    processing_time_ms: Optional[float] = None


class CatalogResponse(BaseModel):
    """Response containing catalog items."""
    categories: Dict[str, List[Dict[str, Any]]]


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = "ok"
    version: str = "1.0.0"
    detections_available: bool = False
