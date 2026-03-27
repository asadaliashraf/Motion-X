"""
Motion Detection Module for Motion X
Detects and segments movements in video frames
"""
import cv2
import numpy as np
from typing import List, Tuple, Optional
from dataclasses import dataclass

import config


@dataclass
class MotionSegment:
    """Represents a detected motion segment"""
    segment_id: int
    start_frame: int
    end_frame: int
    start_time: float
    end_time: float
    duration: float
    motion_intensity: float  # Average motion during segment
    key_frame: int  # Most representative frame

    def to_dict(self) -> dict:
        return {
            "segment_id": self.segment_id,
            "start_frame": self.start_frame,
            "end_frame": self.end_frame,
            "start_time": round(self.start_time, 3),
            "end_time": round(self.end_time, 3),
            "duration": round(self.duration, 3),
            "motion_intensity": round(self.motion_intensity, 4),
            "key_frame": self.key_frame
        }


class MotionDetector:
    """Detects and segments motion in video frames"""

    def __init__(
        self,
        motion_threshold: float = None,
        min_segment_frames: int = None,
        max_segment_frames: int = None
    ):
        self.motion_threshold = motion_threshold or config.MIN_MOTION_THRESHOLD
        self.min_segment_frames = min_segment_frames or config.SEGMENT_MIN_FRAMES
        self.max_segment_frames = max_segment_frames or config.SEGMENT_MAX_FRAMES

        # Background subtractor for motion detection
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=100,
            varThreshold=50,
            detectShadows=False
        )

    def calculate_frame_difference(self, frame1: np.ndarray, frame2: np.ndarray) -> float:
        """
        Calculate motion difference between two frames

        Returns:
            Normalized difference (0-1)
        """
        # Convert to grayscale
        gray1 = cv2.cvtColor(frame1, cv2.COLOR_BGR2GRAY)
        gray2 = cv2.cvtColor(frame2, cv2.COLOR_BGR2GRAY)

        # Apply Gaussian blur to reduce noise
        gray1 = cv2.GaussianBlur(gray1, (5, 5), 0)
        gray2 = cv2.GaussianBlur(gray2, (5, 5), 0)

        # Calculate absolute difference
        diff = cv2.absdiff(gray1, gray2)

        # Threshold the difference
        _, thresh = cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)

        # Calculate percentage of changed pixels
        total_pixels = thresh.shape[0] * thresh.shape[1]
        changed_pixels = np.count_nonzero(thresh)

        return changed_pixels / total_pixels

    def detect_motion_in_frame(self, frame: np.ndarray) -> Tuple[float, np.ndarray]:
        """
        Detect motion using background subtraction

        Returns:
            Tuple of (motion_ratio, foreground_mask)
        """
        # Apply background subtractor
        fg_mask = self.bg_subtractor.apply(frame)

        # Apply morphological operations to clean up mask
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel)
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel)

        # Calculate motion ratio
        total_pixels = fg_mask.shape[0] * fg_mask.shape[1]
        motion_pixels = np.count_nonzero(fg_mask)
        motion_ratio = motion_pixels / total_pixels

        return motion_ratio, fg_mask

    def segment_video(
        self,
        frames: List[Tuple[int, np.ndarray]],
        fps: float
    ) -> List[MotionSegment]:
        """
        Segment video into motion sequences

        Args:
            frames: List of (frame_number, frame) tuples
            fps: Video frames per second

        Returns:
            List of MotionSegment objects
        """
        if len(frames) < 2:
            return []

        segments = []
        motion_scores = []

        # Reset background subtractor
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=100,
            varThreshold=50,
            detectShadows=False
        )

        # Calculate motion for each frame
        prev_frame = frames[0][1]
        for frame_num, frame in frames:
            diff = self.calculate_frame_difference(prev_frame, frame)
            motion_ratio, _ = self.detect_motion_in_frame(frame)

            # Combine both metrics
            combined_score = (diff + motion_ratio) / 2
            motion_scores.append((frame_num, combined_score, frame))
            prev_frame = frame

        # Find motion segments
        in_segment = False
        segment_start = 0
        segment_scores = []
        segment_frames = []
        segment_id = 0

        for i, (frame_num, score, frame) in enumerate(motion_scores):
            if score > self.motion_threshold:
                if not in_segment:
                    # Start new segment
                    in_segment = True
                    segment_start = frame_num
                    segment_scores = [score]
                    segment_frames = [frame_num]
                else:
                    # Continue segment
                    segment_scores.append(score)
                    segment_frames.append(frame_num)

                    # Check if segment is too long
                    if len(segment_frames) >= self.max_segment_frames:
                        # Force end segment
                        segments.append(self._create_segment(
                            segment_id, segment_frames, segment_scores, fps
                        ))
                        segment_id += 1
                        in_segment = False
                        segment_frames = []
                        segment_scores = []
            else:
                if in_segment:
                    # Check if segment is long enough
                    if len(segment_frames) >= self.min_segment_frames:
                        segments.append(self._create_segment(
                            segment_id, segment_frames, segment_scores, fps
                        ))
                        segment_id += 1

                    in_segment = False
                    segment_frames = []
                    segment_scores = []

        # Handle last segment
        if in_segment and len(segment_frames) >= self.min_segment_frames:
            segments.append(self._create_segment(
                segment_id, segment_frames, segment_scores, fps
            ))

        return segments

    def _create_segment(
        self,
        segment_id: int,
        frames: List[int],
        scores: List[float],
        fps: float
    ) -> MotionSegment:
        """Create a MotionSegment from frame data"""
        start_frame = frames[0]
        end_frame = frames[-1]
        start_time = start_frame / fps
        end_time = end_frame / fps
        duration = end_time - start_time
        motion_intensity = np.mean(scores)

        # Key frame is the one with highest motion
        max_score_idx = np.argmax(scores)
        key_frame = frames[max_score_idx]

        return MotionSegment(
            segment_id=segment_id,
            start_frame=start_frame,
            end_frame=end_frame,
            start_time=start_time,
            end_time=end_time,
            duration=duration,
            motion_intensity=motion_intensity,
            key_frame=key_frame
        )

    def merge_close_segments(
        self,
        segments: List[MotionSegment],
        gap_threshold_frames: int = 10
    ) -> List[MotionSegment]:
        """
        Merge segments that are very close together

        Args:
            segments: List of segments to merge
            gap_threshold_frames: Maximum gap to merge

        Returns:
            Merged segments
        """
        if len(segments) < 2:
            return segments

        merged = []
        current = segments[0]

        for next_seg in segments[1:]:
            gap = next_seg.start_frame - current.end_frame

            if gap <= gap_threshold_frames:
                # Merge segments
                current = MotionSegment(
                    segment_id=current.segment_id,
                    start_frame=current.start_frame,
                    end_frame=next_seg.end_frame,
                    start_time=current.start_time,
                    end_time=next_seg.end_time,
                    duration=next_seg.end_time - current.start_time,
                    motion_intensity=(current.motion_intensity + next_seg.motion_intensity) / 2,
                    key_frame=current.key_frame if current.motion_intensity > next_seg.motion_intensity else next_seg.key_frame
                )
            else:
                merged.append(current)
                current = MotionSegment(
                    segment_id=len(merged),
                    start_frame=next_seg.start_frame,
                    end_frame=next_seg.end_frame,
                    start_time=next_seg.start_time,
                    end_time=next_seg.end_time,
                    duration=next_seg.duration,
                    motion_intensity=next_seg.motion_intensity,
                    key_frame=next_seg.key_frame
                )

        merged.append(current)

        # Renumber segment IDs
        for i, seg in enumerate(merged):
            seg.segment_id = i

        return merged


def detect_hand_regions(frame: np.ndarray) -> List[Tuple[int, int, int, int]]:
    """
    Detect potential hand regions in frame using skin color detection

    Returns:
        List of bounding boxes (x, y, w, h)
    """
    # Convert to HSV for skin detection
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    # Define skin color range (adjust based on lighting)
    lower_skin = np.array([0, 20, 70], dtype=np.uint8)
    upper_skin = np.array([20, 255, 255], dtype=np.uint8)

    # Create mask for skin
    mask = cv2.inRange(hsv, lower_skin, upper_skin)

    # Clean up mask
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = cv2.dilate(mask, kernel, iterations=2)

    # Find contours
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    # Filter and get bounding boxes
    hand_regions = []
    min_area = frame.shape[0] * frame.shape[1] * 0.01  # At least 1% of frame
    max_area = frame.shape[0] * frame.shape[1] * 0.3   # At most 30% of frame

    for contour in contours:
        area = cv2.contourArea(contour)
        if min_area < area < max_area:
            x, y, w, h = cv2.boundingRect(contour)
            hand_regions.append((x, y, w, h))

    return hand_regions
