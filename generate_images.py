
import os
import json
import base64
import time
import urllib.request
import urllib.error
from pathlib import Path
from datetime import date

API_KEY = os.environ["GEMINI_API_KEY"]
MODEL = "gemini-3.1-flash-image"

API_URL = (
    "https://generativelanguage.googleapis.com/"
    "v1beta/interactions"
)

ROOT = Path("episodes")
IMAGE_DIR = ROOT / "images"
IMAGE_DIR.mkdir(parents=True, exist_ok=True)


def get_image_data(result):
    # Standard output convenience field
    output = result.get("output_image")
    if output and output.get("data"):
        return output["data"]

    # Fallback: inspect interaction output steps
    for step in result.get("steps", []):
        for item in step.get("content", []):
            if item.get("type") == "image" and item.get("data"):
                return item["data"]

    raise RuntimeError("Gemini returned no image data")


def generate_image(prompt, output_file):
    payload = {
        "model": MODEL,
        "input": prompt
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

    for attempt in range(4):
        try:
            with urllib.request.urlopen(
                request, timeout=300
            ) as response:
                result = json.loads(response.read())

            image_data = get_image_data(result)

            with open(output_file, "wb") as f:
                f.write(base64.b64decode(image_data))

            return

        except urllib.error.HTTPError as error:
            message = error.read().decode("utf-8", errors="replace")
            if error.code in (429, 500, 502, 503, 504):
                if attempt < 3:
                    time.sleep(15 * (attempt + 1))
                    continue
            raise RuntimeError(
                f"Gemini API error {error.code}: {message}"
            )

    raise RuntimeError("Image generation failed after retries")


# Find the latest episode JSON
episode_files = sorted(
    ROOT.glob("*-episode.json"),
    key=lambda p: p.stat().st_mtime,
    reverse=True
)

if not episode_files:
    raise FileNotFoundError("No episode JSON found")

episode_file = episode_files[0]

with open(episode_file, encoding="utf-8") as f:
    episode = json.load(f)

characters = json.dumps(
    episode.get("character_bible", []),
    ensure_ascii=False
)

scenes = episode.get("scenes", [])

max_scenes = int(os.environ.get("MAX_SCENES", "1"))


if not scenes:
    raise ValueError("Episode has no scenes")

print("Episode:", episode_file.name)
print("Total scenes:", len(scenes))

for scene in scenes[:max_scenes]:
    number = scene["scene_number"]

    output_file = (
        IMAGE_DIR /
        f"{episode_file.stem}-scene-{number:02d}.png"
    )

    if output_file.exists():
        print("Already generated:", output_file)
        continue

    prompt = f"""
Create one high-quality 3D animated children's cartoon frame.

SERIES: Tiny Toon Planet

CHARACTER DESIGN BIBLE:
{characters}

SCENE:
{scene.get('visual_description', '')}

CAMERA:
{scene.get('camera_direction', 'Cinematic medium-wide shot')}

STRICT REQUIREMENTS:
- Keep every recurring character identical to the character bible.
- Same fur colors, clothing, body proportions and facial features.
- Beautiful colorful 3D animation.
- Expressive faces and cinematic lighting.
- Family-friendly visuals for children aged 4-10.
- Landscape 16:9 composition for YouTube.
- One complete scene, not a collage or storyboard.
- No text, captions, logos or watermarks.
- Keep important characters clearly visible.
"""

    print(f"Generating scene {number}...")

    generate_image(prompt, str(output_file))

    print("Saved:", output_file)

    time.sleep(3)

print("ALL SCENE IMAGES GENERATED SUCCESSFULLY!")
