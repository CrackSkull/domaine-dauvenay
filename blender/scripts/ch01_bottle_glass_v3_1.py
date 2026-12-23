"""
Domaine d'Auvenay — Chevalier-Montrachet 2013
Bottle Glass Refinement — V3.1: Hybrid Optical Depth (Hollow Glass + Internal Wine Volume)
Blender 4.5.17 LTS (Cycles OptiX / CUDA / CPU fallback)

Built non-destructively on top of V3 (ch01_env_v2_bottle_glass_v3.blend), preserving:
  - Locked Environment V2 architecture, materials, daylight, and Camera_Primary (1-150).
  - Unchanged V3 hollow, watertight glass geometry (Bottle_Glass_2013 — zero vertex edits).
  - Unchanged V2 wax capsule and matte cotton-paper label materials.

Physically Motivated Hybrid Optics (A's Deep Body + B's Luminous Shoulders & Neck):
  - Rather than using arbitrary painted gradients or Light Path/shadow-ray hacks, V3.1
    models the true two-medium physics of a filled 750 ml Chevalier-Montrachet 2013 bottle:
      1. MAT_DAuvenay_Glass_OliveAmber_V3_1 (on unchanged V3 hollow glass):
         * Clean dielectric surface (Base Color 0.94/0.93/0.86, IOR 1.52, Transmission 0.96,
           moulded-glass Roughness 0.020-0.040, Normal 0.022, Coat 0.12).
         * Beer-Lambert Volume Absorption: Color = (0.58, 0.50, 0.03), Density = 285.0.
           -> Air-filled upper neck & upper shoulders transmit luminous olive-gold daylight,
              while the 18.4 mm solid base & 13.5 mm punt remain dense and heavy.
      2. Bottle_WineLiquid_2013 (internal 750 ml Grand Cru White Burgundy liquid volume):
         * Conforms to the inner V3 cavity from the inner punt trough (Z = 18.4 mm) up to a
           physically realistic concave capillary meniscus in the lower neck (Z = 228.0 mm),
           with a standard +0.15 mm Cycles glass-to-liquid interface overlap (eliminating
           artificial air-gap double Fresnel while staying ~4 mm inside the outer glass wall).
         * MAT_DAuvenay_WineLiquid_V3_1: IOR 1.335, Transmission 1.0, Roughness 0.005,
           Volume Absorption Color = (0.64, 0.50, 0.08), Density = 36.0.
           -> Adds authentic thickness-dependent Beer-Lambert depth across the full 79 mm
              body chord (producing A's deep, rich olive-amber body) while tapering naturally
              through the narrower upper shoulder into B's luminous olive-gold neck.

Deliverables (non-destructive V3.1):
  - Versioned Blender scene: ch01_env_v2_bottle_glass_v3_1.blend
  - Standalone bottle GLB  : bottle-2013-glass-v3_1.glb
  - 7 matched comparison renders (identical cameras/lighting to V3 + new Mid-Body Macro):
      01_gallery_frontal.png, 02_gallery_three_quarter.png, 03_gallery_shoulder_neck.png,
      04_gallery_midbody_macro.png, 06_gallery_base_punt_closeup.png,
      07_neutral_studio_full.png, 08_gallery_pedestal_hero.png
"""

import argparse
import math
import os
import sys
import bmesh
import bpy
from mathutils import Vector


# =============================================================================
# Preserved Pass 2 / V3 Profile Evaluators (Read-Only Reference for Liquid Fit)
# =============================================================================

BOTTLE_SPEC = {
    "total_height": 0.296,
    "body_radius": 0.0440,
    "punt_height": 0.036,
    "bague_bottom_z": 0.2735,
    "bague_top_z": 0.2875,
    "bague_r": 0.0156,
    "lip_r": 0.0144,
    "glass_top_z": 0.2932,
    "bore_r": 0.0092,
    "radial_segments": 48,
}

