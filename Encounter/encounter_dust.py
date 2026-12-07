import bpy
from math import sin, cos, tau
from pathlib import Path
from random import Random

folder = Path(r"E:\Encounter")
backup = folder / "encounter_bridge.py.bak"
path = backup if backup.is_file() else folder / "encounter_bridge.py"
source = path.read_text(encoding="utf-8-sig").replace("* 110)", "* 170)")
module = {"__name__": "encounter_dust_base", "__file__": str(path)}
exec(compile(source, str(path), "exec"), module)
generate_base = module["generate"]


def dust(path):
    scene = generate_base(path)
    obj = next(o for o in scene.objects if o.type == "MESH" and o.data.shape_keys)
    basis, drift = obj.data.shape_keys.key_blocks[:2]
    rng = Random(42)
    coords = []

    for i in range(0, len(basis.data), 4):
        center = (basis.data[i].co + basis.data[i+2].co) * .5
        x, z = center.x, center.z

        # Nearby pigments have similar chances of lifting.
        patch = .5 + .5 * sin(x*1.8 + z*2.4 + .8*cos(z*2.1))
        lifts = rng.random() < .06 + .13*patch
        angle = rng.uniform(0, tau)
        reach = rng.uniform(.05, .32) if lifts else 0
        dx = cos(angle)*reach
        dz = sin(angle)*reach + .04*lifts
        dy = -rng.uniform(.04, .26) if lifts else 0
        size = rng.uniform(.38, .76) if lifts else 1

        for j in range(i, i+4):
            c = (basis.data[j].co - center) * size
            coords.extend((x+c.x+dx, c.y+dy, z+c.z+dz))

    drift.data.foreach_set("co", coords)
    for index, peak in enumerate((68, 101)):
        breeze = obj.shape_key_add(name='Soft drift' + str(index+1), from_mix=False)
        breeze_coords = []
        for i in range(0, len(basis.data), 4):
            x, y, z = basis.data[i].co
            lifted = coords[i*3+1] < y-.001
            chance = rng.uniform(.25, 1) if lifted else 0
            dx = .085*chance*sin(2.7*x+1.4*z+index*2.3)
            dz = .060*chance*cos(1.2*x-2.4*z+index*2.6)
            for j in range(i, i+4):
                a, b, c = basis.data[j].co
                breeze_coords.extend((a+dx,b,c+dz))
        breeze.data.foreach_set('co', breeze_coords)
        for frame, value in [(peak-28,0),(peak,1),(peak+33,0)]:
            breeze.value = value
            breeze.keyframe_insert(data_path='value', frame=frame)

    camera = scene.camera
    camera.animation_data_clear()
    camera.data.animation_data_clear()
    camera.location = (0, -15, 0)
    camera.rotation_euler = (-camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.ortho_scale = 8.5
    scene.frame_set(1)
    return scene


timer = bpy.app.driver_namespace["encounter_timer"]
timer.__globals__["generate"] = dust
print("Fine pigment dust ready.")