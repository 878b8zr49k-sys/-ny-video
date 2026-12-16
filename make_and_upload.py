import os, random, subprocess, glob, json, urllib.request, urllib.parse
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

HOURS = float(os.getenv("DURATION_HOURS", "1"))
PRIVACY = os.getenv("PRIVACY", "private")  # private / unlisted / public
VIDEOS_PER_AUDIO = 3
h = int(HOURS) if HOURS == int(HOURS) else HOURS

st = json.load(open("state.json")) if os.path.exists("state.json") else {"audio": "", "count": 0, "titles": []}

# ---- AUDIO: stesso file per 3 video, poi cambia ----
auds = sorted(glob.glob("audio/*.mp3"))
if not auds:
    raise SystemExit("Mancano audio in audio/")
if st["audio"] not in auds or st["count"] >= VIDEOS_PER_AUDIO:
    others = [a for a in auds if a != st["audio"]] or auds
    st["audio"], st["count"] = random.choice(others), 0
aud = st["audio"]

# ---- TITOLO E DESCRIZIONE sempre diversi ----
ADJ = ["relaxing", "calm", "peaceful", "cozy", "soothing", "chill", "dreamy", "quiet"]
PLACE = ["NY skyline", "New York skyline", "Manhattan skyline", "NYC skyline", "New York City view"]
for _ in range(200):
    title = f"{random.choice(PLACE)} | {h}h {random.choice(ADJ)} video"
    if title not in st["titles"]:
        break
st["titles"] = (st["titles"] + [title])[-100:]

OPEN = ["Relax with {n} hour of the New York skyline.", "A {n}-hour escape above the streets of New York.",
        "Let the city lights of New York calm your mind for {n} hour.", "{n} hour of peaceful New York views.",
        "Slow down and enjoy {n} hour of the Manhattan skyline."]
USE = ["Perfect for studying.", "Great for working or reading.", "Ideal for falling asleep.",
       "Use it as background for focus time.", "Made for unwinding after a long day.",
       "Good for meditation and relaxing."]
CLOSE = ["Put on your headphones and breathe.", "Leave it running and take a break.",
         "Turn the volume low and let go.", "Take your time, there is no rush.",
         "Enjoy the calm and the view."]
TAGS_ALL = ["newyork", "nyskyline", "relaxing", "relaxingvideo", "chill", "study", "sleep", "manhattan",
            "nyc", "cityview", "focus", "calm", "ambient", "background"]
tags = random.sample(TAGS_ALL, 6)
desc = " ".join([random.choice(OPEN).format(n=h), random.choice(USE), random.choice(CLOSE)]) \
       + "\n\n" + " ".join("#" + t for t in tags)

# ---- IMMAGINE nuova da Unsplash, mai usata prima ----
def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"Accept-Version": "v1"})).read()

def new_image():
    key = os.environ["UNSPLASH_KEY"]
    used = set(open("used_ids.txt").read().split()) if os.path.exists("used_ids.txt") else set()
    for _ in range(10):
        q = urllib.parse.urlencode({"query": random.choice(["new york skyline", "manhattan skyline", "new york city night", "new york rooftop view"]),
            "orientation": "landscape", "per_page": 30, "page": random.randint(1, 10), "client_id": key})
        for p in json.loads(get("https://api.unsplash.com/search/photos?" + q))["results"]:
            if p["id"] not in used:
                get(p["links"]["download_location"] + "&client_id=" + key)
                open("img.jpg", "wb").write(get(p["urls"]["raw"] + "&w=1920&h=1080&fit=crop"))
                open("used_ids.txt", "a").write(p["id"] + "\n")
                return "img.jpg"
    raise SystemExit("Nessuna immagine nuova trovata")

img = new_image()

subprocess.run([
    "ffmpeg", "-y", "-loop", "1", "-framerate", "1", "-i", img,
    "-stream_loop", "-1", "-i", aud, "-t", str(int(HOURS * 3600)),
    "-vf", "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720",
    "-c:v", "libx264", "-preset", "ultrafast", "-tune", "stillimage",
    "-pix_fmt", "yuv420p", "-r", "1", "-c:a", "aac", "-b:a", "128k",
    "out.mp4"], check=True)

creds = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"],
    token_uri="https://oauth2.googleapis.com/token",
    client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"])
yt = build("youtube", "v3", credentials=creds)
body = {"snippet": {"title": title, "description": desc, "tags": tags, "categoryId": "10"},
        "status": {"privacyStatus": PRIVACY, "selfDeclaredMadeForKids": False}}
req = yt.videos().insert(part="snippet,status", body=body,
        media_body=MediaFileUpload("out.mp4", chunksize=50*1024*1024, resumable=True))
resp = None
while resp is None:
    _, resp = req.next_chunk()
st["count"] += 1
json.dump(st, open("state.json", "w"))
print("Caricato:", resp["id"], "|", title, "| audio:", aud)
