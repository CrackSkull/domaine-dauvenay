"""
Domaine d'Auvenay — Chapter 01: The Grand Cru
Phase 1 Architectural Environment Blockout — Revision 2 (Cinematic Reveal)
Blender 4.5.17 LTS

Preserves:
  - Room dimensions (7.20 m x 8.80 m x 4.80 m), warm ivory & pale limestone palette.
  - Approved natural directional sunlight (energy 6.0, warm daylight, 2.2 deg, ~33 deg elev)
    and restrained cool-neutral sky fill (0.85) with AgX Base Contrast.
  - Temporary Burgundy wine bottle scale proxy (29.6 cm tall, 8.2 cm diameter).

Refinements in v2:
  1. Slimmer, understated cylindrical limestone pedestal (360 mm diameter, 1.08 m height)
     positioned at (0.0, 1.15, 0.0) so it rests cleanly inside the existing Window 1 sunbeam.
  2. Subtle French chateau architectural refinements: stepped window reveals & apron sills,
     two-tier stepped baseboards, two-step ceiling cornice, restrained back-bay architectural
     recess, and a foreground gallery entry pier on +X for the cinematic opening reveal.
  3. 5-second (150-frame @ 30 fps) cinematic camera reveal:
     - Frame 1 (Opening): Entering the gallery; bottle/pedestal partially veiled by the
       shaded limestone entry pier foreground element.
     - Frame 75 (Discovery): Smooth forward-left glide past the threshold revealing the
       pedestal and bottle emerging into natural sunlight.
     - Frame 150 (Final Reveal): Editorial hero composition combining window-angle depth
       with commanding bottle prominence.
  4. Automated per-frame camera clearance check against all architecture.

Usage (headless):
  blender --background --python ch01_grand_cru_blockout.py -- \
      --output-dir /content/outputs_v2 --samples 32 --width 1280 --height 720
"""

import argparse
import math
import os
import sys
import bpy
from mathutils import Vector


# =============================================================================
# Scene Parameters (all dimensions in meters — preserved room & lighting)
# =============================================================================

ROOM = {
    "x_min": -3.60,       # Left window wall interior face
    "x_max": 3.60,        # Right solid wall interior face  (width = 7.20 m)
    "y_min": -5.00,       # Rear wall behind camera
    "y_max": 3.80,        # Back focal architectural wall   (depth = 8.80 m)
    "height": 4.80,       # Noble French chateau ceiling height
    "wall_thick": 0.45,   # Deep limestone wall reveal thickness
    "baseboard_h": 0.16,
    "baseboard_d": 0.026,
    "cornice_h": 0.22,
    "cornice_d": 0.065,
}

ENTRY_PIER = {
    # Restrained architectural gallery entry threshold pier on right foreground (+X)
    "x_inner": 1.75,      # Projects from right wall (3.60) inward to 1.75
    "y_rear": -2.70,
    "y_front": -2.30,     # 0.40 m deep limestone pier
    "lintel_bottom": 4.02,
}

WINDOWS = {
    "centers_y": [-2.10, 0.20, 2.50],  # Three tall gallery bays along -X wall
    "width": 1.30,
    "sill_z": 0.52,
    "top_z": 4.02,                      # 3.50 m tall openings
    "mullion_w": 0.032,
    "mullion_d": 0.05,
    "transom_z": 3.15,
}

PEDESTAL = {
    "x": 0.0,
    "y": 1.15,             # Placed cleanly within existing Window 1 sunbeam
    "radius": 0.18,        # 360 mm diameter (refined from 460 mm)
    "height": 1.08,        # Preserved exhibition plinth height
    "plinth_r": 0.205,     # Subtle stepped base (410 mm diameter)
    "plinth_h": 0.055,
    "reveal_r": 0.172,     # Fine 8 mm recessed shadow joint above base
    "reveal_h": 0.010,
}

BOTTLE_PROXY = {
    # Preserved standard Burgundy bottle silhouette (temporary blockout proxy only)
    "base_r": 0.041,       # 8.2 cm diameter
    "body_h": 0.135,
    "shoulder_h": 0.215,
    "neck_r": 0.0155,
    "total_h": 0.296,      # 29.6 cm total height
    "lip_r": 0.0175,
    "lip_h": 0.014,
}

ANIMATION = {
    "fps": 30,
    "frame_start": 1,
    "frame_mid": 75,
    "frame_end": 150,      # 5.0 seconds deliberate editorial reveal
}


