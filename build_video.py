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


def create_fallback_scene_image(prompt, target):
    """Create a colorful local cartoon frame when hosted image APIs are rate-limited."""
    import hashlib
    import math
    digest = hashlib.sha256(prompt.encode("utf-8")).digest()
    palette = [
        ((112, 198, 255), (184, 232, 255), (55, 155, 91)),
        ((143, 119, 230), (244, 180, 220), (64, 145, 105)),
        ((255, 181, 107), (255, 225, 164), (48, 135, 91)),
        ((89, 177, 190), (180, 225, 208), (55, 125, 91)),
    ]
    sky, horizon, ground = palette[digest[0] % len(palette)]
    image = Image.new("RGB", (1280, 720), sky)
    draw = ImageDraw.Draw(image)
    for y in range(720):
        t = y / 720
        c = tuple(int(sky[i] * (1-t) + horizon[i] * t) for i in range(3))
        draw.line((0, y, 1280, y), fill=c)
    draw.ellipse((930, 65, 1090, 225), fill=(255, 239, 139), outline=(255,255,220), width=8)
    # soft clouds
    for x, y in [(130,120),(420,85),(760,165),(1110,285)]:
        draw.ellipse((x,y,x+150,y+55), fill=(255,255,255))
        draw.ellipse((x+35,y-28,x+115,y+50), fill=(255,255,255))
    draw.rectangle((0, 500, 1280, 720), fill=ground)
    # distant rolling hills and magical trees
    draw.ellipse((-100,420,520,650), fill=(77,174,111))
    draw.ellipse((360,430,980,660), fill=(66,158,101))
    draw.ellipse((820,405,1400,665), fill=(83,181,111))
    for x, h, col in [(80,270,(35,116,82)),(260,220,(44,139,91)),(1030,250,(39,125,88)),(1190,300,(42,136,92))]:
        draw.rectangle((x+45, 500-h//3, x+75, 610), fill=(105,76,54))
        draw.ellipse((x,500-h,x+145,500-h+155), fill=col, outline=(190,240,175), width=5)
        for k in range(5):
            sx=x+20+((digest[k]+k*19)%100); sy=500-h+25+((digest[k+3]+k*13)%95)
            draw.ellipse((sx,sy,sx+12,sy+12),fill=(255,239,130))
    # friendly cartoon characters: rabbit, fox and little robot
    def face(cx, cy, color, kind):
        if kind == "rabbit":
            draw.ellipse((cx-45,cy-100,cx-12,cy-20),fill=color,outline=(70,60,60),width=4)
            draw.ellipse((cx+12,cy-100,cx+45,cy-20),fill=color,outline=(70,60,60),width=4)
        elif kind == "fox":
            draw.polygon([(cx-52,cy-55),(cx-42,cy-105),(cx-5,cy-70)],fill=color,outline=(70,60,60))
            draw.polygon([(cx+5,cy-70),(cx+42,cy-105),(cx+52,cy-55)],fill=color,outline=(70,60,60))
        draw.ellipse((cx-55,cy-65,cx+55,cy+48),fill=color,outline=(70,60,60),width=4)
        draw.ellipse((cx-25,cy-18,cx-14,cy-7),fill=(35,35,45))
        draw.ellipse((cx+14,cy-18,cx+25,cy-7),fill=(35,35,45))
        draw.arc((cx-23,cy+2,cx+23,cy+32),0,180,fill=(80,35,35),width=4)
    centers=[(390,475),(610,480)]
    # bodies and clothes
    for (cx,cy), body, head, kind in [
        (centers[0],(54,120,220),(242,242,232),"rabbit"),
        (centers[1],(235,95,160),(235,135,65),"fox")
    ]:
        draw.rounded_rectangle((cx-48,cy+30,cx+48,cy+155),radius=28,fill=body,outline=(65,55,65),width=4)
        face(cx,cy,head,kind)
        draw.ellipse((cx-65,cy+135,cx-20,cy+165),fill=head,outline=(65,55,65),width=3)
        draw.ellipse((cx+20,cy+135,cx+65,cy+165),fill=head,outline=(65,55,65),width=3)
    # robot friend
    rx, ry = 825, 470
    draw.rounded_rectangle((rx-65,ry-55,rx+65,ry+85),radius=24,fill=(135,190,205),outline=(55,70,85),width=5)
    draw.rounded_rectangle((rx-55,ry-130,rx+55,ry-30),radius=20,fill=(165,205,215),outline=(55,70,85),width=5)
    draw.ellipse((rx-28,ry-95,rx-12,ry-79),fill=(30,65,100))
    draw.ellipse((rx+12,ry-95,rx+28,ry-79),fill=(30,65,100))
    draw.arc((rx-25,ry-75,rx+25,ry-45),0,180,fill=(40,65,80),width=4)
    draw.polygon([(rx-55,ry-110),(rx-105,ry-155),(rx-85,ry-75)],fill=(255,150,65),outline=(70,60,60))
    draw.polygon([(rx+55,ry-110),(rx+105,ry-155),(rx+85,ry-75)],fill=(65,180,220),outline=(70,60,60))
    # tiny magical stars and flowers
    for i in range(22):
        x=40+((digest[i%32]*13+i*47)%1190); y=250+((digest[(i+9)%32]*7+i*29)%390)
        r=5+(digest[(i+17)%32]%9)
        draw.ellipse((x-r,y-r,x+r,y+r),fill=(255,239,135))
    image.save(target, "JPEG", quality=90)
    print(f"Created local fallback cartoon scene: {target}")


def download_scene_image(prompt, target):
    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    api_token = os.environ.get("CLOUDFLARE_API_TOKEN")
    if not account_id or not api_token:
        print("Cloudflare credentials unavailable; using local cartoon fallback.")
        create_fallback_scene_image(prompt, target)
        return

    endpoint = (
        "https://api.cloudflare.com/client/v4/accounts/"
        f"{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    )
    payload = json.dumps({"prompt": prompt, "steps": 4}).encode("utf-8")
    last_error = None
    for attempt in range(2):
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
            from io import BytesIO
            image = Image.open(BytesIO(base64.b64decode(image_b64))).convert("RGB")
            image.save(target, "JPEG", quality=92)
            print(f"Generated image with Cloudflare Workers AI: {target}")
            return
        except urllib.error.HTTPError as error:
            last_error = error
            if error.code == 429:
                print("Cloudflare image quota/rate limit reached; switching to local fallback.")
                break
            if error.code not in (500, 502, 503, 504) or attempt == 1:
                break
            time.sleep(15 * (attempt + 1))
        except Exception as error:
            last_error = error
            break

    print(f"Hosted image generation unavailable ({last_error}); using local fallback.")
    create_fallback_scene_image(prompt, target)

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

    # Turn the opening two scenes into a vertical Short in the same language.
    short_concat = WORK / f"{language}-short-concat.txt"
    short_clips = clips[:2]
    short_concat.write_text(
        "".join(f"file '{p.resolve().as_posix()}'\\n" for p in short_clips),
        encoding="utf-8"
    )
    short_path = OUTPUT / f"{date.today()}-tiny-toon-planet-{language}-short.mp4"
    short_filter = (
        "[0:v]split=2[bg][fg];"
        "[bg]scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,boxblur=20:10[blur];"
        "[fg]scale=1080:1920:force_original_aspect_ratio=decrease[main];"
        "[blur][main]overlay=(W-w)/2:(H-h)/2,setsar=1,format=yuv420p[v]"
    )
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(short_concat),
        "-t", "58", "-filter_complex", short_filter,
        "-map", "[v]", "-map", "0:a?",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "25",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", str(short_path)
    ])
    print(f"Rendered {language} Short: {short_path}")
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
            # Rate-limited hosted generation falls back locally immediately;
            # do not add long per-scene waits to the daily production run.
            download_scene_image(make_image_prompt(scene, bible), target)
        image_paths.append(target)

    for language in ("hi", "en"):
        render_language(episode, language, image_paths)


if __name__ == "__main__":
    main()
