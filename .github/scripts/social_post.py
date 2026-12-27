"""Awin daily reel: talking product reel with AI voice -> Buffer (Facebook, Instagram, YouTube)."""
import datetime as dt, io, json, math, os, pathlib, random, struct, subprocess, sys, urllib.request, wave
from email.utils import format_datetime
from xml.sax.saxutils import escape
from PIL import Image, ImageChops, ImageDraw, ImageFont

START = dt.date(2026, 12, 28)          # this day posts product #1 of the website order
POST_HOUR = 19                         # 7 PM India time
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
SITE = "https://awinenterprises.in"
CHANNELS = {
    "facebook": "6b0af5a68541f09ecbd4a52b",
    "instagram": "6b0af5fc8541f09ecbd4a7ef",
    "youtube": "6b0af62a8541f09ecbd4a98c",
}
ROOT = pathlib.Path.cwd()
OUT = ROOT / "social_out"

# Runs the website's own catalogue script so the order always matches the home page.
ORDER_JS = r"""
const fs=require('fs'),vm=require('vm');
const file=fs.readFileSync('index.html','utf8').match(/assets\/catalog\.[\w.-]+\.js/)[0];
const any=()=>new Proxy(function(){},{get:(t,k)=>k===Symbol.toPrimitive?()=>'':k===Symbol.iterator?function*(){}:k==='length'?0:k==='then'?undefined:any(),apply:()=>any(),construct:()=>any(),set:()=>true});
const ctx={document:any(),window:any(),localStorage:any(),sessionStorage:any(),location:{search:'',hash:'',pathname:'/',href:''},history:any(),navigator:any(),ResizeObserver:undefined,IntersectionObserver:any(),URLSearchParams,URL,console:{log(){},warn(){},error(){}},setTimeout:()=>0,setInterval:()=>0,clearTimeout(){},requestAnimationFrame:()=>0,fetch:()=>new Promise(()=>{}),addEventListener(){},matchMedia:any()};
let err='';
try{vm.runInNewContext(fs.readFileSync(file,'utf8')+'\n;',ctx)}catch(e){err=e.message}
try{process.stdout.write(vm.runInContext('JSON.stringify(homepageProducts)',ctx))}catch(e){console.error(file,err,e.message);process.exit(1)}
"""

def products():
    return json.loads(subprocess.check_output(["node", "-e", ORDER_JS], cwd=ROOT))

def photo(src):
    if src.startswith("/") or src.startswith(SITE):
        return Image.open(ROOT / src.replace(SITE, "").split("?")[0].lstrip("/"))
    req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
    return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=60).read()))

def font(size):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)

VOICE = "hi-IN-SwaraNeural"          # Hindi female AI voice

# Only general, safe lines: no health or cure claims.
ABOUT = {
    "Beauty & Skincare": "रोज़ की स्किन केयर के लिए",
    "Hair & Grooming": "बालों और ग्रूमिंग की देखभाल के लिए",
    "Home & Kitchen": "आपके घर की रोज़ की ज़रूरत के लिए",
}

def scenes(p):
    """(voice line, big caption) for each part of the reel."""
    about = ABOUT.get(p.get("cat"), "लेने से पहले पैक पर लिखी जानकारी पढ़िए")
    return [
        (f"सुनिए! आज मैं आपको दिखा रही हूँ, {p['name']}।", "आज का प्रोडक्ट"),
        (f"यह है {about}। पैक साइज़ {p['pack']}।", p["pack"]),
        (f"और कीमत सिर्फ़ {p['price']} रुपये।", f"{p['price']} रुपये"),
        ("तो देर किस बात की? अभी ऑर्डर कीजिए, awinenterprises dot in पर, या हमें व्हाट्सएप कीजिए।", "अभी ऑर्डर करें"),
    ]

def speak(text, path):
    subprocess.check_call([sys.executable, "-m", "edge_tts", "--voice", VOICE, "--rate=+8%",
                           "--text", text, "--write-media", str(path)])