# =============================================================================
# CLI Argument Parsing
# =============================================================================

def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []

    parser = argparse.ArgumentParser(description="Chapter 01 Blockout Generator (v2)")
    parser.add_argument("--output-dir", default="/content/outputs_v2")
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--skip-renders", action="store_true")
    return parser.parse_args(argv)


# =============================================================================
# Helpers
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


def link_to_collection(obj, col):
    for existing in list(obj.users_collection):
        existing.objects.unlink(obj)
    col.objects.link(obj)


def create_material(name, base_color, roughness=0.75, metallic=0.0, specular=0.45):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    return mat


def create_box(name, center, size, mat, col, bevel_width=0.0):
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


def assign_smooth(obj):
    for poly in obj.data.polygons:
        poly.use_smooth = True


# =============================================================================
# Materials (Preserved Warm Ivory & Pale Limestone Palette)
# =============================================================================

def build_materials():
    return {
        "wall_ivory": create_material(
            "MAT_Wall_WarmIvory", (0.83, 0.79, 0.73), roughness=0.82, specular=0.35
        ),
        "limestone_trim": create_material(
            "MAT_Limestone_Trim", (0.76, 0.71, 0.63), roughness=0.74, specular=0.40
        ),
        "floor_limestone": create_material(
            "MAT_Floor_BurgundyLimestone", (0.74, 0.69, 0.61), roughness=0.58, specular=0.48
        ),
        "ceiling_plaster": create_material(
            "MAT_Ceiling_ChalkIvory", (0.88, 0.85, 0.80), roughness=0.88, specular=0.30
        ),
        "pedestal_stone": create_material(
            "MAT_Pedestal_HonedLimestone", (0.80, 0.75, 0.68), roughness=0.62, specular=0.45
        ),
        "window_bronze": create_material(
            "MAT_Window_MutedBronze", (0.14, 0.12, 0.10), roughness=0.45, metallic=0.65
        ),
        "proxy_body": create_material(
            "MAT_Proxy_BottleSilhouette", (0.19, 0.17, 0.16), roughness=0.88, specular=0.20
        ),
        "proxy_band": create_material(
            "MAT_Proxy_LabelBand", (0.78, 0.73, 0.65), roughness=0.90, specular=0.15
        ),
    }


# =============================================================================
# 1. Refined Architecture (Preserved Room Shell + Subtle Chateau Detailing)
# =============================================================================

