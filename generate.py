
import os
import json
import urllib.request
from datetime import date

API_KEY = os.environ["GEMINI_API_KEY"]
MODEL = "gemini-3.5-flash-lite"

prompt = """
You are the professional children's animation writer
for Tiny Toon Planet.

Create ONE original, entertaining 3D cartoon episode.

AUDIENCE:
Children aged 4-10.

VIDEO:
- Target duration: 5 minutes per language version.
- Hindi version: approximately 550-650 spoken words.
- English version: approximately 550-650 spoken words.
- 12 to 15 scenes.
- 16:9 widescreen animation.

PERMANENT CHARACTERS:
1. Chiku: A cute, cheerful little rabbit.
2. Mili: A clever, friendly little fox.
3. Toto: A funny, lovable little robot with parrot-like features.

CHARACTER CONSISTENCY:
Keep the same appearance, colors, clothes,
body proportions and personalities in every scene.

LANGUAGES:
Write natural, child-friendly Hindi and English.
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
- Original story, not copied from existing cartoons.
- No frightening or violent scenes.
- Smooth continuity between scenes.

VISUAL STYLE:
High-quality colorful 3D children's animation.
Expressive faces, cinematic lighting,
beautiful environments and consistent characters.
No written text or subtitles inside generated images.

RETURN VALID JSON ONLY.

Required JSON structure:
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

Do not return Markdown or code fences.
Ensure valid JSON.
"""

url = (
    "https://generativelanguage.googleapis.com/"
    f"v1beta/models/{MODEL}:generateContent"
)

payload = {
    "contents": [{
        "parts": [{"text": prompt}]
    }],
    "generationConfig": {
        "responseMimeType": "application/json",
        "temperature": 0.8
    }
}

request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Content-Type": "application/json",
        "x-goog-api-key": API_KEY
    },
    method="POST"
)

with urllib.request.urlopen(request, timeout=180) as response:
    result = json.loads(response.read())

text = result["candidates"][0]["content"]["parts"][0]["text"]

episode = json.loads(text)

assert len(episode["scenes"]) >= 12, "Not enough scenes"
assert episode["title_hi"] and episode["title_en"]

os.makedirs("episodes", exist_ok=True)

filename = f"episodes/{date.today()}-episode.json"

with open(filename, "w", encoding="utf-8") as file:
    json.dump(episode, file, ensure_ascii=False, indent=2)

print("Episode created:", filename)
print("Hindi:", episode["title_hi"])
print("English:", episode["title_en"])
print("Scenes:", len(episode["scenes"]))
