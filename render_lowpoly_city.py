"""Render a Sand3D GLB from above and/or from a studio-style oblique view."""
import argparse
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector


def render(glb, views):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    scene = bpy.context.scene
    corners = [o.matrix_world @ Vector(v) for o in scene.objects if o.type == 'MESH' for v in o.bound_box]
    extent = max(max(p[i] for p in corners) - min(p[i] for p in corners) for i in range(3))
    bottom = min(p.z for p in corners)

    bpy.ops.mesh.primitive_plane_add(size=extent * 12, location=(0, 0, bottom - .025))
    studio = bpy.data.materials.new("Backdrop")
    studio.diffuse_color = (.46, .55, .51, 1)
    bpy.context.object.data.materials.append(studio)
    scene.world = bpy.data.worlds.new("Sky fill")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.78, .86, 1.0, 1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value = .58
    sun = bpy.data.lights.new("Afternoon sun", 'SUN')
    sun.energy, sun.angle = 2.6, .14
    light = bpy.data.objects.new("Afternoon sun", sun)
    scene.collection.objects.link(light)
    light.rotation_euler = Vector((1.0, .55, -1.85)).to_track_quat('-Z', 'Y').to_euler()

    lens = bpy.data.cameras.new("Orthographic camera")
    lens.type, lens.clip_end = 'ORTHO', extent * 20
    cam = bpy.data.objects.new("Orthographic camera", lens)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = 'CYCLES'
    scene.cycles.samples, scene.cycles.use_denoising = 14, True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.resolution_x, scene.render.resolution_y = 1080, 900
    aspect = scene.render.resolution_x / scene.render.resolution_y
    for view in views:
        q = (Quaternion((0, 0, 1), 0) if view == 'top'
             else Vector((-1, 1.18, -.99)).to_track_quat('-Z', 'Y'))
        projected = [q.inverted() @ p for p in corners]
        lo = [min(p[i] for p in projected) for i in range(3)]
        hi = [max(p[i] for p in projected) for i in range(3)]
        cam.location = q @ Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2] + extent * 1.5))
        cam.rotation_euler = q.to_euler()
        lens.ortho_scale = 1.13 * max(hi[0] - lo[0], aspect * (hi[1] - lo[1]))
        scene.render.filepath = str(glb.with_name(f"{glb.stem}_{view}.png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('glb', type=Path)
    parser.add_argument('--views', nargs='+', choices=('top', 'iso'), default=('top', 'iso'))
    args = parser.parse_args()
    render(args.glb.resolve(strict=True), args.views)
