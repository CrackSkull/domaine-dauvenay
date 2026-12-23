"""
Domaine d'Auvenay — Chevalier-Montrachet 2013
Bottle Glass Refinement — V3.2: Reference-Calibrated Meniscus Height (Z = 230.5 mm)
Blender 4.5.17 LTS (Cycles OptiX / CUDA / CPU fallback)

Built non-destructively on top of V3.1 (ch01_env_v2_bottle_glass_v3_1.blend).
Changes ONLY Bottle_WineLiquid_2013 fill height from provisional 228.0 mm (77.03%)
to reference-measured 230.5 mm (77.87%), calibrated directly from sub-pixel
measurements of the three-bottle reference photograph:
  - Bottle 1 (left outer) : meniscus at 77.70% (230.0 mm)
  - Bottle 3 (right outer): meniscus at 77.73% (230.1 mm)
  - Bottle 2 (center)     : meniscus at 79.09% (234.1 mm)

Preserves 100% unchanged:
  - V3 hollow watertight glass geometry (Bottle_Glass_2013) & V3.1 glass/liquid shaders
  - V2 wax capsule and cotton-paper label materials
  - Locked Environment V2 architecture, lighting, exposure, and Camera_Primary (1-150)

Deliverables (non-destructive V3.2):
  - Versioned Blender scene: ch01_env_v2_bottle_glass_v3_2.blend
  - Standalone bottle GLB  : bottle-2013-glass-v3_2.glb
  - 3 matched comparison renders:
      01_gallery_frontal.png, 02_gallery_three_quarter.png, 03_meniscus_neck_closeup.png
"""

import argparse
import math
import os
import sys
import bmesh
import bpy
from mathutils import Vector

BOTTLE_SPEC = {
    "total_height": 0.296,
    "body_radius": 0.0440,
    "punt_height": 0.036,
    "bore_r": 0.0092,
    "radial_segments": 48,
}

GLASS_PROFILE_POINTS = [
    (0.000, 0.875), (0.020, 0.945), (0.050, 0.988), (0.100, 0.993), (0.200, 0.998),
    (0.300, 1.000), (0.380, 1.000), (0.425, 0.992), (0.460, 0.955), (0.500, 0.862),
    (0.550, 0.758), (0.600, 0.638), (0.650, 0.512), (0.700, 0.410), (0.750, 0.343),
    (0.795, 0.318), (0.840, 0.320), (0.895, 0.324),
]

FILL_Z_REF_METERS = 0.2305  # 230.5 mm = 77.87% of 296 mm (measured outer bottles: 230.0-230.1 mm)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Bottle Glass V3.2 — Reference-Calibrated Meniscus")
    p.add_argument("--v3-1-blend", default="/content/outputs_bottle_glass_v3_1/ch01_env_v2_bottle_glass_v3_1.blend")
    p.add_argument("--output-dir", default="/content/outputs_bottle_glass_v3_2")
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    return p.parse_args(argv)


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def catmull_eval_profile(h_frac):
    pts = GLASS_PROFILE_POINTS
    if h_frac <= pts[0][0]:
        return pts[0][1]
    if h_frac >= pts[-1][0]:
        return pts[-1][1]
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        if x0 <= h_frac <= x1:
            t = (h_frac - x0) / max(1e-6, x1 - x0)
            xm, ym = pts[max(0, i - 1)]
            xp, yp = pts[min(len(pts) - 1, i + 2)]
            m0 = (y1 - ym) / max(1e-6, x1 - xm) if i > 0 else (y1 - y0) / (x1 - x0)
            m1 = (yp - y0) / max(1e-6, xp - x0) if i < len(pts) - 2 else (y1 - y0) / (x1 - x0)
            dx = x1 - x0
            return (
                (2 * t ** 3 - 3 * t ** 2 + 1) * y0
                + (t ** 3 - 2 * t ** 2 + t) * dx * m0
                + (-2 * t ** 3 + 3 * t ** 2) * y1
                + (t ** 3 - t ** 2) * dx * m1
            )
    return pts[-1][1]


def bottle_outer_radius(z):
    return BOTTLE_SPEC["body_radius"] * catmull_eval_profile(z / BOTTLE_SPEC["total_height"])


