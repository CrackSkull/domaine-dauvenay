"""
Domaine d'Auvenay — Chevalier-Montrachet 2013
Chapter 01 — Bottle Material Refinement V2 (Integrated on Locked Environment V2)
Blender 4.5.17 LTS (Cycles OptiX / CUDA / CPU fallback)

Non-destructive refinement built on locked Environment V2 (ch01_env_hybrid_v2.blend).
Preserves:
  - Environment V2 architecture, materials, daylight, and Camera_Primary (frames 1-150).
  - Frozen Pass 2 bottle geometry, dimensions, placement (0.0, 1.15, 1.08), yaw +40 deg.
  - All V1 materials, textures, renders, and Blender scenes untouched.

Key V1 -> V2 Physical Corrections:
  1. Olive-Amber Glass (MAT_DAuvenay_Glass_OliveAmber_V2):
     - Root cause of V1 opacity: Bottle_Glass_2013 is a closed single-shell mesh
       (88 mm full body chord, 30 mm neck chord) — V1's Volume Absorption Density=240
       was calibrated for a 7 mm hollow wall, causing 99.999% extinction in the body.
     - V2 physically calibrates Beer-Lambert Volume Absorption to the true mesh chord
       (Density=64.0, Color=(0.675, 0.600, 0.020)) with a clean dielectric surface
       (Base Color=(0.90, 0.89, 0.78), Transmission=0.96, IOR=1.52) and subtle olive-amber
       shadow-ray transmittance so:
         * Neck (30 mm): luminous translucent olive-amber (~50% R/G, ~15% B)
         * Shoulder (55 mm): rich antique olive-amber (~30% R/G, ~3% B)
         * Body (88 mm): deep, dark, unmistakably translucent olive-amber (~16% R, ~10% G)
         * Base/punt & grazing bounce (120+ mm): naturally deep heavy-glass dark olive
     - Subtle moulded-glass optical waviness (normal 0.025) and micro-roughness (0.022-0.044).
  2. Wax Capsule (MAT_DAuvenay_Wax_OchreSatin_V2):
     - Refined muted golden-ochre albedo sRGB (0.795, 0.695, 0.315) — less lemony in
       neutral studio while holding rich ochre authenticity under warm gallery daylight.
     - Two-scale organic hand-dipped flow & handling roughness variation (0.34-0.54),
       tactile micro-normal (0.26), subtle crevice AO (0.22), restrained SSS (0.10).
  3. Cotton-Paper Label (MAT_DAuvenay_Label_CottonPaper_V2):
     - Preserved warm aged-cream ivory sRGB (0.938, 0.916, 0.872), matte roughness
       (0.84-0.94), low specular (0.12), soft cotton sheen (0.10).
     - Slightly refined cotton-fibre & laid-grain micro-relief (normal 0.28, UV scale
       3.2 x 2.0) for tactile macro realism without looking noisy from gallery distance.
     - Kept 100% blank pending authentic artwork integration.

Usage (headless):
  blender --background --python ch01_bottle_materials_v2.py -- \
      --env-v2-blend /content/outputs_env_v2/ch01_env_hybrid_v2.blend \
      --output-dir /content/outputs_bottle_mat_v2 --samples 64
"""

import argparse
import math
import os
import sys
import bpy
import numpy as np
from mathutils import Vector


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Bottle Material Refinement V2 on Environment V2")
    p.add_argument("--env-v2-blend", default="/content/outputs_env_v2/ch01_env_hybrid_v2.blend")
    p.add_argument("--output-dir", default="/content/outputs_bottle_mat_v2")
    p.add_argument("--tex-size", type=int, default=1024)
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    return p.parse_args(argv)


# =============================================================================
# Pure-NumPy Seamless Tileable 1024x1024 Micro-Texture Generator (V2)
# =============================================================================

