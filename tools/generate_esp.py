#!/usr/bin/env python3
"""
Generate and verify the ESL-flagged Skyrim SE/AE plugin SoftenTheBody.esp.

Creates a minimal, xEdit/Creation-Kit-compliant Form Version 44 light plugin:
  - TES4 header: ESL flag (0x00000200), HEDR v1.70 (compatible with all SE/AE
    versions 1.5.97 through 1.6.1170+ without BEES), master Skyrim.esm
  - GRUP (QUST):
      - QUST SoftenTheBody_MCMQuest (FormID 0x01000800 -> local 0x800):
          * DNAM flags: kEnabled (0x0001) | kStartsEnabled (0x0010) | kRunOnce (0x0100)
          * Priority: 50
          * Quest script (VMAD v5/fmt2): SoftenTheBody_MCM
          * ReferenceAlias #0 "Player" forced to PlayerRef (0x00000014 in Skyrim.esm)
            with script SKI_PlayerLoadGameAlias so SkyUI/MCM Helper re-registers
            reliably on every saved game reload.
"""

from __future__ import annotations

import argparse
import struct
from pathlib import Path

TES4_FLAG_ESL = 0x00000200
SSE_FORM_VERSION = 44
HEDR_VERSION = 1.70

# Master index 0 = Skyrim.esm; new records defined by this plugin use index 1.
QUEST_FORM_ID = 0x01000800
NEXT_OBJECT_ID = 0x00000801
PLAYER_REF_FORM_ID = 0x00000014

# RE::QuestFlag: kEnabled (1<<0) | kStartsEnabled (1<<4) | kRunOnce (1<<8)
QUEST_FLAGS_MCM = 0x0111
QUEST_PRIORITY = 50


def pack_subrecord(sig: bytes, payload: bytes) -> bytes:
    assert len(sig) == 4
    assert len(payload) <= 0xFFFF
    return sig + struct.pack("<H", len(payload)) + payload


def pack_zstring(text: str) -> bytes:
    return text.encode("utf-8") + b"\x00"


def pack_wstring(text: str) -> bytes:
    raw = text.encode("utf-8")
    return struct.pack("<H", len(raw)) + raw


def pack_record(
    sig: bytes,
    subrecords: bytes,
    *,
    flags: int = 0,
    form_id: int = 0,
    form_version: int = SSE_FORM_VERSION,
) -> bytes:
    assert len(sig) == 4
    header = struct.pack(
        "<4sIIIIHH",
        sig,
        len(subrecords),
        flags,
        form_id,
        0,  # timestamp / version control info
        form_version,
        0,  # unknown
    )
    return header + subrecords


def pack_grup(label: bytes, records_bytes: bytes, group_type: int = 0) -> bytes:
    assert len(label) == 4
    total_size = 24 + len(records_bytes)
    header = struct.pack(
        "<4sI4sIII",
        b"GRUP",
        total_size,
        label,
        group_type,
        0,  # stamp / vc
        0,  # unknown
    )
    return header + records_bytes


def build_quest_vmad(
    quest_script: str,
    quest_form_id: int,
    alias_id: int,
    alias_script: str,
) -> bytes:
    """Build a Skyrim SE QUST VMAD (version 5, objectFormat 2) payload."""
    parts: list[bytes] = []

    # Main VMAD header: version=5, objectFormat=2, scriptCount=1
    parts.append(struct.pack("<HHH", 5, 2, 1))
    # Quest script entry: name (wstring), status=0 (local), propertyCount=0
    parts.append(pack_wstring(quest_script))
    parts.append(struct.pack("<BH", 0, 0))

    # Quest fragment section: unknown=2, fragmentCount=0, fileName=""
    parts.append(struct.pack("<BH", 2, 0))
    parts.append(pack_wstring(""))

    # Quest alias scripts section: aliasCount=1
    parts.append(struct.pack("<H", 1))
    # objectFormat 2 alias handle: uint16 pad(0), uint16 aliasID, uint32 questFormID
    parts.append(struct.pack("<HHI", 0, alias_id, quest_form_id))
    # Alias VMAD header: version=5, objectFormat=2, scriptCount=1
    parts.append(struct.pack("<HHH", 5, 2, 1))
    parts.append(pack_wstring(alias_script))
    parts.append(struct.pack("<BH", 0, 0))

    return b"".join(parts)


