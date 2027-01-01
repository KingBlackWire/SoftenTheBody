#!/usr/bin/env python3
"""
Helper utility for Windows/Linux:
Copies Soften the Body's Faster HDT-SMP XML onto any existing CBBE 3BA XML
filename inside your Mod Organizer 2 / Vortex CBBE 3BA mod folder.

Why? Different versions or FOMOD choices of CBBE 3BA (3BBB) can name their
SMP XML file slightly differently (for example CBBE-3BBB-3BA.xml, 3BBB.xml,
or CBBE-3BA.xml). Run this if SMP mode doesn't immediately show the softer rig.

Usage:
  python3 tools/sync_3ba_xml.py --preset plush --target-dir "/path/to/CBBE 3BA/SKSE/Plugins/hdtSkinnedMeshConfigs"
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
PRESET_MAP = {
    "gentle": ROOT_DIR / "mod_files" / "05_FSMP_GentleSoft" / "SKSE" / "Plugins" / "hdtSkinnedMeshConfigs" / "SoftenTheBody_3BA_FullBody.xml",
    "plush": ROOT_DIR / "mod_files" / "06_FSMP_PlushSoft" / "SKSE" / "Plugins" / "hdtSkinnedMeshConfigs" / "SoftenTheBody_3BA_FullBody.xml",
    "ultra": ROOT_DIR / "mod_files" / "07_FSMP_UltraSoft" / "SKSE" / "Plugins" / "hdtSkinnedMeshConfigs" / "SoftenTheBody_3BA_FullBody.xml",
    "custom": ROOT_DIR / "mod_files" / "09_FSMP_Custom" / "SKSE" / "Plugins" / "hdtSkinnedMeshConfigs" / "SoftenTheBody_3BA_FullBody.xml",
}

SKIP_NAMES = {"configs.xml", "defaultbbps.xml"}


def main() -> None:
    parser = argparse.ArgumentParser(description="Match Soften the Body FSMP XML to your CBBE 3BA XML names.")
    parser.add_argument("--preset", choices=PRESET_MAP.keys(), default="plush")
    parser.add_argument("--target-dir", required=True, help="Path to CBBE 3BA's SKSE/Plugins/hdtSkinnedMeshConfigs folder")
    parser.add_argument("--dry-run", action="store_true", help="Show which files would be matched without modifying anything")
    args = parser.parse_args()

    src = PRESET_MAP[args.preset]
    if not src.exists():
        raise SystemExit(f"Source XML not found: {src}. Run 'python3 tools/build_mod.py' first.")

    target_dir = Path(args.target_dir)
    if not target_dir.is_dir():
        raise SystemExit(f"Target directory does not exist: {target_dir}")

    matched = [
        p for p in sorted(target_dir.glob("*.xml"))
        if p.name.lower() not in SKIP_NAMES and ("3b" in p.name.lower() or "cbbe" in p.name.lower())
    ]
    if not matched:
        print("No CBBE/3BA XML files found in target directory.")
        return

    for dst in matched:
        backup = dst.with_suffix(".xml.bak")
        if args.dry_run:
            print(f"[DRY RUN] Would backup {dst.name} -> {backup.name} and copy {src.name}")
        else:
            if not backup.exists():
                shutil.copy2(dst, backup)
            shutil.copy2(src, dst)
            print(f"Updated {dst.name} (backup saved to {backup.name})")


if __name__ == "__main__":
    main()
