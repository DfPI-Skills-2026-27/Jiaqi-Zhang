import bpy
from math import cos, sin, tau
from random import Random
from mathutils import Vector

scope = bpy.app.driver_namespace["encounter_timer"].__globals__
base = scope.setdefault("encounter_plain_generate", scope.get("encounter_base_generate", scope["generate"]))


def breathe(path):
    scene = base(path)
    image = bpy.data.images.load(str(path), check_existing=True)
    w, h = image.size
    half_x, half_z = 3.4 * w / max(w, h), 3.4 * h / max(w, h)

    def surface(name, vertices, faces, uvs):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices, [], faces)
        uv = mesh.uv_layers.new()
        for loop in mesh.loops:
            uv.data[loop.index].uv = uvs[loop.vertex_index]
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        mesh.materials.append(mat)
        return obj

    mat = bpy.data.materials.new("Original painting pigments")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    glow = nodes.new("ShaderNodeEmission")
    mat.node_tree.links.new(tex.outputs["Color"], glow.inputs["Color"])
    mat.node_tree.links.new(glow.outputs[0], nodes["Material Output"].inputs["Surface"])

    surface("Intact painting",
            [(-half_x,0,-half_z),(half_x,0,-half_z),(half_x,0,half_z),(-half_x,0,half_z)],
            [(0,1,2,3)], [(0,0),(1,0),(1,1),(0,1)])

    old = next(obj for obj in scene.objects if obj.type == "MESH" and obj.data.shape_keys)
    old.hide_viewport = old.hide_render = True
    basis, release = old.data.shape_keys.key_blocks[:2]
    focus = bpy.app.driver_namespace.get("encounter_focus") or (.5,.55)
    fx, fz = (2*focus[0]-1)*half_x, (2*focus[1]-1)*half_z
    rng = Random(17)
    candidates = []
    for i in range(0, len(basis.data), 4):
        point = (basis.data[i].co + basis.data[i+2].co) * .5
        offset = (release.data[i].co + release.data[i+2].co) * .5 - point
        distance = ((point.x-fx)**2 + (point.z-fz)**2)**.5
        if distance < .85:
            candidates.append((offset.length * rng.uniform(.4,1), point, offset))
    candidates.sort(key=lambda item: item[0], reverse=True)

    vertices, lifted, faces, uvs = [], [], [], []
    for _, point, offset in candidates[:60]:
        radius = rng.uniform(.012,.033)
        start = len(vertices)
        point.y = -.025
        rise = Vector((offset.x*.13,-rng.uniform(.16,.6),rng.uniform(.05,.35)))
        for k in range(6):
            angle = tau * k / 6
            vertices.append(tuple(point))
            lifted.append(tuple(point + rise + Vector((radius*cos(angle),0,radius*sin(angle)))))
            uvs.append((.5+point.x/(2*half_x), .5+point.z/(2*half_z)))
        faces.append(tuple(range(start,start+6)))

    if faces:
        mist = surface("Floating pigments", vertices, faces, uvs)
        mist.shape_key_add(name="At rest")
        motion = mist.shape_key_add(name="Lift")
        motion.data.foreach_set("co", [v for point in lifted for v in point])
        for frame, value in [(1,0),(30,0),(86,1),(150,0)]:
            motion.value = value
            motion.keyframe_insert(data_path="value", frame=frame)

    camera = scene.camera
    camera.animation_data_clear()
    camera.data.animation_data_clear()
    camera.location = (0,-15,0)
    camera.rotation_euler = (-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.ortho_scale = 8.3
    scene.frame_set(1)
    return scene


scope["generate"] = breathe
print("Gentle pigment effect ready.")