def build_soften_the_body_esp_bytes() -> bytes:
    # 1. QUST record: SoftenTheBody_MCMQuest (FormID 0x01000800)
    qust_subs = b"".join(
        [
            pack_subrecord(b"EDID", pack_zstring("SoftenTheBody_MCMQuest")),
            pack_subrecord(
                b"VMAD",
                build_quest_vmad(
                    quest_script="SoftenTheBody_MCM",
                    quest_form_id=QUEST_FORM_ID,
                    alias_id=0,
                    alias_script="SKI_PlayerLoadGameAlias",
                ),
            ),
            # DNAM (12 bytes): flags, priority, pad, unknown, questType (0=None)
            pack_subrecord(
                b"DNAM",
                struct.pack("<HBBII", QUEST_FLAGS_MCM, QUEST_PRIORITY, 0, 0, 0),
            ),
            pack_subrecord(b"NEXT", b""),
            # ReferenceAlias #0: "Player" forced to PlayerRef (0x00000014 in Skyrim.esm)
            pack_subrecord(b"ANAM", struct.pack("<I", 1)),
            pack_subrecord(b"ALST", struct.pack("<I", 0)),
            pack_subrecord(b"ALID", pack_zstring("Player")),
            pack_subrecord(b"FNAM", struct.pack("<I", 0)),
            pack_subrecord(b"ALFR", struct.pack("<I", PLAYER_REF_FORM_ID)),
            pack_subrecord(b"VTCK", struct.pack("<I", 0)),
            pack_subrecord(b"ALED", b""),
        ]
    )
    qust_record = pack_record(
        b"QUST",
        qust_subs,
        flags=0,
        form_id=QUEST_FORM_ID,
        form_version=SSE_FORM_VERSION,
    )
    qust_grup = pack_grup(b"QUST", qust_record, group_type=0)

    # 2. TES4 plugin header record (ESL-flagged, master = Skyrim.esm)
    # HEDR numRecords = 2 (1 GRUP + 1 QUST)
    tes4_subs = b"".join(
        [
            pack_subrecord(b"HEDR", struct.pack("<fII", HEDR_VERSION, 2, NEXT_OBJECT_ID)),
            pack_subrecord(b"CNAM", pack_zstring("SoftenTheBody")),
            pack_subrecord(b"SNAM", pack_zstring("Soften the Body MCM Helper Quest (ESL)")),
            pack_subrecord(b"MAST", pack_zstring("Skyrim.esm")),
            pack_subrecord(b"DATA", struct.pack("<Q", 0)),
            pack_subrecord(b"INTV", struct.pack("<I", 1)),
        ]
    )
    tes4_record = pack_record(
        b"TES4",
        tes4_subs,
        flags=TES4_FLAG_ESL,
        form_id=0,
        form_version=SSE_FORM_VERSION,
    )

    return tes4_record + qust_grup


