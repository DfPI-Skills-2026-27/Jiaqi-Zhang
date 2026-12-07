import bpy
from math import sin, exp
from pathlib import Path
from time import monotonic
from mathutils import Vector
from bpy_extras import view3d_utils


class ENCOUNTER_OT_pigment_brush(bpy.types.Operator):
    bl_idname = "encounter.pigment_brush"
    bl_label = "Encounter Pigment Brush"

    def invoke(self, context, event):
        filename = context.scene.get("Source artwork")
        if context.area.type != "VIEW_3D" or not filename:
            self.report({"WARNING"}, "Activate an artwork on the website first.")
            return {"CANCELLED"}

        path = Path(r"E:\Cleveland_Art_Dataset\images") / Path(filename).name
        image = bpy.data.images.load(str(path), check_existing=False)
        try:
            w, h = image.size
            self.hx, self.hz = 3.4*w/max(w,h), 3.4*h/max(w,h)
            image.scale(128, 128)
            self.pixels = tuple(image.pixels[:])
        finally:
            bpy.data.images.remove(image)

        self.scene = context.scene
        self.area = context.area
        self.area.spaces.active.shading.type = 'MATERIAL'
        self.window = context.window
        self.previous = None
        self.marks = []
        self.materials = {}
        self.timer = context.window_manager.event_timer_add(.05, window=self.window)
        self.area.tag_redraw()
        self.report({'INFO'}, 'Brush listening')
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def tint(self, p):
        x = min(127, max(0, round((.5+p.x/(2*self.hx))*127)))
        z = min(127, max(0, round((.5+p.z/(2*self.hz))*127)))
        i = 4*(z*128+x)
        rgb = self.pixels[i:i+3]
        key = tuple(round(c*12) for c in rgb)
        if key not in self.materials:
            mat = bpy.data.materials.new("Encounter brush pigment")
            gray = sum(rgb)/3
            color = tuple(max(.035, min(.78, .06 + .72*c + .30*(c-gray) + warm)) for c, warm in zip(rgb, (.028,.012,0))) + (1,)
            mat.diffuse_color = color
            mat.use_nodes = True
            nodes = mat.node_tree.nodes
            glow = nodes.new("ShaderNodeEmission")
            glow.inputs["Color"].default_value = color
            glow.inputs["Strength"].default_value = .95
            mat.node_tree.links.new(glow.outputs[0], nodes["Material Output"].inputs["Surface"])
            self.materials[key] = mat
        return self.materials[key]

    def stroke(self, start, end):
        from random import uniform
        curve = bpy.data.curves.new('Pigment grains', 'CURVE')
        curve.dimensions = '3D'
        curve.bevel_depth = .008
        curve.bevel_resolution = 1
        delta = end-start
        side = Vector((-delta.z,0,delta.x)).normalized()
        forward = delta.normalized()
        count = min(32,max(5,round(delta.length/.018)))
        for i in range(count):
            t = (i+uniform(.12,.88))/count
            p = start.lerp(end,t) + side*uniform(-.022,.022)
            grain = curve.splines.new('POLY')
            grain.points.add(1)
            r = uniform(.65,1.20)
            for point, q in zip(grain.points, (p,p+forward*uniform(.008,.016))):
                point.co = (*q,1)
                point.radius = r
            mat = self.tint(p)
            slot = curve.materials.find(mat.name)
            if slot < 0:
                slot = len(curve.materials)
                curve.materials.append(mat)
            grain.material_index = slot
        obj = bpy.data.objects.new('Pigment grains',curve)
        self.scene.collection.objects.link(obj)
        self.marks.append((monotonic(),obj,curve))
        self.area.tag_redraw()

    def clear(self, now, expired_only):
        kept = []
        for born, obj, curve in self.marks:
            age = now-born
            if expired_only and age < 14:
                curve.bevel_depth = .008*max(.02,1-max(0,age-4)/10)**1.6
                kept.append((born,obj,curve))
            else:
                bpy.data.objects.remove(obj, do_unlink=True)
                bpy.data.curves.remove(curve)
        self.marks = kept

    def modal(self, context, event):
        if event.type == "ESC" or context.scene != self.scene:
            self.clear(monotonic(), False)
            context.window_manager.event_timer_remove(self.timer)
            return {"CANCELLED"}

        if event.type == "TIMER":
            self.clear(monotonic(), True)
            return {"PASS_THROUGH"}

        if event.type != "MOUSEMOVE" or self.area.type != "VIEW_3D":
            return {"PASS_THROUGH"}

        region = next((r for r in self.area.regions if r.type == "WINDOW"), None)
        if region is None:
            return {"PASS_THROUGH"}
        xy = event.mouse_x-region.x, event.mouse_y-region.y
        if not (0 <= xy[0] < region.width and 0 <= xy[1] < region.height):
            self.previous = None
            return {"PASS_THROUGH"}

        view = self.area.spaces.active.region_3d
        ray = view3d_utils.region_2d_to_vector_3d(region, view, xy)
        origin = view3d_utils.region_2d_to_location_3d(region, view, xy, Vector((0,0,0))) - ray * 20
        if abs(ray.y) < .0001 or (-.42-origin.y)/ray.y <= 0:
            self.previous = None
            return {"PASS_THROUGH"}

        hit = origin + ray*((-.42-origin.y)/ray.y)
        if abs(hit.x) > self.hx or abs(hit.z) > self.hz:
            self.previous = None
            return {"PASS_THROUGH"}

        if self.previous is None:
            self.previous = hit
        else:
            distance = (hit-self.previous).length
            if .025 <= distance <= .65:
                self.stroke(self.previous, hit)
                self.previous = hit
            elif distance > .65:
                self.previous = hit
        return {"PASS_THROUGH"}


previous = getattr(bpy.types, "ENCOUNTER_OT_pigment_brush", None)
if previous:
    bpy.utils.unregister_class(previous)
bpy.utils.register_class(ENCOUNTER_OT_pigment_brush)
print("Pigment brush ready.")