def duration(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", str(path)]))

def font(size):
    for f in ("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
              "/usr/share/fonts/truetype/lohit-devanagari/Lohit-Devanagari.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)

def latin(size):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)

def fit(d, text, make, size, width=940):
    while size > 30 and d.textlength(text, font=make(size)) > width:
        size -= 4
    return make(size)

def wrap(d, text, f, width=920):
    lines, line = [], ""
    for word in text.split():
        test = (line + " " + word).strip()
        if d.textlength(test, font=f) > width and line:
            lines.append(line); line = word
        else:
            line = test
    return lines + [line]

def trimmed(pic):
    """Cut the empty white border so the product looks big."""
    flat = Image.new("RGB", pic.size, "white")
    flat.paste(pic, (0, 0), pic)
    box = ImageChops.difference(flat, Image.new("RGB", pic.size, "white")).convert("L").point(lambda v: 255 if v > 18 else 0).getbbox()
    return flat.crop(box) if box else flat

def frame(p, pic, n, caption, path):
    bg = ["#ffd9e2", "#d9ecff", "#fff0b8", "#dcf5dc"][n]
    img = Image.new("RGB", (1080, 1920), bg)
    d = ImageDraw.Draw(img)
    d.text((540, 120), "AWIN ENTERPRISES", font=latin(52), fill="#0b1f4d", anchor="mm")
    kind = latin if caption.isascii() else font
    cap = fit(d, caption, kind, 104)
    d.rounded_rectangle((40, 200, 1040, 390), 50, fill="#0b1f4d")
    d.text((540, 295), caption, font=cap, fill="white", anchor="mm")
    d.rounded_rectangle((60, 450, 1020, 1410), 60, fill="white")
    scale = min(880 / pic.width, 880 / pic.height)
    big = pic.resize((int(pic.width * scale), int(pic.height * scale)), Image.LANCZOS)
    img.paste(big, ((1080 - big.width) // 2, 930 - big.height // 2))
    y = 1475
    for t in wrap(d, p["name"], latin(54))[:2]:
        d.text((540, y), t, font=latin(54), fill="#111111", anchor="mm"); y += 68
    if n == 3:
        d.rounded_rectangle((90, 1615, 990, 1735), 60, fill="#128c3e")
        d.text((540, 1675), "WhatsApp: 7828757646", font=latin(52), fill="white", anchor="mm")
    else:
        d.text((540, 1675), f"\u20b9{p['price']}", font=latin(100), fill="#c2185b", anchor="mm")
    d.text((540, 1815), "awinenterprises.in  |  AI voice", font=latin(36), fill="#0b1f4d", anchor="mm")
    img.save(path)

def music(path, day, seconds=12):
    """Original soft tune made from sine waves; the key changes from day to day."""
    rate, beat = 44100, 0.375
    root = [261.63, 293.66, 329.63, 349.23][day % 4]
    chords = [[0, 4, 7, 12], [7, 11, 14, 19], [9, 12, 16, 21], [5, 9, 12, 17]]
    buf = [0.0] * (rate * seconds)
    def add(freq, start, length, vol):
        a = int(start * rate)
        for i in range(int(length * rate)):
            if a + i >= len(buf): break
            t = i / rate
            env = min(1, t / 0.02) * math.exp(-3 * t / length)
            buf[a + i] += vol * env * math.sin(2 * math.pi * freq * t)
    for n in range(int(seconds / beat)):
        chord = chords[(n // 8) % 4]
        add(root * 2 ** (chord[n % 4] / 12), n * beat, beat * 2, 0.22)
        if n % 8 == 0:
            add(root / 2 * 2 ** (chord[0] / 12), n * beat, beat * 8, 0.25)
    noise = random.Random(day)
    for n in range(int(seconds / beat)):
        start = int(n * beat * rate)
        for i in range(int(0.12 * rate)):
            if start + i >= len(buf): break
            t = i / rate
            if n % 2 == 0:                      # kick drum
                buf[start + i] += 0.5 * math.exp(-30 * t) * math.sin(2 * math.pi * (55 + 60 * math.exp(-40 * t)) * t)
            else:                               # shaker
                buf[start + i] += 0.12 * math.exp(-45 * t) * (noise.random() * 2 - 1)
    fade = rate
    for i in range(fade):
        buf[-1 - i] *= i / fade
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, v)) * 32000)) for v in buf))