def outer_profile_slope_cos(z):
    dz = 0.001
    dr = (bottle_outer_radius(min(0.273, z + dz)) - bottle_outer_radius(max(0.002, z - dz))) / (2.0 * dz)
    return 1.0 / math.sqrt(1.0 + dr * dr)


def target_wall_thickness(z):
    return (0.0041 + 0.0013 * (1.0 - smoothstep(0.036, 0.095, z))) + (0.0006 * smoothstep(0.145, 0.225, z))


def inner_cavity_radius(z):
    br = BOTTLE_SPEC["bore_r"]
    r_out = bottle_outer_radius(z)
    cos_a = outer_profile_slope_cos(z)
    r_radial = r_out - (target_wall_thickness(z) / max(0.55, cos_a))
    blend_bore = smoothstep(0.214, 0.232, z)
    return max(br, min(r_out - 0.0036, r_radial * (1.0 - blend_bore) + br * blend_bore))


def build_calibrated_liquid_mesh(fill_z=FILL_Z_REF_METERS):
    s = BOTTLE_SPEC
    segs = s["radial_segments"]
    overlap = 0.00015
    profile = []

    inner_punt_apex_z = s["punt_height"] + 0.0135 - overlap
    inner_punt_base_z = 0.0184 - overlap
    for i in range(9):
        t_rad = i / 8.0
        profile.append((0.0285 * t_rad, inner_punt_base_z + (inner_punt_apex_z - inner_punt_base_z) * ((1.0 - t_rad * t_rad) ** 1.30)))

    profile.extend([
        (0.0318 + overlap, 0.0186 - overlap * 0.5),
        (0.0346 + overlap, 0.0212),
        (0.0366 + overlap, 0.0260),
        (0.0378 + overlap, 0.0320),
    ])

    z_up = (
        [0.038 + (0.125 - 0.038) * i / 10 for i in range(11)]
        + [0.125 + (fill_z - 0.125) * i / 20 for i in range(1, 21)]
    )
    for z in z_up:
        profile.append((inner_cavity_radius(z) + overlap, z))

    r_top = inner_cavity_radius(fill_z) + overlap
    profile.extend([
        (r_top, fill_z + 0.0014),
        (r_top * 0.90, fill_z + 0.0006),
        (r_top * 0.72, fill_z + 0.00015),
        (r_top * 0.45, fill_z),
        (0.0, fill_z),
    ])

    verts, faces, rings = [], [], []
    for r, z in profile:
        if r <= 1e-6:
            rings.append([len(verts)])
            verts.append((0.0, 0.0, z))
        else:
            ring = []
            for k in range(segs):
                a = 2.0 * math.pi * k / segs
                ring.append(len(verts))
                verts.append((r * math.cos(a), r * math.sin(a), z))
            rings.append(ring)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) == segs:
            for k in range(segs):
                faces.append((r0[0], r1[(k + 1) % segs], r1[k]))
        elif len(r0) == segs and len(r1) == 1:
            for k in range(segs):
                faces.append((r0[k], r0[(k + 1) % segs], r1[0]))
        else:
            for k in range(segs):
                kn = (k + 1) % segs
                faces.append((r0[k], r0[kn], r1[kn], r1[k]))

    mesh = bpy.data.meshes.new("Bottle_WineLiquid_2013_V3_2_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    nm = sum(1 for e in bm.edges if not e.is_manifold)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    print(f"[Liquid V3.2] Verts={len(mesh.vertices)}, Polys={len(mesh.polygons)}, NonManifold={nm}, FillZ={fill_z*1000:.1f}mm ({fill_z/0.296*100:.2f}%)")
    return mesh


def add_meniscus_closeup_camera(base, fwd, right):
    col = bpy.data.collections.get("BottleMatV2_EvalCameras") or bpy.context.scene.collection
    rad = math.radians(-16.0)
    d = (fwd * math.cos(rad) + right * math.sin(rad)).normalized()
    loc = base + d * 0.44 + Vector((0.0, 0.0, 0.236))
    target = base + Vector((0.0, 0.0, 0.2305))

    cam_data = bpy.data.cameras.new("Cam_Mat_MeniscusCloseup_V3_2")
    cam_data.lens, cam_data.sensor_width, cam_data.clip_start, cam_data.clip_end = 90.0, 36.0, 0.02, 100.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_distance = (target - loc).length
    cam_data.dof.aperture_fstop = 8.0

    cam_obj = bpy.data.objects.new("Cam_Mat_MeniscusCloseup_V3_2", cam_data)
    cam_obj.location = loc
    cam_obj.rotation_euler = (target - loc).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(cam_obj)
    return cam_obj


def export_standalone_bottle_glb(glb_path):
    bpy.ops.object.select_all(action="DESELECT")
    for name in [
        "Bottle_2013_Root",
        "Bottle_Glass_2013",
        "Bottle_WineLiquid_2013",
        "Bottle_WaxCapsule_2013",
        "Bottle_Label_Temp_2013",
    ]:
        obj = bpy.data.objects.get(name)
        if obj:
            obj.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="WEBP",
        export_image_quality=88,
    )
    print(f"[Export GLB] {glb_path} ({os.path.getsize(glb_path) // 1024} KB)")