def upsample_periodic_bilinear(grid, size):
    f = grid.shape[0]
    coords = np.linspace(0, f, size, endpoint=False, dtype=np.float32)
    i0 = np.floor(coords).astype(np.int32) % f
    i1 = (i0 + 1) % f
    t = coords - np.floor(coords)
    t = t * t * (3.0 - 2.0 * t)
    top = grid[i0[:, None], i0[None, :]] * (1.0 - t[None, :]) + grid[i0[:, None], i1[None, :]] * t[None, :]
    bot = grid[i1[:, None], i0[None, :]] * (1.0 - t[None, :]) + grid[i1[:, None], i1[None, :]] * t[None, :]
    return top * (1.0 - t[:, None]) + bot * t[:, None]


def tileable_fbm(size, octaves, seed):
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    amp, norm = 1.0, 0.0
    for freq in octaves:
        acc += upsample_periodic_bilinear(rng.standard_normal((freq, freq)).astype(np.float32), size) * amp
        norm += amp
        amp *= 0.52
    acc /= max(norm, 1e-6)
    return (acc - acc.min()) / max(acc.max() - acc.min(), 1e-6)


def srgb_to_linear(arr):
    return np.where(arr <= 0.04045, arr / 12.92, ((arr + 0.055) / 1.055) ** 2.4).astype(np.float32)


def save_np_png(filepath, arr_01, colorspace="sRGB"):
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
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, -gy, np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.clip(np.stack([(nx * inv) * 0.5 + 0.5, (ny * inv) * 0.5 + 0.5, (nz * inv) * 0.5 + 0.5], axis=-1), 0.0, 1.0)


def generate_bottle_textures_v2(tex_dir, size=1024):
    os.makedirs(tex_dir, exist_ok=True)
    paths = {}

    # 1. Moulded Burgundy Glass — delicate optical waviness & subtle surface roughness
    glass_wave = tileable_fbm(size, [4, 8, 16], seed=201320)
    glass_micro = tileable_fbm(size, [32, 64], seed=201321)
    glass_h = 0.78 * glass_wave + 0.22 * glass_micro
    glass_rough = np.clip(0.022 + glass_h * 0.022, 0.018, 0.06)
    paths["glass_roughness"] = os.path.join(tex_dir, "bottle_glass_v2_rough_1k.png")
    save_np_png(paths["glass_roughness"], glass_rough, "Non-Color")
    paths["glass_normal"] = os.path.join(tex_dir, "bottle_glass_v2_normal_1k.png")
    save_np_png(paths["glass_normal"], height_to_normal_map(glass_h, strength=0.65), "Non-Color")

    # 2. Muted Golden-Ochre Hand-Dipped Sealing Wax — two-scale organic variation
    wax_flow = tileable_fbm(size, [6, 12, 24], seed=201322)
    wax_dimple = tileable_fbm(size, [48, 96, 192], seed=201323)
    wax_handle = tileable_fbm(size, [10, 20], seed=201324)
    wax_h = 0.64 * wax_flow + 0.36 * wax_dimple

    # Refined muted golden-ochre (authentic Dijon/ochre beeswax, less lemony in neutral studio)
    base_wax = np.array([0.795, 0.695, 0.315], dtype=np.float32)
    wax_var = (wax_flow - 0.5) * 0.070 + (wax_dimple - 0.5) * 0.026
    wax_albedo = np.clip(base_wax[None, None, :] + wax_var[:, :, None], 0.0, 1.0)
    paths["wax_albedo"] = os.path.join(tex_dir, "bottle_wax_v2_albedo_1k.png")
    save_np_png(paths["wax_albedo"], wax_albedo, "sRGB")

    # Satin beeswax roughness: 0.34 to 0.54 (soft waxy sheen with matte handled patches)
    wax_rough = np.clip(0.34 + 0.12 * wax_handle + 0.08 * wax_dimple, 0.30, 0.58)
    paths["wax_roughness"] = os.path.join(tex_dir, "bottle_wax_v2_rough_1k.png")
    save_np_png(paths["wax_roughness"], wax_rough, "Non-Color")

    paths["wax_normal"] = os.path.join(tex_dir, "bottle_wax_v2_normal_1k.png")
    save_np_png(paths["wax_normal"], height_to_normal_map(wax_h, strength=2.4), "Non-Color")

    # 3. Warm Aged-Cream Cotton Paper Label (Blank Placeholder — Tactile Fibre Grain)
    paper_macro = tileable_fbm(size, [10, 22, 44], seed=201325)
    paper_fibre = tileable_fbm(size, [96, 192, 340], seed=201326)
    y_coords = np.linspace(0, 160 * 2 * math.pi, size, endpoint=False, dtype=np.float32)
    laid_lines = (np.sin(y_coords)[:, None] * 0.5 + 0.5) * 0.11
    paper_h = 0.22 * paper_macro + 0.67 * paper_fibre + laid_lines

    base_paper = np.array([0.938, 0.916, 0.872], dtype=np.float32)
    paper_var = (paper_h - 0.5) * 0.032
    paper_albedo = np.clip(base_paper[None, None, :] + paper_var[:, :, None], 0.0, 1.0)
    paths["paper_albedo"] = os.path.join(tex_dir, "bottle_paper_v2_albedo_1k.png")
    save_np_png(paths["paper_albedo"], paper_albedo, "sRGB")

    paper_rough = np.clip(0.84 + paper_h * 0.10, 0.80, 0.96)
    paths["paper_roughness"] = os.path.join(tex_dir, "bottle_paper_v2_rough_1k.png")
    save_np_png(paths["paper_roughness"], paper_rough, "Non-Color")

    paths["paper_normal"] = os.path.join(tex_dir, "bottle_paper_v2_normal_1k.png")
    save_np_png(paths["paper_normal"], height_to_normal_map(paper_h, strength=1.65), "Non-Color")

    print(f"[TexGen V2] Generated 8 tileable {size}x{size} V2 bottle maps in {tex_dir}")
    return paths


