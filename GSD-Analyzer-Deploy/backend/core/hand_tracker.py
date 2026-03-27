"""
Hand Tracking Module for Motion X
Uses MediaPipe to detect and track hand movements for more accurate GSD analysis
Supports MediaPipe Tasks API (0.10.x+) and legacy Solutions API
"""
import cv2
import numpy as np
import os
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass

# Handle MediaPipe - try new Tasks API first, then legacy Solutions
MEDIAPIPE_MODE = None  # "tasks", "solutions", or None

try:
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import (
        HandLandmarker, HandLandmarkerOptions, RunningMode
    )
    MEDIAPIPE_MODE = "tasks"
except (ImportError, AttributeError):
    try:
        import mediapipe as mp
        mp_hands = mp.solutions.hands
        mp_drawing = mp.solutions.drawing_utils
        MEDIAPIPE_MODE = "solutions"
    except (ImportError, AttributeError):
        MEDIAPIPE_MODE = None


@dataclass
class HandData:
    """Data about a detected hand"""
    hand_type: str  # "Left" or "Right"
    landmarks: List[Tuple[float, float, float]]  # 21 hand landmarks
    bbox: Tuple[int, int, int, int]  # x, y, width, height
    center: Tuple[float, float]  # Center point of hand
    is_open: bool  # Hand open or closed (gripping)
    finger_count: int  # Number of extended fingers


@dataclass
class HandMovementData:
    """Analyzed hand movement data for a video segment"""
    left_hand_detected: bool
    right_hand_detected: bool
    both_hands_used: bool
    dominant_hand: str  # "left", "right", "both", "none"

    # Movement metrics
    left_hand_distance: float  # Total distance moved (pixels)
    right_hand_distance: float
    left_hand_speed: float  # Average speed (pixels/frame)
    right_hand_speed: float

    # Grip detection
    left_grip_changes: int  # Number of grip/release actions
    right_grip_changes: int

    # Position info
    hands_came_together: bool  # Did hands meet during segment?
    hand_to_object_interaction: bool  # Detected interaction with object

    # Raw trajectory for AI
    movement_description: str