GLASS_PROFILE_POINTS = [
    (0.000, 0.875), (0.020, 0.945), (0.050, 0.988), (0.100, 0.993), (0.200, 0.998),
    (0.300, 1.000), (0.380, 1.000), (0.425, 0.992), (0.460, 0.955), (0.500, 0.862),
    (0.550, 0.758), (0.600, 0.638), (0.650, 0.512), (0.700, 0.410), (0.750, 0.343),
    (0.795, 0.318), (0.840, 0.320), (0.895, 0.324),
]


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Bottle Glass Refinement V3.1 (Hybrid Optics)")
    p.add_argument("--v3-blend", default="/content/outputs_bottle_glass_v3/ch01_env_v2_bottle_glass_v3.blend")
    p.add_argument("--output-dir", default="/content/outputs_bottle_glass_v3_1")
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
    s = BOTTLE_SPEC
    return s["body_radius"] * catmull_eval_profile(z / s["total_height"])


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
    t_perp = target_wall_thickness(z)
    r_radial = r_out - (t_perp / max(0.55, cos_a))
    blend_bore = smoothstep(0.214, 0.232, z)
    return max(br, min(r_out - 0.0036, r_radial * (1.0 - blend_bore) + br * blend_bore))


# =============================================================================
# Build Internal 750 ml Wine Liquid Volume (Conforming to Unchanged V3 Cavity)
# =============================================================================

