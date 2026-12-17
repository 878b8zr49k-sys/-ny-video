import glob
import json
import os
import random
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# Impostazioni: modificabili da GitHub Actions Variables.
HOURS = float(os.getenv("DURATION_HOURS", "1"))
PRIVACY = os.getenv("PRIVACY", "private")  # private / unlisted / public
VIDEOS_PER_RUN = 6
VIDEOS_PER_AUDIO = 3

if HOURS <= 0 or HOURS > 12:
    raise SystemExit("DURATION_HOURS deve essere maggiore di 0 e non superiore a 12.")
if PRIVACY not in {"private", "unlisted", "public"}:
    raise SystemExit("PRIVACY deve essere private, unlisted oppure public.")

STATE_FILE = Path("state.json")
USED_FILE = Path("used_ids.txt")
IMAGE_FILE = Path("img.jpg")
OUTPUT_FILE = Path("out.mp4")


def load_state():
    if not STATE_FILE.exists():
        return {"audio": "", "count": 0, "titles": []}
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return {
            "audio": data.get("audio", ""),
            "count": int(data.get("count", 0)),
            "titles": list(data.get("titles", [])),
        }
    except (ValueError, TypeError):
        raise SystemExit("state.json non è valido. Ripristina il formato iniziale prima di continuare.")


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def http_get(url, headers=None):
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=90) as response:
        return response.read()


def unsplash_request(url, key):
    return http_get(url, {
        "Authorization": f"Client-ID {key}",
        "Accept-Version": "v1",
    })



# MODIFICA QUI I TEMI DELLE IMMAGINI
IMAGE_THEMES = [
    "New York skyline at night",
    "rainy forest",
    "ocean waves",
    "mountain landscape",
    "cozy cabin with fireplace",
    "starry night sky",
]

def choose_new_image():
    key = os.environ.get("UNSPLASH_KEY")
    if not key:
        raise SystemExit("Manca il GitHub Secret UNSPLASH_KEY.")

    used = set(USED_FILE.read_text(encoding="utf-8").split()) if USED_FILE.exists() else set()
    theme = random.choice(IMAGE_THEMES)

    for _ in range(12):
        query = urllib.parse.urlencode({
            "query": theme,
            "orientation": "landscape",
            "per_page": 30,
            "page": random.randint(1, 10),
        })
        data = json.loads(unsplash_request(
            "https://api.unsplash.com/search/photos?" + query, key
        ).decode("utf-8"))

        for photo in data.get("results", []):
            photo_id = photo.get("id")
            if not photo_id or photo_id in used:
                continue

            download_url = photo.get("links", {}).get("download_location")
            if download_url:
                unsplash_request(download_url, key)

            image_url = photo.get("urls", {}).get("regular") or photo.get("urls", {}).get("raw")
            if not image_url:
                continue

            separator = "&" if "?" in image_url else "?"
            image_url += separator + urllib.parse.urlencode({
                "w": 1920, "h": 1080, "fit": "crop", "auto": "format"
            })
            IMAGE_FILE.write_bytes(http_get(image_url))

            with USED_FILE.open("a", encoding="utf-8") as file:
                file.write(photo_id + "\n")

            user = photo.get("user", {})
            credit_name = user.get("name", "Photographer")
            credit_link = user.get("links", {}).get("html", "https://unsplash.com")
            photo_link = photo.get("links", {}).get("html", "https://unsplash.com")
            credit = f"Photo by {credit_name} on Unsplash: {photo_link} (profile: {credit_link})"

            return str(IMAGE_FILE), credit, theme

    raise SystemExit("Non ho trovato una nuova immagine.")


    used = set(USED_FILE.read_text(encoding="utf-8").split()) if USED_FILE.exists() else set()
    searches = [
        "new york skyline",
        "manhattan skyline",
        "new york city night",
        "new york rooftop view",
    ]

    for _ in range(12):
        query = urllib.parse.urlencode({
            "query": random.choice(searches),
            "orientation": "landscape",
            "per_page": 30,
            "page": random.randint(1, 10),
        })
        data = json.loads(unsplash_request(
            "https://api.unsplash.com/search/photos?" + query, key
        ).decode("utf-8"))

        for photo in data.get("results", []):
            photo_id = photo.get("id")
            if not photo_id or photo_id in used:
                continue

            # Notifica il download secondo le linee guida Unsplash.
            download_url = photo.get("links", {}).get("download_location")
            if download_url:
                unsplash_request(download_url, key)

            image_url = photo.get("urls", {}).get("regular") or photo.get("urls", {}).get("raw")
            if not image_url:
                continue

            separator = "&" if "?" in image_url else "?"
            image_url += separator + urllib.parse.urlencode({
                "w": 1920, "h": 1080, "fit": "crop", "auto": "format"
            })
            IMAGE_FILE.write_bytes(http_get(image_url))
            with USED_FILE.open("a", encoding="utf-8") as file:
                file.write(photo_id + "\n")

            user = photo.get("user", {})
            credit_name = user.get("name", "Unsplash photographer")
            credit_link = user.get("links", {}).get("html", "https://unsplash.com")
            photo_link = photo.get("links", {}).get("html", "https://unsplash.com")
            credit = f"Photo by {credit_name} on Unsplash: {photo_link} (profile: {credit_link})"
            return str(IMAGE_FILE), credit

    raise SystemExit("Non ho trovato una nuova immagine. Riprova più tardi.")


