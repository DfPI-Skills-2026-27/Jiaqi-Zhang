"""Encounter MCP tool and Blender receiver. Uses the adjacent local image collection."""
import json
import os
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IMAGES = ROOT.parent / "Cleveland_Art_Dataset" / "images"
QUEUE = ROOT / ".encounter-bridge"
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif", ".bmp"}


def send_json(path, data):
    scratch = path.with_name(path.name + ".tmp")
    scratch.write_text(json.dumps(data), encoding="utf-8")
    scratch.replace(path)


def read_status(key):
    if len(key) != 32 or any(c not in "0123456789abcdef" for c in key):
        return {"error": "Invalid Blender job."}
    path = QUEUE / (key + ".done")
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def artwork(name):
    if not isinstance(name, str) or "/" in name or "\\" in name or ":" in name:
        raise ValueError("Invalid artwork filename.")
    path = IMAGES / name
    if path.suffix.lower() not in EXTENSIONS or not path.is_file():
        raise ValueError("The artwork is missing from the local collection.")
    return path


def submit(name):
    path = artwork(name)
    key = uuid.uuid4().hex
    QUEUE.mkdir(exist_ok=True)
    send_json(QUEUE / (key + ".job"), {"filename": path.name, "time": time.time(), "views": json.loads(os.environ.get("ENCOUNTER_VIEWS", "[]"))})
    return {"id": key}


def mcp():
    tool = {"name": "generate_artwork", "description": "Build an animated Blender scene from a local catalogue image.",
            "inputSchema": {"type": "object", "properties": {"filename": {"type": "string"}},
                            "required": ["filename"]}}
    for line in sys.stdin:
        msg = json.loads(line)
        if "id" not in msg:
            continue
        response = {"jsonrpc": "2.0", "id": msg["id"]}
        try:
            method = msg["method"]
            if method == "initialize":
                result = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                          "serverInfo": {"name": "Encounter Blender", "version": "1"}}
            elif method == "tools/list":
                result = {"tools": [tool]}
            elif method == "tools/call" and msg["params"]["name"] == tool["name"]:
                job = submit(msg["params"]["arguments"]["filename"])
                result = {"content": [{"type": "text", "text": json.dumps(job)}]}
            else:
                raise ValueError("Unknown MCP method or tool.")
            response["result"] = result
        except (KeyError, ValueError, OSError) as error:
            response["error"] = {"code": -32602, "message": str(error)}
        print(json.dumps(response), flush=True)


