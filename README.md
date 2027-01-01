# Soften the Body (v1.1.0)

Full-body soft physics mod for **Skyrim Special Edition / Anniversary Edition (1.5.97, 1.6.1170, 1.7.99 & 1.7.104+)** built for **CBBE 3BA (3BBB)**, supporting **both CBPC and Faster HDT-SMP (FSMP)**, and tuned for smooth **OStim Standalone** compatibility.

---

## Features

- **Full-Body Softness:** Tunes CBBE 3BA's 3-bone layered breasts (`L/R Breast` + `Breast01/02/03`), glutes (`L/R Butt`), abdomen (`Belly`), upper thighs (`FrontThigh` / `RearThigh`), and calves (`RearCalf`).
- **Dual-Engine Support:** Works with **CBPC**, **Faster HDT-SMP (FSMP)**, or **Hybrid mode** (using CBBE 3BA's in-game CBPC/SMP hotkey toggle).
- **3 Built-in Softness Tiers (via FOMOD Installer):**
  - `01 - Gentle Soft` — Subtle, natural softness with quick settling.
  - `02 - Plush Soft (Recommended)` — Supple, soft full-body feel with clean settling.
  - `03 - Ultra Soft` — Maximum squish and flow while staying safely bounded against mesh clipping.
- **OStim Standalone Ready:**
  - Upgraded **female & male hand/palm/finger, forearm, torso, thigh, and pelvic collision spheres** so touches and partner contact indent soft tissue smoothly (default CBPC leaves male palms/fingers very sparse).
  - Smoothed `BellyBulgeSpeed` and `collisionElastic` to prevent rapid vibration/stutter during scenes.
  - Preserves CBBE 3BA's Slot-60 switcher so OStim Standalone scenes don't lose physics or conflict on armor slots.
- **Beginner-Friendly Python Tuner (`tools/build_mod.py`):** Change 4 simple 1–10 sliders (`--softness`, `--bounce`, `--damping`, `--gravity`) and rebuild the ready-to-install `.zip` automatically.

---

## Requirements (Skyrim SE/AE 1.6.1170 / 1.7.104+)

Install these in **Mod Organizer 2** or **Vortex** in this order (later mods overwrite earlier ones):

1. **SKSE64** (matching your Skyrim version — e.g. SKSE64 2.3.1 for 1.7.104) & **Address Library for SKSE Plugins (AE)** *(All in One v13+ on Skyrim 1.7.104)*
2. **XP32 Maximum Skeleton Special Extended (XPMSSE)** *(do not let other mods overwrite its skeleton)*
3. **BodySlide and Outfit Studio**
4. **CBBE**
5. **CBPC - Physics with Collisions** *(v1.5+ / 1.6+)*
6. **FSMP - Faster HDT-SMP**
7. **CBBE 3BA (3BBB)**
   - In **BodySlide**, select **CBBE 3BBB Body Amazing**, check **Build Morphs**, and click **Build** (plus **Batch Build** for outfits).
8. **OStim Standalone** *(+ Pandora/Nemesis behavior output + TNG or SOS for male actors)*
9. **Soften the Body** *(load LAST among physics configs so it wins file conflicts over CBPC and CBBE 3BA)*

---

## Installation (Vortex / MO2) — True All-in-One File

1. **Download the latest `SoftenTheBody_v1.1.0.zip`:**
   - Open the **Releases** page on GitHub and click **`SoftenTheBody_v1.1.0.zip`** (do **not** unzip it—drop it straight into Vortex or Mod Organizer 2!).
   - It is a complete All-in-One package: CBPC + Faster HDT-SMP presets, OStim collisions, FOMOD installer, ESL-flagged `SoftenTheBody.esp`, compiled `.pex` scripts, MCM Helper config, and compiled Windows `SoftenTheBody.dll`.
2. Open **Vortex** or **Mod Organizer 2** and drop **`SoftenTheBody_v1.1.0.zip`** in like any Nexus mod.
3. Walk through the **3-step FOMOD Installer Wizard**:
   - **Step 1:** Choose your CBPC Softness Tier (start with **02 - Plush Soft**) and keep **OStim Standalone Soft Collision Pack** checked.
   - **Step 2:** Choose the matching Faster HDT-SMP XML tier (**02 - Plush Soft**). Leave **Optional Pure-FSMP Auto-Binding (`defaultBBPs.xml`)** **UNCHECKED** if you use CBBE 3BA's built-in CBPC/SMP hotkey toggle.
   - **Step 3:** Keep **Install In-Game MCM Menu (ESP + Scripts + SKSE DLL)** checked.
4. Click **Deploy Mods** (Vortex) / enable the mod & **`SoftenTheBody.esp`** plugin, and set **Soften the Body** to **Load After** **CBPC**, **Faster HDT-SMP**, and **CBBE 3BA** so it overrides their default physics `.txt` / `.xml` files.

---

## Recommended Faster HDT-SMP Settings for OStim Standalone

Open your Faster HDT-SMP `Data\SKSE\Plugins\hdtSkinnedMeshConfigs\configs.xml` and make sure:
- `maximumActiveSkeletons` is at least **`10`** (so both actors in an OStim scene stay simulated under SMP)
- `autoAdjustMaxSkeletons` is **`false`** (prevents FSMP from turning off your partner's physics during scenes)
- `numIterations` is **`10`** to **`16`**

> **Note on CBBE 3BA XML Filenames:** If you switch to SMP mode in-game and don't feel a change, check what `.xml` file lives inside your `CBBE 3BA\SKSE\Plugins\hdtSkinnedMeshConfigs\` folder. You can run `python3 tools/sync_3ba_xml.py --preset plush --target-dir "<that folder>"` to automatically match your exact 3BA version's XML filename (with automatic `.bak` backups).

---

## Live-Tuning in Skyrim (Without Restarting the Game!)

- **In-game MCM Menu (easiest!):** Press **`Esc` → System → Mod Configuration → Soften the Body** (requires **SkyUI** + **MCM Helper**). Adjust presets, sliders, body-region multipliers, or OStim settings and click **Apply Physics Now** (or close the menu) to regenerate and reload CBPC + FSMP live!
- **Console commands (manual):**
  - CBPC reload: open console (`~`) and type `cbpc reload`
  - Faster HDT-SMP reset: open console (`~`) and type `smp reset`

### What Each Parameter Means (Quick Cheat Sheet)

| Setting (CBPC / FSMP) | Lower Number Means... | Higher Number Means... |
| :--- | :--- | :--- |
| `stiffness` / `linearStiffness` | **Softer**, more pliable give | Firmer, snaps back faster |
| `stiffness2` | Deeper stretch at extreme bounce | Stronger safety brake near max travel |
| `damping` / `linearDamping` | Longer wobble after moving | Settles smoothly & quickly |
| `X/Y/Zmaxoffset` / `linearLowerLimit` | Smaller movement range | Bigger, deeper travel |
| `gravityBias` / `gravity-factor` | Lighter, perkier hold | Heavier, more natural drape |
| `timeStep` (CBPC) | Slower, plush/heavy motion (`0.75`) | Snappier, faster motion (`0.90`) |

---

## Customizing & Rebuilding From Source (Optional)

Want to bake your own custom preset into the FOMOD installer? Run:

```bash
python3 tools/build_mod.py --custom --softness 8 --bounce 6 --damping 5 --gravity 6
```

All MCM binaries (`SoftenTheBody.esp`, `SoftenTheBody_MCM.pex`, `SoftenTheBodyNative.pex`, and `SoftenTheBody.dll`) are automatically built and bundled into `SoftenTheBody_v<VERSION>.zip` (matching the `VERSION` file) by the GitHub Actions workflow (`.github/workflows/build-skse-dll.yml`) whenever changes are pushed to `main`.
