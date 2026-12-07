import bpy
import runpy
from pathlib import Path

bridge_file = Path(r"E:\Encounter\encounter_bridge.py")
source = bridge_file.read_text(encoding="utf-8-sig")
if "1.25 + .85*edge" not in source or "ortho_scale = 13.5" not in source:
    raise RuntimeError("The earlier Fragment update is missing from encounter_bridge.py.")

generate = runpy.run_path(str(bridge_file))["generate"]


def clear_painting(path):
    scene = generate(path)
    fragments = next(o for o in scene.objects
                     if o.type == "MESH" and o.data.shape_keys)
    image = bpy.data.images.load(str(path), check_existing=True)
    w, h = image.size
    long_side = max(w, h)
    half_x = 3.4 * max(4, round(w / long_side * 110)) / 110
    half_z = 3.4 * max(4, round(h / long_side * 110)) / 110

    material = bpy.data.materials.new("Full-resolution painting")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.extension = "EXTEND"
    uv = nodes.new("ShaderNodeUVMap")
    uv.uv_map = "Painting UV"
    emission = nodes.new("ShaderNodeEmission")
    links.new(uv.outputs["UV"], texture.inputs["Vector"])
    links.new(texture.outputs["Color"], emission.inputs["Color"])
    links.new(emission.outputs[0], nodes["Material Output"].inputs["Surface"])

    # The shards carry sharp image detail from their original positions.
    mesh = fragments.data
    basis = mesh.shape_keys.key_blocks[0].data
    layer = mesh.uv_layers.new(name="Painting UV")
    for loop in mesh.loops:
        co = basis[loop.vertex_index].co
        layer.data[loop.index].uv = (
            .5 + co.x / (2 * half_x), .5 + co.z / (2 * half_z)
        )
    mesh.materials.clear()
    mesh.materials.append(material)

    # The full painting stays visible behind the moving pieces.
    plane = bpy.data.meshes.new("Intact painting surface")
    plane.from_pydata(
        [(-half_x,.035,-half_z), (half_x,.035,-half_z),
         (half_x,.035,half_z), (-half_x,.035,half_z)],
        [], [(0,1,2,3)]
    )
    plane.update()
    layer = plane.uv_layers.new(name="Painting UV")
    for loop, coord in zip(layer.data, [(0,0),(1,0),(1,1),(0,1)]):
        loop.uv = coord
    plate = bpy.data.objects.new("Intact original painting", plane)
    scene.collection.objects.link(plate)
    plane.materials.append(material)
    scene.frame_set(1)
    return scene


bpy.app.driver_namespace["encounter_timer"].__globals__["generate"] = clear_painting
print("Clear painting and original scatter ready.")
