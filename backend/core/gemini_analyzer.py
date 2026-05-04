"""
AI Analysis Module for Motion X
Supports multiple AI providers: Groq and Gemini

IMPROVED VERSION with:
- Multi-provider support (Groq, Gemini)
- Better prompts with real GSD examples
- Video clip support for Gemini
- Frame-based analysis for Groq
"""
import json
import re
import os
import time
import tempfile
from typing import List, Dict, Optional, Tuple
from PIL import Image
import io
import base64
import cv2

import config

# Real-world GSD examples for few-shot learning
GSD_EXAMPLES = """
## REAL EXAMPLES OF GSD MOVEMENTS IN SOCK PACKING

### Example 1: Picking up a pair of socks from a pile
- **Movement**: Worker reaches to a pile, grasps a pair of socks with one hand
- **Correct GSD Code**: G1N (Get object within reach, one hand, no visual attention needed)
- **TMU**: 7
- **Why**: Simple reaching and grasping motion, object is nearby, no precise positioning needed

### Example 2: Picking up two items and bringing them together
- **Movement**: Worker picks up sock and label, brings them together
- **Correct GSD Code**: MG2T (Match and get two parts together)
- **TMU**: 76
- **Why**: Two separate items obtained and matched together, both hands involved

### Example 3: Placing socks into a bag
- **Movement**: Worker puts folded socks into packaging bag
- **Correct GSD Code**: P1SE (Put object at specific location, one hand, easy)
- **TMU**: 14
- **Why**: Placing action, one hand, easy to position

### Example 4: Folding fabric/sock
- **Movement**: Worker folds the sock material
- **Correct GSD Code**: FFLD (Form fold)
- **TMU**: 43
- **Why**: Folding action on fabric/material

### Example 5: Aligning items together
- **Movement**: Worker adjusts position of items to align them
- **Correct GSD Code**: AM2P (Align two parts)
- **TMU**: 61
- **Why**: Bringing two items into alignment

### Example 6: Pushing items aside
- **Movement**: Worker slides finished pack to the side
- **Correct GSD Code**: APSH (Aside-Push away sliding)
- **TMU**: 24
- **Why**: Sliding/pushing motion to move item aside

### Example 7: Cutting with scissors (first cut)
- **Movement**: Worker makes first cut with scissors
- **Correct GSD Code**: TCUT (Trim-Cut with scissors 1st)
- **TMU**: 50
- **Why**: Initial cutting action with scissors

### Example 8: Walking to get material
- **Movement**: Worker takes 2 steps to reach material
- **Correct GSD Code**: W2P (Walk 2 paces)
- **TMU**: 30
- **Why**: Body movement - walking

### Example 9: Looking at label/checking
- **Movement**: Worker pauses to visually check item
- **Correct GSD Code**: ET (Eye Travel/Focus)
- **TMU**: 7-15
- **Why**: Visual inspection/reading

### Example 10: Pressing foot pedal
- **Movement**: Worker presses machine foot pedal
- **Correct GSD Code**: FM (Foot Motion)
- **TMU**: 10
- **Why**: Foot operation on pedal/machine

## KEY IDENTIFICATION TIPS:
1. **One hand vs Two hands**: Watch carefully - P1 (one hand) vs P2 (two hands)
2. **Easy vs Difficult**: Easy = large target, no precision. Difficult = small target, needs precision
3. **Get vs Put**: GET = acquiring object, PUT = releasing/placing object
4. **Distance matters**: Look for reach distance (within reach vs extended reach)
5. **Simultaneous vs Sequential**: Are both hands doing same motion at once?
"""


