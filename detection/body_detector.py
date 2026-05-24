"""
Body detection engine using MediaPipe for hand, face, and pose detection.
Detects all relevant body parts for jewelry placement.
"""

import sys
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import mediapipe as mp
import numpy as np
from loguru import logger

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from models import (
    BodyDetections,
    FaceDetection,
    HandDetection,
    LandmarkPoint,
    PoseDetection,
)

# MediaPipe hand landmark names (21 landmarks)
HAND_LANDMARK_NAMES = [
    "wrist",
    "thumb_cmc", "thumb_mcp", "thumb_ip", "thumb_tip",
    "index_mcp", "index_pip", "index_dip", "index_tip",
    "middle_mcp", "middle_pip", "middle_dip", "middle_tip",
    "ring_mcp", "ring_pip", "ring_dip", "ring_tip",
    "pinky_mcp", "pinky_pip", "pinky_dip", "pinky_tip",
]


class BodyDetector:
    """
    Detects hands, face mesh, and pose landmarks in an image
    for jewelry virtual try-on placement.
    """

    def __init__(
        self,
        hand_detection_confidence: float = 0.7,
        hand_tracking_confidence: float = 0.6,
        face_detection_confidence: float = 0.7,
        face_mesh_confidence: float = 0.7,
        pose_detection_confidence: float = 0.6,
        pose_tracking_confidence: float = 0.5,
    ):
        self.hand_detection_confidence = hand_detection_confidence
        self.hand_tracking_confidence = hand_tracking_confidence
        self.face_detection_confidence = face_detection_confidence
        self.face_mesh_confidence = face_mesh_confidence
        self.pose_detection_confidence = pose_detection_confidence
        self.pose_tracking_confidence = pose_tracking_confidence

        # Initialize MediaPipe solutions
        self._init_hands()
        self._init_face_mesh()
        self._init_pose()

        logger.info("BodyDetector initialized with MediaPipe")

    def _init_hands(self):
        """Initialize MediaPipe Hands."""
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            static_image_mode=True,
            max_num_hands=2,
            min_detection_confidence=self.hand_detection_confidence,
            min_tracking_confidence=self.hand_tracking_confidence,
        )

    def _init_face_mesh(self):
        """Initialize MediaPipe Face Mesh."""
        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            static_image_mode=True,
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=self.face_detection_confidence,
            min_tracking_confidence=self.face_mesh_confidence,
        )

    def _init_pose(self):
        """Initialize MediaPipe Pose."""
        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose(
            static_image_mode=True,
            min_detection_confidence=self.pose_detection_confidence,
            min_tracking_confidence=self.pose_tracking_confidence,
        )

    def detect(self, image: np.ndarray) -> BodyDetections:
        """
        Run all detections on an image.

        Args:
            image: BGR image (OpenCV format) as numpy array

        Returns:
            BodyDetections with all detected landmarks
        """
        h, w = image.shape[:2]
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

        # Run all detections
        hands = self._detect_hands(rgb_image, w, h)
        face = self._detect_face(rgb_image, w, h)
        pose = self._detect_pose(rgb_image, w, h)

        detections = BodyDetections(
            hands=hands,
            face=face,
            pose=pose,
            image_width=w,
            image_height=h,
        )

        logger.info(
            f"Detection results: {len(hands)} hands, "
            f"face={'detected' if face else 'none'}, "
            f"pose={'detected' if pose else 'none'}"
        )

        return detections

    def _detect_hands(
        self, rgb_image: np.ndarray, width: int, height: int
    ) -> List[HandDetection]:
        """Detect hands and their landmarks."""
        results = self.hands.process(rgb_image)
        hand_detections = []

        if results.multi_hand_landmarks and results.multi_handedness:
            for hand_landmarks, handedness_info in zip(
                results.multi_hand_landmarks, results.multi_handedness
            ):
                landmarks = []
                for idx, lm in enumerate(hand_landmarks.landmark):
                    name = HAND_LANDMARK_NAMES[idx] if idx < len(HAND_LANDMARK_NAMES) else f"point_{idx}"
                    landmarks.append(
                        LandmarkPoint(
                            x=lm.x,
                            y=lm.y,
                            z=lm.z,
                            visibility=lm.visibility if hasattr(lm, "visibility") else 1.0,
                            name=name,
                        )
                    )

                # Compute bounding box
                xs = [lm.x for lm in landmarks]
                ys = [lm.y for lm in landmarks]
                x_min, x_max = min(xs), max(xs)
                y_min, y_max = min(ys), max(ys)
                padding = 0.05
                bbox = (
                    int((x_min - padding) * width),
                    int((y_min - padding) * height),
                    int((x_max + padding - x_min + padding) * width),
                    int((y_max + padding - y_min + padding) * height),
                )

                # Get handedness
                handedness = handedness_info.classification[0].label
                confidence = handedness_info.classification[0].score

                hand_detections.append(
                    HandDetection(
                        landmarks=landmarks,
                        handedness=handedness,
                        confidence=confidence,
                        bbox=bbox,
                    )
                )

        return hand_detections

    def _detect_face(
        self, rgb_image: np.ndarray, width: int, height: int
    ) -> Optional[FaceDetection]:
        """Detect face mesh landmarks."""
        results = self.face_mesh.process(rgb_image)

        if results.multi_face_landmarks:
            face_landmarks = results.multi_face_landmarks[0]
            landmarks = []
            for idx, lm in enumerate(face_landmarks.landmark):
                landmarks.append(
                    LandmarkPoint(
                        x=lm.x,
                        y=lm.y,
                        z=lm.z,
                        visibility=1.0,
                        name=f"face_{idx}",
                    )
                )

            # Compute face bounding box
            xs = [lm.x for lm in landmarks]
            ys = [lm.y for lm in landmarks]
            x_min, x_max = min(xs), max(xs)
            y_min, y_max = min(ys), max(ys)
            bbox = (
                int(x_min * width),
                int(y_min * height),
                int((x_max - x_min) * width),
                int((y_max - y_min) * height),
            )

            return FaceDetection(
                landmarks=landmarks,
                confidence=1.0,
                bbox=bbox,
            )

        return None

    def _detect_pose(
        self, rgb_image: np.ndarray, width: int, height: int
    ) -> Optional[PoseDetection]:
        """Detect pose landmarks."""
        results = self.pose.process(rgb_image)

        if results.pose_landmarks:
            landmarks = []
            for idx, lm in enumerate(results.pose_landmarks.landmark):
                landmarks.append(
                    LandmarkPoint(
                        x=lm.x,
                        y=lm.y,
                        z=lm.z,
                        visibility=lm.visibility,
                        name=f"pose_{idx}",
                    )
                )

            return PoseDetection(
                landmarks=landmarks,
                confidence=1.0,
            )

        return None

    def close(self):
        """Release MediaPipe resources."""
        self.hands.close()
        self.face_mesh.close()
        self.pose.close()
        logger.info("BodyDetector resources released")

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass
