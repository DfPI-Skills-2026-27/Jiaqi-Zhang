import bpy
from math import sin
from pathlib import Path
from random import Random

folder = Path(r"E:\Encounter")
backup = folder / "encounter_bridge.py.bak"
path = backup if backup.is_file() else folder / "encounter_bridge.py"
source = path.read_text(encoding="utf-8-sig")
source = source.replace("* 110)", "* 156)")
module = {"__name__": "encounter_weave_base", "__file__": str(path)}
exec(compile(source, str(path), "exec"), module)
base = module["generate"]


def weave(path):
    scene = base(path)
    obj = next(o for o in scene.objects if o.type == "MESH" and o.data.shape_keys)
    mesh = obj.data
    basis, release = mesh.shape_keys.key_blocks[:2]
    band_mask = mesh.attributes.new("Weave motion band", "FLOAT", "POINT")
    rng = Random(32)
    vertices, weights = [], []

    for i in range(0, len(basis.data), 4):
        center = (basis.data[i].co + basis.data[i+2].co) * .5
        x, z = center.x, center.z
        band = max(0, sin(z * 3.1 + .22 * sin(x * 1.3)))
        strength = band * band
        jitter = rng.uniform(-1, 1)
        dx = strength * (.23 * sin(z * 2.2) + .17 * jitter)
        dy = -strength * (.16 + .55 * rng.random())
        dz = strength * (.08 * sin(x * 1.7) + .12 * jitter)
        size = 1 - .55 * strength
        weights.extend([strength] * 4)

        for j in range(i, i+4):
            corner = (basis.data[j].co - center) * size
            vertices.extend((x+corner.x+dx, corner.y+dy, z+corner.z+dz))

    release.data.foreach_set("co", vertices)
    band_mask.data.foreach_set("value", weights)

    tree = mesh.materials[0].node_tree
    nodes, links = tree.nodes, tree.links
    color = next(n for n in nodes if n.type == "EMISSION").inputs["Color"]
    original = color.links[0].from_socket
    mask = nodes.new("ShaderNodeAttribute")
    mask.attribute_name = band_mask.name
    blend = nodes.new("ShaderNodeMath")
    blend.operation = "MULTIPLY"
    links.new(mask.outputs["Fac"], blend.inputs[0])
    tint = nodes.new("ShaderNodeHueSaturation")
    tint.inputs["Saturation"].default_value = 1.30
    tint.inputs["Value"].default_value = 1.12
    links.new(original, tint.inputs["Color"])
    links.new(blend.outputs[0], tint.inputs["Fac"])
    links.new(tint.outputs[0], color)

    for frame, amount, hue in [(1,0,.50),(54,.35,.53),(82,.7,.56),
                                (110,.45,.47),(150,0,.50)]:
        for socket, value in [(blend.inputs[1], amount), (tint.inputs["Hue"], hue)]:
            socket.default_value = value
            socket.keyframe_insert(data_path="default_value", frame=frame)

    camera = scene.camera
    camera.animation_data_clear()
    camera.data.animation_data_clear()
    camera.location = (0,-15,0)
    camera.rotation_euler = (-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.ortho_scale = 8.7
    scene.frame_set(1)
    return scene


timer = bpy.app.driver_namespace["encounter_timer"]
timer.__globals__["generate"] = weave
print("Fine weave ready.")