class GSDAnalyzer:
    """Analyzes video frames using AI (supports Groq and Gemini)"""

    def __init__(self, api_key: str = None):
        self.provider = config.API_PROVIDER.lower()

        # Load GSD database for context
        self.gsd_codes = self._load_gsd_database()
        self.gsd_categories = self._get_categories()

        # Initialize the appropriate provider
        if self.provider == "groq":
            self._init_groq(api_key)
        else:
            self._init_gemini(api_key)

    def _init_groq(self, api_key: str = None):
        """Initialize Groq client"""
        from groq import Groq

        self.api_key = api_key or config.GROQ_API_KEY
        if not self.api_key:
            raise ValueError("Groq API key is required. Set GROQ_API_KEY environment variable.")

        self.client = Groq(api_key=self.api_key)
        self.model = config.GROQ_MODEL

    def _init_gemini(self, api_key: str = None):
        """Initialize Gemini client"""
        import google.generativeai as genai

        self.api_key = api_key or config.GEMINI_API_KEY
        if not self.api_key:
            raise ValueError("Gemini API key is required. Set GEMINI_API_KEY environment variable.")

        genai.configure(api_key=self.api_key)
        self.client = genai
        self.model = genai.GenerativeModel(config.GEMINI_MODEL)

    def _load_gsd_database(self) -> List[Dict]:
        """Load GSD codes from database"""
        try:
            with open(config.GSD_DATABASE_PATH, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get('movements', [])
        except Exception as e:
            print(f"Warning: Could not load GSD database: {e}")
            return []

    def _get_categories(self) -> List[str]:
        """Get unique categories from GSD database"""
        categories = set()
        for code in self.gsd_codes:
            if 'category' in code:
                categories.add(code['category'])
        return sorted(list(categories))

    def _get_common_codes(self) -> str:
        """Get most commonly used GSD codes for sock packing"""
        priority_categories = [
            "Obtain and Match Part or Parts",
            "Get and Put Data",
            "Aligning and Adjusting",
            "Forming Shapes",
            "Asiding",
            "Trimming and Tool Use",
            "MTM-1 Principal Motion"
        ]

        context_parts = []

        for category in priority_categories:
            codes = [c for c in self.gsd_codes if c.get('category') == category]
            if codes:
                context_parts.append(f"\n### {category}")
                for code in codes[:15]:
                    desc = code.get('description', '')
                    tmu = code.get('time_tmu', 0)
                    hand = code.get('hand', '')
                    difficulty = code.get('difficulty', '')

                    details = []
                    if hand:
                        details.append(hand)
                    if difficulty:
                        details.append(difficulty)

                    detail_str = f" [{', '.join(details)}]" if details else ""
                    context_parts.append(f"- **{code['code']}**: {desc} (TMU: {tmu}){detail_str}")

        context_parts.append("\n### Other Available Codes")
        for code in self.gsd_codes:
            if code.get('category') not in priority_categories:
                context_parts.append(f"- {code['code']}: {code.get('description', '')} (TMU: {code.get('time_tmu', 0)})")

        return "\n".join(context_parts)

    def analyze_video_clip(
        self,
        video_path: str,
        start_time: float,
        end_time: float,
        segment_info: Dict = None,
        hand_tracking_info: Dict = None,
        detect_multi_movements: bool = False
    ) -> Dict:
        """
        Analyze a video clip

        For Gemini: Uses video upload for full motion understanding
        For Groq: Extracts frames and uses vision model
        """
        if self.provider == "groq":
            # Groq doesn't support video upload, extract frames instead
            frames_b64 = self._extract_frames_from_clip(video_path, start_time, end_time)
            return self.analyze_frames(frames_b64, segment_info, hand_tracking_info, detect_multi_movements)
        else:
            return self._analyze_video_clip_gemini(
                video_path, start_time, end_time, segment_info, hand_tracking_info, detect_multi_movements
            )

    def _extract_frames_from_clip(self, video_path: str, start_time: float, end_time: float, max_frames: int = 4) -> List[str]:
        """Extract frames from video clip as base64"""
        frames_b64 = []
        try:
            cap = cv2.VideoCapture(video_path)
            fps = cap.get(cv2.CAP_PROP_FPS)

            start_frame = int(start_time * fps)
            end_frame = int(end_time * fps)
            total_frames = end_frame - start_frame

            # Sample evenly across the clip
            step = max(1, total_frames // max_frames)

            for i in range(max_frames):
                frame_num = start_frame + (i * step)
                cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
                ret, frame = cap.read()
                if ret:
                    # Convert to base64
                    _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                    b64 = base64.b64encode(buffer).decode('utf-8')
                    frames_b64.append(b64)

            cap.release()
        except Exception as e:
            import logging; logging.getLogger(__name__).warning("frame extraction error: %s", e)

        return frames_b64

    def _analyze_video_clip_gemini(
        self,
        video_path: str,
        start_time: float,
        end_time: float,
        segment_info: Dict = None,
        hand_tracking_info: Dict = None,
        detect_multi_movements: bool = False
    ) -> Dict:
        """Analyze video clip using Gemini"""
        import google.generativeai as genai

        try:
            clip_path = self._extract_video_clip(video_path, start_time, end_time)

            if not clip_path:
                return {"error": "Could not extract video clip, use frame analysis instead"}

            video_file = genai.upload_file(path=clip_path)

            while video_file.state.name == "PROCESSING":
                time.sleep(0.5)
                video_file = genai.get_file(video_file.name)

            if video_file.state.name == "FAILED":
                return {"error": "Video processing failed"}

            prompt = self._build_analysis_prompt(segment_info, hand_tracking_info, detect_multi_movements)

            response = self.model.generate_content(
                [video_file, prompt],
                generation_config=genai.types.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=8192,
                )
            )

            try:
                genai.delete_file(video_file.name)
            except:
                pass

            try:
                os.unlink(clip_path)
            except:
                pass

            # Handle empty or blocked responses
            response_text = self._extract_response_text(response)
            if not response_text:
                return {"error": "Empty response from Gemini API (model may have been blocked or ran out of tokens)"}

            return self._parse_response(response_text, detect_multi_movements)

        except Exception as e:
            import logging; logging.getLogger(__name__).error("video analysis error: %s", e)
            return {"error": "Video analysis failed"}

    def _extract_video_clip(self, video_path: str, start_time: float, end_time: float) -> Optional[str]:
        """Extract a video clip from the source video"""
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
            print(f"Error extracting clip: {e}")
            return None

    def analyze_frames(
        self,
        frames_base64: List[str],
        segment_info: Dict = None,
        hand_tracking_info: Dict = None,
        detect_multi_movements: bool = False
    ) -> Dict:
        """Analyze frames using the configured AI provider"""
        if not frames_base64:
            return {"error": "No frames provided"}

        if self.provider == "groq":
            return self._analyze_frames_groq(frames_base64, segment_info, hand_tracking_info, detect_multi_movements)
        else:
            return self._analyze_frames_gemini(frames_base64, segment_info, hand_tracking_info, detect_multi_movements)

    def _analyze_frames_groq(
        self,
        frames_base64: List[str],
        segment_info: Dict = None,
        hand_tracking_info: Dict = None,
        detect_multi_movements: bool = False
    ) -> Dict:
        """Analyze frames using Groq vision model"""
        try:
            prompt = self._build_analysis_prompt(segment_info, hand_tracking_info, detect_multi_movements)

            # Build message with images
            content = []

            # Add images (Groq vision supports multiple images)
            for i, b64_data in enumerate(frames_base64[:4]):  # Limit to 4 frames for Groq
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{b64_data}"
                    }
                })

            # Add the text prompt
            content.append({
                "type": "text",
                "text": prompt
            })

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": content
                    }
                ],
                temperature=0.1,
                max_tokens=2500
            )

            response_text = response.choices[0].message.content
            return self._parse_response(response_text, detect_multi_movements)

        except Exception as e:
            import logging; logging.getLogger(__name__).error("groq api error: %s", e)
            return {"error": "AI analysis failed"}

    def _analyze_frames_gemini(
        self,
        frames_base64: List[str],
        segment_info: Dict = None,
        hand_tracking_info: Dict = None,
        detect_multi_movements: bool = False
    ) -> Dict:
        """Analyze frames using Gemini — decode one frame at a time to minimise peak RAM."""
        import google.generativeai as genai
        import logging
        _log = logging.getLogger(__name__)

        try:
            prompt = self._build_analysis_prompt(segment_info, hand_tracking_info, detect_multi_movements)

            # Build content list without keeping all decoded bytes alive simultaneously.
            # Each iteration: bytes → PIL Image → append to content → bytes discarded.
            content: list = []
            for b64_data in frames_base64[:8]:
                buf = None
                try:
                    raw = base64.b64decode(b64_data)
                    buf = io.BytesIO(raw)
                    del raw                         # free raw bytes immediately
                    img = Image.open(buf)
                    img.load()                      # force pixel decode before buf is closed
                    content.append(img)
                except Exception as decode_err:
                    _log.warning("frame decode error: %s", decode_err)
                finally:
                    if buf:
                        buf.close()

            if not content:
                return {"error": "Could not decode any images"}

            content.append(prompt)

            response = self.model.generate_content(
                content,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=8192,
                )
            )

            # Explicitly release PIL images after the API call
            for item in content:
                if isinstance(item, Image.Image):
                    item.close()
            content.clear()

            response_text = self._extract_response_text(response)
            if not response_text:
                return {"error": "Empty response from Gemini API"}

            return self._parse_response(response_text, detect_multi_movements)

        except Exception as e:
            import logging; logging.getLogger(__name__).error("gemini api error: %s", e)
            return {"error": "AI analysis failed"}

    @staticmethod
    def _sanitize(value, max_len: int = 200) -> str:
        """Strip prompt-injection characters and truncate user-controlled strings."""
        if not isinstance(value, str):
            return str(value)[:max_len]
        # Remove characters that could be used to inject new prompt instructions
        cleaned = value.replace("```", "").replace("##", "").replace("IGNORE", "").replace("SYSTEM", "")
        return cleaned[:max_len]

    def _build_analysis_prompt(
        self,
        segment_info: Dict = None,
        hand_tracking_info: Dict = None,
        multi_movement: bool = False
    ) -> str:
        """Build the analysis prompt with sanitized user-sourced data."""
        timing_context = ""
        if segment_info:
            duration = segment_info.get('duration', 'unknown')
            if isinstance(duration, (int, float)):
                timing_context = f"""
**Segment Information:**
- Duration: {duration:.2f} seconds
- Motion Intensity: {segment_info.get('motion_intensity', 'unknown')}
"""
            else:
                timing_context = f"""
**Segment Information:**
- Duration: {duration} seconds
"""

        hand_context = ""
        if hand_tracking_info:
            dominant = self._sanitize(hand_tracking_info.get('dominant_hand', 'unknown'))
            hand_usage = self._sanitize(hand_tracking_info.get('hand_usage_for_gsd', 'unknown'))
            movement_desc = self._sanitize(hand_tracking_info.get('movement_description', 'N/A'))
            hand_context = f"""
**Hand Tracking Data (from computer vision):**
- Hands detected: Left={hand_tracking_info.get('hands_detected', {}).get('left', False)}, Right={hand_tracking_info.get('hands_detected', {}).get('right', False)}
- Dominant hand: {dominant}
- Suggested hand usage for GSD: {hand_usage}
- Movement: {movement_desc}

USE THIS DATA to confirm hand usage for GSD code selection.
"""

        multi_instruction = ""
        if multi_movement:
            multi_instruction = """
## MULTI-MOVEMENT DETECTION
Look for MULTIPLE distinct movements in this sequence. If you see more than one action, list them all.
"""

        prompt = f"""# GSD MOTION ANALYSIS - EXPERT SYSTEM

You are an expert GSD (General Sewing Data) analyst. Analyze these images showing sequential frames from a sock packing operation to identify the GSD motion code.

{timing_context}
{hand_context}
{multi_instruction}

**IMPORTANT**: These are SEQUENTIAL frames - Frame 1 is earliest, last frame is latest. Watch the PROGRESSION of the movement.

{GSD_EXAMPLES}

## AVAILABLE GSD CODES
{self._get_common_codes()}

## ANALYSIS STEPS
1. Look at Frame 1 - where are the hands? What's their position?
2. Look at subsequent frames - how do the hands move?
3. Look at the last frame - where did the hands end up?
4. What object(s) are being manipulated?
5. What is the PURPOSE of this movement?

## RESPONSE FORMAT
Return ONLY valid JSON:
{{
    "movement_description": "Detailed description of the movement sequence",
    "primary_action": "get/put/align/fold/cut/aside/walk/etc",
    "hand_usage": "one hand / two hands / both hands / either",
    "difficulty": "easy / difficult / not applicable",
    "movement_count": 1,
    "suggested_codes": [
        {{
            "code": "GSD_CODE",
            "description": "Code description",
            "confidence": 0.75,
            "reasoning": "Why this matches"
        }}
    ],
    "observations": "Key observations",
    "warnings": "Uncertainties"
}}

Provide up to {config.TOP_SUGGESTIONS} suggestions, highest confidence first.
RESPOND WITH JSON ONLY."""

        return prompt

    def _extract_response_text(self, response) -> str:
        """Safely extract text from a Gemini response, handling blocked/empty cases"""
        try:
            # Check if the response was blocked
            if hasattr(response, 'prompt_feedback') and response.prompt_feedback:
                feedback = response.prompt_feedback
                if hasattr(feedback, 'block_reason') and feedback.block_reason:
                    print(f"Gemini response blocked: {feedback.block_reason}")
                    return ""

            # Try the standard .text property
            text = response.text
            if text and text.strip():
                return text.strip()

            # If .text is empty, try accessing candidates directly
            if hasattr(response, 'candidates') and response.candidates:
                candidate = response.candidates[0]
                if hasattr(candidate, 'content') and candidate.content:
                    parts = candidate.content.parts
                    for part in parts:
                        if hasattr(part, 'text') and part.text and part.text.strip():
                            return part.text.strip()

            return ""
        except (ValueError, IndexError, AttributeError) as e:
            print(f"Error extracting response text: {e}")
            return ""

    def _enrich_result(self, result: Dict, multi_movement: bool = False) -> Dict:
        """Enrich parsed JSON result with GSD database lookups"""
        if multi_movement and 'movements' in result:
            suggested_codes = []
            for movement in result.get('movements', []):
                suggested_codes.append({
                    'code': movement.get('suggested_code', ''),
                    'description': movement.get('action', ''),
                    'confidence': movement.get('confidence', 0.5),
                    'reasoning': movement.get('reasoning', ''),
                    'hand_usage': movement.get('hand_usage', 'unknown'),
                    'sequence_order': movement.get('sequence_order', 1)
                })
            result['suggested_codes'] = suggested_codes

        if 'suggested_codes' in result:
            for suggestion in result['suggested_codes']:
                code = suggestion.get('code', '')
                for gsd_code in self.gsd_codes:
                    if gsd_code['code'] == code:
                        suggestion['time_tmu'] = gsd_code.get('time_tmu', 0)
                        suggestion['description'] = gsd_code.get('description', suggestion.get('description', ''))
                        break

        return result

    def _parse_response(self, response_text: str, multi_movement: bool = False) -> Dict:
        """Parse the AI response into structured data"""
        try:
            # First try: direct JSON parse (works with response_mime_type="application/json")
            try:
                result = json.loads(response_text.strip())
                return self._enrich_result(result, multi_movement)
            except json.JSONDecodeError:
                pass

            # Second try: extract from markdown code block
            json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', response_text)
            if json_match:
                json_str = json_match.group(1)
            else:
                # Third try: find outermost { ... } block
                # Use a brace-matching approach for reliability
                start = response_text.find('{')
                if start != -1:
                    depth = 0
                    end = start
                    for i in range(start, len(response_text)):
                        if response_text[i] == '{':
                            depth += 1
                        elif response_text[i] == '}':
                            depth -= 1
                            if depth == 0:
                                end = i + 1
                                break
                    json_str = response_text[start:end]
                else:
                    return {
                        "error": "Could not find JSON in response",
                        "raw_response": response_text[:500]
                    }

            result = json.loads(json_str)
            return self._enrich_result(result, multi_movement)

        except json.JSONDecodeError as e:
            return {
                "error": f"JSON parsing error: {str(e)}",
                "raw_response": response_text
            }
        except Exception as e:
            return {
                "error": f"Response parsing error: {str(e)}",
                "raw_response": response_text
            }


