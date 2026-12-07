"""Launch Encounter using the existing Cleveland collection beside this folder."""
import csv
import hashlib
import json
import mimetypes
import ntpath
import os
import shutil
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Encounter</title>
<style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#101412;color:#f0e8d9;font:14px system-ui,sans-serif}main{min-height:100svh;position:relative;isolation:isolate;overflow:hidden;background:radial-gradient(ellipse at 66% 42%,#253029 0%,#141a16 42%,#101412 74%)}canvas{position:absolute;inset:0;width:100%;height:100%;z-index:-1}header{display:flex;justify-content:space-between;gap:12px;margin:0 6vw;padding:24px 0 16px;border-bottom:1px solid #f0e8d94a;letter-spacing:.12em;text-transform:uppercase;font-size:11px}section{position:absolute;left:6vw;bottom:15%;pointer-events:none}h1{font:400 clamp(55px,13vw,186px)/.95 Georgia,serif;letter-spacing:-.065em;margin:0}p{color:#d3c7b4;margin:18px 0 0}main>button{position:absolute;right:6vw;bottom:6%;border:1px solid #d3c7b480;border-radius:30px;background:#101412;padding:10px 16px;color:inherit;font:inherit;cursor:pointer}button:focus-visible{outline:2px solid #f0e8d9;outline-offset:5px}

