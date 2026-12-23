"""
Domaine d'Auvenay — Chapter 01: The Grand Cru
Private Luxury Exhibition — Environment Refinement V2 (Approved Hybrid)
Blender 4.5.17 LTS (Cycles OptiX / CUDA / CPU fallback)

Approved Hybrid Direction:
  - Variation B (Curated Exhibition Wall)  : Primary architectural foundation
    * Layered recessed limestone exhibition wall (5.60 m architectural bay,
      stepped pale cut-stone surround, three monolithic full-height limestone
      slabs with 10 mm shadow joints strategically placed at X = +/-2.02 m so
      the central 4.04 m monolith leaves a completely uninterrupted negative
      space behind Chapter 01 typography in Camera_Primary Frame 150).
  - Variation C (Light and Architecture)   : Primary daylight & shadow direction
    * Tall Burgundian French casement windows with slender 24 mm muted-bronze
      muntins (Z = 1.72 m, 2.48 m, 3.15 m) and deeper exterior stone reveals
      (+0.22 m outward) casting sculpted diagonal shadows across the floor and
      upper walls without intersecting the right-hand typography zone.
    * Preserved left-side Sun_Principal_Daylight direction with refined 1.55 deg
      softness, bright ambient fill (0.82), and warm limestone floor-bounce light.
  - Variation A (Refined Chateau)          : Selective classical detailing
    * Restrained stepped limestone window architrave surrounds & sill sub-aprons,
      delicate 3-tier cornice frieze band, and refined baseboard plinth caps.
    * Zero decorative panelling, zero dado rails, zero gold accents.

Preserves:
  - Room dimensions (7.20 m x 8.80 m x 4.80 m)
  - Locked Pass 2 bottle geometry & Material V1 shaders
  - Pedestal geometry (360 mm dia, 1.08 m height) & position (0.0, 1.15, 0.0)
  - Camera_Primary animation (frames 1-150) & bottle-to-camera composition
  - Exact evaluation cameras from Environment Exploration V1 for fair comparison

Usage (headless):
  blender --background --python ch01_environment_refinement_v2.py -- \
      --baseline-blend /content/outputs_mat_v1/ch01_grand_cru_with_bottle_mat_v1.blend \
      --output-dir /content/outputs_env_v2 --samples 64 --width 1280 --height 720
"""

import argparse
import math
import os
import sys
import bpy
import numpy as np
from mathutils import Vector


# =============================================================================
# Preserved Architectural Constants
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


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []

    p = argparse.ArgumentParser(description="Chapter 01 Environment Refinement V2 (Hybrid)")
    p.add_argument(
        "--baseline-blend",
        default="/content/outputs_mat_v1/ch01_grand_cru_with_bottle_mat_v1.blend",
    )
    p.add_argument("--output-dir", default="/content/outputs_env_v2")
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    p.add_argument("--tex-size", type=int, default=1024)
    return p.parse_args(argv)


# =============================================================================
# Procedural Tileable Burgundy Limestone & Chalky Lime Plaster Maps (Pure NumPy)
# =============================================================================

def _tileable_fbm(size, freqs, weights, seed=42):
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    y = np.linspace(0.0, 2.0 * np.pi, size, endpoint=False, dtype=np.float32)
    x = np.linspace(0.0, 2.0 * np.pi, size, endpoint=False, dtype=np.float32)
    xx, yy = np.meshgrid(x, y)

    for freq, w in zip(freqs, weights):
        layer = np.zeros((size, size), dtype=np.float32)
        for _ in range(14):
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


