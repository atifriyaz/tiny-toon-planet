import json
import os
from pathlib import Path
from datetime import date

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def main():
    client_id = os.getenv("YOUTUBE_CLIENT_ID")
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET")
    refresh_token = os.getenv("YOUTUBE_REFRESH_TOKEN")

    if not all((client_id, client_secret, refresh_token)):
        raise RuntimeError(
            "YouTube upload blocked: YOUTUBE_CLIENT_ID, "
            "YOUTUBE_CLIENT_SECRET and YOUTUBE_REFRESH_TOKEN are required. "
            "Failing loudly instead of reporting a false-success run."
        )

    credentials = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )
    youtube = build("youtube", "v3", credentials=credentials)

    today = date.today()
    privacy = os.getenv("YOUTUBE_PRIVACY_STATUS", "private")
    if privacy not in ("private", "unlisted", "public"):
        raise ValueError("YOUTUBE_PRIVACY_STATUS must be private, unlisted or public")

    episode_files = sorted(Path("episodes").glob("*-episode.json"))
    if not episode_files:
        raise FileNotFoundError("No episode JSON found in episodes/")
    with episode_files[-1].open("r", encoding="utf-8") as f:
        episode = json.load(f)

    # Two full episodes (Hindi + English) and two vertical Shorts daily.
    upload_queue = [
        ("hi", False),
        ("en", False),
        ("hi", True),
        ("en", True),
    ]

    for language, is_short in upload_queue:
        suffix = "-short" if is_short else ""
        video_path = (
            Path("output")
            / f"{today}-tiny-toon-planet-{language}{suffix}.mp4"
        )
        if not video_path.exists():
            raise FileNotFoundError(
                f"Expected {'Short' if is_short else 'long video'} missing: {video_path}"
            )

        title = episode.get(f"title_{language}", "Tiny Toon Planet")
        description = episode.get(f"description_{language}", "")
        moral = episode.get(f"moral_{language}", "")
        if is_short:
            video_title = f"{title} | {'Hindi' if language == 'hi' else 'English'} Cartoon #Shorts"
            video_description = (
                f"{description}\n\n"
                f"{'सीख' if language == 'hi' else 'Lesson'}: {moral}\n\n"
                "Watch the full episode on Tiny Toon Planet! #Shorts #KidsCartoon #TinyToonPlanet"
            )
        else:
            video_title = f"{title} | Tiny Toon Planet"
            video_description = (
                f"{description}\n\nLesson: {moral}\n\n"
                "A bilingual-friendly animated story from Tiny Toon Planet. "
                "Made for children and families."
            )

        body = {
            "snippet": {
                "title": video_title[:100],
                "description": video_description[:5000],
                "tags": [
                    "Tiny Toon Planet", "kids cartoon", "3D animation",
                    "children stories",
                    "Hindi cartoon" if language == "hi" else "English cartoon",
                    "Shorts" if is_short else "full cartoon episode",
                ],
                "categoryId": "1",
                "defaultLanguage": "hi" if language == "hi" else "en",
            },
            "status": {
                "privacyStatus": privacy,
                "selfDeclaredMadeForKids": True,
            },
        }

        media = MediaFileUpload(
            str(video_path), mimetype="video/mp4",
            chunksize=8 * 1024 * 1024, resumable=True
        )
        request = youtube.videos().insert(
            part="snippet,status", body=body, media_body=media,
            notifySubscribers=False
        )
        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                print(
                    f"{language} {'Short' if is_short else 'long'} upload: "
                    f"{int(status.progress() * 100)}%"
                )

        kind = "Short" if is_short else "long video"
        print(
            f"Uploaded {language} {kind}: "
            f"https://youtu.be/{response['id']}"
        )


if __name__ == "__main__":
    main()