# =============================================================================
# V2 Physically Calibrated Material Builders
# =============================================================================

def load_packed_image(filepath, colorspace="sRGB"):
    img = bpy.data.images.load(filepath, check_existing=True)
    img.colorspace_settings.name = colorspace
    img.pack()
    return img


def ensure_cylindrical_uv(obj):
    mesh = obj.data
    if mesh.uv_layers:
        return
    uv_layer = mesh.uv_layers.new(name="UVMap")
    zs = [v.co.z for v in mesh.vertices]
    z_min, z_span = min(zs), max(max(zs) - min(zs), 1e-5)
    for poly in mesh.polygons:
        for loop_idx in poly.loop_indices:
            v = mesh.vertices[mesh.loops[loop_idx].vertex_index].co
            uv_layer.data[loop_idx].uv = (
                (math.atan2(v.y, v.x) / (2.0 * math.pi)) + 0.5,
                (v.z - z_min) / z_span,
            )


def build_bottle_materials_v2(tex_paths):
    # -------------------------------------------------------------------------
    # 1. Deep Translucent Olive-Amber Burgundy Glass (Beer-Lambert Calibrated)
    # -------------------------------------------------------------------------
    mat_glass = bpy.data.materials.new("MAT_DAuvenay_Glass_OliveAmber_V2")
    mat_glass.use_nodes = True
    nt = mat_glass.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    # Clean dielectric glass boundary so Beer-Lambert volume drives true depth gradient
    bsdf.inputs["Base Color"].default_value = (0.90, 0.89, 0.78, 1.0)
    bsdf.inputs["IOR"].default_value = 1.52
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.96
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.50
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.14
        bsdf.inputs["Coat Roughness"].default_value = 0.015

    tc_g = nt.nodes.new("ShaderNodeTexCoord")
    mp_g = nt.nodes.new("ShaderNodeMapping")
    mp_g.inputs["Scale"].default_value = (1.6, 1.6, 1.0)
    nt.links.new(tc_g.outputs["UV"], mp_g.inputs["Vector"])

    tex_gr = nt.nodes.new("ShaderNodeTexImage")
    tex_gr.image = load_packed_image(tex_paths["glass_roughness"], "Non-Color")
    nt.links.new(mp_g.outputs["Vector"], tex_gr.inputs["Vector"])
    nt.links.new(tex_gr.outputs["Color"], bsdf.inputs["Roughness"])

    tex_gn = nt.nodes.new("ShaderNodeTexImage")
    tex_gn.image = load_packed_image(tex_paths["glass_normal"], "Non-Color")
    nt.links.new(mp_g.outputs["Vector"], tex_gn.inputs["Vector"])
    nm_g = nt.nodes.new("ShaderNodeNormalMap")
    nm_g.inputs["Strength"].default_value = 0.025
    nt.links.new(tex_gn.outputs["Color"], nm_g.inputs["Color"])
    nt.links.new(nm_g.outputs["Normal"], bsdf.inputs["Normal"])

    # Authentic warm olive-amber transmitted shadow light on limestone pedestal
    lp = nt.nodes.new("ShaderNodeLightPath")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp.inputs["Color"].default_value = (0.34, 0.28, 0.06, 1.0)
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    math_sh = nt.nodes.new("ShaderNodeMath")
    math_sh.operation = "MULTIPLY"
    math_sh.inputs[1].default_value = 0.48
    nt.links.new(lp.outputs["Is Shadow Ray"], math_sh.inputs[0])
    nt.links.new(math_sh.outputs["Value"], mix_sh.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    # Beer-Lambert Volume Absorption calibrated to actual single-shell chord (30 mm neck -> 88 mm body)
    vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
    vol.inputs["Color"].default_value = (0.675, 0.600, 0.020, 1.0)
    vol.inputs["Density"].default_value = 64.0
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    # -------------------------------------------------------------------------
    # 2. Muted Golden-Ochre Satin Sealing Wax Capsule
    # -------------------------------------------------------------------------
    mat_wax = bpy.data.materials.new("MAT_DAuvenay_Wax_OchreSatin_V2")
    mat_wax.use_nodes = True
    nt_w = mat_wax.node_tree
    nt_w.nodes.clear()

    out_w = nt_w.nodes.new("ShaderNodeOutputMaterial")
    bsdf_w = nt_w.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf_w.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf_w.inputs:
        bsdf_w.inputs["Specular IOR Level"].default_value = 0.36
    if "Subsurface Weight" in bsdf_w.inputs:
        bsdf_w.inputs["Subsurface Weight"].default_value = 0.10
    if "Subsurface Radius" in bsdf_w.inputs:
        bsdf_w.inputs["Subsurface Radius"].default_value = (0.86, 0.72, 0.28)
    if "Subsurface Scale" in bsdf_w.inputs:
        bsdf_w.inputs["Subsurface Scale"].default_value = 0.0024

    tc_w = nt_w.nodes.new("ShaderNodeTexCoord")
    mp_w = nt_w.nodes.new("ShaderNodeMapping")
    mp_w.inputs["Scale"].default_value = (1.8, 1.8, 0.85)
    nt_w.links.new(tc_w.outputs["UV"], mp_w.inputs["Vector"])

    tex_wa = nt_w.nodes.new("ShaderNodeTexImage")
    tex_wa.image = load_packed_image(tex_paths["wax_albedo"], "sRGB")
    tex_wr = nt_w.nodes.new("ShaderNodeTexImage")
    tex_wr.image = load_packed_image(tex_paths["wax_roughness"], "Non-Color")
    tex_wn = nt_w.nodes.new("ShaderNodeTexImage")
    tex_wn.image = load_packed_image(tex_paths["wax_normal"], "Non-Color")
    for tnode in (tex_wa, tex_wr, tex_wn):
        nt_w.links.new(mp_w.outputs["Vector"], tnode.inputs["Vector"])

    ao_w = nt_w.nodes.new("ShaderNodeAmbientOcclusion")
    ao_w.samples = 8
    ao_w.inputs["Distance"].default_value = 0.010
    nt_w.links.new(tex_wa.outputs["Color"], ao_w.inputs["Color"])

    mix_ao = nt_w.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.22
    nt_w.links.new(tex_wa.outputs["Color"], mix_ao.inputs["A"])
    nt_w.links.new(ao_w.outputs["AO"], mix_ao.inputs["B"])
    nt_w.links.new(mix_ao.outputs["Result"], bsdf_w.inputs["Base Color"])

    nt_w.links.new(tex_wr.outputs["Color"], bsdf_w.inputs["Roughness"])

    nm_w = nt_w.nodes.new("ShaderNodeNormalMap")
    nm_w.inputs["Strength"].default_value = 0.26
    nt_w.links.new(tex_wn.outputs["Color"], nm_w.inputs["Color"])
    nt_w.links.new(nm_w.outputs["Normal"], bsdf_w.inputs["Normal"])
    nt_w.links.new(bsdf_w.outputs["BSDF"], out_w.inputs["Surface"])

    # -------------------------------------------------------------------------
    # 3. Warm Ivory / Aged Cream Matte Cotton Paper Label (Blank)
    # -------------------------------------------------------------------------
    mat_label = bpy.data.materials.new("MAT_DAuvenay_Label_CottonPaper_V2")
    mat_label.use_nodes = True
    nt_l = mat_label.node_tree
    nt_l.nodes.clear()

    out_l = nt_l.nodes.new("ShaderNodeOutputMaterial")
    bsdf_l = nt_l.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf_l.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf_l.inputs:
        bsdf_l.inputs["Specular IOR Level"].default_value = 0.12
    if "Sheen Weight" in bsdf_l.inputs:
        bsdf_l.inputs["Sheen Weight"].default_value = 0.10
    if "Sheen Roughness" in bsdf_l.inputs:
        bsdf_l.inputs["Sheen Roughness"].default_value = 0.82

    tc_l = nt_l.nodes.new("ShaderNodeTexCoord")
    mp_l = nt_l.nodes.new("ShaderNodeMapping")
    mp_l.inputs["Scale"].default_value = (3.2, 2.0, 1.0)
    nt_l.links.new(tc_l.outputs["UV"], mp_l.inputs["Vector"])

    tex_la = nt_l.nodes.new("ShaderNodeTexImage")
    tex_la.image = load_packed_image(tex_paths["paper_albedo"], "sRGB")
    tex_lr = nt_l.nodes.new("ShaderNodeTexImage")
    tex_lr.image = load_packed_image(tex_paths["paper_roughness"], "Non-Color")
    tex_ln = nt_l.nodes.new("ShaderNodeTexImage")
    tex_ln.image = load_packed_image(tex_paths["paper_normal"], "Non-Color")
    for tnode in (tex_la, tex_lr, tex_ln):
        nt_l.links.new(mp_l.outputs["Vector"], tnode.inputs["Vector"])

    nm_l = nt_l.nodes.new("ShaderNodeNormalMap")
    nm_l.inputs["Strength"].default_value = 0.28

    nt_l.links.new(tex_la.outputs["Color"], bsdf_l.inputs["Base Color"])
    nt_l.links.new(tex_lr.outputs["Color"], bsdf_l.inputs["Roughness"])
    nt_l.links.new(tex_ln.outputs["Color"], nm_l.inputs["Color"])
    nt_l.links.new(nm_l.outputs["Normal"], bsdf_l.inputs["Normal"])
    nt_l.links.new(bsdf_l.outputs["BSDF"], out_l.inputs["Surface"])

    return {"glass": mat_glass, "wax": mat_wax, "label": mat_label}


def assign_bottle_materials(mats):
    mapping = {
        "Bottle_Glass_2013": mats["glass"],
        "Bottle_WaxCapsule_2013": mats["wax"],
        "Bottle_Label_Temp_2013": mats["label"],
    }
    for obj_name, mat in mapping.items():
        obj = bpy.data.objects.get(obj_name)
        if obj is None:
            raise RuntimeError(f"Missing frozen bottle object: {obj_name}")
        ensure_cylindrical_uv(obj)
        obj.data.materials.clear()
        obj.data.materials.append(mat)


# =============================================================================
# Identical Evaluation Cameras to V1 (for Exact V1 vs V2 Comparison)
# =============================================================================

def get_or_create_collection(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def make_camera(name, location, target, lens, col, fstop=None):
    cam_data = bpy.data.cameras.new(name=name)
    cam_data.lens, cam_data.sensor_width, cam_data.clip_start, cam_data.clip_end = lens, 36.0, 0.02, 100.0
    if fstop is not None:
        cam_data.dof.use_dof = True
        cam_data.dof.focus_distance = (Vector(target) - Vector(location)).length
        cam_data.dof.aperture_fstop = fstop
    cam_obj = bpy.data.objects.new(name=name, object_data=cam_data)
    cam_obj.location = Vector(location)
    cam_obj.rotation_euler = (Vector(target) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
    link_to_collection(cam_obj, col)
    return cam_obj


def setup_material_eval_cameras():
    root = bpy.data.objects.get("Bottle_2013_Root")
    base = root.location.copy()
    yaw = root.rotation_euler.z
    fwd = Vector((math.sin(yaw), -math.cos(yaw), 0.0)).normalized()
    right = Vector((math.cos(yaw), math.sin(yaw), 0.0)).normalized()

    def orbit_pos(angle_deg, dist, z_off):
        rad = math.radians(angle_deg)
        d = (fwd * math.cos(rad) + right * math.sin(rad)).normalized()
        return base + d * dist + Vector((0.0, 0.0, z_off))

    col = get_or_create_collection("BottleMatV2_EvalCameras")
    cams = {
        "frontal": make_camera("Cam_Mat_01_GalleryFrontal", orbit_pos(-8.0, 1.62, 0.150), base + Vector((0.0, 0.0, 0.148)), 85.0, col),
        "three_quarter": make_camera("Cam_Mat_02_GalleryThreeQuarter", orbit_pos(32.0, 1.65, 0.190), base + Vector((0.0, 0.0, 0.148)), 85.0, col),
        "shoulder_neck": make_camera("Cam_Mat_03_ShoulderNeck", orbit_pos(-18.0, 0.62, 0.225), base + Vector((0.0, 0.0, 0.205)), 85.0, col, fstop=8.0),
        "wax_closeup": make_camera("Cam_Mat_04_WaxCloseup", orbit_pos(-26.0, 0.42, 0.290), base + Vector((0.0, 0.0, 0.273)), 85.0, col, fstop=8.0),
        "label_closeup": make_camera("Cam_Mat_05_LabelCloseup", orbit_pos(-28.0, 0.46, 0.068), base + Vector((0.0, 0.0, 0.060)), 85.0, col, fstop=8.0),
        "base_punt_closeup": make_camera("Cam_Mat_06_BasePuntCloseup", orbit_pos(-22.0, 0.52, 0.058), base + Vector((0.0, 0.0, 0.032)), 85.0, col, fstop=8.0),
        "neutral_studio": make_camera("Cam_Mat_07_NeutralStudioFull", orbit_pos(10.0, 1.62, 0.150), base + Vector((0.0, 0.0, 0.148)), 85.0, col),
    }
    return cams, base, fwd, right


def switch_to_neutral_studio(scene, base, fwd, right):
    for obj in bpy.data.objects:
        if obj.name.startswith("Bottle_") or obj.type == "CAMERA":
            continue
        obj.hide_render = True
        obj.hide_viewport = True

    col = get_or_create_collection("BottleMatV2_NeutralStudio")
    world = bpy.data.worlds.new("World_NeutralStudio_V2")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.58, 0.58, 0.58, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    scene.world = world

    mat_cyc = bpy.data.materials.new("MAT_NeutralStudio_Backdrop_V2")
    mat_cyc.use_nodes = True
    bsdf = mat_cyc.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.56, 0.56, 0.56, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.88
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.18

    bpy.ops.mesh.primitive_plane_add(size=4.0, location=(base.x, base.y, base.z - 0.0005))
    fl = bpy.context.active_object
    fl.name = "NeutralStudio_Floor"
    fl.data.materials.append(mat_cyc)
    link_to_collection(fl, col)

    bpy.ops.mesh.primitive_plane_add(size=4.0, location=base - fwd * 1.15 + Vector((0.0, 0.0, 0.60)))
    bk = bpy.context.active_object
    bk.name = "NeutralStudio_Backdrop"
    bk.rotation_euler = fwd.to_track_quat("Z", "Y").to_euler()
    bk.data.materials.append(mat_cyc)
    link_to_collection(bk, col)

    def add_area(name, loc, target, sx, sy, energy):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.shape, ldata.size, ldata.size_y, ldata.energy, ldata.color = "RECTANGLE", sx, sy, energy, (1.0, 1.0, 1.0)
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj.location = loc
        lobj.rotation_euler = (target - loc).to_track_quat("-Z", "Y").to_euler()
        lobj.visible_camera = False
        link_to_collection(lobj, col)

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
    scene.cycles.max_bounces, scene.cycles.diffuse_bounces, scene.cycles.glossy_bounces = 10, 4, 6
    scene.cycles.transmission_bounces, scene.cycles.transparent_max_bounces, scene.cycles.volume_bounces = 8, 8, 2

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
    tex_paths = generate_bottle_textures_v2(os.path.join(args.output_dir, "_textures"), size=args.tex_size)

    bpy.ops.wm.open_mainfile(filepath=args.env_v2_blend)
    scene = bpy.context.scene

    mats = build_bottle_materials_v2(tex_paths)
    assign_bottle_materials(mats)

    cams, base, fwd, right = setup_material_eval_cameras()
    primary_cam = bpy.data.objects.get("Camera_Primary")
    configure_cycles(scene, args.width, args.height, args.samples)

    bpy.ops.file.pack_all()
    blend_path = os.path.join(args.output_dir, "ch01_env_v2_bottle_mat_v2.blend")
    scene.camera = primary_cam
    scene.frame_set(150)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[Saved] {blend_path} ({os.path.getsize(blend_path) // 1024} KB)")

    for fn, cam_obj, frame in [
        ("01_gallery_frontal.png", cams["frontal"], 150),
        ("02_gallery_three_quarter.png", cams["three_quarter"], 150),
        ("03_gallery_shoulder_neck.png", cams["shoulder_neck"], 150),
        ("04_gallery_wax_closeup.png", cams["wax_closeup"], 150),
        ("05_gallery_label_closeup.png", cams["label_closeup"], 150),
        ("06_gallery_base_punt_closeup.png", cams["base_punt_closeup"], 150),
        ("08_gallery_pedestal_hero.png", primary_cam, 150),
    ]:
        scene.camera = cam_obj
        scene.frame_set(frame)
        scene.render.filepath = os.path.join(args.output_dir, fn)
        bpy.ops.render.render(write_still=True)

    switch_to_neutral_studio(scene, base, fwd, right)
    scene.view_settings.exposure = 0.0
    scene.camera = cams["neutral_studio"]
    scene.frame_set(150)
    scene.render.filepath = os.path.join(args.output_dir, "07_neutral_studio_full.png")
    bpy.ops.render.render(write_still=True)

    print("[BottleMat V2] All 8 V2 renders completed successfully.")


if __name__ == "__main__":
    main()
