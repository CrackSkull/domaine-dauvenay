"""
Domaine d'Auvenay — Chapter 01: The Grand Cru
Private Luxury Exhibition — Environment Design Exploration V1
Blender 4.5.17 LTS (Cycles OptiX / CUDA / CPU fallback)

Non-destructive exploration built directly on the locked baseline:
  - Baseline input: ch01_grand_cru_with_bottle_mat_v1.blend
  - Preserves:
      * Room dimensions (7.20 m x 8.80 m x 4.80 m)
      * Bottle geometry (locked Pass 2) & Material V1 shaders
      * Pedestal geometry (360 mm dia, 1.08 m height) & position (0.0, 1.15, 0.0)
      * Camera_Primary animation (frames 1-150) & bottle-to-camera composition
      * Left-side daylight direction (Sun_Principal_Daylight)

Produces three separate versioned scenes and 4 direct Blender renders each
(plus a 5th typography composite generated via PIL outside Blender):
  1. Variation A — Refined Chateau        (ch01_env_varA_refined_chateau.blend)
  2. Variation B — Curated Exhibition Wall (ch01_env_varB_curated_exhibition.blend)
  3. Variation C — Light and Architecture  (ch01_env_varC_light_and_architecture.blend)

Usage (headless):
  blender --background --python ch01_environment_exploration_v1.py -- \
      --baseline-blend /content/outputs_mat_v1/ch01_grand_cru_with_bottle_mat_v1.blend \
      --output-dir /content/outputs_env_v1 --samples 48 --width 1280 --height 720
"""

import argparse
import math
import os
import sys
import bpy
import numpy as np
from mathutils import Vector


# =============================================================================
# Preserved Architectural Constants (from ch01_grand_cru_blockout.py v2)
# =============================================================================

ROOM = {
    "x_min": -3.60,
    "x_max": 3.60,
    "y_min": -5.00,
    "y_max": 3.80,
    "height": 4.80,
    "wall_thick": 0.45,
}

WINDOWS = {
    "centers_y": [-2.10, 0.20, 2.50],
    "width": 1.30,
    "sill_z": 0.52,
    "top_z": 4.02,
    "mullion_w": 0.032,
    "mullion_d": 0.05,
    "transom_z": 3.15,
}

ENTRY_PIER = {
    "x_inner": 1.75,
    "y_rear": -2.70,
    "y_front": -2.30,
    "lintel_bottom": 4.02,
}


# =============================================================================
# CLI
# =============================================================================

def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []

    p = argparse.ArgumentParser(description="Chapter 01 Environment Design Exploration V1")
    p.add_argument(
        "--baseline-blend",
        default="/content/outputs_mat_v1/ch01_grand_cru_with_bottle_mat_v1.blend",
    )
    p.add_argument("--output-dir", default="/content/outputs_env_v1")
    p.add_argument("--samples", type=int, default=48)
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    p.add_argument("--tex-size", type=int, default=1024)
    p.add_argument(
        "--variations",
        nargs="+",
        default=["varA", "varB", "varC"],
        choices=["varA", "varB", "varC"],
    )
    return p.parse_args(argv)


# =============================================================================
# Procedural Tileable Limestone & Lime-Plaster Texture Synthesis (Pure NumPy)
# =============================================================================