def make_video(p, day, date):
    OUT.mkdir(exist_ok=True)
    pic = trimmed(photo(p["img"]).convert("RGBA"))
    parts = []
    for n, (line, caption) in enumerate(scenes(p)):
        png, mp3, part = OUT / f"s{n}.png", OUT / f"s{n}.mp3", OUT / f"s{n}.mp4"
        frame(p, pic, n, caption, png); speak(line, mp3)
        t = duration(mp3) + 0.35
        frames = int(t * 30) + 1
        zoom = f"min(1+0.0009*on,1.09)" if n % 2 == 0 else f"max(1.09-0.0009*on,1)"
        subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", str(png), "-i", str(mp3),
            "-filter_complex", f"[0:v]scale=2160:3840,zoompan=z='{zoom}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={frames}:s=1080x1920:fps=30[v];[1:a]aresample=44100,apad[a]",
            "-map", "[v]", "-map", "[a]", "-t", f"{t:.2f}", "-c:v", "libx264", "-preset", "veryfast",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "2", str(part)])
        parts.append(part)
    listing = OUT / "parts.txt"
    listing.write_text("".join(f"file '{x.name}'\n" for x in parts))
    joined, wav, mp4 = OUT / "joined.mp4", OUT / "music.wav", OUT / f"reel-{date}.mp4"
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(joined)])
    music(wav, day, int(duration(joined)) + 1)
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", str(joined), "-i", str(wav),
        "-filter_complex", "[1:a]volume=0.22[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(mp4)])
    for x in parts + [joined]:
        x.unlink()
    return mp4

def git(*a, cwd):
    return subprocess.check_output(["git", *a], cwd=cwd, text=True).strip()

def media_branch():
    """Separate 'social-media' branch holds the videos and the record of what was scheduled."""
    d = ROOT.parent / "social-media"
    if subprocess.run(["git", "ls-remote", "--exit-code", "--heads", "origin", "social-media"], cwd=ROOT).returncode == 0:
        git("fetch", "--depth=1", "origin", "social-media", cwd=ROOT)
        git("worktree", "add", "-B", "social-media", str(d), "FETCH_HEAD", cwd=ROOT)
    else:
        git("worktree", "add", "--detach", str(d), cwd=ROOT)
        git("checkout", "--orphan", "social-media", cwd=d)
        git("rm", "-rfq", ".", cwd=d)
    git("config", "user.name", "awin-social-bot", cwd=d)
    git("config", "user.email", "actions@users.noreply.github.com", cwd=d)
    return d

def save(d, msg):
    git("add", "-A", cwd=d)
    if git("status", "--porcelain", cwd=d):
        git("commit", "-qm", "[CF-Pages-Skip] " + msg, cwd=d)
        git("push", "-q", "origin", "HEAD:social-media", cwd=d)

def buffer(query, variables):
    req = urllib.request.Request("https://api.buffer.com",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["BUFFER_API_KEY"],
                 "User-Agent": "awin-social/1.0"})
    try:
        res = json.load(urllib.request.urlopen(req, timeout=120))
    except urllib.error.HTTPError as e:
        sys.exit(f"Buffer HTTP {e.code}: {e.read().decode()[:800]}")
    if res.get("errors"):
        sys.exit("Buffer error: " + json.dumps(res["errors"])[:800])
    return res["data"]

MUTATION = """mutation($input: CreatePostInput!) { createPost(input: $input) {
  ... on PostActionSuccess { post { id dueAt } }
  ... on MutationError { message } } }"""