def _save_png_from_array(filepath, rgb_or_gray, is_srgb=True):
    h, w = rgb_or_gray.shape[:2]
    rgb = np.stack([rgb_or_gray] * 3, axis=-1) if rgb_or_gray.ndim == 2 else rgb_or_gray
    rgb = np.clip(rgb, 0.0, 1.0)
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
    os.makedirs(tex_dir, exist_ok=True)
    paths = {
        "limestone_albedo": os.path.join(tex_dir, "burgundy_limestone_v2_albedo.png"),
        "limestone_rough": os.path.join(tex_dir, "burgundy_limestone_v2_rough.png"),
        "limestone_height": os.path.join(tex_dir, "burgundy_limestone_v2_height.png"),
        "plaster_rough": os.path.join(tex_dir, "lime_plaster_v2_rough.png"),
    }
    if all(os.path.exists(p) for p in paths.values()):
        return paths

    print(f"[TexGen] Generating {size}x{size} refined Burgundy limestone & chalky lime-plaster maps...")
    rng = np.random.default_rng(201302)

    broad = _tileable_fbm(size, [2, 4, 8], [0.55, 0.30, 0.15], seed=107)
    medium = _tileable_fbm(size, [10, 18], [0.60, 0.40], seed=211)
    fine_grain = rng.normal(0.5, 0.085, (size, size)).astype(np.float32)

    # Subtle sedimentary horizontal bedding characteristic of honed Burgundy limestone
    y_lin = np.linspace(0.0, 2.0 * np.pi, size, endpoint=False, dtype=np.float32)
    bedding = np.clip(
        0.5 + 0.24 * np.sin(3.0 * y_lin[:, None] + 1.1 * broad)
        + 0.14 * np.sin(7.0 * y_lin[:, None] + 0.75 * medium),
        0.0,
        1.0,
    )

    # Bright warm ivory Burgundy limestone calibrated to Linear (0.83, 0.79, 0.73) = sRGB (0.922, 0.901, 0.869)
    tone = (
        0.906
        + 0.016 * (broad - 0.5)
        + 0.011 * (medium - 0.5)
        + 0.009 * (bedding - 0.5)
        + 0.013 * (fine_grain - 0.5)
    )
    albedo = np.stack([
        np.clip(tone * 1.018, 0.0, 1.0),
        np.clip(tone * 0.996, 0.0, 1.0),
        np.clip(tone * 0.960, 0.0, 1.0),
    ], axis=-1).astype(np.float32)

    # Delicate honed stone micro-pores
    pits = np.clip((rng.uniform(0.0, 1.0, (size, size)).astype(np.float32) - 0.986) * 42.0, 0.0, 1.0)
    height = np.clip(0.52 * broad + 0.26 * medium + 0.22 * fine_grain - 0.16 * pits, 0.0, 1.0)
    rough = np.clip(0.72 + 0.11 * (1.0 - broad) + 0.07 * (medium - 0.5) + 0.10 * pits, 0.45, 0.95)

    _save_png_from_array(paths["limestone_albedo"], albedo, is_srgb=True)
    _save_png_from_array(paths["limestone_rough"], rough, is_srgb=False)
    _save_png_from_array(paths["limestone_height"], height, is_srgb=False)

    # Chalky matte lime plaster
    p_broad = _tileable_fbm(size, [2, 5, 9], [0.55, 0.30, 0.15], seed=317)
    p_fine = rng.normal(0.5, 0.06, (size, size)).astype(np.float32)
    p_rough = np.clip(0.88 + 0.05 * (p_broad - 0.5) + 0.04 * (p_fine - 0.5), 0.80, 0.96)
    _save_png_from_array(paths["plaster_rough"], p_rough, is_srgb=False)

    return paths


# =============================================================================
# Refined Limestone & Lime-Plaster Material Palette
# =============================================================================

def _load_image(filepath, colorspace="sRGB"):
    name = os.path.basename(filepath)
    img = bpy.data.images[name] if name in bpy.data.images else bpy.data.images.load(filepath)
    img.colorspace_settings.name = colorspace
    return img


