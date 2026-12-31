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
        print(
            "YouTube upload skipped: add YOUTUBE_CLIENT_ID, "
            "YOUTUBE_CLIENT_SECRET and YOUTUBE_REFRESH_TOKEN repository secrets."
        )
        return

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

    for language in ("hi", "en"):
        video_path = Path("output") / f"{today}-tiny-toon-planet-{language}.mp4"
        if not video_path.exists():
            raise FileNotFoundError(video_path)

        episode_files = sorted(Path("episodes").glob("*-episode.json"))
        with episode_files[-1].open("r", encoding="utf-8") as f:
            episode = json.load(f)

        title = episode.get(f"title_{language}", "Tiny Toon Planet")
        description = episode.get(f"description_{language}", "")
        moral = episode.get(f"moral_{language}", "")
        description = (
            f"{description}\n\nLesson: {moral}\n\n"
            "A bilingual-friendly animated story from Tiny Toon Planet. "
            "Made for children and families."
        )[:5000]

        body = {
            "snippet": {
                "title": f"{title} | Tiny Toon Planet"[:100],
                "description": description,
                "tags": [
                    "Tiny Toon Planet", "kids cartoon", "3D animation",
                    "children stories", "Hindi cartoon" if language == "hi"
                    else "English cartoon"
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
                print(f"{language} upload: {int(status.progress() * 100)}%")
        thumbnail_path = Path("output") / f"{today}-thumbnail-{language}.jpg"
        if thumbnail_path.exists():
            try:
                youtube.thumbnails().set(
                    videoId=response["id"],
                    media_body=MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg")
                ).execute()
                print(f"Custom thumbnail set for {language} video")
            except Exception as error:
                print(f"Thumbnail upload skipped for {language}: {error}")

        print(f"Uploaded {language} video: https://youtu.be/{response['id']}")


if __name__ == "__main__":
    main()
