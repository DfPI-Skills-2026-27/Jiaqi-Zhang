from pathlib import Path


def insert_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Cannot find the expected line: " + old[:70])
    return text.replace(old, new, 1)


focus_code = '''
def find_focus(visual, path, query):
    if not query or not visual.ready:
        return None

    from PIL import Image

    with Image.open(path) as source:
        image = source.convert("RGB")

    w, h = image.size
    regions, centers = [], []
    for size in (.40, .60):
        for y in (.22, .50, .78):
            for x in (.22, .50, .78):
                left = min(1 - size, max(0, x - size/2))
                top = min(1 - size, max(0, y - size/2))
                regions.append(image.crop((
                    round(left*w), round(top*h),
                    round((left+size)*w), round((top+size)*h)
                )).resize((224, 224)))
                centers.append((left+size/2, 1-(top+size/2)))

    torch = visual.torch
    with visual.lock, torch.inference_mode():
        candidates = visual.processor(images=regions, return_tensors="pt")
        features = visual.model.get_image_features(**candidates)
        features = getattr(features, "pooler_output", features)
        prompt = visual.processor(
            text=["a part of a painting showing " + query],
            truncation=True, return_tensors="pt"
        )
        target = visual.model.get_text_features(**prompt)
        target = getattr(target, "pooler_output", target)
        features = torch.nn.functional.normalize(features, dim=-1)
        target = torch.nn.functional.normalize(target, dim=-1)
        best = (features @ target.T).argmax().item()
    return centers[best]

'''

paths = [Path(name) for name in (
    "encounter_activate.py", "encounter_bridge.py", "encounter_detail.py"
)]
web, bridge, detail = [p.read_text(encoding="utf-8-sig") for p in paths]

web = insert_once(web, "import json", "import json\nimport os")
web = insert_once(web, "original_handler = site.handler_for",
                  focus_code + "\noriginal_handler = site.handler_for")
web = insert_once(
    web, "JSON.stringify({id: selected.keys().next().value})",
    "JSON.stringify({id: selected.keys().next().value, query: search.value.trim()})"
)
web = insert_once(
    web, 'filename = files[json.loads(self.rfile.read(length))["id"]].name',
    'request = json.loads(self.rfile.read(length))\n'
    '                path = files[request["id"]]\n'
    '                filename = path.name\n'
    '                focus = find_focus(visual, path, str(request.get("query", ""))[:120])'
)
web = insert_once(
    web, "capture_output=True, text=True",
    'env={**os.environ, "ENCOUNTER_FOCUS": json.dumps(focus)},\n'
    "                    capture_output=True, text=True"
)

bridge = insert_once(bridge, "import json", "import json\nimport os")
bridge = insert_once(
    bridge, '{"filename": path.name, "time": time.time()}',
    '{"filename": path.name, "time": time.time(),\n'
    '                        "focus": json.loads(os.environ.get("ENCOUNTER_FOCUS", "null"))}'
)
bridge = insert_once(
    bridge, 'scene = generate(artwork(data["filename"]))',
    'bpy.app.driver_namespace["encounter_focus"] = data.get("focus")\n'
    '                try:\n'
    '                    scene = generate(artwork(data["filename"]))\n'
    '                finally:\n'
    '                    bpy.app.driver_namespace.pop("encounter_focus", None)'
)

detail = insert_once(
    detail, "        cx, cy = chosen[0]",
    '        focus = bpy.app.driver_namespace.get("encounter_focus")\n'
    '        if focus:\n'
    '            cx, cy = round(focus[0]*(sw-1)), round(focus[1]*(sh-1))\n'
    '            chosen = sorted(chosen, key=lambda p: (p[0]-cx)**2 + (p[1]-cy)**2)\n'
    '        else:\n'
    '            cx, cy = chosen[0]'
)

updated = [web, bridge, detail]
for path, code in zip(paths, updated):
    compile(code, str(path), "exec")
for path, code in zip(paths, updated):
    backup = path.with_suffix(".before-focus.py")
    if not backup.exists():
        backup.write_bytes(path.read_bytes())
    path.write_text(code, encoding="utf-8")
print("Auto focus installed")
