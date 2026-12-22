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

# Configurazione tramite GitHub Actions Variables.
HOURS = float(os.getenv("DURATION_HOURS", "1"))
PRIVACY = os.getenv("PRIVACY", "private")
VIDEOS_PER_RUN = int(os.getenv("VIDEOS_PER_RUN", "6"))
VIDEOS_PER_AUDIO = 3

if not 0 < HOURS <= 12:
    raise SystemExit("DURATION_HOURS deve essere > 0 e <= 12.")
if PRIVACY not in {"private", "unlisted", "public"}:
    raise SystemExit("PRIVACY deve essere private, unlisted oppure public.")
if not 1 <= VIDEOS_PER_RUN <= 6:
    raise SystemExit("VIDEOS_PER_RUN deve essere compreso tra 1 e 6.")

STATE_FILE = Path("state.json")
USED_FILE = Path("used_ids.txt")
OUTPUT_FILE = Path("out.mp4")

# Modifica questa lista per cambiare le immagini cercate.
IMAGE_THEMES = [
    "New York skyline at night",
    "rainy forest landscape",
    "ocean waves coastline",
    "mountain landscape",
    "cozy cabin fireplace",
    "starry night sky",
]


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
        raise SystemExit("state.json non è valido: correggilo prima di avviare il workflow.")


