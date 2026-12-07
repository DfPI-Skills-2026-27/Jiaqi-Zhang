import bpy
from mathutils import Vector
from random import Random


def add_detail(scene, path):
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        w, h = image.size
        sw = max(4, round(72 * w / max(w, h)))
        sh = max(4, round(72 * h / max(w, h)))
        image.scale(sw, sh)
        pixels = image.pixels[:]
    finally:
        bpy.data.images.remove(image)

    def rgb(x, y):
        x = min(sw - 1, max(0, x))
        y = min(sh - 1, max(0, y))
        i = 4 * (y * sw + x)
        return pixels[i:i + 3]

    def lum(x, y):
        r, g, b = rgb(x, y)
        return .2126*r + .7152*g + .0722*b

    def pigment(name, color, strength):
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = (*color, 1)
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        glow = nodes.new("ShaderNodeEmission")
        glow.inputs["Color"].default_value = (*color, 1)
        glow.inputs["Strength"].default_value = strength
        mat.node_tree.links.new(
            glow.outputs[0], nodes["Material Output"].inputs["Surface"]
        )
        return mat

    def link(name, data, material):
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        data.materials.append(material)
        return obj

    candidates = []
    for y in range(2, sh - 2):
        for x in range(2, sw - 2):
            dx = lum(x+1, y) - lum(x-1, y)
            dy = lum(x, y+1) - lum(x, y-1)
            edge = (dx*dx + dy*dy)**.5
            candidates.append((edge, x, y, dx, dy))

    chosen = []
    for edge, x, y, dx, dy in sorted(candidates, reverse=True):
        if edge < .025 or len(chosen) >= 24:
            break
        if all((x-a)**2 + (y-b)**2 >= 30 for a, b in chosen):
            chosen.append((x, y))

    # Localized release
    gap = 6.8 / max(sw, sh)
    if chosen:
        cx, cy = chosen[0]
        anchor = Vector(((cx-(sw-1)/2)*gap, 0, (cy-(sh-1)/2)*gap))
        chosen = [(x,y) for x,y in chosen if ((x-cx)*gap)**2 + ((y-cy)*gap)**2 < 1.6**2][:5]
        keys = next(obj for obj in scene.objects if obj.type == 'MESH' and obj.data.shape_keys and obj.data.shape_keys.key_blocks.get('Edge release')).data.shape_keys.key_blocks
        basis, release = keys[0].data, keys[1].data
        for i in range(0, len(basis), 4):
            center = (basis[i].co + basis[i+2].co) * .5
            weight = max(0.0, min(1.0, (1.6-(center-anchor).length)/.8))
            weight = weight*weight*(3-2*weight)
            for j in range(i, i+4):
                release[j].co = basis[j].co.lerp(release[j].co, weight)
    rng = Random(541)
    for n, (x, y) in enumerate(chosen):
        dx = lum(x+1, y) - lum(x-1, y)
        dy = lum(x, y+1) - lum(x, y-1)
        tangent = Vector((-dy, 0, dx)).normalized()
        if tangent.z < 0:
            tangent.negate()
        origin = Vector(((x-(sw-1)/2)*gap, -.15, (y-(sh-1)/2)*gap))
        color = tuple(min(1, .11 + c*1.12) for c in rgb(x, y))
        ink = pigment("Pigment stroke", color, 1.25)
        spark = pigment("Pigment spark", color, 3.2)

        curve = bpy.data.curves.new("Edge stroke", "CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = .009 + .005 * (n % 3)
        curve.bevel_resolution = 2
        spline = curve.splines.new("POLY")
        spline.points.add(20)
        for j, point in enumerate(spline.points):
            t = j / 20
            pos = origin + tangent * (t * (.65 + .6*rng.random() if j == 0 else t * 1.18))
            pos += Vector((origin.x*.21*t*t, -1.5*t*t, .56*t*t))
            point.co = (*pos, 1)
            point.radius = .18 + .82 * (1 - t)
        link("Stroke from painted edge", curve, ink)
        delay = n % 10
        for frame, value in [(1,0), (28+delay,0), (71+delay,1), (103,1), (132,0), (150,0)]:
            curve.bevel_factor_end = value
            curve.keyframe_insert(data_path="bevel_factor_end", frame=frame)

        tip = Vector(spline.points[-1].co[:3])
        for k in range(4):
            r = .017 + .007 * (k % 3)
            mesh = bpy.data.meshes.new("Spark chip")
            mesh.from_pydata(
                [(r,0,0), (0,r,0), (0,0,r), (-r,-r,-r)],
                [], [(0,1,2), (0,3,1), (0,2,3), (1,3,2)]
            )
            chip = link("Spark from stroke tip", mesh, spark)
            drift = tangent * rng.uniform(.17,.58) + Vector((
                rng.uniform(-.25,.25), rng.uniform(-.8,-.15), rng.uniform(.04,.48)
            ))
            for frame, position, scale in [
                (1,tip,0), (66+delay,tip,0), (79+delay,tip+drift*.3,1),
                (103+delay,tip+drift,0), (150,tip,0)
            ]:
                chip.location = position
                chip.scale = (scale,) * 3
                chip.keyframe_insert(data_path="location", frame=frame)
                chip.keyframe_insert(data_path="scale", frame=frame)

    scene.frame_set(1)
    return scene


def install():
    timer = bpy.app.driver_namespace.get("encounter_timer")
    if not timer:
        raise RuntimeError("Start encounter_bridge.py inside Blender first.")
    scope = timer.__globals__
    original = scope.setdefault("encounter_base_generate", scope["generate"])

    def generate_with_detail(path):
        return add_detail(original(path), path)

    scope["generate"] = generate_with_detail
    print("Encounter detail ready.")


install()
