import bpy
from math import sin
from mathutils import Vector

timer = bpy.app.driver_namespace["encounter_timer"]
scope = timer.__globals__
base = scope.get("encounter_color_base", scope["generate"])
if base.__name__ != "whole_painting":
    raise RuntimeError("Load encounter_whole.py first.")
scope["encounter_color_base"] = base


def color_current(path):
    scene = base(path)
    obj = next(o for o in scene.objects if o.name.startswith("Painted fragments"))
    mesh = obj.data
    basis = mesh.shape_keys.key_blocks[0].data
    centers = [(basis[i].co + basis[i+2].co) * .5
               for i in range(0, len(basis), 4)]
    left, right = min(p.x for p in centers), max(p.x for p in centers)
    bottom, top = min(p.z for p in centers), max(p.z for p in centers)
    width, height = right-left, top-bottom
    u, v = bpy.app.driver_namespace.get("encounter_focus") or (.57,.58)
    cx, cz = left + u*width, bottom + v*height

    mask = mesh.attributes.new("Encounter color zone", "FLOAT", "POINT")
    weights = []
    offsets = [[], []]
    for index, p in enumerate(centers):
        dx = (p.x-cx) / max(.15, width*.25)
        dz = (p.z-cz) / max(.15, height*.25)
        w = max(0, 1-(dx*dx+dz*dz)**.5)
        w = w*w*(3-2*w)
        weights.extend([w]*4)
        flow = sin(p.z*2.6 + p.x*.9)
        for j in range(index*4, index*4+4):
            corner = basis[j].co
            offsets[0].extend(corner + Vector((.92*w, -.75*w, (.34+.24*flow)*w)))
            offsets[1].extend(corner + Vector((-.76*w, -.54*w, (-.12+.36*flow)*w)))

    mask.data.foreach_set("value", weights)
    for name, coords, frames in [
        ("Local outward current", offsets[0],
         [(108,0),(145,1),(178,0),(213,.7),(244,0)]),
        ("Local returning current", offsets[1],
         [(145,0),(178,1),(213,0),(244,.65),(277,0)]),
    ]:
        key = obj.shape_key_add(name=name, from_mix=False)
        key.data.foreach_set("co", coords)
        for frame, value in frames:
            key.value = value
            key.keyframe_insert(data_path="value", frame=frame)

    tree = mesh.materials[0].node_tree
    nodes, links = tree.nodes, tree.links
    emission = next(node for node in nodes if node.type == "EMISSION")
    color_input = emission.inputs["Color"]
    original = color_input.links[0].from_socket
    zone = nodes.new("ShaderNodeAttribute")
    zone.attribute_name = mask.name
    pulse = nodes.new("ShaderNodeMath")
    pulse.operation = "MULTIPLY"
    links.new(zone.outputs["Fac"], pulse.inputs[0])
    tint = nodes.new("ShaderNodeHueSaturation")
    tint.inputs["Saturation"].default_value = 1.65
    tint.inputs["Value"].default_value = 1.20
    links.new(original, tint.inputs["Color"])
    links.new(pulse.outputs[0], tint.inputs["Fac"])
    links.new(tint.outputs[0], color_input)
    for frame, strength, hue in [
        (1,0,.50),(112,0,.50),(145,.85,.60),(178,.9,.44),
        (213,.8,.55),(244,.55,.39),(277,0,.50),(360,0,.50)
    ]:
        pulse.inputs[1].default_value = strength
        pulse.inputs[1].keyframe_insert(data_path="default_value", frame=frame)
        tint.inputs["Hue"].default_value = hue
        tint.inputs["Hue"].keyframe_insert(data_path="default_value", frame=frame)

    scene.frame_set(1)
    return scene


scope["generate"] = color_current
print("Local color motion ready.")
