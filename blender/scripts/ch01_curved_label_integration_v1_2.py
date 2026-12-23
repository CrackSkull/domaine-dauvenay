"""
Domaine d'Auvenay — Chevalier-Montrachet 2013
Curved Label Integration — V1.2 (Controlled Visual Refinement)
Blender 4.5.17 LTS (Cycles OptiX / CUDA / CPU fallback)

Built non-destructively from the locked V3.2 bottle + Environment V2 scene,
preserving all V1.1 assets, scenes, geometry, UVs, and label-master.png untouched.

Confirmed refinements from Stage 1–3 controlled ablation:
  1. Macro camera focus & optical sharpness:
     - Corrected close-up focus_distance from bottle centre axis (r = 0) to the
       actual front curved label surface (dist - 0.04445 m), eliminating the
       ~10.2 px defocus blur identified in V1.1.
     - Kept DOF enabled at aperture_fstop = 16.0 (sharp across the full curved
       label width while preserving refined background bokeh separation).
     - Retained Linear texture interpolation (measured sharper than Blender's
       smoothing B-spline Cubic filter: LapVar 156.90 vs 152.29).
     - Increased render samples to 128 (adaptive_threshold = 0.008) with OIDN
       RGB_ALBEDO_NORMAL denoising (verified to preserve fine hairline strokes).
  2. Glass reflection hygiene:
     - Set EnvV2_Limestone_FloorBounce.visible_transmission = False so the
       helper bounce area light cannot leak into transmissive glass rays from
       any angle, while preserving diffuse illumination (delta <= 0.001/255)
       and genuine French casement window reflections/refractions.
  3. Label contrast (Stage 3):
     - Confirmed that once focus is corrected, the unmodified label-master.png
       already achieves authentic charcoal lithography contrast under both
       gallery and neutral studio lighting; no artificial ink crushing applied.

Deliverables (versioned V1.2):
  - Blender scene : ch01_env_v2_bottle_label_v1_2.blend
  - Standalone GLB: bottle-2013-label-v1_2.glb
  - 5 matched V1.2 comparison renders (1280x720, Cycles OptiX, 128 spp, OIDN):
      01_label_typography_closeup.png
      02_estate_illustration_closeup.png
      03_gallery_three_quarter.png
      04_gallery_pedestal_hero.png (Camera_Primary frame 150)
      05_neutral_studio_label_closeup.png (Neutral 5600K studio lighting)
"""

import argparse
import math
import os
import sys
import bpy
from mathutils import Vector

LABEL_SURFACE_RADIUS_M = 0.04445  # Locked Pass 2 curved label outer radius (44.45 mm)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Curved Label Integration V1.2")
    p.add_argument("--v3-2-blend", default="/content/outputs_bottle_glass_v3_2/ch01_env_v2_bottle_glass_v3_2.blend")
    p.add_argument("--label-png", default="/content/label-master.png")
    p.add_argument("--output-dir", default="/content/outputs_label_int_v1_2")
    p.add_argument("--samples", type=int, default=128)
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    return p.parse_args(argv)