def build_architecture(mats, col):
    x_min, x_max = ROOM["x_min"], ROOM["x_max"]
    y_min, y_max = ROOM["y_min"], ROOM["y_max"]
    h, wt = ROOM["height"], ROOM["wall_thick"]
    width, depth = x_max - x_min, y_max - y_min
    cx, cy = (x_min + x_max) * 0.5, (y_min + y_max) * 0.5

    # --- Floor: large-format honed limestone slabs with 4 mm shadow joints ---
    slab_w, slab_d, joint, slab_thick = 1.20, 1.20, 0.004, 0.08
    create_box(
        "Floor_Subplane",
        (cx, cy, -slab_thick * 0.5 - 0.003),
        (width + wt * 2, depth + wt * 2, slab_thick),
        mats["limestone_trim"],
        col,
    )
    nx, ny = int(math.ceil(width / slab_w)), int(math.ceil(depth / slab_d))
    start_x = x_min + (width - nx * slab_w) * 0.5
    start_y = y_min + (depth - ny * slab_d) * 0.5
    for ix in range(nx):
        for iy in range(ny):
            sx = start_x + (ix + 0.5) * slab_w
            sy = start_y + (iy + 0.5) * slab_d
            create_box(
                f"Floor_Slab_{ix}_{iy}",
                (sx, sy, -slab_thick * 0.5),
                (slab_w - joint, slab_d - joint, slab_thick),
                mats["floor_limestone"],
                col,
                bevel_width=0.002,
            )

    # --- Ceiling & Solid Perimeter Walls ---
    create_box(
        "Ceiling_Main",
        (cx, cy, h + wt * 0.5),
        (width + wt * 2, depth + wt * 2, wt),
        mats["ceiling_plaster"],
        col,
    )
    create_box(
        "Wall_Right",
        (x_max + wt * 0.5, cy, h * 0.5),
        (wt, depth + wt * 2, h),
        mats["wall_ivory"],
        col,
    )
    create_box(
        "Wall_Rear",
        (cx, y_min - wt * 0.5, h * 0.5),
        (width + wt * 2, wt, h),
        mats["wall_ivory"],
        col,
    )

    # --- Back Focal Wall (+Y) with Refined Recessed Architectural Bay ---
    create_box(
        "Wall_Back_Main",
        (cx, y_max + wt * 0.5, h * 0.5),
        (width + wt * 2, wt, h),
        mats["wall_ivory"],
        col,
    )
    bay_half_w = 1.90
    pier_depth = 0.18  # Slightly deeper architectural transition
    left_pier_w = (cx - bay_half_w) - x_min
    right_pier_w = x_max - (cx + bay_half_w)
    create_box(
        "Wall_Back_Pier_Left",
        (x_min + left_pier_w * 0.5, y_max - pier_depth * 0.5, h * 0.5),
        (left_pier_w, pier_depth, h),
        mats["wall_ivory"],
        col,
        bevel_width=0.004,
    )
    create_box(
        "Wall_Back_Pier_Right",
        (x_max - right_pier_w * 0.5, y_max - pier_depth * 0.5, h * 0.5),
        (right_pier_w, pier_depth, h),
        mats["wall_ivory"],
        col,
        bevel_width=0.004,
    )
    lintel_bottom = 4.02
    lintel_h = h - lintel_bottom
    create_box(
        "Wall_Back_Lintel",
        (cx, y_max - pier_depth * 0.5, lintel_bottom + lintel_h * 0.5),
        (bay_half_w * 2.0, pier_depth, lintel_h),
        mats["wall_ivory"],
        col,
        bevel_width=0.004,
    )
    # Subtle stepped inner jamb reveal lining the central back bay
    jamb_w, jamb_d = 0.055, 0.045
    create_box(
        "Wall_Back_Bay_Reveal_L",
        (cx - bay_half_w + jamb_w * 0.5, y_max - pier_depth + jamb_d * 0.5 + 0.02, lintel_bottom * 0.5),
        (jamb_w, jamb_d, lintel_bottom),
        mats["limestone_trim"],
        col,
        bevel_width=0.003,
    )
    create_box(
        "Wall_Back_Bay_Reveal_R",
        (cx + bay_half_w - jamb_w * 0.5, y_max - pier_depth + jamb_d * 0.5 + 0.02, lintel_bottom * 0.5),
        (jamb_w, jamb_d, lintel_bottom),
        mats["limestone_trim"],
        col,
        bevel_width=0.003,
    )
    create_box(
        "Wall_Back_Bay_Reveal_Top",
        (cx, y_max - pier_depth + jamb_d * 0.5 + 0.02, lintel_bottom - jamb_w * 0.5),
        (bay_half_w * 2.0 - jamb_w * 2.0, jamb_d, jamb_w),
        mats["limestone_trim"],
        col,
        bevel_width=0.003,
    )

    # --- Foreground Gallery Entry Pier (+X threshold for cinematic opening reveal) ---
    ep_x0 = ENTRY_PIER["x_inner"]
    ep_y0 = ENTRY_PIER["y_rear"]
    ep_y1 = ENTRY_PIER["y_front"]
    ep_w = x_max - ep_x0
    ep_d = ep_y1 - ep_y0
    ep_cy = (ep_y0 + ep_y1) * 0.5
    create_box(
        "Gallery_Entry_Pier",
        (ep_x0 + ep_w * 0.5, ep_cy, h * 0.5),
        (ep_w, ep_d, h),
        mats["wall_ivory"],
        col,
        bevel_width=0.005,
    )
    # Restrained stepped limestone return on the entry pier inner face
    create_box(
        "Gallery_Entry_Pier_Trim",
        (ep_x0 - 0.014, ep_cy, ENTRY_PIER["lintel_bottom"] * 0.5),
        (0.028, ep_d - 0.08, ENTRY_PIER["lintel_bottom"]),
        mats["limestone_trim"],
        col,
        bevel_width=0.003,
    )
    # Matching overhead gallery threshold beam spanning to the left wall
    ep_lintel_b = ENTRY_PIER["lintel_bottom"]
    ep_lintel_h = h - ep_lintel_b
    beam_w = ep_x0 - x_min
    create_box(
        "Gallery_Entry_Lintel",
        (x_min + beam_w * 0.5, ep_cy, ep_lintel_b + ep_lintel_h * 0.5),
        (beam_w, ep_d, ep_lintel_h),
        mats["wall_ivory"],
        col,
        bevel_width=0.004,
    )

    # --- Left Window Wall (-X) with Deep Stepped Limestone Reveals ---
    win_w, sill_z, top_z = WINDOWS["width"], WINDOWS["sill_z"], WINDOWS["top_z"]
    win_centers = sorted(WINDOWS["centers_y"])

    create_box(
        "Wall_Left_Spandrel_Lower",
        (x_min - wt * 0.5, cy, sill_z * 0.5),
        (wt, depth + wt * 2, sill_z),
        mats["wall_ivory"],
        col,
    )
    upper_h = h - top_z
    create_box(
        "Wall_Left_Spandrel_Upper",
        (x_min - wt * 0.5, cy, top_z + upper_h * 0.5),
        (wt, depth + wt * 2, upper_h),
        mats["wall_ivory"],
        col,
    )

    mid_h = top_z - sill_z
    mid_z = sill_z + mid_h * 0.5
    spans, cursor_y = [], y_min - wt
    for wy in win_centers:
        spans.append((cursor_y, wy - win_w * 0.5))
        cursor_y = wy + win_w * 0.5
    spans.append((cursor_y, y_max + wt))

    for idx, (sy0, sy1) in enumerate(spans):
        if sy1 - sy0 > 0.01:
            create_box(
                f"Wall_Left_Pier_{idx}",
                (x_min - wt * 0.5, (sy0 + sy1) * 0.5, mid_z),
                (wt, sy1 - sy0, mid_h),
                mats["wall_ivory"],
                col,
                bevel_width=0.004,
            )

    mw, md, transom_z = WINDOWS["mullion_w"], WINDOWS["mullion_d"], WINDOWS["transom_z"]
    frame_x = x_min - wt * 0.66  # Slightly deeper recess for richer reveal shadow

    for idx, wy in enumerate(win_centers):
        # Refined limestone sill with subtle lower apron lip
        create_box(
            f"Window_Sill_{idx}",
            (x_min - wt * 0.44 + 0.035, wy, sill_z + 0.024),
            (wt + 0.075, win_w + 0.08, 0.048),
            mats["limestone_trim"],
            col,
            bevel_width=0.004,
        )
        create_box(
            f"Window_Sill_Apron_{idx}",
            (x_min + 0.015, wy, sill_z - 0.022),
            (0.03, win_w + 0.03, 0.044),
            mats["limestone_trim"],
            col,
            bevel_width=0.003,
        )
        # Subtle stepped inner limestone reveal casing (jambs + head)
        rev_t = 0.032
        rev_d = wt * 0.42
        rev_x = x_min - rev_d * 0.5
        create_box(
            f"Window_Reveal_L_{idx}",
            (rev_x, wy - win_w * 0.5 + rev_t * 0.5, mid_z),
            (rev_d, rev_t, mid_h),
            mats["limestone_trim"],
            col,
            bevel_width=0.003,
        )
        create_box(
            f"Window_Reveal_R_{idx}",
            (rev_x, wy + win_w * 0.5 - rev_t * 0.5, mid_z),
            (rev_d, rev_t, mid_h),
            mats["limestone_trim"],
            col,
            bevel_width=0.003,
        )
        create_box(
            f"Window_Reveal_Top_{idx}",
            (rev_x, wy, top_z - rev_t * 0.5),
            (rev_d, win_w - rev_t * 2.0, rev_t),
            mats["limestone_trim"],
            col,
            bevel_width=0.003,
        )
        # Slender muted-bronze architectural window frames & mullions
        create_box(
            f"Window_Mullion_V_{idx}",
            (frame_x, wy, mid_z),
            (md, mw, mid_h),
            mats["window_bronze"],
            col,
        )
        create_box(
            f"Window_Transom_{idx}",
            (frame_x, wy, transom_z),
            (md, win_w, mw),
            mats["window_bronze"],
            col,
        )
        create_box(
            f"Window_Frame_L_{idx}",
            (frame_x, wy - win_w * 0.5 + mw * 0.5, mid_z),
            (md, mw, mid_h),
            mats["window_bronze"],
            col,
        )
        create_box(
            f"Window_Frame_R_{idx}",
            (frame_x, wy + win_w * 0.5 - mw * 0.5, mid_z),
            (md, mw, mid_h),
            mats["window_bronze"],
            col,
        )
        create_box(
            f"Window_Frame_T_{idx}",
            (frame_x, wy, top_z - mw * 0.5),
            (md, win_w, mw),
            mats["window_bronze"],
            col,
        )

    # --- Refined Two-Tier Stepped Limestone Baseboards ---
    bh, bd = ROOM["baseboard_h"], ROOM["baseboard_d"]
    cap_h, cap_d = 0.024, bd + 0.008

    def add_stepped_baseboard(name, center_x, center_y, sx, sy, orient_axis):
        create_box(
            name,
            (center_x, center_y, bh * 0.5),
            (sx, sy, bh),
            mats["limestone_trim"],
            col,
            bevel_width=0.003,
        )
        cx_cap, cy_cap = center_x, center_y
        sx_cap, sy_cap = sx, sy
        if orient_axis == "y":
            sy_cap = cap_d
        else:
            sx_cap = cap_d
        create_box(
            f"{name}_Cap",
            (cx_cap, cy_cap, bh + cap_h * 0.5),
            (sx_cap, sy_cap, cap_h),
            mats["limestone_trim"],
            col,
            bevel_width=0.002,
        )

    add_stepped_baseboard("Baseboard_Back_Bay", cx, y_max - bd * 0.5, bay_half_w * 2.0, bd, "y")
    add_stepped_baseboard(
        "Baseboard_Back_Pier_L", x_min + left_pier_w * 0.5, y_max - pier_depth - bd * 0.5, left_pier_w, bd, "y"
    )
    add_stepped_baseboard(
        "Baseboard_Back_Pier_R", x_max - right_pier_w * 0.5, y_max - pier_depth - bd * 0.5, right_pier_w, bd, "y"
    )
    add_stepped_baseboard("Baseboard_Left", x_min + bd * 0.5, cy, bd, depth, "x")
    add_stepped_baseboard("Baseboard_Right", x_max - bd * 0.5, cy, bd, depth, "x")
    # Entry pier front/rear baseboards
    add_stepped_baseboard(
        "Baseboard_Entry_Front", ep_x0 + ep_w * 0.5, ep_y1 + bd * 0.5, ep_w, bd, "y"
    )
    add_stepped_baseboard(
        "Baseboard_Entry_Rear", ep_x0 + ep_w * 0.5, ep_y0 - bd * 0.5, ep_w, bd, "y"
    )

    # --- Refined Two-Step Architectural Ceiling Cornice ---
    ch, cd = ROOM["cornice_h"], ROOM["cornice_d"]
    sub_h, sub_d = 0.065, cd * 0.55
    # Upper cornice band
    create_box("Cornice_Left", (x_min + cd * 0.5, cy, h - ch * 0.5), (cd, depth, ch), mats["ceiling_plaster"], col)
    create_box("Cornice_Right", (x_max - cd * 0.5, cy, h - ch * 0.5), (cd, depth, ch), mats["ceiling_plaster"], col)
    create_box(
        "Cornice_Back", (cx, y_max - pier_depth - cd * 0.5, h - ch * 0.5), (width, cd, ch), mats["ceiling_plaster"], col
    )
    # Lower stepped shadow ledge
    create_box(
        "Cornice_Left_Step",
        (x_min + sub_d * 0.5, cy, h - ch - sub_h * 0.5),
        (sub_d, depth, sub_h),
        mats["wall_ivory"],
        col,
        bevel_width=0.003,
    )
    create_box(
        "Cornice_Right_Step",
        (x_max - sub_d * 0.5, cy, h - ch - sub_h * 0.5),
        (sub_d, depth, sub_h),
        mats["wall_ivory"],
        col,
        bevel_width=0.003,
    )
    create_box(
        "Cornice_Back_Step",
        (cx, y_max - pier_depth - sub_d * 0.5, h - ch - sub_h * 0.5),
        (width, sub_d, sub_h),
        mats["wall_ivory"],
        col,
        bevel_width=0.003,
    )


