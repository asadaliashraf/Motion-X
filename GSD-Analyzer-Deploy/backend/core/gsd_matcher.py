"""
GSD Code Matching Module for Motion X
Handles GSD database operations and code matching logic
"""
import json
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

import config


class ReviewStatus(Enum):
    """Status of a movement analysis"""
    PENDING = "pending"          # Not yet reviewed
    AUTO_ACCEPTED = "auto_accepted"  # Above confidence threshold
    CONFIRMED = "confirmed"      # Human confirmed
    MODIFIED = "modified"        # Human changed the code
    REJECTED = "rejected"        # Human rejected, needs re-analysis


@dataclass
class AnalyzedMovement:
    """Represents an analyzed movement with GSD code assignment"""
    segment_id: int
    start_time: float
    end_time: float
    duration: float

    # AI Analysis
    movement_description: str
    hand_usage: str
    ai_suggestions: List[Dict] = field(default_factory=list)

    # Final Assignment
    assigned_code: Optional[str] = None
    assigned_tmu: float = 0.0
    confidence: float = 0.0
    status: ReviewStatus = ReviewStatus.PENDING

    # Notes
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "segment_id": self.segment_id,
            "start_time": round(self.start_time, 3),
            "end_time": round(self.end_time, 3),
            "duration": round(self.duration, 3),
            "movement_description": self.movement_description,
            "hand_usage": self.hand_usage,
            "ai_suggestions": self.ai_suggestions,
            "assigned_code": self.assigned_code,
            "assigned_tmu": self.assigned_tmu,
            "confidence": round(self.confidence, 3),
            "status": self.status.value,
            "notes": self.notes
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'AnalyzedMovement':
        return cls(
            segment_id=data["segment_id"],
            start_time=data["start_time"],
            end_time=data["end_time"],
            duration=data["duration"],
            movement_description=data.get("movement_description", ""),
            hand_usage=data.get("hand_usage", ""),
            ai_suggestions=data.get("ai_suggestions", []),
            assigned_code=data.get("assigned_code"),
            assigned_tmu=data.get("assigned_tmu", 0.0),
            confidence=data.get("confidence", 0.0),
            status=ReviewStatus(data.get("status", "pending")),
            notes=data.get("notes", "")
        )


