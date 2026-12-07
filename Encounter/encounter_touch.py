import bpy
from array import array
from math import hypot
from time import monotonic
from mathutils import Vector
from bpy_extras import view3d_utils


class ENCOUNTER_OT_touch(bpy.types.Operator):
    bl_idname = "encounter.touch_particles"
    bl_label = "Encounter Touch Particles"

    def invoke(self, context, event):
        obj = next((o for o in context.scene.objects
                    if o.type == "MESH" and o.name.startswith("Painted fragments")
                    and o.data.shape_keys and not o.hide_viewport), None)
        if obj is None:
            self.report({"WARNING"}, "Select one artwork and click Activate first.")
            return {"CANCELLED"}

        self.obj = obj
        self.scene = context.scene
        self.area = context.area
        self.region = context.region
        self.area.spaces.active.shading.type = "MATERIAL"
        mesh = obj.data
        keys = mesh.shape_keys.key_blocks
        self.rest = array("f", [0]) * (3 * len(mesh.vertices))
        keys[0].data.foreach_get("co", self.rest)
        self.coords = self.rest[:]
        self.centers = [
            ((self.rest[i]+self.rest[i+6])*.5,
             (self.rest[i+1]+self.rest[i+7])*.5,
             (self.rest[i+2]+self.rest[i+8])*.5)
            for i in range(0, len(self.rest), 12)
        ]
        self.motion = []
        for key in list(keys)[1:]:
            positions = array("f", [0]) * len(self.rest)
            key.data.foreach_get("co", positions)
            shifts = [
                tuple((positions[i+c]+positions[i+6+c])*.5-self.centers[i//12][c]
                      for c in range(3))
                for i in range(0, len(positions), 12)
            ]
            self.motion.append((key, shifts))

        self.touch = obj.shape_key_add(name="Mouse displacement", from_mix=False)
        self.touch.value = 1
        self.mask = mesh.attributes.new("Mouse pigment", "FLOAT", "POINT")
        self.colors = array("f", [0]) * len(mesh.vertices)
        self.original_mat = mesh.materials[0]
        self.brush_mat = self.original_mat.copy()
        mesh.materials[0] = self.brush_mat

        tree = self.brush_mat.node_tree
        emission = next(n for n in tree.nodes if n.type == "EMISSION")
        color = emission.inputs["Color"]
        source = color.links[0].from_socket
        pigment = tree.nodes.new("ShaderNodeHueSaturation")
        pigment.inputs["Hue"].default_value = .52
        pigment.inputs["Saturation"].default_value = 1.35
        pigment.inputs["Value"].default_value = 1.24
        attr = tree.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = self.mask.name
        tree.links.new(source, pigment.inputs["Color"])
        tree.links.new(attr.outputs["Fac"], pigment.inputs["Fac"])
        tree.links.new(pigment.outputs[0], color)

        self.previous = None
        self.trail = {}
        self.last_update = 0
        self.clock = context.window_manager.event_timer_add(.05, window=context.window)
        context.window_manager.modal_handler_add(self)
        self.report({"INFO"}, "Particle touch active")
        return {"RUNNING_MODAL"}

    def hit(self, event):
        region = self.region
        xy = event.mouse_x-region.x, event.mouse_y-region.y
        if not (0 <= xy[0] < region.width and 0 <= xy[1] < region.height):
            return None
        view = self.area.spaces.active.region_3d
        ray = view3d_utils.region_2d_to_vector_3d(region, view, xy)
        if abs(ray.y) < .0001:
            return None
        point = view3d_utils.region_2d_to_location_3d(region, view, xy, Vector((0,0,0)))
        return point - ray*(point.y/ray.y)

    def sweep(self, start, end, now):
        dx, dz = end.x-start.x, end.z-start.z
        length = hypot(dx,dz)
        if not .012 <= length <= .9:
            return
        active = [(key.value, shift) for key, shift in self.motion
                  if not key.mute and abs(key.value) > .001]
        for index, (x, _, z) in enumerate(self.centers):
            for influence, shift in active:
                x += influence*shift[index][0]
                z += influence*shift[index][2]
            t = max(0, min(1, ((x-start.x)*dx+(z-start.z)*dz)/length**2))
            distance = hypot(x-start.x-t*dx, z-start.z-t*dz)
            if distance < .19:
                w = (1-distance/.19)**1.4
                self.trail[index] = (.16*w*dx/length, .16*w*dz/length, w, now)

    def update(self, now):
        if not self.trail or now-self.last_update < .045:
            return
        self.last_update = now
        expired = []
        for index, (dx, dz, weight, stamp) in self.trail.items():
            life = max(0, 1-max(0, now-stamp-1.0)/3.8)**1.5
            for vertex in range(index*4, index*4+4):
                j = vertex*3
                self.coords[j] = self.rest[j] + dx*life
                self.coords[j+1] = self.rest[j+1] - .13*weight*life
                self.coords[j+2] = self.rest[j+2] + dz*life
                self.colors[vertex] = weight*life
            if not life:
                expired.append(index)
        for index in expired:
            del self.trail[index]
        self.touch.data.foreach_set("co", self.coords)
        self.mask.data.foreach_set("value", self.colors)
        self.obj.data.update()
        self.area.tag_redraw()

    def modal(self, context, event):
        if event.type == "ESC" or context.scene != self.scene:
            context.window_manager.event_timer_remove(self.clock)
            self.obj.shape_key_remove(self.touch)
            self.obj.data.attributes.remove(self.mask)
            self.obj.data.materials[0] = self.original_mat
            bpy.data.materials.remove(self.brush_mat)
            return {"CANCELLED"}

        now = monotonic()
        if event.type == "MOUSEMOVE" and self.area.type == "VIEW_3D":
            point = self.hit(event)
            if point is None:
                self.previous = None
            elif self.previous is None:
                self.previous = point
            elif hypot(point.x-self.previous.x, point.z-self.previous.z) >= .012:
                self.sweep(self.previous, point, now)
                self.previous = point
        if event.type in {"MOUSEMOVE", "TIMER"}:
            self.update(now)
        return {"PASS_THROUGH"}


previous = getattr(bpy.types, "ENCOUNTER_OT_touch", None)
if previous:
    bpy.utils.unregister_class(previous)
bpy.utils.register_class(ENCOUNTER_OT_touch)
print("Particle touch ready.")