def verify_esp_bytes(data: bytes) -> dict[str, object]:
    """Independently parse and validate the generated Skyrim SE/AE ESP binary."""
    if len(data) < 48:
        raise ValueError("ESP file too small")

    def parse_subs(buf: bytes) -> list[tuple[bytes, bytes]]:
        out: list[tuple[bytes, bytes]] = []
        p = 0
        while p < len(buf):
            sig = buf[p : p + 4]
            sz = struct.unpack_from("<H", buf, p + 4)[0]
            p += 6
            payload = buf[p : p + sz]
            if len(payload) != sz:
                raise ValueError(f"Truncated subrecord {sig!r}")
            p += sz
            out.append((sig, payload))
        if p != len(buf):
            raise ValueError("Subrecord length mismatch")
        return out

    # Parse TES4
    sig, dsz, flags, fid, _, fver, _ = struct.unpack_from("<4sIIIIHH", data, 0)
    if sig != b"TES4":
        raise ValueError(f"Expected TES4, got {sig!r}")
    if not (flags & TES4_FLAG_ESL):
        raise ValueError("TES4 missing ESL flag")
    if fver != SSE_FORM_VERSION:
        raise ValueError(f"Unexpected TES4 FormVersion {fver}")
    tes4_subs = dict(parse_subs(data[24 : 24 + dsz]))
    hedr_ver, num_recs, next_oid = struct.unpack("<fII", tes4_subs[b"HEDR"])
    if abs(hedr_ver - HEDR_VERSION) > 1e-4 or num_recs != 2 or next_oid != NEXT_OBJECT_ID:
        raise ValueError(f"Invalid HEDR: ver={hedr_ver}, num_recs={num_recs}, next={next_oid:#x}")
    if tes4_subs[b"MAST"] != b"Skyrim.esm\x00":
        raise ValueError(f"Unexpected MAST: {tes4_subs[b'MAST']!r}")

    # Parse GRUP
    pos = 24 + dsz
    gsig, gsize, glabel, gtype, _, _ = struct.unpack_from("<4sI4sIII", data, pos)
    if gsig != b"GRUP" or glabel != b"QUST" or gtype != 0:
        raise ValueError(f"Invalid GRUP header: {gsig!r} {glabel!r} type={gtype}")
    if pos + gsize != len(data):
        raise ValueError(f"GRUP size mismatch: {pos + gsize} != {len(data)}")

    # Parse QUST
    qpos = pos + 24
    qsig, qdsz, _, qfid, _, qfver, _ = struct.unpack_from("<4sIIIIHH", data, qpos)
    if qsig != b"QUST" or qfid != QUEST_FORM_ID or qfver != SSE_FORM_VERSION:
        raise ValueError(f"Invalid QUST header: {qsig!r} {qfid:#x} v{qfver}")
    if qpos + 24 + qdsz != len(data):
        raise ValueError("QUST trailing bytes mismatch")

    qsubs = dict(parse_subs(data[qpos + 24 : qpos + 24 + qdsz]))
    edid = qsubs[b"EDID"].rstrip(b"\x00").decode("utf-8")
    if edid != "SoftenTheBody_MCMQuest":
        raise ValueError(f"Unexpected EDID {edid!r}")
    dnam_flags, dnam_prio, _, _, _ = struct.unpack("<HBBII", qsubs[b"DNAM"])
    if dnam_flags != QUEST_FLAGS_MCM or dnam_prio != QUEST_PRIORITY:
        raise ValueError(f"Unexpected DNAM flags={dnam_flags:#x} prio={dnam_prio}")
    alfr = struct.unpack("<I", qsubs[b"ALFR"])[0]
    if alfr != PLAYER_REF_FORM_ID:
        raise ValueError(f"Unexpected ALFR {alfr:#x}")

    # Parse VMAD
    vmad = qsubs[b"VMAD"]
    p = 0
    ver, objfmt, scount = struct.unpack_from("<HHH", vmad, p)
    p += 6
    if (ver, objfmt, scount) != (5, 2, 1):
        raise ValueError(f"Unexpected VMAD header {(ver, objfmt, scount)}")
    slen = struct.unpack_from("<H", vmad, p)[0]
    p += 2
    qscript = vmad[p : p + slen].decode("utf-8")
    p += slen
    status, pcount = struct.unpack_from("<BH", vmad, p)
    p += 3
    if (qscript, status, pcount) != ("SoftenTheBody_MCM", 0, 0):
        raise ValueError(f"Unexpected quest script {(qscript, status, pcount)}")
    unk, fcount, flen = struct.unpack_from("<BHH", vmad, p)
    p += 5 + flen
    acount = struct.unpack_from("<H", vmad, p)[0]
    p += 2
    if (unk, fcount, flen, acount) != (2, 0, 0, 1):
        raise ValueError(f"Unexpected quest frag/alias header {(unk, fcount, flen, acount)}")
    apad, aid, afid = struct.unpack_from("<HHI", vmad, p)
    p += 8
    if (apad, aid, afid) != (0, 0, QUEST_FORM_ID):
        raise ValueError(f"Unexpected alias handle {(apad, aid, afid)}")
    aver, aobjfmt, ascount = struct.unpack_from("<HHH", vmad, p)
    p += 6
    aslen = struct.unpack_from("<H", vmad, p)[0]
    p += 2
    ascript = vmad[p : p + aslen].decode("utf-8")
    p += aslen
    astatus, apcount = struct.unpack_from("<BH", vmad, p)
    p += 3
    if (aver, aobjfmt, ascount, ascript, astatus, apcount) != (
        5,
        2,
        1,
        "SKI_PlayerLoadGameAlias",
        0,
        0,
    ):
        raise ValueError(f"Unexpected alias script {(aver, aobjfmt, ascount, ascript, astatus, apcount)}")
    if p != len(vmad):
        raise ValueError(f"VMAD trailing bytes: {len(vmad) - p}")

    return {
        "size": len(data),
        "esl": True,
        "form_version": fver,
        "quest_form_id": f"0x{qfid:08X}",
        "quest_edid": edid,
        "quest_script": qscript,
        "alias_script": ascript,
    }


def write_esp(output_path: Path) -> dict[str, object]:
    data = build_soften_the_body_esp_bytes()
    info = verify_esp_bytes(data)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(data)
    return info


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate ESL-flagged SoftenTheBody.esp")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "mcm" / "SoftenTheBody.esp",
        help="Output path for SoftenTheBody.esp",
    )
    args = parser.parse_args()
    info = write_esp(args.output)
    print(f"Generated & verified {args.output} ({info['size']} bytes): {info}")


if __name__ == "__main__":
    main()