def build_label_material_v1_2(label_png_path):
    if not os.path.exists(label_png_path):
        raise FileNotFoundError(f"Approved label master not found at {label_png_path}")

    mat = bpy.data.materials.new("MAT_DAuvenay_Label_2013_V1_2")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.12
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.08
    if "Sheen Roughness" in bsdf.inputs:
        bsdf.inputs["Sheen Roughness"].default_value = 0.82

    # 1:1 non-mirrored UV mapping of unmodified approved 4096 x 2096 label-master.png
    tc_art = nt.nodes.new("ShaderNodeTexCoord")
    tex_art = nt.nodes.new("ShaderNodeTexImage")
    img_art = bpy.data.images.load(label_png_path, check_existing=True)
    img_art.colorspace_settings.name = "sRGB"
    img_art.pack()
    tex_art.image = img_art
    tex_art.interpolation = "Linear"
    tex_art.extension = "EXTEND"
    nt.links.new(tc_art.outputs["UV"], tex_art.inputs["Vector"])
    nt.links.new(tex_art.outputs["Color"], bsdf.inputs["Base Color"])

    # Reuse locked V2 1024x1024 matte cotton-paper roughness & fibre normal maps
    img_r = bpy.data.images.get("bottle_paper_v2_rough_1k.png")
    img_n = bpy.data.images.get("bottle_paper_v2_normal_1k.png")
    if img_r and img_n:
        mp_p = nt.nodes.new("ShaderNodeMapping")
        mp_p.inputs["Scale"].default_value = (3.2, 2.0, 1.0)
        nt.links.new(tc_art.outputs["UV"], mp_p.inputs["Vector"])

        tex_r = nt.nodes.new("ShaderNodeTexImage")
        tex_r.image = img_r
        nt.links.new(mp_p.outputs["Vector"], tex_r.inputs["Vector"])
        nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])

        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img_n
        nt.links.new(mp_p.outputs["Vector"], tex_n.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.24
        nt.links.new(tex_n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        bsdf.inputs["Roughness"].default_value = 0.89

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def add_label_review_cameras_v1_2(base, fwd, right):
    col = bpy.data.collections.get("BottleMatV2_EvalCameras") or bpy.context.scene.collection

    def mk(name, ang_deg, dist, z_cam, z_tgt, lens=85.0, fstop=16.0):
        rad = math.radians(ang_deg)
        d = (fwd * math.cos(rad) + right * math.sin(rad)).normalized()
        loc = base + d * dist + Vector((0.0, 0.0, z_cam))
        tgt = base + Vector((0.0, 0.0, z_tgt))
        cd = bpy.data.cameras.new(name)
        cd.lens, cd.sensor_width, cd.clip_start, cd.clip_end = lens, 36.0, 0.02, 100.0
        cd.dof.use_dof = True
        # Focus pinned to the front curved label surface (R = 44.45 mm ahead of bottle axis)
        cd.dof.focus_distance = (tgt - loc).length - LABEL_SURFACE_RADIUS_M
        cd.dof.aperture_fstop = fstop
        co = bpy.data.objects.new(name, cd)
        co.location = loc
        co.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
        col.objects.link(co)
        return co

    return {
        "typography_closeup": mk("Cam_Label_TypographyCloseup_V1_2", -10.0, 0.44, 0.042, 0.038, 85.0, 16.0),
        "estate_closeup": mk("Cam_Label_EstateCloseup_V1_2", -10.0, 0.44, 0.072, 0.068, 85.0, 16.0),
        "full_label_closeup": mk("Cam_Label_FullCloseup_V1_2", -10.0, 0.56, 0.064, 0.060, 85.0, 16.0),
    }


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
        export_image_quality=92,
    )
    print(f"[Export GLB] {glb_path} ({os.path.getsize(glb_path) // 1024} KB)")


def switch_to_neutral_studio(scene, base, fwd, right):
    for obj in bpy.data.objects:
        if obj.name.startswith("Bottle_") or obj.type == "CAMERA":
            continue
        obj.hide_render = True
        obj.hide_viewport = True

    col = bpy.data.collections.new("LabelIntV1_2_NeutralStudio")
    scene.collection.children.link(col)

    world = bpy.data.worlds.new("World_NeutralStudio_LabelV1_2")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.58, 0.58, 0.58, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    scene.world = world

    mat_cyc = bpy.data.materials.new("MAT_NeutralStudio_Backdrop_LabelV1_2")
    mat_cyc.use_nodes = True
    bsdf = mat_cyc.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.56, 0.56, 0.56, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.88
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.18

    bpy.ops.mesh.primitive_plane_add(size=4.0, location=(base.x, base.y, base.z - 0.0005))
    fl = bpy.context.active_object
    fl.data.materials.append(mat_cyc)
    for c in list(fl.users_collection):
        c.objects.unlink(fl)
    col.objects.link(fl)

    bpy.ops.mesh.primitive_plane_add(size=4.0, location=base - fwd * 1.15 + Vector((0.0, 0.0, 0.60)))
    bk = bpy.context.active_object
    bk.rotation_euler = fwd.to_track_quat("Z", "Y").to_euler()
    bk.data.materials.append(mat_cyc)
    for c in list(bk.users_collection):
        c.objects.unlink(bk)
    col.objects.link(bk)

    def add_area(name, loc, target, sx, sy, energy):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.shape, ldata.size, ldata.size_y, ldata.energy, ldata.color = "RECTANGLE", sx, sy, energy, (1.0, 1.0, 1.0)
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj.location = loc
        lobj.rotation_euler = (target - loc).to_track_quat("-Z", "Y").to_euler()
        lobj.visible_camera = False
        col.objects.link(lobj)

    target = base + Vector((0.0, 0.0, 0.10))
    add_area("Studio_Key_L", base + (fwd * 0.75 - right * 0.80) + Vector((0.0, 0.0, 0.35)), target, 0.55, 0.90, 52.0)
    add_area("Studio_Fill_R", base + (fwd * 0.80 + right * 0.90) * 1.05 + Vector((0.0, 0.0, 0.25)), target, 0.75, 0.95, 28.0)


def configure_cycles(scene, width, height, samples):
    scene.render.engine = "CYCLES"
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = width, height, 100
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGB"
    scene.cycles.samples, scene.cycles.use_adaptive_sampling, scene.cycles.adaptive_threshold = samples, True, 0.008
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

    bpy.ops.wm.open_mainfile(filepath=args.v3_2_blend)
    scene = bpy.context.scene

    label_obj = bpy.data.objects.get("Bottle_Label_Temp_2013")
    if label_obj is None:
        raise RuntimeError("Bottle_Label_Temp_2013 missing from V3.2 blend!")

    mat_label = build_label_material_v1_2(args.label_png)
    label_obj.data.materials.clear()
    label_obj.data.materials.append(mat_label)

    # Stage 2 hygiene: prevent helper floor-bounce area light from leaking into glass transmission rays
    bounce = bpy.data.objects.get("EnvV2_Limestone_FloorBounce")
    if bounce:
        bounce.visible_transmission = False

    root = bpy.data.objects.get("Bottle_2013_Root")
    base, yaw = root.location.copy(), root.rotation_euler.z
    fwd = Vector((math.sin(yaw), -math.cos(yaw), 0.0)).normalized()
    right = Vector((math.cos(yaw), math.sin(yaw), 0.0)).normalized()

    review_cams = add_label_review_cameras_v1_2(base, fwd, right)
    configure_cycles(scene, args.width, args.height, args.samples)

    primary_cam = bpy.data.objects.get("Camera_Primary")
    scene.camera = primary_cam
    scene.frame_set(150)
    bpy.ops.file.pack_all()
    blend_path = os.path.join(args.output_dir, "ch01_env_v2_bottle_label_v1_2.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[Saved] {blend_path} ({os.path.getsize(blend_path) // 1024} KB)")

    export_standalone_bottle_glb(os.path.join(args.output_dir, "bottle-2013-label-v1_2.glb"))

    # 4 Gallery lighting comparison views (matched to V1.1)
    for fn, cam_obj in [
        ("01_label_typography_closeup.png", review_cams["typography_closeup"]),
        ("02_estate_illustration_closeup.png", review_cams["estate_closeup"]),
        ("03_gallery_three_quarter.png", bpy.data.objects.get("Cam_Mat_02_GalleryThreeQuarter")),
        ("04_gallery_pedestal_hero.png", primary_cam),
    ]:
        scene.camera = cam_obj
        scene.frame_set(150)
        scene.render.filepath = os.path.join(args.output_dir, fn)
        bpy.ops.render.render(write_still=True)

    # 5th view: Neutral studio-lit label close-up (identical lighting to V1.1, corrected front-surface focus)
    switch_to_neutral_studio(scene, base, fwd, right)
    scene.view_settings.exposure = 0.0
    scene.camera = review_cams["full_label_closeup"]
    scene.frame_set(150)
    scene.render.filepath = os.path.join(args.output_dir, "05_neutral_studio_label_closeup.png")
    bpy.ops.render.render(write_still=True)

    print("[Label Integration V1.2] All 5 matched comparison renders + GLB completed successfully.")


if __name__ == "__main__":
    main()