class GSDDatabase:
    """Manages the GSD code database"""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or config.GSD_DATABASE_PATH
        self.codes: List[Dict] = []
        self.categories: List[str] = []
        self._load_database()

    def _load_database(self):
        """Load GSD codes from JSON file"""
        try:
            with open(self.db_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.codes = data.get('movements', [])
                self.categories = list(set(
                    code.get('category', 'Other') for code in self.codes
                ))
                self.categories.sort()
        except Exception as e:
            print(f"Error loading GSD database: {e}")
            self.codes = []
            self.categories = []

    def get_all_codes(self) -> List[Dict]:
        """Get all GSD codes"""
        return self.codes

    def get_code(self, code: str) -> Optional[Dict]:
        """Get a specific code by ID"""
        for gsd_code in self.codes:
            if gsd_code.get('code') == code:
                return gsd_code
        return None

    def get_codes_by_category(self, category: str) -> List[Dict]:
        """Get all codes in a category"""
        return [c for c in self.codes if c.get('category') == category]

    def search(
        self,
        query: str = "",
        category: str = None,
        hand: str = None,
        difficulty: str = None
    ) -> List[Dict]:
        """
        Search GSD codes with filters

        Args:
            query: Search in code and description
            category: Filter by category
            hand: Filter by hand usage
            difficulty: Filter by difficulty

        Returns:
            Matching codes
        """
        results = self.codes.copy()

        if query:
            query = query.lower()
            results = [
                c for c in results
                if query in c.get('code', '').lower()
                or query in c.get('description', '').lower()
            ]

        if category:
            results = [c for c in results if c.get('category') == category]

        if hand:
            results = [c for c in results if c.get('hand') == hand]

        if difficulty:
            results = [c for c in results if c.get('difficulty') == difficulty]

        return results

    def get_categories(self) -> List[str]:
        """Get all unique categories"""
        return self.categories

    def get_statistics(self) -> Dict:
        """Get database statistics"""
        hands = {}
        difficulties = {}

        for code in self.codes:
            hand = code.get('hand', 'unspecified')
            diff = code.get('difficulty', 'unspecified') or 'unspecified'

            hands[hand] = hands.get(hand, 0) + 1
            difficulties[diff] = difficulties.get(diff, 0) + 1

        return {
            "total_codes": len(self.codes),
            "categories": len(self.categories),
            "by_hand": hands,
            "by_difficulty": difficulties
        }


class MovementMatcher:
    """Matches analyzed movements to GSD codes"""

    def __init__(self):
        self.db = GSDDatabase()
        self.confidence_threshold = config.CONFIDENCE_THRESHOLD

    def process_ai_result(
        self,
        segment_id: int,
        segment_info: Dict,
        ai_result: Dict
    ) -> AnalyzedMovement:
        """
        Process AI analysis result and create AnalyzedMovement

        Args:
            segment_id: Segment identifier
            segment_info: Segment timing information
            ai_result: Result from Gemini analyzer

        Returns:
            AnalyzedMovement object
        """
        movement = AnalyzedMovement(
            segment_id=segment_id,
            start_time=segment_info.get('start_time', 0),
            end_time=segment_info.get('end_time', 0),
            duration=segment_info.get('duration', 0),
            movement_description=ai_result.get('movement_description', 'Unknown movement'),
            hand_usage=ai_result.get('hand_usage', 'unknown'),
            ai_suggestions=ai_result.get('suggested_codes', []),
            notes=ai_result.get('notes', '')
        )

        # Auto-assign if top suggestion is above threshold
        if movement.ai_suggestions:
            top_suggestion = movement.ai_suggestions[0]
            confidence = top_suggestion.get('confidence', 0)

            if confidence >= self.confidence_threshold:
                movement.assigned_code = top_suggestion.get('code')
                movement.assigned_tmu = top_suggestion.get('time_tmu', 0)
                movement.confidence = confidence
                movement.status = ReviewStatus.AUTO_ACCEPTED
            else:
                movement.confidence = confidence
                movement.status = ReviewStatus.PENDING

        return movement

    def assign_code(
        self,
        movement: AnalyzedMovement,
        code: str,
        confirmed_by_human: bool = True
    ) -> AnalyzedMovement:
        """
        Assign a GSD code to a movement

        Args:
            movement: The movement to update
            code: GSD code to assign
            confirmed_by_human: Whether this was confirmed by human

        Returns:
            Updated movement
        """
        gsd_code = self.db.get_code(code)

        if gsd_code:
            movement.assigned_code = code
            movement.assigned_tmu = gsd_code.get('time_tmu', 0)

            if confirmed_by_human:
                # Check if it was the AI's suggestion
                was_suggested = any(
                    s.get('code') == code for s in movement.ai_suggestions
                )
                if was_suggested:
                    movement.status = ReviewStatus.CONFIRMED
                else:
                    movement.status = ReviewStatus.MODIFIED
            else:
                movement.status = ReviewStatus.AUTO_ACCEPTED

        return movement

    def calculate_cycle_time(
        self,
        movements: List[AnalyzedMovement]
    ) -> Dict:
        """
        Calculate total cycle time from movements

        Args:
            movements: List of analyzed movements

        Returns:
            Cycle time statistics
        """
        total_tmu = 0
        assigned_count = 0
        pending_count = 0

        for m in movements:
            if m.assigned_code and m.assigned_tmu > 0:
                total_tmu += m.assigned_tmu
                assigned_count += 1
            else:
                pending_count += 1

        total_seconds = total_tmu * config.TMU_TO_SECONDS

        return {
            "total_tmu": round(total_tmu, 2),
            "total_seconds": round(total_seconds, 3),
            "total_minutes": round(total_seconds / 60, 3),
            "movements_assigned": assigned_count,
            "movements_pending": pending_count,
            "total_movements": len(movements),
            "completion_percentage": round(
                (assigned_count / len(movements)) * 100, 1
            ) if movements else 0
        }

    def get_pending_movements(
        self,
        movements: List[AnalyzedMovement]
    ) -> List[AnalyzedMovement]:
        """Get movements that need human review"""
        return [m for m in movements if m.status == ReviewStatus.PENDING]

    def get_review_summary(
        self,
        movements: List[AnalyzedMovement]
    ) -> Dict:
        """Get summary of movement review status"""
        summary = {status.value: 0 for status in ReviewStatus}

        for m in movements:
            summary[m.status.value] += 1

        return summary


def export_analysis(
    movements: List[AnalyzedMovement],
    output_format: str = "json"
) -> str:
    """
    Export analysis results

    Args:
        movements: Analyzed movements
        output_format: "json" or "csv"

    Returns:
        Formatted string
    """
    if output_format == "json":
        data = {
            "movements": [m.to_dict() for m in movements],
            "summary": MovementMatcher().calculate_cycle_time(movements)
        }
        return json.dumps(data, indent=2)

    elif output_format == "csv":
        lines = [
            "segment_id,start_time,end_time,duration,code,tmu,confidence,status,description"
        ]
        for m in movements:
            lines.append(
                f"{m.segment_id},{m.start_time},{m.end_time},{m.duration},"
                f"{m.assigned_code or ''},{m.assigned_tmu},{m.confidence},"
                f"{m.status.value},\"{m.movement_description}\""
            )
        return "\n".join(lines)

    else:
        raise ValueError(f"Unknown format: {output_format}")
