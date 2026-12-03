"""GLB를 열어 workbench 엔진으로 대략 렌더 — 모양 확인용 미리보기."""
import sys
import bpy


def preview(glb, png, yaw=35, pitch=20, dist=2.0, size=900):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=glb)

    # bbox 중심
    import math
    from mathutils import Vector
    mins = Vector((1e9, 1e9, 1e9)); maxs = Vector((-1e9, -1e9, -1e9))
    for ob in bpy.data.objects:
        if ob.type in {"MESH", "EMPTY"}:
            for c in ob.bound_box:
                w = ob.matrix_world @ Vector(c)
                mins = Vector(map(min, mins, w)); maxs = Vector(map(max, maxs, w))
    ctr = (mins + maxs) / 2
    r = (maxs - mins).length
    d = max(dist, r)
    cam_d = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_d)
    scene = bpy.context.scene
    scene.collection.objects.link(cam)
    cam.location = (
        ctr.x + d * math.cos(math.radians(pitch)) * math.cos(math.radians(yaw)),
        ctr.y + d * math.cos(math.radians(pitch)) * math.sin(math.radians(yaw)),
        ctr.z + d * math.sin(math.radians(pitch)))
    cam.rotation_euler = (
        math.radians(90 - pitch), 0, math.radians(yaw) + math.pi / 2)
    # X 회전 후 Y(시선) 정렬: track-to 대신 직접 계산
    direction = ctr - cam.location
    cam.rotation_euler = direction.to_track_quat('Z', 'Y').to_euler()
    scene.camera = cam

    import os
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = os.path.abspath(png)
    shading = scene.display.shading
    shading.light = 'FLAT'
    shading.color_type = 'MATERIAL'
    shading.show_cavity = True
    print("bbox min", tuple(round(v, 2) for v in mins), "max", tuple(round(v, 2) for v in maxs))
    bpy.ops.render.render(write_still=True)
    print("saved", png)


if __name__ == "__main__":
    preview(sys.argv[1], sys.argv[2],
            yaw=float(sys.argv[3]) if len(sys.argv) > 3 else 35)
