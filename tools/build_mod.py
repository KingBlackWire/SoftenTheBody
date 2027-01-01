#!/usr/bin/env python3
"""
Soften the Body — Mod Builder & Physics Tuner (Skyrim SE/AE 1.6.1170+)
Target Body: CBBE 3BA (3BBB) + XPMSSE
Frameworks:  CBPC (Physics with Collisions) + Faster HDT-SMP (FSMP)
Scene Mod:   OStim Standalone compatible

HOW TO USE (even if you are brand new to Python!):
  1. Generate all 3 presets + FOMOD installer + installable .zip:
       python3 tools/build_mod.py

  2. Create your own custom feel (scales 1 to 10):
       python3 tools/build_mod.py --custom --softness 8 --bounce 6 --damping 5 --gravity 6

  3. Drop dist/SoftenTheBody_v1.0.0.zip into Mod Organizer 2 or Vortex!
"""

from __future__ import annotations

import argparse
import configparser
import json
import math
import shutil
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path


MOD_NAME = "Soften the Body"
MOD_AUTHOR = "Created with Soften the Body Builder"

ROOT_DIR = Path(__file__).resolve().parent.parent
_VERSION_FILE = ROOT_DIR / "VERSION"
MOD_VERSION = _VERSION_FILE.read_text(encoding="utf-8").strip() if _VERSION_FILE.is_file() else "1.1.0"
MCM_DIR = ROOT_DIR / "mcm"
BUILD_DIR = ROOT_DIR / "mod_files"
DIST_DIR = ROOT_DIR / "dist"


# =============================================================================
# 1. PHYSICS PRESET DEFINITIONS
# =============================================================================
# Every value is tuned for CBBE 3BA on Skyrim SE/AE (60+ FPS).
# Higher "softness" = lower stiffness (more pliable/squishy).
# Higher "damping"  = motion settles faster (prevents endless jitter).
# Higher "gravity"  = more natural downward weight & sag.


@dataclass(frozen=True)
class SoftnessProfile:
    key: str
    display_name: str
    folder_cbpc: str
    folder_fsmp: str
    summary: str

    # High-level scaling multipliers relative to our Plush Soft baseline (1.0)
    stiffness_scale: float      # Lower = softer (e.g. 0.78 = very soft, 1.25 = firmer)
    damping_scale: float        # Higher = settles quicker, less wobble
    offset_scale: float         # Higher = wider range of motion
    gravity_scale: float        # Higher = heavier downward pull
    amplitude_w0: float         # Motion amplitude at character weight 0
    amplitude_w100: float       # Motion amplitude at character weight 100
    timestep: float             # Simulation speed (0.75-0.90 feels plush and weighty)
    smp_stiffness_scale: float  # FSMP spring stiffness multiplier (lower = softer)
    smp_damping_scale: float    # FSMP damping multiplier
    smp_limit_scale: float      # FSMP travel limit multiplier


PRESETS: list[SoftnessProfile] = [
    SoftnessProfile(
        key="gentle",
        display_name="01 - Gentle Soft (Natural & Subtle)",
        folder_cbpc="01_CBPC_GentleSoft",
        folder_fsmp="05_FSMP_GentleSoft",
        summary=(
            "Natural, subtle softness that moves smoothly when walking or running "
            "and settles cleanly on landing without extra bounce."
        ),
        stiffness_scale=1.30,
        damping_scale=1.18,
        offset_scale=0.85,
        gravity_scale=0.80,
        amplitude_w0=0.72,
        amplitude_w100=0.86,
        timestep=0.85,
        smp_stiffness_scale=1.28,
        smp_damping_scale=1.18,
        smp_limit_scale=0.85,
    ),
    SoftnessProfile(
        key="plush",
        display_name="02 - Plush Soft (Recommended Default)",
        folder_cbpc="02_CBPC_PlushSoft",
        folder_fsmp="06_FSMP_PlushSoft",
        summary=(
            "Supple, fluid full-body softness that responds naturally to every step "
            "and cushions smoothly on jump landings in 1-1.5 settles."
        ),
        stiffness_scale=1.00,
        damping_scale=1.00,
        offset_scale=1.00,
        gravity_scale=1.00,
        amplitude_w0=0.86,
        amplitude_w100=1.02,
        timestep=0.82,
        smp_stiffness_scale=1.00,
        smp_damping_scale=1.00,
        smp_limit_scale=1.00,
    ),
    SoftnessProfile(
        key="ultra",
        display_name="03 - Ultra Soft (Maximum Squish & Flow)",
        folder_cbpc="03_CBPC_UltraSoft",
        folder_fsmp="07_FSMP_UltraSoft",
        summary=(
            "Deep, plush, generous softness with wider motion and lively flow—"
            "still cleanly damped so landing never turns into frantic jelly-jiggle."
        ),
        stiffness_scale=0.72,
        damping_scale=0.82,
        offset_scale=1.20,
        gravity_scale=1.18,
        amplitude_w0=1.04,
        amplitude_w100=1.22,
        timestep=0.78,
        smp_stiffness_scale=0.74,
        smp_damping_scale=0.84,
        smp_limit_scale=1.18,
    ),
]


def clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def fmt(val: float, digits: int = 3) -> str:
    return f"{val:.{digits}f}"


def build_custom_profile(
    softness: float, bounce: float, damping: float, gravity: float
) -> SoftnessProfile:
    """Convert beginner-friendly 1..10 sliders into wide, responsive physics multipliers.

    Centered so Plush Soft defaults (Softness=6.0, Bounce=5.5, Damping=5.0, Gravity=5.5)
    map cleanly to 1.00 baseline scales.
    """
    s = clamp(softness, 1.0, 10.0)
    b = clamp(bounce, 1.0, 10.0)
    d = clamp(damping, 1.0, 10.0)
    g = clamp(gravity, 1.0, 10.0)

    stiffness_scale = clamp(1.0 + (6.0 - s) * 0.125, 0.50, 1.85)
    damping_scale = clamp(1.0 + (d - 5.0) * 0.125, 0.50, 1.70)
    offset_scale = clamp(1.0 + (b - 5.5) * 0.10, 0.55, 1.50)
    gravity_scale = clamp(1.0 + (g - 5.5) * 0.13, 0.35, 1.65)
    amp_w0 = clamp(0.86 + (b - 5.5) * 0.09, 0.45, 1.30)
    amp_w100 = clamp(1.02 + (b - 5.5) * 0.10, 0.55, 1.50)
    timestep = clamp(0.82 + (6.0 - s) * 0.015, 0.74, 0.90)

    return SoftnessProfile(
        key="custom",
        display_name=f"Custom Soft (S{s:.0f}/B{b:.0f}/D{d:.0f}/G{g:.0f})",
        folder_cbpc="08_CBPC_Custom",
        folder_fsmp="09_FSMP_Custom",
        summary=(
            f"Custom user-tuned profile: Softness={s:.1f}, Bounce={b:.1f}, "
            f"Damping={d:.1f}, Gravity={g:.1f}."
        ),
        stiffness_scale=stiffness_scale,
        damping_scale=damping_scale,
        offset_scale=offset_scale,
        gravity_scale=gravity_scale,
        amplitude_w0=amp_w0,
        amplitude_w100=amp_w100,
        timestep=timestep,
        smp_stiffness_scale=stiffness_scale,
        smp_damping_scale=damping_scale,
        smp_limit_scale=offset_scale,
    )


# =============================================================================
# 2. CBPC CONFIG GENERATORS (CBBE 3BA + FULL BODY + OSTIM COMPATIBLE)
# =============================================================================


def solve_gravity_correction(k: float, k2: float, gb: float, compensation: float = 0.95) -> float:
    """Solve Thing.cpp equilibrium k*z + k2*z^2 = gb and return anti-sag gravityCorrection."""
    if gb <= 0.0:
        return 0.0
    if k2 <= 1e-6:
        return (gb / max(k, 1e-4)) * compensation
    eq_sag = (-k + math.sqrt(k * k + 4.0 * k2 * gb)) / (2.0 * k2)
    return eq_sag * compensation


def cbpc_header(filename: str, profile: SoftnessProfile, notes: str) -> str:
    return (
        f"#######################################################################\n"
        f"# {MOD_NAME} v{MOD_VERSION} — {filename}\n"
        f"# Preset: {profile.display_name}\n"
        f"# {notes}\n"
        f"#\n"
        f"# FORMAT NOTE (CBPC 1.5/1.6):\n"
        f"#   Two values per line: <100-weight value> <0-weight value>\n"
        f"#   Skyrim smoothly blends between them based on each NPC's weight.\n"
        f"#\n"
        f"# LIVE TUNING TIP:\n"
        f"#   Edit numbers, save, then open Skyrim console (~) and run: cbpc reload\n"
        f"#######################################################################\n\n"
    )


