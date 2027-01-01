#include "PhysicsWriter.h"

#include <algorithm>
#include <cctype>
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
    sc.ampW0 = Clamp(0.60f + 0.055f * b, 0.55f, 1.20f);
    sc.ampW100 = Clamp(0.80f + 0.065f * b, 0.75f, 1.40f);
    sc.timeStep = Clamp(0.92f - 0.018f * s, 0.70f, 0.92f);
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

void AppendCbpcBlock(
    std::ostringstream& out,
    const std::string& grp,
    float k0, float k100,
    float k2_0, float k2_100,
    float d0, float d100,
    float mx0, float mx100,
    float my0, float my100,
    float mz0, float mz100,
    float lx0, float lx100,
    float ly0, float ly100,
    float lz0, float lz100,
    float rx0, float rx100,
    float ry0, float ry100,
    float rz0, float rz100,
    float timeStep,
    float cogY0 = 0.0f, float cogY100 = 0.0f,
    bool hasGravity = false, float gb0 = 0.0f, float gb100 = 0.0f,
    float gc0 = 0.0f, float gc100 = 0.0f,
    bool collisionElastic = false) {
    out << "# --- " << grp << " ---\r\n"
        << grp << ".stiffness " << Fmt(k0) << " " << Fmt(k100) << "\r\n"
        << grp << ".stiffness2 " << Fmt(k2_0) << " " << Fmt(k2_100) << "\r\n"
        << grp << ".damping " << Fmt(d0) << " " << Fmt(d100) << "\r\n"
        << grp << ".maxoffsetX " << Fmt(mx0, 2) << " " << Fmt(mx100, 2) << "\r\n"
        << grp << ".maxoffsetY " << Fmt(my0, 2) << " " << Fmt(my100, 2) << "\r\n"
        << grp << ".maxoffsetZ " << Fmt(mz0, 2) << " " << Fmt(mz100, 2) << "\r\n"
        << grp << ".timetick 3.00 3.00\r\n"
        << grp << ".timeStep " << Fmt(timeStep, 2) << " " << Fmt(timeStep, 2) << "\r\n"
        << grp << ".linearX " << Fmt(lx0, 2) << " " << Fmt(lx100, 2) << "\r\n"
        << grp << ".linearY " << Fmt(ly0, 2) << " " << Fmt(ly100, 2) << "\r\n"
        << grp << ".linearZ " << Fmt(lz0, 2) << " " << Fmt(lz100, 2) << "\r\n"
        << grp << ".rotationalX " << Fmt(rx0) << " " << Fmt(rx100) << "\r\n"
        << grp << ".rotationalY " << Fmt(ry0) << " " << Fmt(ry100) << "\r\n"
        << grp << ".rotationalZ " << Fmt(rz0) << " " << Fmt(rz100) << "\r\n"
        << grp << ".cogOffsetY " << Fmt(cogY0, 2) << " " << Fmt(cogY100, 2) << "\r\n";
    if (hasGravity) {
        out << grp << ".gravityBias " << Fmt(gb0, 2) << " " << Fmt(gb100, 2) << "\r\n"
            << grp << ".gravityCorrection " << Fmt(gc0, 2) << " " << Fmt(gc100, 2) << "\r\n";
    }
    if (collisionElastic) {
        out << grp << ".collisionElastic 1 1\r\n";
    }
    out << "\r\n";
}