def _tileable_fbm(size, freqs, weights, seed=42):
    """Generate a seamless tileable 2D fBm field in [0, 1] using FFT harmonics."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    y = np.linspace(0.0, 2.0 * np.pi, size, endpoint=False, dtype=np.float32)
    x = np.linspace(0.0, 2.0 * np.pi, size, endpoint=False, dtype=np.float32)
    xx, yy = np.meshgrid(x, y)

    for freq, w in zip(freqs, weights):
        # Smooth band-limited periodic noise via random Fourier modes
        layer = np.zeros((size, size), dtype=np.float32)
        n_modes = 14
        for _ in range(n_modes):
            kx = int(rng.integers(-freq, freq + 1))
            ky = int(rng.integers(-freq, freq + 1))
            if kx == 0 and ky == 0:
                kx = max(1, freq // 2)
            phase = float(rng.uniform(0.0, 2.0 * np.pi))
            amp = float(rng.uniform(0.4, 1.0))
            layer += amp * np.cos(kx * xx + ky * yy + phase)
        layer -= layer.min()
        denom = layer.max()
        if denom > 1e-6:
            layer /= denom
        acc += w * layer

    acc -= acc.min()
    denom = acc.max()
    if denom > 1e-6:
        acc /= denom
    return acc


def _srgb_to_linear(arr):
    return np.where(arr <= 0.04045, arr / 12.92, ((arr + 0.055) / 1.055) ** 2.4)


def _height_to_normal(h, strength=1.5):
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(h)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    r = (nx * inv_len) * 0.5 + 0.5
    g = (ny * inv_len) * 0.5 + 0.5
    b = (nz * inv_len) * 0.5 + 0.5
    return np.stack([r, g, b], axis=-1).astype(np.float32)


def _save_png_from_array(filepath, rgb_or_gray, is_srgb=True):
    """Save a float32 [0,1] HxW or HxWx3 numpy array as a PNG via Blender Image API."""
    h, w = rgb_or_gray.shape[:2]
    if rgb_or_gray.ndim == 2:
        rgb = np.stack([rgb_or_gray, rgb_or_gray, rgb_or_gray], axis=-1)
    else:
        rgb = rgb_or_gray

    rgb = np.clip(rgb, 0.0, 1.0)
    # Blender expects linear floats in image.pixels when saving to sRGB PNG
    out_rgb = _srgb_to_linear(rgb) if is_srgb else rgb
    rgba = np.concatenate([out_rgb, np.ones((h, w, 1), dtype=np.float32)], axis=-1)

    img = bpy.data.images.new(
        name=os.path.basename(filepath), width=w, height=h, alpha=False, float_buffer=False
    )
    img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = filepath
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def generate_stone_textures(tex_dir, size=1024):
    """Generate subtle tileable Burgundy limestone & lime-plaster maps once."""
    os.makedirs(tex_dir, exist_ok=True)
    paths = {
        "limestone_albedo": os.path.join(tex_dir, "burgundy_limestone_albedo.png"),
        "limestone_rough": os.path.join(tex_dir, "burgundy_limestone_rough.png"),
        "limestone_normal": os.path.join(tex_dir, "burgundy_limestone_normal.png"),
        "plaster_rough": os.path.join(tex_dir, "lime_plaster_rough.png"),
        "plaster_normal": os.path.join(tex_dir, "lime_plaster_normal.png"),
    }
    if all(os.path.exists(p) for p in paths.values()):
        return paths

    print(f"[TexGen] Generating {size}x{size} tileable Burgundy limestone & plaster maps...")
    rng = np.random.default_rng(2013)

    # Sedimentary limestone base: gentle broad clouding + fine mineral grain + faint horizontal bedding
    broad = _tileable_fbm(size, [2, 4, 8], [0.55, 0.30, 0.15], seed=101)
    medium = _tileable_fbm(size, [10, 18], [0.6, 0.4], seed=202)
    fine_grain = rng.normal(0.5, 0.09, (size, size)).astype(np.float32)
    # Subtle horizontal sedimentary drift (very restrained — never strongly patterned)
    y_lin = np.linspace(0.0, 2.0 * np.pi, size, endpoint=False, dtype=np.float32)
    bedding = (
        0.5
        + 0.25 * np.sin(3.0 * y_lin[:, None] + 1.2 * broad)
        + 0.15 * np.sin(7.0 * y_lin[:, None] + 0.8 * medium)
    )
    bedding = np.clip(bedding, 0.0, 1.0)

    # Bright warm ivory Burgundy limestone (calibrated to match approved Linear 0.83/0.79/0.73 = sRGB 0.92/0.90/0.87)
    # Very subtle, refined mineral variation (never blotchy or strongly patterned)
    tone = (
        0.905
        + 0.018 * (broad - 0.5)
        + 0.012 * (medium - 0.5)
        + 0.010 * (bedding - 0.5)
        + 0.014 * (fine_grain - 0.5)
    )
    # Warm ivory limestone chroma balance (sRGB ~0.922, 0.901, 0.869 -> Linear ~0.83, 0.79, 0.73)
    albedo = np.stack([
        np.clip(tone * 1.018, 0.0, 1.0),
        np.clip(tone * 0.996, 0.0, 1.0),
        np.clip(tone * 0.960, 0.0, 1.0),
    ], axis=-1).astype(np.float32)

    # Subtle limestone micro-pitting (very fine, natural honed stone)
    pits = np.clip((rng.uniform(0.0, 1.0, (size, size)).astype(np.float32) - 0.985) * 40.0, 0.0, 1.0)
    height = 0.55 * broad + 0.25 * medium + 0.15 * fine_grain - 0.12 * pits
    normal = _height_to_normal(height, strength=1.4)

    # Restrained matte-honed roughness map (base 0.65-0.82, remapped per material)
    rough = np.clip(0.72 + 0.12 * (1.0 - broad) + 0.08 * (medium - 0.5) + 0.09 * pits, 0.45, 0.95)

    _save_png_from_array(paths["limestone_albedo"], albedo, is_srgb=True)
    _save_png_from_array(paths["limestone_rough"], rough, is_srgb=False)
    _save_png_from_array(paths["limestone_normal"], normal, is_srgb=False)

    # Soft chalky lime plaster for ceiling & understated surfaces
    p_broad = _tileable_fbm(size, [2, 5, 9], [0.55, 0.30, 0.15], seed=303)
    p_fine = rng.normal(0.5, 0.06, (size, size)).astype(np.float32)
    p_height = 0.65 * p_broad + 0.35 * p_fine
    p_normal = _height_to_normal(p_height, strength=0.75)
    p_rough = np.clip(0.87 + 0.06 * (p_broad - 0.5) + 0.04 * (p_fine - 0.5), 0.78, 0.96)

    _save_png_from_array(paths["plaster_rough"], p_rough, is_srgb=False)
    _save_png_from_array(paths["plaster_normal"], p_normal, is_srgb=False)

    return paths


# =============================================================================
# Limestone & Architectural Material Builder (Box-Projected Object Coords)
# =============================================================================

def _load_image(filepath, colorspace="sRGB"):
    name = os.path.basename(filepath)
    if name in bpy.data.images:
        img = bpy.data.images[name]
    else:
        img = bpy.data.images.load(filepath)
    img.colorspace_settings.name = colorspace
    return img


def build_limestone_material(
    name,
    tex_paths,
    tint_rgb=(1.0, 0.99, 0.97),
    value_scale=1.0,
    rough_min=0.72,
    rough_max=0.84,
    normal_strength=0.12,
    mapping_scale=0.55,
    specular=0.38,
    random_var=0.025,
):
    """Create a physically plausible matte-honed Burgundy limestone material."""
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (700, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (400, 0)
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Object-space box projection so architectural boxes need zero UV stretching
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-850, 0)

    obj_info = nt.nodes.new("ShaderNodeObjectInfo")
    obj_info.location = (-850, 260)

    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (-620, 0)
    mapping.inputs["Scale"].default_value = (mapping_scale, mapping_scale, mapping_scale)
    nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

    # Albedo texture
    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.location = (-360, 220)
    tex_alb.image = _load_image(tex_paths["limestone_albedo"], "sRGB")
    tex_alb.projection = "BOX"
    tex_alb.projection_blend = 0.25
    nt.links.new(mapping.outputs["Vector"], tex_alb.inputs["Vector"])

    # Subtle per-object stone tonal variation (natural quarried block variation)
    map_rand = nt.nodes.new("ShaderNodeMapRange")
    map_rand.location = (-360, 440)
    map_rand.inputs["From Min"].default_value = 0.0
    map_rand.inputs["From Max"].default_value = 1.0
    map_rand.inputs["To Min"].default_value = value_scale * (1.0 - random_var)
    map_rand.inputs["To Max"].default_value = value_scale * (1.0 + random_var)
    nt.links.new(obj_info.outputs["Random"], map_rand.inputs["Value"])

    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.location = (-60, 240)
    hsv.inputs["Hue"].default_value = 0.5
    hsv.inputs["Saturation"].default_value = 0.96
    nt.links.new(map_rand.outputs["Result"], hsv.inputs["Value"])
    nt.links.new(tex_alb.outputs["Color"], hsv.inputs["Color"])

    mix_tint = nt.nodes.new("ShaderNodeMix")
    mix_tint.data_type = "RGBA"
    mix_tint.blend_type = "MULTIPLY"
    mix_tint.location = (160, 240)
    mix_tint.inputs["Factor"].default_value = 1.0
    mix_tint.inputs["B"].default_value = (*tint_rgb, 1.0)
    nt.links.new(hsv.outputs["Color"], mix_tint.inputs["A"])
    nt.links.new(mix_tint.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness texture remapped to restrained honed-stone range
    tex_r = nt.nodes.new("ShaderNodeTexImage")
    tex_r.location = (-360, -40)
    tex_r.image = _load_image(tex_paths["limestone_rough"], "Non-Color")
    tex_r.projection = "BOX"
    tex_r.projection_blend = 0.25
    nt.links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])

    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.location = (80, -40)
    map_r.inputs["From Min"].default_value = 0.50
    map_r.inputs["From Max"].default_value = 0.90
    map_r.inputs["To Min"].default_value = rough_min
    map_r.inputs["To Max"].default_value = rough_max
    nt.links.new(tex_r.outputs["Color"], map_r.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], bsdf.inputs["Roughness"])

    # Normal map (via bump from luminance of normal-like height or direct tangent?
    # Note: BOX projection works cleanly with Bump node using height/roughness, avoiding tangent-space seam artifacts!)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (140, -280)
    bump.inputs["Strength"].default_value = normal_strength
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(tex_r.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_plaster_material(name, tex_paths, base_rgb=(0.885, 0.858, 0.812)):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*base_rgb, 1.0)
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.28
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (0.45, 0.45, 0.45)
    nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

    tex_r = nt.nodes.new("ShaderNodeTexImage")
    tex_r.image = _load_image(tex_paths["plaster_rough"], "Non-Color")
    tex_r.projection = "BOX"
    tex_r.projection_blend = 0.3
    nt.links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])
    nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.003
    nt.links.new(tex_r.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_architectural_palette(tex_paths):
    """Upgrade the flat blockout architectural materials to subtle Burgundy limestone."""
    mats = {
        "wall_ivory": build_limestone_material(
            "MAT_Env_Wall_WarmIvoryLimestone",
            tex_paths,
            tint_rgb=(1.00, 0.995, 0.985),
            value_scale=1.00,
            rough_min=0.76,
            rough_max=0.86,
            normal_strength=0.09,
            mapping_scale=0.52,
            specular=0.35,
            random_var=0.014,
        ),
        "limestone_trim": build_limestone_material(
            "MAT_Env_Limestone_PaleCutStone",
            tex_paths,
            tint_rgb=(0.955, 0.940, 0.910),
            value_scale=0.95,
            rough_min=0.68,
            rough_max=0.78,
            normal_strength=0.12,
            mapping_scale=0.65,
            specular=0.40,
            random_var=0.016,
        ),
        "limestone_recess": build_limestone_material(
            "MAT_Env_Limestone_WarmRecess",
            tex_paths,
            tint_rgb=(0.930, 0.915, 0.885),
            value_scale=0.92,
            rough_min=0.76,
            rough_max=0.86,
            normal_strength=0.10,
            mapping_scale=0.55,
            specular=0.32,
            random_var=0.012,
        ),
        "shadow_joint": build_limestone_material(
            "MAT_Env_Limestone_ShadowJoint",
            tex_paths,
            tint_rgb=(0.76, 0.73, 0.68),
            value_scale=0.74,
            rough_min=0.84,
            rough_max=0.92,
            normal_strength=0.07,
            mapping_scale=0.80,
            specular=0.22,
            random_var=0.01,
        ),
        "floor_limestone": build_limestone_material(
            "MAT_Env_Floor_HonedBurgundyLimestone",
            tex_paths,
            tint_rgb=(0.935, 0.915, 0.880),
            value_scale=0.92,
            rough_min=0.54,
            rough_max=0.66,
            normal_strength=0.11,
            mapping_scale=0.58,
            specular=0.46,
            random_var=0.022,
        ),
        "ceiling_plaster": build_plaster_material(
            "MAT_Env_Ceiling_ChalkLimePlaster",
            tex_paths,
            base_rgb=(0.895, 0.870, 0.825),
        ),
        "pedestal_stone": build_limestone_material(
            "MAT_Env_Pedestal_FineLimestone",
            tex_paths,
            tint_rgb=(0.975, 0.960, 0.935),
            value_scale=0.97,
            rough_min=0.58,
            rough_max=0.68,
            normal_strength=0.08,
            mapping_scale=0.95,
            specular=0.42,
            random_var=0.0,
        ),
    }

    # Reassign upgraded architectural materials to preserved shell & pedestal objects
    # (NEVER touch Bottle_2013_* objects or their Material V1 shaders!)
    mat_remap = {
        "MAT_Wall_WarmIvory": mats["wall_ivory"],
        "MAT_Limestone_Trim": mats["limestone_trim"],
        "MAT_Floor_BurgundyLimestone": mats["floor_limestone"],
        "MAT_Ceiling_ChalkIvory": mats["ceiling_plaster"],
        "MAT_Pedestal_HonedLimestone": mats["pedestal_stone"],
    }

    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        if obj.name.startswith("Bottle_2013"):
            continue
        for idx, slot in enumerate(obj.material_slots):
            if slot.material and slot.material.name in mat_remap:
                obj.data.materials[idx] = mat_remap[slot.material.name]

    return mats


# =============================================================================
# Geometry Helpers
# =============================================================================

def get_or_create_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_to_collection(obj, col):
    for existing in list(obj.users_collection):
        existing.objects.unlink(obj)
    col.objects.link(obj)


def create_box(name, center, size, mat, col, bevel_width=0.002):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel_width > 0.0:
        mod = obj.modifiers.new(name="Bevel", type="BEVEL")
        mod.width = bevel_width
        mod.segments = 2
        mod.limit_method = "ANGLE"
    obj.data.materials.append(mat)
    link_to_collection(obj, col)
    return obj


def hide_objects_by_prefix(prefixes):
    for obj in list(bpy.data.objects):
        if any(obj.name.startswith(p) for p in prefixes):
            obj.hide_viewport = True
            obj.hide_render = True


def add_wall_panel_frame(prefix, plane_axis, plane_pos, u0, u1, z0, z1, frame_w, frame_d, inward_sign, mat, col):
    """
    Create a subtle proud limestone panel moulding frame (4 clean beveled bars)
    on a wall face without excessive ornamentation.
    plane_axis: 'Y' (back wall, u=X) or 'X' (right wall, u=Y).
    """
    u_mid = (u0 + u1) * 0.5
    u_len = u1 - u0
    z_mid = (z0 + z1) * 0.5
    z_len = z1 - z0
    p_pos = plane_pos + inward_sign * (frame_d * 0.5)

    if plane_axis == "Y":
        # Top & bottom rails
        create_box(f"{prefix}_Top", (u_mid, p_pos, z1 - frame_w * 0.5), (u_len, frame_d, frame_w), mat, col, 0.0025)
        create_box(f"{prefix}_Bot", (u_mid, p_pos, z0 + frame_w * 0.5), (u_len, frame_d, frame_w), mat, col, 0.0025)
        # Left & right stiles
        inner_h = z_len - 2.0 * frame_w
        create_box(f"{prefix}_L", (u0 + frame_w * 0.5, p_pos, z_mid), (frame_w, frame_d, inner_h), mat, col, 0.0025)
        create_box(f"{prefix}_R", (u1 - frame_w * 0.5, p_pos, z_mid), (frame_w, frame_d, inner_h), mat, col, 0.0025)
    else:
        create_box(f"{prefix}_Top", (p_pos, u_mid, z1 - frame_w * 0.5), (frame_d, u_len, frame_w), mat, col, 0.0025)
        create_box(f"{prefix}_Bot", (p_pos, u_mid, z0 + frame_w * 0.5), (frame_d, u_len, frame_w), mat, col, 0.0025)
        inner_h = z_len - 2.0 * frame_w
        create_box(f"{prefix}_L", (p_pos, u0 + frame_w * 0.5, z_mid), (frame_d, frame_w, inner_h), mat, col, 0.0025)
        create_box(f"{prefix}_R", (p_pos, u1 - frame_w * 0.5, z_mid), (frame_d, frame_w, inner_h), mat, col, 0.0025)


# =============================================================================
# VARIATION A — Refined Chateau
# =============================================================================

def apply_variation_a(mats):
    """
    Subtle limestone wall panel divisions, refined architectural mouldings,
    deeper stepped window reveals, restrained 3-tier cornice & baseboard,
    and natural stone surface variation.
    """
    col = get_or_create_collection("VariationA_RefinedChateau")
    x_min, x_max = ROOM["x_min"], ROOM["x_max"]
    y_min, y_max = ROOM["y_min"], ROOM["y_max"]
    h = ROOM["height"]
    pier_depth = 0.18
    bay_half_w = 1.90
    dado_z = 0.94

    # 1. Refined architectural dado rail (wrapping back piers, back bay, and right wall)
    dado_h = 0.052
    dado_d = 0.024
    # Left & right back piers (Y = y_max - pier_depth)
    pier_face_y = y_max - pier_depth
    create_box(
        "VarA_Dado_BackPier_L",
        ((-3.60 + -1.90) * 0.5, pier_face_y - dado_d * 0.5, dado_z),
        (1.70, dado_d, dado_h),
        mats["limestone_trim"],
        col,
        0.003,
    )
    create_box(
        "VarA_Dado_BackPier_R",
        ((1.90 + 3.60) * 0.5, pier_face_y - dado_d * 0.5, dado_z),
        (1.70, dado_d, dado_h),
        mats["limestone_trim"],
        col,
        0.003,
    )
    # Recessed back bay dado rail (Y = y_max)
    create_box(
        "VarA_Dado_BackBay",
        (0.0, y_max - dado_d * 0.5, dado_z),
        (bay_half_w * 2.0 - 0.02, dado_d, dado_h),
        mats["limestone_trim"],
        col,
        0.003,
    )
    # Right wall dado rail (from entry pier front to back pier)
    r_y0, r_y1 = ENTRY_PIER["y_front"], pier_face_y
    create_box(
        "VarA_Dado_RightWall",
        (x_max - dado_d * 0.5, (r_y0 + r_y1) * 0.5, dado_z),
        (dado_d, r_y1 - r_y0, dado_h),
        mats["limestone_trim"],
        col,
        0.003,
    )
    # Left window piers dado rail
    win_w = WINDOWS["width"]
    win_cs = sorted(WINDOWS["centers_y"])
    l_spans = [(-4.80, win_cs[0] - win_w * 0.5)]
    for i in range(len(win_cs) - 1):
        l_spans.append((win_cs[i] + win_w * 0.5, win_cs[i + 1] - win_w * 0.5))
    l_spans.append((win_cs[-1] + win_w * 0.5, pier_face_y))
    for i, (sy0, sy1) in enumerate(l_spans):
        if sy1 - sy0 > 0.15:
            create_box(
                f"VarA_Dado_LeftPier_{i}",
                (x_min + dado_d * 0.5, (sy0 + sy1) * 0.5, dado_z),
                (dado_d, sy1 - sy0, dado_h),
                mats["limestone_trim"],
                col,
                0.003,
            )

    # 2. Restrained limestone wall panel divisions (tall classical proportions, flat beveled stone)
    # Back piers: upper tall panel + lower dado panel on each pier
    for side, u0, u1 in [("L", -3.40, -2.10), ("R", 2.10, 3.40)]:
        add_wall_panel_frame(
            f"VarA_Panel_BackPier_{side}_Upper", "Y", pier_face_y,
            u0, u1, 1.12, 3.86, 0.044, 0.014, -1.0, mats["limestone_trim"], col
        )
        add_wall_panel_frame(
            f"VarA_Panel_BackPier_{side}_Lower", "Y", pier_face_y,
            u0, u1, 0.30, 0.80, 0.036, 0.012, -1.0, mats["limestone_trim"], col
        )
        # Subtle inner inset limestone stone slab for gentle tonal depth
        create_box(
            f"VarA_Panel_BackPier_{side}_Field",
            ((u0 + u1) * 0.5, pier_face_y - 0.004, (1.12 + 3.86) * 0.5),
            ((u1 - u0) - 0.11, 0.008, (3.86 - 1.12) - 0.11),
            mats["wall_ivory"],
            col,
            0.001,
        )

    # Central back bay: tripartite subtle limestone panel rhythm (quiet center + flanking vertical panels)
    bay_panels = [(-1.72, -0.64), (-0.54, 0.54), (0.64, 1.72)]
    for idx, (u0, u1) in enumerate(bay_panels):
        add_wall_panel_frame(
            f"VarA_Panel_BackBay_{idx}_Upper", "Y", y_max,
            u0, u1, 1.12, 3.78, 0.038, 0.013, -1.0, mats["limestone_trim"], col
        )
        add_wall_panel_frame(
            f"VarA_Panel_BackBay_{idx}_Lower", "Y", y_max,
            u0, u1, 0.30, 0.80, 0.032, 0.011, -1.0, mats["limestone_trim"], col
        )

    # Right wall: 3 tall limestone panels between entry pier and back pier
    r_panels = [(-2.05, -0.35), (-0.15, 1.55), (1.75, 3.35)]
    for idx, (u0, u1) in enumerate(r_panels):
        add_wall_panel_frame(
            f"VarA_Panel_Right_{idx}_Upper", "X", x_max,
            u0, u1, 1.12, 3.86, 0.042, 0.014, -1.0, mats["limestone_trim"], col
        )
        add_wall_panel_frame(
            f"VarA_Panel_Right_{idx}_Lower", "X", x_max,
            u0, u1, 0.30, 0.80, 0.034, 0.012, -1.0, mats["limestone_trim"], col
        )

    # 3. Deeper stepped window architrave surrounds & refined inner reveals
    sill_z, top_z = WINDOWS["sill_z"], WINDOWS["top_z"]
    mid_h = top_z - sill_z
    mid_z = sill_z + mid_h * 0.5
    for idx, wy in enumerate(win_cs):
        # Refined proud limestone architrave casing around each tall window on interior face
        arch_w = 0.085
        arch_d = 0.024
        # Left & right architrave jambs
        create_box(
            f"VarA_WinArch_L_{idx}",
            (x_min + arch_d * 0.5, wy - win_w * 0.5 - arch_w * 0.5, mid_z),
            (arch_d, arch_w, mid_h + 0.06),
            mats["limestone_trim"],
            col,
            0.003,
        )
        create_box(
            f"VarA_WinArch_R_{idx}",
            (x_min + arch_d * 0.5, wy + win_w * 0.5 + arch_w * 0.5, mid_z),
            (arch_d, arch_w, mid_h + 0.06),
            mats["limestone_trim"],
            col,
            0.003,
        )
        # Stepped architrave head lintel
        create_box(
            f"VarA_WinArch_Head_{idx}",
            (x_min + arch_d * 0.65, wy, top_z + arch_w * 0.55),
            (arch_d * 1.3, win_w + arch_w * 2.2, arch_w * 1.1),
            mats["limestone_trim"],
            col,
            0.003,
        )
        # Subtle lower sill sub-apron
        create_box(
            f"VarA_WinSill_Sub_{idx}",
            (x_min + 0.024, wy, sill_z - 0.062),
            (0.048, win_w + arch_w * 1.8, 0.036),
            mats["limestone_trim"],
            col,
            0.003,
        )

    # 4. Refined 3rd-tier cornice frieze moulding & subtle back-bay architrave crown
    frieze_z = h - 0.335
    frieze_h = 0.034
    frieze_d = 0.026
    create_box(
        "VarA_Cornice_Frieze_Back",
        (0.0, pier_face_y - frieze_d * 0.5, frieze_z),
        (ROOM["x_max"] - ROOM["x_min"], frieze_d, frieze_h),
        mats["limestone_trim"],
        col,
        0.002,
    )
    create_box(
        "VarA_Cornice_Frieze_Left",
        (x_min + frieze_d * 0.5, (y_min + y_max) * 0.5, frieze_z),
        (frieze_d, y_max - y_min, frieze_h),
        mats["limestone_trim"],
        col,
        0.002,
    )
    create_box(
        "VarA_Cornice_Frieze_Right",
        (x_max - frieze_d * 0.5, (y_min + y_max) * 0.5, frieze_z),
        (frieze_d, y_max - y_min, frieze_h),
        mats["limestone_trim"],
        col,
        0.002,
    )

    # Refined upper cap on existing baseboards for a crisp 3-tier chateau plinth
    bb_cap_z = 0.198
    create_box(
        "VarA_BaseCap_BackPier_L",
        ((-3.60 + -1.90) * 0.5, pier_face_y - 0.016, bb_cap_z),
        (1.70, 0.032, 0.020),
        mats["limestone_trim"],
        col,
        0.002,
    )
    create_box(
        "VarA_BaseCap_BackPier_R",
        ((1.90 + 3.60) * 0.5, pier_face_y - 0.016, bb_cap_z),
        (1.70, 0.032, 0.020),
        mats["limestone_trim"],
        col,
        0.002,
    )
    create_box(
        "VarA_BaseCap_BackBay",
        (0.0, y_max - 0.016, bb_cap_z),
        (bay_half_w * 2.0, 0.032, 0.020),
        mats["limestone_trim"],
        col,
        0.002,
    )


# =============================================================================
# VARIATION B — Curated Exhibition Wall
# =============================================================================

def apply_variation_b(mats):
    """
    Quiet, museum-like layered recessed limestone exhibition wall behind the
    pedestal. Widened, serene architectural framing anchors the bottle in both
    the frontal composition and Camera_Primary Frame 150 while preserving calm
    negative space on the right for Chapter 01 typography.
    """
    col = get_or_create_collection("VariationB_CuratedExhibition")
    x_min, x_max = ROOM["x_min"], ROOM["x_max"]
    y_max = ROOM["y_max"]
    h = ROOM["height"]

    # Hide only the old blockout back-wall piers/lintel/reveals/back-baseboards so we can
    # construct the refined layered exhibition wall non-destructively at the exact same room boundary
    hide_objects_by_prefix([
        "Wall_Back_Pier_",
        "Wall_Back_Lintel",
        "Wall_Back_Bay_Reveal_",
        "Baseboard_Back_",
    ])

    # Layer 1 (Outer architectural surround piers, Y = y_max - 0.22):
    # Flanking monolithic limestone piers framing a broad 5.60 m exhibition bay (X in [-2.80, +2.80])
    # Note: In Camera_Primary Frame 150, bottle projects to X ~ -2.51 on Y=3.80, so X=-2.80 places
    # the crisp vertical architectural reveal just left of the bottle, framing it with museum poise,
    # while X in [-1.90, +0.50] remains wide, calm pale limestone for Chapter 01 typography!
    outer_d = 0.22
    bay_hw = 2.80
    lintel_b = 4.08
    flank_w = x_max - bay_hw  # 0.80 m each side

    create_box(
        "VarB_OuterPier_L",
        (x_min + flank_w * 0.5, y_max - outer_d * 0.5, h * 0.5),
        (flank_w, outer_d, h),
        mats["wall_ivory"],
        col,
        0.003,
    )
    create_box(
        "VarB_OuterPier_R",
        (x_max - flank_w * 0.5, y_max - outer_d * 0.5, h * 0.5),
        (flank_w, outer_d, h),
        mats["wall_ivory"],
        col,
        0.003,
    )
    create_box(
        "VarB_OuterLintel",
        (0.0, y_max - outer_d * 0.5, lintel_b + (h - lintel_b) * 0.5),
        (bay_hw * 2.0, outer_d, h - lintel_b),
        mats["wall_ivory"],
        col,
        0.003,
    )

    # Layer 2 (Secondary stepped limestone reveal frame, Y = y_max - 0.12):
    # Creates a gentle 100 mm stepped shadow transition into the exhibition field
    step_d = 0.12
    step_w = 0.22
    inner_hw = bay_hw - step_w  # 2.58 m
    inner_top = 3.86

    create_box(
        "VarB_StepReveal_L",
        (-bay_hw + step_w * 0.5, y_max - step_d * 0.5, lintel_b * 0.5),
        (step_w, step_d, lintel_b),
        mats["limestone_trim"],
        col,
        0.003,
    )
    create_box(
        "VarB_StepReveal_R",
        (bay_hw - step_w * 0.5, y_max - step_d * 0.5, lintel_b * 0.5),
        (step_w, step_d, lintel_b),
        mats["limestone_trim"],
        col,
        0.003,
    )
    create_box(
        "VarB_StepReveal_Top",
        (0.0, y_max - step_d * 0.5, inner_top + (lintel_b - inner_top) * 0.5),
        (inner_hw * 2.0, step_d, lintel_b - inner_top),
        mats["limestone_trim"],
        col,
        0.003,
    )

    # Layer 3 (Calm recessed exhibition limestone plane with subtle monolithic ashlar rhythm):
    # Mounted slightly proud of Wall_Back_Main (Y = y_max - 0.035) with crisp 10 mm architectural shadow joints.
    # Four serene full-height monolithic stone slabs (no cabinet shelves, no niche boxiness).
    slab_d = 0.035
    slab_h = inner_top - 0.24  # Sits above a quiet 240 mm monolithic stone datum plinth
    slab_z = 0.24 + slab_h * 0.5
    joint = 0.010

    # Recessed dark-stone backing strip so shadow joints read cleanly
    create_box(
        "VarB_ShadowBacking",
        (0.0, y_max - 0.008, inner_top * 0.5),
        (inner_hw * 2.0, 0.016, inner_top),
        mats["shadow_joint"],
        col,
        0.0,
    )

    # 3 broad, tranquil vertical limestone monoliths:
    # Left monolith [-2.56, -1.05] frames the bottle in Camera_Primary Frame 150 cleanly;
    # Center monolith [-1.04, +1.04] anchors the bottle in the frontal room view AND provides
    # an uninterrupted serene stone backdrop behind the right-hand Chapter 01 typography!
    # Right monolith [+1.05, +2.56] balances the symmetry.
    monoliths = [
        ("L", -inner_hw + 0.012, -1.055, mats["limestone_recess"]),
        ("C", -1.045, 1.045, mats["limestone_trim"]),
        ("R", 1.055, inner_hw - 0.012, mats["limestone_recess"]),
    ]
    for tag, x0, x1, mat in monoliths:
        create_box(
            f"VarB_ExhibitionSlab_{tag}",
            ((x0 + x1) * 0.5, y_max - slab_d * 0.5 - 0.012, slab_z),
            (x1 - x0, slab_d, slab_h - joint),
            mat,
            col,
            0.0025,
        )

    # Subtle architectural datum plinth along the base of the back wall (225 mm high, flush shadow gap)
    plinth_h = 0.225
    create_box(
        "VarB_DatumPlinth_Center",
        (0.0, y_max - 0.065, plinth_h * 0.5),
        (inner_hw * 2.0 - 0.01, 0.13, plinth_h),
        mats["limestone_trim"],
        col,
        0.003,
    )
    create_box(
        "VarB_DatumPlinth_PierL",
        (x_min + flank_w * 0.5, y_max - outer_d - 0.012, plinth_h * 0.5),
        (flank_w, 0.024, plinth_h),
        mats["limestone_trim"],
        col,
        0.002,
    )
    create_box(
        "VarB_DatumPlinth_PierR",
        (x_max - flank_w * 0.5, y_max - outer_d - 0.012, plinth_h * 0.5),
        (flank_w, 0.024, plinth_h),
        mats["limestone_trim"],
        col,
        0.002,
    )

    # Fine shadow-reveal architectural trim framing the inner exhibition plane (18 mm recessed reveal)
    create_box(
        "VarB_ShadowReveal_Top",
        (0.0, y_max - step_d + 0.015, inner_top - 0.008),
        (inner_hw * 2.0, 0.03, 0.016),
        mats["shadow_joint"],
        col,
        0.0,
    )

    # Quiet architectural alignment on right wall: two subtle hairline vertical stone joints
    for idx, jy in enumerate([-0.30, 1.80]):
        create_box(
            f"VarB_RightWall_Joint_{idx}",
            (x_max - 0.004, jy, h * 0.5),
            (0.008, 0.008, h - 0.50),
            mats["shadow_joint"],
            col,
            0.0,
        )


# =============================================================================
# VARIATION C — Light and Architecture
# =============================================================================

def apply_variation_c(mats):
    """
    Restrained, ultra-calm architectural detailing paired with sculpted natural
    daylight: authentic tall Burgundian French-window muntin subdivisions and
    deeper exterior stone reveals cast crisp, poetic diagonal shadow patterns
    across the limestone floor and back wall. Subtle warm floor-bounce fill
    enhances architectural depth without washing out contrast.
    """
    col = get_or_create_collection("VariationC_LightAndArchitecture")
    x_min = ROOM["x_min"]
    wt = ROOM["wall_thick"]
    win_w, sill_z, top_z = WINDOWS["width"], WINDOWS["sill_z"], WINDOWS["top_z"]
    win_cs = sorted(WINDOWS["centers_y"])
    mid_h = top_z - sill_z
    mid_z = sill_z + mid_h * 0.5

    # Reuse the existing bronze window material for authentic slender French muntin bars
    mat_bronze = bpy.data.materials.get("MAT_Window_MutedBronze") or mats["shadow_joint"]

    frame_x = x_min - wt * 0.66
    md = 0.042
    bar_w = 0.024  # Delicate 24 mm French casement muntin bars

    for idx, wy in enumerate(win_cs):
        # 1. Refined French casement horizontal muntin bars (at Z = 1.48 m and Z = 2.32 m)
        #    in addition to existing transom at 3.15 m — creates graceful rhythmic daylight
        #    lattices across the limestone floor & wall as the camera glides from f=1 to f=150
        for j, mz in enumerate([1.48, 2.32]):
            create_box(
                f"VarC_Window_MuntinH_{idx}_{j}",
                (frame_x, wy, mz),
                (md, win_w - 0.04, bar_w),
                mat_bronze,
                col,
                0.001,
            )

        # 2. Deeper exterior limestone reveal cheek & stone lintel hood outside X = x_min - wt
        #    (extends 0.22 m outward — zero change to interior room dimensions!)
        #    Sharpens and elongates the architectural diagonal shadow framing on the floor.
        ext_d = 0.22
        ext_x = x_min - wt - ext_d * 0.5
        create_box(
            f"VarC_ExtReveal_L_{idx}",
            (ext_x, wy - win_w * 0.5 - 0.09, mid_z),
            (ext_d, 0.18, mid_h + 0.24),
            mats["limestone_trim"],
            col,
            0.003,
        )
        create_box(
            f"VarC_ExtReveal_R_{idx}",
            (ext_x, wy + win_w * 0.5 + 0.09, mid_z),
            (ext_d, 0.18, mid_h + 0.24),
            mats["limestone_trim"],
            col,
            0.003,
        )
        create_box(
            f"VarC_ExtReveal_Top_{idx}",
            (ext_x, wy, top_z + 0.10),
            (ext_d, win_w + 0.36, 0.20),
            mats["limestone_trim"],
            col,
            0.003,
        )

    # 3. Restrained horizontal stone course lines (subtle 5 mm shadow grooves on back focal wall)
    #    giving the diagonal sunlight crisp micro-edges to graze across
    for idx, cz in enumerate([1.20, 2.40, 3.60]):
        create_box(
            f"VarC_BackWall_Course_{idx}",
            (0.0, ROOM["y_max"] - 0.003, cz),
            (3.76, 0.006, 0.005),
            mats["shadow_joint"],
            col,
            0.0,
        )

    # 4. Sculpted natural daylight tuning (PRESERVES exact Sun_Principal_Daylight direction!)
    sun = bpy.data.objects.get("Sun_Principal_Daylight")
    if sun and sun.data:
        # Tighter solar disc angle (1.35 deg vs 2.2 deg) for cleaner architectural window shadows
        sun.data.angle = math.radians(1.35)
        sun.data.energy = 6.8
        sun.data.color = (1.0, 0.948, 0.870)

    # Slightly restrain cool ambient sky fill so sunlit limestone vs shaded limestone has poetic contrast
    world = bpy.context.scene.world
    if world and world.use_nodes:
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.88, 0.91, 0.96, 1.0)
            bg.inputs["Strength"].default_value = 0.78

    # Subtle physically grounded warm limestone floor-bounce light (simulates sunlight bouncing off
    # the sunlit Burgundy floor slabs onto the shaded ceiling and back limestone architecture)
    bounce_data = bpy.data.lights.new(name="VarC_Limestone_FloorBounce", type="AREA")
    bounce_data.shape = "RECTANGLE"
    bounce_data.size = 2.6
    bounce_data.size_y = 4.2
    bounce_data.energy = 26.0
    bounce_data.color = (1.0, 0.935, 0.845)
    bounce_obj = bpy.data.objects.new(name="VarC_Limestone_FloorBounce", object_data=bounce_data)
    bounce_obj.location = (-1.10, 0.55, 0.04)
    bounce_obj.rotation_euler = (math.radians(180.0), 0.0, 0.0)  # Points upward from sunlit floor
    # Invisible to camera & specular reflections so it never creates artificial glare on the bottle
    bounce_obj.visible_camera = False
    bounce_obj.visible_glossy = False
    link_to_collection(bounce_obj, col)


# =============================================================================
# Standardized Evaluation Cameras (Identical Across Variations A, B, C)
# =============================================================================

def _aim_camera(cam_obj, target_pt):
    direction = Vector(target_pt) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def _create_eval_camera(name, location, target, lens, col):
    cam_data = bpy.data.cameras.new(name=name)
    cam_data.lens = lens
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 100.0
    cam_obj = bpy.data.objects.new(name=name, object_data=cam_data)
    cam_obj.location = Vector(location)
    _aim_camera(cam_obj, target)
    link_to_collection(cam_obj, col)
    return cam_obj


def setup_eval_cameras():
    col = get_or_create_collection("EnvEval_Cameras")
    cams = {
        "frontal_room": _create_eval_camera(
            "Cam_Env_01_FrontalRoom",
            location=(0.0, -3.55, 1.58),
            target=(0.0, 1.80, 1.52),
            lens=28.0,
            col=col,
        ),
        "three_quarter_arch": _create_eval_camera(
            "Cam_Env_03_ThreeQuarterArch",
            location=(2.45, -1.95, 1.68),
            target=(-0.85, 1.75, 1.55),
            lens=32.0,
            col=col,
        ),
        "stone_detail_closeup": _create_eval_camera(
            "Cam_Env_04_StoneDetailCloseup",
            location=(-0.80, 1.70, 1.62),
            target=(-2.35, 3.70, 1.52),
            lens=55.0,
            col=col,
        ),
    }
    return cams


# =============================================================================
# Render Configuration (Cycles OptiX / CUDA / CPU)
# =============================================================================

def configure_cycles(scene, width, height, samples):
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 8
    scene.cycles.transparent_max_bounces = 8

    # Preserve AgX Base Contrast +0.15 exposure from approved baseline
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.15

    # Enable OptiX / CUDA GPU if available
    prefs = bpy.context.preferences.addons["cycles"].preferences
    device_set = False
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == backend]
            if gpus:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = "GPU"
                device_set = True
                print(f"[Cycles] Using {backend} GPU: {[d.name for d in gpus]}")
                break
        except Exception:
            continue
    if not device_set:
        scene.cycles.device = "CPU"
        print("[Cycles] Fallback to CPU")


# =============================================================================
# Main Execution per Variation
# =============================================================================

VARIATION_META = {
    "varA": ("varA-refined-chateau", "ch01_env_varA_refined_chateau.blend", apply_variation_a),
    "varB": ("varB-curated-exhibition", "ch01_env_varB_curated_exhibition.blend", apply_variation_b),
    "varC": ("varC-light-and-architecture", "ch01_env_varC_light_and_architecture.blend", apply_variation_c),
}


def run_variation(var_key, args, tex_paths):
    folder_name, blend_name, apply_fn = VARIATION_META[var_key]
    out_var_dir = os.path.join(args.output_dir, folder_name)
    os.makedirs(out_var_dir, exist_ok=True)

    print(f"\n============================================================")
    print(f"[Env V1] Building {var_key} -> {folder_name}")
    print(f"============================================================")

    # Freshly reload the locked baseline .blend so variations are 100% isolated
    bpy.ops.wm.open_mainfile(filepath=args.baseline_blend)
    scene = bpy.context.scene

    # Upgrade architectural materials to subtle Burgundy limestone (bottle untouched)
    mats = build_architectural_palette(tex_paths)

    # Apply variation-specific architectural / lighting refinements
    apply_fn(mats)

    # Add standardized evaluation cameras
    eval_cams = setup_eval_cameras()
    primary_cam = bpy.data.objects.get("Camera_Primary")
    if primary_cam is None:
        raise RuntimeError("Camera_Primary missing from baseline blend!")

    configure_cycles(scene, args.width, args.height, args.samples)

    # Pack generated textures and save standalone editable .blend
    bpy.ops.file.pack_all()
    blend_path = os.path.join(args.output_dir, blend_name)
    scene.camera = primary_cam
    scene.frame_set(150)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[Saved] {blend_path} ({os.path.getsize(blend_path) // 1024} KB)")

    # Render the 4 Blender deliverables (identical cameras across all variations)
    render_jobs = [
        ("01_frontal_room.png", eval_cams["frontal_room"], 150),
        ("02_primary_final_f150.png", primary_cam, 150),
        ("03_three_quarter_arch.png", eval_cams["three_quarter_arch"], 150),
        ("04_stone_detail_closeup.png", eval_cams["stone_detail_closeup"], 150),
    ]
    for filename, cam_obj, frame in render_jobs:
        scene.camera = cam_obj
        scene.frame_set(frame)
        scene.render.filepath = os.path.join(out_var_dir, filename)
        print(f"[Render] {folder_name}/{filename} (cam={cam_obj.name}, f={frame})...")
        bpy.ops.render.render(write_still=True)


def main():
    args = parse_args()
    os.makedirs(args.output_dir, exist_ok=True)
    tex_dir = os.path.join(args.output_dir, "_textures")
    tex_paths = generate_stone_textures(tex_dir, size=args.tex_size)

    for var_key in args.variations:
        run_variation(var_key, args, tex_paths)

    print("\n[Env V1] All requested variations completed successfully.")


if __name__ == "__main__":
    main()