def cbpc_block(
    group: str,
    *,
    stiffness: tuple[float, float],       # (100-wt, 0-wt)
    stiffness2: tuple[float, float],      # (100-wt, 0-wt)
    damping: tuple[float, float],         # (100-wt, 0-wt)
    max_x: tuple[float, float],
    min_x: tuple[float, float],
    max_y: tuple[float, float],
    min_y: tuple[float, float],
    max_z: tuple[float, float],
    min_z: tuple[float, float],
    lin_x: tuple[float, float],
    lin_y: tuple[float, float],
    lin_z: tuple[float, float],
    rot_x: tuple[float, float],
    rot_y: tuple[float, float],
    rot_z: tuple[float, float],
    timetick: float,
    timestep: float,
    cog_y: tuple[float, float] = (0.0, 0.0),
    grav_bias: tuple[float, float] | None = None,
    grav_corr: tuple[float, float] | None = None,
    col_max_x: tuple[float, float] | None = None,
    col_min_x: tuple[float, float] | None = None,
    col_max_y: tuple[float, float] | None = None,
    col_min_y: tuple[float, float] | None = None,
    col_max_z: tuple[float, float] | None = None,
    col_min_z: tuple[float, float] | None = None,
    col_mul: tuple[float, float] = (0.60, 0.50),
    col_pen: tuple[float, float] = (0.38, 0.32),
    collision_elastic: bool = False,
) -> str:
    """Emit a CBPC 1.5/1.6 bone config block using <100-weight> <0-weight> order."""
    c_mx = col_max_x if col_max_x is not None else max_x
    c_nx = col_min_x if col_min_x is not None else min_x
    c_my = col_max_y if col_max_y is not None else max_y
    c_ny = col_min_y if col_min_y is not None else min_y
    c_mz = col_max_z if col_max_z is not None else max_z
    c_nz = col_min_z if col_min_z is not None else min_z
    lines = [
        f"# --- {group} ---",
        f"{group}.stiffness {fmt(stiffness[0])} {fmt(stiffness[1])}",
        f"{group}.stiffness2 {fmt(stiffness2[0])} {fmt(stiffness2[1])}",
        f"{group}.damping {fmt(damping[0])} {fmt(damping[1])}",
        f"{group}.Xmaxoffset {fmt(max_x[0], 2)} {fmt(max_x[1], 2)}",
        f"{group}.Xminoffset {fmt(min_x[0], 2)} {fmt(min_x[1], 2)}",
        f"{group}.Ymaxoffset {fmt(max_y[0], 2)} {fmt(max_y[1], 2)}",
        f"{group}.Yminoffset {fmt(min_y[0], 2)} {fmt(min_y[1], 2)}",
        f"{group}.Zmaxoffset {fmt(max_z[0], 2)} {fmt(max_z[1], 2)}",
        f"{group}.Zminoffset {fmt(min_z[0], 2)} {fmt(min_z[1], 2)}",
        f"{group}.timetick {fmt(timetick, 2)} {fmt(timetick, 2)}",
        f"{group}.timeStep {fmt(timestep, 2)} {fmt(timestep, 2)}",
        f"{group}.linearX {fmt(lin_x[0], 2)} {fmt(lin_x[1], 2)}",
        f"{group}.linearY {fmt(lin_y[0], 2)} {fmt(lin_y[1], 2)}",
        f"{group}.linearZ {fmt(lin_z[0], 2)} {fmt(lin_z[1], 2)}",
        f"{group}.rotationalX {fmt(rot_x[0])} {fmt(rot_x[1])}",
        f"{group}.rotationalY {fmt(rot_y[0])} {fmt(rot_y[1])}",
        f"{group}.rotationalZ {fmt(rot_z[0])} {fmt(rot_z[1])}",
        f"{group}.cogOffsetY {fmt(cog_y[0], 2)} {fmt(cog_y[1], 2)}",
        f"{group}.collisionXmaxoffset {fmt(c_mx[0], 2)} {fmt(c_mx[1], 2)}",
        f"{group}.collisionXminoffset {fmt(c_nx[0], 2)} {fmt(c_nx[1], 2)}",
        f"{group}.collisionYmaxoffset {fmt(c_my[0], 2)} {fmt(c_my[1], 2)}",
        f"{group}.collisionYminoffset {fmt(c_ny[0], 2)} {fmt(c_ny[1], 2)}",
        f"{group}.collisionZmaxoffset {fmt(c_mz[0], 2)} {fmt(c_mz[1], 2)}",
        f"{group}.collisionZminoffset {fmt(c_nz[0], 2)} {fmt(c_nz[1], 2)}",
        f"{group}.collisionMultipler {fmt(col_mul[0], 2)} {fmt(col_mul[1], 2)}",
        f"{group}.collisionPenetration {fmt(col_pen[0], 2)} {fmt(col_pen[1], 2)}",
        f"{group}.collisionElastic {'1 1' if collision_elastic else '0 0'}",
    ]
    if grav_bias is not None:
        lines.append(
            f"{group}.gravityBias {fmt(grav_bias[0], 3)} {fmt(grav_bias[1], 3)}"
        )
    if grav_corr is not None:
        lines.append(
            f"{group}.gravityCorrection {fmt(grav_corr[0], 3)} {fmt(grav_corr[1], 3)}"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def _breast_cbpc_specs(p: SoftnessProfile):
    """Shared calibrated breast spring specs (100-wt, 0-wt): lively soft motion, 1-1.5 clean jump settles."""
    ks = p.stiffness_scale
    ds = p.damping_scale
    os_ = p.offset_scale
    # Supportive root bones (LBreast / RBreast): supple give with clean, smooth settling
    root = (
        ("LBreast", "RBreast"),
        (0.068 * ks, 0.086 * ks),   # stiffness (100-wt, 0-wt)
        (0.036 * ks, 0.046 * ks),   # stiffness2 (soft progressive cushion on landing)
        (0.092 * ds, 0.106 * ds),   # calibrated natural damping (zeta ~0.55)
        (1.45 * os_, 0.98 * os_),   # Xmax
        (1.25 * os_, 0.86 * os_),   # Ymax (forward)
        (-0.85 * os_, -0.58 * os_), # Ymin (inward — prevents ribcage collapse)
        (1.55 * os_, 1.06 * os_),   # Zmax (up)
        (-1.48 * os_, -1.00 * os_), # Zmin (down)
        (0.48, 0.36), (0.38, 0.28), (0.62, 0.48),
        (0.024, 0.017), (0.013, 0.009), (0.017, 0.012),
        (0.60, 0.40),
        (0.040, 0.022),             # gentle gravityBias (100-wt, 0-wt)
    )
    # 3BA layered extra bones deliver soft, fluid, natural weight without endless post-jump wobble
    extras = [
        (
            ("ExtraBreast1L", "ExtraBreast1R"),
            (0.052 * ks, 0.066 * ks),
            (0.028 * ks, 0.036 * ks),
            (0.078 * ds, 0.092 * ds),
            (1.85 * os_, 1.26 * os_),
            (1.55 * os_, 1.06 * os_),
            (-0.98 * os_, -0.68 * os_),
            (1.95 * os_, 1.34 * os_),
            (-1.88 * os_, -1.28 * os_),
            (0.62, 0.46), (0.50, 0.38), (0.76, 0.58),
            (0.032, 0.023), (0.017, 0.012), (0.022, 0.016),
            (0.75, 0.50),
            (0.036, 0.020),
        ),
        (
            ("ExtraBreast2L", "ExtraBreast2R"),
            (0.044 * ks, 0.056 * ks),
            (0.024 * ks, 0.031 * ks),
            (0.070 * ds, 0.084 * ds),
            (2.15 * os_, 1.46 * os_),
            (1.78 * os_, 1.22 * os_),
            (-1.08 * os_, -0.74 * os_),
            (2.25 * os_, 1.54 * os_),
            (-2.15 * os_, -1.46 * os_),
            (0.72, 0.54), (0.58, 0.44), (0.86, 0.66),
            (0.038, 0.027), (0.020, 0.014), (0.026, 0.019),
            (0.85, 0.55),
            (0.055, 0.032),
        ),
        (
            ("ExtraBreast3L", "ExtraBreast3R"),
            (0.038 * ks, 0.048 * ks),
            (0.020 * ks, 0.026 * ks),
            (0.064 * ds, 0.076 * ds),
            (2.38 * os_, 1.62 * os_),
            (1.96 * os_, 1.34 * os_),
            (-1.14 * os_, -0.78 * os_),
            (2.50 * os_, 1.72 * os_),
            (-2.38 * os_, -1.62 * os_),
            (0.80, 0.60), (0.64, 0.48), (0.94, 0.72),
            (0.042, 0.030), (0.022, 0.016), (0.029, 0.021),
            (0.95, 0.60),
            (0.070, 0.040),
        ),
    ]
    return [root] + extras


def generate_cbpc_3b(p: SoftnessProfile) -> str:
    """Generate CBPConfig_3b.txt (calibrated CBBE 3BA 3-bone soft physics, natural settle)."""
    out = cbpc_header(
        "CBPConfig_3b.txt",
        p,
        "Calibrated CBBE 3BA primary + 3 extra breast bones: fluid soft motion with clean settle.",
    )
    out += "# Set Tuning.rate to 60 only while actively live-tuning; keep 0 for play (MCM runs 'cbpc reload').\n"
    out += "Tuning.rate 0\n\n"

    for (
        groups, k, k2, damp, mx, my, ny, mz, nz,
        lx, ly, lz, rx, ry, rz, cog_y, _gb
    ) in _breast_cbpc_specs(p):
        for grp in groups:
            out += cbpc_block(
                grp,
                stiffness=k,
                stiffness2=k2,
                damping=damp,
                max_x=mx,
                min_x=(-mx[0], -mx[1]),
                max_y=my,
                min_y=ny,
                max_z=mz,
                min_z=nz,
                lin_x=lx,
                lin_y=ly,
                lin_z=lz,
                rot_x=rx,
                rot_y=ry,
                rot_z=rz,
                timetick=4.0,
                timestep=p.timestep,
                cog_y=cog_y,
                col_max_y=(my[0] * 0.85, my[1] * 0.85),
                col_min_y=(ny[0] * 0.90, ny[1] * 0.90),
                col_mul=(0.55, 0.45),
                col_pen=(0.35, 0.30),
                collision_elastic=False,
            )
    return out


def generate_cbpc_3b_gravity(p: SoftnessProfile) -> str:
    """Generate CBPConfig_3b_Gravity.txt with mathematically balanced anti-sag gravityCorrection."""
    out = cbpc_header(
        "CBPConfig_3b_Gravity.txt",
        p,
        "Balanced gentle gravityBias + exact quadratic gravityCorrection so breasts keep your BodySlide height.",
    )
    for (
        groups, k, k2, *_rest, gb_base
    ) in _breast_cbpc_specs(p):
        gb100 = gb_base[0] * p.gravity_scale
        gb0 = gb_base[1] * p.gravity_scale
        gc100 = solve_gravity_correction(k[0], k2[0], gb100, compensation=0.95)
        gc0 = solve_gravity_correction(k[1], k2[1], gb0, compensation=0.95)
        for grp in groups:
            out += f"{grp}.gravityBias {fmt(gb100, 3)} {fmt(gb0, 3)}\n"
            out += f"{grp}.gravityCorrection {fmt(gc100, 3)} {fmt(gc0, 3)}\n"
    return out


def generate_cbpc_butt(p: SoftnessProfile) -> str:
    """Generate CBPConfig_butt.txt for plush, naturally damped glute physics."""
    out = cbpc_header(
        "CBPConfig_butt.txt",
        p,
        "Full soft-tissue glute bounce & cushiony impact absorption for LButt/RButt.",
    )
    k = (0.046 * p.stiffness_scale, 0.058 * p.stiffness_scale)
    k2 = (0.024 * p.stiffness_scale, 0.031 * p.stiffness_scale)
    gb = (0.045 * p.gravity_scale, 0.022 * p.gravity_scale)
    gc = (
        solve_gravity_correction(k[0], k2[0], gb[0], 0.95),
        solve_gravity_correction(k[1], k2[1], gb[1], 0.95),
    )
    for grp in ("LButt", "RButt", "Butt"):
        out += cbpc_block(
            grp,
            stiffness=k,
            stiffness2=k2,
            damping=(0.068 * p.damping_scale, 0.080 * p.damping_scale),
            max_x=(2.4 * p.offset_scale, 1.55 * p.offset_scale),
            min_x=(-2.4 * p.offset_scale, -1.55 * p.offset_scale),
            max_y=(2.5 * p.offset_scale, 1.60 * p.offset_scale),
            min_y=(-1.8 * p.offset_scale, -1.20 * p.offset_scale),
            max_z=(2.5 * p.offset_scale, 1.65 * p.offset_scale),
            min_z=(-2.4 * p.offset_scale, -1.55 * p.offset_scale),
            lin_x=(0.74, 0.56),
            lin_y=(0.86, 0.64),
            lin_z=(0.88, 0.66),
            rot_x=(0.030, 0.021),
            rot_y=(0.020, 0.014),
            rot_z=(0.022, 0.015),
            timetick=4.0,
            timestep=p.timestep,
            cog_y=(-0.8, -0.5),
            grav_bias=gb,
            grav_corr=gc,
            col_mul=(0.62, 0.52),
            col_pen=(0.38, 0.34),
        )
    return out


def generate_cbpc_belly(p: SoftnessProfile) -> str:
    """Generate CBPConfig_belly.txt with smooth OStim-friendly elastic belly response."""
    out = cbpc_header(
        "CBPConfig_belly.txt",
        p,
        "Soft abdomen physics with smooth damping for walking, jumping, and OStim scenes.",
    )
    k = (0.052 * p.stiffness_scale, 0.066 * p.stiffness_scale)
    k2 = (0.026 * p.stiffness_scale, 0.034 * p.stiffness_scale)
    gb = (0.025 * p.gravity_scale, 0.012 * p.gravity_scale)
    gc = (
        solve_gravity_correction(k[0], k2[0], gb[0], 0.95),
        solve_gravity_correction(k[1], k2[1], gb[1], 0.95),
    )
    out += cbpc_block(
        "Belly",
        stiffness=k,
        stiffness2=k2,
        damping=(0.074 * p.damping_scale, 0.086 * p.damping_scale),
        max_x=(1.5 * p.offset_scale, 1.0 * p.offset_scale),
        min_x=(-1.5 * p.offset_scale, -1.0 * p.offset_scale),
        max_y=(2.1 * p.offset_scale, 1.4 * p.offset_scale),
        min_y=(-1.2 * p.offset_scale, -0.8 * p.offset_scale),
        max_z=(1.6 * p.offset_scale, 1.05 * p.offset_scale),
        min_z=(-1.6 * p.offset_scale, -1.05 * p.offset_scale),
        lin_x=(0.44, 0.32),
        lin_y=(0.68, 0.48),
        lin_z=(0.58, 0.42),
        rot_x=(0.022, 0.015),
        rot_y=(0.014, 0.009),
        rot_z=(0.014, 0.009),
        timetick=4.0,
        timestep=p.timestep,
        grav_bias=gb,
        grav_corr=gc,
        col_mul=(0.58, 0.48),
        col_pen=(0.38, 0.34),
        collision_elastic=True,
    )
    return out


def generate_cbpc_leg(p: SoftnessProfile) -> str:
    """Generate CBPConfig_leg.txt for soft thigh & calf jiggle (full-body feel)."""
    out = cbpc_header(
        "CBPConfig_leg.txt",
        p,
        "Full-body soft physics for front/rear thighs and calves (CBBE 3BA leg bones).",
    )
    for grp in ("LFrontThigh", "RFrontThigh", "LRearThigh", "RRearThigh"):
        out += cbpc_block(
            grp,
            stiffness=(0.056 * p.stiffness_scale, 0.072 * p.stiffness_scale),
            stiffness2=(0.028 * p.stiffness_scale, 0.036 * p.stiffness_scale),
            damping=(0.076 * p.damping_scale, 0.088 * p.damping_scale),
            max_x=(1.8 * p.offset_scale, 1.15 * p.offset_scale),
            min_x=(-1.8 * p.offset_scale, -1.15 * p.offset_scale),
            max_y=(2.0 * p.offset_scale, 1.30 * p.offset_scale),
            min_y=(-1.6 * p.offset_scale, -1.05 * p.offset_scale),
            max_z=(1.8 * p.offset_scale, 1.15 * p.offset_scale),
            min_z=(-1.8 * p.offset_scale, -1.15 * p.offset_scale),
            lin_x=(0.58, 0.42),
            lin_y=(0.68, 0.48),
            lin_z=(0.60, 0.44),
            rot_x=(0.020, 0.014),
            rot_y=(0.015, 0.010),
            rot_z=(0.015, 0.010),
            timetick=4.0,
            timestep=p.timestep,
            col_mul=(0.52, 0.42),
        )

    for grp in ("LRearCalf", "RRearCalf"):
        out += cbpc_block(
            grp,
            stiffness=(0.068 * p.stiffness_scale, 0.086 * p.stiffness_scale),
            stiffness2=(0.032 * p.stiffness_scale, 0.042 * p.stiffness_scale),
            damping=(0.084 * p.damping_scale, 0.096 * p.damping_scale),
            max_x=(1.2 * p.offset_scale, 0.8 * p.offset_scale),
            min_x=(-1.2 * p.offset_scale, -0.8 * p.offset_scale),
            max_y=(1.4 * p.offset_scale, 0.9 * p.offset_scale),
            min_y=(-1.1 * p.offset_scale, -0.75 * p.offset_scale),
            max_z=(1.2 * p.offset_scale, 0.8 * p.offset_scale),
            min_z=(-1.2 * p.offset_scale, -0.8 * p.offset_scale),
            lin_x=(0.42, 0.30),
            lin_y=(0.50, 0.35),
            lin_z=(0.44, 0.32),
            rot_x=(0.014, 0.009),
            rot_y=(0.010, 0.007),
            rot_z=(0.010, 0.007),
            timetick=4.0,
            timestep=p.timestep,
            col_mul=(0.48, 0.38),
        )
    return out


def generate_cbpc_amplitudes(p: SoftnessProfile) -> tuple[str, str]:
    """Generate CBPConfig_BreastAmplitude.txt and CBPConfig_ButtAmplitude.txt (<100-wt> <0-wt>)."""
    breast = cbpc_header(
        "CBPConfig_BreastAmplitude.txt",
        p,
        "Global amplitude scaling for 3BA breast bones (100-weight -> 0-weight).",
    )
    for grp in (
        "LBreast",
        "RBreast",
        "ExtraBreast1L",
        "ExtraBreast1R",
        "ExtraBreast2L",
        "ExtraBreast2R",
        "ExtraBreast3L",
        "ExtraBreast3R",
    ):
        breast += f"{grp}.amplitude {fmt(p.amplitude_w100, 2)} {fmt(p.amplitude_w0, 2)}\n"

    butt = cbpc_header(
        "CBPConfig_ButtAmplitude.txt",
        p,
        "Global amplitude scaling for 3BA butt/belly/leg bones (100-weight -> 0-weight).",
    )
    for grp in ("LButt", "RButt", "Butt", "Belly"):
        butt += f"{grp}.amplitude {fmt(p.amplitude_w100, 2)} {fmt(p.amplitude_w0, 2)}\n"
    for grp in (
        "LFrontThigh",
        "RFrontThigh",
        "LRearThigh",
        "RRearThigh",
        "LRearCalf",
        "RRearCalf",
    ):
        butt += (
            f"{grp}.amplitude {fmt(p.amplitude_w100 * 0.95, 2)} "
            f"{fmt(p.amplitude_w0 * 0.92, 2)}\n"
        )
    return breast, butt


def generate_cbpc_master_config() -> str:
    """Reference master bone mapping for CBBE 3BA full-body physics."""
    return """#######################################################################
# Soften the Body — CBPCMasterConfig_SoftenTheBody.txt
# Maps CBBE 3BA + XPMSSE full-body bones to CBPC config groups.
#######################################################################

[ConfigMap]
NPC L Breast = LBreast = IsFemale()
NPC R Breast = RBreast = IsFemale()
NPC L Breast01 = ExtraBreast1L = IsFemale()
NPC R Breast01 = ExtraBreast1R = IsFemale()
NPC L Breast02 = ExtraBreast2L = IsFemale()
NPC R Breast02 = ExtraBreast2R = IsFemale()
NPC L Breast03 = ExtraBreast3L = IsFemale()
NPC R Breast03 = ExtraBreast3R = IsFemale()
NPC L Butt = LButt = IsFemale()
NPC R Butt = RButt = IsFemale()
NPC Belly = Belly = IsFemale()
HDT Belly = Belly = IsFemale()
NPC L FrontThigh = LFrontThigh = IsFemale()
NPC R FrontThigh = RFrontThigh = IsFemale()
NPC L RearThigh = LRearThigh = IsFemale()
NPC R RearThigh = RRearThigh = IsFemale()
NPC L RearCalf = LRearCalf = IsFemale()
NPC R RearCalf = RRearCalf = IsFemale()
"""


def generate_ostim_collision_female() -> str:
    """Valid CBPC 1.5/1.6 female collision config (anti-dent, anti-collapse, OStim ready)."""
    return """#######################################################################
# Soften the Body — CBPCollisionConfig_Female.txt (OStim Standalone Ready)
#
# CBPC 1.5/1.6 format:
# - [AffectedNodes] & [ColliderNodes] declare node names (with @ self-exclusions)
# - Separate [NodeName] sections define spheres: x0,y0,z0,r0 | x100,y100,z100,r100
# - Self forearms & head are excluded from breast nodes so idle/walk/combat
#   animations never dent or collapse the chest, while partner/hand touch works!
#######################################################################

[Options]
Conditions = IsFemale()
Priority = 50

[ExtraOptions]
BellyBulgeSpeed = 0.65
BellyBulge = 1.6
BellyBulgeMax = 3.8
BellyBulgePosLowest = -4.5
BellyBulgeReturnTime = 1.2
VaginaOpeningMultiplier = 1.0
VaginaOpeningLimit = 4.2
AnusOpeningMultiplier = 0.85
AnusOpeningLimit = 3.0

[AffectedNodes]
NPC L Breast (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])
NPC R Breast (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])
NPC L Breast01 (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])
NPC R Breast01 (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])
NPC L Breast02 (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])
NPC R Breast02 (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])
NPC L Breast03 (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])
NPC R Breast03 (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])
NPC L Butt
NPC R Butt
NPC Belly
NPC L FrontThigh (@NPC L Forearm [LLar], @NPC R Forearm [RLar])
NPC R FrontThigh (@NPC L Forearm [LLar], @NPC R Forearm [RLar])
NPC L RearThigh
NPC R RearThigh
NPC L Pussy02
NPC R Pussy02
NPC Clit

[ColliderNodes]
NPC L Hand [LHnd]
NPC R Hand [RHnd]
NPC L Finger20 [LF20]
NPC R Finger20 [RF20]
NPC L Finger21 [LF21]
NPC R Finger21 [RF21]
NPC L Forearm [LLar]
NPC R Forearm [RLar]
NPC L Thigh [LThg]
NPC R Thigh [RThg]
NPC Head [Head]

# --- Breast Affected Spheres (calibrated 3BA radii — zero self-denting) ---
[NPC L Breast]
0.0,3.2,-1.0,2.4 | 0.0,4.5,-1.6,3.4

[NPC R Breast]
0.0,3.2,-1.0,2.4 | 0.0,4.5,-1.6,3.4

[NPC L Breast01]
0.0,2.2,0.4,1.8 | 0.0,3.0,0.5,2.5

[NPC R Breast01]
0.0,2.2,0.4,1.8 | 0.0,3.0,0.5,2.5

[NPC L Breast02]
0.0,2.8,-0.5,2.0 | 0.0,3.8,-0.8,2.8

[NPC R Breast02]
0.0,2.8,-0.5,2.0 | 0.0,3.8,-0.8,2.8

[NPC L Breast03]
0.0,3.2,-1.2,1.8 | 0.0,4.2,-1.6,2.6

[NPC R Breast03]
0.0,3.2,-1.2,1.8 | 0.0,4.2,-1.6,2.6

# --- Glutes / Belly / Thighs / Lower-Body ---
[NPC L Butt]
-1.2,-2.2,-1.0,4.0 | -1.6,-3.0,-1.2,5.6

[NPC R Butt]
1.2,-2.2,-1.0,4.0 | 1.6,-3.0,-1.2,5.6

[NPC Belly]
0.0,2.6,-0.5,3.4 | 0.0,3.8,-0.8,4.8

[NPC L FrontThigh]
-0.6,2.0,-4.0,3.6 | -0.8,2.8,-4.2,4.8

[NPC R FrontThigh]
0.6,2.0,-4.0,3.6 | 0.8,2.8,-4.2,4.8

[NPC L RearThigh]
-0.6,-2.2,-4.5,3.8 | -0.8,-3.0,-4.6,5.0

[NPC R RearThigh]
0.6,-2.2,-4.5,3.8 | 0.8,-3.0,-4.6,5.0

[NPC L Pussy02]
0.0,0.4,-1.0,1.6 | 0.0,0.6,-1.1,2.0

[NPC R Pussy02]
0.0,0.4,-1.0,1.6 | 0.0,0.6,-1.1,2.0

[NPC Clit]
0.0,1.2,-0.4,1.1 | 0.0,1.4,-0.5,1.3

# --- Collider Spheres ---
[NPC L Hand [LHnd]]
0.0,3.4,0.0,2.0 | 0.0,3.6,0.0,2.3
0.0,6.0,0.2,1.7 | 0.0,6.3,0.2,1.9

[NPC R Hand [RHnd]]
0.0,3.4,0.0,2.0 | 0.0,3.6,0.0,2.3
0.0,6.0,0.2,1.7 | 0.0,6.3,0.2,1.9

[NPC L Finger20 [LF20]]
0.0,2.0,0.0,1.1 | 0.0,2.2,0.0,1.3

[NPC R Finger20 [RF20]]
0.0,2.0,0.0,1.1 | 0.0,2.2,0.0,1.3

[NPC L Finger21 [LF21]]
0.0,1.8,0.0,1.0 | 0.0,2.0,0.0,1.1

[NPC R Finger21 [RF21]]
0.0,1.8,0.0,1.0 | 0.0,2.0,0.0,1.1

[NPC L Forearm [LLar]]
0.0,5.0,0.0,2.2 | 0.0,5.2,0.0,2.6
0.0,12.0,0.0,1.9 | 0.0,12.2,0.0,2.3

[NPC R Forearm [RLar]]
0.0,5.0,0.0,2.2 | 0.0,5.2,0.0,2.6
0.0,12.0,0.0,1.9 | 0.0,12.2,0.0,2.3

[NPC L Thigh [LThg]]
0.0,0.5,-8.0,4.2 | 0.0,0.8,-8.0,5.4
0.0,0.5,-18.0,3.6 | 0.0,0.8,-18.0,4.6

[NPC R Thigh [RThg]]
0.0,0.5,-8.0,4.2 | 0.0,0.8,-8.0,5.4
0.0,0.5,-18.0,3.6 | 0.0,0.8,-18.0,4.6

[NPC Head [Head]]
0.0,5.5,-2.5,2.6 | 0.0,5.8,-2.5,2.9
"""


def generate_ostim_collision_male() -> str:
    """Valid CBPC 1.5/1.6 male collider spheres (palms, fingers, forearms, torso, legs)."""
    return """#######################################################################
# Soften the Body — CBPCollisionConfig_Male.txt (OStim Standalone Ready)
#
# CBPC 1.5/1.6 format with calibrated palm, finger, forearm, torso, thigh,
# and pelvic colliders so OStim scenes indent soft tissue smoothly without
# collapsing or clipping meshes.
#######################################################################

[Options]
Conditions = NOT IsFemale()
Priority = 50

[ColliderNodes]
NPC L Hand [LHnd]
NPC R Hand [RHnd]
NPC L Finger10 [LF10]
NPC R Finger10 [RF10]
NPC L Finger20 [LF20]
NPC R Finger20 [RF20]
NPC L Finger21 [LF21]
NPC R Finger21 [RF21]
NPC L Forearm [LLar]
NPC R Forearm [RLar]
NPC Spine2 [Spn2]
NPC Pelvis [Pelv]
NPC L Thigh [LThg]
NPC R Thigh [RThg]
NPC Head [Head]
NPC Genitals01 [Gen01]
NPC Genitals02 [Gen02]
NPC Genitals03 [Gen03]
NPC Genitals04 [Gen04]
NPC Genitals05 [Gen05]
NPC Genitals06 [Gen06]

[NPC L Hand [LHnd]]
0.0,3.8,0.0,2.4 | 0.0,4.2,0.0,2.8
0.0,6.8,0.2,2.0 | 0.0,7.2,0.2,2.3

[NPC R Hand [RHnd]]
0.0,3.8,0.0,2.4 | 0.0,4.2,0.0,2.8
0.0,6.8,0.2,2.0 | 0.0,7.2,0.2,2.3

[NPC L Finger10 [LF10]]
0.0,2.0,0.0,1.2 | 0.0,2.2,0.0,1.4

[NPC R Finger10 [RF10]]
0.0,2.0,0.0,1.2 | 0.0,2.2,0.0,1.4

[NPC L Finger20 [LF20]]
0.0,2.2,0.0,1.3 | 0.0,2.4,0.0,1.5

[NPC R Finger20 [RF20]]
0.0,2.2,0.0,1.3 | 0.0,2.4,0.0,1.5

[NPC L Finger21 [LF21]]
0.0,2.0,0.0,1.1 | 0.0,2.2,0.0,1.3

[NPC R Finger21 [RF21]]
0.0,2.0,0.0,1.1 | 0.0,2.2,0.0,1.3

[NPC L Forearm [LLar]]
0.0,6.0,0.0,2.6 | 0.0,6.4,0.0,3.1
0.0,13.5,0.0,2.2 | 0.0,14.0,0.0,2.6

[NPC R Forearm [RLar]]
0.0,6.0,0.0,2.6 | 0.0,6.4,0.0,3.1
0.0,13.5,0.0,2.2 | 0.0,14.0,0.0,2.6

[NPC Spine2 [Spn2]]
0.0,3.6,2.0,5.6 | 0.0,4.2,2.0,6.8

[NPC Pelvis [Pelv]]
0.0,2.2,-1.0,4.6 | 0.0,2.8,-1.0,5.6

[NPC L Thigh [LThg]]
0.0,0.5,-9.0,4.6 | 0.0,0.8,-9.0,5.8
0.0,0.5,-19.0,4.0 | 0.0,0.8,-19.0,5.0

[NPC R Thigh [RThg]]
0.0,0.5,-9.0,4.6 | 0.0,0.8,-9.0,5.8
0.0,0.5,-19.0,4.0 | 0.0,0.8,-19.0,5.0

[NPC Head [Head]]
0.0,5.6,-2.6,2.8 | 0.0,6.0,-2.6,3.1

[NPC Genitals01 [Gen01]]
0.0,2.5,0.0,1.6 | 0.0,2.8,0.0,1.9

[NPC Genitals02 [Gen02]]
0.0,2.5,0.0,1.6 | 0.0,2.8,0.0,1.9

[NPC Genitals03 [Gen03]]
0.0,2.5,0.0,1.6 | 0.0,2.8,0.0,1.9

[NPC Genitals04 [Gen04]]
0.0,2.5,0.0,1.6 | 0.0,2.8,0.0,1.9

[NPC Genitals05 [Gen05]]
0.0,2.5,0.0,1.5 | 0.0,2.8,0.0,1.8

[NPC Genitals06 [Gen06]]
0.0,2.0,0.0,1.4 | 0.0,2.3,0.0,1.7
"""


# =============================================================================
# 3. FASTER HDT-SMP (FSMP) XML GENERATOR (CBBE 3BA FULL BODY SOFT RIG)
# =============================================================================


def smp_bone_xml(
    name: str,
    mass: float,
    inertia: float,
    lin_damp: float,
    ang_damp: float,
    grav_factor: float,
) -> str:
    return (
        f'  <bone name="{name}">\n'
        f"    <mass>{fmt(mass, 3)}</mass>\n"
        f'    <inertia x="{fmt(inertia, 2)}" y="{fmt(inertia, 2)}" z="{fmt(inertia, 2)}"/>\n'
        f"    <centerOfMassTransform>\n"
        f'      <basis x="0" y="0" z="0" w="1"/>\n'
        f'      <origin x="0" y="0" z="0"/>\n'
        f"    </centerOfMassTransform>\n"
        f"    <linearDamping>{fmt(lin_damp, 3)}</linearDamping>\n"
        f"    <angularDamping>{fmt(ang_damp, 3)}</angularDamping>\n"
        f"    <friction>0.35</friction>\n"
        f"    <rollingFriction>0.25</rollingFriction>\n"
        f"    <restitution>0.03</restitution>\n"
        f"    <gravity-factor>{fmt(grav_factor, 2)}</gravity-factor>\n"
        f"  </bone>\n"
    )


def smp_constraint_xml(
    body_a: str,
    body_b: str,
    *,
    lim_low: tuple[float, float, float],
    lim_high: tuple[float, float, float],
    ang_low: tuple[float, float, float],
    ang_high: tuple[float, float, float],
    lin_stiff: tuple[float, float, float],
    ang_stiff: tuple[float, float, float],
    lin_damp: tuple[float, float, float],
    ang_damp: tuple[float, float, float],
    lin_eq: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bounce: float = 0.0,
) -> str:
    return (
        f'  <generic-constraint bodyA="{body_a}" bodyB="{body_b}">\n'
        f"    <frameInLerp>\n"
        f"      <translationLerp>0</translationLerp>\n"
        f"      <rotationLerp>0</rotationLerp>\n"
        f"    </frameInLerp>\n"
        f"    <useLinearReferenceFrameA>false</useLinearReferenceFrameA>\n"
        f'    <linearLowerLimit x="{fmt(lim_low[0], 2)}" y="{fmt(lim_low[1], 2)}" z="{fmt(lim_low[2], 2)}"/>\n'
        f'    <linearUpperLimit x="{fmt(lim_high[0], 2)}" y="{fmt(lim_high[1], 2)}" z="{fmt(lim_high[2], 2)}"/>\n'
        f'    <angularLowerLimit x="{fmt(ang_low[0], 3)}" y="{fmt(ang_low[1], 3)}" z="{fmt(ang_low[2], 3)}"/>\n'
        f'    <angularUpperLimit x="{fmt(ang_high[0], 3)}" y="{fmt(ang_high[1], 3)}" z="{fmt(ang_high[2], 3)}"/>\n'
        f'    <linearStiffness x="{fmt(lin_stiff[0], 2)}" y="{fmt(lin_stiff[1], 2)}" z="{fmt(lin_stiff[2], 2)}"/>\n'
        f'    <angularStiffness x="{fmt(ang_stiff[0], 2)}" y="{fmt(ang_stiff[1], 2)}" z="{fmt(ang_stiff[2], 2)}"/>\n'
        f'    <linearDamping x="{fmt(lin_damp[0], 2)}" y="{fmt(lin_damp[1], 2)}" z="{fmt(lin_damp[2], 2)}"/>\n'
        f'    <angularDamping x="{fmt(ang_damp[0], 2)}" y="{fmt(ang_damp[1], 2)}" z="{fmt(ang_damp[2], 2)}"/>\n'
        f'    <linearEquilibrium x="{fmt(lin_eq[0], 2)}" y="{fmt(lin_eq[1], 2)}" z="{fmt(lin_eq[2], 2)}"/>\n'
        f'    <angularEquilibrium x="0" y="0" z="0"/>\n'
        f'    <linearBounce x="{fmt(bounce, 2)}" y="{fmt(bounce, 2)}" z="{fmt(bounce, 2)}"/>\n'
        f'    <angularBounce x="{fmt(bounce, 2)}" y="{fmt(bounce, 2)}" z="{fmt(bounce, 2)}"/>\n'
        f"  </generic-constraint>\n"
    )


def generate_fsmp_xml(p: SoftnessProfile) -> str:
    """Generate a calibrated full-body CBBE 3BA Faster HDT-SMP XML rig (natural weighty settle)."""
    k = p.smp_stiffness_scale
    d = p.smp_damping_scale
    lim = p.smp_limit_scale
    g = p.gravity_scale

    kinematic_bones = [
        "NPC Spine2 [Spn2]",
        "NPC Spine1 [Spn1]",
        "NPC Pelvis [Pelv]",
        "NPC L Thigh [LThg]",
        "NPC R Thigh [RThg]",
        "NPC L Calf [LClf]",
        "NPC R Calf [RClf]",
        "NPC L Hand [LHnd]",
        "NPC R Hand [RHnd]",
        "NPC L Forearm [LLar]",
        "NPC R Forearm [RLar]",
    ]

    parts: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>\n',
        f"<!-- ==================================================================\n",
        f"     {MOD_NAME} v{MOD_VERSION} — Faster HDT-SMP Full-Body Soft Rig\n",
        f"     Preset: {p.display_name}\n",
        f"     Target: CBBE 3BA (3BBB) + XPMSSE + OStim Standalone\n",
        f"     Live reload in Skyrim console (~): smp reset\n",
        f"     ================================================================== -->\n",
        '<system xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="description.xsd">\n\n',
        "  <!-- Default kinematic (mass=0) fallback for unlisted skeleton bones -->\n",
        "  <bone-default>\n",
        "    <mass>0.0</mass>\n",
        '    <inertia x="0" y="0" z="0"/>\n',
        "    <centerOfMassTransform>\n",
        '      <basis x="0" y="0" z="0" w="1"/>\n',
        '      <origin x="0" y="0" z="0"/>\n',
        "    </centerOfMassTransform>\n",
        "    <linearDamping>0.32</linearDamping>\n",
        "    <angularDamping>0.36</angularDamping>\n",
        "    <friction>0.35</friction>\n",
        "    <rollingFriction>0.25</rollingFriction>\n",
        "    <restitution>0.03</restitution>\n",
        "    <margin-multiplier>0.5</margin-multiplier>\n",
        "  </bone-default>\n\n",
        "  <!-- Kinematic anchor bones (follow animations, drive soft tissue) -->\n",
    ]
    for b in kinematic_bones:
        parts.append(f'  <bone name="{b}"/>\n')

    parts.append("\n  <!-- Dynamic soft-body bones: 3BA Layered Breasts (Bullet zeta ~0.52: fluid soft motion + clean settle) -->\n")
    breast_specs = [
        ("NPC L Breast", 0.24, 10.0, 0.32, 0.36, 0.08 * g),
        ("NPC R Breast", 0.24, 10.0, 0.32, 0.36, 0.08 * g),
        ("NPC L Breast01", 0.18, 8.0, 0.30, 0.34, 0.09 * g),
        ("NPC R Breast01", 0.18, 8.0, 0.30, 0.34, 0.09 * g),
        ("NPC L Breast02", 0.22, 9.0, 0.28, 0.32, 0.11 * g),
        ("NPC R Breast02", 0.22, 9.0, 0.28, 0.32, 0.11 * g),
        ("NPC L Breast03", 0.20, 8.5, 0.26, 0.30, 0.12 * g),
        ("NPC R Breast03", 0.20, 8.5, 0.26, 0.30, 0.12 * g),
    ]
    for name, mass, inertia, ld, ad, gf in breast_specs:
        parts.append(smp_bone_xml(name, mass, inertia, clamp(ld * d, 0.14, 0.72), clamp(ad * d, 0.16, 0.76), clamp(gf, 0.04, 0.22)))

    parts.append("\n  <!-- Dynamic soft-body bones: Butt, Belly, Thighs & Calves -->\n")
    body_specs = [
        ("NPC L Butt", 0.36, 14.0, 0.32, 0.36, 0.10 * g),
        ("NPC R Butt", 0.36, 14.0, 0.32, 0.36, 0.10 * g),
        ("NPC Belly", 0.26, 11.0, 0.34, 0.38, 0.08 * g),
        ("NPC L FrontThigh", 0.28, 12.0, 0.35, 0.38, 0.07 * g),
        ("NPC R FrontThigh", 0.28, 12.0, 0.35, 0.38, 0.07 * g),
        ("NPC L RearThigh", 0.32, 13.0, 0.34, 0.38, 0.08 * g),
        ("NPC R RearThigh", 0.32, 13.0, 0.34, 0.38, 0.08 * g),
        ("NPC L RearCalf", 0.20, 10.0, 0.38, 0.42, 0.05 * g),
        ("NPC R RearCalf", 0.20, 10.0, 0.38, 0.42, 0.05 * g),
    ]
    for name, mass, inertia, ld, ad, gf in body_specs:
        parts.append(smp_bone_xml(name, mass, inertia, clamp(ld * d, 0.16, 0.76), clamp(ad * d, 0.18, 0.80), clamp(gf, 0.03, 0.18)))

    parts.append("\n  <!-- 6-DOF Spring Constraints: Breasts attached to Spine2 (bodyA rest pivot) -->\n")
    for side in ("L", "R"):
        parts.append(
            smp_constraint_xml(
                f"NPC {side} Breast",
                "NPC Spine2 [Spn2]",
                lim_low=(-1.20 * lim, -0.80 * lim, -1.35 * lim),
                lim_high=(1.20 * lim, 1.10 * lim, 1.25 * lim),
                ang_low=(-0.11 * lim, -0.08 * lim, -0.08 * lim),
                ang_high=(0.11 * lim, 0.08 * lim, 0.08 * lim),
                lin_stiff=(175.0 * k, 165.0 * k, 155.0 * k),
                ang_stiff=(92.0 * k, 85.0 * k, 85.0 * k),
                lin_damp=(6.8 * d, 6.5 * d, 6.2 * d),
                ang_damp=(4.6 * d, 4.3 * d, 4.3 * d),
                lin_eq=(0.0, 0.0, 0.0),
            )
        )
        for idx, (stiff_m, lim_m) in enumerate([(1.10, 0.88), (0.98, 1.00), (0.86, 1.12)], start=1):
            parts.append(
                smp_constraint_xml(
                    f"NPC {side} Breast0{idx}",
                    "NPC Spine2 [Spn2]",
                    lim_low=(-1.50 * lim * lim_m, -0.95 * lim * lim_m, -1.75 * lim * lim_m),
                    lim_high=(1.50 * lim * lim_m, 1.35 * lim * lim_m, 1.60 * lim * lim_m),
                    ang_low=(-0.14 * lim * lim_m, -0.10 * lim * lim_m, -0.11 * lim * lim_m),
                    ang_high=(0.14 * lim * lim_m, 0.10 * lim * lim_m, 0.11 * lim * lim_m),
                    lin_stiff=(125.0 * k * stiff_m, 118.0 * k * stiff_m, 110.0 * k * stiff_m),
                    ang_stiff=(68.0 * k * stiff_m, 62.0 * k * stiff_m, 62.0 * k * stiff_m),
                    lin_damp=(5.4 * d, 5.2 * d, 5.0 * d),
                    ang_damp=(3.8 * d, 3.5 * d, 3.5 * d),
                    lin_eq=(0.0, 0.0, 0.0),
                )
            )

    parts.append("\n  <!-- 6-DOF Spring Constraints: Butt & Belly attached to Pelvis -->\n")
    for side in ("L", "R"):
        parts.append(
            smp_constraint_xml(
                f"NPC {side} Butt",
                "NPC Pelvis [Pelv]",
                lim_low=(-1.70 * lim, -1.60 * lim, -1.80 * lim),
                lim_high=(1.70 * lim, 1.70 * lim, 1.70 * lim),
                ang_low=(-0.10 * lim, -0.08 * lim, -0.08 * lim),
                ang_high=(0.10 * lim, 0.08 * lim, 0.08 * lim),
                lin_stiff=(130.0 * k, 122.0 * k, 118.0 * k),
                ang_stiff=(72.0 * k, 65.0 * k, 65.0 * k),
                lin_damp=(6.8 * d, 6.4 * d, 6.2 * d),
                ang_damp=(4.4 * d, 4.1 * d, 4.1 * d),
                lin_eq=(0.0, 0.0, 0.0),
            )
        )

    parts.append(
        smp_constraint_xml(
            "NPC Belly",
            "NPC Pelvis [Pelv]",
            lim_low=(-1.15 * lim, -1.25 * lim, -1.35 * lim),
            lim_high=(1.15 * lim, 1.65 * lim, 1.30 * lim),
            ang_low=(-0.08 * lim, -0.06 * lim, -0.06 * lim),
            ang_high=(0.08 * lim, 0.06 * lim, 0.06 * lim),
            lin_stiff=(132.0 * k, 118.0 * k, 125.0 * k),
            ang_stiff=(74.0 * k, 68.0 * k, 68.0 * k),
            lin_damp=(6.2 * d, 5.8 * d, 6.0 * d),
            ang_damp=(4.2 * d, 3.9 * d, 3.9 * d),
            lin_eq=(0.0, 0.0, 0.0),
        )
    )

    parts.append("\n  <!-- 6-DOF Spring Constraints: Thighs & Calves -->\n")
    for side in ("L", "R"):
        thigh_parent = f"NPC {side} Thigh [{side}Thg]"
        calf_parent = f"NPC {side} Calf [{side}Clf]"
        for region in ("FrontThigh", "RearThigh"):
            parts.append(
                smp_constraint_xml(
                    f"NPC {side} {region}",
                    thigh_parent,
                    lim_low=(-1.25 * lim, -1.35 * lim, -1.25 * lim),
                    lim_high=(1.25 * lim, 1.45 * lim, 1.25 * lim),
                    ang_low=(-0.06 * lim, -0.06 * lim, -0.06 * lim),
                    ang_high=(0.06 * lim, 0.06 * lim, 0.06 * lim),
                    lin_stiff=(145.0 * k, 132.0 * k, 138.0 * k),
                    ang_stiff=(80.0 * k, 74.0 * k, 74.0 * k),
                    lin_damp=(6.8 * d, 6.4 * d, 6.6 * d),
                    ang_damp=(4.5 * d, 4.2 * d, 4.2 * d),
                )
            )
        parts.append(
            smp_constraint_xml(
                f"NPC {side} RearCalf",
                calf_parent,
                lim_low=(-0.80 * lim, -1.00 * lim, -0.80 * lim),
                lim_high=(0.80 * lim, 1.00 * lim, 0.80 * lim),
                ang_low=(-0.04 * lim, -0.04 * lim, -0.04 * lim),
                ang_high=(0.04 * lim, 0.04 * lim, 0.04 * lim),
                lin_stiff=(165.0 * k, 152.0 * k, 158.0 * k),
                ang_stiff=(90.0 * k, 84.0 * k, 84.0 * k),
                lin_damp=(6.4 * d, 6.0 * d, 6.2 * d),
                ang_damp=(4.3 * d, 4.0 * d, 4.0 * d),
            )
        )

    # Mesh-accurate collision shape for CBBE 3BA body (gentle margin & shallow penetration to prevent denting)
    parts.append(
        """
  <!-- Mesh-accurate soft collision shape for CBBE 3BA body -->
  <per-triangle-shape name="3BA">
    <margin>0.08</margin>
    <penetration>0.30</penetration>
    <tag>body</tag>
    <no-collide-with-tag>body</no-collide-with-tag>
    <weight-threshold bone="NPC L Breast">0.20</weight-threshold>
    <weight-threshold bone="NPC R Breast">0.20</weight-threshold>
    <weight-threshold bone="NPC L Breast01">0.20</weight-threshold>
    <weight-threshold bone="NPC R Breast01">0.20</weight-threshold>
    <weight-threshold bone="NPC L Breast02">0.20</weight-threshold>
    <weight-threshold bone="NPC R Breast02">0.20</weight-threshold>
    <weight-threshold bone="NPC L Breast03">0.20</weight-threshold>
    <weight-threshold bone="NPC R Breast03">0.20</weight-threshold>
    <weight-threshold bone="NPC L Butt">0.25</weight-threshold>
    <weight-threshold bone="NPC R Butt">0.25</weight-threshold>
    <weight-threshold bone="NPC Belly">0.25</weight-threshold>
    <weight-threshold bone="NPC L FrontThigh">0.30</weight-threshold>
    <weight-threshold bone="NPC R FrontThigh">0.30</weight-threshold>
    <weight-threshold bone="NPC L RearThigh">0.30</weight-threshold>
    <weight-threshold bone="NPC R RearThigh">0.30</weight-threshold>
    <weight-threshold bone="NPC L RearCalf">0.35</weight-threshold>
    <weight-threshold bone="NPC R RearCalf">0.35</weight-threshold>
  </per-triangle-shape>
</system>
"""
    )
    return "".join(parts)