# Backward compatibility aliases
GeminiAnalyzer = GSDAnalyzer


def test_connection(api_key: str = None) -> Tuple[bool, str]:
    """Test connection to the configured AI provider"""
    provider = config.API_PROVIDER.lower()

    if provider == "groq":
        return test_groq_connection(api_key)
    else:
        return test_gemini_connection(api_key)


def test_groq_connection(api_key: str = None) -> Tuple[bool, str]:
    """Test connection to Groq API"""
    try:
        from groq import Groq

        key = api_key or config.GROQ_API_KEY
        if not key:
            return False, "Groq API key not configured"

        client = Groq(api_key=key)

        # Simple test request
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",  # Use fast model for testing
            messages=[{"role": "user", "content": "Say 'connected' in one word."}],
            max_tokens=10
        )

        return True, f"Connected to Groq successfully! Using model: {config.GROQ_MODEL}"

    except Exception as e:
        return False, f"Groq connection failed: {str(e)}"


def test_gemini_connection(api_key: str = None) -> Tuple[bool, str]:
    """Test connection to Gemini API"""
    try:
        import google.generativeai as genai

        key = api_key or config.GEMINI_API_KEY
        if not key:
            return False, "Gemini API key not configured"

        genai.configure(api_key=key)
        model = genai.GenerativeModel(config.GEMINI_MODEL)

        response = model.generate_content("Say 'connected' in one word.")

        return True, f"Connected to Gemini successfully! Using model: {config.GEMINI_MODEL}"

    except Exception as e:
        return False, f"Gemini connection failed: {str(e)}"
