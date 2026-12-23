import glob
import json
import os
import random
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

# Impostazioni modificabili tramite GitHub Actions Variables.
HOURS = float(os.getenv("DURATION_HOURS", "1"))
VIDEOS_PER_RUN = int(os.getenv("VIDEOS_PER_RUN", "6"))

if not 0 < HOURS <= 12:
    raise SystemExit("DURATION_HOURS deve essere > 0 e <= 12.")
if not 1 <= VIDEOS_PER_RUN <= 6:
    raise SystemExit("VIDEOS_PER_RUN deve essere compreso tra 1 e 6.")

STATE_FILE = Path("state.json")
USED_FILE = Path("used_ids.txt")
OUTPUT_DIR = Path("output")

# I sei video alternano sempre New York e foresta tropicale.
# Le ricerche privilegiano pioggia, nebbia, notte e cielo coperto.
IMAGE_THEMES = [
    "New York City rainy night skyline wet streets overcast",
    "tropical rainforest rain mist fog dark cloudy atmosphere",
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
            "User-Agent": "NYVideoGenerator/1.0 (Openverse API client)",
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
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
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


def record_used_id(image_id):
    with USED_FILE.open("a", encoding="utf-8") as file:
        file.write(image_id + "\n")


def choose_new_image(theme):
    used = load_used_ids()
    allowed_licenses = {"cc0", "pdm", "by"}
    params = urllib.parse.urlencode({
        "q": theme,
        "license": ",".join(sorted(allowed_licenses)),
        "license_type": "commercial",
        "page_size": 50,
        "mature": "false",
        "filter_dead": "true",
    })
    api_url = "https://api.openverse.org/v1/images/?" + params

    try:
        payload = json.loads(http_get(api_url, timeout=45).decode("utf-8"))
    except Exception as exc:
        raise SystemExit(f"Ricerca Openverse non riuscita per '{theme}': {exc}")

    results = payload.get("results", [])

    # Premiamo pioggia, nebbia e notte; penalizziamo le immagini descritte come soleggiate.
    def image_score(item):
        tags = item.get("tags") or []
        tag_text = " ".join(
            str(tag.get("name", "")) if isinstance(tag, dict) else str(tag)
            for tag in tags
        )
        text = " ".join([
            str(item.get("title") or ""),
            str(item.get("description") or ""),
            tag_text,
        ]).lower()
        score = 0
        for word in ("rain", "rainy", "storm", "wet", "mist", "fog", "cloudy", "overcast", "night", "dark"):
            if word in text:
                score += 3
        for word in ("sunny", "sunshine", "sunlight", "blue sky", "bright sunshine", "sunset"):
            if word in text:
                score -= 5
        return score

    results = sorted(results, key=image_score, reverse=True)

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

            print(
                f"Immagine scelta: {title} | tema richiesto: {theme} | licenza: {license_code}",
                flush=True,
            )
            return str(image_path), credit, theme, image_id

        except Exception as exc:
            print(f"Download immagine non riuscito ({image_id}): {exc}", flush=True)
            continue

    raise SystemExit(
        f"Openverse non ha restituito immagini utilizzabili per '{theme}'. "
        "Il workflow si ferma senza creare il video."
    )


def choose_audio(audio_files, state):
    current = state["audio"]
    count = state["count"]

    if current not in audio_files or count >= 3:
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
    theme_tag = "".join(
        ch for ch in theme.lower().replace(" ", "") if ch.isalnum()
    )[:30]

    title = None
    for _ in range(300):
        candidate = (
            f"{theme_name} | {hours:g}h "
            f"{random.choice(adjectives)} video"
        )
        if candidate not in previous_titles:
            title = candidate
            break
    if title is None:
        title = (
            f"{theme_name} | {hours:g}h relaxing video "
            f"{random.randint(1000, 9999)}"
        )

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


def render_video(image_path, audio_path, hours, output_path):
    seconds = int(hours * 3600)
    command = [
        "ffmpeg", "-y",
        "-loop", "1", "-framerate", "1", "-i", image_path,
        "-stream_loop", "-1", "-i", audio_path,
        "-t", str(seconds),
        "-vf", "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720",
        "-c:v", "libx264", "-preset", "ultrafast", "-tune", "stillimage",
        "-crf", "28", "-pix_fmt", "yuv420p", "-r", "1",
        "-c:a", "aac", "-b:a", "64k",
        "-shortest", "-movflags", "+faststart",
        str(output_path),
    ]
    subprocess.run(command, check=True)


def publication_time(video_number):
    # Orari locali italiani; la programmazione effettiva si imposta manualmente su YouTube Studio.
    if video_number <= 2:
        return "15:00"
    if video_number <= 4:
        return "17:00"
    return "19:00"


def write_metadata(path, title, description, tags, theme, audio_path, hours, video_number):
    scheduled_time = publication_time(video_number)
    content = (
        f"TITOLO\n{title}\n\n"
        f"DESCRIZIONE\n{description}\n\n"
        f"TAG (da copiare nel campo tag di YouTube Studio)\n"
        f"{', '.join(tags)}\n\n"
        f"INFORMAZIONI\n"
        f"Tema: {theme}\n"
        f"Durata prevista: {hours:g} ora/e\n"
        f"Audio utilizzato: {Path(audio_path).name}\n"
        f"Categoria suggerita: Musica\n"
        f"ORARIO DI PUBBLICAZIONE: {scheduled_time} (ora italiana, Europe/Rome)\n"
        f"Programma manualmente questo orario in YouTube Studio.\n"
        f"Visibilità: scegli tu in YouTube Studio\n"
    )
    path.write_text(content, encoding="utf-8")


def main():
    audio_files = sorted(glob.glob("audio/*.mp3"))
    if not audio_files:
        raise SystemExit(
            "Non trovo MP3: carica almeno un file .mp3 nella cartella audio/."
        )

    state = load_state()
    OUTPUT_DIR.mkdir(exist_ok=True)

    # Elimina eventuali risultati precedenti se lo script viene eseguito localmente.
    for old_file in OUTPUT_DIR.iterdir():
        if old_file.is_file():
            old_file.unlink()

    print(
        f"Avvio generazione: {VIDEOS_PER_RUN} video da {HOURS:g} ora/e ciascuno.",
        flush=True,
    )

    successful = []

    for number in range(1, VIDEOS_PER_RUN + 1):
        audio_path = choose_audio(audio_files, state)
        theme = IMAGE_THEMES[(number - 1) % len(IMAGE_THEMES)]
        image_path, credit, theme, image_id = choose_new_image(theme)
        title, description, tags = make_metadata(
            HOURS, state["titles"], credit, number, theme
        )

        video_path = OUTPUT_DIR / f"video_{number:02d}.mp4"
        metadata_path = OUTPUT_DIR / f"video_{number:02d}_dati.txt"

        print(
            f"\n[{number}/{VIDEOS_PER_RUN}] Creo {video_path.name}...",
            flush=True,
        )

        try:
            render_video(image_path, audio_path, HOURS, video_path)
            write_metadata(
                metadata_path, title, description, tags,
                theme, audio_path, HOURS, number,
            )
        finally:
            Path(image_path).unlink(missing_ok=True)

        # L'immagine viene segnata come usata solo dopo aver creato il video.
        record_used_id(image_id)

        state["count"] += 1
        state["titles"] = (state["titles"] + [title])[-100:]
        save_state(state)
        successful.append(video_path.name)

        print(f"[{number}/{VIDEOS_PER_RUN}] Creato: {video_path}", flush=True)
        print(f"Titolo: {title}", flush=True)

    print(
        f"\nCompletato: {len(successful)} video pronti in '{OUTPUT_DIR}'.",
        flush=True,
    )
    print("Scarica l'artifact GitHub Actions per ottenere video e schede dati.")


if __name__ == "__main__":
    main()