# =============================================================================
# 2. Refined Pedestal (360 mm Diameter Monolithic Limestone Plinth)
# =============================================================================

def build_pedestal(mats, col):
    px, py = PEDESTAL["x"], PEDESTAL["y"]
    r, h = PEDESTAL["radius"], PEDESTAL["height"]
    pr, ph = PEDESTAL["plinth_r"], PEDESTAL["plinth_h"]
    rr, rh = PEDESTAL["reveal_r"], PEDESTAL["reveal_h"]

    # Subtle circular floor plinth base
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=pr, depth=ph, location=(px, py, ph * 0.5))
    base = bpy.context.active_object
    base.name = "Pedestal_PlinthBase"
    assign_smooth(base)
    mod = base.modifiers.new(name="Bevel", type="BEVEL")
    mod.width, mod.segments, mod.limit_method = 0.004, 2, "ANGLE"
    base.data.materials.append(mats["limestone_trim"])
    link_to_collection(base, col)

    # Fine shadow reveal joint between plinth base and monolith shaft
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=rr, depth=rh, location=(px, py, ph + rh * 0.5))
    reveal = bpy.context.active_object
    reveal.name = "Pedestal_BaseReveal"
    assign_smooth(reveal)
    reveal.data.materials.append(mats["limestone_trim"])
    link_to_collection(reveal, col)

    # Slimmer monolithic honed limestone cylinder (360 mm diameter)
    col_h = h - ph - rh
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=64, radius=r, depth=col_h, location=(px, py, ph + rh + col_h * 0.5)
    )
    shaft = bpy.context.active_object
    shaft.name = "Pedestal_Monolith"
    assign_smooth(shaft)
    mod = shaft.modifiers.new(name="Bevel", type="BEVEL")
    mod.width, mod.segments, mod.limit_method = 0.006, 3, "ANGLE"
    shaft.data.materials.append(mats["pedestal_stone"])
    link_to_collection(shaft, col)


