import bpy
from math import sin, cos, tau

timer = bpy.app.driver_namespace.get("encounter_timer")
if timer is None:
    raise RuntimeError("Run encounter_bridge.py in Blender first.")

scope = timer.__globals__
source = scope.get("encounter_breathe_generate", scope["generate"])
if source.__name__ != "breathe":
    raise RuntimeError("Run encounter_breathe.py in Blender first.")
scope["encounter_breathe_generate"] = source


def whole_painting(path):
    scene = source(path)
    plate = next(obj for obj in scene.objects if obj.name.startswith("Intact painting"))
    mesh = next(obj for obj in scene.objects if obj.name.startswith("Painted fragments"))
    for obj in scene.objects:
        if obj.name.startswith("Floating pigments"):
            obj.hide_viewport = obj.hide_render = True

    scene.render.fps = 30
    scene.frame_end = 360
    keys = mesh.data.shape_keys
    keys.animation_data_clear()
    basis = keys.key_blocks[0]
    for key in keys.key_blocks:
        key.value = 0

    specs = [
        ("Ripple", 82),
        ("Break into pigments", 145),
        ("Fold across the painting", 211),
        ("Settle", 275),
    ]
    states = [(mesh.shape_key_add(name=name), frame) for name, frame in specs]
    positions = [[] for _ in states]

    for i in range(0, len(basis.data), 4):
        center = (basis.data[i].co + basis.data[i+2].co) * .5
        x, z = center.x, center.z
        phase = x*.92 + z*.72
        wave = sin(phase)
        band = sin(z*2.4 + x*.43)
        offsets = [
            (.11*wave, -.18*(1+wave), .10*sin(phase*1.4)),
            (.38 + .30*band, -.34-.42*(1+wave), .19*wave + .13*band),
            (-.31 + .25*band, -.22-.30*(1+cos(phase)), .23*sin(z*1.7+x*.25)),
            (.09*wave, -.13*(1+band), .12*band),
        ]
        for j in range(i, i+4):
            corner = basis.data[j].co
            for index, ((dx, dy, dz), scale) in enumerate(zip(
                offsets, (.84, .43 + .29*abs(band), .52+.22*abs(wave), .85)
            )):
                local = (corner-center)*scale
                positions[index].extend((x+local.x+dx, local.y+dy, z+local.z+dz))

    for index, (key, peak) in enumerate(states):
        key.data.foreach_set("co", positions[index])
        before = 38 if index == 0 else states[index-1][1]
        after = 320 if index == len(states)-1 else states[index+1][1]
        for frame, value in [(before,0), (peak,1), (after,0)]:
            key.value = value
            key.keyframe_insert(data_path="value", frame=frame)

    for obj, values in [
        (mesh, [(1,True),(39,False),(321,True)]),
        (plate, [(1,False),(68,True),(294,False)]),
    ]:
        for frame, hidden in values:
            obj.hide_viewport = obj.hide_render = hidden
            obj.keyframe_insert(data_path="hide_viewport", frame=frame)
            obj.keyframe_insert(data_path="hide_render", frame=frame)

    for frame, label in [
        (1,"Original"), (82,"Ripple"), (145,"Drift"),
        (211,"Fold back"), (320,"Original returns"),
    ]:
        scene.timeline_markers.new(label, frame=frame)
    scene.frame_set(1)
    return scene


scope["generate"] = whole_painting
print("Whole painting animation ready.")
