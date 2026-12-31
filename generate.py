
import os
import json
import re
import time
import urllib.request
import urllib.error
from datetime import date
from pathlib import Path

API_KEY = os.environ["GEMINI_API_KEY"]
MODEL = "gemini-3.5-flash-lite"

API_URL = (
    "https://generativelanguage.googleapis.com/"
    f"v1beta/models/{MODEL}:generateContent"
)

PROMPT = """
You are the professional children's animation writer
for Tiny Toon Planet.

Create ONE original, entertaining 3D cartoon episode.

AUDIENCE:
Children aged 4-10.

VIDEO:
- Target duration: 5 minutes per language version.
- Hindi: 550-650 spoken words across narration and dialogue.
- English: 550-650 spoken words across narration and dialogue.
- 12 to 15 scenes.
- Each scene must contain enough narration and dialogue to support a full 5-minute episode.
- Aim for approximately 40-55 spoken words per scene in EACH language.
- Word count is mandatory; do not provide a short summary.
- 16:9 widescreen animation.

PERMANENT CHARACTERS:
1. Chiku: A cute, cheerful little rabbit.
2. Mili: A clever, friendly little fox.
3. Toto: A funny, lovable little robot with parrot-like features.

CHARACTER CONSISTENCY:
Keep appearance, colors, clothes, body proportions
and personalities consistent in every scene.

LANGUAGES:
Natural child-friendly Hindi and English.
Both versions must tell the same story.

EVERY SCENE MUST INCLUDE:
- scene_number
- visual_description (detailed English 3D visual prompt)
- narrator_hi
- narrator_en
- dialogues: character, text_hi, text_en
- sound_effects
- camera_direction

STORY REQUIREMENTS:
- Strong opening hook.
- Fun and engaging storytelling.
- Humor and emotional moments.
- Clear beginning, middle and ending.
- Positive educational lesson.
- Original story.
- No frightening or violent scenes.
- Smooth continuity.

VISUAL STYLE:
High-quality colorful 3D children's animation.
Expressive faces, cinematic lighting,
beautiful environments and consistent characters.
No written text or subtitles inside generated images.

OUTPUT RULES:
Return ONLY valid JSON.
Use double quotes for all keys and strings.
Do not use trailing commas.
Do not include Markdown or code fences.
Escape quotation marks inside strings.
Do not omit any required fields.

Required structure:
{
  "title_hi": "",
  "title_en": "",
  "description_hi": "",
  "description_en": "",
  "target_duration_seconds": 300,
  "character_bible": [],
  "scenes": [],
  "moral_hi": "",
  "moral_en": ""
}
"""


def extract_json(text):
    """Extract and parse a JSON object safely."""

    text = text.strip()

    # Remove Markdown code fences if Gemini adds them.
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    # Find the beginning of the JSON object.
    start = text.find("{")

    if start == -1:
        raise ValueError("No JSON object found in Gemini response")

    # Parse the first complete JSON object.
    decoder = json.JSONDecoder()
    episode, end = decoder.raw_decode(text[start:])

    return episode


def spoken_word_count(episode, language):
    """Count narration and dialogue words for one language."""
    spoken_parts = []

    for scene in episode.get("scenes", []):
        narrator = scene.get(f"narrator_{language}", "")
        if narrator:
            spoken_parts.append(narrator)

        for dialogue in scene.get("dialogues", []):
            line = dialogue.get(f"text_{language}", "")
            if line:
                spoken_parts.append(line)

    return len(" ".join(spoken_parts).split())


def generate_episode():

    for attempt in range(1, 4):

        print(f"Generating episode: attempt {attempt}/3")

        retry_prompt = PROMPT

        if attempt > 1:
            retry_prompt += """
IMPORTANT:
Your previous response failed validation.
Generate a complete, detailed 5-minute episode, not a short summary.
The combined narrator and dialogue text MUST contain 550-650 words in Hindi AND 550-650 words in English.
Aim for 40-55 spoken words per scene in each language.
Return complete, strictly valid JSON. Never truncate the output.
"""

        payload = {
            "contents": [{
                "parts": [{"text": retry_prompt}]
            }],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.7,
                "maxOutputTokens": 12000
            }
        }

        request = urllib.request.Request(
            API_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": API_KEY
            },
            method="POST"
        )

        try:
            with urllib.request.urlopen(
                request, timeout=240
            ) as response:
                result = json.loads(response.read())

            candidates = result.get("candidates", [])

            if not candidates:
                raise ValueError(
                    f"No candidates returned: {result}"
                )

            candidate = candidates[0]

            finish_reason = candidate.get("finishReason")
            print("Finish reason:", finish_reason)

            parts = candidate.get(
                "content", {}
            ).get("parts", [])

            text = "".join(
                part.get("text", "")
                for part in parts
            )

            if not text:
                raise ValueError("Gemini returned empty text")

            episode = extract_json(text)

            # Validate essential episode fields.
            required = [
                "title_hi",
                "title_en",
                "description_hi",
                "description_en",
                "character_bible",
                "scenes",
                "moral_hi",
                "moral_en"
            ]

            for field in required:
                if field not in episode:
                    raise ValueError(
                        f"Missing required field: {field}"
                    )

            if len(episode["scenes"]) < 12:
                raise ValueError("Episode has fewer than 12 scenes")

            if len(episode["scenes"]) > 15:
                raise ValueError("Episode has more than 15 scenes")

            if not episode["title_hi"] or not episode["title_en"]:
                raise ValueError("Episode title is missing")

            for language in ("hi", "en"):
                word_count = spoken_word_count(episode, language)
                print(f"Spoken words ({language}):", word_count)

                if word_count < 500 or word_count > 700:
                    raise ValueError(
                        f"{language} spoken word count is {word_count}; "
                        "expected 500-700 words for a 5-minute episode"
                    )

            print("Episode JSON and spoken word counts validated successfully!")
            return episode

        except urllib.error.HTTPError as error:
            details = error.read().decode(
                "utf-8", errors="replace"
            )
            print("Gemini HTTP error:", error.code)
            print(details[:2000])

        except (
            json.JSONDecodeError,
            ValueError,
            KeyError,
            IndexError
        ) as error:
            print("Generation/JSON error:", error)

            if "text" in locals() and text:
                position = getattr(error, "pos", 0)
                print(
                    "Response near error:",
                    text[max(0, position - 150):
                         position + 300]
                )

        except urllib.error.URLError as error:
            print("Network error:", error)

        if attempt < 3:
            time.sleep(5)

    raise RuntimeError(
        "Episode generation failed after 3 attempts."
    )


# Generate and save episode.
episode = generate_episode()

output_dir = Path("episodes")
output_dir.mkdir(parents=True, exist_ok=True)

filename = output_dir / f"{date.today()}-episode.json"

with open(filename, "w", encoding="utf-8") as file:
    json.dump(
        episode,
        file,
        ensure_ascii=False,
        indent=2
    )

print("\nEPISODE CREATED SUCCESSFULLY!")
print("File:", filename)
print("Hindi:", episode["title_hi"])
print("English:", episode["title_en"])
print("Scenes:", len(episode["scenes"]))