# =============================================================================
# 3. Temporary Bottle Proxy (Preserved Scale Geometry — Do Not Model Final Yet)
# =============================================================================

def build_bottle_proxy(mats, col):
    px, py, pz = PEDESTAL["x"], PEDESTAL["y"], PEDESTAL["height"]
    br, bh, sh = BOTTLE_PROXY["base_r"], BOTTLE_PROXY["body_h"], BOTTLE_PROXY["shoulder_h"]
    nr, th, lr, lh = BOTTLE_PROXY["neck_r"], BOTTLE_PROXY["total_h"], BOTTLE_PROXY["lip_r"], BOTTLE_PROXY["lip_h"]

    segs = 16
    profile = [
        (0.0, 0.0), (br, 0.0), (br, bh),
        (br * 0.88, bh + (sh - bh) * 0.30),
        (br * 0.62, bh + (sh - bh) * 0.65),
        (nr * 1.15, sh), (nr, sh + 0.015),
        (nr, th - lh), (lr, th - lh), (lr, th), (0.0, th),
    ]
    verts, faces, ring_indices = [], [], []
    for radius, z in profile:
        if radius == 0.0:
            ring_indices.append([len(verts)])
            verts.append((0.0, 0.0, z))
        else:
            ring = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                ring.append(len(verts))
                verts.append((radius * math.cos(a), radius * math.sin(a), z))
            ring_indices.append(ring)

    for i in range(len(ring_indices) - 1):
        r0, r1 = ring_indices[i], ring_indices[i + 1]
        if len(r0) == 1 and len(r1) == segs:
            for s in range(segs):
                faces.append((r0[0], r1[(s + 1) % segs], r1[s]))
        elif len(r0) == segs and len(r1) == 1:
            for s in range(segs):
                faces.append((r0[s], r0[(s + 1) % segs], r1[0]))
        else:
            for s in range(segs):
                sn = (s + 1) % segs
                faces.append((r0[s], r0[sn], r1[sn], r1[s]))

    mesh = bpy.data.meshes.new("PROXY_Bottle_Silhouette_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    bottle = bpy.data.objects.new("PROXY_Bottle_Silhouette", mesh)
    bottle.location = (px, py, pz)
    bottle.data.materials.append(mats["proxy_body"])
    link_to_collection(bottle, col)

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=segs, radius=br + 0.0015, depth=0.088, location=(px, py, pz + 0.072)
    )
    band = bpy.context.active_object
    band.name = "PROXY_Bottle_LabelBand"
    band.data.materials.append(mats["proxy_band"])
    link_to_collection(band, col)


