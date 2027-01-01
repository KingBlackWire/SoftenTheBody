#!/usr/bin/env python3
"""
Compile Soften the Body's Papyrus scripts (.psc -> .pex) for Skyrim SE/AE
using the open-source Skyrim Papyrus compiler (russo-2025/papyrus-compiler),
then verify the resulting .pex headers (magic 0xFA57C0DE, v3.2, gameId=1).
"""

from __future__ import annotations

import argparse
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "mcm" / "Scripts" / "Source"
DEFAULT_OUT_DIR = ROOT_DIR / "build_scripts"

MINIMAL_HEADERS: dict[str, str] = {
    "Form.psc": "Scriptname Form Hidden\n",
    "Quest.psc": "Scriptname Quest extends Form Hidden\n",
    "Debug.psc": (
        "Scriptname Debug Hidden\n"
        "Function Notification(string asNotificationText) global native\n"
    ),
    "SKI_QuestBase.psc": (
        "Scriptname SKI_QuestBase extends Quest Hidden\n"
        "Int Function GetVersion()\n"
        "    return 1\n"
        "EndFunction\n"
    ),
    "SKI_ConfigBase.psc": (
        "Scriptname SKI_ConfigBase extends SKI_QuestBase Hidden\n"
        "Event OnConfigInit()\n"
        "EndEvent\n"
        "Event OnConfigOpen()\n"
        "EndEvent\n"
        "Event OnConfigClose()\n"
        "EndEvent\n"
    ),
    "MCM_ConfigBase.psc": (
        "Scriptname MCM_ConfigBase extends SKI_ConfigBase\n"
        "Event OnSettingChange(string a_ID)\n"
        "EndEvent\n"
        "Event OnPageSelect(string a_page)\n"
        "EndEvent\n"
        "Event OnConfigInit()\n"
        "EndEvent\n"
        "Event OnConfigOpen()\n"
        "EndEvent\n"
        "Event OnConfigClose()\n"
        "EndEvent\n"
        "Function RefreshMenu() native\n"
        "int Function GetModSettingInt(string a_settingName) native\n"
        "bool Function GetModSettingBool(string a_settingName) native\n"
        "float Function GetModSettingFloat(string a_settingName) native\n"
        "string Function GetModSettingString(string a_settingName) native\n"
        "Function SetModSettingInt(string a_settingName, int a_value) native\n"
        "Function SetModSettingBool(string a_settingName, bool a_value) native\n"
        "Function SetModSettingFloat(string a_settingName, float a_value) native\n"
        "Function SetModSettingString(string a_settingName, string a_value) native\n"
    ),
}

EXPECTED_PEX = ("SoftenTheBodyNative.pex", "SoftenTheBody_MCM.pex")


def verify_pex_file(pex_path: Path) -> dict[str, object]:
    data = pex_path.read_bytes()
    if len(data) < 16:
        raise ValueError(f"{pex_path.name}: file too small ({len(data)} bytes)")
    magic, major, minor, game_id = struct.unpack_from(">IBBH", data, 0)
    if magic != 0xFA57C0DE:
        raise ValueError(f"{pex_path.name}: invalid PEX magic {magic:#010x}")
    if (major, minor) != (3, 2):
        raise ValueError(f"{pex_path.name}: unexpected PEX version {major}.{minor}")
    if game_id != 1:
        raise ValueError(f"{pex_path.name}: unexpected gameId {game_id} (expected 1 for Skyrim)")
    return {"file": pex_path.name, "size": len(data), "version": f"{major}.{minor}", "game_id": game_id}


def compile_all(compiler_bin: Path, output_dir: Path) -> list[dict[str, object]]:
    if not compiler_bin.is_file():
        raise FileNotFoundError(f"Papyrus compiler not found: {compiler_bin}")

    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="stb_papyrus_headers_") as tmp:
        headers_dir = Path(tmp)
        for name, content in MINIMAL_HEADERS.items():
            (headers_dir / name).write_text(content, encoding="utf-8")

        cmd = [
            str(compiler_bin),
            "compile",
            "-nocache",
            "-h",
            str(headers_dir),
            "-i",
            str(SRC_DIR),
            "-o",
            str(output_dir),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if result.stdout:
            print(result.stdout.strip())
        if result.stderr:
            print(result.stderr.strip())
        if result.returncode != 0:
            raise RuntimeError(f"Papyrus compilation failed with exit code {result.returncode}")

    verified: list[dict[str, object]] = []
    for pex_name in EXPECTED_PEX:
        pex_path = output_dir / pex_name
        if not pex_path.is_file():
            raise FileNotFoundError(f"Expected compiled script missing: {pex_path}")
        verified.append(verify_pex_file(pex_path))
    return verified


def main() -> None:
    parser = argparse.ArgumentParser(description="Compile Soften the Body Papyrus scripts (.psc -> .pex)")
    parser.add_argument("--compiler", type=Path, required=True, help="Path to papyrus compiler executable")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT_DIR, help="Output folder for .pex files")
    args = parser.parse_args()

    verified = compile_all(args.compiler, args.output)
    for info in verified:
        print(f"Verified {info['file']} ({info['size']} bytes, Skyrim SE PEX v{info['version']})")


if __name__ == "__main__":
    main()
