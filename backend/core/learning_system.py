"""
Learning System for Motion X
Stores user corrections and uses them to improve future suggestions

This system learns from your corrections over time:
1. When you correct an AI suggestion, the correction is saved
2. Future similar videos will check against learned patterns
3. Confidence is boosted for codes that match learned patterns
"""
import json
import os
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass, asdict
import hashlib

# File to store learned corrections
LEARNING_DATA_FILE = "learned_corrections.json"


@dataclass
class LearnedCorrection:
    """A learned correction from user feedback"""
    # What the AI suggested
    ai_suggested_code: str
    ai_confidence: float

    # What the user chose
    correct_code: str

    # Context about the movement
    movement_description: str
    hand_usage: str
    duration: float

    # Metadata
    timestamp: str
    video_name: str

    # Feature hash for matching similar movements
    feature_hash: str


class LearningSystem:
    """Learns from user corrections to improve future suggestions"""

    def __init__(self, data_file: str = None):
        self.data_file = data_file or LEARNING_DATA_FILE
        self.corrections: List[LearnedCorrection] = []
        self._load_data()

    def _load_data(self):
        """Load learned corrections from DB first, fallback to JSON file."""
        try:
            from services.db_service import get_all_corrections
            rows = get_all_corrections()
            if rows:
                self.corrections = [
                    LearnedCorrection(**c) for c in rows
                ]
                return
        except Exception as e:
            print(f"[Learning] DB load failed, falling back to file: {e}")

        # Fallback: load from JSON file
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.corrections = [
                        LearnedCorrection(**c) for c in data.get('corrections', [])
                    ]
            except Exception as e:
                print(f"Warning: Could not load learning data: {e}")
                self.corrections = []
        else:
            self.corrections = []

    def _save_data(self):
        """Save learned corrections to JSON file (legacy backup)."""
        try:
            data = {
                'version': 1,
                'last_updated': datetime.now().isoformat(),
                'total_corrections': len(self.corrections),
                'corrections': [asdict(c) for c in self.corrections]
            }
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Warning: Could not save learning data: {e}")

    def _create_feature_hash(
        self,
        movement_description: str,
        hand_usage: str,
        duration: float
    ) -> str:
        """Create a hash of movement features for matching similar movements"""
        # Normalize and extract key features
        desc_lower = movement_description.lower()

        # Extract key action words
        action_words = []
        keywords = ['pick', 'place', 'fold', 'cut', 'align', 'push', 'pull',
                   'grab', 'release', 'move', 'slide', 'lift', 'drop',
                   'reach', 'grasp', 'hold', 'position', 'adjust']

        for word in keywords:
            if word in desc_lower:
                action_words.append(word)

        # Create feature string
        features = f"{'-'.join(sorted(action_words))}|{hand_usage}|{round(duration, 1)}"

        # Hash it
        return hashlib.md5(features.encode()).hexdigest()[:12]

    def record_correction(
        self,
        ai_suggested_code: str,
        ai_confidence: float,
        correct_code: str,
        movement_description: str,
        hand_usage: str,
        duration: float,
        video_name: str = "unknown"
    ):
        """
        Record a user correction for learning

        Args:
            ai_suggested_code: What the AI originally suggested
            ai_confidence: AI's confidence in the suggestion
            correct_code: What the user selected as correct
            movement_description: Description of the movement
            hand_usage: Hand usage (one hand, two hands, etc.)
            duration: Duration of movement in seconds
            video_name: Name of the video file
        """
        # Don't record if AI was correct
        if ai_suggested_code == correct_code:
            return

        feature_hash = self._create_feature_hash(
            movement_description, hand_usage, duration
        )

        correction = LearnedCorrection(
            ai_suggested_code=ai_suggested_code,
            ai_confidence=ai_confidence,
            correct_code=correct_code,
            movement_description=movement_description,
            hand_usage=hand_usage,
            duration=duration,
            timestamp=datetime.now().isoformat(),
            video_name=video_name,
            feature_hash=feature_hash
        )

        self.corrections.append(correction)
        self._save_data()

        # Also persist to DB
        try:
            from services.db_service import save_learning_correction
            save_learning_correction(
                ai_suggested_code=ai_suggested_code,
                ai_confidence=ai_confidence,
                correct_code=correct_code,
                movement_description=movement_description,
                hand_usage=hand_usage,
                duration=duration,
                video_name=video_name,
                feature_hash=feature_hash,
            )
        except Exception as e:
            print(f"[Learning] DB save failed: {e}")

    def get_suggestions_boost(
        self,
        movement_description: str,
        hand_usage: str,
        duration: float,
        ai_suggestions: List[Dict]
    ) -> List[Dict]:
        """
        Adjust AI suggestions based on learned corrections

        Args:
            movement_description: Description of current movement
            hand_usage: Hand usage
            duration: Duration in seconds
            ai_suggestions: Original AI suggestions

        Returns:
            Adjusted suggestions with boosted/lowered confidence
        """
        if not self.corrections or not ai_suggestions:
            return ai_suggestions

        # Create feature hash for current movement
        current_hash = self._create_feature_hash(
            movement_description, hand_usage, duration
        )

        # Find matching corrections
        matching_corrections = []
        for correction in self.corrections:
            # Check for exact hash match
            if correction.feature_hash == current_hash:
                matching_corrections.append(correction)
                continue

            # Check for similar description
            if self._descriptions_similar(
                movement_description,
                correction.movement_description
            ):
                matching_corrections.append(correction)

        if not matching_corrections:
            return ai_suggestions

        # Adjust suggestions based on corrections
        adjusted = []
        learned_codes = {}

        # Count how often each code was the correct answer
        for correction in matching_corrections:
            code = correction.correct_code
            learned_codes[code] = learned_codes.get(code, 0) + 1

        for suggestion in ai_suggestions:
            code = suggestion.get('code', '')
            adjusted_suggestion = suggestion.copy()

            # Boost confidence if this code was previously correct
            if code in learned_codes:
                boost = min(0.15, learned_codes[code] * 0.05)  # Up to 15% boost
                adjusted_suggestion['confidence'] = min(
                    0.95,
                    suggestion.get('confidence', 0) + boost
                )
                adjusted_suggestion['learned_boost'] = True

            # Lower confidence if this code was previously wrong
            wrong_count = sum(
                1 for c in matching_corrections
                if c.ai_suggested_code == code and c.correct_code != code
            )
            if wrong_count > 0:
                penalty = min(0.2, wrong_count * 0.05)  # Up to 20% penalty
                adjusted_suggestion['confidence'] = max(
                    0.1,
                    suggestion.get('confidence', 0) - penalty
                )

            adjusted.append(adjusted_suggestion)

        # Add any learned codes that aren't in the suggestions
        existing_codes = {s.get('code', '') for s in adjusted}
        for code, count in learned_codes.items():
            if code not in existing_codes and count >= 2:
                # Add as a new suggestion based on learned pattern
                adjusted.append({
                    'code': code,
                    'confidence': 0.6 + min(0.2, count * 0.05),
                    'reasoning': f'Based on {count} previous similar movements',
                    'learned_suggestion': True
                })

        # Sort by confidence
        adjusted.sort(key=lambda x: x.get('confidence', 0), reverse=True)

        return adjusted

    def _descriptions_similar(self, desc1: str, desc2: str, threshold: float = 0.3) -> bool:
        """Check if two descriptions are similar using word overlap"""
        words1 = set(desc1.lower().split())
        words2 = set(desc2.lower().split())

        # Remove common words
        stopwords = {'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been',
                    'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will',
                    'would', 'could', 'should', 'may', 'might', 'must', 'and',
                    'or', 'but', 'if', 'then', 'else', 'when', 'at', 'by', 'for',
                    'with', 'about', 'to', 'from', 'in', 'on', 'of'}

        words1 = words1 - stopwords
        words2 = words2 - stopwords

        if not words1 or not words2:
            return False

        # Calculate Jaccard similarity
        intersection = len(words1 & words2)
        union = len(words1 | words2)

        similarity = intersection / union if union > 0 else 0

        return similarity >= threshold

    def get_statistics(self) -> Dict:
        """Get learning system statistics"""
        if not self.corrections:
            return {
                'total_corrections': 0,
                'unique_videos': 0,
                'most_corrected_codes': [],
                'most_common_correct_codes': []
            }

        # Count corrections per AI-suggested code
        ai_code_counts = {}
        correct_code_counts = {}

        for correction in self.corrections:
            ai_code = correction.ai_suggested_code
            correct_code = correction.correct_code

            ai_code_counts[ai_code] = ai_code_counts.get(ai_code, 0) + 1
            correct_code_counts[correct_code] = correct_code_counts.get(correct_code, 0) + 1

        # Sort by count
        most_corrected = sorted(
            ai_code_counts.items(),
            key=lambda x: x[1],
            reverse=True
        )[:5]

        most_common_correct = sorted(
            correct_code_counts.items(),
            key=lambda x: x[1],
            reverse=True
        )[:5]

        unique_videos = len(set(c.video_name for c in self.corrections))

        return {
            'total_corrections': len(self.corrections),
            'unique_videos': unique_videos,
            'most_corrected_codes': most_corrected,
            'most_common_correct_codes': most_common_correct
        }

    def get_code_accuracy(self, code: str) -> Optional[Dict]:
        """Get accuracy statistics for a specific code"""
        times_suggested = 0
        times_correct = 0
        times_wrong = 0

        for correction in self.corrections:
            if correction.ai_suggested_code == code:
                times_suggested += 1
                if correction.correct_code == code:
                    times_correct += 1
                else:
                    times_wrong += 1

        if times_suggested == 0:
            return None

        return {
            'code': code,
            'times_suggested': times_suggested,
            'times_correct': times_correct,
            'times_wrong': times_wrong,
            'accuracy': times_correct / times_suggested if times_suggested > 0 else 0
        }

    def export_corrections(self, filepath: str):
        """Export corrections to a file for backup or analysis"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump({
                'exported_at': datetime.now().isoformat(),
                'corrections': [asdict(c) for c in self.corrections]
            }, f, indent=2)

    def clear_all(self):
        """Clear all learned corrections (use with caution!)"""
        self.corrections = []
        self._save_data()
        try:
            from services.db_service import clear_all_corrections
            clear_all_corrections()
        except Exception as e:
            print(f"[Learning] DB clear failed: {e}")


# Global instance for easy access
_learning_system = None


def get_learning_system() -> LearningSystem:
    """Get the global learning system instance"""
    global _learning_system
    if _learning_system is None:
        _learning_system = LearningSystem()
    return _learning_system