# =============================================================================
# 4. Approved Lighting (Preserved Exactly)
# =============================================================================

def build_lighting(col):
    world = bpy.data.worlds.new("World_Chateau_Daylight")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.88, 0.91, 0.96, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    sun_data = bpy.data.lights.new(name="Sun_Principal_Daylight", type="SUN")
    sun_data.energy = 6.0
    sun_data.color = (1.0, 0.955, 0.885)
    sun_data.angle = math.radians(2.2)

    sun_obj = bpy.data.objects.new(name="Sun_Principal_Daylight", object_data=sun_data)
    sun_obj.location = (-6.0, -2.0, 6.0)
    sun_dir = Vector((0.0, 0.4, 1.0)) - Vector((-5.5, -1.6, 4.6))
    sun_obj.rotation_euler = sun_dir.to_track_quat("-Z", "Y").to_euler()
    link_to_collection(sun_obj, col)


# =============================================================================
# 5. Cinematic Camera Reveal & Alternative Compositions
# =============================================================================

def create_aimed_camera(name, location, target_obj, lens_mm, col):
    cam_data = bpy.data.cameras.new(name=name)
    cam_data.lens = lens_mm
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 100.0
    cam_obj = bpy.data.objects.new(name=name, object_data=cam_data)
    cam_obj.location = location
    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = target_obj
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"
    link_to_collection(cam_obj, col)
    return cam_obj


