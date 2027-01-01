# Soften the Body (v1.0.0)

Full-body soft physics mod for **Skyrim Special Edition / Anniversary Edition (1.6.1170+)** built for **CBBE 3BA (3BBB)**, supporting **both CBPC and Faster HDT-SMP (FSMP)**, and tuned for smooth **OStim Standalone** compatibility.

---

## Features

- **Full-Body Softness:** Tunes CBBE 3BA's 3-bone layered breasts (`L/R Breast` + `Breast01/02/03`), glutes (`L/R Butt`), abdomen (`Belly`), upper thighs (`FrontThigh` / `RearThigh`), and calves (`RearCalf`).
- **Dual-Engine Support:** Works with **CBPC**, **Faster HDT-SMP (FSMP)**, or **Hybrid mode** (using CBBE 3BA's in-game CBPC/SMP hotkey toggle).
- **3 Built-in Softness Tiers (via FOMOD Installer):**
  - `01 - Gentle Soft` — Subtle, natural softness with quick settling.
  - `02 - Plush Soft (Recommended)` — Supple, soft full-body feel with zero jitter.
  - `03 - Ultra Soft` — Maximum squish and flow while staying safely bounded against mesh clipping.
- **OStim Standalone Ready:**
  - Upgraded **female & male hand/palm/finger, forearm, torso, thigh, and pelvic collision spheres** so touches and partner contact indent soft tissue smoothly (default CBPC leaves male palms/fingers very sparse).
  - Smoothed `BellyBulgeSpeed` and `collisionElastic` to prevent rapid vibration/stutter during scenes.
  - Preserves CBBE 3BA's Slot-60 switcher so OStim Standalone scenes don't lose physics or conflict on armor slots.
- **Beginner-Friendly Python Tuner (`tools/build_mod.py`):** Change 4 simple 1–10 sliders (`--softness`, `--bounce`, `--damping`, `--gravity`) and rebuild the ready-to-install `.zip` automatically.

---

## Requirements (Skyrim SE/AE 1.6.1170+)

Install these in **Mod Organizer 2** or **Vortex** in this order (later mods overwrite earlier ones):

1. **SKSE64 (AE 1.6.1170)** & **Address Library for SKSE Plugins (AE)**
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

## Installation (MO2 / Vortex) — All-in-One File

1. **Download the All-in-One mod file:**
   - Open the **Actions** tab on GitHub → click the latest green **Build Soften the Body (All-in-One Mod + SKSE DLL)** run → scroll to **Artifacts** → download **`SoftenTheBody-All-In-One`**.
   - Extract that GitHub download once to get **`SoftenTheBody_v1.0.0.zip`** (this is your All-in-One mod file—it already includes all physics presets, OStim collisions, FOMOD installer, MCM configs, and the compiled `SoftenTheBody.dll`).
2. Open **Mod Organizer 2** or **Vortex** and install **`SoftenTheBody_v1.0.0.zip`** (the All-in-One file) like any Nexus mod.
3. Walk through the **FOMOD Installer Wizard**:
   - **Step 1:** Choose your CBPC Softness Tier (start with **02 - Plush Soft**) and keep **OStim Standalone Soft Collision Pack** checked.
   - **Step 2:** Choose the matching Faster HDT-SMP XML tier (**02 - Plush Soft**). Leave **Optional Pure-FSMP Auto-Binding (`defaultBBPs.xml`)** **UNCHECKED** if you use CBBE 3BA's built-in CBPC/SMP hotkey toggle.
   - **Step 3:** Keep **MCM Helper Menu + Compiled SKSE Plugin (`SoftenTheBody.dll`)** checked if you want the in-game settings menu.
4. Place **Soften the Body** *below* **CBPC** and **CBBE 3BA** in your mod list so it overrides their default physics `.txt` / `.xml` files.

---

## Recommended Faster HDT-SMP Settings for OStim Standalone

Open your Faster HDT-SMP `Data\SKSE\Plugins\hdtSkinnedMeshConfigs\configs.xml` and make sure:
- `maximumActiveSkeletons` is at least **`10`** (so both actors in an OStim scene stay simulated under SMP)
- `autoAdjustMaxSkeletons` is **`false`** (prevents FSMP from turning off your partner's physics during scenes)
- `numIterations` is **`10`** to **`16`**

> **Note on CBBE 3BA XML Filenames:** If you switch to SMP mode in-game and don't feel a change, check what `.xml` file lives inside your `CBBE 3BA\SKSE\Plugins\hdtSkinnedMeshConfigs\` folder. You can run `python3 tools/sync_3ba_xml.py --preset plush --target-dir "<that folder>"` to automatically match your exact 3BA version's XML filename (with automatic `.bak` backups).

---

## Live-Tuning in Skyrim (Without Restarting the Game!)

- **CBPC changes:** Edit any `CBPConfig_*.txt` file, save, open Skyrim's console (`~`), and type:
  ```text
  cbp reload
  ```
- **Faster HDT-SMP changes:** Edit the `.xml` file, save, open Skyrim's console (`~`), and type:
  ```text
  smp reset
  ```

### What Each Parameter Means (Quick Cheat Sheet)

| Setting (CBPC / FSMP) | Lower Number Means... | Higher Number Means... |
| :--- | :--- | :--- |
| `stiffness` / `linearStiffness` | **Softer**, more pliable give | Firmer, snaps back faster |
| `stiffness2` | Deeper stretch at extreme bounce | Stronger safety brake near max travel |
| `damping` / `linearDamping` | Longer wobble after moving | Settles smoothly & quickly |
| `maxoffsetX/Y/Z` / `linearLowerLimit` | Smaller movement range | Bigger, deeper travel |
| `gravityBias` / `gravity-factor` | Lighter, perkier hold | Heavier, more natural drape |
| `timeStep` (CBPC) | Slower, plush/heavy motion (`0.75`) | Snappier, faster motion (`0.95`) |

---

## Customizing With Python (`tools/build_mod.py`)

Want to experiment with your own custom softness preset? Run:

```bash
python3 tools/build_mod.py --custom --softness 8 --bounce 6 --damping 5 --gravity 6
```

This regenerates all CBPC configs, Faster HDT-SMP XMLs, FOMOD wizard options, validates every file, and rebuilds `dist/SoftenTheBody_v1.0.0.zip`.

---

## Setting Up the In-Game MCM Menu (`Esc -> System -> Mod Configuration -> Soften the Body`)

The All-in-One file (`SoftenTheBody-All-In-One` → `SoftenTheBody_v1.0.0.zip`) **already includes** the MCM layout (`config.json`, `settings.ini`), Papyrus script sources, and the **pre-compiled Windows `SoftenTheBody.dll`** (`CommonLibSSE-NG` for Skyrim SE/AE).

All physics presets and OStim collisions work immediately after installing the All-in-One `.zip`. To also activate the live in-game MCM sliders (requires **SkyUI** + **MCM Helper**), finish these 2 quick one-time steps using Skyrim's Windows tools:

1. **Create `SoftenTheBody.esp` (1 click in SSEEdit):**
   - Copy `tools/CreateSoftenTheBodyESP.pas` into `SSEEdit\Edit Scripts\`.
   - Open **SSEEdit** (select only `Skyrim.esm`), right-click `Skyrim.esm` → **Apply Script...** → run `CreateSoftenTheBodyESP`, then close and save `SoftenTheBody.esp` (ESL-flagged, takes 0 plugin slots!), and enable it in MO2/Vortex.
2. **Compile the 2 Papyrus scripts (`.psc` → `.pex`):**
   - In your installed mod's `Scripts\Source\` folder (`SoftenTheBodyNative.psc` and `SoftenTheBody_MCM.psc`), compile both in **Creation Kit** (*Gameplay → Compile Papyrus Scripts*) or **Pyro** (with SKSE, SkyUI SDK, and MCM Helper's `MCM_ConfigBase.psc` installed) to produce `SoftenTheBodyNative.pex` and `SoftenTheBody_MCM.pex` in `Scripts\`.

Once `SoftenTheBody.esp` and the two `.pex` scripts are in place alongside the bundled `SKSE\Plugins\SoftenTheBody.dll`, **Soften the Body** appears in **Mod Configuration** with live preset switching, global softness/bounce/damping/gravity sliders, per-region multipliers, and OStim collision controls!
