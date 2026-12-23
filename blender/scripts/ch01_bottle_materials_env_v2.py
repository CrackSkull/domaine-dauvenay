"""
Domaine d'Auvenay — Chevalier-Montrachet 2013
Chapter 01 — Bottle Material Development V1 (Integrated on Locked Environment V2)
Blender 4.5.17 LTS (Cycles OptiX / CUDA / CPU fallback)

Locked Baselines (NEVER modified):
  - Environment V2 scene: ch01_env_hybrid_v2.blend (architecture, materials, lighting)
  - Bottle Pass 2 geometry & placement: (0.0, 1.15, 1.08), yaw +40 deg
  - Pedestal geometry & placement: 360 mm dia, 1.08 m height at (0.0, 1.15, 0.0)
  - Camera_Primary animation (frames 1-150)

Refined Physically Plausible Bottle Materials:
  1. MAT_DAuvenay_Glass_OliveAmber_EnvV2
     - High-transmittance surface boundary (0.84, 0.82, 0.62) + Beer-Lambert
       Volume Absorption (0.26, 0.21, 0.042, density 24.0) so thin neck/shoulders
       glow with authentic olive-amber translucency while the thick base & punt
       naturally deepen to rich dark olive.
     - Subtle moulded-glass micro-roughness (0.028-0.052) & delicate normal (0.018)
       to prevent sterile CG or plastic highlights.
  2. MAT_DAuvenay_Wax_OchreSatin_EnvV2
     - Muted golden-yellow / ochre sealing wax (sRGB 0.805, 0.715, 0.345),
       satin roughness (0.33-0.49), subtle organic irregularity & crevice AO,
       gentle subsurface scattering (0.14). Zero metallic/plastic sheen.
  3. MAT_DAuvenay_Label_CottonPaper_EnvV2
     - Warm ivory / aged cream matte cotton paper (sRGB 0.938, 0.916, 0.872),
       high matte roughness (0.84-0.94), low specular (0.12), soft cotton sheen,
       and fine 1024x1024 paper-fibre micro-relief. Completely blank placeholder.

Produces 8 comparison renders (1280x720, Cycles OptiX, 96 samples, OIDN):
  Test A — Locked Environment V2 Gallery Lighting:
    1. 01_gallery_frontal.png
    2. 02_gallery_three_quarter.png
    3. 03_gallery_shoulder_neck.png
    4. 04_gallery_wax_closeup.png
    5. 05_gallery_label_closeup.png
    6. 06_gallery_base_punt_closeup.png
    8. 08_gallery_pedestal_hero.png (Camera_Primary frame 150)
  Test B — Separate Neutral Studio Lighting (non-destructive evaluation):
    7. 07_neutral_studio_full.png

Usage (headless):
  blender --background --python ch01_bottle_materials_env_v2.py -- \
      --env-v2-blend /content/outputs_env_v2/ch01_env_hybrid_v2.blend \
      --output-dir /content/outputs_bottle_mat_env_v2 --samples 96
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
    p = argparse.ArgumentParser(description="Bottle Material Development V1 on Environment V2")
    p.add_argument(
        "--env-v2-blend",
        default="/content/outputs_env_v2/ch01_env_hybrid_v2.blend",
    )
    p.add_argument("--output-dir", default="/content/outputs_bottle_mat_env_v2")
    p.add_argument("--tex-size", type=int, default=1024)
    p.add_argument("--samples", type=int, default=96)
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    return p.parse_args(argv)


# =============================================================================
# Pure-NumPy Seamless Tileable 1024x1024 Micro-Texture Generator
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
        grid = rng.standard_normal((freq, freq)).astype(np.float32)
        acc += upsample_periodic_bilinear(grid, size) * amp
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


def generate_bottle_textures(tex_dir, size=1024):
    os.makedirs(tex_dir, exist_ok=True)
    paths = {}

    # 1. Moulded Burgundy Glass subtle micro-roughness & gentle surface undulation
    glass_h = tileable_fbm(size, [6, 12, 24], seed=201310)
    glass_rough = np.clip(0.028 + glass_h * 0.024, 0.02, 0.08)
    paths["glass_roughness"] = os.path.join(tex_dir, "bottle_glass_rough_1k.png")
    save_np_png(paths["glass_roughness"], glass_rough, "Non-Color")
    glass_norm = height_to_normal_map(glass_h, strength=0.45)
    paths["glass_normal"] = os.path.join(tex_dir, "bottle_glass_normal_1k.png")
    save_np_png(paths["glass_normal"], glass_norm, "Non-Color")

    # 2. Muted Golden-Yellow / Ochre Hand-Dipped Wax Capsule
    wax_macro = tileable_fbm(size, [6, 14, 28, 56], seed=201311)
    wax_fine = tileable_fbm(size, [64, 128, 256], seed=201312)
    wax_h = 0.70 * wax_macro + 0.30 * wax_fine

    # Muted golden-ochre sRGB (0.835, 0.755, 0.385) with organic tonal variation
    base_wax_srgb = np.array([0.835, 0.755, 0.385], dtype=np.float32)
    wax_var = (wax_h - 0.5) * 0.068
    wax_albedo = np.clip(base_wax_srgb[None, None, :] + wax_var[:, :, None], 0.0, 1.0)
    paths["wax_albedo"] = os.path.join(tex_dir, "bottle_wax_albedo_1k.png")
    save_np_png(paths["wax_albedo"], wax_albedo, "sRGB")

    # Satin wax roughness: 0.32 to 0.48 (between matte and softly reflective — never plastic)
    wax_rough = np.clip(0.32 + wax_h * 0.16, 0.28, 0.55)
    paths["wax_roughness"] = os.path.join(tex_dir, "bottle_wax_rough_1k.png")
    save_np_png(paths["wax_roughness"], wax_rough, "Non-Color")

    wax_norm = height_to_normal_map(wax_h, strength=2.2)
    paths["wax_normal"] = os.path.join(tex_dir, "bottle_wax_normal_1k.png")
    save_np_png(paths["wax_normal"], wax_norm, "Non-Color")

    # 3. Warm Ivory / Aged Cream Matte Cotton Paper (Blank — Zero Artwork)
    paper_macro = tileable_fbm(size, [10, 22, 44], seed=201313)
    paper_fibre = tileable_fbm(size, [96, 192, 320], seed=201314)
    y_coords = np.linspace(0, 150 * 2 * math.pi, size, endpoint=False, dtype=np.float32)
    laid_lines = (np.sin(y_coords)[:, None] * 0.5 + 0.5) * 0.10
    paper_h = 0.24 * paper_macro + 0.66 * paper_fibre + laid_lines

    base_paper_srgb = np.array([0.938, 0.916, 0.872], dtype=np.float32)
    paper_var = (paper_h - 0.5) * 0.026
    paper_albedo = np.clip(base_paper_srgb[None, None, :] + paper_var[:, :, None], 0.0, 1.0)
    paths["paper_albedo"] = os.path.join(tex_dir, "bottle_paper_albedo_1k.png")
    save_np_png(paths["paper_albedo"], paper_albedo, "sRGB")

    # True matte cotton paper roughness: 0.84 to 0.94
    paper_rough = np.clip(0.84 + paper_h * 0.10, 0.80, 0.96)
    paths["paper_roughness"] = os.path.join(tex_dir, "bottle_paper_rough_1k.png")
    save_np_png(paths["paper_roughness"], paper_rough, "Non-Color")

    paper_norm = height_to_normal_map(paper_h, strength=1.35)
    paths["paper_normal"] = os.path.join(tex_dir, "bottle_paper_normal_1k.png")
    save_np_png(paths["paper_normal"], paper_norm, "Non-Color")

    print(f"[TexGen] Generated 8 tileable {size}x{size} bottle material maps in {tex_dir}")
    return paths


# =============================================================================
# Physically Plausible Bottle Material Builders (Cycles + glTF/Three.js Ready)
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
    z_min, z_max = min(zs), max(zs)
    z_span = max(z_max - z_min, 1e-5)
    for poly in mesh.polygons:
        for loop_idx in poly.loop_indices:
            v = mesh.vertices[mesh.loops[loop_idx].vertex_index].co
            u = (math.atan2(v.y, v.x) / (2.0 * math.pi)) + 0.5
            v_coord = (v.z - z_min) / z_span
            uv_layer.data[loop_idx].uv = (u, v_coord)


def build_bottle_materials(tex_paths):
    # -------------------------------------------------------------------------
    # A. Deep Olive-Amber Translucent Burgundy Glass
    # -------------------------------------------------------------------------
    mat_glass = bpy.data.materials.new("MAT_DAuvenay_Glass_OliveAmber_EnvV2")
    mat_glass.use_nodes = True
    nt = mat_glass.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    # Physically calibrated surface transmittance + Beer-Lambert Volume Absorption
    # tuned for ~3.5 mm hollow Burgundy glass walls and ~18 mm heavy base/punt:
    #   - Thin neck/shoulders: luminous translucent olive-amber
    #   - Thick base & punt: naturally deep dark olive-amber (never uniform black)
    bsdf.inputs["Base Color"].default_value = (0.76, 0.72, 0.44, 1.0)
    bsdf.inputs["IOR"].default_value = 1.52
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.92
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.50
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.16
        bsdf.inputs["Coat Roughness"].default_value = 0.020

    tc_g = nt.nodes.new("ShaderNodeTexCoord")
    mp_g = nt.nodes.new("ShaderNodeMapping")
    mp_g.inputs["Scale"].default_value = (2.0, 2.0, 1.0)
    nt.links.new(tc_g.outputs["UV"], mp_g.inputs["Vector"])

    tex_gr = nt.nodes.new("ShaderNodeTexImage")
    tex_gr.image = load_packed_image(tex_paths["glass_roughness"], "Non-Color")
    nt.links.new(mp_g.outputs["Vector"], tex_gr.inputs["Vector"])
    nt.links.new(tex_gr.outputs["Color"], bsdf.inputs["Roughness"])

    tex_gn = nt.nodes.new("ShaderNodeTexImage")
    tex_gn.image = load_packed_image(tex_paths["glass_normal"], "Non-Color")
    nt.links.new(mp_g.outputs["Vector"], tex_gn.inputs["Vector"])
    nm_g = nt.nodes.new("ShaderNodeNormalMap")
    nm_g.inputs["Strength"].default_value = 0.018
    nt.links.new(tex_gn.outputs["Color"], nm_g.inputs["Color"])
    nt.links.new(nm_g.outputs["Normal"], bsdf.inputs["Normal"])

    # Beer-Lambert Volume Absorption calibrated for 3.5 mm wall / 18 mm punt thickness
    vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
    vol.inputs["Color"].default_value = (0.46, 0.40, 0.03, 1.0)
    vol.inputs["Density"].default_value = 240.0

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    # -------------------------------------------------------------------------
    # B. Muted Golden-Yellow / Ochre Satin Wax Capsule
    # -------------------------------------------------------------------------
    mat_wax = bpy.data.materials.new("MAT_DAuvenay_Wax_OchreSatin_EnvV2")
    mat_wax.use_nodes = True
    nt_w = mat_wax.node_tree
    nt_w.nodes.clear()

    out_w = nt_w.nodes.new("ShaderNodeOutputMaterial")
    bsdf_w = nt_w.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf_w.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf_w.inputs:
        bsdf_w.inputs["Specular IOR Level"].default_value = 0.38
    if "Subsurface Weight" in bsdf_w.inputs:
        bsdf_w.inputs["Subsurface Weight"].default_value = 0.14
    if "Subsurface Radius" in bsdf_w.inputs:
        bsdf_w.inputs["Subsurface Radius"].default_value = (0.88, 0.76, 0.32)
    if "Subsurface Scale" in bsdf_w.inputs:
        bsdf_w.inputs["Subsurface Scale"].default_value = 0.0032

    tc_w = nt_w.nodes.new("ShaderNodeTexCoord")
    mp_w = nt_w.nodes.new("ShaderNodeMapping")
    mp_w.inputs["Scale"].default_value = (2.0, 2.0, 1.0)
    nt_w.links.new(tc_w.outputs["UV"], mp_w.inputs["Vector"])

    tex_wa = nt_w.nodes.new("ShaderNodeTexImage")
    tex_wa.image = load_packed_image(tex_paths["wax_albedo"], "sRGB")
    tex_wr = nt_w.nodes.new("ShaderNodeTexImage")
    tex_wr.image = load_packed_image(tex_paths["wax_roughness"], "Non-Color")
    tex_wn = nt_w.nodes.new("ShaderNodeTexImage")
    tex_wn.image = load_packed_image(tex_paths["wax_normal"], "Non-Color")
    for tnode in (tex_wa, tex_wr, tex_wn):
        nt_w.links.new(mp_w.outputs["Vector"], tnode.inputs["Vector"])

    # Gentle crevice AO darkening around hand-dipped wax drip edge & crown transitions
    ao_w = nt_w.nodes.new("ShaderNodeAmbientOcclusion")
    ao_w.samples = 8
    ao_w.inputs["Distance"].default_value = 0.012
    nt_w.links.new(tex_wa.outputs["Color"], ao_w.inputs["Color"])

    mix_ao = nt_w.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.18
    nt_w.links.new(tex_wa.outputs["Color"], mix_ao.inputs["A"])
    nt_w.links.new(ao_w.outputs["AO"], mix_ao.inputs["B"])
    nt_w.links.new(mix_ao.outputs["Result"], bsdf_w.inputs["Base Color"])

    nt_w.links.new(tex_wr.outputs["Color"], bsdf_w.inputs["Roughness"])

    nm_w = nt_w.nodes.new("ShaderNodeNormalMap")
    nm_w.inputs["Strength"].default_value = 0.22
    nt_w.links.new(tex_wn.outputs["Color"], nm_w.inputs["Color"])
    nt_w.links.new(nm_w.outputs["Normal"], bsdf_w.inputs["Normal"])
    nt_w.links.new(bsdf_w.outputs["BSDF"], out_w.inputs["Surface"])

    # -------------------------------------------------------------------------
    # C. Warm Ivory / Aged Cream Matte Cotton Paper Label (Blank)
    # -------------------------------------------------------------------------
    mat_label = bpy.data.materials.new("MAT_DAuvenay_Label_CottonPaper_EnvV2")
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
    mp_l.inputs["Scale"].default_value = (2.5, 1.5, 1.0)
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
    nm_l.inputs["Strength"].default_value = 0.22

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
# Evaluation Cameras Aligned Mathematically to Frozen Bottle Position & Yaw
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
    cam_data.lens = lens
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.02
    cam_data.clip_end = 100.0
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
    if root is None:
        raise RuntimeError("Bottle_2013_Root missing!")
    base = root.location.copy()  # (0.0, 1.15, 1.08)
    yaw = root.rotation_euler.z  # +40 deg

    # Bottle front vector (direction center of label faces)
    fwd = Vector((math.sin(yaw), -math.cos(yaw), 0.0)).normalized()
    right = Vector((math.cos(yaw), math.sin(yaw), 0.0)).normalized()

    def orbit_pos(angle_deg, dist, z_off):
        rad = math.radians(angle_deg)
        d = (fwd * math.cos(rad) + right * math.sin(rad)).normalized()
        return base + d * dist + Vector((0.0, 0.0, z_off))

    col = get_or_create_collection("BottleMatV1_EvalCameras")
    # Framing calibrated for 29.6 cm bottle height on 36 mm full-frame sensor (20.25 mm V):
    # Full bottle (with ~25% headroom/base margin): 85 mm lens at 1.62 m distance.
    # Close-ups angled slightly toward the sunlit window (-20 to -32 deg) so sunlit-to-shadow
    # material transitions, cotton paper fibre, ochre wax sheen, and punt thickness read crisply.
    cams = {
        "frontal": make_camera(
            "Cam_Mat_01_GalleryFrontal",
            orbit_pos(-8.0, 1.62, 0.150),
            base + Vector((0.0, 0.0, 0.148)),
            85.0, col,
        ),
        "three_quarter": make_camera(
            "Cam_Mat_02_GalleryThreeQuarter",
            orbit_pos(32.0, 1.65, 0.190),
            base + Vector((0.0, 0.0, 0.148)),
            85.0, col,
        ),
        "shoulder_neck": make_camera(
            "Cam_Mat_03_ShoulderNeck",
            orbit_pos(-18.0, 0.62, 0.225),
            base + Vector((0.0, 0.0, 0.205)),
            85.0, col, fstop=8.0,
        ),
        "wax_closeup": make_camera(
            "Cam_Mat_04_WaxCloseup",
            orbit_pos(-26.0, 0.42, 0.290),
            base + Vector((0.0, 0.0, 0.273)),
            85.0, col, fstop=8.0,
        ),
        "label_closeup": make_camera(
            "Cam_Mat_05_LabelCloseup",
            orbit_pos(-28.0, 0.46, 0.068),
            base + Vector((0.0, 0.0, 0.060)),
            85.0, col, fstop=8.0,
        ),
        "base_punt_closeup": make_camera(
            "Cam_Mat_06_BasePuntCloseup",
            orbit_pos(-22.0, 0.52, 0.058),
            base + Vector((0.0, 0.0, 0.032)),
            85.0, col, fstop=8.0,
        ),
        "neutral_studio": make_camera(
            "Cam_Mat_07_NeutralStudioFull",
            orbit_pos(10.0, 1.62, 0.150),
            base + Vector((0.0, 0.0, 0.148)),
            85.0, col,
        ),
    }
    return cams, base, fwd, right


# =============================================================================
# Test B — Non-Destructive Neutral Studio Rig (In-Memory Only)
# =============================================================================

def switch_to_neutral_studio(scene, base, fwd, right):
    """Hide gallery shell & gallery lights; install neutral 5600K studio rig."""
    for obj in bpy.data.objects:
        if obj.name.startswith("Bottle_") or obj.type == "CAMERA":
            continue
        obj.hide_render = True
        obj.hide_viewport = True

    col = get_or_create_collection("BottleMatV1_NeutralStudio")

    # Neutral light-grey studio world (zero warm gallery color cast)
    world = bpy.data.worlds.new("World_NeutralStudio")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.58, 0.58, 0.58, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    scene.world = world

    # Neutral matte cyclorama floor & backdrop right beneath the bottle
    mat_cyc = bpy.data.materials.new("MAT_NeutralStudio_Backdrop")
    mat_cyc.use_nodes = True
    bsdf = mat_cyc.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.56, 0.56, 0.56, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.88
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.18

    bpy.ops.mesh.primitive_plane_add(size=4.0, location=(base.x, base.y, base.z - 0.0005))
    floor = bpy.context.active_object
    floor.name = "NeutralStudio_Floor"
    floor.data.materials.append(mat_cyc)
    link_to_collection(floor, col)

    # Curved neutral backdrop behind bottle (along -fwd)
    bpy.ops.mesh.primitive_plane_add(size=4.0, location=base - fwd * 1.15 + Vector((0.0, 0.0, 0.60)))
    back = bpy.context.active_object
    back.name = "NeutralStudio_Backdrop"
    back.rotation_euler = fwd.to_track_quat("Z", "Y").to_euler()
    back.data.materials.append(mat_cyc)
    link_to_collection(back, col)

    def add_area(name, loc, target, sx, sy, energy, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.shape = "RECTANGLE"
        ldata.size, ldata.size_y = sx, sy
        ldata.energy, ldata.color = energy, color
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj.location = loc
        lobj.rotation_euler = (target - loc).to_track_quat("-Z", "Y").to_euler()
        lobj.visible_camera = False
        link_to_collection(lobj, col)
        return lobj

    target = base + Vector((0.0, 0.0, 0.15))
    # Soft neutral key light (left-front 45 deg, 5600K pure white)
    add_area("Studio_Key_L", base + (fwd * 0.7 - right * 0.85) * 1.0 + Vector((0.0, 0.0, 0.45)), target, 0.55, 0.90, 55.0)
    # Restrained neutral fill (right-front)
    add_area("Studio_Fill_R", base + (fwd * 0.75 + right * 0.95) * 1.1 + Vector((0.0, 0.0, 0.30)), target, 0.75, 0.95, 22.0)
    # Controlled neutral backlight strip to reveal true olive-amber glass transmission & punt thickness
    add_area("Studio_TransBack", base - fwd * 0.75 - right * 0.18 + Vector((0.0, 0.0, 0.22)), target, 0.28, 0.65, 34.0)


# =============================================================================
# Cycles Configuration
# =============================================================================

def configure_cycles(scene, width, height, samples):
    scene.render.engine = "CYCLES"
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = width, height, 100
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGB"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.01
    scene.cycles.use_denoising = True
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.max_bounces = 12
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 6
    scene.cycles.transmission_bounces = 12
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.volume_bounces = 2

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
    tex_paths = generate_bottle_textures(os.path.join(args.output_dir, "_textures"), size=args.tex_size)

    # Open locked Environment V2 baseline
    bpy.ops.wm.open_mainfile(filepath=args.env_v2_blend)
    scene = bpy.context.scene

    # Build & assign refined bottle materials (zero geometry/environment edits)
    mats = build_bottle_materials(tex_paths)
    assign_bottle_materials(mats)

    cams, base, fwd, right = setup_material_eval_cameras()
    primary_cam = bpy.data.objects.get("Camera_Primary")
    if primary_cam is None:
        raise RuntimeError("Camera_Primary missing!")

    configure_cycles(scene, args.width, args.height, args.samples)

    # Pack all textures and save non-destructive versioned .blend (with intact Environment V2!)
    bpy.ops.file.pack_all()
    blend_path = os.path.join(args.output_dir, "ch01_env_v2_bottle_mat_v1.blend")
    scene.camera = primary_cam
    scene.frame_set(150)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[Saved] {blend_path} ({os.path.getsize(blend_path) // 1024} KB)")

    # --- Test A: Locked Environment V2 Gallery Lighting (7 renders) ---
    gallery_jobs = [
        ("01_gallery_frontal.png", cams["frontal"], 150),
        ("02_gallery_three_quarter.png", cams["three_quarter"], 150),
        ("03_gallery_shoulder_neck.png", cams["shoulder_neck"], 150),
        ("04_gallery_wax_closeup.png", cams["wax_closeup"], 150),
        ("05_gallery_label_closeup.png", cams["label_closeup"], 150),
        ("06_gallery_base_punt_closeup.png", cams["base_punt_closeup"], 150),
        ("08_gallery_pedestal_hero.png", primary_cam, 150),
    ]
    for fn, cam_obj, frame in gallery_jobs:
        scene.camera = cam_obj
        scene.frame_set(frame)
        scene.render.filepath = os.path.join(args.output_dir, fn)
        print(f"[Render Test A] {fn} (cam={cam_obj.name})...")
        bpy.ops.render.render(write_still=True)

    # --- Test B: Separate Neutral Studio Lighting (1 render, in-memory only) ---
    switch_to_neutral_studio(scene, base, fwd, right)
    scene.view_settings.exposure = 0.0
    scene.camera = cams["neutral_studio"]
    scene.frame_set(150)
    scene.render.filepath = os.path.join(args.output_dir, "07_neutral_studio_full.png")
    print("[Render Test B] 07_neutral_studio_full.png (Neutral Studio)...")
    bpy.ops.render.render(write_still=True)

    print("[BottleMat V1] All 8 comparison renders completed successfully.")


if __name__ == "__main__":
    main()