def save_state(state):
    STATE_FILE.write_text(
        json.dumps(state, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def http_get(url, headers=None, timeout=90):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "NYVideoAutomation/1.0 (Openverse API client)",
            **(headers or {}),
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def image_extension(data):
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith((b"RIFF",)) and data[8:12] == b"WEBP":
        return ".webp"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    return None


def load_used_ids():
    if not USED_FILE.exists():
        return set()
    return {
        line.strip().split("|", 1)[0]
        for line in USED_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }


def choose_new_image():
    used = load_used_ids()
    themes = IMAGE_THEMES[:]
    random.shuffle(themes)

    # Openverse è un indice: si accettano solo CC0, Public Domain Mark e CC BY.
    # Sono escluse licenze non commerciali, NoDerivatives e ShareAlike.
    allowed_licenses = {"cc0", "pdm", "by"}

    for theme in themes:
        params = urllib.parse.urlencode({
            "q": theme,
            "license": ",".join(sorted(allowed_licenses)),
            "license_type": "commercial",
            "page_size": 20,
            "mature": "false",
            "filter_dead": "true",
        })
        api_url = "https://api.openverse.org/v1/images/?" + params

        try:
            payload = json.loads(http_get(api_url, timeout=45).decode("utf-8"))
        except Exception as exc:
            print(f"Ricerca Openverse non riuscita per '{theme}': {exc}", flush=True)
            continue

        results = payload.get("results", [])
        random.shuffle(results)

        for item in results:
            image_id = str(item.get("id") or "")
            license_code = str(item.get("license") or "").lower()
            image_url = item.get("url")
            landing_url = item.get("foreign_landing_url") or item.get("detail_url")
            license_url = item.get("license_url")

            if (
                not image_id
                or image_id in used
                or license_code not in allowed_licenses
                or not image_url
                or not landing_url
                or not license_url
            ):
                continue

            try:
                data = http_get(image_url, timeout=90)
                extension = image_extension(data)
                if not extension or len(data) < 10_000:
                    continue

                image_path = Path("openverse_image" + extension)
                image_path.write_bytes(data)

                creator = (item.get("creator") or "Autore non indicato").strip()
                title = (item.get("title") or "Immagine").strip()
                credit = (
                    f"Immagine: {title}. Autore: {creator}. "
                    f"Fonte: {landing_url}. Licenza: {license_code.upper()} "
                    f"({license_url})."
                )

                print(f"Immagine scelta: {title} | tema: {theme} | licenza: {license_code}", flush=True)
                return str(image_path), credit, theme, image_id

            except Exception as exc:
                print(f"Download immagine non riuscito ({image_id}): {exc}", flush=True)
                continue

    raise SystemExit(
        "Openverse non ha restituito immagini utilizzabili per i temi disponibili. "
        "Il workflow si ferma senza caricare questo video."
    )


def record_used_id(image_id):
    """Registra l'immagine solo dopo un caricamento YouTube riuscito."""
    with USED_FILE.open("a", encoding="utf-8") as file:
        file.write(image_id + "\n")


def validate_youtube_secrets():
    required = ["YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"]
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise SystemExit(
            "Configurazione YouTube incompleta. Mancano questi GitHub Secrets: "
            + ", ".join(missing)
            + ". Aggiungili in Settings > Secrets and variables > Actions."
        )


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


def make_metadata(hours, previous_titles, credit, video_number, theme):
    adjectives = [
        "relaxing", "calm", "peaceful", "cozy",
        "soothing", "chill", "dreamy", "quiet",
    ]
    theme_name = theme.title()
    theme_tag = "".join(ch for ch in theme.lower().replace(" ", "") if ch.isalnum())[:30]

    title = None
    for _ in range(300):
        candidate = f"{theme_name} | {hours:g}h {random.choice(adjectives)} video"
        if candidate not in previous_titles:
            title = candidate
            break
    if title is None:
        title = f"{theme_name} | {hours:g}h relaxing video {random.randint(1000, 9999)}"

    descriptions = [
        f"Relax with {hours:g} hours of {theme} views.",
        f"Enjoy a peaceful {hours:g}-hour atmosphere featuring {theme}.",
        f"Slow down with {hours:g} hours of calm {theme} scenery.",
    ]
    uses = [
        "Perfect as background while studying or working.",
        "A calm view for a quiet break.",
        "Enjoy the atmosphere at a comfortable volume.",
    ]
    tags = list(dict.fromkeys([
        theme_tag, "relaxing", "relaxingvideo", "chill",
        "study", "focus", "calm", "ambient", "background",
        "nature", "scenery", "sleep", "peaceful",
    ]))[:15]

    description = (
        random.choice(descriptions)
        + "\n" + random.choice(uses)
        + "\n\nImage credit and license:\n" + credit
        + f"\n\nVideo {video_number} of {VIDEOS_PER_RUN} in today's batch."
        + "\n\n" + " ".join("#" + tag for tag in tags[:8])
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
    # Verifica i secrets prima di scaricare immagini o generare video.
    validate_youtube_secrets()

    audio_files = sorted(glob.glob("audio/*.mp3"))
    if not audio_files:
        raise SystemExit("Non trovo MP3: carica almeno un file .mp3 nella cartella audio/.")

    state = load_state()
    print(
        f"Avvio lotto: {VIDEOS_PER_RUN} video da {HOURS:g} ora/e ciascuno. "
        f"Visibilità: {PRIVACY}",
        flush=True,
    )

    successful = []
    for number in range(1, VIDEOS_PER_RUN + 1):
        audio_path = choose_audio(audio_files, state)
        image_path, credit, theme, image_id = choose_new_image()
        title, description, tags = make_metadata(
            HOURS, state["titles"], credit, number, theme
        )

        print(f"\n[{number}/{VIDEOS_PER_RUN}] Creo il video con audio {audio_path}...", flush=True)
        render_video(image_path, audio_path, HOURS)

        print(f"[{number}/{VIDEOS_PER_RUN}] Carico su YouTube...", flush=True)
        try:
            video_id = upload_video(title, description, tags)
            record_used_id(image_id)
        finally:
            # Rimuove i file temporanei anche se il caricamento fallisce.
            OUTPUT_FILE.unlink(missing_ok=True)
            Path(image_path).unlink(missing_ok=True)

        state["count"] += 1
        state["titles"] = (state["titles"] + [title])[-100:]
        save_state(state)
        successful.append(video_id)

        print(
            f"[{number}/{VIDEOS_PER_RUN}] Caricato: "
            f"https://www.youtube.com/watch?v={video_id}",
            flush=True,
        )
        print(f"Titolo: {title}", flush=True)

    print(f"\nCompletato: {len(successful)} video caricati.", flush=True)


if __name__ == "__main__":
    main()
