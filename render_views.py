"""Blender(--background)로 GLB를 3방향을 렌더 — 모양 확인용."""
import bpy
import math
import mathutils
import sys

glb, outdir = sys.argv[-2], sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
sc = bpy.context.scene
sc.render.resolution_x = sc.render.resolution_y = 800

world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.75, 0.75, 1)
sun_d = bpy.data.lights.new("sun", "SUN")
sun_d.energy = 3
sun = bpy.data.objects.new("sun", sun_d)
sc.collection.objects.link(sun)
sun.rotation_euler = (math.radians(50), 0, math.radians(30))

mins = mathutils.Vector((1e9,) * 3)
maxs = mathutils.Vector((-1e9,) * 3)
for ob in bpy.data.objects:
    if ob.type == "MESH":
        for c in ob.bound_box:
            w = ob.matrix_world @ mathutils.Vector(c)
            mins = mathutils.Vector(map(min, mins, w))
            maxs = mathutils.Vector(map(max, maxs, w))
ctr = (mins + maxs) / 2
d = max(1.6, (maxs - mins).length * 1.4)

cam_d = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_d)
sc.collection.objects.link(cam)

for yaw, name in [(200, "view_side"), (110, "view_front"), (315, "view_back")]:
    cam.location = (
        ctr.x + d * math.cos(math.radians(20)) * math.cos(math.radians(yaw)),
        ctr.y + d * math.cos(math.radians(20)) * math.sin(math.radians(yaw)),
        ctr.z + d * math.sin(math.radians(20)),
    )
    # 카메라 시선은 -Z: +Z를 (cam-타겟) 방향으로 정렬해야 타겟을 본다
    cam.rotation_euler = (cam.location - ctr).to_track_quat("Z", "Y").to_euler()
    sc.camera = cam
    sc.render.filepath = f"{outdir}/{name}.png"
    bpy.ops.render.render(write_still=True)
print("done")