class HandTracker:
    """Tracks hands in video frames using MediaPipe"""

    def __init__(self):
        self.mode = MEDIAPIPE_MODE
        self.available = False
        self.hands = None

        if self.mode == "tasks":
            try:
                model_path = os.path.join(os.path.dirname(__file__), "hand_landmarker.task")
                if os.path.exists(model_path):
                    options = HandLandmarkerOptions(
                        base_options=BaseOptions(model_asset_path=model_path),
                        running_mode=RunningMode.IMAGE,
                        num_hands=2,
                        min_hand_detection_confidence=0.3,
                        min_hand_presence_confidence=0.3,
                        min_tracking_confidence=0.3,
                    )
                    self.hands = HandLandmarker.create_from_options(options)
                    self.available = True
                else:
                    print(f"[HandTracker] Model file not found: {model_path}")
            except Exception as e:
                print(f"[HandTracker] WARNING: Could not init Tasks API: {e}")

        elif self.mode == "solutions":
            try:
                self.hands = mp_hands.Hands(
                    static_image_mode=True,
                    max_num_hands=2,
                    min_detection_confidence=0.3,
                    min_tracking_confidence=0.3,
                )
                self.available = True
            except Exception as e:
                print(f"[HandTracker] WARNING: Could not init Solutions API: {e}")

    def detect_hands(self, frame: np.ndarray) -> List[HandData]:
        """
        Detect hands in a single frame

        Args:
            frame: BGR image from OpenCV

        Returns:
            List of HandData for each detected hand
        """
        if not self.available or self.hands is None:
            return []

        if self.mode == "tasks":
            return self._detect_hands_tasks(frame)
        else:
            return self._detect_hands_solutions(frame)

    def _detect_hands_tasks(self, frame: np.ndarray) -> List[HandData]:
        """Detect hands using Tasks API"""
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        result = self.hands.detect(mp_image)

        hands = []
        if result.hand_landmarks and result.handedness:
            h, w = frame.shape[:2]
            for hand_landmarks, handedness_list in zip(
                result.hand_landmarks, result.handedness
            ):
                hand_type = handedness_list[0].category_name

                landmarks = []
                x_coords = []
                y_coords = []
                for lm in hand_landmarks:
                    landmarks.append((lm.x, lm.y, lm.z))
                    x_coords.append(int(lm.x * w))
                    y_coords.append(int(lm.y * h))

                x_min, x_max = min(x_coords), max(x_coords)
                y_min, y_max = min(y_coords), max(y_coords)
                bbox = (x_min, y_min, x_max - x_min, y_max - y_min)
                center = (np.mean(x_coords), np.mean(y_coords))
                is_open, finger_count = self._analyze_hand_pose(landmarks)

                hands.append(HandData(
                    hand_type=hand_type,
                    landmarks=landmarks,
                    bbox=bbox,
                    center=center,
                    is_open=is_open,
                    finger_count=finger_count,
                ))
        return hands

    def _detect_hands_solutions(self, frame: np.ndarray) -> List[HandData]:
        """Detect hands using legacy Solutions API"""
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.hands.process(rgb_frame)

        hands = []
        if results.multi_hand_landmarks and results.multi_handedness:
            h, w = frame.shape[:2]
            for hand_landmarks, handedness in zip(
                results.multi_hand_landmarks, results.multi_handedness
            ):
                hand_type = handedness.classification[0].label

                landmarks = []
                x_coords = []
                y_coords = []
                for lm in hand_landmarks.landmark:
                    landmarks.append((lm.x, lm.y, lm.z))
                    x_coords.append(int(lm.x * w))
                    y_coords.append(int(lm.y * h))

                x_min, x_max = min(x_coords), max(x_coords)
                y_min, y_max = min(y_coords), max(y_coords)
                bbox = (x_min, y_min, x_max - x_min, y_max - y_min)
                center = (np.mean(x_coords), np.mean(y_coords))
                is_open, finger_count = self._analyze_hand_pose(landmarks)

                hands.append(HandData(
                    hand_type=hand_type,
                    landmarks=landmarks,
                    bbox=bbox,
                    center=center,
                    is_open=is_open,
                    finger_count=finger_count,
                ))
        return hands

    def _analyze_hand_pose(self, landmarks: List[Tuple[float, float, float]]) -> Tuple[bool, int]:
        """
        Analyze hand pose to determine if open/closed and finger count

        Returns:
            Tuple of (is_open, finger_count)
        """
        # Finger tip indices
        finger_tips = [4, 8, 12, 16, 20]  # Thumb, Index, Middle, Ring, Pinky
        finger_pips = [3, 6, 10, 14, 18]  # PIP joints

        extended_fingers = 0

        # Check thumb (different logic - horizontal comparison)
        if landmarks[4][0] > landmarks[3][0]:  # For right hand
            extended_fingers += 1

        # Check other fingers (tip above PIP = extended)
        for tip, pip in zip(finger_tips[1:], finger_pips[1:]):
            if landmarks[tip][1] < landmarks[pip][1]:  # Y is inverted
                extended_fingers += 1

        is_open = extended_fingers >= 3

        return is_open, extended_fingers

    def analyze_segment(
        self,
        frames: List[np.ndarray],
        fps: float = 30.0
    ) -> HandMovementData:
        """
        Analyze a video segment for hand movements

        Args:
            frames: List of BGR frames
            fps: Video frame rate

        Returns:
            HandMovementData with movement analysis
        """
        if not frames:
            return self._empty_movement_data()

        # Track hands across frames
        left_positions = []
        right_positions = []
        left_grips = []
        right_grips = []

        for frame in frames:
            hands = self.detect_hands(frame)

            left_hand = next((h for h in hands if h.hand_type == "Left"), None)
            right_hand = next((h for h in hands if h.hand_type == "Right"), None)

            if left_hand:
                left_positions.append(left_hand.center)
                left_grips.append(not left_hand.is_open)

            if right_hand:
                right_positions.append(right_hand.center)
                right_grips.append(not right_hand.is_open)

        # Calculate metrics
        left_detected = len(left_positions) > len(frames) * 0.3
        right_detected = len(right_positions) > len(frames) * 0.3

        left_distance = self._calculate_total_distance(left_positions)
        right_distance = self._calculate_total_distance(right_positions)

        left_speed = left_distance / len(frames) if frames else 0
        right_speed = right_distance / len(frames) if frames else 0

        left_grip_changes = self._count_changes(left_grips)
        right_grip_changes = self._count_changes(right_grips)

        # Check if hands came together
        hands_together = self._check_hands_together(left_positions, right_positions)

        # Determine dominant hand
        if left_detected and right_detected:
            if abs(left_distance - right_distance) < 50:
                dominant = "both"
            elif left_distance > right_distance:
                dominant = "left"
            else:
                dominant = "right"
        elif left_detected:
            dominant = "left"
        elif right_detected:
            dominant = "right"
        else:
            dominant = "none"

        # Generate movement description
        description = self._generate_movement_description(
            left_detected, right_detected, dominant,
            left_distance, right_distance,
            left_grip_changes, right_grip_changes,
            hands_together
        )

        return HandMovementData(
            left_hand_detected=left_detected,
            right_hand_detected=right_detected,
            both_hands_used=left_detected and right_detected,
            dominant_hand=dominant,
            left_hand_distance=left_distance,
            right_hand_distance=right_distance,
            left_hand_speed=left_speed,
            right_hand_speed=right_speed,
            left_grip_changes=left_grip_changes,
            right_grip_changes=right_grip_changes,
            hands_came_together=hands_together,
            hand_to_object_interaction=left_grip_changes > 0 or right_grip_changes > 0,
            movement_description=description
        )

    def _calculate_total_distance(self, positions: List[Tuple[float, float]]) -> float:
        """Calculate total distance traveled"""
        if len(positions) < 2:
            return 0

        total = 0
        for i in range(1, len(positions)):
            dx = positions[i][0] - positions[i-1][0]
            dy = positions[i][1] - positions[i-1][1]
            total += np.sqrt(dx*dx + dy*dy)

        return total

    def _count_changes(self, states: List[bool]) -> int:
        """Count number of state changes (grip/release)"""
        if len(states) < 2:
            return 0

        changes = 0
        for i in range(1, len(states)):
            if states[i] != states[i-1]:
                changes += 1

        return changes

    def _check_hands_together(
        self,
        left_pos: List[Tuple[float, float]],
        right_pos: List[Tuple[float, float]],
        threshold: float = 100
    ) -> bool:
        """Check if hands came close together during segment"""
        if not left_pos or not right_pos:
            return False

        # Sample positions to check
        min_len = min(len(left_pos), len(right_pos))

        for i in range(min_len):
            dx = left_pos[i][0] - right_pos[i][0]
            dy = left_pos[i][1] - right_pos[i][1]
            distance = np.sqrt(dx*dx + dy*dy)

            if distance < threshold:
                return True

        return False

    def _generate_movement_description(
        self,
        left_detected: bool,
        right_detected: bool,
        dominant: str,
        left_distance: float,
        right_distance: float,
        left_grips: int,
        right_grips: int,
        hands_together: bool
    ) -> str:
        """Generate human-readable movement description for AI"""
        parts = []

        # Hand usage
        if dominant == "both":
            parts.append("Both hands are active and moving similar amounts")
        elif dominant == "left":
            parts.append("Left hand is the primary moving hand")
        elif dominant == "right":
            parts.append("Right hand is the primary moving hand")
        else:
            parts.append("No clear hand movement detected")

        # Movement amount
        if left_detected:
            if left_distance > 200:
                parts.append(f"Left hand moved significantly ({left_distance:.0f}px)")
            elif left_distance > 50:
                parts.append(f"Left hand moved moderately ({left_distance:.0f}px)")

        if right_detected:
            if right_distance > 200:
                parts.append(f"Right hand moved significantly ({right_distance:.0f}px)")
            elif right_distance > 50:
                parts.append(f"Right hand moved moderately ({right_distance:.0f}px)")

        # Grip actions
        if left_grips > 0:
            parts.append(f"Left hand gripped/released {left_grips} time(s)")
        if right_grips > 0:
            parts.append(f"Right hand gripped/released {right_grips} time(s)")

        # Hands together
        if hands_together:
            parts.append("Hands came together during movement")

        return ". ".join(parts) + "."

    def _empty_movement_data(self) -> HandMovementData:
        """Return empty movement data"""
        return HandMovementData(
            left_hand_detected=False,
            right_hand_detected=False,
            both_hands_used=False,
            dominant_hand="none",
            left_hand_distance=0,
            right_hand_distance=0,
            left_hand_speed=0,
            right_hand_speed=0,
            left_grip_changes=0,
            right_grip_changes=0,
            hands_came_together=False,
            hand_to_object_interaction=False,
            movement_description="No hand movement detected"
        )

    def draw_hands(self, frame: np.ndarray, hands: List[HandData]) -> np.ndarray:
        """Draw hand landmarks on frame for visualization"""
        annotated = frame.copy()

        for hand in hands:
            # Draw bounding box
            x, y, w, h = hand.bbox
            color = (0, 255, 0) if hand.hand_type == "Right" else (255, 0, 0)
            cv2.rectangle(annotated, (x, y), (x+w, y+h), color, 2)

            # Draw label
            label = f"{hand.hand_type}: {'Open' if hand.is_open else 'Grip'}"
            cv2.putText(annotated, label, (x, y-10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

            # Draw center point
            cx, cy = int(hand.center[0]), int(hand.center[1])
            cv2.circle(annotated, (cx, cy), 5, color, -1)

        return annotated

    def close(self):
        """Release resources"""
        if self.hands is not None:
            try:
                if self.mode == "solutions":
                    self.hands.close()
            except:
                pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


def analyze_frames_for_hand_info(frames: List[np.ndarray]) -> Dict:
    """
    Convenience function to analyze frames and get hand info for AI prompt

    Returns:
        Dictionary with hand tracking information
    """
    with HandTracker() as tracker:
        movement_data = tracker.analyze_segment(frames)

        return {
            "hands_detected": {
                "left": movement_data.left_hand_detected,
                "right": movement_data.right_hand_detected,
                "both": movement_data.both_hands_used
            },
            "dominant_hand": movement_data.dominant_hand,
            "hand_usage_for_gsd": _map_to_gsd_hand_usage(movement_data),
            "grip_actions": {
                "left": movement_data.left_grip_changes,
                "right": movement_data.right_grip_changes
            },
            "hands_came_together": movement_data.hands_came_together,
            "movement_description": movement_data.movement_description
        }


def _map_to_gsd_hand_usage(data: HandMovementData) -> str:
    """Map hand tracking data to GSD hand usage categories"""
    if data.both_hands_used:
        if data.hands_came_together:
            return "both hands"  # Hands working together
        else:
            return "two hands"  # Each hand doing something separate
    elif data.left_hand_detected or data.right_hand_detected:
        return "one hand"
    else:
        return "either"  # Default when no hands detected
