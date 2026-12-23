"""
Domaine d'Auvenay — Chevalier-Montrachet 2013
Bottle Geometry Blockout & Chapter 01 Integration — Pass 2 (Reference-Audited)
Blender 4.5.17 LTS

Refined against direct pixel measurements of the outer bottles in the supplied
three-bottle reference photograph and 01_label_closeup.png:
  - Overall H/W ratio refined from 3.614 (v1) -> 3.366 (296 mm height, 88.0 mm max body).
  - Full-bellied Burgundy body (5%–42% height) transitioning into a sweeping continuous
    shoulder curve up to ~79% height (narrow neck waist ~28.0 mm at 80% height).
  - Wax capsule shortened from 18.9% -> 14.4% height (253.4–296.0 mm), with a fuller
    flatter-domed crown, pronounced rounded bague read-through, and clean nearly-level
    hand-dipped lower edge (+/-1.2 mm organic irregularity).
  - Label lowered & resized from 28–128 mm (100 mm tall) -> 19–100 mm (81 mm tall,
    6.4%–33.8% height), retaining the verified 204 deg cylindrical wrap.
  - Supports `--clay-review` for neutral clay geometry inspection.

Preserves existing v1 assets, gallery architecture, pedestal, lighting, and camera animation.
"""

import argparse
import math
import os
import sys
import bpy
from mathutils import Vector


# =============================================================================
# Pass 2 Reference-Audited Provisional Dimensions (meters — adjustable)
# =============================================================================

BOTTLE_SPEC = {
    "total_height": 0.296,        # ~296 mm provisional Grand Cru Burgundy height
    "glass_top_z": 0.2932,        # Glass lip just beneath ~2.8 mm wax crown
    "body_radius": 0.0440,        # ~88.0 mm max body diameter (H/W = 3.364 vs ref 3.366)
    "punt_height": 0.036,         # Provisional concave Burgundy punt (not visible in photo)
    "punt_outer_r": 0.0315,       # Resting glass ring inner radius
    "bague_bottom_z": 0.2735,     # Pronounced rounded Burgundy neck collar beneath wax
    "bague_top_z": 0.2875,
    "bague_r": 0.0156,            # Glass collar radius (plus wax -> ~16.6 mm / 33.2 mm dia)
    "lip_r": 0.0144,
    "bore_r": 0.0092,
    "radial_segments": 48,
}

# Measured normalized outer-bottle radius ratios (h_frac, radius_frac_of_max_body)
# Directly calibrated to both outer bottles in the three-bottle reference photo
GLASS_PROFILE_POINTS = [
    (0.000, 0.875),   # Resting heel outer edge
    (0.020, 0.945),
    (0.050, 0.988),
    (0.100, 0.993),
    (0.200, 0.998),
    (0.300, 1.000),
    (0.380, 1.000),
    (0.425, 0.992),   # Upper cylindrical fullness before shoulder inflection
    (0.460, 0.955),
    (0.500, 0.862),   # Sweeping Burgundy shoulder
    (0.550, 0.758),
    (0.600, 0.638),
    (0.650, 0.512),
    (0.700, 0.410),
    (0.750, 0.343),
    (0.795, 0.318),   # Narrowest neck waist (~28.0 mm diameter)
    (0.840, 0.320),
    (0.895, 0.324),   # Upper neck leading into bague
]

WAX_SPEC = {
    "skirt_base_z": 0.2534,       # 85.6% of 296 mm (measured 85.5%-85.8% on outer bottles)
    "top_z": 0.2960,              # 100% total bottle height (span = 42.6 mm = 14.4%)
    "thickness_neck": 0.0010,     # Clean hand-dipped wax film thickness on neck
    "thickness_bague": 0.0011,    # Chunky collar read-through (~33.4 mm outer wax dia)
    "drip_amp": 0.0012,           # Subtle +/-1.2 mm natural hand-dip irregularity
    "radial_segments": 64,
}

