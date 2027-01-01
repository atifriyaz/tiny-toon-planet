import asyncio
import json
import os
import subprocess
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFont

ROOT = Path("episodes")
WORK = Path("build")
OUTPUT = Path("output")
IMAGE_DIR = WORK / "images"
AUDIO_DIR = WORK / "audio"
CLIP_DIR = WORK / "clips"

for folder in (ROOT, WORK, OUTPUT, IMAGE_DIR, AUDIO_DIR, CLIP_DIR):
    folder.mkdir(parents=True, exist_ok=True)

VOICE = {
    "hi": "hi-IN-SwaraNeural",
    "en": "en-US-AnaNeural",
}
WIDTH, HEIGHT, FPS = 1280, 720, 25


def run(command):
    subprocess.run(command, check=True)


def get_episode():
    path = ROOT / f"{date.today()}-episode.json"
    if not path.exists():
        candidates = sorted(ROOT.glob("*-episode.json"))
        if not candidates:
            raise FileNotFoundError("No episode JSON found in episodes/")
        path = candidates[-1]
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def character_context(episode):
    bible = episode.get("character_bible", [])
    return json.dumps(bible, ensure_ascii=False)[:3500]


def make_image_prompt(scene, bible):
    visual = scene.get("visual_description", "")
    return (
        "Wide 16:9 frame from one coherent, premium 3D animated preschool "
        "cartoon film. Bright appealing colors, soft cinematic lighting, "
        "expressive friendly faces, polished family animation, clean detailed "
        "environment. Keep the recurring characters visually consistent with "
        f"this character guide: {bible}. Scene: {visual}. "
        "No letters, no words, no subtitles, no logos, no watermark."
    )


def download_scene_image(prompt, target):
    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    api_token = os.environ.get("CLOUDFLARE_API_TOKEN")
    if not account_id or not api_token:
        raise RuntimeError(
            "Missing CLOUDFLARE_ACCOUNT_ID or CLOUDFLARE_API_TOKEN GitHub Actions secret"
        )

    endpoint = (
        "https://api.cloudflare.com/client/v4/accounts/"
        f"{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    )
    payload = json.dumps({"prompt": prompt, "steps": 4}).encode("utf-8")
    request = urllib.request.Request(
        endpoint,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "TinyToonPlanet/1.0",
        },
        method="POST",
    )

    last_error = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                result = json.loads(response.read().decode("utf-8"))
            image_b64 = result.get("result", {}).get("image")
            if not image_b64:
                raise RuntimeError(
                    "Cloudflare Workers AI returned no image: "
                    + json.dumps(result.get("errors", result))[:1200]
                )
            import base64
            image_bytes = base64.b64decode(image_b64)
            from io import BytesIO
            image = Image.open(BytesIO(image_bytes)).convert("RGB")
            image.save(target, "JPEG", quality=92)
            print(f"Generated image with Cloudflare Workers AI: {target}")
            return
        except Exception as error:
            last_error = error
            print(f"Cloudflare image attempt {attempt + 1}/3 failed: {error}")
            if attempt < 2:
                time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"Cloudflare Workers AI image generation failed: {last_error}")


def scene_text(scene, language):
    parts = []
    narrator = scene.get(f"narrator_{language}", "").strip()
    if narrator:
        parts.append(narrator)
    for line in scene.get("dialogues", []):
        spoken = line.get(f"text_{language}", "").strip()
        if spoken:
            character = line.get("character", "Character")
            parts.append(f"{character}: {spoken}")
    return " ".join(parts)


async def synthesize(text, voice, target):
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(target))


def make_thumbnail(image_path, title, output_path, language):
    image = Image.open(image_path).convert("RGB").resize((1280, 720))
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rectangle((0, 500, 1280, 720), fill=(0, 0, 0, 165))
    try:
        font_path = (
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"
            if language == "hi"
            else "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"
        )
        font = ImageFont.truetype(font_path, 58)
    except OSError:
        font = ImageFont.load_default()
    draw.text((55, 545), title[:55], font=font, fill="white", stroke_width=2, stroke_fill="black")
    Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB").save(
        output_path, quality=92
    )


def render_language(episode, language, image_paths):
    title = episode.get(f"title_{language}", "Tiny Toon Planet")
    clips = []
    for index, (scene, image_path) in enumerate(zip(episode["scenes"], image_paths), 1):
        text = scene_text(scene, language)
        if not text:
            raise ValueError(f"Scene {index} has no {language} speech")
        audio_path = AUDIO_DIR / f"{language}-{index:02d}.mp3"
        asyncio.run(synthesize(text, VOICE[language], audio_path))

        clip_path = CLIP_DIR / f"{language}-{index:02d}.mp4"
        video_filter = (
            "scale=1280:720:force_original_aspect_ratio=increase,"
            "crop=1280:720,"
            "zoompan=z='min(zoom+0.00025,1.08)':d=1:"
            "s=1280x720:fps=25,format=yuv420p"
        )
        run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-loop", "1", "-framerate", str(FPS), "-i", str(image_path),
            "-i", str(audio_path),
            "-vf", video_filter,
            "-c:v", "libx264", "-preset", "ultrafast",
            "-tune", "stillimage", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "128k",
            "-shortest", "-movflags", "+faststart", str(clip_path)
        ])
        clips.append(clip_path)

    concat_file = WORK / f"{language}-concat.txt"
    concat_file.write_text(
        "".join(f"file '{p.resolve().as_posix()}'\n" for p in clips),
        encoding="utf-8"
    )
    video_path = OUTPUT / f"{date.today()}-tiny-toon-planet-{language}.mp4"
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-c", "copy", "-movflags", "+faststart", str(video_path)
    ])

    thumbnail_path = OUTPUT / f"{date.today()}-thumbnail-{language}.jpg"
    make_thumbnail(image_paths[0], title, thumbnail_path, language)
    print(f"Rendered {language} video: {video_path}")


def main():
    episode = get_episode()
    scenes = episode.get("scenes", [])
    if not 12 <= len(scenes) <= 15:
        raise ValueError(f"Expected 12-15 scenes, got {len(scenes)}")

    bible = character_context(episode)
    image_paths = []
    for index, scene in enumerate(scenes, 1):
        target = IMAGE_DIR / f"scene-{index:02d}.jpg"
        if not target.exists():
            if index > 1:
                print("Waiting 46 seconds to respect the free image endpoint limit...")
                time.sleep(46)
            download_scene_image(make_image_prompt(scene, bible), target)
        image_paths.append(target)

    for language in ("hi", "en"):
        render_language(episode, language, image_paths)


if __name__ == "__main__":
    main()
