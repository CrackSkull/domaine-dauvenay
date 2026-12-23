"""
Domaine d'Auvenay — Chevalier-Montrachet 2013
Chapter 01 — Material Development V1 (Blender 4.5.17 LTS)

Creative principle: Authenticity before embellishment.
- Freezes Pass 2 bottle geometry completely (zero vertex/dimension/profile edits).
- Builds GLB/Three.js-compatible PBR materials:
    1. MAT_DAuvenay_Glass_OliveAmber_V1  — Translucent olive-amber Burgundy glass
       with thickness-driven Volume Absorption (KHR_materials_transmission + volume).
    2. MAT_DAuvenay_Wax_GoldenYellow_V1  — Muted golden-yellow hand-dipped wax with
       restrained satin response and 1024x1024 micro-imperfection maps.
    3. MAT_DAuvenay_Label_IvoryPaper_V1  — Blank warm matte ivory cotton paper with
       1024x1024 subtle fibre grain maps (no invented text or artwork).
- Evaluates in two lighting environments:
    A. Neutral white/grey studio (zero colour contamination)
    B. Original approved Grand Cru gallery (preserved architecture, pedestal, light, camera)
- Produces all 7 review renders (1280x720, Cycles OptiX, 64 samples, OIDN) plus
  non-destructive versioned .blend scenes and optimised GLB exports.
"""

import argparse
import math
import os
import sys
import bpy
import numpy as np
from mathutils import Vector


# =============================================================================
# CLI
# =============================================================================

def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Bottle Material Development V1")
    parser.add_argument(
        "--bottle-blend",
        default="/content/outputs_bottle_v2/bottle_2013_blockout_v2.blend",
    )
    parser.add_argument(
        "--ch01-blend",
        default="/content/outputs_bottle_v2/ch01_grand_cru_with_bottle_v2.blend",
    )
    parser.add_argument("--output-dir", default="/content/outputs_mat_v1")
    parser.add_argument("--tex-size", type=int, default=1024)
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    return parser.parse_args(argv)


# =============================================================================
# Deterministic Tileable 1024x1024 Micro-Texture Generator (GLB & Cycles Parity)
# =============================================================================

def upsample_periodic_bilinear(grid, size):
    """Pure-numpy periodic bilinear upsample from (f, f) to (size, size)."""
    f = grid.shape[0]
    coords = np.linspace(0, f, size, endpoint=False, dtype=np.float32)
    i0 = np.floor(coords).astype(np.int32) % f
    i1 = (i0 + 1) % f
    t = coords - np.floor(coords)
    # Smoothstep interpolation for C1-continuous organic gradients
    t = t * t * (3.0 - 2.0 * t)
    top = grid[i0[:, None], i0[None, :]] * (1.0 - t[None, :]) + grid[i0[:, None], i1[None, :]] * t[None, :]
    bot = grid[i1[:, None], i0[None, :]] * (1.0 - t[None, :]) + grid[i1[:, None], i1[None, :]] * t[None, :]
    return top * (1.0 - t[:, None]) + bot * t[:, None]


