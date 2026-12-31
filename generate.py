
import os
import json
import urllib.request
from datetime import date

API_KEY = os.environ["GEMINI_API_KEY"]

MODEL = "gemini-3.5-flash-lite"

prompt = """
Create an original children's cartoon episode for Tiny Toon Planet.

Language: Hindi.
Age group: 4-10 years.
Length: A short 3-5 minute story.

Create:
1. An original episode title.
2. A fun moral story.
3. Three recurring characters: Chiku, Mili and Toto.
4. Scene-by-scene descriptions.
5. Character dialogues.
6. Narrator voice-over.
7. A positive moral lesson.

Return valid JSON only, with keys:
title, description, scenes, moral.
Each scene must contain visual_description,
narrator, and dialogues.
"""

url = (
    "https://generativelanguage.googleapis.com/"
    f"v1beta/models/{MODEL}:generateContent"
)

payload = {
    "contents": [{
        "parts": [{"text": prompt}]
    }]
}

request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode(),
    headers={
        "Content-Type": "application/json",
        "x-goog-api-key": API_KEY
    },
    method="POST"
)

with urllib.request.urlopen(request, timeout=120) as response:
    result = json.loads(response.read())

text = result["candidates"][0]["content"]["parts"][0]["text"]

if text.startswith("```"):
    text = text.split("\n", 1)[1].rsplit("```", 1)[0]

episode = json.loads(text)

os.makedirs("episodes", exist_ok=True)

filename = f"episodes/{date.today()}-episode.json"

with open(filename, "w", encoding="utf-8") as file:
    json.dump(episode, file, ensure_ascii=False, indent=2)

print("Episode created:", filename)
print("Title:", episode["title"])