def generate_fsmp_default_bbps_optional() -> str:
    """Optional defaultBBPs.xml for users running pure FSMP without 3BA's Slot-60 switcher."""
    return """<?xml version="1.0" encoding="UTF-8"?>
<!--
  Soften the Body — Optional defaultBBPs.xml (Pure FSMP Mode)
  Only install this option if you want FSMP to apply SoftenTheBody_3BA_FullBody.xml
  directly to CBBE 3BA body shapes without relying on 3BA's Slot-60 physics armor.
  If you use CBBE 3BA's built-in CBPC/SMP hotkey switcher, leave this option UNCHECKED.
-->
<default-bbps>
  <map shape="3BA" file="SKSE\\Plugins\\hdtSkinnedMeshConfigs\\SoftenTheBody_3BA_FullBody.xml"/>
  <map shape="CBBE" file="SKSE\\Plugins\\hdtSkinnedMeshConfigs\\SoftenTheBody_3BA_FullBody.xml"/>
</default-bbps>
"""


# =============================================================================
# 4. FOMOD INSTALLER GENERATOR (Mod Organizer 2 & Vortex Wizard)
# =============================================================================


def generate_fomod_info() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<fomod>
  <Name>{MOD_NAME}</Name>
  <Author>{MOD_AUTHOR}</Author>
  <Version>{MOD_VERSION}</Version>
  <Description>Full-body soft physics for CBBE 3BA supporting both CBPC and Faster HDT-SMP (FSMP), tuned for smooth OStim Standalone collisions.</Description>
