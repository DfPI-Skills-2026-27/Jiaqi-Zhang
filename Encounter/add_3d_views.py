from pathlib import Path


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError("Expected line not found: " + old[:75])
    return text.replace(old, new, 1)


web_file = Path("encounter_activate.py")
bridge_file = Path("encounter_bridge.py")
angles_file = Path("encounter_angles.py")
web = web_file.read_text(encoding="utf-8-sig")
bridge = bridge_file.read_text(encoding="utf-8-sig")
angles = angles_file.read_text(encoding="utf-8-sig")
assert "\nfolder = Path(" in angles and "def build_angles(" in angles
assert "Encounter multi-view installed" not in web

web = replace_once(web, "import json\n", "import json\nimport os as encounter_os\n")
web = replace_once(web, "compose.after(activate, blenderStatus);", """
const view3D = document.createElement('button');
view3D.id = 'view-in-3d';
view3D.type = 'button';
view3D.textContent = 'View in 3D';
view3D.style.cssText = 'margin-left:8px;padding:9px 13px;background:#101412;color:inherit;border:1px solid #c7bba67a;cursor:pointer';
compose.after(activate, view3D, blenderStatus);
view3D.onclick = () => sendEncounter(true);
activate.onclick = () => sendEncounter(false);
""")
web = replace_once(web, "activate.onclick = async () => {",
                   "async function sendEncounter(multiple) {")
web = replace_once(web, "if (selected.size !== 1) {",
                   "if (multiple ? ![2,3].includes(selected.size) : selected.size !== 1) {")
web = replace_once(web, "'Select one artwork first.'",
                   "multiple ? 'Select two or three artworks first.' : 'Select one artwork first.'")
web = replace_once(web, "activate.disabled = true;", "activate.disabled = view3D.disabled = true;")
web = replace_once(web, "activate.disabled = false;", "activate.disabled = view3D.disabled = false;")
web = replace_once(
    web, "id: selected.keys().next().value",
    "id: selected.keys().next().value, views: multiple ? Array.from(selected.keys()) : []"
)
if "request = json.loads(self.rfile.read(length))" in web:
    needle = '                filename = path.name'
    web = replace_once(web, needle, needle + '\n                view_ids = request.get("views", [])')
else:
    needle = '                filename = files[json.loads(self.rfile.read(length))["id"]].name'
    web = replace_once(web, needle,
        '                request = json.loads(self.rfile.read(length))\n'
        '                filename = files[request["id"]].name\n'
        '                view_ids = request.get("views", [])')
web = replace_once(web, "                messages = [",
    '                if view_ids and (not isinstance(view_ids, list) or len(view_ids) not in (2, 3) or len(set(view_ids)) != len(view_ids)):\n'
    '                    raise ValueError("Select two or three different artworks.")\n'
    '                view_names = [files[key].name for key in view_ids]\n'
    '                messages = [')
if '"ENCOUNTER_FOCUS": json.dumps(focus)' in web:
    web = replace_once(web, '"ENCOUNTER_FOCUS": json.dumps(focus)',
        '"ENCOUNTER_FOCUS": json.dumps(focus), "ENCOUNTER_VIEWS": json.dumps(view_names)')
else:
    web = replace_once(web, "                    capture_output=True",
        '                    env={**encounter_os.environ, "ENCOUNTER_VIEWS": json.dumps(view_names)},\n'
        '                    capture_output=True')
web += "\n# Encounter multi-view installed\n"

if "import os\n" not in bridge:
    bridge = replace_once(bridge, "import json\n", "import json\nimport os\n")
bridge = replace_once(bridge, '"time": time.time()',
    '"time": time.time(), "views": json.loads(os.environ.get("ENCOUNTER_VIEWS", "[]"))')
pos = bridge.index("\ndef start_blender():")
bridge = bridge[:pos] + '''
def generate_views(names):
    script = ROOT / "encounter_angles.py"
    source = script.read_text(encoding="utf-8-sig").split("\\\\nfolder = Path(", 1)[0]
    scope = {"__name__": "encounter_manual_views", "__file__": str(script)}
    exec(compile(source, str(script), "exec"), scope)
    scene = scope["build_angles"]([artwork(name) for name in names])
    scene.camera.parent.animation_data_clear()
    scene.camera.parent.rotation_euler.z = 0
    return scene

'''.replace('\\\\nfolder', '\\nfolder') + bridge[pos:]
bridge = replace_once(bridge, 'scene = generate(artwork(data["filename"]))',
    'scene = generate_views(data["views"]) if data.get("views") else generate(artwork(data["filename"]))')
bridge = replace_once(bridge, '                            space.shading.color_type = "VERTEX"',
    '                            space.shading.color_type = "VERTEX"\n'
    '                            if data.get("views"):\n'
    '                                view = space.region_3d\n'
    '                                view.view_perspective = "ORTHO"\n'
    '                                view.view_location = (0, 0, 0)\n'
    '                                view.view_rotation = scene.camera.rotation_euler.to_quaternion()\n'
    '                                view.view_distance = 11\n'
    '                                space.shading.type = "MATERIAL"')

for path, text in [(web_file, web), (bridge_file, bridge)]:
    compile(text, str(path), "exec")
for path, text in [(web_file, web), (bridge_file, bridge)]:
    backup = path.with_suffix(".before-3d.py")
    if not backup.exists():
        backup.write_bytes(path.read_bytes())
    path.write_text(text, encoding="utf-8")
print("View in 3D installed.")
