"""
Video Processing Module for Motion X
Handles video loading, frame extraction, and preprocessing
"""
import cv2
import numpy as np
from pathlib import Path
from typing import List, Tuple, Generator
import tempfile
import base64
from PIL import Image
import io

import config


class VideoProcessor:
    """Handles video loading and frame extraction"""

    def __init__(self, video_path: str):
        self.video_path = video_path
        self.cap = None
        self.fps = 0
        self.frame_count = 0
        self.duration = 0
        self.width = 0
        self.height = 0
        self._load_video()

    def _load_video(self):
        """Load video and extract metadata"""
        self.cap = cv2.VideoCapture(self.video_path)
        if not self.cap.isOpened():
            raise ValueError(f"Could not open video: {self.video_path}")

        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.frame_count = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self.duration = self.frame_count / self.fps if self.fps > 0 else 0

    def get_metadata(self) -> dict:
        """Return video metadata"""
        return {
            "path": self.video_path,
            "fps": self.fps,
            "frame_count": self.frame_count,
            "duration_seconds": round(self.duration, 2),
            "width": self.width,
            "height": self.height,
            "resolution": f"{self.width}x{self.height}"
        }

    def extract_frames(self, sample_rate: int = None) -> Generator[Tuple[int, np.ndarray], None, None]:
        """
        Extract frames from video at specified sample rate

        Args:
            sample_rate: Extract every Nth frame (default from config)

        Yields:
            Tuple of (frame_number, frame_array)
        """
        if sample_rate is None:
            sample_rate = config.FRAME_SAMPLE_RATE

        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)  # Reset to beginning
        frame_num = 0

        while True:
            ret, frame = self.cap.read()
            if not ret:
                break

            if frame_num % sample_rate == 0:
                yield frame_num, frame

            frame_num += 1

    def get_frame_at(self, frame_number: int) -> np.ndarray:
        """Get a specific frame by number"""
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
        ret, frame = self.cap.read()
        if not ret:
            raise ValueError(f"Could not read frame {frame_number}")
        return frame

    def get_frame_at_time(self, time_seconds: float) -> np.ndarray:
        """Get frame at specific timestamp"""
        frame_num = int(time_seconds * self.fps)
        return self.get_frame_at(frame_num)

    def extract_segment(self, start_frame: int, end_frame: int) -> List[np.ndarray]:
        """Extract all frames in a segment"""
        frames = []
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

        for _ in range(end_frame - start_frame + 1):
            ret, frame = self.cap.read()
            if not ret:
                break
            frames.append(frame)

        return frames

    def frame_to_timestamp(self, frame_num: int) -> float:
        """Convert frame number to timestamp in seconds"""
        return frame_num / self.fps if self.fps > 0 else 0

    def timestamp_to_frame(self, timestamp: float) -> int:
        """Convert timestamp to frame number"""
        return int(timestamp * self.fps)

    def close(self):
        """Release video capture"""
        if self.cap:
            self.cap.release()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


def frame_to_base64(frame: np.ndarray, max_size: int = 1024) -> str:
    """
    Convert OpenCV frame to base64 string for API transmission

    Args:
        frame: OpenCV BGR frame
        max_size: Maximum dimension for resizing

    Returns:
        Base64 encoded JPEG string
    """
    # Resize if needed to reduce API payload
    height, width = frame.shape[:2]
    if max(height, width) > max_size:
        scale = max_size / max(height, width)
        new_width = int(width * scale)
        new_height = int(height * scale)
        frame = cv2.resize(frame, (new_width, new_height))

    # Convert BGR to RGB
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    # Convert to PIL Image
    pil_image = Image.fromarray(rgb_frame)

    # Encode to JPEG bytes
    buffer = io.BytesIO()
    pil_image.save(buffer, format="JPEG", quality=85)

    # Convert to base64
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def frames_to_gif(frames: List[np.ndarray], fps: float = 10, max_size: int = 480) -> bytes:
    """
    Convert list of frames to GIF for preview

    Args:
        frames: List of OpenCV BGR frames
        fps: Frames per second for GIF
        max_size: Maximum dimension

    Returns:
        GIF as bytes
    """
    if not frames:
        return b""

    pil_frames = []
    for frame in frames:
        # Resize
        height, width = frame.shape[:2]
        if max(height, width) > max_size:
            scale = max_size / max(height, width)
            new_width = int(width * scale)
            new_height = int(height * scale)
            frame = cv2.resize(frame, (new_width, new_height))

        # Convert BGR to RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        pil_frames.append(Image.fromarray(rgb_frame))

    # Create GIF
    buffer = io.BytesIO()
    duration = int(1000 / fps)  # milliseconds per frame
    pil_frames[0].save(
        buffer,
        format="GIF",
        save_all=True,
        append_images=pil_frames[1:],
        duration=duration,
        loop=0
    )

    return buffer.getvalue()


def save_temp_video(video_bytes: bytes, suffix: str = ".mp4") -> str:
    """
    Save uploaded video bytes to temporary file

    Returns:
        Path to temporary file
    """
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    temp_file.write(video_bytes)
    temp_file.close()
    return temp_file.name