</fomod>
"""


def generate_fomod_module_config(include_custom: bool = False) -> str:
    custom_cbpc_plugin = ""
    custom_fsmp_plugin = ""
    if include_custom:
        custom_cbpc_plugin = """
            <plugin name="Custom Soft (Generated via build_mod.py)">
              <description>Your custom CBPC preset generated with tools/build_mod.py --custom.</description>
              <files>
                <folder source="08_CBPC_Custom" destination="" priority="1"/>
              </files>
              <typeDescriptor><type name="Optional"/></typeDescriptor>
            </plugin>"""
        custom_fsmp_plugin = """
            <plugin name="Custom Soft FSMP XML (Generated via build_mod.py)">
              <description>Your custom Faster HDT-SMP full-body XML generated with tools/build_mod.py --custom.</description>
              <files>
                <folder source="09_FSMP_Custom" destination="" priority="1"/>
              </files>
              <typeDescriptor><type name="Optional"/></typeDescriptor>
            </plugin>"""

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="http://qconsulting.ca/fo3/ModConfig5.0.xsd">
  <moduleName>{MOD_NAME}</moduleName>
  <installSteps order="Explicit">

    <installStep name="Step 1: CBPC Softness Preset (CBBE 3BA Full Body)">
      <optionalFileGroups order="Explicit">
        <group name="Choose CBPC Softness Level" type="SelectExactlyOne">
          <plugins order="Explicit">
            <plugin name="02 - Plush Soft (Recommended Default)">
              <description>Balanced, supple full-body softness across breasts (3-bone), butt, belly, thighs, and calves. Ideal for everyday play and OStim Standalone.</description>
              <files>
                <folder source="02_CBPC_PlushSoft" destination="" priority="1"/>
              </files>
              <typeDescriptor><type name="Recommended"/></typeDescriptor>
            </plugin>
            <plugin name="01 - Gentle Soft (Natural &amp; Subtle)">
              <description>Realistic, restrained softness with gentle gravity and quick settling.</description>
              <files>
                <folder source="01_CBPC_GentleSoft" destination="" priority="1"/>
              </files>
              <typeDescriptor><type name="Optional"/></typeDescriptor>
            </plugin>
            <plugin name="03 - Ultra Soft (Maximum Squish &amp; Flow)">
              <description>Deep, plush, slow-settling softness with wider travel and strong motion response.</description>
              <files>
                <folder source="03_CBPC_UltraSoft" destination="" priority="1"/>
              </files>
              <typeDescriptor><type name="Optional"/></typeDescriptor>
            </plugin>{custom_cbpc_plugin}
            <plugin name="None (Skip CBPC Configs — FSMP Only)">
              <description>Do not install CBPC bounce configs. Pick this only if you run pure Faster HDT-SMP.</description>
              <files/>
              <typeDescriptor><type name="Optional"/></typeDescriptor>
            </plugin>
          </plugins>
        </group>

        <group name="OStim Standalone Soft Collisions (CBPC)" type="SelectAny">
          <plugins order="Explicit">
            <plugin name="Install OStim Standalone Soft Collision Pack (Recommended)">
              <description>Adds smooth full-body female &amp; male hand/palm/finger/torso/thigh/pelvic colliders and smoothed BellyBulge return speed for OStim Standalone scenes.</description>
              <files>
                <folder source="04_OStim_Collisions" destination="" priority="2"/>
              </files>
              <typeDescriptor><type name="Recommended"/></typeDescriptor>
            </plugin>
          </plugins>
        </group>
      </optionalFileGroups>
    </installStep>

    <installStep name="Step 2: Faster HDT-SMP (FSMP) Full-Body XML">
      <optionalFileGroups order="Explicit">
        <group name="Choose Faster HDT-SMP Softness XML" type="SelectExactlyOne">
          <plugins order="Explicit">
            <plugin name="02 - Plush Soft FSMP XML (Recommended Default)">
              <description>Full-body Faster HDT-SMP XML rig (breasts, butt, belly, thighs, calves) tuned to match the Plush Soft CBPC feel.</description>
              <files>
                <folder source="06_FSMP_PlushSoft" destination="" priority="1"/>
              </files>
              <typeDescriptor><type name="Recommended"/></typeDescriptor>
            </plugin>
            <plugin name="01 - Gentle Soft FSMP XML">
              <description>Subtle, realistic Faster HDT-SMP full-body XML rig.</description>
              <files>
                <folder source="05_FSMP_GentleSoft" destination="" priority="1"/>
              </files>
              <typeDescriptor><type name="Optional"/></typeDescriptor>
            </plugin>
            <plugin name="03 - Ultra Soft FSMP XML">
              <description>Deep squish, wide-travel Faster HDT-SMP full-body XML rig.</description>
              <files>
                <folder source="07_FSMP_UltraSoft" destination="" priority="1"/>
              </files>
              <typeDescriptor><type name="Optional"/></typeDescriptor>
            </plugin>{custom_fsmp_plugin}
            <plugin name="None (Skip FSMP XML — CBPC Only)">
              <description>Do not install Faster HDT-SMP XML configs.</description>
              <files/>
              <typeDescriptor><type name="Optional"/></typeDescriptor>
            </plugin>
          </plugins>
        </group>

        <group name="Optional Pure-FSMP Auto-Binding (defaultBBPs.xml)" type="SelectAny">
          <plugins order="Explicit">
            <plugin name="Bind SoftenTheBody XML via defaultBBPs.xml (Pure FSMP Only)">
              <description>WARNING: Leave UNCHECKED if you use CBBE 3BA's built-in CBPC/SMP hotkey switcher (Slot 60). Only check this if you run pure FSMP without CBPC on the body.</description>
              <files>
                <folder source="10_FSMP_PureDefaultBBP" destination="" priority="3"/>
              </files>
              <typeDescriptor><type name="Optional"/></typeDescriptor>
            </plugin>
          </plugins>
        </group>
      </optionalFileGroups>
    </installStep>

    <installStep name="Step 3: In-Game MCM Menu (Recommended)">
      <optionalFileGroups order="Explicit">
        <group name="Soften the Body MCM (Requires SkyUI + MCM Helper)" type="SelectAny">
          <plugins order="Explicit">
            <plugin name="Install In-Game MCM Menu (ESP + Scripts + SKSE DLL)">
              <description>Installs SoftenTheBody.esp (ESL-flagged, 0 plugin slots), compiled Papyrus scripts, MCM Helper config.json/settings.ini, and SoftenTheBody.dll for live in-game physics sliders without restarting Skyrim.</description>
              <files>
                <folder source="11_MCM_Menu" destination="" priority="4"/>
              </files>
              <typeDescriptor><type name="Recommended"/></typeDescriptor>
            </plugin>
          </plugins>
        </group>
      </optionalFileGroups>
    </installStep>

  </installSteps>
</config>
"""