.archive{padding:42px 6vw 64px;background:#181d19;border-top:1px solid #f0e8d930}
.archive h2{font:400 clamp(30px,5vw,54px) Georgia;margin:0 0 18px}
.search{width:min(100%,540px);padding:12px 14px;background:#101412;color:inherit;border:1px solid #c7bba67a;border-radius:3px;font:inherit}
#status{margin:9px 0 20px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(150px,42vw),1fr));gap:14px}
.card{display:flex;flex-direction:column;text-align:left;gap:8px;color:inherit;background:#222923;border:1px solid #f0e8d92b;padding:9px;cursor:pointer;font:inherit;overflow-wrap:anywhere}
.card[aria-pressed=true]{border-color:#e1bc8c}.card img{width:100%;height:126px;object-fit:contain;background:#111612}.card small{color:#c9bfae}
.archive button:focus-visible,a:focus-visible{outline:2px solid #f0e8d9;outline-offset:3px}
#more,#compose{margin-top:18px;background:#101412;color:inherit;border:1px solid #c7bba67a;padding:9px 13px;cursor:pointer}
#current{position:absolute;bottom:4%;left:6vw;max-width:55%;color:#d3c7b4}
header a{color:inherit}
</style>
</head>
<body>
<main id="stage">
<canvas aria-hidden="true"></canvas>
<header><span>Encounter</span><a href="#collection">Explore collection ↓</a></header>
<section><h1>Encounter</h1><p>Move across the image to unfold it.</p></section>
<span id="current">Motion study</span><button id="pause" type="button">Pause motion</button>
</main><section class="archive" id="collection" style="position:static;pointer-events:auto"><h2>Collection</h2><input class="search" id="query" type="search" aria-label="Search the collection" placeholder="Search by title, artist, medium or year"><p id="status" aria-live="polite">Loading the collection…</p><div class="grid" id="grid"></div><button type="button" id="more" hidden>Show more</button> <button type="button" id="compose" hidden>View composition ↑</button></section>
<script>
const canvas = document.querySelector('canvas');
const ctx = canvas.getContext('2d');
const button = document.querySelector('#pause');
const defaultPalette = ['#e1bc8c', '#c18066', '#b8bca0', '#7ea5a3', '#caba9d'];
let palette = defaultPalette;
let width, height, time = 0, previous, spread = 0.3, target = spread;
let playing = !matchMedia('(prefers-reduced-motion: reduce)').matches;
function sizeCanvas() {
  const scale = Math.min(devicePixelRatio || 1, 2);
  width = canvas.clientWidth;
  height = canvas.clientHeight;
  canvas.width = width * scale;
  canvas.height = height * scale;
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
}
function updateButton() {
  button.textContent = playing ? 'Pause motion' : 'Play motion';
}
function draw(now) {
  const elapsed = Math.min(now - (previous ?? now), 40);
  previous = now;
  if (playing) {
    time += elapsed * 0.00027;
    spread += (target - spread) * (1 - Math.exp(-elapsed / 180));
  }
  ctx.clearRect(0, 0, width, height);
  ctx.save();
  ctx.translate(width * 0.61, height * 0.43);
  const size = Math.min(width, height) * .48;
  const lines = 124;
  for (let i = 0; i < lines; i++) {
    const band = i / (lines - 1);
    ctx.beginPath();
    for (let j = 0; j <= 125; j++) {
      const u = j / 125;
      const a = u * Math.PI * (2.1 + .48 * spread) + band * 2.2 + time;
      const r = size * (.15 + u * .88) * (.75 + .25 * Math.sin(u * 3 + band * 3));
      const x = Math.cos(a) * r * (1.10 + .60 * spread) + (band - .5) * size * .85;
      const y = Math.sin(a) * r * .64 + Math.sin(u * 7 + band * 5 - time) * size * (.13 + spread * .29);
      if (j === 0) ctx.moveTo(x,y);
      else ctx.lineTo(x,y);
    }
    ctx.strokeStyle = palette[Math.min(palette.length - 1, Math.floor(band * palette.length))];
    ctx.globalAlpha = .17 + .21 * Math.sin(band * Math.PI);
    ctx.lineWidth = i % 13 === 0 ? 1.75 : .65;
    ctx.stroke();
  }
  ctx.restore();
  requestAnimationFrame(draw);
}
canvas.addEventListener('pointermove', event => {
  target = Math.max(0, Math.min(1, event.offsetX / width));
});
canvas.addEventListener('pointerleave', () => { target = .3; });
button.addEventListener('click', () => { playing = !playing; updateButton(); });
window.addEventListener('resize', sizeCanvas);
sizeCanvas();
updateButton();
requestAnimationFrame(draw);

const search = document.querySelector('#query');
const grid = document.querySelector('#grid');
const status = document.querySelector('#status');
const current = document.querySelector('#current');
const more = document.querySelector('#more');
const compose = document.querySelector('#compose');
search.placeholder = 'Try flower, portrait, river, or an artist';
const selected = new Map();
const samples = new Map();
let artworks = [];
let visible = 24;
let revision = 0;
let results = null;
let searchMessage = '';
let searchVersion = 0;
let searchTimer;

function imagePalette(url) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onerror = reject;
    image.onload = () => {
      try {
        const sample = document.createElement('canvas');
        sample.width = 36;
        sample.height = 36;
        const painter = sample.getContext('2d');
        painter.drawImage(image, 0, 0, 36, 36);
        const pixels = painter.getImageData(0, 0, 36, 36).data;
        const groups = Array.from({length:5}, () => [0,0,0,0]);
        for (let y=2;y<34;y++) for(let x=2;x<34;x++) {
          const i=(y*36+x)*4;
          if (pixels[i+3] < 128) continue;
          const g=groups[Math.min(4, Math.floor(x/7.2))];
          for(let c=0;c<3;c++) g[c]+=pixels[i+c];
          g[3]++;
        }
        resolve(groups.filter(g => g[3]).map(g => g.slice(0,3).map(v => Math.round(v/g[3]))));
      } catch (error) { reject(error); }
    };
    image.src = url;
  });
}

async function updateArt() {
  const ticket = ++revision;
  const chosen = Array.from(selected.values());
  current.textContent = chosen.length ? chosen.map(a => a.title).join(' / ') : 'Motion study';
  compose.hidden = chosen.length === 0;
  const palettes = await Promise.all(chosen.map(a => {
    if (!samples.has(a.id)) samples.set(a.id, imagePalette(a.image).catch(() => { samples.delete(a.id); return []; }));
    return samples.get(a.id);
  }));
  if (ticket !== revision) return;
  const colors = palettes.flat();
  palette = colors.length ? colors.map(rgb => 'rgb(' + rgb.map(v=>Math.round(v * .82 + 38)).join(',') + ')') : defaultPalette;
}

function render() {
  const matches = results ?? artworks;
  const count = () => (searchMessage || matches.length + ' works') + ' · ' + selected.size + '/3 selected';
  status.textContent = count();
  grid.replaceChildren();
  for (const a of matches.slice(0, visible)) {
    const card = document.createElement('button');
    card.type = 'button';
    card.className = 'card';
    card.setAttribute('aria-pressed', selected.has(a.id));
    const image = document.createElement('img');
    image.src = a.image;
    image.loading = 'lazy';
    image.alt = '';
    const title = document.createElement('strong');
    title.textContent = a.title;
    const detail = document.createElement('small');
    detail.textContent = [a.creator, a.date].filter(Boolean).join(' · ');
    card.append(image, title, detail);
    card.onclick = () => {
      if (selected.has(a.id)) selected.delete(a.id);
      else if (selected.size < 3) selected.set(a.id, a);
      else {
        status.textContent = 'Deselect a work before adding another.';
        return;
      }
      card.setAttribute('aria-pressed', selected.has(a.id));
      status.textContent = count();
      updateArt();
    };
    grid.append(card);
  }
  more.hidden = visible >= matches.length;
}
async function runSearch(query, version) {
  try {
    const response = await fetch('/search?q=' + encodeURIComponent(query));
    if (!response.ok) throw new Error('Search unavailable');
    const data = await response.json();
    if (version !== searchVersion) return;
    results = data.works;
    searchMessage = data.message;
    render();
    if (data.waiting) searchTimer = setTimeout(() => runSearch(query, version), 5000);
  } catch {
    if (version !== searchVersion) return;
    searchMessage = 'Search unavailable. Check the Encounter terminal.';
    render();
  }
}
search.oninput = () => {
  clearTimeout(searchTimer);
  const version = ++searchVersion;
  const query = search.value.trim();
  visible = 24;
  results = query ? [] : null;
  searchMessage = query ? 'Searching…' : '';
  render();
  if (query) searchTimer = setTimeout(() => runSearch(query, version), 300);
};
more.onclick = () => { visible += 24; render(); };
compose.onclick = () => document.querySelector('#stage').scrollIntoView({behavior: 'smooth'});
fetch('/catalog').then(response => {
  if (!response.ok) throw new Error('Catalogue unavailable');
  return response.json();
}).then(data => { artworks = data; render(); }).catch(() => {
  status.textContent = 'Could not load the collection. Check the Encounter terminal.';
});
</script>
</body>
</html>'''

IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif", ".bmp"}

def load_catalog(dataset):
    images = {
        path.name.casefold(): path
        for path in (dataset / "images").iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_TYPES
    }
    catalog, files = [], {}
    with (dataset / "workshop2_data" / "manifest.csv").open(
        encoding="utf-8-sig", newline=""
    ) as manifest:
        for row in csv.DictReader(manifest):
            name = ntpath.basename((row.get("local_path") or "").strip())
            path = images.get(name.casefold())
            if path is None:
                continue
            item_id = str(len(catalog))
            values = {key: (row.get(key) or "").strip() for key in (
                "title", "creator", "date", "medium", "culture", "query"
            )}
            values["title"] = values["title"] or path.stem
            catalog.append({
                "id": item_id,
                "image": "/artwork/" + item_id,
                "search": " ".join(values.values()).lower(),
                **values,
            })
            files[item_id] = path
    if not catalog:
        raise ValueError("No manifest rows matched image files.")
    return catalog, files

class VisualSearch:
    model_name = "openai/clip-vit-base-patch32"

    def __init__(self, catalog, files, cache):
        self.catalog = catalog
        self.files = files
        self.cache = cache
        self.status = "Preparing visual search"
        self.ready = False
        self.failed = False
        self.lock = threading.Lock()
        self.queries = {}

    def prepare(self):
        try:
            self.load()
        except Exception as error:
            self.failed = True
            self.status = "Visual search could not start. See the Encounter terminal."
            print(f"Visual search failed: {error}", flush=True)

    def load(self):
        import torch
        from PIL import Image, ImageOps
        from transformers import CLIPModel, CLIPProcessor

        torch.set_num_threads(min(os.cpu_count() or 2, 6))
        self.torch = torch
        self.status = "Loading the visual search model"
        print("Loading CLIP. First launch downloads the model weights.", flush=True)
        self.processor = CLIPProcessor.from_pretrained(self.model_name)
        self.model = CLIPModel.from_pretrained(self.model_name).eval()
        signature = hashlib.sha256()
        for key, path in self.files.items():
            stat = path.stat()
            signature.update(repr((key, path.name, stat.st_size, stat.st_mtime_ns)).encode("utf-8"))
        fingerprint = signature.hexdigest()
        try:
            saved = json.loads(self.cache.read_text(encoding="utf-8"))
            if saved["fingerprint"] == fingerprint and saved["model"] == self.model_name:
                self.ids = saved["ids"]
                self.features = torch.tensor(saved["vectors"], dtype=torch.float32)
                self.ready = True
                print(f"Visual search ready: {len(self.ids)} indexed works.", flush=True)
                return
        except (OSError, ValueError, KeyError, TypeError):
            pass

        entries = list(self.files.items())
        ids, vectors = [], []
        for offset in range(0, len(entries), 8):
            images = []
            for key, path in entries[offset:offset + 8]:
                try:
                    with Image.open(path) as image:
                        images.append(ImageOps.exif_transpose(image).convert("RGB"))
                    ids.append(key)
                except (OSError, ValueError) as error:
                    print(f"Skipped {path.name}: {error}", flush=True)
            if images:
                inputs = self.processor(images=images, return_tensors="pt")
                with torch.inference_mode():
                    batch = self.model.get_image_features(**inputs)
                    batch = getattr(batch, "pooler_output", batch)
                    vectors.extend(torch.nn.functional.normalize(batch, dim=-1).tolist())
            processed = min(offset + 8, len(entries))
            self.status = f"Indexing images: {processed}/{len(entries)}"
            if processed % 40 == 0 or processed == len(entries):
                print(self.status, flush=True)
        if not ids:
            raise ValueError("No images could be indexed.")
        self.ids, self.features = ids, torch.tensor(vectors, dtype=torch.float32)
        saved = {"fingerprint": fingerprint, "model": self.model_name, "ids": ids, "vectors": vectors}
        temporary = self.cache.with_suffix(".tmp")
        temporary.write_text(json.dumps(saved), encoding="utf-8")
        temporary.replace(self.cache)
        self.ready = True
        print(f"Visual search ready: {len(ids)} indexed works.", flush=True)

    def search(self, query):
        words = query.casefold().split()
        exact = [work for work in self.catalog if all(word in work["search"] for word in words)]
        if not self.ready:
            return {"works": exact, "message": self.status, "waiting": not self.failed}
        with self.lock:
            if query not in self.queries:
                prompts = [query, f"a painting depicting {query}", f"an artwork showing {query}"]
                inputs = self.processor(text=prompts, padding=True, truncation=True, return_tensors="pt")
                torch = self.torch
                with torch.inference_mode():
                    text = self.model.get_text_features(**inputs)
                    text = getattr(text, "pooler_output", text)
                    vector = torch.nn.functional.normalize(text, dim=-1).mean(dim=0)
                    ranks = (self.features @ vector).argsort(descending=True).tolist()
                self.queries[query] = [self.catalog[int(self.ids[i])] for i in ranks[:36]]
                if len(self.queries) > 100:
                    del self.queries[next(iter(self.queries))]
            ranked = self.queries[query]
        # Keep catalogue matches available without burying image-ranked results.
        combined = list({work["id"]: work for work in [*ranked[:12], *exact, *ranked[12:]]}.values())
        return {"works": combined, "message": f"{len(combined)} visual and catalogue matches", "waiting": False}


def handler_for(catalog, files, visual):
    encoded_catalog = json.dumps(catalog, ensure_ascii=False).encode("utf-8")

    class Handler(BaseHTTPRequestHandler):
        def send_content(self, content, content_type):
            self.send_headers(content_type, len(content))
            self.wfile.write(content)

        def send_headers(self, content_type, length):
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(length))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()

        def do_GET(self):
            parsed = urlsplit(self.path)
            route = parsed.path
            if route == "/":
                self.send_content(HTML.encode("utf-8"), "text/html; charset=utf-8")
            elif route == "/catalog":
                self.send_content(encoded_catalog, "application/json; charset=utf-8")
            elif route == "/search":
                query = parse_qs(parsed.query).get("q", [""])[0].strip()[:200]
                result = visual.search(query)
                self.send_content(json.dumps(result, ensure_ascii=False).encode("utf-8"),
                                  "application/json; charset=utf-8")
            elif route.startswith("/artwork/") and route[9:] in files:
                path = files[route[9:]]
                try:
                    with path.open("rb") as image:
                        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
                        self.send_headers(mime, path.stat().st_size)
                        shutil.copyfileobj(image, self.wfile)
                except (BrokenPipeError, ConnectionResetError):
                    pass
                except FileNotFoundError:
                    self.send_error(404)
            else:
                self.send_error(404)

        def log_message(self, *_):
            pass

    return Handler

def main():
    dataset = Path(__file__).resolve().parent.parent / "Cleveland_Art_Dataset"
    try:
        catalog, files = load_catalog(dataset)
    except (OSError, ValueError) as error:
        raise SystemExit(f"Encounter could not load {dataset}: {error}")
    visual = VisualSearch(catalog, files, Path(__file__).with_name("encounter-image-index.json"))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(catalog, files, visual)) as server:
        address = f"http://127.0.0.1:{server.server_port}/"
        print(f"Encounter loaded {len(catalog)} works. Open {address}", flush=True)
        if os.environ.get("ENCOUNTER_NO_BROWSER") != "1":
            threading.Thread(target=webbrowser.open, args=(address,), daemon=True).start()
        threading.Thread(target=visual.prepare, daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__ == "__main__":
    main()

