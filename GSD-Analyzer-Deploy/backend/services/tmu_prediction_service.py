"""
TMU Prediction Service for Motion X
Extracts Bill of Labour from GSD PDFs and predicts TMU for different pair pack sizes.
Uses a single Gemini call with all PDFs to minimize latency.
"""
import asyncio
import json
import re
import tempfile
import time
import os
from typing import List, Dict, Tuple

import config


class TMUPredictionService:
    """Handles PDF extraction and TMU prediction via Gemini AI."""

    def __init__(self):
        import google.generativeai as genai

        api_key = config.GEMINI_API_KEY
        if not api_key:
            raise ValueError("Gemini API key is required")

        genai.configure(api_key=api_key)
        self.genai = genai
        self.model = genai.GenerativeModel(config.GEMINI_MODEL)

    async def extract_and_predict(
        self,
        pdf_files: List[Tuple[bytes, str]],
        target_pair_pack: int
    ) -> Dict:
        """
        Upload all PDFs to Gemini, extract Bill of Labour from each,
        and predict TMU for target pair pack — all in a single API call.

        Args:
            pdf_files: List of (pdf_bytes, filename) tuples
            target_pair_pack: Target pair pack size to predict for

        Returns:
            Dict with source_reports and prediction results
        """

        def _run():
            # Write PDFs to temp files and upload all
            temp_paths = []
            uploaded_files = []

            try:
                for pdf_bytes, filename in pdf_files:
                    temp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                    temp.write(pdf_bytes)
                    temp.close()
                    temp_paths.append(temp.name)

                    print(f"[TMU Prediction] Uploading {filename}...")
                    uploaded = self.genai.upload_file(
                        path=temp.name, display_name=filename
                    )
                    uploaded_files.append(uploaded)

                # Wait for all files to process
                print("[TMU Prediction] Waiting for PDF processing...")
                for uploaded in uploaded_files:
                    while uploaded.state.name == "PROCESSING":
                        time.sleep(1)
                        uploaded = self.genai.get_file(uploaded.name)
                    if uploaded.state.name == "FAILED":
                        raise RuntimeError(
                            f"Gemini failed to process: {uploaded.display_name}"
                        )

                # Build single combined prompt
                prompt = self._build_combined_prompt(target_pair_pack, len(pdf_files))

                # Send all PDFs + prompt in one call
                print("[TMU Prediction] Sending to AI (single call)...")
                contents = list(uploaded_files) + [prompt]
                response = self.model.generate_content(
                    contents,
                    generation_config=self.genai.types.GenerationConfig(
                        temperature=0.1,
                        max_output_tokens=16384,
                    )
                )

                print(f"[TMU Prediction] Got response ({len(response.text)} chars)")
                return self._parse_json_response(response.text)

            finally:
                # Cleanup temp files and uploaded files
                for path in temp_paths:
                    try:
                        os.unlink(path)
                    except:
                        pass
                for uploaded in uploaded_files:
                    try:
                        self.genai.delete_file(uploaded.name)
                    except:
                        pass

        return await asyncio.to_thread(_run)

    def _build_combined_prompt(self, target_pair_pack: int, num_files: int) -> str:
        return f"""You are a GSD (General Sewing Data) expert analyzing operation report PDFs.

## TASK (TWO PARTS)

### PART 1: Extract data from each PDF
For each of the {num_files} PDF(s) attached, extract:
- operation_code, operation_title, description from page 1
- pair_pack_size: the number before "PP" in the description (e.g. "5PP" → 5)
- total_manual_tmu: Manual TMU from the Results section
- The Bill of Labour table (pages 3-4): every row with ln, code, title, freq, manual_tmu, machine_tmu, bundle_tmu
- Skip the header/title row (the one with all zeros)
- manual_tmu in the table is TOTAL for that line (freq × base TMU)

### PART 2: Predict TMU for {target_pair_pack}PP
Using the extracted data, predict the Bill of Labour for **{target_pair_pack} pair pack ({target_pair_pack}PP)**.

Rules:
1. **Constant-frequency motions** (setup/teardown): keep freq=1 regardless of pack size
2. **Scaling motions**: actions that repeat with more pairs (readjust gun, repositioning, pin insertions). Look at frequency patterns across pack sizes.
3. **TMU per occurrence is constant**: manual_tmu_per_freq = manual_tmu / freq. Predicted total = predicted_freq × manual_tmu_per_freq
4. If extrapolating beyond known data, be conservative

## RESPONSE FORMAT
Return ONLY valid JSON (no markdown, no explanation):
{{
  "source_reports": [
    {{
      "operation_code": "...",
      "operation_title": "...",
      "description": "...",
      "pair_pack_size": 5,
      "total_manual_tmu": 358,
      "motions": [
        {{"ln": 1, "code": "APSH", "title": "get pack by pushing", "freq": 1, "manual_tmu": 24.0, "machine_tmu": 0, "bundle_tmu": 0}}
      ]
    }}
  ],
  "predicted_motions": [
    {{
      "ln": 1,
      "code": "APSH",
      "title": "get pack by pushing",
      "predicted_freq": 1,
      "manual_tmu_per_freq": 24.0,
      "total_manual_tmu": 24.0,
      "freq_changed": false,
      "reasoning": "Setup action - constant"
    }}
  ],
  "total_predicted_tmu": 0,
  "confidence_notes": "Brief note about prediction confidence"
}}

CRITICAL:
- Include ALL motions from ALL source report Bill of Labour tables
- total_predicted_tmu = sum of all predicted total_manual_tmu values
- freq_changed = true ONLY if frequency differs from source data
- Return ONLY the JSON object, nothing else"""

    def _parse_json_response(self, text: str) -> Dict:
        """Parse JSON from Gemini response, handling markdown wrapping."""
        text = text.strip()

        # Try direct parse
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Try markdown code block
        match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', text)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass

        # Try finding outermost { }
        start = text.find('{')
        if start != -1:
            depth = 0
            for i in range(start, len(text)):
                if text[i] == '{':
                    depth += 1
                elif text[i] == '}':
                    depth -= 1
                    if depth == 0:
                        try:
                            return json.loads(text[start:i + 1])
                        except json.JSONDecodeError:
                            break

        raise ValueError(f"Could not parse JSON from response: {text[:300]}")