# =============================================================================
# 5. BUILD, VALIDATE, AND PACKAGE
# =============================================================================


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\r\n")


def validate_xml_file(path: Path) -> None:
    ET.parse(path)


def validate_cbpc_file(path: Path) -> None:
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("["):
            continue
        if "=" in line or "|" in line or "," in line:
            continue
        parts = line.split()
        if len(parts) < 2:
            raise ValueError(f"{path}:{lineno} invalid CBPC line: {raw!r}")
        for num in parts[1:]:
            float(num)  # raises ValueError if non-numeric


VALID_MCM_CONTROL_TYPES = {
    "empty",
    "header",
    "text",
    "toggle",
    "hiddenToggle",
    "slider",
    "stepper",
    "menu",
    "enum",
    "color",
    "keymap",
    "input",
}


def validate_mcm_files(mcm_root: Path) -> int:
    """Validate MCM Helper config.json against settings.ini defaults, bounds, and ContentHandler types."""
    cfg_path = mcm_root / "MCM" / "Config" / "SoftenTheBody" / "config.json"
    ini_path = mcm_root / "MCM" / "Config" / "SoftenTheBody" / "settings.ini"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    if cfg.get("modName") != "SoftenTheBody":
        raise ValueError("MCM config.json modName must match folder name 'SoftenTheBody'")
    if "minMcmVersion" in cfg and int(cfg["minMcmVersion"]) < 13:
        raise ValueError("MCM config.json minMcmVersion must be >= 13 or omitted")

    ini = configparser.ConfigParser()
    ini.optionxform = str  # preserve case
    ini.read(ini_path, encoding="utf-8")

    checked = 0
    seen_ids: set[str] = set()
    for page in cfg.get("pages", []):
        for ctrl in page.get("content", []):
            ctype = ctrl.get("type", "")
            if ctype not in VALID_MCM_CONTROL_TYPES:
                raise ValueError(f"Unsupported MCM Helper control type: {ctype!r}")
            cid = ctrl.get("id")
            if not cid:
                continue
            if cid in seen_ids:
                raise ValueError(f"Duplicate MCM control id: {cid}")
            seen_ids.add(cid)
            if ":" not in cid:
                raise ValueError(f"MCM id must be 'key:Section': {cid}")
            key, section = cid.split(":", 1)
            if not ini.has_option(section, key):
                raise ValueError(f"Missing default in settings.ini for {cid}")
            raw_val = ini.get(section, key)
            vopts = ctrl.get("valueOptions", {})
            src_type = vopts.get("sourceType", "")
            if src_type == "ModSettingFloat":
                val = float(raw_val)
                if ctrl.get("type") == "slider":
                    lo, hi, step = float(vopts["min"]), float(vopts["max"]), float(vopts["step"])
                    if not (lo <= val <= hi and step > 0):
                        raise ValueError(f"Slider {cid} default {val} outside [{lo}, {hi}]")
            elif src_type == "ModSettingInt":
                val = int(raw_val)
                if ctrl.get("type") == "enum":
                    opts = vopts.get("options", [])
                    if not (0 <= val < len(opts)):
                        raise ValueError(f"Enum {cid} default {val} outside 0..{len(opts)-1}")
            elif src_type == "ModSettingBool":
                if raw_val not in ("0", "1", "true", "false", "True", "False"):
                    raise ValueError(f"Bool {cid} invalid default {raw_val!r}")
            checked += 1
    return checked


