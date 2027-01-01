#pragma once

#include <filesystem>
#include <string>

namespace SoftenTheBody {

struct PhysicsParams {
    int presetIndex = 1;       // 0=Gentle, 1=Plush, 2=Ultra, 3=Custom
    float softness = 6.0f;     // 1..10
    float bounce = 5.5f;       // 1..10
    float damping = 5.0f;      // 1..10
    float gravity = 5.5f;      // 1..10
    float breastScale = 1.0f;  // 0.5..1.5
    float buttScale = 1.0f;    // 0.5..1.5
    float bellyScale = 1.0f;   // 0.5..1.5
    float legScale = 1.0f;     // 0.5..1.5
    bool ostimCollisions = true;
    float bellyBulgeSpeed = 0.65f;  // 0.2..2.0
};

struct WriteResult {
    bool ok = false;
    std::string message;
};

// Writes all CBPC (.txt) and Faster HDT-SMP (.xml) config files under dataDir
// (typically "Data", so outputs go to Data/SKSE/Plugins/...).
WriteResult WriteAllPhysicsConfigs(const std::filesystem::path& dataDir, const PhysicsParams& params);

}  // namespace SoftenTheBody