def build_wine_liquid_object(parent_obj, col):
    """
    Constructs a watertight internal wine liquid volume nested cleanly inside the
    unchanged V3 hollow cavity from the inner punt dome up to a concave capillary
    meniscus at Z = 228.0 mm (standard 750 ml Grand Cru fill level).
    Uses a +0.15 mm interface overlap into the inner glass wall (standard Cycles
    glass-liquid interface practice to eliminate artificial air-gap Fresnel).
    """
    s = BOTTLE_SPEC
    segs = s["radial_segments"]
    overlap = 0.00015  # 0.15 mm overlap into 4.1+ mm glass wall (zero outer breach)
    fill_z = 0.2280    # 228 mm fill level (just above shoulder/neck transition)

    profile = []

    # 1. Bottom conforming to inner punt dome (slightly lowered by overlap for clean contact)
    inner_punt_apex_z = s["punt_height"] + 0.0135 - overlap
    inner_punt_base_z = 0.0184 - overlap
    inner_punt_r0 = 0.0285
    for i in range(9):
        t_rad = i / 8.0
        r = inner_punt_r0 * t_rad
        z = inner_punt_base_z + (inner_punt_apex_z - inner_punt_base_z) * ((1.0 - t_rad * t_rad) ** 1.30)
        profile.append((r, z))

    # 2. Inner heel fillet (+0.15 mm outward into glass wall)
    heel_fillet = [
        (0.0318 + overlap, 0.0186 - overlap * 0.5),
        (0.0346 + overlap, 0.0212),
        (0.0366 + overlap, 0.0260),
        (0.0378 + overlap, 0.0320),
    ]
    profile.extend(heel_fillet)

    # 3. Body & shoulder up to liquid fill meniscus
    z_up = (
        [0.038 + (0.125 - 0.038) * i / 10 for i in range(11)]
        + [0.125 + (fill_z - 0.125) * i / 20 for i in range(1, 21)]
    )
    for z in z_up:
        profile.append((inner_cavity_radius(z) + overlap, z))

    # 4. Concave capillary meniscus (climbs ~1.4 mm up the glass wall, smooth flat center)
    r_top = inner_cavity_radius(fill_z) + overlap
    meniscus_pts = [
        (r_top, fill_z + 0.0014),
        (r_top * 0.90, fill_z + 0.0006),
        (r_top * 0.72, fill_z + 0.00015),
        (r_top * 0.45, fill_z),
        (0.0, fill_z),
    ]
    profile.extend(meniscus_pts)

    # Build lathed mesh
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

    mesh = bpy.data.meshes.new("Bottle_WineLiquid_2013_V3_1_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("Bottle_WineLiquid_2013", mesh)
    obj.parent = parent_obj
    col.objects.link(obj)
    print(f"[Liquid V3.1] Verts={len(mesh.vertices)}, Polys={len(mesh.polygons)}, NonManifold={non_manifold}, FillZ={fill_z*1000:.1f}mm")
    return obj


# =============================================================================
# V3.1 Recalibrated Two-Medium Physical Optics (Glass + White Burgundy Wine)
# =============================================================================

def build_glass_material_v3_1():
    """
    Pure physical dielectric Burgundy glass tuned for the two-medium filled bottle:
    Slightly cleaner olive-gold absorption (Density 285.0 vs V3's 340.0) so the
    air-filled upper neck & narrow upper shoulders glow with luminous olive-gold
    translucency while the 18.4 mm solid base & 13.5 mm punt stay dark and weighty.
    """
    mat = bpy.data.materials.new("MAT_DAuvenay_Glass_OliveAmber_V3_1")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.94, 0.93, 0.86, 1.0)
    bsdf.inputs["IOR"].default_value = 1.52
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.96
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.50
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.12
        bsdf.inputs["Coat Roughness"].default_value = 0.015

    img_r = bpy.data.images.get("bottle_glass_v2_rough_1k.png")
    img_n = bpy.data.images.get("bottle_glass_v2_normal_1k.png")
    if img_r and img_n:
        tc, mp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.6, 1.6, 1.0)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

        tex_r = nt.nodes.new("ShaderNodeTexImage")
        tex_r.image = img_r
        nt.links.new(mp.outputs["Vector"], tex_r.inputs["Vector"])
        nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])

        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img_n
        nt.links.new(mp.outputs["Vector"], tex_n.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.022
        nt.links.new(tex_n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        bsdf.inputs["Roughness"].default_value = 0.030

    vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
    vol.inputs["Color"].default_value = (0.58, 0.50, 0.03, 1.0)
    vol.inputs["Density"].default_value = 285.0

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat


def build_wine_liquid_material_v3_1():
    """
    Physically accurate aged 2013 Chevalier-Montrachet Grand Cru White Burgundy liquid:
    IOR 1.335, pure clear transmission with warm golden-straw Beer-Lambert volume absorption.
    Adds thickness-dependent optical depth across the wide 79 mm body while letting the
    narrower upper shoulders transmit luminous olive-gold light.
    """
    mat = bpy.data.materials.new("MAT_DAuvenay_WineLiquid_V3_1")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.98, 0.96, 0.88, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.005
    bsdf.inputs["IOR"].default_value = 1.335
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 1.0

    vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
    vol.inputs["Color"].default_value = (0.64, 0.50, 0.08, 1.0)
    vol.inputs["Density"].default_value = 36.0

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat


def add_midbody_macro_camera(base, fwd, right):
    col = bpy.data.collections.get("BottleMatV2_EvalCameras") or bpy.context.scene.collection
    rad = math.radians(-14.0)
    d = (fwd * math.cos(rad) + right * math.sin(rad)).normalized()
    loc = base + d * 0.58 + Vector((0.0, 0.0, 0.130))
    target = base + Vector((0.0, 0.0, 0.122))

    cam_data = bpy.data.cameras.new("Cam_Mat_04_MidBodyMacro")
    cam_data.lens, cam_data.sensor_width, cam_data.clip_start, cam_data.clip_end = 85.0, 36.0, 0.02, 100.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_distance = (target - loc).length
    cam_data.dof.aperture_fstop = 8.0

    cam_obj = bpy.data.objects.new("Cam_Mat_04_MidBodyMacro", cam_data)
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


def switch_to_neutral_studio(scene, base, fwd, right):
    for obj in bpy.data.objects:
        if obj.name.startswith("Bottle_") or obj.type == "CAMERA":
            continue
        obj.hide_render = True
        obj.hide_viewport = True

    col = bpy.data.collections.new("BottleGlassV3_1_NeutralStudio")
    scene.collection.children.link(col)

    world = bpy.data.worlds.new("World_NeutralStudio_V3_1")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.58, 0.58, 0.58, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    scene.world = world

    mat_cyc = bpy.data.materials.new("MAT_NeutralStudio_Backdrop_V3_1")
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

    target = base + Vector((0.0, 0.0, 0.15))
    add_area("Studio_Key_L", base + (fwd * 0.7 - right * 0.85) + Vector((0.0, 0.0, 0.45)), target, 0.55, 0.90, 55.0)
    add_area("Studio_Fill_R", base + (fwd * 0.75 + right * 0.95) * 1.1 + Vector((0.0, 0.0, 0.30)), target, 0.75, 0.95, 22.0)
    add_area("Studio_TransBack", base - fwd * 0.75 - right * 0.18 + Vector((0.0, 0.0, 0.22)), target, 0.28, 0.65, 34.0)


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

    # Open locked V3 scene (keeping V3 hollow glass geometry 100% unchanged!)
    bpy.ops.wm.open_mainfile(filepath=args.v3_blend)
    scene = bpy.context.scene

    root = bpy.data.objects.get("Bottle_2013_Root")
    glass_obj = bpy.data.objects.get("Bottle_Glass_2013")
    if root is None or glass_obj is None:
        raise RuntimeError("Bottle_2013_Root or Bottle_Glass_2013 missing!")

    # Recalibrate V3.1 glass material (zero geometry edits to Bottle_Glass_2013!)
    mat_glass_v3_1 = build_glass_material_v3_1()
    glass_obj.data.materials.clear()
    glass_obj.data.materials.append(mat_glass_v3_1)

    # Add physically accurate internal 750 ml wine liquid volume inside the hollow cavity
    bottle_col = glass_obj.users_collection[0] if glass_obj.users_collection else scene.collection
    liquid_obj = build_wine_liquid_object(root, bottle_col)
    liquid_obj.data.materials.append(build_wine_liquid_material_v3_1())

    base = root.location.copy()
    yaw = root.rotation_euler.z
    fwd = Vector((math.sin(yaw), -math.cos(yaw), 0.0)).normalized()
    right = Vector((math.cos(yaw), math.sin(yaw), 0.0)).normalized()

    midbody_cam = add_midbody_macro_camera(base, fwd, right)
    configure_cycles(scene, args.width, args.height, args.samples)

    # Save versioned V3.1 .blend & standalone V3.1 GLB
    primary_cam = bpy.data.objects.get("Camera_Primary")
    scene.camera = primary_cam
    scene.frame_set(150)
    bpy.ops.file.pack_all()
    blend_path = os.path.join(args.output_dir, "ch01_env_v2_bottle_glass_v3_1.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[Saved] {blend_path} ({os.path.getsize(blend_path) // 1024} KB)")

    export_standalone_bottle_glb(os.path.join(args.output_dir, "bottle-2013-glass-v3_1.glb"))

    # Render 6 gallery comparison views (matched to V3 + new Mid-Body Macro)
    for fn, cam_obj, frame in [
        ("01_gallery_frontal.png", bpy.data.objects.get("Cam_Mat_01_GalleryFrontal"), 150),
        ("02_gallery_three_quarter.png", bpy.data.objects.get("Cam_Mat_02_GalleryThreeQuarter"), 150),
        ("03_gallery_shoulder_neck.png", bpy.data.objects.get("Cam_Mat_03_ShoulderNeck"), 150),
        ("04_gallery_midbody_macro.png", midbody_cam, 150),
        ("06_gallery_base_punt_closeup.png", bpy.data.objects.get("Cam_Mat_06_BasePuntCloseup"), 150),
        ("08_gallery_pedestal_hero.png", primary_cam, 150),
    ]:
        scene.camera = cam_obj
        scene.frame_set(frame)
        scene.render.filepath = os.path.join(args.output_dir, fn)
        bpy.ops.render.render(write_still=True)

    # Neutral studio full-bottle view (identical to V2/V3)
    switch_to_neutral_studio(scene, base, fwd, right)
    scene.view_settings.exposure = 0.0
    scene.camera = bpy.data.objects.get("Cam_Mat_07_NeutralStudioFull")
    scene.frame_set(150)
    scene.render.filepath = os.path.join(args.output_dir, "07_neutral_studio_full.png")
    bpy.ops.render.render(write_still=True)

    print("[Glass V3.1] All 7 matched comparison renders + GLB completed successfully.")


if __name__ == "__main__":
    main()
