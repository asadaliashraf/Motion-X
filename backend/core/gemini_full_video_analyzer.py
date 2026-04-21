"""
Full-Video GSD Analyzer for Motion X
Sends the complete video to Gemini and gets a chronological list of individual GSD elements.
This replaces the old segment-by-segment approach with a proper frame-by-frame GSD time study.
"""
import json
import re
import os
import time
import tempfile
from typing import List, Dict, Optional
import cv2

import config


class FullVideoGSDAnalyzer:
    """Analyzes a full video using Gemini to produce individual GSD elements with timestamps."""

    def __init__(self, api_key: str = None):
        import google.generativeai as genai

        self.api_key = api_key or config.GEMINI_API_KEY
        if not self.api_key:
            raise ValueError("Gemini API key is required. Set GEMINI_API_KEY in .env")

        genai.configure(api_key=self.api_key)
        self.genai = genai
        self.model = genai.GenerativeModel(config.GEMINI_MODEL)

        # Load GSD database for the prompt
        self.gsd_codes = self._load_gsd_database()

    def _load_gsd_database(self) -> List[Dict]:
        try:
            with open(config.GSD_DATABASE_PATH, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get('movements', [])
        except Exception as e:
            print(f"Warning: Could not load GSD database: {e}")
            return []

    def analyze_full_video(self, video_path: str, duration: float) -> List[Dict]:
        """
        Analyze the full video for GSD elements.
        For videos > CHUNK_THRESHOLD, splits into overlapping chunks.

        Returns a list of GSD element dicts sorted by start_time.
        """
        chunk_threshold = getattr(config, 'VIDEO_CHUNK_THRESHOLD', 120)
        chunk_duration = getattr(config, 'VIDEO_CHUNK_DURATION', 60)
        chunk_overlap = getattr(config, 'VIDEO_CHUNK_OVERLAP', 5)

        if duration <= chunk_threshold:
            # Single pass — upload entire video
            return self._analyze_single_video(video_path)
        else:
            # Split into chunks
            chunks = []
            start = 0.0
            while start < duration:
                end = min(start + chunk_duration, duration)
                chunks.append((start, end))
                if end >= duration:
                    break
                start = end - chunk_overlap

            all_elements = []
            for chunk_idx, (chunk_start, chunk_end) in enumerate(chunks):
                print(f"[FullVideoAnalyzer] Analyzing chunk {chunk_idx + 1}/{len(chunks)}: {chunk_start:.1f}s - {chunk_end:.1f}s")
                clip_path = self._extract_video_clip(video_path, chunk_start, chunk_end)
                if not clip_path:
                    raise RuntimeError(f"Failed to extract video chunk {chunk_idx + 1} ({chunk_start:.1f}s - {chunk_end:.1f}s)")

                chunk_elements = self._analyze_single_video(
                    clip_path,
                    time_offset=chunk_start,
                    chunk_context=f"This is seconds {chunk_start:.1f}-{chunk_end:.1f} of a {duration:.1f}-second video."
                )

                try:
                    os.unlink(clip_path)
                except:
                    pass

                all_elements.extend(chunk_elements)

            # Deduplicate elements at chunk boundaries
            return self._deduplicate_elements(all_elements, chunk_overlap)

    def _analyze_single_video(
        self,
        video_path: str,
        time_offset: float = 0.0,
        chunk_context: str = ""
    ) -> List[Dict]:
        """Upload a single video file to Gemini and get GSD elements."""
        # Upload to Gemini Files API
        print(f"[FullVideoAnalyzer] Uploading video: {video_path}")
        video_file = self.genai.upload_file(path=video_path)
        print(f"[FullVideoAnalyzer] Upload complete, waiting for processing...")

        # Wait for processing
        wait_count = 0
        while video_file.state.name == "PROCESSING":
            time.sleep(2)
            wait_count += 1
            video_file = self.genai.get_file(video_file.name)
            if wait_count % 5 == 0:
                print(f"[FullVideoAnalyzer] Still processing... ({wait_count * 2}s)")

        if video_file.state.name == "FAILED":
            raise RuntimeError("Gemini video processing failed. The video may be too large or in an unsupported format.")

        print(f"[FullVideoAnalyzer] Video processed, sending to AI...")

        # Build prompt
        prompt = self._build_prompt(chunk_context)

        # Call Gemini
        response = self.model.generate_content(
            [video_file, prompt],
            generation_config=self.genai.types.GenerationConfig(
                temperature=0.1,
                max_output_tokens=65536,
            )
        )

        # Cleanup uploaded file
        try:
            self.genai.delete_file(video_file.name)
        except:
            pass

        # Extract and parse response
        response_text = self._extract_response_text(response)
        if not response_text:
            raise RuntimeError("Gemini returned an empty response. The video may have been blocked by safety filters.")

        print(f"[FullVideoAnalyzer] Got response ({len(response_text)} chars), parsing...")
        elements = self._parse_elements(response_text)

        if not elements:
            # Log the raw response for debugging
            print(f"[FullVideoAnalyzer] Failed to parse elements. Raw response:\n{response_text[:500]}")
            raise RuntimeError(f"Could not parse GSD elements from AI response. Raw start: {response_text[:200]}")

        print(f"[FullVideoAnalyzer] Parsed {len(elements)} elements")

        # Apply time offset for chunked videos
        if time_offset > 0:
            for elem in elements:
                elem['start_time'] = round(elem['start_time'] + time_offset, 2)
                elem['end_time'] = round(elem['end_time'] + time_offset, 2)

        return elements

    def _build_prompt(self, chunk_context: str = "") -> str:
        """Build the comprehensive GSD analysis prompt."""
        gsd_reference = self._build_gsd_reference()

        chunk_note = ""
        if chunk_context:
            chunk_note = f"\n**VIDEO CONTEXT**: {chunk_context}\nAdjust your timestamps relative to the START of this clip (starting from 0.0).\n"

        return f"""# GSD MOTION ANALYSIS - FULL VIDEO TIME STUDY

You are a highly trained GSD (General Sewing Data) industrial engineer performing a frame-by-frame time study of a packing operation.
{chunk_note}
## YOUR TASK
Watch this video carefully from start to finish. Identify EVERY individual micro-motion performed by the worker. Each micro-motion corresponds to ONE GSD code.

**CRITICAL**: Do NOT group multiple actions together. Break them down into the SMALLEST possible GSD units. A simple "pick up and place" is actually multiple GSD elements:
1. Reach hand toward object (part of Get code)
2. Grasp the object (part of Get code)
3. Move the object to destination (part of Put code)
4. Position/release the object (part of Put code)

In GSD, the Get+Put is already combined into codes like GP1A, GP1B etc. But separate actions like "get socks THEN fold them THEN put in bag" must be 3 separate elements (GP + FFLD + GP or AS).

## GSD METHODOLOGY RULES
- Each GSD code represents ONE discrete action element
- GSD codes already combine basic MTM motions (Reach+Grasp = Get, Move+Position+Release = Put)
- So GP1A = Get and Put with 1 hand (easy) = one complete pick-and-place action
- FFLD = one fold action
- TCUT = one cutting action
- MG2T = match and get two parts together = one combined get action
- Watch for transitions: when the hand finishes one action and starts a different type of action, that's a new GSD element

## TIMING RULES
- Estimate start and end time of each element in SECONDS from video start
- Each GSD element typically lasts 0.3 to 2.0 seconds
- Elements should be sequential — end_time of one ≈ start_time of next
- If two hands work independently on different tasks simultaneously, list as separate elements with overlapping times and note which hand
- No large unexplained gaps unless the worker is genuinely idle

## AVAILABLE GSD CODES (with TMU values)
{gsd_reference}

## SOCK PACKING EXAMPLES
- **Getting socks from pile**: GP1A (one hand, easy) or GP1B (one hand, difficult) or GP2A (two hands)
- **Folding socks**: FFLD (form fold) — each fold is a separate FFLD
- **Smoothing/creasing**: FCRS (form crease)
- **Placing into bag/box**: GP1A or GP1B or P1SE/P1SD
- **Pushing aside finished pack**: APSH (aside push) or AS1H (aside one hand)
- **Matching parts (sock + label)**: MG2T (match and get two parts together)
- **Aligning label on pack**: AJPT (adjust) or AM2P (align two parts)
- **Trimming thread/tag**: TCUT (first cut) or TCAT (additional cut)
- **Walking to get supplies**: W1P, W2P, W3P, W4P, W5P (walk 1-5 paces)
- **Visual inspection**: ET (eye travel/focus)

## RESPONSE FORMAT
Return ONLY a JSON array. Each element:
```json
[
  {{
    "element_id": 1,
    "start_time": 0.0,
    "end_time": 0.8,
    "gsd_code": "GP1A",
    "description": "Right hand reaches to sock pile and picks up one pair of socks",
    "hand_usage": "right hand",
    "confidence": 0.85,
    "alternative_codes": [
      {{"code": "GP1B", "reason": "Could be GP1B if grasp requires more precision"}}
    ]
  }},
  {{
    "element_id": 2,
    "start_time": 0.8,
    "end_time": 1.5,
    "gsd_code": "FFLD",
    "description": "Both hands fold the sock pair in half",
    "hand_usage": "both hands",
    "confidence": 0.90,
    "alternative_codes": []
  }}
]
```

## CRITICAL RULES
1. Break down EVERY visible motion into individual GSD elements
2. Each element = ONE GSD code (the smallest unit)
3. Cover the ENTIRE video duration from start to finish
4. Times in seconds from video start (0.0, 0.5, 1.2, etc.)
5. Confidence: 0.9+ very certain, 0.7-0.9 likely, 0.5-0.7 uncertain
6. Include 1-2 alternative_codes when there is ambiguity
7. element_id must be sequential starting from 1
8. hand_usage: "right hand", "left hand", "both hands", or "body"

RESPOND WITH THE JSON ARRAY ONLY. No markdown formatting, no explanation text, just the raw JSON array."""

    def _build_gsd_reference(self) -> str:
        """Build a compact GSD code reference from the database."""
        categories = {}
        for code in self.gsd_codes:
            cat = code.get('category', 'Other')
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(code)

        lines = []
        for cat, codes in categories.items():
            lines.append(f"\n### {cat}")
            for c in codes:
                tmu = c.get('time_tmu', 0)
                desc = c.get('description', '')
                hand = c.get('hand', '')
                diff = c.get('difficulty', '')
                extras = []
                if hand:
                    extras.append(hand)
                if diff:
                    extras.append(diff)
                extra_str = f" [{', '.join(extras)}]" if extras else ""
                tmu_str = f"TMU: {tmu}" if tmu else "TMU: varies"
                lines.append(f"- **{c['code']}**: {desc} ({tmu_str}){extra_str}")

        return "\n".join(lines)

    def _extract_video_clip(self, video_path: str, start_time: float, end_time: float) -> Optional[str]:
        """Extract a video clip from source video for chunking."""
        try:
            cap = cv2.VideoCapture(video_path)
            fps = cap.get(cv2.CAP_PROP_FPS)
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp4')
            temp_path = temp_file.name
            temp_file.close()

            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            out = cv2.VideoWriter(temp_path, fourcc, fps, (width, height))

            start_frame = int(start_time * fps)
            end_frame = int(end_time * fps)

            cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
            for _ in range(end_frame - start_frame):
                ret, frame = cap.read()
                if not ret:
                    break
                out.write(frame)

            cap.release()
            out.release()
            return temp_path

        except Exception as e:
            print(f"[FullVideoAnalyzer] Error extracting clip: {e}")
            return None

    def _extract_response_text(self, response) -> str:
        """Extract text from Gemini response."""
        try:
            if hasattr(response, 'prompt_feedback') and response.prompt_feedback:
                feedback = response.prompt_feedback
                if hasattr(feedback, 'block_reason') and feedback.block_reason:
                    print(f"[FullVideoAnalyzer] Response blocked: {feedback.block_reason}")
                    return ""

            text = response.text
            if text and text.strip():
                return text.strip()

            if hasattr(response, 'candidates') and response.candidates:
                candidate = response.candidates[0]
                if hasattr(candidate, 'content') and candidate.content:
                    for part in candidate.content.parts:
                        if hasattr(part, 'text') and part.text and part.text.strip():
                            return part.text.strip()

            return ""
        except (ValueError, IndexError, AttributeError) as e:
            print(f"[FullVideoAnalyzer] Error extracting response: {e}")
            return ""

    def _parse_elements(self, response_text: str) -> List[Dict]:
        """Parse the JSON array of GSD elements from Gemini's response."""
        try:
            # Try direct parse
            try:
                result = json.loads(response_text.strip())
                if isinstance(result, list):
                    return self._validate_elements(result)
                # If it's a dict with an array field, find the array
                if isinstance(result, dict):
                    for key in ['elements', 'movements', 'gsd_elements', 'data']:
                        if key in result and isinstance(result[key], list):
                            return self._validate_elements(result[key])
            except json.JSONDecodeError:
                pass

            # Try extracting from markdown code block
            json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', response_text)
            if json_match:
                json_str = json_match.group(1)
                result = json.loads(json_str)
                if isinstance(result, list):
                    return self._validate_elements(result)

            # Try finding outermost [ ... ] array
            start = response_text.find('[')
            if start != -1:
                depth = 0
                end = start
                for i in range(start, len(response_text)):
                    if response_text[i] == '[':
                        depth += 1
                    elif response_text[i] == ']':
                        depth -= 1
                        if depth == 0:
                            end = i + 1
                            break
                json_str = response_text[start:end]
                result = json.loads(json_str)
                if isinstance(result, list):
                    return self._validate_elements(result)

            print(f"[FullVideoAnalyzer] Could not parse response: {response_text[:200]}")
            return []

        except json.JSONDecodeError as e:
            print(f"[FullVideoAnalyzer] JSON parse error: {e}")
            return []
        except Exception as e:
            print(f"[FullVideoAnalyzer] Parse error: {e}")
            return []

    def _validate_elements(self, elements: List[Dict]) -> List[Dict]:
        """Validate and normalize the element list."""
        valid = []
        for i, elem in enumerate(elements):
            validated = {
                'element_id': elem.get('element_id', i + 1),
                'start_time': float(elem.get('start_time', 0)),
                'end_time': float(elem.get('end_time', 0)),
                'gsd_code': str(elem.get('gsd_code', 'GP1A')),
                'description': str(elem.get('description', '')),
                'hand_usage': str(elem.get('hand_usage', 'unknown')),
                'confidence': float(elem.get('confidence', 0.5)),
                'alternative_codes': elem.get('alternative_codes', []),
            }
            # Basic sanity checks
            if validated['end_time'] <= validated['start_time']:
                validated['end_time'] = validated['start_time'] + 0.5
            if validated['confidence'] < 0 or validated['confidence'] > 1:
                validated['confidence'] = max(0, min(1, validated['confidence']))

            valid.append(validated)

        # Sort by start_time
        valid.sort(key=lambda x: x['start_time'])

        # Re-number element_ids
        for i, elem in enumerate(valid):
            elem['element_id'] = i + 1

        return valid

    def _deduplicate_elements(self, elements: List[Dict], overlap_seconds: float) -> List[Dict]:
        """
        Remove duplicate elements from overlapping chunk boundaries.
        Two elements are duplicates if they have the same gsd_code and
        start_times within 1 second of each other.
        """
        if not elements:
            return elements

        # Sort by start_time
        elements.sort(key=lambda x: x['start_time'])

        deduped = []
        for elem in elements:
            is_dup = False
            for existing in deduped[-10:]:  # Only check last few
                time_diff = abs(elem['start_time'] - existing['start_time'])
                if time_diff < 1.0 and elem['gsd_code'] == existing['gsd_code']:
                    # Duplicate — keep the one with higher confidence
                    if elem['confidence'] > existing['confidence']:
                        deduped.remove(existing)
                        deduped.append(elem)
                    is_dup = True
                    break
            if not is_dup:
                deduped.append(elem)

        # Re-sort and re-number
        deduped.sort(key=lambda x: x['start_time'])
        for i, elem in enumerate(deduped):
            elem['element_id'] = i + 1

        return deduped