def choose_audio(audio_files, state):
    current = state["audio"]
    count = state["count"]

    if current not in audio_files or count >= VIDEOS_PER_AUDIO:
        alternatives = [item for item in audio_files if item != current]
        current = random.choice(alternatives or audio_files)
        count = 0

    state["audio"] = current
    state["count"] = count
    return current


def make_metadata(hours, previous_titles, credit, video_number):
    adjectives = [
        "relaxing", "calm", "peaceful", "cozy",
        "soothing", "chill", "dreamy", "quiet"
    ]
    places = [
        "NY skyline", "New York skyline",
        "Manhattan skyline", "NYC skyline", "New York City view"
    ]

    title = None
    for _ in range(300):
        candidate = f"{random.choice(places)} | {hours:g}h {random.choice(adjectives)} video"
        if candidate not in previous_titles:
            title = candidate
            break
    if title is None:
        title = f"New York skyline | {hours:g}h relaxing video {random.randint(1000, 9999)}"

    descriptions = [
        f"Relax with {hours:g} hours of New York skyline views.",
        f"Enjoy a peaceful {hours:g}-hour escape above the streets of New York.",
        f"Slow down with {hours:g} hours of calm Manhattan skyline views.",
    ]
    uses = [
        "Perfect as background while studying or working.",
        "A calm city view for a quiet break.",
        "Enjoy the atmosphere at a comfortable volume.",
    ]
    tags = random.sample([
        "newyork", "nyskyline", "relaxing", "relaxingvideo", "chill",
        "study", "manhattan", "nyc", "cityview", "focus", "calm",
        "ambient", "background"
    ], 6)
    description = (
        random.choice(descriptions) + "\n" + random.choice(uses)
        + "\n\nImage credit: " + credit
        + f"\n\nVideo {video_number} of {VIDEOS_PER_RUN} in today's batch."
        + "\n\n" + " ".join("#" + tag for tag in tags)
    )
    return title, description, tags


def render_video(image_path, audio_path, hours):
    seconds = int(hours * 3600)
    command = [
        "ffmpeg", "-y",
        "-loop", "1", "-framerate", "1", "-i", image_path,
        "-stream_loop", "-1", "-i", audio_path,
        "-t", str(seconds),
        "-vf", "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720",
        "-c:v", "libx264", "-preset", "ultrafast", "-tune", "stillimage",
        "-crf", "28", "-pix_fmt", "yuv420p", "-r", "1",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest", "-movflags", "+faststart",
        str(OUTPUT_FILE),
    ]
    subprocess.run(command, check=True)


def upload_video(title, description, tags):
    required = ["YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"]
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise SystemExit("Mancano questi GitHub Secrets: " + ", ".join(missing))

    credentials = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": "10",
        },
        "status": {
            "privacyStatus": PRIVACY,
            "selfDeclaredMadeForKids": False,
        },
    }
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(
            str(OUTPUT_FILE),
            mimetype="video/mp4",
            chunksize=8 * 1024 * 1024,
            resumable=True,
        ),
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"Caricamento YouTube: {int(status.progress() * 100)}%", flush=True)
    return response["id"]


def main():
    audio_files = sorted(glob.glob("audio/*.mp3"))
    if not audio_files:
        raise SystemExit("Non trovo MP3: carica almeno un file .mp3 nella cartella audio/.")

    state = load_state()
    print(f"Avvio lotto: {VIDEOS_PER_RUN} video da {HOURS:g} ora/e ciascuno.", flush=True)
    print(f"Visibilità impostata: {PRIVACY}", flush=True)

    successful = []
    for number in range(1, VIDEOS_PER_RUN + 1):
        audio_path = choose_audio(audio_files, state)
        image_path, credit = choose_new_image()
        title, description, tags = make_metadata(
            HOURS, state["titles"], credit, number
        )

        print(f"\n[{number}/{VIDEOS_PER_RUN}] Creo il video con audio {audio_path}...", flush=True)
        render_video(image_path, audio_path, HOURS)

        print(f"[{number}/{VIDEOS_PER_RUN}] Carico su YouTube...", flush=True)
        video_id = upload_video(title, description, tags)

        # Salva subito dopo ogni upload riuscito, così un'interruzione
        # non fa perdere lo stato dei video già caricati.
        state["count"] += 1
        state["titles"] = (state["titles"] + [title])[-100:]
        save_state(state)
        successful.append(video_id)

        print(f"[{number}/{VIDEOS_PER_RUN}] Pubblicato: https://www.youtube.com/watch?v={video_id}", flush=True)
        print(f"Titolo: {title}", flush=True)

    OUTPUT_FILE.unlink(missing_ok=True)
    print(f"\nCompletato: {len(successful)} video caricati.", flush=True)


if __name__ == "__main__":
    main()