std::string BuildCbpc3b(const Scales& sc, float regionMul) {
    // Higher regionMul => softer (lower stiffness) & slightly wider travel
    const float kScale = sc.stiffness / Clamp(regionMul, 0.5f, 1.5f);
    const float oScale = sc.offset * Clamp(regionMul, 0.5f, 1.5f);

    std::ostringstream out;
    out << "# Soften the Body — Generated Live by MCM\r\n"
        << "Tuning.rate 0\r\n\r\n";

    for (const char* side : {"LBreast", "RBreast"}) {
        AppendCbpcBlock(
            out, side,
            0.042f * kScale, 0.030f * kScale,
            0.022f * kScale, 0.018f * kScale,
            0.036f * sc.damping, 0.028f * sc.damping,
            3.5f * oScale, 5.2f * oScale,
            3.0f * oScale, 4.6f * oScale,
            4.2f * oScale, 6.4f * oScale,
            0.48f, 0.62f, 0.36f, 0.48f, 0.68f, 0.85f,
            0.045f, 0.062f, 0.022f, 0.032f, 0.030f, 0.042f,
            sc.timeStep, 1.2f, 2.4f);
    }

    struct Layer { const char* prefix; float kMul; float dMul; float oMul; float lMul; };
    const Layer layers[] = {
        {"ExtraBreast1", 1.08f, 1.04f, 0.88f, 0.90f},
        {"ExtraBreast2", 0.95f, 0.98f, 1.00f, 1.02f},
        {"ExtraBreast3", 0.84f, 0.92f, 1.12f, 1.10f},
    };
    for (const auto& layer : layers) {
        for (const char* s : {"L", "R"}) {
            const std::string grp = std::string(layer.prefix) + s;
            AppendCbpcBlock(
                out, grp,
                0.044f * layer.kMul * kScale, 0.032f * layer.kMul * kScale,
                0.024f * layer.kMul * kScale, 0.019f * layer.kMul * kScale,
                0.038f * layer.dMul * sc.damping, 0.030f * layer.dMul * sc.damping,
                3.0f * layer.oMul * oScale, 4.6f * layer.oMul * oScale,
                2.8f * layer.oMul * oScale, 4.2f * layer.oMul * oScale,
                3.8f * layer.oMul * oScale, 5.8f * layer.oMul * oScale,
                0.44f * layer.lMul, 0.58f * layer.lMul,
                0.34f * layer.lMul, 0.46f * layer.lMul,
                0.64f * layer.lMul, 0.82f * layer.lMul,
                0.042f * layer.lMul, 0.058f * layer.lMul,
                0.020f * layer.lMul, 0.030f * layer.lMul,
                0.028f * layer.lMul, 0.040f * layer.lMul,
                sc.timeStep, 1.4f, 2.6f);
        }
    }
    return out.str();
}

std::string BuildCbpcGravity(const Scales& sc) {
    struct GravEntry { const char* grp; float g0; float g100; };
    const GravEntry entries[] = {
        {"LBreast", 0.35f, 0.65f}, {"RBreast", 0.35f, 0.65f},
        {"ExtraBreast1L", 0.25f, 0.48f}, {"ExtraBreast1R", 0.25f, 0.48f},
        {"ExtraBreast2L", 0.38f, 0.72f}, {"ExtraBreast2R", 0.38f, 0.72f},
        {"ExtraBreast3L", 0.45f, 0.82f}, {"ExtraBreast3R", 0.45f, 0.82f},
    };
    std::ostringstream out;
    out << "# Soften the Body — Gravity (Generated Live by MCM)\r\n";
    for (const auto& e : entries) {
        const float gb0 = e.g0 * sc.gravity;
        const float gb100 = e.g100 * sc.gravity;
        out << e.grp << ".gravityBias " << Fmt(gb0, 2) << " " << Fmt(gb100, 2) << "\r\n"
            << e.grp << ".gravityCorrection " << Fmt(gb0 * 0.45f, 2) << " " << Fmt(gb100 * 0.45f, 2) << "\r\n";
    }
    return out.str();
}

