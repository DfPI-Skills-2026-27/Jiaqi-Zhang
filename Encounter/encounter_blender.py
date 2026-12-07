"""Encounter: turn a painting into animated filaments and cut surfaces in Blender."""
import bpy
from math import atan2, cos, pi, sin, sqrt
from mathutils import Vector
from pathlib import Path
from bpy.props import StringProperty

ART_FOLDER = r"E:\Cleveland_Art_Dataset\images"
PIXELS = 72


def raster(path):
    image = bpy.data.images.load(path, check_existing=False)
    try:
        image.scale(PIXELS, PIXELS)
        return tuple(image.pixels[:])
    finally:
        bpy.data.images.remove(image)


def color_at(pixels, u, v):
    x = max(0, min(PIXELS - 1, round(u * (PIXELS - 1))))
    y = max(0, min(PIXELS - 1, round(v * (PIXELS - 1))))
    offset = 4 * (y * PIXELS + x)
    return pixels[offset:offset + 3]


def light(rgb):
    return sum(c * w for c, w in zip(rgb, (0.2126, 0.7152, 0.0722)))


def material(rgb, name):
    color = tuple(min(1, 0.09 + v * 0.91) for v in rgb) + (1,)
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    shader = nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = .42
    emission = shader.inputs.get("Emission Color") or shader.inputs.get("Emission")
    if emission is not None:
        emission.default_value = color
    shader.inputs["Emission Strength"].default_value = .43
    return mat


def add_object(scene, name, data, position=(0, 0, 0)):
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = position
    return obj


def aim(obj, point=(0, 0, 0)):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def stage(path):
    pixels = raster(path)
    scene = bpy.data.scenes.new("Encounter — " + Path(path).stem)
    scene["Source artwork"] = Path(path).name
    scene.render.resolution_x = 1440
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 70
    scene.render.fps = 30
    scene.frame_end = 150
    scene.world = bpy.data.worlds.new("Encounter gallery")
    scene.world.color = (.024, .024, .024)
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.013, .017, .015, 1)
    root = add_object(scene, "Artwork movement", None)
    curve = bpy.data.curves.new("Filaments from painting", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = .009
    curve.bevel_resolution = 3
    strands = add_object(scene, "Filaments", curve)
    strands.parent = root
    verts, faces, face_mats = [], [], []

    for i in range(96):
        band = i / 95
        u = .5 + .42 * cos(i * 2.399963)
        v = .5 + .42 * sin(i * 2.399963)
        rgb = color_at(pixels, u, v)
        lum = light(rgb)
        dx = light(color_at(pixels, u+.033, v)) - light(color_at(pixels, u-.033, v))
        dy = light(color_at(pixels, u, v+.033)) - light(color_at(pixels, u, v-.033))
        bend = atan2(dy, dx)
        contrast = min(1, sqrt(dx*dx + dy*dy) * 3)
        curve.materials.append(material(rgb, "Pigment %02d" % (i+1)))
        points = []
        for j in range(65):
            t = j / 64
            theta = t * 2.28 * pi + band * 1.72 + contrast * bend * .25
            radius = (.68 + 2.65 * t) * (.83 + .17 * sin(t*4 + band*5))
            x = 1.30 * radius * cos(theta) + (band-.5)*2.10
            y = radius * sin(theta) * (.36 + .30*lum) + 1.4*(lum-.5)
            z = radius * sin(theta) * .40 + sin(t*7 + band*5) * (.36 + .48*contrast)
            points.append((x,y,z))
        spline = curve.splines.new("POLY")
        spline.points.add(len(points)-1)
        spline.points.foreach_set("co", [v for p in points for v in (*p, 1.0)])
        spline.material_index = i
        if i % 9 == 0 or contrast > .66:
            start = len(verts)
            for k, (x,y,z) in enumerate(points[26:59]):
                width = (.032 + .115*contrast) * (.06 + .94*sin(pi * k / 32))
                verts.extend(((x,y-width*.5,z-width), (x,y+width*.5,z+width)))
                if k:
                    a = start + (k-1)*2
                    faces.append((a,a+1,a+3,a+2))
                    face_mats.append(i)

    mesh = bpy.data.meshes.new("Pigment surfaces")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for mat in curve.materials:
        mesh.materials.append(mat)
    for polygon, index in zip(mesh.polygons, face_mats):
        polygon.material_index = index
    surfaces = add_object(scene, "Pigment surfaces", mesh)
    surfaces.parent = root
    surfaces.modifiers.new("Paper edge", "SOLIDIFY").thickness = .012

    for frame, angle, expand in [(1,-.13,1.0),(76,.24,1.08),(150,-.13,1.0)]:
        root.rotation_euler = (.05, angle, angle*.6)
        root.scale = (expand, expand, expand)
        root.keyframe_insert(data_path="rotation_euler", frame=frame)
        root.keyframe_insert(data_path="scale", frame=frame)

    camera = add_object(scene, "Gallery camera", bpy.data.cameras.new("Gallery camera"), (1.1,-12,4.2))
    aim(camera)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 10.7
    scene.camera = camera
    for name, position, energy, size in [
        ("Soft key", (0,-5,6), 550, 5),
        ("Rim", (-4,3,2), 460, 4),
    ]:
        lamp = add_object(scene, name, bpy.data.lights.new(name,"AREA"), position)
        lamp.data.energy = energy
        lamp.data.size = size
        aim(lamp)
    scene.frame_set(1)
    return scene


class ENCOUNTER_OT_open_art(bpy.types.Operator):
    bl_idname = "encounter.open_art"
    bl_label = "Generate Encounter from painting"

    filepath: StringProperty(subtype="FILE_PATH")
    filter_glob: StringProperty(default="*.jpg;*.jpeg;*.png;*.webp;*.bmp", options={"HIDDEN"})

    def execute(self, context):
        try:
            scene = stage(self.filepath)
        except (OSError, RuntimeError, ValueError) as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        context.window.scene = scene
        layout = bpy.data.workspaces.get("Layout")
        if layout:
            context.window.workspace = layout
        for area in context.window.screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.shading.color_type = "MATERIAL"
                area.spaces.active.overlay.show_overlays = False
                area.spaces.active.region_3d.view_perspective = "CAMERA"
        return {"FINISHED"}

    def invoke(self, context, event):
        if Path(ART_FOLDER).is_dir():
            self.filepath = ART_FOLDER + "\\"
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}


if __name__ == "__main__":
    previous = getattr(bpy.types, "ENCOUNTER_OT_open_art", None)
    if previous:
        bpy.utils.unregister_class(previous)
    bpy.utils.register_class(ENCOUNTER_OT_open_art)
    bpy.ops.encounter.open_art("INVOKE_DEFAULT")

