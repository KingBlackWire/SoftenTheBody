#include "PhysicsWriter.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <locale>
#include <sstream>
#include <vector>

namespace SoftenTheBody {

namespace {

float Clamp(float v, float lo, float hi) {
    return std::max(lo, std::min(hi, v));
}

std::string Fmt(float v, int digits = 3) {
    std::ostringstream oss;
    oss.imbue(std::locale::classic());
    oss << std::fixed << std::setprecision(digits) << v;
    return oss.str();
}

float SolveGravityCorrection(float k, float k2, float gb, float compensation = 0.95f) {
    if (gb <= 0.0f) {
        return 0.0f;
    }
    if (k2 <= 1e-6f) {
        return (gb / std::max(k, 1e-4f)) * compensation;
    }
    const float eqSag = (-k + std::sqrt(k * k + 4.0f * k2 * gb)) / (2.0f * k2);
    return eqSag * compensation;
}

struct Scales {
    float stiffness = 1.0f;
    float damping = 1.0f;
    float offset = 1.0f;
    float gravity = 1.0f;
    float ampW0 = 0.88f;
    float ampW100 = 1.12f;
    float timeStep = 0.82f;
};

Scales ComputeScales(const PhysicsParams& p) {
    const float s = Clamp(p.softness, 1.0f, 10.0f);
    const float b = Clamp(p.bounce, 1.0f, 10.0f);
    const float d = Clamp(p.damping, 1.0f, 10.0f);
    const float g = Clamp(p.gravity, 1.0f, 10.0f);

    Scales sc;
    sc.stiffness = Clamp(1.55f - 0.095f * s, 0.58f, 1.60f);
    sc.damping = Clamp(0.65f + 0.07f * d, 0.65f, 1.45f);
    sc.offset = Clamp(0.65f + 0.07f * b, 0.65f, 1.35f);
    sc.gravity = Clamp(0.45f + 0.11f * g, 0.45f, 1.55f);
    sc.ampW0 = Clamp(0.46f + 0.044f * b, 0.45f, 0.95f);
    sc.ampW100 = Clamp(0.60f + 0.052f * b, 0.58f, 1.15f);
    sc.timeStep = Clamp(0.82f - 0.016f * s, 0.64f, 0.82f);
    return sc;
}

bool WriteFileAtomic(const std::filesystem::path& path, const std::string& content, std::string& err) {
    try {
        std::filesystem::create_directories(path.parent_path());
        const auto tmp = path.string() + ".tmp";
        {
            std::ofstream ofs(tmp, std::ios::binary | std::ios::trunc);
            if (!ofs) {
                err = "Failed to open temp file: " + tmp;
                return false;
            }
            ofs.write(content.data(), static_cast<std::streamsize>(content.size()));
            if (!ofs) {
                err = "Failed to write temp file: " + tmp;
                return false;
            }
        }
        std::filesystem::rename(tmp, path);
        return true;
    } catch (const std::exception& e) {
        err = e.what();
        return false;
    }
}

struct CbpcBlockParams {
    // CBPC 1.5/1.6 format: two values per line are <100-weight> <0-weight>
    float k100, k0;
    float k2_100, k2_0;
    float d100, d0;
    float maxX100, maxX0;
    float minX100, minX0;
    float maxY100, maxY0;
    float minY100, minY0;
    float maxZ100, maxZ0;
    float minZ100, minZ0;
    float lx100, lx0;
    float ly100, ly0;
    float lz100, lz0;
    float rx100, rx0;
    float ry100, ry0;
    float rz100, rz0;
    float timeStep;
    float cogY100 = 0.0f, cogY0 = 0.0f;
    float colMul100 = 0.60f, colMul0 = 0.50f;
    float colPen100 = 0.38f, colPen0 = 0.32f;
    float colYScale = 1.0f;
    bool collisionElastic = false;
    bool hasGravity = false;
    float gb100 = 0.0f, gb0 = 0.0f;
    float gc100 = 0.0f, gc0 = 0.0f;
};

void AppendCbpcBlock(std::ostringstream& out, const std::string& grp, const CbpcBlockParams& b) {
    out << "# --- " << grp << " ---\r\n"
        << grp << ".stiffness " << Fmt(b.k100) << " " << Fmt(b.k0) << "\r\n"
        << grp << ".stiffness2 " << Fmt(b.k2_100) << " " << Fmt(b.k2_0) << "\r\n"
        << grp << ".damping " << Fmt(b.d100) << " " << Fmt(b.d0) << "\r\n"
        << grp << ".Xmaxoffset " << Fmt(b.maxX100, 2) << " " << Fmt(b.maxX0, 2) << "\r\n"
        << grp << ".Xminoffset " << Fmt(b.minX100, 2) << " " << Fmt(b.minX0, 2) << "\r\n"
        << grp << ".Ymaxoffset " << Fmt(b.maxY100, 2) << " " << Fmt(b.maxY0, 2) << "\r\n"
        << grp << ".Yminoffset " << Fmt(b.minY100, 2) << " " << Fmt(b.minY0, 2) << "\r\n"
        << grp << ".Zmaxoffset " << Fmt(b.maxZ100, 2) << " " << Fmt(b.maxZ0, 2) << "\r\n"
        << grp << ".Zminoffset " << Fmt(b.minZ100, 2) << " " << Fmt(b.minZ0, 2) << "\r\n"
        << grp << ".timetick 4.00 4.00\r\n"
        << grp << ".timeStep " << Fmt(b.timeStep, 2) << " " << Fmt(b.timeStep, 2) << "\r\n"
        << grp << ".linearX " << Fmt(b.lx100, 2) << " " << Fmt(b.lx0, 2) << "\r\n"
        << grp << ".linearY " << Fmt(b.ly100, 2) << " " << Fmt(b.ly0, 2) << "\r\n"
        << grp << ".linearZ " << Fmt(b.lz100, 2) << " " << Fmt(b.lz0, 2) << "\r\n"
        << grp << ".rotationalX " << Fmt(b.rx100) << " " << Fmt(b.rx0) << "\r\n"
        << grp << ".rotationalY " << Fmt(b.ry100) << " " << Fmt(b.ry0) << "\r\n"
        << grp << ".rotationalZ " << Fmt(b.rz100) << " " << Fmt(b.rz0) << "\r\n"
        << grp << ".cogOffsetY " << Fmt(b.cogY100, 2) << " " << Fmt(b.cogY0, 2) << "\r\n"
        << grp << ".collisionXmaxoffset " << Fmt(b.maxX100, 2) << " " << Fmt(b.maxX0, 2) << "\r\n"
        << grp << ".collisionXminoffset " << Fmt(b.minX100, 2) << " " << Fmt(b.minX0, 2) << "\r\n"
        << grp << ".collisionYmaxoffset " << Fmt(b.maxY100 * b.colYScale, 2) << " " << Fmt(b.maxY0 * b.colYScale, 2) << "\r\n"
        << grp << ".collisionYminoffset " << Fmt(b.minY100 * 0.90f, 2) << " " << Fmt(b.minY0 * 0.90f, 2) << "\r\n"
        << grp << ".collisionZmaxoffset " << Fmt(b.maxZ100, 2) << " " << Fmt(b.maxZ0, 2) << "\r\n"
        << grp << ".collisionZminoffset " << Fmt(b.minZ100, 2) << " " << Fmt(b.minZ0, 2) << "\r\n"
        << grp << ".collisionMultipler " << Fmt(b.colMul100, 2) << " " << Fmt(b.colMul0, 2) << "\r\n"
        << grp << ".collisionPenetration " << Fmt(b.colPen100, 2) << " " << Fmt(b.colPen0, 2) << "\r\n"
        << grp << ".collisionElastic " << (b.collisionElastic ? "1 1" : "0 0") << "\r\n";
    if (b.hasGravity) {
        out << grp << ".gravityBias " << Fmt(b.gb100, 3) << " " << Fmt(b.gb0, 3) << "\r\n"
            << grp << ".gravityCorrection " << Fmt(b.gc100, 3) << " " << Fmt(b.gc0, 3) << "\r\n";
    }
    out << "\r\n";
}

struct BreastSpec {
    const char* left;
    const char* right;
    float k100, k0;
    float k2_100, k2_0;
    float d100, d0;
    float mx100, mx0;
    float my100, my0;
    float ny100, ny0;
    float mz100, mz0;
    float nz100, nz0;
    float lx100, lx0, ly100, ly0, lz100, lz0;
    float rx100, rx0, ry100, ry0, rz100, rz0;
    float cogY100, cogY0;
    float gb100, gb0;
};

const BreastSpec kBreastSpecs[4] = {
    // Supportive root bones (LBreast / RBreast) absorb landing impact cleanly
    {"LBreast", "RBreast",
     0.105f, 0.130f, 0.072f, 0.088f, 0.165f, 0.190f,
     1.05f, 0.70f, 0.90f, 0.62f, -0.70f, -0.48f, 1.10f, 0.75f, -1.05f, -0.70f,
     0.32f, 0.24f, 0.26f, 0.19f, 0.42f, 0.32f,
     0.016f, 0.011f, 0.009f, 0.006f, 0.012f, 0.008f,
     0.60f, 0.40f, 0.040f, 0.022f},
    // 3BA layered extra bones deliver soft, supple, natural weight without jelly-jiggle
    {"ExtraBreast1L", "ExtraBreast1R",
     0.078f, 0.098f, 0.056f, 0.070f, 0.135f, 0.158f,
     1.30f, 0.88f, 1.10f, 0.74f, -0.82f, -0.56f, 1.38f, 0.94f, -1.32f, -0.90f,
     0.46f, 0.34f, 0.38f, 0.28f, 0.58f, 0.44f,
     0.022f, 0.016f, 0.012f, 0.009f, 0.016f, 0.012f,
     0.75f, 0.50f, 0.036f, 0.020f},
    {"ExtraBreast2L", "ExtraBreast2R",
     0.066f, 0.084f, 0.050f, 0.062f, 0.122f, 0.145f,
     1.50f, 1.02f, 1.25f, 0.85f, -0.90f, -0.62f, 1.60f, 1.10f, -1.52f, -1.04f,
     0.54f, 0.40f, 0.44f, 0.33f, 0.66f, 0.50f,
     0.026f, 0.019f, 0.014f, 0.010f, 0.019f, 0.014f,
     0.85f, 0.55f, 0.055f, 0.032f},
    {"ExtraBreast3L", "ExtraBreast3R",
     0.058f, 0.074f, 0.045f, 0.056f, 0.112f, 0.132f,
     1.65f, 1.12f, 1.38f, 0.94f, -0.95f, -0.65f, 1.78f, 1.22f, -1.70f, -1.15f,
     0.60f, 0.45f, 0.48f, 0.36f, 0.72f, 0.56f,
     0.030f, 0.022f, 0.015f, 0.011f, 0.021f, 0.015f,
     0.95f, 0.60f, 0.070f, 0.040f},
};

std::string BuildCbpc3b(const Scales& sc, float regionMul) {
    const float kScale = sc.stiffness / Clamp(regionMul, 0.5f, 1.5f);
    const float oScale = sc.offset * Clamp(regionMul, 0.5f, 1.5f);

    std::ostringstream out;
    out << "# Soften the Body — Generated Live by MCM (CBPC 1.5/1.6 <100-wt> <0-wt>)\r\n"
        << "Tuning.rate 0\r\n\r\n";

    for (const auto& s : kBreastSpecs) {
        CbpcBlockParams bp{
            s.k100 * kScale, s.k0 * kScale,
            s.k2_100 * kScale, s.k2_0 * kScale,
            s.d100 * sc.damping, s.d0 * sc.damping,
            s.mx100 * oScale, s.mx0 * oScale,
            -s.mx100 * oScale, -s.mx0 * oScale,
            s.my100 * oScale, s.my0 * oScale,
            s.ny100 * oScale, s.ny0 * oScale,
            s.mz100 * oScale, s.mz0 * oScale,
            s.nz100 * oScale, s.nz0 * oScale,
            s.lx100, s.lx0, s.ly100, s.ly0, s.lz100, s.lz0,
            s.rx100, s.rx0, s.ry100, s.ry0, s.rz100, s.rz0,
            sc.timeStep, s.cogY100, s.cogY0,
            0.55f, 0.45f, 0.35f, 0.30f, 0.85f, false,
        };
        AppendCbpcBlock(out, s.left, bp);
        AppendCbpcBlock(out, s.right, bp);
    }
    return out.str();
}

std::string BuildCbpcGravity(const Scales& sc, float regionMul) {
    const float kScale = sc.stiffness / Clamp(regionMul, 0.5f, 1.5f);
    std::ostringstream out;
    out << "# Soften the Body — Balanced Anti-Sag Gravity (Generated Live by MCM)\r\n";
    for (const auto& s : kBreastSpecs) {
        const float gb100 = s.gb100 * sc.gravity;
        const float gb0 = s.gb0 * sc.gravity;
        const float gc100 = SolveGravityCorrection(s.k100 * kScale, s.k2_100 * kScale, gb100, 0.95f);
        const float gc0 = SolveGravityCorrection(s.k0 * kScale, s.k2_0 * kScale, gb0, 0.95f);
        for (const char* grp : {s.left, s.right}) {
            out << grp << ".gravityBias " << Fmt(gb100, 3) << " " << Fmt(gb0, 3) << "\r\n"
                << grp << ".gravityCorrection " << Fmt(gc100, 3) << " " << Fmt(gc0, 3) << "\r\n";
        }
    }
    return out.str();
}

std::string BuildCbpcButt(const Scales& sc, float regionMul) {
    const float kScale = sc.stiffness / Clamp(regionMul, 0.5f, 1.5f);
    const float oScale = sc.offset * Clamp(regionMul, 0.5f, 1.5f);
    const float k100 = 0.068f * kScale, k0 = 0.086f * kScale;
    const float k2_100 = 0.048f * kScale, k2_0 = 0.060f * kScale;
    const float gb100 = 0.045f * sc.gravity, gb0 = 0.022f * sc.gravity;
    std::ostringstream out;
    out << "# Soften the Body — Butt (Generated Live by MCM)\r\n\r\n";
    CbpcBlockParams bp{
        k100, k0, k2_100, k2_0,
        0.118f * sc.damping, 0.138f * sc.damping,
        1.9f * oScale, 1.2f * oScale, -1.9f * oScale, -1.2f * oScale,
        2.0f * oScale, 1.25f * oScale, -1.5f * oScale, -1.0f * oScale,
        2.0f * oScale, 1.3f * oScale, -1.9f * oScale, -1.25f * oScale,
        0.56f, 0.42f, 0.68f, 0.50f, 0.68f, 0.52f,
        0.022f, 0.015f, 0.015f, 0.010f, 0.016f, 0.011f,
        sc.timeStep, -0.8f, -0.5f,
        0.62f, 0.52f, 0.38f, 0.34f, 1.0f, false,
        true, gb100, gb0,
        SolveGravityCorrection(k100, k2_100, gb100, 0.95f),
        SolveGravityCorrection(k0, k2_0, gb0, 0.95f),
    };
    for (const char* grp : {"LButt", "RButt", "Butt"}) {
        AppendCbpcBlock(out, grp, bp);
    }
    return out.str();
}

std::string BuildCbpcBelly(const Scales& sc, float regionMul) {
    const float kScale = sc.stiffness / Clamp(regionMul, 0.5f, 1.5f);
    const float oScale = sc.offset * Clamp(regionMul, 0.5f, 1.5f);
    const float k100 = 0.076f * kScale, k0 = 0.096f * kScale;
    const float k2_100 = 0.052f * kScale, k2_0 = 0.064f * kScale;
    const float gb100 = 0.025f * sc.gravity, gb0 = 0.012f * sc.gravity;
    std::ostringstream out;
    out << "# Soften the Body — Belly (Generated Live by MCM)\r\n\r\n";
    CbpcBlockParams bp{
        k100, k0, k2_100, k2_0,
        0.128f * sc.damping, 0.148f * sc.damping,
        1.2f * oScale, 0.8f * oScale, -1.2f * oScale, -0.8f * oScale,
        1.7f * oScale, 1.1f * oScale, -1.0f * oScale, -0.7f * oScale,
        1.3f * oScale, 0.85f * oScale, -1.3f * oScale, -0.85f * oScale,
        0.32f, 0.22f, 0.52f, 0.36f, 0.44f, 0.30f,
        0.016f, 0.011f, 0.011f, 0.007f, 0.011f, 0.007f,
        sc.timeStep, 0.0f, 0.0f,
        0.58f, 0.48f, 0.38f, 0.34f, 1.0f, true,
        true, gb100, gb0,
        SolveGravityCorrection(k100, k2_100, gb100, 0.95f),
        SolveGravityCorrection(k0, k2_0, gb0, 0.95f),
    };
    AppendCbpcBlock(out, "Belly", bp);
    return out.str();
}

std::string BuildCbpcLeg(const Scales& sc, float regionMul) {
    const float kScale = sc.stiffness / Clamp(regionMul, 0.5f, 1.5f);
    const float oScale = sc.offset * Clamp(regionMul, 0.5f, 1.5f);
    std::ostringstream out;
    out << "# Soften the Body — Thighs & Calves (Generated Live by MCM)\r\n\r\n";
    CbpcBlockParams thigh{
        0.082f * kScale, 0.104f * kScale,
        0.054f * kScale, 0.068f * kScale,
        0.132f * sc.damping, 0.152f * sc.damping,
        1.4f * oScale, 0.9f * oScale, -1.4f * oScale, -0.9f * oScale,
        1.6f * oScale, 1.0f * oScale, -1.3f * oScale, -0.85f * oScale,
        1.4f * oScale, 0.9f * oScale, -1.4f * oScale, -0.9f * oScale,
        0.45f, 0.32f, 0.52f, 0.36f, 0.46f, 0.32f,
        0.015f, 0.010f, 0.012f, 0.008f, 0.012f, 0.008f,
        sc.timeStep, 0.0f, 0.0f, 0.52f, 0.42f,
    };
    for (const char* grp : {"LFrontThigh", "RFrontThigh", "LRearThigh", "RRearThigh"}) {
        AppendCbpcBlock(out, grp, thigh);
    }
    CbpcBlockParams calf{
        0.096f * kScale, 0.120f * kScale,
        0.060f * kScale, 0.074f * kScale,
        0.145f * sc.damping, 0.165f * sc.damping,
        0.9f * oScale, 0.6f * oScale, -0.9f * oScale, -0.6f * oScale,
        1.1f * oScale, 0.7f * oScale, -0.9f * oScale, -0.6f * oScale,
        0.9f * oScale, 0.6f * oScale, -0.9f * oScale, -0.6f * oScale,
        0.32f, 0.22f, 0.38f, 0.26f, 0.34f, 0.24f,
        0.010f, 0.006f, 0.008f, 0.005f, 0.008f, 0.005f,
        sc.timeStep, 0.0f, 0.0f, 0.48f, 0.38f,
    };
    for (const char* grp : {"LRearCalf", "RRearCalf"}) {
        AppendCbpcBlock(out, grp, calf);
    }
    return out.str();
}

std::string BuildBreastAmp(const Scales& sc, float breastMul) {
    std::ostringstream out;
    out << "# Soften the Body — Breast Amplitude (<100-wt> <0-wt>)\r\n";
    const float w100 = Clamp(sc.ampW100 * breastMul, 0.45f, 1.80f);
    const float w0 = Clamp(sc.ampW0 * breastMul, 0.35f, 1.60f);
    for (const char* grp : {
             "LBreast", "RBreast",
             "ExtraBreast1L", "ExtraBreast1R",
             "ExtraBreast2L", "ExtraBreast2R",
             "ExtraBreast3L", "ExtraBreast3R"}) {
        out << grp << ".amplitude " << Fmt(w100, 2) << " " << Fmt(w0, 2) << "\r\n";
    }
    return out.str();
}

std::string BuildButtAmp(const Scales& sc, float buttMul, float bellyMul, float legMul) {
    std::ostringstream out;
    out << "# Soften the Body — Butt/Belly/Leg Amplitude (<100-wt> <0-wt>)\r\n";
    auto line = [&](const char* grp, float mul) {
        out << grp << ".amplitude "
            << Fmt(Clamp(sc.ampW100 * mul, 0.45f, 1.80f), 2) << " "
            << Fmt(Clamp(sc.ampW0 * mul, 0.35f, 1.60f), 2) << "\r\n";
    };
    for (const char* g : {"LButt", "RButt", "Butt"}) line(g, buttMul);
    line("Belly", bellyMul);
    for (const char* g : {"LFrontThigh", "RFrontThigh", "LRearThigh", "RRearThigh", "LRearCalf", "RRearCalf"}) {
        line(g, legMul * 0.94f);
    }
    return out.str();
}

std::string BuildOStimCollisionFemale(float bellyBulgeSpeed) {
    const float speed = Clamp(bellyBulgeSpeed, 0.20f, 2.00f);
    std::ostringstream out;
    out << "# Soften the Body — OStim Female Collisions (CBPC 1.5/1.6 INI format)\r\n\r\n"
        << "[Options]\r\n"
        << "Conditions = IsFemale()\r\n"
        << "Priority = 50\r\n\r\n"
        << "[ExtraOptions]\r\n"
        << "BellyBulgeSpeed = " << Fmt(speed, 2) << "\r\n"
        << "BellyBulge = 1.6\r\n"
        << "BellyBulgeMax = 3.8\r\n"
        << "BellyBulgePosLowest = -4.5\r\n"
        << "BellyBulgeReturnTime = 1.2\r\n"
        << "VaginaOpeningMultiplier = 1.0\r\n"
        << "VaginaOpeningLimit = 4.2\r\n"
        << "AnusOpeningMultiplier = 0.85\r\n"
        << "AnusOpeningLimit = 3.0\r\n\r\n"
        << "[AffectedNodes]\r\n"
        << "NPC L Breast (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])\r\n"
        << "NPC R Breast (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])\r\n"
        << "NPC L Breast01 (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])\r\n"
        << "NPC R Breast01 (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])\r\n"
        << "NPC L Breast02 (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])\r\n"
        << "NPC R Breast02 (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])\r\n"
        << "NPC L Breast03 (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])\r\n"
        << "NPC R Breast03 (@NPC L Forearm [LLar], @NPC R Forearm [RLar], @NPC Head [Head])\r\n"
        << "NPC L Butt\r\nNPC R Butt\r\nNPC Belly\r\n"
        << "NPC L FrontThigh (@NPC L Forearm [LLar], @NPC R Forearm [RLar])\r\n"
        << "NPC R FrontThigh (@NPC L Forearm [LLar], @NPC R Forearm [RLar])\r\n"
        << "NPC L RearThigh\r\nNPC R RearThigh\r\n"
        << "NPC L Pussy02\r\nNPC R Pussy02\r\nNPC Clit\r\n\r\n"
        << "[ColliderNodes]\r\n"
        << "NPC L Hand [LHnd]\r\nNPC R Hand [RHnd]\r\n"
        << "NPC L Finger20 [LF20]\r\nNPC R Finger20 [RF20]\r\n"
        << "NPC L Finger21 [LF21]\r\nNPC R Finger21 [RF21]\r\n"
        << "NPC L Forearm [LLar]\r\nNPC R Forearm [RLar]\r\n"
        << "NPC L Thigh [LThg]\r\nNPC R Thigh [RThg]\r\n"
        << "NPC Head [Head]\r\n\r\n"
        << "[NPC L Breast]\r\n0.0,3.2,-1.0,2.4 | 0.0,4.5,-1.6,3.4\r\n\r\n"
        << "[NPC R Breast]\r\n0.0,3.2,-1.0,2.4 | 0.0,4.5,-1.6,3.4\r\n\r\n"
        << "[NPC L Breast01]\r\n0.0,2.2,0.4,1.8 | 0.0,3.0,0.5,2.5\r\n\r\n"
        << "[NPC R Breast01]\r\n0.0,2.2,0.4,1.8 | 0.0,3.0,0.5,2.5\r\n\r\n"
        << "[NPC L Breast02]\r\n0.0,2.8,-0.5,2.0 | 0.0,3.8,-0.8,2.8\r\n\r\n"
        << "[NPC R Breast02]\r\n0.0,2.8,-0.5,2.0 | 0.0,3.8,-0.8,2.8\r\n\r\n"
        << "[NPC L Breast03]\r\n0.0,3.2,-1.2,1.8 | 0.0,4.2,-1.6,2.6\r\n\r\n"
        << "[NPC R Breast03]\r\n0.0,3.2,-1.2,1.8 | 0.0,4.2,-1.6,2.6\r\n\r\n"
        << "[NPC L Butt]\r\n-1.2,-2.2,-1.0,4.0 | -1.6,-3.0,-1.2,5.6\r\n\r\n"
        << "[NPC R Butt]\r\n1.2,-2.2,-1.0,4.0 | 1.6,-3.0,-1.2,5.6\r\n\r\n"
        << "[NPC Belly]\r\n0.0,2.6,-0.5,3.4 | 0.0,3.8,-0.8,4.8\r\n\r\n"
        << "[NPC L FrontThigh]\r\n-0.6,2.0,-4.0,3.6 | -0.8,2.8,-4.2,4.8\r\n\r\n"
        << "[NPC R FrontThigh]\r\n0.6,2.0,-4.0,3.6 | 0.8,2.8,-4.2,4.8\r\n\r\n"
        << "[NPC L RearThigh]\r\n-0.6,-2.2,-4.5,3.8 | -0.8,-3.0,-4.6,5.0\r\n\r\n"
        << "[NPC R RearThigh]\r\n0.6,-2.2,-4.5,3.8 | 0.8,-3.0,-4.6,5.0\r\n\r\n"
        << "[NPC L Pussy02]\r\n0.0,0.4,-1.0,1.6 | 0.0,0.6,-1.1,2.0\r\n\r\n"
        << "[NPC R Pussy02]\r\n0.0,0.4,-1.0,1.6 | 0.0,0.6,-1.1,2.0\r\n\r\n"
        << "[NPC Clit]\r\n0.0,1.2,-0.4,1.1 | 0.0,1.4,-0.5,1.3\r\n\r\n"
        << "[NPC L Hand [LHnd]]\r\n0.0,3.4,0.0,2.0 | 0.0,3.6,0.0,2.3\r\n0.0,6.0,0.2,1.7 | 0.0,6.3,0.2,1.9\r\n\r\n"
        << "[NPC R Hand [RHnd]]\r\n0.0,3.4,0.0,2.0 | 0.0,3.6,0.0,2.3\r\n0.0,6.0,0.2,1.7 | 0.0,6.3,0.2,1.9\r\n\r\n"
        << "[NPC L Finger20 [LF20]]\r\n0.0,2.0,0.0,1.1 | 0.0,2.2,0.0,1.3\r\n\r\n"
        << "[NPC R Finger20 [RF20]]\r\n0.0,2.0,0.0,1.1 | 0.0,2.2,0.0,1.3\r\n\r\n"
        << "[NPC L Finger21 [LF21]]\r\n0.0,1.8,0.0,1.0 | 0.0,2.0,0.0,1.1\r\n\r\n"
        << "[NPC R Finger21 [RF21]]\r\n0.0,1.8,0.0,1.0 | 0.0,2.0,0.0,1.1\r\n\r\n"
        << "[NPC L Forearm [LLar]]\r\n0.0,5.0,0.0,2.2 | 0.0,5.2,0.0,2.6\r\n0.0,12.0,0.0,1.9 | 0.0,12.2,0.0,2.3\r\n\r\n"
        << "[NPC R Forearm [RLar]]\r\n0.0,5.0,0.0,2.2 | 0.0,5.2,0.0,2.6\r\n0.0,12.0,0.0,1.9 | 0.0,12.2,0.0,2.3\r\n\r\n"
        << "[NPC L Thigh [LThg]]\r\n0.0,0.5,-8.0,4.2 | 0.0,0.8,-8.0,5.4\r\n0.0,0.5,-18.0,3.6 | 0.0,0.8,-18.0,4.6\r\n\r\n"
        << "[NPC R Thigh [RThg]]\r\n0.0,0.5,-8.0,4.2 | 0.0,0.8,-8.0,5.4\r\n0.0,0.5,-18.0,3.6 | 0.0,0.8,-18.0,4.6\r\n\r\n"
        << "[NPC Head [Head]]\r\n0.0,5.5,-2.5,2.6 | 0.0,5.8,-2.5,2.9\r\n";
    return out.str();
}

void AppendSmpBone(
    std::ostringstream& out,
    const std::string& name,
    float mass, float inertia, float ld, float ad, float gf) {
    out << "  <bone name=\"" << name << "\">\r\n"
        << "    <mass>" << Fmt(mass) << "</mass>\r\n"
        << "    <inertia x=\"" << Fmt(inertia, 2) << "\" y=\"" << Fmt(inertia, 2) << "\" z=\"" << Fmt(inertia, 2) << "\"/>\r\n"
        << "    <centerOfMassTransform>\r\n"
        << "      <basis x=\"0\" y=\"0\" z=\"0\" w=\"1\"/>\r\n"
        << "      <origin x=\"0\" y=\"0\" z=\"0\"/>\r\n"
        << "    </centerOfMassTransform>\r\n"
        << "    <linearDamping>" << Fmt(ld) << "</linearDamping>\r\n"
        << "    <angularDamping>" << Fmt(ad) << "</angularDamping>\r\n"
        << "    <friction>0.35</friction>\r\n"
        << "    <rollingFriction>0.25</rollingFriction>\r\n"
        << "    <restitution>0.02</restitution>\r\n"
        << "    <gravity-factor>" << Fmt(gf, 2) << "</gravity-factor>\r\n"
        << "  </bone>\r\n";
}

void AppendSmpConstraint(
    std::ostringstream& out,
    const std::string& bodyA, const std::string& bodyB,
    float lxLo, float lyLo, float lzLo,
    float lxHi, float lyHi, float lzHi,
    float axLo, float ayLo, float azLo,
    float axHi, float ayHi, float azHi,
    float lsx, float lsy, float lsz,
    float asx, float asy, float asz,
    float ldx, float ldy, float ldz,
    float adx, float ady, float adz) {
    out << "  <generic-constraint bodyA=\"" << bodyA << "\" bodyB=\"" << bodyB << "\">\r\n"
        << "    <frameInLerp>\r\n"
        << "      <translationLerp>0</translationLerp>\r\n"
        << "      <rotationLerp>0</rotationLerp>\r\n"
        << "    </frameInLerp>\r\n"
        << "    <useLinearReferenceFrameA>false</useLinearReferenceFrameA>\r\n"
        << "    <linearLowerLimit x=\"" << Fmt(lxLo, 2) << "\" y=\"" << Fmt(lyLo, 2) << "\" z=\"" << Fmt(lzLo, 2) << "\"/>\r\n"
        << "    <linearUpperLimit x=\"" << Fmt(lxHi, 2) << "\" y=\"" << Fmt(lyHi, 2) << "\" z=\"" << Fmt(lzHi, 2) << "\"/>\r\n"
        << "    <angularLowerLimit x=\"" << Fmt(axLo) << "\" y=\"" << Fmt(ayLo) << "\" z=\"" << Fmt(azLo) << "\"/>\r\n"
        << "    <angularUpperLimit x=\"" << Fmt(axHi) << "\" y=\"" << Fmt(ayHi) << "\" z=\"" << Fmt(azHi) << "\"/>\r\n"
        << "    <linearStiffness x=\"" << Fmt(lsx, 2) << "\" y=\"" << Fmt(lsy, 2) << "\" z=\"" << Fmt(lsz, 2) << "\"/>\r\n"
        << "    <angularStiffness x=\"" << Fmt(asx, 2) << "\" y=\"" << Fmt(asy, 2) << "\" z=\"" << Fmt(asz, 2) << "\"/>\r\n"
        << "    <linearDamping x=\"" << Fmt(ldx, 2) << "\" y=\"" << Fmt(ldy, 2) << "\" z=\"" << Fmt(ldz, 2) << "\"/>\r\n"
        << "    <angularDamping x=\"" << Fmt(adx, 2) << "\" y=\"" << Fmt(ady, 2) << "\" z=\"" << Fmt(adz, 2) << "\"/>\r\n"
        << "    <linearEquilibrium x=\"0.00\" y=\"0.00\" z=\"0.00\"/>\r\n"
        << "    <angularEquilibrium x=\"0\" y=\"0\" z=\"0\"/>\r\n"
        << "    <linearBounce x=\"0.00\" y=\"0.00\" z=\"0.00\"/>\r\n"
        << "    <angularBounce x=\"0.00\" y=\"0.00\" z=\"0.00\"/>\r\n"
        << "  </generic-constraint>\r\n";
}

std::string BuildFsmpXml(const Scales& sc, const PhysicsParams& p) {
    const float bk = sc.stiffness / Clamp(p.breastScale, 0.5f, 1.5f);
    const float bl = sc.offset * Clamp(p.breastScale, 0.5f, 1.5f);
    const float gk = sc.stiffness / Clamp(p.buttScale, 0.5f, 1.5f);
    const float gl = sc.offset * Clamp(p.buttScale, 0.5f, 1.5f);
    const float ak = sc.stiffness / Clamp(p.bellyScale, 0.5f, 1.5f);
    const float al = sc.offset * Clamp(p.bellyScale, 0.5f, 1.5f);
    const float lk = sc.stiffness / Clamp(p.legScale, 0.5f, 1.5f);
    const float ll = sc.offset * Clamp(p.legScale, 0.5f, 1.5f);
    const float d = sc.damping;
    const float g = sc.gravity;

    std::ostringstream out;
    out << "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\r\n"
        << "<!-- Soften the Body — Generated Live by MCM -->\r\n"
        << "<system xmlns:xsi=\"http://www.w3.org/2001/XMLSchema-instance\" xsi:noNamespaceSchemaLocation=\"description.xsd\">\r\n\r\n"
        << "  <bone-default>\r\n"
        << "    <mass>0.0</mass>\r\n"
        << "    <inertia x=\"0\" y=\"0\" z=\"0\"/>\r\n"
        << "    <centerOfMassTransform><basis x=\"0\" y=\"0\" z=\"0\" w=\"1\"/><origin x=\"0\" y=\"0\" z=\"0\"/></centerOfMassTransform>\r\n"
        << "    <linearDamping>0.60</linearDamping>\r\n"
        << "    <angularDamping>0.65</angularDamping>\r\n"
        << "    <friction>0.35</friction>\r\n"
        << "    <rollingFriction>0.25</rollingFriction>\r\n"
        << "    <restitution>0.02</restitution>\r\n"
        << "    <margin-multiplier>0.5</margin-multiplier>\r\n"
        << "  </bone-default>\r\n\r\n";

    for (const char* kin : {
             "NPC Spine2 [Spn2]", "NPC Spine1 [Spn1]", "NPC Pelvis [Pelv]",
             "NPC L Thigh [LThg]", "NPC R Thigh [RThg]",
             "NPC L Calf [LClf]", "NPC R Calf [RClf]",
             "NPC L Hand [LHnd]", "NPC R Hand [RHnd]",
             "NPC L Forearm [LLar]", "NPC R Forearm [RLar]"}) {
        out << "  <bone name=\"" << kin << "\"/>\r\n";
    }

    for (const char* s : {"L", "R"}) {
        const std::string side(s);
        AppendSmpBone(out, "NPC " + side + " Breast", 0.24f, 10.0f, Clamp(0.68f * d, 0.35f, 0.92f), Clamp(0.72f * d, 0.40f, 0.94f), Clamp(0.08f * g, 0.04f, 0.22f));
        AppendSmpBone(out, "NPC " + side + " Breast01", 0.18f, 8.0f, Clamp(0.64f * d, 0.35f, 0.92f), Clamp(0.68f * d, 0.40f, 0.94f), Clamp(0.09f * g, 0.04f, 0.22f));
        AppendSmpBone(out, "NPC " + side + " Breast02", 0.22f, 9.0f, Clamp(0.60f * d, 0.35f, 0.92f), Clamp(0.65f * d, 0.40f, 0.94f), Clamp(0.11f * g, 0.04f, 0.22f));
        AppendSmpBone(out, "NPC " + side + " Breast03", 0.20f, 8.5f, Clamp(0.58f * d, 0.35f, 0.92f), Clamp(0.62f * d, 0.40f, 0.94f), Clamp(0.12f * g, 0.04f, 0.22f));
        AppendSmpBone(out, "NPC " + side + " Butt", 0.36f, 14.0f, Clamp(0.66f * d, 0.40f, 0.94f), Clamp(0.70f * d, 0.45f, 0.95f), Clamp(0.10f * g, 0.03f, 0.18f));
        AppendSmpBone(out, "NPC " + side + " FrontThigh", 0.28f, 12.0f, Clamp(0.72f * d, 0.40f, 0.94f), Clamp(0.74f * d, 0.45f, 0.95f), Clamp(0.07f * g, 0.03f, 0.18f));
        AppendSmpBone(out, "NPC " + side + " RearThigh", 0.32f, 13.0f, Clamp(0.70f * d, 0.40f, 0.94f), Clamp(0.72f * d, 0.45f, 0.95f), Clamp(0.08f * g, 0.03f, 0.18f));
        AppendSmpBone(out, "NPC " + side + " RearCalf", 0.20f, 10.0f, Clamp(0.74f * d, 0.40f, 0.94f), Clamp(0.76f * d, 0.45f, 0.95f), Clamp(0.05f * g, 0.03f, 0.18f));
    }
    AppendSmpBone(out, "NPC Belly", 0.26f, 11.0f, Clamp(0.70f * d, 0.40f, 0.94f), Clamp(0.72f * d, 0.45f, 0.95f), Clamp(0.08f * g, 0.03f, 0.18f));

    for (const char* s : {"L", "R"}) {
        const std::string side(s);
        AppendSmpConstraint(
            out, "NPC " + side + " Breast", "NPC Spine2 [Spn2]",
            -0.90f * bl, -0.65f * bl, -1.00f * bl,
            0.90f * bl, 0.85f * bl, 0.95f * bl,
            -0.08f * bl, -0.06f * bl, -0.06f * bl,
            0.08f * bl, 0.06f * bl, 0.06f * bl,
            230.0f * bk, 220.0f * bk, 210.0f * bk,
            120.0f * bk, 110.0f * bk, 110.0f * bk,
            22.0f * d, 21.0f * d, 20.0f * d,
            13.5f * d, 12.5f * d, 12.5f * d);

        const float sm[3] = {1.12f, 0.98f, 0.88f};
        const float lm[3] = {0.85f, 1.00f, 1.10f};
        for (int i = 0; i < 3; ++i) {
            AppendSmpConstraint(
                out, "NPC " + side + " Breast0" + std::to_string(i + 1), "NPC Spine2 [Spn2]",
                -1.15f * bl * lm[i], -0.80f * bl * lm[i], -1.30f * bl * lm[i],
                1.15f * bl * lm[i], 1.05f * bl * lm[i], 1.20f * bl * lm[i],
                -0.10f * bl * lm[i], -0.08f * bl * lm[i], -0.09f * bl * lm[i],
                0.10f * bl * lm[i], 0.08f * bl * lm[i], 0.09f * bl * lm[i],
                155.0f * bk * sm[i], 148.0f * bk * sm[i], 140.0f * bk * sm[i],
                86.0f * bk * sm[i], 80.0f * bk * sm[i], 80.0f * bk * sm[i],
                16.5f * d, 15.8f * d, 15.2f * d,
                10.5f * d, 9.8f * d, 9.8f * d);
        }

        AppendSmpConstraint(
            out, "NPC " + side + " Butt", "NPC Pelvis [Pelv]",
            -1.35f * gl, -1.30f * gl, -1.45f * gl,
            1.35f * gl, 1.35f * gl, 1.35f * gl,
            -0.08f * gl, -0.06f * gl, -0.06f * gl,
            0.08f * gl, 0.06f * gl, 0.06f * gl,
            160.0f * gk, 150.0f * gk, 145.0f * gk,
            88.0f * gk, 80.0f * gk, 80.0f * gk,
            18.5f * d, 17.5f * d, 17.0f * d,
            11.5f * d, 10.8f * d, 10.8f * d);

        const std::string thighParent = "NPC " + side + " Thigh [" + side + "Thg]";
        const std::string calfParent = "NPC " + side + " Calf [" + side + "Clf]";
        for (const char* reg : {"FrontThigh", "RearThigh"}) {
            AppendSmpConstraint(
                out, "NPC " + side + " " + reg, thighParent,
                -1.00f * ll, -1.10f * ll, -1.00f * ll,
                1.00f * ll, 1.20f * ll, 1.00f * ll,
                -0.05f * ll, -0.05f * ll, -0.05f * ll,
                0.05f * ll, 0.05f * ll, 0.05f * ll,
                175.0f * lk, 160.0f * lk, 168.0f * lk,
                98.0f * lk, 92.0f * lk, 92.0f * lk,
                20.0f * d, 18.8f * d, 19.4f * d,
                12.2f * d, 11.5f * d, 11.5f * d);
        }
        AppendSmpConstraint(
            out, "NPC " + side + " RearCalf", calfParent,
            -0.65f * ll, -0.85f * ll, -0.65f * ll,
            0.65f * ll, 0.85f * ll, 0.65f * ll,
            -0.03f * ll, -0.03f * ll, -0.03f * ll,
            0.03f * ll, 0.03f * ll, 0.03f * ll,
            200.0f * lk, 185.0f * lk, 192.0f * lk,
            112.0f * lk, 105.0f * lk, 105.0f * lk,
            22.0f * d, 20.8f * d, 21.4f * d,
            13.5f * d, 12.8f * d, 12.8f * d);
    }

    AppendSmpConstraint(
        out, "NPC Belly", "NPC Pelvis [Pelv]",
        -0.95f * al, -1.05f * al, -1.10f * al,
        0.95f * al, 1.35f * al, 1.05f * al,
        -0.06f * al, -0.05f * al, -0.05f * al,
        0.06f * al, 0.05f * al, 0.05f * al,
        165.0f * ak, 145.0f * ak, 155.0f * ak,
        90.0f * ak, 82.0f * ak, 82.0f * ak,
        19.0f * d, 17.8f * d, 18.2f * d,
        11.8f * d, 11.0f * d, 11.0f * d);

    out << "\r\n  <per-triangle-shape name=\"3BA\">\r\n"
        << "    <margin>0.08</margin>\r\n"
        << "    <penetration>0.30</penetration>\r\n"
        << "    <tag>body</tag>\r\n"
        << "    <no-collide-with-tag>body</no-collide-with-tag>\r\n"
        << "    <weight-threshold bone=\"NPC L Breast\">0.20</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC R Breast\">0.20</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC L Breast01\">0.20</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC R Breast01\">0.20</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC L Breast02\">0.20</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC R Breast02\">0.20</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC L Breast03\">0.20</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC R Breast03\">0.20</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC L Butt\">0.25</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC R Butt\">0.25</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC Belly\">0.25</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC L FrontThigh\">0.30</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC R FrontThigh\">0.30</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC L RearThigh\">0.30</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC R RearThigh\">0.30</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC L RearCalf\">0.35</weight-threshold>\r\n"
        << "    <weight-threshold bone=\"NPC R RearCalf\">0.35</weight-threshold>\r\n"
        << "  </per-triangle-shape>\r\n"
        << "</system>\r\n";

    return out.str();
}

}  // namespace

WriteResult WriteAllPhysicsConfigs(const std::filesystem::path& dataDir, const PhysicsParams& params) {
    const Scales sc = ComputeScales(params);
    const auto pluginsDir = dataDir / "SKSE" / "Plugins";
    const auto smpDir = pluginsDir / "hdtSkinnedMeshConfigs";

    std::string err;
    const std::vector<std::pair<std::filesystem::path, std::string>> files = {
        {pluginsDir / "CBPConfig_3b.txt", BuildCbpc3b(sc, params.breastScale)},
        {pluginsDir / "CBPConfig_3b_Gravity.txt", BuildCbpcGravity(sc, params.breastScale)},
        {pluginsDir / "CBPConfig_butt.txt", BuildCbpcButt(sc, params.buttScale)},
        {pluginsDir / "CBPConfig_belly.txt", BuildCbpcBelly(sc, params.bellyScale)},
        {pluginsDir / "CBPConfig_leg.txt", BuildCbpcLeg(sc, params.legScale)},
        {pluginsDir / "CBPConfig_BreastAmplitude.txt", BuildBreastAmp(sc, params.breastScale)},
        {pluginsDir / "CBPConfig_ButtAmplitude.txt", BuildButtAmp(sc, params.buttScale, params.bellyScale, params.legScale)},
    };

    for (const auto& [path, text] : files) {
        if (!WriteFileAtomic(path, text, err)) {
            return {false, err};
        }
    }

    if (params.ostimCollisions) {
        if (!WriteFileAtomic(
                pluginsDir / "CBPCollisionConfig_Female.txt",
                BuildOStimCollisionFemale(params.bellyBulgeSpeed),
                err)) {
            return {false, err};
        }
    }

    const std::string smpXml = BuildFsmpXml(sc, params);
    for (const char* name : {"SoftenTheBody_3BA_FullBody.xml", "CBBE-3BBB-3BA.xml"}) {
        if (!WriteFileAtomic(smpDir / name, smpXml, err)) {
            return {false, err};
        }
    }

    return {true, "Updated CBPC and Faster HDT-SMP configs."};
}

}  // namespace SoftenTheBody