def build_cameras_and_animation(col):
    scene = bpy.context.scene
    scene.render.fps = ANIMATION["fps"]
    scene.frame_start = ANIMATION["frame_start"]
    scene.frame_end = ANIMATION["frame_end"]

    py = PEDESTAL["y"]
    target = bpy.data.objects.new("Camera_Primary_Target", None)
    target.empty_display_type = "PLAIN_AXES"
    target.empty_display_size = 0.15
    target.location = (-0.28, py, 1.24)
    link_to_collection(target, col)

    # Primary editorial reveal camera (50 mm — natural perspective, zero wide-angle distortion)
    cam_primary = create_aimed_camera("Camera_Primary", (2.16, -3.65, 1.38), target, 50.0, col)

    # 5-second (150-frame) deliberate cinematic entrance & reveal arc:
    #   Frame 1   -> Entering gallery; bottle partially obscured by shaded right entry pier.
    #   Frame 48  -> Glides smoothly left & forward through the open threshold (>=0.35 m pier clearance).
    #   Frame 95  -> Bottle & slim pedestal fully revealed in natural sunlight with tall windows visible.
    #   Frame 150 -> Refined hero composition blending window-angle depth + bottle prominence.
    keyframes = [
        (1,   (2.16, -3.65, 1.38), (-0.22, py, 1.24)),
        (48,  (1.26, -2.52, 1.35), (-0.18, py, 1.22)),
        (95,  (1.22, -1.25, 1.31), (-0.14, py, 1.21)),
        (150, (1.42, -0.35, 1.28), (-0.14, py, 1.21)),
    ]

    for frame, cam_loc, tgt_loc in keyframes:
        cam_primary.location = cam_loc
        cam_primary.keyframe_insert(data_path="location", frame=frame)
        target.location = tgt_loc
        target.keyframe_insert(data_path="location", frame=frame)

    for animated_obj in (cam_primary, target):
        action = animated_obj.animation_data.action
        fcurves = []
        if hasattr(action, "layers"):
            for layer in action.layers:
                for strip in layer.strips:
                    if hasattr(strip, "channelbags"):
                        for bag in strip.channelbags:
                            fcurves.extend(bag.fcurves)
        if not fcurves and hasattr(action, "fcurves"):
            fcurves = list(action.fcurves)
        for fcurve in fcurves:
            for kp in fcurve.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"

    # Alternative Comparison A: Calm editorial gallery axis (55 mm)
    alt_target_a = bpy.data.objects.new("Camera_Alt_Frontal_Target", None)
    alt_target_a.location = (-0.06, py, 1.20)
    link_to_collection(alt_target_a, col)
    cam_alt_frontal = create_aimed_camera(
        "Camera_Alt_Frontal", (0.28, -1.35, 1.30), alt_target_a, 55.0, col
    )

    # Alternative Comparison B: Architectural window-gallery diagonal (48 mm)
    alt_target_b = bpy.data.objects.new("Camera_Alt_Window_Target", None)
    alt_target_b.location = (-0.30, py + 0.08, 1.24)
    link_to_collection(alt_target_b, col)
    cam_alt_window = create_aimed_camera(
        "Camera_Alt_WindowAngle", (2.05, -0.95, 1.36), alt_target_b, 48.0, col
    )

    scene.camera = cam_primary
    scene.frame_set(ANIMATION["frame_start"])
    return {
        "primary": cam_primary,
        "alt_frontal": cam_alt_frontal,
        "alt_window": cam_alt_window,
    }