def build_all(custom_profile: SoftnessProfile | None = None) -> Path:
    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    profiles = list(PRESETS)
    if custom_profile is not None:
        profiles.append(custom_profile)

    xml_files_to_validate: list[Path] = []
    cbpc_files_to_validate: list[Path] = []

    # 1. Write CBPC and FSMP files for every preset
    for profile in profiles:
        cbpc_dir = BUILD_DIR / profile.folder_cbpc / "SKSE" / "Plugins"
        breast_amp, butt_amp = generate_cbpc_amplitudes(profile)
        cbpc_3b = generate_cbpc_3b(profile)
        cbpc_grav = generate_cbpc_3b_gravity(profile)
        cbpc_butt = generate_cbpc_butt(profile)
        cbpc_belly = generate_cbpc_belly(profile)
        cbpc_leg = generate_cbpc_leg(profile)
        cbpc_zz = (
            cbpc_header(
                "CBPConfig_ZZ_SoftenTheBody.txt",
                profile,
                "Combined high-priority CBPC override (sorts alphabetically last so MCM & preset values always win).",
            )
            + cbpc_3b
            + "\n"
            + cbpc_grav
            + "\n"
            + cbpc_butt
            + "\n"
            + cbpc_belly
            + "\n"
            + cbpc_leg
            + "\n"
            + breast_amp
            + "\n"
            + butt_amp
        )
        cbpc_outputs = {
            "CBPCMasterConfig_SoftenTheBody.txt": generate_cbpc_master_config(),
            "CBPConfig_3b.txt": cbpc_3b,
            "CBPConfig_3b_Gravity.txt": cbpc_grav,
            "CBPConfig_butt.txt": cbpc_butt,
            "CBPConfig_belly.txt": cbpc_belly,
            "CBPConfig_leg.txt": cbpc_leg,
            "CBPConfig_BreastAmplitude.txt": breast_amp,
            "CBPConfig_ButtAmplitude.txt": butt_amp,
            "CBPConfig_ZZ_SoftenTheBody.txt": cbpc_zz,
        }
        for fname, text in cbpc_outputs.items():
            fpath = cbpc_dir / fname
            write_text(fpath, text)
            cbpc_files_to_validate.append(fpath)

        fsmp_dir = (
            BUILD_DIR
            / profile.folder_fsmp
            / "SKSE"
            / "Plugins"
            / "hdtSkinnedMeshConfigs"
        )
        # Ship our clearly named rig AND the standard CBBE 3BA override target
        smp_xml = generate_fsmp_xml(profile)
        for xml_name in ("SoftenTheBody_3BA_FullBody.xml", "CBBE-3BBB-3BA.xml"):
            xml_path = fsmp_dir / xml_name
            write_text(xml_path, smp_xml)
            xml_files_to_validate.append(xml_path)

    # 2. Write OStim Standalone Collision Pack
    ostim_dir = BUILD_DIR / "04_OStim_Collisions" / "SKSE" / "Plugins"
    write_text(
        ostim_dir / "CBPCollisionConfig_Female.txt", generate_ostim_collision_female()
    )
    write_text(
        ostim_dir / "CBPCollisionConfig_Male.txt", generate_ostim_collision_male()
    )

    # 3. Write optional Pure-FSMP defaultBBPs.xml
    bbp_path = (
        BUILD_DIR
        / "10_FSMP_PureDefaultBBP"
        / "SKSE"
        / "Plugins"
        / "hdtSkinnedMeshConfigs"
        / "defaultBBPs.xml"
    )
    write_text(bbp_path, generate_fsmp_default_bbps_optional())
    xml_files_to_validate.append(bbp_path)

    # 3b. Copy MCM Helper menu + Papyrus scripts, generate ESL SoftenTheBody.esp,
    #     and bundle compiled .pex scripts and SoftenTheBody.dll if present.
    mcm_out = BUILD_DIR / "11_MCM_Menu"
    if MCM_DIR.is_dir():
        shutil.copytree(MCM_DIR, mcm_out, dirs_exist_ok=True)

    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import generate_esp
    generate_esp.write_esp(mcm_out / "SoftenTheBody.esp")

    built_scripts_dir = ROOT_DIR / "build_scripts"
    if built_scripts_dir.is_dir():
        scripts_dst = mcm_out / "Scripts"
        scripts_dst.mkdir(parents=True, exist_ok=True)
        for pex_file in sorted(built_scripts_dir.glob("*.pex")):
            shutil.copy2(pex_file, scripts_dst / pex_file.name)

    built_dll = ROOT_DIR / "skse_plugin" / "build" / "Release" / "SoftenTheBody.dll"
    if built_dll.is_file():
        dll_dst = mcm_out / "SKSE" / "Plugins" / "SoftenTheBody.dll"
        dll_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(built_dll, dll_dst)

    # 4. Write FOMOD installer files
    fomod_dir = BUILD_DIR / "fomod"
    info_xml = fomod_dir / "info.xml"
    mod_cfg = fomod_dir / "ModuleConfig.xml"
    write_text(info_xml, generate_fomod_info())
    write_text(mod_cfg, generate_fomod_module_config(include_custom=custom_profile is not None))
    xml_files_to_validate.extend([info_xml, mod_cfg])

    # 5. Validate every generated file, MCM JSON/INI, and FOMOD folder references
    for x in xml_files_to_validate:
        validate_xml_file(x)
    for c in cbpc_files_to_validate:
        validate_cbpc_file(c)
    mcm_controls = validate_mcm_files(mcm_out)
    fomod_tree = ET.parse(mod_cfg)
    for folder_el in fomod_tree.findall(".//folder"):
        src_rel = folder_el.attrib.get("source", "")
        if not src_rel or not (BUILD_DIR / src_rel).is_dir():
            raise FileNotFoundError(f"FOMOD references missing source folder: {src_rel!r}")

    # 6. Package into a ready-to-install .zip for MO2 / Vortex
    zip_path = DIST_DIR / f"SoftenTheBody_v{MOD_VERSION}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(BUILD_DIR.rglob("*")):
            if file_path.is_file():
                zf.write(file_path, arcname=file_path.relative_to(BUILD_DIR))

    print(
        f"Validated {len(xml_files_to_validate)} XML files, "
        f"{len(cbpc_files_to_validate)} CBPC files, and {mcm_controls} MCM controls."
    )
    print(f"Built mod archive: {zip_path}")
    return zip_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build and tune the 'Soften the Body' Skyrim SE/AE mod."
    )
    parser.add_argument(
        "--custom",
        action="store_true",
        help="Also generate a custom preset using the 1-10 sliders below.",
    )
    parser.add_argument("--softness", type=float, default=7.0, help="Softness 1-10 (default 7)")
    parser.add_argument("--bounce", type=float, default=6.0, help="Travel/bounce 1-10 (default 6)")
    parser.add_argument("--damping", type=float, default=5.5, help="Settling speed 1-10 (default 5.5)")
    parser.add_argument("--gravity", type=float, default=6.0, help="Gravity weight 1-10 (default 6)")
    args = parser.parse_args()

    custom = None
    if args.custom:
        custom = build_custom_profile(
            args.softness, args.bounce, args.damping, args.gravity
        )
        print(f"Including custom preset: {custom.display_name}")

    build_all(custom_profile=custom)


if __name__ == "__main__":
    main()