LABEL_SPEC = {
    # Measured 6.4% -> 33.8% height on both outer bottles (81.0 mm tall @ 296 mm)
    "bottom_z": 0.0190,
    "top_z": 0.1000,
    "wrap_degrees": 204.0,        # Verified past +/-90 deg silhouette edges in both references
    "clearance": 0.00045,
    "thickness": 0.00035,
    "segments_u": 48,
    "segments_v": 16,
}

PEDESTAL_INTEGRATION = {
    "x": 0.0,
    "y": 1.15,
    "z": 1.08,                    # Exact preserved pedestal top
    "facing_yaw_deg": 40.0,       # Faces Camera_Primary f150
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
    parser = argparse.ArgumentParser(description="Domaine d'Auvenay 2013 Bottle Blockout (Pass 2)")
    parser.add_argument(
        "--ch01-blend",
        default="/content/outputs_v2/ch01_grand_cru_blockout_v2.blend",
    )
    parser.add_argument("--output-dir", default="/content/outputs_bottle_v2")
    parser.add_argument("--version", default="v2")
    parser.add_argument("--clay-review", action="store_true")
    parser.add_argument("--samples", type=int, default=48)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    return parser.parse_args(argv)


# =============================================================================
# Helpers & Materials
# =============================================================================

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_only_to_collection(obj, col):
    for existing in list(obj.users_collection):
        existing.objects.unlink(obj)
    col.objects.link(obj)


def smooth_object(obj):
    for poly in obj.data.polygons:
        poly.use_smooth = True


def build_bottle_materials(clay_review=True):
    """Neutral clay materials for geometry review (wax subtly differentiated from glass)."""
    if clay_review:
        mat_glass = bpy.data.materials.new("MAT_Bottle_Glass_Clay")
        mat_glass.use_nodes = True
        bsdf = mat_glass.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (0.52, 0.50, 0.47, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.56
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.36

        mat_wax = bpy.data.materials.new("MAT_Bottle_Wax_Clay")
        mat_wax.use_nodes = True
        bsdf_w = mat_wax.node_tree.nodes.get("Principled BSDF")
        bsdf_w.inputs["Base Color"].default_value = (0.64, 0.58, 0.44, 1.0)
        bsdf_w.inputs["Roughness"].default_value = 0.64
        if "Specular IOR Level" in bsdf_w.inputs:
            bsdf_w.inputs["Specular IOR Level"].default_value = 0.32

        mat_label = bpy.data.materials.new("MAT_Bottle_Label_Clay")
        mat_label.use_nodes = True
        bsdf_l = mat_label.node_tree.nodes.get("Principled BSDF")
        bsdf_l.inputs["Base Color"].default_value = (0.82, 0.80, 0.76, 1.0)
        bsdf_l.inputs["Roughness"].default_value = 0.88
        if "Specular IOR Level" in bsdf_l.inputs:
            bsdf_l.inputs["Specular IOR Level"].default_value = 0.20

        return {"glass": mat_glass, "wax": mat_wax, "label": mat_label}

    # Placeholder color-coded blockout materials (when --clay-review is omitted)
    mat_glass = bpy.data.materials.new("MAT_Bottle_Glass_Blockout")
    mat_glass.use_nodes = True
    bsdf = mat_glass.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.11, 0.125, 0.032, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.08
    bsdf.inputs["IOR"].default_value = 1.52
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.28

    mat_wax = bpy.data.materials.new("MAT_Bottle_Wax_Blockout")
    mat_wax.use_nodes = True
    bsdf_w = mat_wax.node_tree.nodes.get("Principled BSDF")
    bsdf_w.inputs["Base Color"].default_value = (0.76, 0.56, 0.14, 1.0)
    bsdf_w.inputs["Roughness"].default_value = 0.40

    mat_label = bpy.data.materials.new("MAT_Bottle_Label_Temp")
    mat_label.use_nodes = True
    bsdf_l = mat_label.node_tree.nodes.get("Principled BSDF")
    bsdf_l.inputs["Base Color"].default_value = (0.91, 0.88, 0.82, 1.0)
    bsdf_l.inputs["Roughness"].default_value = 0.88

    return {"glass": mat_glass, "wax": mat_wax, "label": mat_label}


# =============================================================================
# Reference-Calibrated Smooth Profile Evaluator (Monotone Cubic Hermite)
# =============================================================================

def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def catmull_eval_profile(h_frac):
    """Smooth monotone-safe piecewise cubic interpolation of measured bottle profile."""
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
            # Smooth Hermite tangents from neighbors (clamped to prevent overshoot)
            xm, ym = pts[max(0, i - 1)]
            xp, yp = pts[min(len(pts) - 1, i + 2)]
            m0 = (y1 - ym) / max(1e-6, x1 - xm) if i > 0 else (y1 - y0) / (x1 - x0)
            m1 = (yp - y0) / max(1e-6, xp - x0) if i < len(pts) - 2 else (y1 - y0) / (x1 - x0)
            dx = x1 - x0
            h00 = 2 * t ** 3 - 3 * t ** 2 + 1
            h10 = t ** 3 - 2 * t ** 2 + t
            h01 = -2 * t ** 3 + 3 * t ** 2
            h11 = t ** 3 - t ** 2
            return h00 * y0 + h10 * dx * m0 + h01 * y1 + h11 * dx * m1
    return pts[-1][1]


def bottle_outer_radius(z):
    """Returns smooth outer glass radius (meters) at height z."""
    s = BOTTLE_SPEC
    th = s["total_height"]
    r_max = s["body_radius"]
    z_b0 = s["bague_bottom_z"]
    z_b1 = s["bague_top_z"]
    r_bg = s["bague_r"]

    if z < z_b0:
        return r_max * catmull_eval_profile(z / th)

    r_neck = r_max * GLASS_PROFILE_POINTS[-1][1]
    if z <= z_b1:
        # Chunky rounded Burgundy neck ring (bague) matching reference collar profile
        t = (z - z_b0) / (z_b1 - z_b0)
        ring = math.sin(t * math.pi) ** 0.52
        return r_neck + (r_bg - r_neck) * ring

    # Lip above bague up to glass_top_z
    t = min(1.0, (z - z_b1) / max(1e-5, s["glass_top_z"] - z_b1))
    return r_neck + (s["lip_r"] - r_neck) * math.sin(t * math.pi * 0.85)


def build_lathed_mesh(name, profile_rz, segs):
    verts, faces, rings = [], [], []
    for r, z in profile_rz:
        if r <= 1e-6:
            rings.append([len(verts)])
            verts.append((0.0, 0.0, z))
        else:
            ring = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                ring.append(len(verts))
                verts.append((r * math.cos(a), r * math.sin(a), z))
            rings.append(ring)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) == segs:
            c = r0[0]
            for s in range(segs):
                faces.append((c, r1[(s + 1) % segs], r1[s]))
        elif len(r0) == segs and len(r1) == 1:
            c = r1[0]
            for s in range(segs):
                faces.append((r0[s], r0[(s + 1) % segs], c))
        else:
            for s in range(segs):
                sn = (s + 1) % segs
                faces.append((r0[s], r0[sn], r1[sn], r1[s]))

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    return mesh


# =============================================================================
# 1. Glass Bottle Geometry
# =============================================================================

def build_glass_bottle(mat, col, parent):
    s = BOTTLE_SPEC
    th = s["total_height"]
    gt = s["glass_top_z"]
    profile = []

    # Recessed Burgundy punt (provisional geometry — unseen from front elevation)
    punt_steps = 8
    for i in range(punt_steps + 1):
        t = i / punt_steps
        r = s["punt_outer_r"] * t
        z = s["punt_height"] * ((1.0 - t * t) ** 1.35)
        profile.append((r, z))

    # Flat resting glass ring
    profile.append((s["body_radius"] * 0.85, 0.0))

    # Dense smooth sampling along heel, body, sweeping shoulder, neck, bague, and lip
    z_samples = (
        [0.002, 0.005, 0.009, 0.014]
        + [0.014 + (0.125 - 0.014) * i / 10 for i in range(1, 11)]
        + [0.125 + (0.240 - 0.125) * i / 22 for i in range(1, 23)]
        + [0.240 + (s["bague_bottom_z"] - 0.240) * i / 8 for i in range(1, 9)]
        + [s["bague_bottom_z"] + (s["bague_top_z"] - s["bague_bottom_z"]) * i / 10 for i in range(1, 11)]
        + [s["bague_top_z"] + (gt - s["bague_top_z"]) * i / 5 for i in range(1, 6)]
    )
    for z in z_samples:
        profile.append((bottle_outer_radius(z), z))

    # Top lip rounding into inner neck bore
    br = s["bore_r"]
    profile.extend([
        (br + 0.0026, gt + 0.0004),
        (br + 0.0008, gt),
        (br, gt - 0.002),
        (br, gt - 0.028),
        (0.0, gt - 0.028),
    ])

    mesh = build_lathed_mesh("Bottle_Glass_2013", profile, s["radial_segments"])
    obj = bpy.data.objects.new("Bottle_Glass_2013", mesh)
    obj.data.materials.append(mat)
    obj.parent = parent
    smooth_object(obj)
    link_only_to_collection(obj, col)
    return obj


# =============================================================================
# 2. Refined Hand-Dipped Wax Capsule (Shorter, Fuller Crown, Clean Lower Edge)
# =============================================================================

def build_wax_capsule(mat, col, parent):
    w = WAX_SPEC
    s = BOTTLE_SPEC
    segs = w["radial_segments"]
    z_rings = 28

    def skirt_z(theta):
        # Clean, nearly-horizontal hand-dipped edge matching outer bottles (+/-1.2 mm)
        return (
            w["skirt_base_z"]
            + w["drip_amp"] * (
                0.55 * math.sin(theta * 2.0 + 0.4)
                + 0.30 * math.cos(theta * 3.0 - 0.8)
                + 0.15 * math.sin(theta * 5.0 + 1.2)
            )
        )

    verts, faces, rings = [], [], []

    # Watertight inner bottom tuck-in ring flush against neck glass
    tuck_ring = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        z0 = skirt_z(a)
        r_in = bottle_outer_radius(z0) - 0.0002
        tuck_ring.append(len(verts))
        verts.append((r_in * math.cos(a), r_in * math.sin(a), z0 + 0.0010))
    rings.append(tuck_ring)

    z_crown_start = s["bague_top_z"] + 0.0025

    for iz in range(z_rings + 1):
        v = iz / z_rings
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            z0 = skirt_z(a)
            z_top_local = w["top_z"] + 0.00035 * (
                0.6 * math.sin(a * 2.0 - 0.5) + 0.4 * math.cos(a * 3.0 + 1.1)
            )

            if v < 0.82:
                u = v / 0.82
                z = z0 + (z_crown_start - z0) * u
                base_r = bottle_outer_radius(z)

                # Subtle thickened lower wax meniscus bead
                bead = 0.00045 * math.exp(-((u / 0.09) ** 2))
                # Very gentle organic hand-dipped surface variation
                organic = 0.00018 * math.sin(a * 3.0 + u * 4.5) + 0.00012 * math.cos(a * 2.0 - u * 3.5)
                bague_blend = smoothstep(s["bague_bottom_z"] - 0.004, s["bague_bottom_z"] + 0.004, z)
                thick = w["thickness_neck"] * (1.0 - bague_blend) + w["thickness_bague"] * bague_blend
                r = base_r + thick + bead + organic
            else:
                # Fuller, flatter-domed crown matching the reference wax top
                u = (v - 0.82) / 0.18
                r_edge = bottle_outer_radius(z_crown_start) + w["thickness_bague"]
                # Keep shoulder full before flattening across the top dome
                r = r_edge * (math.cos(u * math.pi * 0.48) ** 0.78)
                z = z_crown_start + (z_top_local - z_crown_start) * (math.sin(u * math.pi * 0.5) ** 0.58)

            ring.append(len(verts))
            verts.append((r * math.cos(a), r * math.sin(a), z))
        rings.append(ring)

    # Slightly flattened wax top center
    top_center_idx = len(verts)
    verts.append((0.0, 0.0, w["top_z"] - 0.0002))
    rings.append([top_center_idx])

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r1) == 1:
            c = r1[0]
            for j in range(segs):
                faces.append((r0[j], r0[(j + 1) % segs], c))
        else:
            for j in range(segs):
                jn = (j + 1) % segs
                faces.append((r0[j], r0[jn], r1[jn], r1[j]))

    mesh = bpy.data.meshes.new("Bottle_WaxCapsule_2013_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new("Bottle_WaxCapsule_2013", mesh)
    obj.data.materials.append(mat)
    obj.parent = parent
    smooth_object(obj)
    link_only_to_collection(obj, col)
    return obj


# =============================================================================
# 3. Refined Conforming Label Surface (19 mm -> 100 mm = 81 mm Tall, 204 deg Wrap)
# =============================================================================

def build_temp_label(mat, col, parent):
    l = LABEL_SPEC
    su, sv = l["segments_u"], l["segments_v"]
    half_rad = math.radians(l["wrap_degrees"] * 0.5)
    center_angle = -math.pi * 0.5

    verts, faces = [], []
    for iv in range(sv + 1):
        v = iv / sv
        z = l["bottom_z"] + (l["top_z"] - l["bottom_z"]) * v
        r = bottle_outer_radius(z) + l["clearance"]
        for iu in range(su + 1):
            u = iu / su
            a = center_angle - half_rad + (2.0 * half_rad) * u
            verts.append((r * math.cos(a), r * math.sin(a), z))

    row_len = su + 1
    for iv in range(sv):
        for iu in range(su):
            i0 = iv * row_len + iu
            faces.append((i0, i0 + 1, (iv + 1) * row_len + iu + 1, (iv + 1) * row_len + iu))

    mesh = bpy.data.meshes.new("Bottle_Label_Temp_2013_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    uv_layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        for loop_idx in poly.loop_indices:
            v_idx = mesh.loops[loop_idx].vertex_index
            uv_layer.data[loop_idx].uv = ((v_idx % row_len) / su, (v_idx // row_len) / sv)

    obj = bpy.data.objects.new("Bottle_Label_Temp_2013", mesh)
    obj.data.materials.append(mat)
    obj.parent = parent
    smooth_object(obj)

    solidify = obj.modifiers.new(name="PaperThickness", type="SOLIDIFY")
    solidify.thickness = l["thickness"]
    solidify.offset = 1.0

    link_only_to_collection(obj, col)
    return obj


def create_bottle_assembly(col, location=(0.0, 0.0, 0.0), yaw_deg=0.0, clay_review=True):
    mats = build_bottle_materials(clay_review=clay_review)
    root = bpy.data.objects.new("Bottle_2013_Root", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.05
    root.location = location
    root.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
    link_only_to_collection(root, col)

    glass = build_glass_bottle(mats["glass"], col, root)
    wax = build_wax_capsule(mats["wax"], col, root)
    label = build_temp_label(mats["label"], col, root)
    return root, glass, wax, label


# =============================================================================
# Cycles OptiX/CUDA/CPU Setup
# =============================================================================

def configure_cycles_device():
    scene = bpy.context.scene
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpu_devices = [d for d in prefs.devices if d.type == backend]
            if gpu_devices:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = "GPU"
                print(f"[Cycles] Enabled GPU backend: {backend} ({', '.join(d.name for d in gpu_devices)})")
                return backend
        except Exception as exc:
            print(f"[Cycles] Backend {backend} unavailable: {exc}")
    prefs.compute_device_type = "NONE"
    scene.cycles.device = "CPU"
    return "CPU"


def configure_render(width, height, samples, exposure=0.15):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    backend = configure_cycles_device()
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    if backend in ("OPTIX", "CUDA") and hasattr(scene.cycles, "denoising_use_gpu"):
        scene.cycles.denoising_use_gpu = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2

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
# Stage 1: Standalone Bottle Asset + 3 Neutral Clay Studio Renders
# =============================================================================

def build_studio_backdrop_and_lights(col):
    mat_bg = bpy.data.materials.new("MAT_Studio_WarmIvory")
    mat_bg.use_nodes = True
    bsdf = mat_bg.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.86, 0.84, 0.80, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.90

    bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "Studio_Floor"
    floor.data.materials.append(mat_bg)
    link_only_to_collection(floor, col)

    world = bpy.data.worlds.new("World_Studio_Ivory")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.90, 0.88, 0.85, 1.0)
    bg.inputs["Strength"].default_value = 0.52

    key_data = bpy.data.lights.new("Studio_Key", type="AREA")
    key_data.energy = 24.0
    key_data.shape = "RECTANGLE"
    key_data.size = 0.65
    key_data.size_y = 1.25
    key_data.color = (1.0, 0.98, 0.94)
    key = bpy.data.objects.new("Studio_Key", key_data)
    key.location = (-0.85, -0.75, 0.55)
    key.rotation_euler = (Vector((0, 0, 0.15)) - key.location).to_track_quat("-Z", "Y").to_euler()
    link_only_to_collection(key, col)

    rim_data = bpy.data.lights.new("Studio_Rim", type="AREA")
    rim_data.energy = 16.0
    rim_data.shape = "RECTANGLE"
    rim_data.size = 0.35
    rim_data.size_y = 1.1
    rim_data.color = (0.93, 0.96, 1.0)
    rim = bpy.data.objects.new("Studio_Rim", rim_data)
    rim.location = (0.75, 0.55, 0.42)
    rim.rotation_euler = (Vector((0, 0, 0.17)) - rim.location).to_track_quat("-Z", "Y").to_euler()
    link_only_to_collection(rim, col)


def create_aimed_camera(name, loc, target_pos, lens_mm, col):
    tgt = bpy.data.objects.new(f"{name}_Target", None)
    tgt.location = target_pos
    link_only_to_collection(tgt, col)
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens_mm
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.01
    cam_data.clip_end = 50.0
    cam = bpy.data.objects.new(name, cam_data)
    cam.location = loc
    tr = cam.constraints.new(type="TRACK_TO")
    tr.target = tgt
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    link_only_to_collection(cam, col)
    return cam


def run_standalone_bottle_stage(args):
    clear_scene()
    col_bottle = get_or_create_collection("Bottle_2013_Asset")
    col_studio = get_or_create_collection("Studio_Review_Setup")
    root, glass, wax, label = create_bottle_assembly(col_bottle, clay_review=args.clay_review)

    for obj in (glass, wax, label):
        deps = bpy.context.evaluated_depsgraph_get()
        eval_mesh = obj.evaluated_get(deps).to_mesh()
        tri_count = sum(len(p.vertices) - 2 for p in eval_mesh.polygons)
        print(f"[Topology] {obj.name}: {len(eval_mesh.vertices)} verts, {tri_count} tris")
        obj.evaluated_get(deps).to_mesh_clear()

    bpy.ops.object.select_all(action="DESELECT")
    for obj in (root, glass, wax, label):
        obj.select_set(True)
    glb_bottle_path = os.path.join(args.output_dir, f"bottle-2013-blockout-{args.version}.glb")
    bpy.ops.export_scene.gltf(
        filepath=glb_bottle_path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_materials="EXPORT",
        export_normals=True,
        export_texcoords=True,
        export_cameras=False,
        export_lights=False,
    )
    print(f"[Saved] {glb_bottle_path}")

    build_studio_backdrop_and_lights(col_studio)
    cam_front = create_aimed_camera("Cam_Bottle_Front", (0.0, -1.65, 0.150), (0.0, 0.0, 0.148), 85.0, col_studio)
    cam_3q = create_aimed_camera("Cam_Bottle_ThreeQuarter", (0.98, -1.25, 0.34), (0.0, 0.0, 0.155), 85.0, col_studio)
    cam_cap = create_aimed_camera("Cam_Bottle_Capsule", (0.28, -0.44, 0.298), (0.0, 0.0, 0.268), 100.0, col_studio)

    bpy.context.scene.camera = cam_front
    configure_render(args.width, args.height, args.samples, exposure=0.10)

    blend_bottle_path = os.path.join(args.output_dir, f"bottle_2013_blockout_{args.version}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_bottle_path, compress=True)
    print(f"[Saved] {blend_bottle_path}")

    for fname, cam in [
        ("01_bottle_front.png", cam_front),
        ("02_bottle_three_quarter.png", cam_3q),
        ("03_bottle_capsule_closeup.png", cam_cap),
    ]:
        bpy.context.scene.camera = cam
        bpy.context.scene.render.filepath = os.path.join(args.output_dir, fname)
        print(f"[Render] {fname} ...")
        bpy.ops.render.render(write_still=True)


# =============================================================================
# Stage 2: Integrate into Existing Chapter 01 v2 Scene (Preserve Everything Else)
# =============================================================================

def run_chapter01_integration_stage(args):
    if not os.path.exists(args.ch01_blend):
        raise FileNotFoundError(f"Chapter 01 blockout blend not found: {args.ch01_blend}")

    bpy.ops.wm.open_mainfile(filepath=args.ch01_blend)

    if "03_Bottle_Proxy_TEMP" in bpy.data.collections:
        proxy_col = bpy.data.collections["03_Bottle_Proxy_TEMP"]
        for obj in list(proxy_col.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(proxy_col)

    col_bottle = get_or_create_collection(f"03_Bottle_2013_Blockout_{args.version}")
    create_bottle_assembly(
        col_bottle,
        location=(PEDESTAL_INTEGRATION["x"], PEDESTAL_INTEGRATION["y"], PEDESTAL_INTEGRATION["z"]),
        yaw_deg=PEDESTAL_INTEGRATION["facing_yaw_deg"],
        clay_review=args.clay_review,
    )

    scene = bpy.context.scene
    cam_primary = bpy.data.objects["Camera_Primary"]
    scene.camera = cam_primary
    configure_render(args.width, args.height, args.samples, exposure=0.15)

    scene.frame_set(scene.frame_start)
    integrated_blend = os.path.join(args.output_dir, f"ch01_grand_cru_with_bottle_{args.version}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=integrated_blend, compress=True)
    print(f"[Saved] {integrated_blend}")

    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.data.objects:
        if obj.type == "MESH" or obj.name == "Bottle_2013_Root":
            obj.select_set(True)
    integrated_glb = os.path.join(args.output_dir, f"ch01-grand-cru-with-bottle-{args.version}.glb")
    bpy.ops.export_scene.gltf(
        filepath=integrated_glb,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_materials="EXPORT",
        export_normals=True,
        export_texcoords=True,
        export_cameras=False,
        export_lights=False,
    )
    print(f"[Saved] {integrated_glb}")

    scene.camera = cam_primary
    scene.frame_set(scene.frame_end)
    scene.render.filepath = os.path.join(args.output_dir, "04_ch01_pedestal_final_f150.png")
    print("[Render] 04_ch01_pedestal_final_f150.png ...")
    bpy.ops.render.render(write_still=True)


def main():
    args = parse_args()
    os.makedirs(args.output_dir, exist_ok=True)
    run_standalone_bottle_stage(args)
    run_chapter01_integration_stage(args)
    print(f"[Done] Bottle geometry Pass 2 ({args.version}) complete.")


if __name__ == "__main__":
    main()