def generate(path):
    import bpy
    import random
    from math import ceil
    from mathutils import Vector

    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        w, h = image.size
        if min(w, h) < 1:
            raise ValueError("Blender could not decode this image.")
        sw, sh = max(4, round(w / max(w, h) * 110)), max(4, round(h / max(w, h) * 110))
        image.scale(sw, sh)
        pixels = image.pixels[:]
    finally:
        bpy.data.images.remove(image)

    def luma(x, y):
        i = 4 * (max(0, min(sh - 1, y)) * sw + max(0, min(sw - 1, x)))
        return .2126*pixels[i] + .7152*pixels[i+1] + .0722*pixels[i+2]

    rng = random.Random(29)
    gap = 6.8 / max(sw, sh)
    verts, displaced, faces, colors = [], [], [], []
    for y in range(sh):
        for x in range(sw):
            i = 4 * (y * sw + x)
            color = tuple(pixels[i:i+4])
            if color[3] < .15:
                continue
            dx, dy = luma(x+1,y)-luma(x-1,y), luma(x,y+1)-luma(x,y-1)
            edge = min(1, (dx*dx+dy*dy)**.5 * 2.8)
            direction = Vector((-dy, 0, dx))
            if direction.length < .001:
                direction = Vector((1, 0, 0))
            direction.normalize()
            center = Vector(((x-(sw-1)/2)*gap, 0, (y-(sh-1)/2)*gap))
            outward = Vector((center.x, 0, center.z)) * (.038 + .18*edge)
            delta = outward + direction * (edge * rng.uniform(-1.18,1.18))
            delta = delta * (1.25 + .85*edge) + Vector((-.32*center.z, 0, .28*center.x)) * (.25 + edge)
            delta.y = -(.25 + 3.8*edge) * rng.uniform(.22,1)
            width = gap * (.89 + .08*edge)
            n = len(verts)
            for u, v in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]:
                point = center + Vector((width*u,0,width*v))
                verts.append(tuple(point))
                size = .34 if edge > .46 else (1.38 if x % 5 == 0 and y % 4 == 0 else .76)
                fragment = Vector((width*u*size*(1.7 if edge > .46 else 1), 0, width*v*size))
                displaced.append(tuple(center + delta + fragment))
            faces.append((n,n+1,n+2,n+3))
            colors.extend([(*color[:3], 1.0)]*4)

    scene = bpy.data.scenes.new("Encounter | " + path.stem)
    scene["Source artwork"] = path.name
    scene.render.resolution_x = max(560, round(1100 * sw/max(sw,sh)))
    scene.render.resolution_y = max(560, round(1100 * sh/max(sw,sh)))
    scene.render.fps = 30
    scene.frame_end = 150
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("Encounter gallery")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (.008,.010,.009,1)

    mesh = bpy.data.meshes.new("Painted fragments")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    pigment = mesh.color_attributes.new(name="Pigment", type="FLOAT_COLOR", domain="POINT")
    pigment.data.foreach_set("color", [channel for color in colors for channel in color])
    obj = bpy.data.objects.new("Painted fragments", mesh)
    scene.collection.objects.link(obj)
    mat = bpy.data.materials.new("Original pigments")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    pigment_node = nodes.new("ShaderNodeVertexColor")
    pigment_node.layer_name = pigment.name
    emission = nodes.new("ShaderNodeEmission")
    links.new(pigment_node.outputs["Color"], emission.inputs["Color"])
    links.new(emission.outputs[0], nodes.get("Material Output").inputs["Surface"])
    mesh.materials.append(mat)

    obj.shape_key_add(name="Original composition")
    scatter = obj.shape_key_add(name="Edge release")
    scatter.data.foreach_set("co", [coordinate for point in displaced for coordinate in point])
    for frame, value in [(1,0), (24,0), (82,1), (108,.72), (150,0)]:
        scatter.value = value
        scatter.keyframe_insert(data_path="value", frame=frame)
    camera = bpy.data.objects.new("Encounter camera", bpy.data.cameras.new("Encounter lens"))
    scene.collection.objects.link(camera)
    camera.location = (0,-15,0)
    camera.rotation_euler = (-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 10.3
    camera.data.keyframe_insert(data_path='ortho_scale', frame=1)
    camera.data.keyframe_insert(data_path='ortho_scale', frame=150)
    camera.data.ortho_scale = 13.5
    camera.data.keyframe_insert(data_path='ortho_scale', frame=82)
    scene.camera = camera

    for frame, position in [(1,(0,-15,0)),(24,(0,-15,0)),(82,(5,-15,2)),
                            (108,(3,-15,1)),(150,(0,-15,0))]:
        camera.location = position
        camera.rotation_euler = (-camera.location).to_track_quat("-Z","Y").to_euler()
        camera.keyframe_insert(data_path="location", frame=frame)
        camera.keyframe_insert(data_path="rotation_euler", frame=frame)
    scene.frame_set(1)
    return scene


def generate_views(names):
    script = ROOT / "encounter_angles.py"
    source = script.read_text(encoding="utf-8-sig").split("\nfolder = Path(", 1)[0]
    scope = {"__name__": "encounter_manual_views", "__file__": str(script)}
    exec(compile(source, str(script), "exec"), scope)
    scene = scope["build_angles"]([artwork(name) for name in names])
    scene.camera.parent.animation_data_clear()
    scene.camera.parent.rotation_euler.z = 0
    return scene



def auto_touch(window, scene):
    import bpy, runpy
    if window.scene != scene:
        return None
    if not hasattr(bpy.types, 'ENCOUNTER_OT_touch'):
        runpy.run_path(str(ROOT / 'encounter_touch.py'))
    area = max((a for a in window.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width*a.height, default=None)
    if area is None:
        return None
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.encounter.touch_particles('INVOKE_DEFAULT')
    return None

def start_blender():
    import bpy
    QUEUE.mkdir(exist_ok=True)
    old = bpy.app.driver_namespace.get("encounter_timer")
    if old and bpy.app.timers.is_registered(old):
        bpy.app.timers.unregister(old)

    def tick():
        for job in sorted(QUEUE.glob("*.job"), key=lambda p: p.stat().st_mtime):
            try:
                data = json.loads(job.read_text(encoding="utf-8"))
                if time.time() - data["time"] > 50:
                    raise ValueError("This request expired. Send the artwork again.")
                scene = generate_views(data["views"]) if data.get("views") else generate(artwork(data["filename"]))
                window = next(iter(bpy.context.window_manager.windows), None)
                if window:
                    window.scene = scene
                    for area in window.screen.areas:
                        if area.type == "VIEW_3D":
                            space = area.spaces.active
                            space.region_3d.view_perspective = "CAMERA"
                            space.overlay.show_overlays = False
                            space.shading.type = "MATERIAL"
                            space.shading.color_type = "VERTEX"
                            if data.get("views"):
                                view = space.region_3d
                                view.view_perspective = "ORTHO"
                                view.view_location = (0, 0, 0)
                                view.view_rotation = scene.camera.rotation_euler.to_quaternion()
                                view.view_distance = 11
                                space.shading.type = "MATERIAL"
                if not data.get('views') and window:
                    bpy.app.timers.register(lambda: auto_touch(window, scene), first_interval=.4)
                outcome = {"scene": scene.name}
            except Exception as error:
                outcome = {"error": str(error)}
            send_json(job.with_suffix(".done"), outcome)
            job.unlink(missing_ok=True)
            break
        return 1.0

    bpy.app.driver_namespace["encounter_timer"] = tick
    bpy.app.timers.register(tick, first_interval=.5, persistent=True)
    print("Encounter Blender bridge ready.")


if __name__ == "__main__":
    if "--mcp" in sys.argv:
        mcp()
    else:
        start_blender()