def verify_camera_animation(cam_obj):
    """Checks per-frame clearance from walls and the entry pier to prevent clipping."""
    scene = bpy.context.scene
    depsgraph = bpy.context.evaluated_depsgraph_get()
    min_pier_clearance = float("inf")
    min_wall_clearance = float("inf")

    ep_x0 = ENTRY_PIER["x_inner"] - 0.028
    ep_y0 = ENTRY_PIER["y_rear"]
    ep_y1 = ENTRY_PIER["y_front"]

    for f in range(ANIMATION["frame_start"], ANIMATION["frame_end"] + 1, 3):
        scene.frame_set(f)
        depsgraph.update()
        p = cam_obj.matrix_world.translation

        # Distance to entry pier box (X >= ep_x0, Y in [ep_y0, ep_y1])
        dx_p = max(ep_x0 - p.x, 0.0)
        dy_p = max(ep_y0 - p.y, 0.0, p.y - ep_y1)
        pier_dist = math.hypot(dx_p, dy_p)
        min_pier_clearance = min(min_pier_clearance, pier_dist)

        wall_dist = min(
            p.x - ROOM["x_min"],
            ROOM["x_max"] - p.x,
            p.y - ROOM["y_min"],
            ROOM["y_max"] - p.y,
        )
        min_wall_clearance = min(min_wall_clearance, wall_dist)

    print(
        f"[CameraCheck] min_pier_clearance={min_pier_clearance:.3f}m, "
        f"min_wall_clearance={min_wall_clearance:.3f}m"
    )
    if min_pier_clearance < 0.25 or min_wall_clearance < 0.30:
        raise RuntimeError(
            f"Camera clearance too tight: pier={min_pier_clearance:.3f}m, wall={min_wall_clearance:.3f}m"
        )
    scene.frame_set(ANIMATION["frame_start"])


# =============================================================================
# 6. Cycles OptiX/CUDA/CPU Render Configuration & Preview Outputs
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
                names = ", ".join(d.name for d in gpu_devices)
                print(f"[Cycles] Enabled GPU backend: {backend} ({names})")
                return backend
        except Exception as exc:
            print(f"[Cycles] Backend {backend} unavailable: {exc}")

    prefs.compute_device_type = "NONE"
    scene.cycles.device = "CPU"
    print("[Cycles] Falling back to CPU rendering")
    return "CPU"


def configure_render(width, height, samples):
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
    scene.cycles.transparent_max_bounces = 2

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
    scene.view_settings.exposure = 0.15


def render_previews(cameras, output_dir):
    scene = bpy.context.scene
    renders = [
        ("01_reveal_opening_f001.png", cameras["primary"], ANIMATION["frame_start"]),
        ("02_reveal_discovery_f075.png", cameras["primary"], ANIMATION["frame_mid"]),
        ("03_reveal_final_f150.png", cameras["primary"], ANIMATION["frame_end"]),
        ("04_alt_architectural_48mm.png", cameras["alt_window"], ANIMATION["frame_start"]),
    ]
    for filename, cam, frame in renders:
        scene.camera = cam
        scene.frame_set(frame)
        filepath = os.path.join(output_dir, filename)
        scene.render.filepath = filepath
        print(f"[Render] {filename} (cam={cam.name}, frame={frame}) ...")
        bpy.ops.render.render(write_still=True)

    scene.camera = cameras["primary"]
    scene.frame_set(ANIMATION["frame_start"])


# =============================================================================
# Main
# =============================================================================

def main():
    args = parse_args()
    os.makedirs(args.output_dir, exist_ok=True)

    clear_scene()
    col_arch = get_or_create_collection("01_Architecture")
    col_pedestal = get_or_create_collection("02_Pedestal")
    col_proxy = get_or_create_collection("03_Bottle_Proxy_TEMP")
    col_lights = get_or_create_collection("04_Lighting")
    col_cams = get_or_create_collection("05_Cameras")

    mats = build_materials()
    build_architecture(mats, col_arch)
    build_pedestal(mats, col_pedestal)
    build_bottle_proxy(mats, col_proxy)
    build_lighting(col_lights)
    cameras = build_cameras_and_animation(col_cams)
    verify_camera_animation(cameras["primary"])
    configure_render(args.width, args.height, args.samples)

    blend_path = os.path.join(args.output_dir, "ch01_grand_cru_blockout_v2.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    print(f"[Saved] {blend_path}")

    if not args.skip_renders:
        render_previews(cameras, args.output_dir)

    print("[Done] Chapter 01 v2 cinematic reveal blockout complete.")


if __name__ == "__main__":
    main()