def write_feed(items, date):
    """RSS feed of the daily products; Pinterest reads it and creates Pins."""
    entries = []
    days = (date - START).days
    for day in range(days, max(-1, days - 30), -1):
        p = items[day % len(items)]
        link = f"{SITE}/products/{p['slug']}"
        img = p["img"] if p["img"].startswith("http") else SITE + "/" + p["img"].lstrip("/")
        mime = "image/png" if ".png" in img.lower() else "image/webp" if ".webp" in img.lower() else "image/jpeg"
        # dated the morning of the day before its video post, so it is never in the future
        when = dt.datetime.combine(START + dt.timedelta(days=day - 1), dt.time(9), IST)
        entries.append(f"""<item>
<title>{escape(p['name'] + ' (' + p['pack'] + ')')}</title>
<link>{escape(link)}</link>
<guid isPermaLink="false">{escape(link)}#{day}</guid>
<pubDate>{format_datetime(when)}</pubDate>
<description>{escape(p['name'] + ', ' + p['pack'] + ', Rs ' + str(p['price']) + '. Awin Enterprises, Ujjain.')}</description>
<enclosure url="{escape(img)}" type="{mime}" length="0"/>
<media:content url="{escape(img)}" medium="image"/>
</item>""")
    (ROOT / "feed.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/">
<channel>
<title>Awin Enterprises - Aaj ka product</title>
<link>{SITE}/</link>
<description>Awin Enterprises, Ujjain</description>
{chr(10).join(entries)}
</channel>
</rss>
""", encoding="utf-8")

def publish_feed(items, date):
    write_feed(items, date)
    git("add", "feed.xml", cwd=ROOT)
    if not git("status", "--porcelain", "feed.xml", cwd=ROOT):
        return
    git("-c", "user.name=awin-social-bot", "-c", "user.email=actions@users.noreply.github.com",
        "commit", "-qm", f"Update product feed {date}", cwd=ROOT)
    git("-c", "user.name=awin-social-bot", "-c", "user.email=actions@users.noreply.github.com",
        "pull", "-q", "--rebase", "origin", "main", cwd=ROOT)
    git("push", "-q", "origin", "HEAD:main", cwd=ROOT)
    print("feed.xml updated")

def install_voice():
    if os.environ.get("GITHUB_ACTIONS") and not os.path.exists("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"):
        subprocess.check_call(["sudo", "apt-get", "install", "-y", "-qq", "fonts-noto-core"])
    try:
        import edge_tts  # noqa: F401
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "--user", "--break-system-packages", "edge-tts==7.4.0"])

def main():
    install_voice()
    mode = os.environ.get("MODE", "preview")
    now = dt.datetime.now(IST)
    date = max(now.date(), START)
    due = dt.datetime.combine(date, dt.time(POST_HOUR), IST)
    if due <= now + dt.timedelta(minutes=10):
        date += dt.timedelta(days=1); due += dt.timedelta(days=1)
    items = products()
    day = (date - START).days
    p = items[day % len(items)]
    print(f"{date}: product {day % len(items) + 1}/{len(items)} = {p['name']} ({p['pack']}) Rs {p['price']}")
    video = make_video(p, day, date)
    link = f"{SITE}/products/{p['slug']}"
    text = f"{p['name']} ({p['pack']}) | \u20b9{p['price']}\nAwin Enterprises, Ujjain\n{link}"
    print(text)
    if mode != "post":
        print("Preview only. Nothing was sent to Buffer."); return

    publish_feed(items, date)
    d = media_branch()
    log_file = d / "scheduled.json"
    log = json.loads(log_file.read_text()) if log_file.exists() else {}
    done = log.setdefault(str(date), {})
    todo = [c for c in CHANNELS if c not in done]
    if not todo:
        print("Already scheduled for", date); return
    target = d / video.name
    if not target.exists():
        target.write_bytes(video.read_bytes())
        for old in sorted(d.glob("reel-*.mp4"))[:-14]:
            old.unlink()
        save(d, f"video {date}")
    url = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{git('rev-parse', 'HEAD', cwd=d)}/{video.name}"

    failed = []
    for c in todo:
        meta = {"facebook": {"type": "reel"},
                "instagram": {"type": "reel", "shouldShareToFeed": True},
                "youtube": {"title": f"{p['name']} | Awin Enterprises"[:100], "categoryId": "26",
                            "privacy": "public", "madeForKids": False}}[c]
        res = buffer(MUTATION, {"input": {"channelId": CHANNELS[c], "text": text, "schedulingType": "automatic",
            "mode": "customScheduled", "dueAt": due.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "assets": [{"video": {"url": url}}], "metadata": {c: meta}}})["createPost"]
        if "post" in res:
            done[c] = res["post"]["id"]
            log_file.write_text(json.dumps(log, indent=1)); save(d, f"scheduled {c} {date}")
            print(c, "scheduled for", due.strftime("%d %b %I:%M %p IST"))
        else:
            failed.append(c); print(c, "FAILED:", res.get("message"))
    if failed:
        sys.exit("Failed: " + ", ".join(failed))

if __name__ == "__main__":
    main()