def configure_cycles(scene, width, height, samples):
    scene.render.engine = "CYCLES"
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = width, height, 100
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGB"
    scene.cycles.samples, scene.cycles.use_adaptive_sampling, scene.cycles.adaptive_threshold = samples, True, 0.014
    scene.cycles.use_denoising, scene.cycles.denoising_input_passes = True, "RGB_ALBEDO_NORMAL"
    scene.cycles.max_bounces, scene.cycles.diffuse_bounces, scene.cycles.glossy_bounces = 14, 4, 6
    scene.cycles.transmission_bounces, scene.cycles.transparent_max_bounces, scene.cycles.volume_bounces = 14, 8, 2
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.15
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == backend]
            if gpus:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = "GPU"
                print(f"[Cycles] Using {backend} GPU: {[d.name for d in gpus]}")
                return
        except Exception:
            continue
    scene.cycles.device = "CPU"


def main():
    args = parse_args()
    os.makedirs(args.output_dir, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=args.v3_1_blend)
    scene = bpy.context.scene

    liquid_obj = bpy.data.objects.get("Bottle_WineLiquid_2013")
    if liquid_obj is None:
        raise RuntimeError("Bottle_WineLiquid_2013 missing from V3.1 blend!")

    # Preserve exact V3.1 liquid material; replace ONLY the liquid mesh with Z = 230.5 mm fill
    prev_mat = liquid_obj.data.materials[0] if liquid_obj.data.materials else None
    new_liquid_mesh = build_calibrated_liquid_mesh(FILL_Z_REF_METERS)
    if prev_mat:
        new_liquid_mesh.materials.append(prev_mat)
    liquid_obj.data = new_liquid_mesh

    root = bpy.data.objects.get("Bottle_2013_Root")
    base, yaw = root.location.copy(), root.rotation_euler.z
    fwd = Vector((math.sin(yaw), -math.cos(yaw), 0.0)).normalized()
    right = Vector((math.cos(yaw), math.sin(yaw), 0.0)).normalized()

    meniscus_cam = add_meniscus_closeup_camera(base, fwd, right)
    configure_cycles(scene, args.width, args.height, args.samples)

    primary_cam = bpy.data.objects.get("Camera_Primary")
    scene.camera = primary_cam
    scene.frame_set(150)
    bpy.ops.file.pack_all()
    blend_path = os.path.join(args.output_dir, "ch01_env_v2_bottle_glass_v3_2.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[Saved] {blend_path} ({os.path.getsize(blend_path) // 1024} KB)")

    export_standalone_bottle_glb(os.path.join(args.output_dir, "bottle-2013-glass-v3_2.glb"))

    for fn, cam_obj, frame in [
        ("01_gallery_frontal.png", bpy.data.objects.get("Cam_Mat_01_GalleryFrontal"), 150),
        ("02_gallery_three_quarter.png", bpy.data.objects.get("Cam_Mat_02_GalleryThreeQuarter"), 150),
        ("03_meniscus_neck_closeup.png", meniscus_cam, 150),
    ]:
        scene.camera = cam_obj
        scene.frame_set(frame)
        scene.render.filepath = os.path.join(args.output_dir, fn)
        bpy.ops.render.render(write_still=True)

    print("[Glass V3.2] Completed calibrated meniscus comparison renders + GLB.")


if __name__ == "__main__":
    main()
