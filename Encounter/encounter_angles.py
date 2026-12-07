import bpy
from math import sin, cos, radians
from pathlib import Path
from random import Random
from mathutils import Vector


def build_angles(paths):
    angles = [0, 90] if len(paths) == 2 else [0, 90, 45]
    views = [(sin(radians(a)), -cos(radians(a)), 0) for a in angles]
    images = [bpy.data.images.load(str(p), check_existing=True) for p in paths]

    scene = bpy.data.scenes.new("Encounter | Views in 3D")
    scene.render.resolution_x = 960
    scene.render.resolution_y = 960
    scene.render.fps = 30
    scene.frame_end = 240
    scene.view_settings.view_transform = "Standard"
    scene.world = bpy.data.worlds.new("Encounter dark gallery")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (
        .004, .005, .004, 1
    )

    rng = Random(72)
    vertices, faces = [], []
    for dx, dy, _ in views:
        for row in range(112):
            for col in range(112):
                horizontal = ((col + .5) / 112 - .5) * 6
                z = ((row + .5) / 112 - .5) * 6
                depth = rng.uniform(-1.45, 1.45)
                x = -dy * horizontal + dx * depth
                y = dx * horizontal + dy * depth
                r = .023
                base = len(vertices)
                vertices.extend([
                    (x+r,y,z), (x-r,y,z), (x,y+r,z),
                    (x,y-r,z), (x,y,z+r), (x,y,z-r)
                ])
                faces.extend(tuple(base+i for i in f) for f in [
                    (0,2,4),(2,1,4),(1,3,4),(3,0,4),
                    (2,0,5),(1,2,5),(3,1,5),(0,3,5)
                ])

    mesh = bpy.data.meshes.new("Shared particles")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    cloud = bpy.data.objects.new("Shared particles", mesh)
    scene.collection.objects.link(cloud)

    mat = bpy.data.materials.new("Paintings projected by viewing angle")
    mat.use_nodes = True
    mesh.materials.append(mat)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    geometry = nodes.new("ShaderNodeNewGeometry")

    def math(op, a, b):
        node = nodes.new("ShaderNodeMath")
        node.operation = op
        for socket, value in zip(node.inputs, (a, b)):
            if isinstance(value, (int, float)):
                socket.default_value = value
            else:
                links.new(value, socket)
        return node.outputs[0]

    def dot(socket, direction):
        node = nodes.new("ShaderNodeVectorMath")
        node.operation = "DOT_PRODUCT"
        links.new(socket, node.inputs[0])
        node.inputs[1].default_value = direction
        return node.outputs["Value"]

    def vector(op, a, b):
        node = nodes.new("ShaderNodeVectorMath")
        node.operation = op
        links.new(a, node.inputs[0])
        if op == "SCALE":
            links.new(b, node.inputs["Scale"])
        else:
            links.new(b, node.inputs[1])
        return node.outputs["Vector"]

    terms, weights = [], []
    for image, (dx, dy, dz) in zip(images, views):
        w, h = image.size
        ext_x, ext_z = 6*w/max(w,h), 6*h/max(w,h)
        u = math("ADD", math("DIVIDE", dot(geometry.outputs["Position"], (-dy,dx,0)), ext_x), .5)
        v = math("ADD", math("DIVIDE", dot(geometry.outputs["Position"], (0,0,1)), ext_z), .5)
        uv = nodes.new("ShaderNodeCombineXYZ")
        links.new(u, uv.inputs["X"])
        links.new(v, uv.inputs["Y"])
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.extension = "CLIP"
        links.new(uv.outputs[0], tex.inputs["Vector"])
        facing = math("ABSOLUTE", dot(geometry.outputs["Incoming"], (dx,dy,dz)), 0)
        weight = math("POWER", facing, 48)
        weights.append(weight)
        terms.append(vector("SCALE", tex.outputs["Color"], weight))

    total, color = weights[0], terms[0]
    for weight, term in zip(weights[1:], terms[1:]):
        total = math("ADD", total, weight)
        color = vector("ADD", color, term)
    emission = nodes.new("ShaderNodeEmission")
    reciprocal = math("DIVIDE", 1, math("MAXIMUM", total, .000001))
    links.new(vector("SCALE", color, reciprocal), emission.inputs["Color"])
    links.new(emission.outputs[0], nodes["Material Output"].inputs["Surface"])

    orbit = bpy.data.objects.new("Turn the viewing angle", None)
    scene.collection.objects.link(orbit)
    camera = bpy.data.objects.new("Viewing camera", bpy.data.cameras.new("Viewing camera"))
    scene.collection.objects.link(camera)
    camera.parent = orbit
    camera.location = (0,-15,0)
    camera.rotation_euler = Vector((0,1,0)).to_track_quat("-Z","Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 7.3
    scene.camera = camera
    for frame, angle in [(1,0),(40,0),(120,45),(190,90),(240,90)]:
        orbit.rotation_euler.z = radians(angle)
        orbit.keyframe_insert(data_path="rotation_euler", frame=frame)
    scene.frame_set(1)
    return scene


folder = Path(r"E:\Cleveland_Art_Dataset\images")
names = ["cleveland_108541", "cleveland_151298"]
paths = [next(p for p in folder.glob(name + ".*") if p.is_file()) for name in names]
bpy.context.window.scene = build_angles(paths)
print("Two-angle particle study ready.")
