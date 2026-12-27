"""Awin daily reel: product photo + original music -> Buffer (Facebook, Instagram, YouTube)."""
import datetime as dt, io, json, math, os, pathlib, struct, subprocess, sys, urllib.request, wave
from PIL import Image, ImageDraw, ImageFont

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

def frame(p, path):
    img = Image.new("RGB", (1080, 1920), "white")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 1080, 210), fill="#0b1f4d")
    d.text((540, 105), "AWIN ENTERPRISES", font=font(64), fill="#f5c542", anchor="mm")
    pic = photo(p["img"]).convert("RGBA")
    scale = min(960 / pic.width, 1100 / pic.height)
    pic = pic.resize((int(pic.width * scale), int(pic.height * scale)), Image.LANCZOS)
    img.paste(pic, ((1080 - pic.width) // 2, 250 + (1100 - pic.height) // 2), pic)
    lines, line = [], ""
    for word in p["name"].split():
        test = (line + " " + word).strip()
        if d.textlength(test, font=font(60)) > 980 and line:
            lines.append(line); line = word
        else:
            line = test
    lines.append(line)
    y = 1430
    for t in lines[:3]:
        d.text((540, y), t, font=font(60), fill="#111111", anchor="mm"); y += 76
    d.text((540, y + 20), f'{p["pack"]}   |   \u20b9{p["price"]}', font=font(54), fill="#0b1f4d", anchor="mm")
    d.rectangle((0, 1780, 1080, 1920), fill="#0b1f4d")
    d.text((540, 1850), "awinenterprises.in  |  Ujjain", font=font(44), fill="white", anchor="mm")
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
    fade = rate
    for i in range(fade):
        buf[-1 - i] *= i / fade
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, v)) * 32000)) for v in buf))

def make_video(p, day, date):
    OUT.mkdir(exist_ok=True)
    png, wav, mp4 = OUT / "frame.png", OUT / "music.wav", OUT / f"reel-{date}.mp4"
    frame(p, png); music(wav, day)
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-i", str(png),
        "-i", str(wav), "-t", "12", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", str(mp4)])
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

def main():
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