std::string BuildCbpcButt(const Scales& sc, float regionMul) {
    const float kScale = sc.stiffness / Clamp(regionMul, 0.5f, 1.5f);
    const float oScale = sc.offset * Clamp(regionMul, 0.5f, 1.5f);
    std::ostringstream out;
    out << "# Soften the Body — Butt (Generated Live by MCM)\r\n\r\n";
    for (const char* grp : {"LButt", "RButt", "Butt"}) {
        AppendCbpcBlock(
            out, grp,
            0.048f * kScale, 0.034f * kScale,
            0.026f * kScale, 0.020f * kScale,
            0.042f * sc.damping, 0.034f * sc.damping,
            2.4f * oScale, 3.8f * oScale,
            2.6f * oScale, 4.2f * oScale,
            2.8f * oScale, 4.4f * oScale,
            0.55f, 0.75f, 0.65f, 0.88f, 0.72f, 0.94f,
            0.026f, 0.038f, 0.018f, 0.026f, 0.020f, 0.028f,
            sc.timeStep, -0.8f, -1.6f,
            true, 0.18f * sc.gravity, 0.36f * sc.gravity,
            0.08f * sc.gravity, 0.16f * sc.gravity);
    }
    return out.str();
}

std::string BuildCbpcBelly(const Scales& sc, float regionMul) {
    const float kScale = sc.stiffness / Clamp(regionMul, 0.5f, 1.5f);
    const float oScale = sc.offset * Clamp(regionMul, 0.5f, 1.5f);
    std::ostringstream out;
    out << "# Soften the Body — Belly (Generated Live by MCM)\r\n\r\n";
    AppendCbpcBlock(
        out, "Belly",
        0.056f * kScale, 0.040f * kScale,
        0.030f * kScale, 0.024f * kScale,
        0.048f * sc.damping, 0.038f * sc.damping,
        1.2f * oScale, 2.0f * oScale,
        1.6f * oScale, 2.8f * oScale,
        1.5f * oScale, 2.4f * oScale,
        0.28f, 0.42f, 0.45f, 0.65f, 0.42f, 0.58f,
        0.018f, 0.028f, 0.012f, 0.018f, 0.012f, 0.018f,
        sc.timeStep, 0.0f, 0.0f,
        true, 0.10f * sc.gravity, 0.24f * sc.gravity,
        0.05f * sc.gravity, 0.12f * sc.gravity,
        true);
    return out.str();
}

std::string BuildCbpcLeg(const Scales& sc, float regionMul) {
    const float kScale = sc.stiffness / Clamp(regionMul, 0.5f, 1.5f);
    const float oScale = sc.offset * Clamp(regionMul, 0.5f, 1.5f);
    std::ostringstream out;
    out << "# Soften the Body — Thighs & Calves (Generated Live by MCM)\r\n\r\n";
    for (const char* grp : {"LFrontThigh", "RFrontThigh", "LRearThigh", "RRearThigh"}) {
        AppendCbpcBlock(
            out, grp,
            0.062f * kScale, 0.044f * kScale,
            0.034f * kScale, 0.026f * kScale,
            0.052f * sc.damping, 0.042f * sc.damping,
            1.6f * oScale, 2.6f * oScale,
            1.8f * oScale, 3.0f * oScale,
            1.6f * oScale, 2.6f * oScale,
            0.42f, 0.62f, 0.48f, 0.70f, 0.44f, 0.64f,
            0.016f, 0.024f, 0.014f, 0.020f, 0.014f, 0.020f,
            sc.timeStep);
    }
    for (const char* grp : {"LRearCalf", "RRearCalf"}) {
        AppendCbpcBlock(
            out, grp,
            0.078f * kScale, 0.058f * kScale,
            0.040f * kScale, 0.032f * kScale,
            0.060f * sc.damping, 0.050f * sc.damping,
            1.0f * oScale, 1.6f * oScale,
            1.2f * oScale, 2.0f * oScale,
            1.0f * oScale, 1.6f * oScale,
            0.28f, 0.42f, 0.35f, 0.50f, 0.30f, 0.44f,
            0.010f, 0.016f, 0.008f, 0.012f, 0.008f, 0.012f,
            sc.timeStep);
    }
    return out.str();
}