def tileable_fbm(size, octaves, seed):
    """Generates a smooth, seamlessly tileable 2D fBm height field in [0, 1]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for freq in octaves:
        grid = rng.standard_normal((freq, freq)).astype(np.float32)
        acc += upsample_periodic_bilinear(grid, size) * amp
        norm += amp
        amp *= 0.52
    acc /= max(norm, 1e-6)
    acc = (acc - acc.min()) / max(acc.max() - acc.min(), 1e-6)
    return acc


def srgb_to_linear(arr):
    return np.where(arr <= 0.04045, arr / 12.92, ((arr + 0.055) / 1.055) ** 2.4).astype(np.float32)


def save_np_png(filepath, arr_01, colorspace="sRGB"):
    """Saves a float32 [0,1] (H,W) or (H,W,3) numpy array as PNG via Blender API."""
    h, w = arr_01.shape[:2]
    data = srgb_to_linear(arr_01) if colorspace == "sRGB" else arr_01.astype(np.float32)
    if data.ndim == 2:
        rgba = np.stack([data, data, data, np.ones_like(data)], axis=-1)
    else:
        rgba = np.concatenate([data, np.ones((h, w, 1), dtype=np.float32)], axis=-1)
    img = bpy.data.images.new(name=os.path.basename(filepath), width=w, height=h, alpha=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = filepath
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def height_to_normal_map(height, strength=1.0):
    """Converts a [0, 1] height map into an OpenGL tangent-space RGB normal map in [0, 1]."""
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -gx
    ny = -gy
    nz = np.ones_like(height)
    length = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx /= length
    ny /= length
    nz /= length
    return np.clip(np.stack([(nx * 0.5 + 0.5), (ny * 0.5 + 0.5), (nz * 0.5 + 0.5)], axis=-1), 0.0, 1.0)


def generate_texture_maps(tex_dir, size=1024):
    """Creates deterministic 1024x1024 wax and archival paper micro-textures."""
    os.makedirs(tex_dir, exist_ok=True)
    paths = {}

    # --- 1. Muted Golden-Yellow Hand-Dipped Wax Maps ---
    wax_h = tileable_fbm(size, [8, 16, 32, 64], seed=201301)
    wax_fine = tileable_fbm(size, [64, 128, 256], seed=201302)
    wax_combined = 0.72 * wax_h + 0.28 * wax_fine

    # Muted golden-yellow wax (calibrated against reference outer bottles — straw/mustard gold, never orange)
    base_wax_srgb = np.array([0.81, 0.74, 0.37], dtype=np.float32)
    wax_var = (wax_combined - 0.5) * 0.055
    wax_albedo = np.clip(base_wax_srgb[None, None, :] + wax_var[:, :, None], 0.0, 1.0)
    paths["wax_albedo"] = os.path.join(tex_dir, "wax_albedo_1k.png")
    save_np_png(paths["wax_albedo"], wax_albedo, "sRGB")

    # Restrained satin roughness: 0.31 to 0.45
    wax_rough = np.clip(0.31 + wax_combined * 0.14, 0.0, 1.0)
    paths["wax_roughness"] = os.path.join(tex_dir, "wax_roughness_1k.png")
    save_np_png(paths["wax_roughness"], wax_rough, "Non-Color")

    # Gentle organic hand-dipped wax micro-undulation normal map
    wax_norm = height_to_normal_map(wax_combined, strength=1.8)
    paths["wax_normal"] = os.path.join(tex_dir, "wax_normal_1k.png")
    save_np_png(paths["wax_normal"], wax_norm, "Non-Color")

    # --- 2. Warm Matte Ivory Cotton Paper Maps (Blank — No Text/Artwork) ---
    paper_macro = tileable_fbm(size, [12, 24, 48], seed=201303)
    paper_fibre = tileable_fbm(size, [96, 192, 320], seed=201304)
    y_coords = np.linspace(0, 140 * 2 * math.pi, size, endpoint=False, dtype=np.float32)
    laid_lines = (np.sin(y_coords)[:, None] * 0.5 + 0.5) * 0.12
    paper_h = 0.25 * paper_macro + 0.63 * paper_fibre + laid_lines

    base_paper_srgb = np.array([0.935, 0.918, 0.878], dtype=np.float32)
    paper_var = (paper_h - 0.5) * 0.028
    paper_albedo = np.clip(base_paper_srgb[None, None, :] + paper_var[:, :, None], 0.0, 1.0)
    paths["paper_albedo"] = os.path.join(tex_dir, "paper_albedo_1k.png")
    save_np_png(paths["paper_albedo"], paper_albedo, "sRGB")

    paper_rough = np.clip(0.82 + paper_h * 0.10, 0.0, 1.0)
    paths["paper_roughness"] = os.path.join(tex_dir, "paper_roughness_1k.png")
    save_np_png(paths["paper_roughness"], paper_rough, "Non-Color")

    paper_norm = height_to_normal_map(paper_h, strength=1.4)
    paths["paper_normal"] = os.path.join(tex_dir, "paper_normal_1k.png")
    save_np_png(paths["paper_normal"], paper_norm, "Non-Color")

    print(f"[Textures] Generated 6 tileable {size}x{size} maps in {tex_dir}")
    return paths


# =============================================================================
# Material Builders (Authentic, Restrained, GLB-Compatible)
# =============================================================================

def load_packed_image(filepath, colorspace="sRGB"):
    img = bpy.data.images.load(filepath, check_existing=True)
    img.colorspace_settings.name = colorspace
    img.pack()
    return img


def ensure_cylindrical_uv(obj):
    """Adds clean cylindrical UVs to wax/glass if absent (without modifying geometry)."""
    mesh = obj.data
    if mesh.uv_layers:
        return
    uv_layer = mesh.uv_layers.new(name="UVMap")
    zs = [v.co.z for v in mesh.vertices]
    z_min, z_max = min(zs), max(zs)
    z_span = max(z_max - z_min, 1e-5)
    for poly in mesh.polygons:
        for loop_idx in poly.loop_indices:
            v = mesh.vertices[mesh.loops[loop_idx].vertex_index].co
            u = (math.atan2(v.y, v.x) / (2.0 * math.pi)) + 0.5
            v_coord = (v.z - z_min) / z_span
            uv_layer.data[loop_idx].uv = (u, v_coord)


def build_materials_v1(tex_paths):
    # -------------------------------------------------------------------------
    # 1. Translucent Olive-Amber Burgundy Glass (KHR_materials_transmission + volume)
    # -------------------------------------------------------------------------
    mat_glass = bpy.data.materials.new("MAT_DAuvenay_Glass_OliveAmber_V1")
    mat_glass.use_nodes = True
    nt = mat_glass.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.34, 0.29, 0.085, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.042
    bsdf.inputs["IOR"].default_value = 1.52
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.88
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.52
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.25
        bsdf.inputs["Coat Roughness"].default_value = 0.02

    # Thickness-driven olive-amber absorption (luminous neck/shoulder, deep dark olive body)
    vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
    vol.inputs["Color"].default_value = (0.18, 0.145, 0.024, 1.0)
    vol.inputs["Density"].default_value = 30.0

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    # -------------------------------------------------------------------------
    # 2. Muted Golden-Yellow Hand-Dipped Wax Capsule
    # -------------------------------------------------------------------------
    mat_wax = bpy.data.materials.new("MAT_DAuvenay_Wax_GoldenYellow_V1")
    mat_wax.use_nodes = True
    nt_w = mat_wax.node_tree
    nt_w.nodes.clear()

    out_w = nt_w.nodes.new("ShaderNodeOutputMaterial")
    bsdf_w = nt_w.nodes.new("ShaderNodeBsdfPrincipled")
    if "Specular IOR Level" in bsdf_w.inputs:
        bsdf_w.inputs["Specular IOR Level"].default_value = 0.42
    if "Subsurface Weight" in bsdf_w.inputs:
        bsdf_w.inputs["Subsurface Weight"].default_value = 0.12
    if "Subsurface Radius" in bsdf_w.inputs:
        bsdf_w.inputs["Subsurface Radius"].default_value = (0.85, 0.80, 0.34)
    if "Subsurface Scale" in bsdf_w.inputs:
        bsdf_w.inputs["Subsurface Scale"].default_value = 0.0035

    tc_w = nt_w.nodes.new("ShaderNodeTexCoord")
    mp_w = nt_w.nodes.new("ShaderNodeMapping")
    mp_w.inputs["Scale"].default_value = (2.0, 2.0, 1.0)

    tex_wa = nt_w.nodes.new("ShaderNodeTexImage")
    tex_wa.image = load_packed_image(tex_paths["wax_albedo"], "sRGB")
    tex_wr = nt_w.nodes.new("ShaderNodeTexImage")
    tex_wr.image = load_packed_image(tex_paths["wax_roughness"], "Non-Color")
    tex_wn = nt_w.nodes.new("ShaderNodeTexImage")
    tex_wn.image = load_packed_image(tex_paths["wax_normal"], "Non-Color")

    nm_w = nt_w.nodes.new("ShaderNodeNormalMap")
    nm_w.inputs["Strength"].default_value = 0.14

    nt_w.links.new(tc_w.outputs["UV"], mp_w.inputs["Vector"])
    for tnode in (tex_wa, tex_wr, tex_wn):
        nt_w.links.new(mp_w.outputs["Vector"], tnode.inputs["Vector"])
    nt_w.links.new(tex_wa.outputs["Color"], bsdf_w.inputs["Base Color"])
    nt_w.links.new(tex_wr.outputs["Color"], bsdf_w.inputs["Roughness"])
    nt_w.links.new(tex_wn.outputs["Color"], nm_w.inputs["Color"])
    nt_w.links.new(nm_w.outputs["Normal"], bsdf_w.inputs["Normal"])
    nt_w.links.new(bsdf_w.outputs["BSDF"], out_w.inputs["Surface"])

    # -------------------------------------------------------------------------
    # 3. Warm Matte Ivory Cotton Paper Label (Blank Placeholder)
    # -------------------------------------------------------------------------
    mat_label = bpy.data.materials.new("MAT_DAuvenay_Label_IvoryPaper_V1")
    mat_label.use_nodes = True
    nt_l = mat_label.node_tree
    nt_l.nodes.clear()

    out_l = nt_l.nodes.new("ShaderNodeOutputMaterial")
    bsdf_l = nt_l.nodes.new("ShaderNodeBsdfPrincipled")
    if "Specular IOR Level" in bsdf_l.inputs:
        bsdf_l.inputs["Specular IOR Level"].default_value = 0.16
    if "Sheen Weight" in bsdf_l.inputs:
        bsdf_l.inputs["Sheen Weight"].default_value = 0.08
    if "Sheen Roughness" in bsdf_l.inputs:
        bsdf_l.inputs["Sheen Roughness"].default_value = 0.78

    tc_l = nt_l.nodes.new("ShaderNodeTexCoord")
    mp_l = nt_l.nodes.new("ShaderNodeMapping")
    mp_l.inputs["Scale"].default_value = (2.5, 1.5, 1.0)

    tex_la = nt_l.nodes.new("ShaderNodeTexImage")
    tex_la.image = load_packed_image(tex_paths["paper_albedo"], "sRGB")
    tex_lr = nt_l.nodes.new("ShaderNodeTexImage")
    tex_lr.image = load_packed_image(tex_paths["paper_roughness"], "Non-Color")
    tex_ln = nt_l.nodes.new("ShaderNodeTexImage")
    tex_ln.image = load_packed_image(tex_paths["paper_normal"], "Non-Color")

    nm_l = nt_l.nodes.new("ShaderNodeNormalMap")
    nm_l.inputs["Strength"].default_value = 0.24

    nt_l.links.new(tc_l.outputs["UV"], mp_l.inputs["Vector"])
    for tnode in (tex_la, tex_lr, tex_ln):
        nt_l.links.new(mp_l.outputs["Vector"], tnode.inputs["Vector"])
    nt_l.links.new(tex_la.outputs["Color"], bsdf_l.inputs["Base Color"])
    nt_l.links.new(tex_lr.outputs["Color"], bsdf_l.inputs["Roughness"])
    nt_l.links.new(tex_ln.outputs["Color"], nm_l.inputs["Color"])
    nt_l.links.new(nm_l.outputs["Normal"], bsdf_l.inputs["Normal"])
    nt_l.links.new(bsdf_l.outputs["BSDF"], out_l.inputs["Surface"])

    return {"glass": mat_glass, "wax": mat_wax, "label": mat_label}


def assign_materials_to_frozen_bottle(mats):
    mapping = {
        "Bottle_Glass_2013": mats["glass"],
        "Bottle_WaxCapsule_2013": mats["wax"],
        "Bottle_Label_Temp_2013": mats["label"],
    }
    for obj_name, mat in mapping.items():
        obj = bpy.data.objects.get(obj_name)
        if obj is None:
            raise RuntimeError(f"Expected frozen Pass 2 object missing: {obj_name}")
        if obj_name == "Bottle_WaxCapsule_2013":
            ensure_cylindrical_uv(obj)
        obj.data.materials.clear()
        obj.data.materials.append(mat)


# =============================================================================
# Cycles OptiX/CUDA/CPU Configuration
# =============================================================================

def configure_cycles_device():
    scene = bpy.context.scene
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
                print(f"[Cycles] Enabled GPU backend: {backend} ({', '.join(d.name for d in gpus)})")
                return backend
        except Exception:
            pass
    prefs.compute_device_type = "NONE"
    scene.cycles.device = "CPU"
    return "CPU"


def configure_render(width, height, samples, exposure=0.10):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    backend = configure_cycles_device()
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    if backend in ("OPTIX", "CUDA") and hasattr(scene.cycles, "denoising_use_gpu"):
        scene.cycles.denoising_use_gpu = True
    scene.cycles.max_bounces = 10
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 8
    scene.cycles.transparent_max_bounces = 4

    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = exposure


# =============================================================================
# Environment B: Neutral White/Grey Material Evaluation Studio
# =============================================================================

def get_or_create_collection(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def link_only(obj, col):
    for existing in list(obj.users_collection):
        existing.objects.unlink(obj)
    col.objects.link(obj)


def create_aimed_camera(name, loc, target_pos, lens_mm, col):
    tgt = bpy.data.objects.new(f"{name}_Target", None)
    tgt.location = target_pos
    link_only(tgt, col)
    cd = bpy.data.cameras.new(name)
    cd.lens = lens_mm
    cd.sensor_width = 36.0
    cd.clip_start = 0.01
    cd.clip_end = 50.0
    cam = bpy.data.objects.new(name, cd)
    cam.location = loc
    tr = cam.constraints.new(type="TRACK_TO")
    tr.target = tgt
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    link_only(cam, col)
    return cam


def rebuild_neutral_studio():
    """Replaces Pass 2 warm studio with a strictly neutral white/grey studio (zero warm tint)."""
    if "Studio_Review_Setup" in bpy.data.collections:
        old_col = bpy.data.collections["Studio_Review_Setup"]
        for obj in list(old_col.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(old_col)

    col_studio = get_or_create_collection("Studio_Neutral_Review")

    # Neutral light-grey matte cyclorama floor
    mat_floor = bpy.data.materials.new("MAT_Studio_NeutralGrey")
    mat_floor.use_nodes = True
    bsdf = mat_floor.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.82, 0.82, 0.82, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85

    bpy.ops.mesh.primitive_plane_add(size=6.0, location=(0.0, 0.0, 0.0))
    fl = bpy.context.active_object
    fl.name = "Studio_Neutral_Floor"
    fl.data.materials.append(mat_floor)
    link_only(fl, col_studio)

    # Strictly neutral white-grey world (no yellow/ivory color cast)
    world = bpy.data.worlds.new("World_Neutral_Studio")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.86, 0.86, 0.86, 1.0)
    bg.inputs["Strength"].default_value = 0.60

    # Soft neutral key (left-front), gentle fill (right-front), controlled rim/backlight (rear)
    lights = [
        ("Studio_Key_Neutral",  28.0, 0.70, 1.35, (1.0, 1.0, 1.0), (-0.90, -0.70, 0.45), (0.0, 0.0, 0.15)),
        ("Studio_Fill_Neutral", 12.0, 0.90, 1.30, (1.0, 1.0, 1.0), (0.95, -0.85, 0.38),  (0.0, 0.0, 0.14)),
        ("Studio_Rim_Neutral",  26.0, 0.45, 1.25, (1.0, 1.0, 1.0), (0.25,  0.85, 0.32),  (0.0, 0.0, 0.17)),
    ]
    for name, en, sx, sy, colr, loc, tgt in lights:
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = en
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.color = colr
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()
        link_only(lo, col_studio)

    # Consistent Pass 2 cameras + dedicated material inspection close-ups
    cams = {
        "front":    create_aimed_camera("Cam_Bottle_Front",        (0.0, -1.65, 0.150), (0.0, 0.0, 0.148), 85.0, col_studio),
        "3q":       create_aimed_camera("Cam_Bottle_ThreeQuarter", (0.98, -1.25, 0.34), (0.0, 0.0, 0.155), 85.0, col_studio),
        "capsule":  create_aimed_camera("Cam_Bottle_Capsule",      (0.28, -0.44, 0.298), (0.0, 0.0, 0.268), 100.0, col_studio),
        "glass":    create_aimed_camera("Cam_Bottle_GlassBody",    (0.24, -0.50, 0.200), (0.0, 0.0, 0.165), 100.0, col_studio),
        "label":    create_aimed_camera("Cam_Bottle_LabelPaper",   (0.20, -0.45, 0.068), (0.0, 0.0, 0.060), 100.0, col_studio),
        "studio_c": create_aimed_camera("Cam_Neutral_Comparison",  (-0.34, -1.52, 0.175), (0.0, 0.0, 0.148), 85.0, col_studio),
    }
    return cams


# =============================================================================
# Stage A: Standalone Bottle Material Scene + Neutral Studio Renders (1-5 & 7)
# =============================================================================

def run_standalone_material_stage(args, tex_paths):
    bpy.ops.wm.open_mainfile(filepath=args.bottle_blend)
    mats = build_materials_v1(tex_paths)
    assign_materials_to_frozen_bottle(mats)

    # Export clean standalone bottle GLB with packed 1K textures (no studio setup)
    bpy.ops.object.select_all(action="DESELECT")
    for name in ("Bottle_2013_Root", "Bottle_Glass_2013", "Bottle_WaxCapsule_2013", "Bottle_Label_Temp_2013"):
        obj = bpy.data.objects.get(name)
        if obj:
            obj.select_set(True)
    glb_path = os.path.join(args.output_dir, "bottle-2013-materials-v1.glb")
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_normals=True,
        export_texcoords=True,
        export_cameras=False,
        export_lights=False,
    )
    print(f"[Saved] {glb_path}")

    cams = rebuild_neutral_studio()
    bpy.context.scene.camera = cams["front"]
    configure_render(args.width, args.height, args.samples, exposure=0.05)

    blend_path = os.path.join(args.output_dir, "bottle_2013_materials_v1.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    print(f"[Saved] {blend_path}")

    renders = [
        ("01_bottle_front.png", cams["front"]),
        ("02_bottle_three_quarter.png", cams["3q"]),
        ("03_capsule_neck_closeup.png", cams["capsule"]),
        ("04_glass_body_closeup.png", cams["glass"]),
        ("05_label_paper_closeup.png", cams["label"]),
        ("07_neutral_studio_comparison.png", cams["studio_c"]),
    ]
    for fname, cam in renders:
        bpy.context.scene.camera = cam
        bpy.context.scene.render.filepath = os.path.join(args.output_dir, fname)
        print(f"[Render] {fname} ...")
        bpy.ops.render.render(write_still=True)


# =============================================================================
# Stage B: Original Grand Cru Gallery Evaluation (Render #6 + Integrated GLB)
# =============================================================================

def run_gallery_material_stage(args, tex_paths):
    bpy.ops.wm.open_mainfile(filepath=args.ch01_blend)
    mats = build_materials_v1(tex_paths)
    assign_materials_to_frozen_bottle(mats)

    scene = bpy.context.scene
    cam_primary = bpy.data.objects["Camera_Primary"]
    scene.camera = cam_primary
    configure_render(args.width, args.height, args.samples, exposure=0.15)

    # Preserve exact frame 1 start state for saved editable .blend
    scene.frame_set(scene.frame_start)
    blend_path = os.path.join(args.output_dir, "ch01_grand_cru_with_bottle_mat_v1.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    print(f"[Saved] {blend_path}")

    # Export integrated Chapter 01 + Material V1 bottle GLB
    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.data.objects:
        if obj.type == "MESH" or obj.name == "Bottle_2013_Root":
            obj.select_set(True)
    glb_path = os.path.join(args.output_dir, "ch01-grand-cru-with-bottle-mat-v1.glb")
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_normals=True,
        export_texcoords=True,
        export_cameras=False,
        export_lights=False,
    )
    print(f"[Saved] {glb_path}")

    # Render #6: Full bottle on original gallery pedestal at Camera_Primary Frame 150
    scene.camera = cam_primary
    scene.frame_set(scene.frame_end)
    scene.render.filepath = os.path.join(args.output_dir, "06_gallery_pedestal_f150.png")
    print("[Render] 06_gallery_pedestal_f150.png ...")
    bpy.ops.render.render(write_still=True)


def main():
    args = parse_args()
    os.makedirs(args.output_dir, exist_ok=True)
    tex_dir = os.path.join(args.output_dir, "textures")
    tex_paths = generate_texture_maps(tex_dir, size=args.tex_size)
    run_standalone_material_stage(args, tex_paths)
    run_gallery_material_stage(args, tex_paths)
    print("[Done] Chapter 01 — Bottle Material Development V1 complete.")


if __name__ == "__main__":
    main()