def build_limestone_material(
    name,
    tex_paths,
    tint_rgb=(1.00, 0.995, 0.985),
    value_scale=1.00,
    rough_min=0.76,
    rough_max=0.86,
    bump_strength=0.09,
    mapping_scale=0.52,
    specular=0.35,
    random_var=0.014,
):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    obj_info = nt.nodes.new("ShaderNodeObjectInfo")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (mapping_scale, mapping_scale, mapping_scale)
    nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

    # Albedo
    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.image = _load_image(tex_paths["limestone_albedo"], "sRGB")
    tex_alb.projection = "BOX"
    tex_alb.projection_blend = 0.25
    nt.links.new(mapping.outputs["Vector"], tex_alb.inputs["Vector"])

    # Subtle per-block tonal variation
    map_rand = nt.nodes.new("ShaderNodeMapRange")
    map_rand.inputs["From Min"].default_value = 0.0
    map_rand.inputs["From Max"].default_value = 1.0
    map_rand.inputs["To Min"].default_value = value_scale * (1.0 - random_var)
    map_rand.inputs["To Max"].default_value = value_scale * (1.0 + random_var)
    nt.links.new(obj_info.outputs["Random"], map_rand.inputs["Value"])

    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Hue"].default_value = 0.5
    hsv.inputs["Saturation"].default_value = 0.96
    nt.links.new(map_rand.outputs["Result"], hsv.inputs["Value"])
    nt.links.new(tex_alb.outputs["Color"], hsv.inputs["Color"])

    mix_tint = nt.nodes.new("ShaderNodeMix")
    mix_tint.data_type = "RGBA"
    mix_tint.blend_type = "MULTIPLY"
    mix_tint.inputs["Factor"].default_value = 1.0
    mix_tint.inputs["B"].default_value = (*tint_rgb, 1.0)
    nt.links.new(hsv.outputs["Color"], mix_tint.inputs["A"])
    nt.links.new(mix_tint.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness
    tex_r = nt.nodes.new("ShaderNodeTexImage")
    tex_r.image = _load_image(tex_paths["limestone_rough"], "Non-Color")
    tex_r.projection = "BOX"
    tex_r.projection_blend = 0.25
    nt.links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])

    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.inputs["From Min"].default_value = 0.50
    map_r.inputs["From Max"].default_value = 0.90
    map_r.inputs["To Min"].default_value = rough_min
    map_r.inputs["To Max"].default_value = rough_max
    nt.links.new(tex_r.outputs["Color"], map_r.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], bsdf.inputs["Roughness"])

    # Delicate mineral micro-relief from dedicated height map
    tex_h = nt.nodes.new("ShaderNodeTexImage")
    tex_h.image = _load_image(tex_paths["limestone_height"], "Non-Color")
    tex_h.projection = "BOX"
    tex_h.projection_blend = 0.25
    nt.links.new(mapping.outputs["Vector"], tex_h.inputs["Vector"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.0035
    nt.links.new(tex_h.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_plaster_material(name, tex_paths, base_rgb=(0.895, 0.870, 0.828)):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*base_rgb, 1.0)
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.26
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (0.45, 0.45, 0.45)
    nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

    tex_r = nt.nodes.new("ShaderNodeTexImage")
    tex_r.image = _load_image(tex_paths["plaster_rough"], "Non-Color")
    tex_r.projection = "BOX"
    tex_r.projection_blend = 0.30
    nt.links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])
    nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.055
    bump.inputs["Distance"].default_value = 0.003
    nt.links.new(tex_r.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_architectural_palette(tex_paths):
    mats = {
        "wall_ivory": build_limestone_material(
            "MAT_EnvV2_Wall_WarmIvoryLimestone",
            tex_paths,
            tint_rgb=(1.00, 0.996, 0.986),
            value_scale=1.00,
            rough_min=0.77,
            rough_max=0.87,
            bump_strength=0.085,
            mapping_scale=0.52,
            specular=0.34,
            random_var=0.012,
        ),
        "limestone_trim": build_limestone_material(
            "MAT_EnvV2_Limestone_PaleCutStone",
            tex_paths,
            tint_rgb=(0.958, 0.944, 0.916),
            value_scale=0.955,
            rough_min=0.68,
            rough_max=0.78,
            bump_strength=0.115,
            mapping_scale=0.66,
            specular=0.39,
            random_var=0.015,
        ),
        "limestone_recess": build_limestone_material(
            "MAT_EnvV2_Limestone_ExhibitionRecess",
            tex_paths,
            tint_rgb=(0.938, 0.924, 0.896),
            value_scale=0.930,
            rough_min=0.76,
            rough_max=0.86,
            bump_strength=0.095,
            mapping_scale=0.56,
            specular=0.32,
            random_var=0.010,
        ),
        "shadow_joint": build_limestone_material(
            "MAT_EnvV2_Limestone_ShadowJoint",
            tex_paths,
            tint_rgb=(0.76, 0.73, 0.68),
            value_scale=0.74,
            rough_min=0.85,
            rough_max=0.93,
            bump_strength=0.06,
            mapping_scale=0.80,
            specular=0.22,
            random_var=0.008,
        ),
        "floor_limestone": build_limestone_material(
            "MAT_EnvV2_Floor_HonedBurgundyLimestone",
            tex_paths,
            tint_rgb=(0.936, 0.916, 0.882),
            value_scale=0.922,
            rough_min=0.55,
            rough_max=0.67,
            bump_strength=0.105,
            mapping_scale=0.58,
            specular=0.44,
            random_var=0.022,
        ),
        "ceiling_plaster": build_plaster_material(
            "MAT_EnvV2_Ceiling_ChalkyLimePlaster",
            tex_paths,
            base_rgb=(0.898, 0.874, 0.832),
        ),
        "pedestal_stone": build_limestone_material(
            "MAT_EnvV2_Pedestal_HonedLimestone",
            tex_paths,
            tint_rgb=(0.978, 0.962, 0.938),
            value_scale=0.972,
            rough_min=0.58,
            rough_max=0.68,
            bump_strength=0.075,
            mapping_scale=0.95,
            specular=0.41,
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
        if obj.type != "MESH" or obj.name.startswith("Bottle_2013"):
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
    (bpy.context.scene.collection if parent is None else parent).children.link(col)
    return col


def link_to_collection(obj, col):
    for existing in list(obj.users_collection):
        existing.objects.unlink(obj)
    col.objects.link(obj)


def create_box(name, center, size, mat, col, bevel_width=0.0025):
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


# =============================================================================
# Build Hybrid Environment V2 (Var B Foundation + Var C Light + Var A Accents)
# =============================================================================

def apply_hybrid_v2(mats):
    col_arch = get_or_create_collection("EnvV2_HybridArchitecture")
    col_light = get_or_create_collection("EnvV2_DaylightRefinement")

    x_min, x_max = ROOM["x_min"], ROOM["x_max"]
    y_min, y_max = ROOM["y_min"], ROOM["y_max"]
    h, wt = ROOM["height"], ROOM["wall_thick"]

    # -------------------------------------------------------------------------
    # 1. VARIATION B FOUNDATION — Refined Layered Recessed Exhibition Wall
    # -------------------------------------------------------------------------
    hide_objects_by_prefix([
        "Wall_Back_Pier_",
        "Wall_Back_Lintel",
        "Wall_Back_Bay_Reveal_",
        "Baseboard_Back_",
    ])

    outer_d = 0.22
    bay_hw = 2.80      # 5.60 m architectural exhibition bay
    lintel_b = 4.08
    flank_w = x_max - bay_hw  # 0.80 m flanking piers

    # Outer architectural surround piers & overhead lintel
    create_box(
        "EnvV2_OuterPier_L",
        (x_min + flank_w * 0.5, y_max - outer_d * 0.5, h * 0.5),
        (flank_w, outer_d, h),
        mats["wall_ivory"],
        col_arch,
        0.003,
    )
    create_box(
        "EnvV2_OuterPier_R",
        (x_max - flank_w * 0.5, y_max - outer_d * 0.5, h * 0.5),
        (flank_w, outer_d, h),
        mats["wall_ivory"],
        col_arch,
        0.003,
    )
    create_box(
        "EnvV2_OuterLintel",
        (0.0, y_max - outer_d * 0.5, lintel_b + (h - lintel_b) * 0.5),
        (bay_hw * 2.0, outer_d, h - lintel_b),
        mats["wall_ivory"],
        col_arch,
        0.003,
    )

    # Secondary stepped pale cut-limestone reveal frame (100 mm step)
    step_d = 0.12
    step_w = 0.22
    inner_hw = bay_hw - step_w  # 2.58 m
    inner_top = 3.86

    create_box(
        "EnvV2_StepReveal_L",
        (-bay_hw + step_w * 0.5, y_max - step_d * 0.5, lintel_b * 0.5),
        (step_w, step_d, lintel_b),
        mats["limestone_trim"],
        col_arch,
        0.003,
    )
    create_box(
        "EnvV2_StepReveal_R",
        (bay_hw - step_w * 0.5, y_max - step_d * 0.5, lintel_b * 0.5),
        (step_w, step_d, lintel_b),
        mats["limestone_trim"],
        col_arch,
        0.003,
    )
    create_box(
        "EnvV2_StepReveal_Top",
        (0.0, y_max - step_d * 0.5, inner_top + (lintel_b - inner_top) * 0.5),
        (inner_hw * 2.0, step_d, lintel_b - inner_top),
        mats["limestone_trim"],
        col_arch,
        0.003,
    )

    # Subtle classical chateau inner stone astragal bead (18 mm) lining the outer bay opening
    # — selective Variation A refinement that catches a crisp highlight line without ornamentation
    lip_w, lip_d = 0.024, 0.018
    create_box(
        "EnvV2_BayArchitrave_L",
        (-bay_hw - lip_w * 0.5, y_max - outer_d - lip_d * 0.5, lintel_b * 0.5),
        (lip_w, lip_d, lintel_b),
        mats["limestone_trim"],
        col_arch,
        0.0025,
    )
    create_box(
        "EnvV2_BayArchitrave_R",
        (bay_hw + lip_w * 0.5, y_max - outer_d - lip_d * 0.5, lintel_b * 0.5),
        (lip_w, lip_d, lintel_b),
        mats["limestone_trim"],
        col_arch,
        0.0025,
    )
    create_box(
        "EnvV2_BayArchitrave_Top",
        (0.0, y_max - outer_d - lip_d * 0.5, lintel_b + lip_w * 0.5),
        (bay_hw * 2.0 + lip_w * 2.0, lip_d, lip_w),
        mats["limestone_trim"],
        col_arch,
        0.0025,
    )

    # Recessed exhibition limestone slabs with typography-safe vertical joint placement:
    # In Camera_Primary Frame 150:
    #   - Bottle projects onto Y=3.80 at X ~ -2.51 m (framed cleanly inside the left side panel)
    #   - Chapter 01 typography projects onto Y=3.80 across X in [-1.81 m, -0.82 m]
    # Placing symmetrical shadow joints at X = +/-2.02 m creates a monumental 4.04 m central
    # limestone monolith with ZERO seams intersecting the typography or the bottle!
    slab_d = 0.035
    slab_h = inner_top - 0.24
    slab_z = 0.24 + slab_h * 0.5
    joint = 0.010

    create_box(
        "EnvV2_ShadowBacking",
        (0.0, y_max - 0.008, inner_top * 0.5),
        (inner_hw * 2.0, 0.016, inner_top),
        mats["shadow_joint"],
        col_arch,
        0.0,
    )

    monoliths = [
        ("L", -inner_hw + 0.012, -2.025, mats["limestone_recess"]),
        ("C", -2.015, 2.015, mats["limestone_trim"]),
        ("R", 2.025, inner_hw - 0.012, mats["limestone_recess"]),
    ]
    for tag, x0, x1, mat in monoliths:
        create_box(
            f"EnvV2_ExhibitionSlab_{tag}",
            ((x0 + x1) * 0.5, y_max - slab_d * 0.5 - 0.012, slab_z),
            (x1 - x0, slab_d, slab_h - joint),
            mat,
            col_arch,
            0.0025,
        )

    # Monolithic limestone datum plinth along the back wall (225 mm tall) with subtle top bevel
    plinth_h = 0.225
    create_box(
        "EnvV2_DatumPlinth_Center",
        (0.0, y_max - 0.065, plinth_h * 0.5),
        (inner_hw * 2.0 - 0.01, 0.13, plinth_h),
        mats["limestone_trim"],
        col_arch,
        0.003,
    )
    create_box(
        "EnvV2_DatumPlinth_PierL",
        (x_min + flank_w * 0.5, y_max - outer_d - 0.014, plinth_h * 0.5),
        (flank_w, 0.028, plinth_h),
        mats["limestone_trim"],
        col_arch,
        0.0025,
    )
    create_box(
        "EnvV2_DatumPlinth_PierR",
        (x_max - flank_w * 0.5, y_max - outer_d - 0.014, plinth_h * 0.5),
        (flank_w, 0.028, plinth_h),
        mats["limestone_trim"],
        col_arch,
        0.0025,
    )
    create_box(
        "EnvV2_ShadowReveal_Top",
        (0.0, y_max - step_d + 0.015, inner_top - 0.008),
        (inner_hw * 2.0, 0.03, 0.016),
        mats["shadow_joint"],
        col_arch,
        0.0,
    )

    # -------------------------------------------------------------------------
    # 2. SELECTIVE VARIATION A CHATEAU DETAILING (Restrained, Zero Ornateness)
    # -------------------------------------------------------------------------
    win_w, sill_z, top_z = WINDOWS["width"], WINDOWS["sill_z"], WINDOWS["top_z"]
    win_cs = sorted(WINDOWS["centers_y"])
    mid_h = top_z - sill_z
    mid_z = sill_z + mid_h * 0.5

    # Refined limestone window architrave surrounds & subtle sill sub-aprons
    for idx, wy in enumerate(win_cs):
        arch_w, arch_d = 0.078, 0.022
        create_box(
            f"EnvV2_WinArch_L_{idx}",
            (x_min + arch_d * 0.5, wy - win_w * 0.5 - arch_w * 0.5, mid_z),
            (arch_d, arch_w, mid_h + 0.05),
            mats["limestone_trim"],
            col_arch,
            0.003,
        )
        create_box(
            f"EnvV2_WinArch_R_{idx}",
            (x_min + arch_d * 0.5, wy + win_w * 0.5 + arch_w * 0.5, mid_z),
            (arch_d, arch_w, mid_h + 0.05),
            mats["limestone_trim"],
            col_arch,
            0.003,
        )
        create_box(
            f"EnvV2_WinArch_Head_{idx}",
            (x_min + arch_d * 0.65, wy, top_z + arch_w * 0.52),
            (arch_d * 1.25, win_w + arch_w * 2.1, arch_w * 1.05),
            mats["limestone_trim"],
            col_arch,
            0.003,
        )
        create_box(
            f"EnvV2_WinSill_Sub_{idx}",
            (x_min + 0.022, wy, sill_z - 0.058),
            (0.044, win_w + arch_w * 1.6, 0.032),
            mats["limestone_trim"],
            col_arch,
            0.003,
        )

    # Restrained 3rd-tier cornice frieze stone band around the room perimeter
    frieze_z, frieze_h, frieze_d = h - 0.33, 0.030, 0.024
    create_box(
        "EnvV2_Cornice_Frieze_Back",
        (0.0, y_max - outer_d - frieze_d * 0.5, frieze_z),
        (x_max - x_min, frieze_d, frieze_h),
        mats["limestone_trim"],
        col_arch,
        0.002,
    )
    create_box(
        "EnvV2_Cornice_Frieze_Left",
        (x_min + frieze_d * 0.5, (y_min + y_max) * 0.5, frieze_z),
        (frieze_d, y_max - y_min, frieze_h),
        mats["limestone_trim"],
        col_arch,
        0.002,
    )
    create_box(
        "EnvV2_Cornice_Frieze_Right",
        (x_max - frieze_d * 0.5, (y_min + y_max) * 0.5, frieze_z),
        (frieze_d, y_max - y_min, frieze_h),
        mats["limestone_trim"],
        col_arch,
        0.002,
    )

    # Subtle hairline stone joints on right wall (echoing Variation B calm monoliths)
    for idx, jy in enumerate([-0.30, 1.80]):
        create_box(
            f"EnvV2_RightWall_Joint_{idx}",
            (x_max - 0.004, jy, h * 0.5),
            (0.008, 0.008, h - 0.52),
            mats["shadow_joint"],
            col_arch,
            0.0,
        )

    # -------------------------------------------------------------------------
    # 3. VARIATION C WINDOWS & DAYLIGHT — French Casements & Sculpted Light
    # -------------------------------------------------------------------------
    mat_bronze = bpy.data.materials.get("MAT_Window_MutedBronze") or mats["shadow_joint"]
    frame_x = x_min - wt * 0.66
    md, bar_w = 0.042, 0.024

    for idx, wy in enumerate(win_cs):
        # Tall French casement horizontal muntin bars at Z = 1.72 m and Z = 2.48 m
        # (alongside preserved transom at 3.15 m) — balanced 4-tier classical glass rhythm
        # whose diagonal shadows grace the floor and upper limestone wall without cutting
        # harshly through the right-hand Chapter 01 typography zone!
        for j, mz in enumerate([1.72, 2.48]):
            create_box(
                f"EnvV2_Window_MuntinH_{idx}_{j}",
                (frame_x, wy, mz),
                (md, win_w - 0.04, bar_w),
                mat_bronze,
                col_arch,
                0.001,
            )

        # Deeper exterior limestone reveal cheeks & lintel hood (+0.22 m outward)
        ext_d = 0.22
        ext_x = x_min - wt - ext_d * 0.5
        create_box(
            f"EnvV2_ExtReveal_L_{idx}",
            (ext_x, wy - win_w * 0.5 - 0.09, mid_z),
            (ext_d, 0.18, mid_h + 0.24),
            mats["limestone_trim"],
            col_arch,
            0.003,
        )
        create_box(
            f"EnvV2_ExtReveal_R_{idx}",
            (ext_x, wy + win_w * 0.5 + 0.09, mid_z),
            (ext_d, 0.18, mid_h + 0.24),
            mats["limestone_trim"],
            col_arch,
            0.003,
        )
        create_box(
            f"EnvV2_ExtReveal_Top_{idx}",
            (ext_x, wy, top_z + 0.10),
            (ext_d, win_w + 0.36, 0.20),
            mats["limestone_trim"],
            col_arch,
            0.003,
        )

    # Refined natural daylight (PRESERVES exact Sun_Principal_Daylight direction!)
    sun = bpy.data.objects.get("Sun_Principal_Daylight")
    if sun and sun.data:
        sun.data.angle = math.radians(1.55)
        sun.data.energy = 6.5
        sun.data.color = (1.0, 0.952, 0.878)

    # Maintain bright, airy cool-neutral sky ambient fill so architectural & bottle detail stay clear
    world = bpy.context.scene.world
    if world and world.use_nodes:
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.88, 0.91, 0.96, 1.0)
            bg.inputs["Strength"].default_value = 0.82

    # Subtle physically grounded warm limestone floor-bounce light (camera & glossy invisible)
    bounce_data = bpy.data.lights.new(name="EnvV2_Limestone_FloorBounce", type="AREA")
    bounce_data.shape = "RECTANGLE"
    bounce_data.size, bounce_data.size_y = 2.6, 4.2
    bounce_data.energy = 24.0
    bounce_data.color = (1.0, 0.938, 0.850)
    bounce_obj = bpy.data.objects.new(name="EnvV2_Limestone_FloorBounce", object_data=bounce_data)
    bounce_obj.location = (-1.10, 0.55, 0.04)
    bounce_obj.rotation_euler = (math.radians(180.0), 0.0, 0.0)
    bounce_obj.visible_camera = False
    bounce_obj.visible_glossy = False
    link_to_collection(bounce_obj, col_light)


# =============================================================================
# Identical Evaluation Cameras (for Fair Comparison vs V1)
# =============================================================================

def _create_eval_camera(name, location, target, lens, col):
    cam_data = bpy.data.cameras.new(name=name)
    cam_data.lens, cam_data.sensor_width = lens, 36.0
    cam_data.clip_start, cam_data.clip_end = 0.05, 100.0
    cam_obj = bpy.data.objects.new(name=name, object_data=cam_data)
    cam_obj.location = Vector(location)
    cam_obj.rotation_euler = (Vector(target) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
    link_to_collection(cam_obj, col)
    return cam_obj


def setup_eval_cameras():
    col = get_or_create_collection("EnvEval_Cameras")
    return {
        "frontal_room": _create_eval_camera(
            "Cam_Env_01_FrontalRoom", (0.0, -3.55, 1.58), (0.0, 1.80, 1.52), 28.0, col
        ),
        "three_quarter_arch": _create_eval_camera(
            "Cam_Env_03_ThreeQuarterArch", (2.45, -1.95, 1.68), (-0.85, 1.75, 1.55), 32.0, col
        ),
        "stone_detail_closeup": _create_eval_camera(
            "Cam_Env_04_StoneDetailCloseup", (-0.80, 1.70, 1.62), (-2.35, 3.70, 1.52), 55.0, col
        ),
    }


# =============================================================================
# Cycles Configuration (OptiX / CUDA / CPU)
# =============================================================================

def configure_cycles(scene, width, height, samples):
    scene.render.engine = "CYCLES"
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = width, height, 100
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGB"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.012
    scene.cycles.use_denoising = True
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 8
    scene.cycles.transparent_max_bounces = 8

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


# =============================================================================
# Main
# =============================================================================

def main():
    args = parse_args()
    os.makedirs(args.output_dir, exist_ok=True)
    tex_paths = generate_stone_textures(os.path.join(args.output_dir, "_textures"), size=args.tex_size)

    bpy.ops.wm.open_mainfile(filepath=args.baseline_blend)
    scene = bpy.context.scene

    mats = build_architectural_palette(tex_paths)
    apply_hybrid_v2(mats)

    eval_cams = setup_eval_cameras()
    primary_cam = bpy.data.objects.get("Camera_Primary")
    if primary_cam is None:
        raise RuntimeError("Camera_Primary missing from baseline blend!")

    configure_cycles(scene, args.width, args.height, args.samples)

    bpy.ops.file.pack_all()
    blend_path = os.path.join(args.output_dir, "ch01_env_hybrid_v2.blend")
    scene.camera = primary_cam
    scene.frame_set(150)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[Saved] {blend_path} ({os.path.getsize(blend_path) // 1024} KB)")

    # Report scene geometry metrics for real-time budget tracking
    deps = bpy.context.evaluated_depsgraph_get()
    arch_objs, arch_tris, lights = 0, 0, 0
    for o in bpy.data.objects:
        if o.hide_render:
            continue
        if o.type == "LIGHT":
            lights += 1
        elif o.type == "MESH" and not o.name.startswith("Bottle_2013") and not o.name.startswith("Pedestal_"):
            arch_objs += 1
            eo = o.evaluated_get(deps)
            m = eo.to_mesh()
            m.calc_loop_triangles()
            arch_tris += len(m.loop_triangles)
            eo.to_mesh_clear()
    print(f"[Metrics] ch01_env_hybrid_v2.blend: arch_objs={arch_objs}, arch_tris={arch_tris}, lights={lights}")

    for filename, cam_obj, frame in [
        ("01_frontal_room.png", eval_cams["frontal_room"], 150),
        ("02_primary_final_f150.png", primary_cam, 150),
        ("03_three_quarter_arch.png", eval_cams["three_quarter_arch"], 150),
        ("04_stone_detail_closeup.png", eval_cams["stone_detail_closeup"], 150),
    ]:
        scene.camera = cam_obj
        scene.frame_set(frame)
        scene.render.filepath = os.path.join(args.output_dir, filename)
        print(f"[Render] {filename} (cam={cam_obj.name}, f={frame})...")
        bpy.ops.render.render(write_still=True)

    print("[Env V2] Hybrid refinement completed successfully.")


if __name__ == "__main__":
    main()