std::string BuildBreastAmp(const Scales& sc, float breastMul) {
    std::ostringstream out;
    out << "# Soften the Body — Breast Amplitude (Generated Live by MCM)\r\n";
    const float w0 = Clamp(sc.ampW0 * breastMul, 0.35f, 1.60f);
    const float w100 = Clamp(sc.ampW100 * breastMul, 0.45f, 1.80f);
    for (const char* grp : {
             "LBreast", "RBreast",
             "ExtraBreast1L", "ExtraBreast1R",
             "ExtraBreast2L", "ExtraBreast2R",
             "ExtraBreast3L", "ExtraBreast3R"}) {
        out << grp << ".amplitude " << Fmt(w0, 2) << " " << Fmt(w100, 2) << "\r\n";
    }
    return out.str();
}

std::string BuildButtAmp(const Scales& sc, float buttMul, float bellyMul, float legMul) {
    std::ostringstream out;
    out << "# Soften the Body — Butt/Belly/Leg Amplitude (Generated Live by MCM)\r\n";
    auto line = [&](const char* grp, float mul) {
        out << grp << ".amplitude "
            << Fmt(Clamp(sc.ampW0 * mul, 0.35f, 1.60f), 2) << " "
            << Fmt(Clamp(sc.ampW100 * mul, 0.45f, 1.80f), 2) << "\r\n";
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
    out << "# Soften the Body — OStim Female Collisions (Generated Live by MCM)\r\n\r\n"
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
        << "NPC L Breast\r\n0,2.2,-0.8,3.6 | 0,3.2,-1.0,5.2\r\n"
        << "NPC R Breast\r\n0,2.2,-0.8,3.6 | 0,3.2,-1.0,5.2\r\n"
        << "NPC L Breast01\r\n0,1.6,0.4,2.8 | 0,2.4,0.5,4.0\r\n"
        << "NPC R Breast01\r\n0,1.6,0.4,2.8 | 0,2.4,0.5,4.0\r\n"
        << "NPC L Breast02\r\n0,2.2,-0.4,3.0 | 0,3.0,-0.6,4.4\r\n"
        << "NPC R Breast02\r\n0,2.2,-0.4,3.0 | 0,3.0,-0.6,4.4\r\n"
        << "NPC L Breast03\r\n0,2.6,-1.2,2.6 | 0,3.5,-1.5,3.8\r\n"
        << "NPC R Breast03\r\n0,2.6,-1.2,2.6 | 0,3.5,-1.5,3.8\r\n"
        << "NPC L Butt\r\n-1.2,-2.2,-1.0,4.8 | -1.6,-3.2,-1.2,6.6\r\n"
        << "NPC R Butt\r\n1.2,-2.2,-1.0,4.8 | 1.6,-3.2,-1.2,6.6\r\n"
        << "NPC Belly\r\n0,2.8,-0.5,4.2 | 0,4.2,-0.8,5.8\r\n"
        << "NPC L FrontThigh\r\n-0.6,2.2,-4.0,4.2 | -0.8,3.0,-4.2,5.6\r\n"
        << "NPC R FrontThigh\r\n0.6,2.2,-4.0,4.2 | 0.8,3.0,-4.2,5.6\r\n"
        << "NPC L RearThigh\r\n-0.6,-2.4,-4.5,4.4 | -0.8,-3.2,-4.6,5.8\r\n"
        << "NPC R RearThigh\r\n0.6,-2.4,-4.5,4.4 | 0.8,-3.2,-4.6,5.8\r\n"
        << "NPC L Pussy02\r\n0,0.4,-1.0,1.8 | 0,0.6,-1.1,2.2\r\n"
        << "NPC R Pussy02\r\n0,0.4,-1.0,1.8 | 0,0.6,-1.1,2.2\r\n"
        << "NPC Clit\r\n0,1.2,-0.4,1.2 | 0,1.4,-0.5,1.4\r\n\r\n"
        << "[ColliderNodes]\r\n"
        << "NPC L Hand [LHnd]\r\n0.0,3.4,0.0,2.6 | 0.0,3.6,0.0,2.9\r\n0.0,6.2,0.2,2.2 | 0.0,6.5,0.2,2.4\r\n"
        << "NPC R Hand [RHnd]\r\n0.0,3.4,0.0,2.6 | 0.0,3.6,0.0,2.9\r\n0.0,6.2,0.2,2.2 | 0.0,6.5,0.2,2.4\r\n"
        << "NPC L Finger20 [LF20]\r\n0,2.0,0,1.4 | 0,2.2,0,1.6\r\n"
        << "NPC R Finger20 [RF20]\r\n0,2.0,0,1.4 | 0,2.2,0,1.6\r\n"
        << "NPC L Finger21 [LF21]\r\n0,1.8,0,1.2 | 0,2.0,0,1.4\r\n"
        << "NPC R Finger21 [RF21]\r\n0,1.8,0,1.2 | 0,2.0,0,1.4\r\n"
        << "NPC L Forearm [LLar]\r\n0,5.0,0,2.8 | 0,5.2,0,3.3\r\n0,12.0,0,2.4 | 0,12.2,0,2.8\r\n"
        << "NPC R Forearm [RLar]\r\n0,5.0,0,2.8 | 0,5.2,0,3.3\r\n0,12.0,0,2.4 | 0,12.2,0,2.8\r\n"
        << "NPC L Thigh [LThg]\r\n0,0.5,-8.0,4.8 | 0,0.8,-8.0,6.2\r\n0,0.5,-18.0,4.2 | 0,0.8,-18.0,5.4\r\n"
        << "NPC R Thigh [RThg]\r\n0,0.5,-8.0,4.8 | 0,0.8,-8.0,6.2\r\n0,0.5,-18.0,4.2 | 0,0.8,-18.0,5.4\r\n"
        << "NPC Head [Head]\r\n0,5.5,-2.5,3.2 | 0,5.8,-2.5,3.5\r\n";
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
        << "    <restitution>0.08</restitution>\r\n"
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
    float adx, float ady, float adz,
    float eqZ = 0.0f) {
    out << "  <generic-constraint bodyA=\"" << bodyA << "\" bodyB=\"" << bodyB << "\">\r\n"
        << "    <frameInB>\r\n"
        << "      <basis x=\"0\" y=\"0\" z=\"0\" w=\"1\"/>\r\n"
        << "      <origin x=\"0\" y=\"0\" z=\"0\"/>\r\n"
        << "    </frameInB>\r\n"
        << "    <useLinearReferenceFrameA>false</useLinearReferenceFrameA>\r\n"
        << "    <linearLowerLimit x=\"" << Fmt(lxLo, 2) << "\" y=\"" << Fmt(lyLo, 2) << "\" z=\"" << Fmt(lzLo, 2) << "\"/>\r\n"
        << "    <linearUpperLimit x=\"" << Fmt(lxHi, 2) << "\" y=\"" << Fmt(lyHi, 2) << "\" z=\"" << Fmt(lzHi, 2) << "\"/>\r\n"
        << "    <angularLowerLimit x=\"" << Fmt(axLo) << "\" y=\"" << Fmt(ayLo) << "\" z=\"" << Fmt(azLo) << "\"/>\r\n"
        << "    <angularUpperLimit x=\"" << Fmt(axHi) << "\" y=\"" << Fmt(ayHi) << "\" z=\"" << Fmt(azHi) << "\"/>\r\n"
        << "    <linearStiffness x=\"" << Fmt(lsx, 2) << "\" y=\"" << Fmt(lsy, 2) << "\" z=\"" << Fmt(lsz, 2) << "\"/>\r\n"
        << "    <angularStiffness x=\"" << Fmt(asx, 2) << "\" y=\"" << Fmt(asy, 2) << "\" z=\"" << Fmt(asz, 2) << "\"/>\r\n"
        << "    <linearDamping x=\"" << Fmt(ldx, 2) << "\" y=\"" << Fmt(ldy, 2) << "\" z=\"" << Fmt(ldz, 2) << "\"/>\r\n"
        << "    <angularDamping x=\"" << Fmt(adx, 2) << "\" y=\"" << Fmt(ady, 2) << "\" z=\"" << Fmt(adz, 2) << "\"/>\r\n"
        << "    <linearEquilibrium x=\"0.00\" y=\"0.00\" z=\"" << Fmt(eqZ, 2) << "\"/>\r\n"
        << "    <angularEquilibrium x=\"0\" y=\"0\" z=\"0\"/>\r\n"
        << "    <linearBounce x=\"0.05\" y=\"0.05\" z=\"0.05\"/>\r\n"
        << "    <angularBounce x=\"0.05\" y=\"0.05\" z=\"0.05\"/>\r\n"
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
        << "    <linearDamping>0.40</linearDamping>\r\n"
        << "    <angularDamping>0.40</angularDamping>\r\n"
        << "    <friction>0.35</friction>\r\n"
        << "    <rollingFriction>0.25</rollingFriction>\r\n"
        << "    <restitution>0.05</restitution>\r\n"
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
        AppendSmpBone(out, "NPC " + side + " Breast", 0.36f, 12.0f, 0.38f * d, 0.42f * d, Clamp(0.48f * g, 0.15f, 0.90f));
        AppendSmpBone(out, "NPC " + side + " Breast01", 0.24f, 9.0f, 0.40f * d, 0.44f * d, Clamp(0.36f * g, 0.15f, 0.90f));
        AppendSmpBone(out, "NPC " + side + " Breast02", 0.28f, 10.0f, 0.36f * d, 0.40f * d, Clamp(0.44f * g, 0.15f, 0.90f));
        AppendSmpBone(out, "NPC " + side + " Breast03", 0.22f, 8.5f, 0.34f * d, 0.38f * d, Clamp(0.48f * g, 0.15f, 0.90f));
        AppendSmpBone(out, "NPC " + side + " Butt", 0.44f, 15.0f, 0.44f * d, 0.48f * d, Clamp(0.30f * g, 0.10f, 0.70f));
        AppendSmpBone(out, "NPC " + side + " FrontThigh", 0.34f, 14.0f, 0.50f * d, 0.52f * d, Clamp(0.20f * g, 0.10f, 0.70f));
        AppendSmpBone(out, "NPC " + side + " RearThigh", 0.38f, 15.0f, 0.48f * d, 0.50f * d, Clamp(0.22f * g, 0.10f, 0.70f));
        AppendSmpBone(out, "NPC " + side + " RearCalf", 0.24f, 11.0f, 0.54f * d, 0.56f * d, Clamp(0.14f * g, 0.10f, 0.70f));
    }
    AppendSmpBone(out, "NPC Belly", 0.32f, 12.0f, 0.48f * d, 0.50f * d, Clamp(0.22f * g, 0.10f, 0.70f));

    for (const char* s : {"L", "R"}) {
        const std::string side(s);
        AppendSmpConstraint(
            out, "NPC " + side + " Breast", "NPC Spine2 [Spn2]",
            -2.8f * bl, -2.4f * bl, -3.6f * bl,
            2.8f * bl, 2.2f * bl, 2.6f * bl,
            -0.22f * bl, -0.16f * bl, -0.18f * bl,
            0.24f * bl, 0.16f * bl, 0.18f * bl,
            64.0f * bk, 58.0f * bk, 54.0f * bk,
            42.0f * bk, 38.0f * bk, 38.0f * bk,
            6.8f * d, 6.4f * d, 6.0f * d,
            4.8f * d, 4.4f * d, 4.4f * d,
            -0.28f * g);

        const float sm[3] = {1.10f, 0.96f, 0.86f};
        const float lm[3] = {0.85f, 1.00f, 1.10f};
        for (int i = 0; i < 3; ++i) {
            AppendSmpConstraint(
                out, "NPC " + side + " Breast0" + std::to_string(i + 1), "NPC Spine2 [Spn2]",
                -2.2f * bl * lm[i], -2.0f * bl * lm[i], -3.0f * bl * lm[i],
                2.2f * bl * lm[i], 1.9f * bl * lm[i], 2.2f * bl * lm[i],
                -0.20f * bl * lm[i], -0.15f * bl * lm[i], -0.16f * bl * lm[i],
                0.22f * bl * lm[i], 0.15f * bl * lm[i], 0.16f * bl * lm[i],
                56.0f * bk * sm[i], 52.0f * bk * sm[i], 48.0f * bk * sm[i],
                36.0f * bk * sm[i], 34.0f * bk * sm[i], 34.0f * bk * sm[i],
                6.2f * d, 5.8f * d, 5.5f * d,
                4.2f * d, 4.0f * d, 4.0f * d,
                -0.22f * g * lm[i]);
        }

        AppendSmpConstraint(
            out, "NPC " + side + " Butt", "NPC Pelvis [Pelv]",
            -2.2f * gl, -2.6f * gl, -2.8f * gl,
            2.2f * gl, 2.0f * gl, 2.2f * gl,
            -0.14f * gl, -0.10f * gl, -0.12f * gl,
            0.14f * gl, 0.10f * gl, 0.12f * gl,
            82.0f * gk, 74.0f * gk, 72.0f * gk,
            52.0f * gk, 46.0f * gk, 46.0f * gk,
            8.2f * d, 7.6f * d, 7.4f * d,
            5.6f * d, 5.2f * d, 5.2f * d,
            -0.16f * g);

        const std::string thighParent = "NPC " + side + " Thigh [" + side + "Thg]";
        const std::string calfParent = "NPC " + side + " Calf [" + side + "Clf]";
        for (const char* reg : {"FrontThigh", "RearThigh"}) {
            AppendSmpConstraint(
                out, "NPC " + side + " " + reg, thighParent,
                -1.6f * ll, -2.0f * ll, -1.6f * ll,
                1.6f * ll, 2.0f * ll, 1.6f * ll,
                -0.08f * ll, -0.08f * ll, -0.08f * ll,
                0.08f * ll, 0.08f * ll, 0.08f * ll,
                96.0f * lk, 88.0f * lk, 92.0f * lk,
                64.0f * lk, 60.0f * lk, 60.0f * lk,
                9.6f * d, 9.0f * d, 9.2f * d,
                6.6f * d, 6.2f * d, 6.2f * d);
        }
        AppendSmpConstraint(
            out, "NPC " + side + " RearCalf", calfParent,
            -1.0f * ll, -1.4f * ll, -1.0f * ll,
            1.0f * ll, 1.4f * ll, 1.0f * ll,
            -0.05f * ll, -0.05f * ll, -0.05f * ll,
            0.05f * ll, 0.05f * ll, 0.05f * ll,
            118.0f * lk, 108.0f * lk, 114.0f * lk,
            76.0f * lk, 72.0f * lk, 72.0f * lk,
            11.2f * d, 10.6f * d, 11.0f * d,
            7.4f * d, 7.0f * d, 7.0f * d);
    }

    AppendSmpConstraint(
        out, "NPC Belly", "NPC Pelvis [Pelv]",
        -1.4f * al, -2.2f * al, -1.8f * al,
        1.4f * al, 2.4f * al, 1.6f * al,
        -0.10f * al, -0.08f * al, -0.08f * al,
        0.10f * al, 0.08f * al, 0.08f * al,
        88.0f * ak, 76.0f * ak, 80.0f * ak,
        56.0f * ak, 52.0f * ak, 52.0f * ak,
        9.0f * d, 8.2f * d, 8.4f * d,
        6.0f * d, 5.6f * d, 5.6f * d,
        -0.10f * g);

    out << "\r\n  <per-triangle-shape name=\"3BA\">\r\n"
        << "    <margin>0.15</margin>\r\n"
        << "    <penetration>0.85</penetration>\r\n"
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
        {pluginsDir / "CBPConfig_3b_Gravity.txt", BuildCbpcGravity(sc)},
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
