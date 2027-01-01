#include "PhysicsWriter.h"

#include <cassert>
#include <filesystem>
#include <iostream>

int main() {
    const auto tempData = std::filesystem::temp_directory_path() / "soften_the_body_cpp_test";
    std::filesystem::remove_all(tempData);

    SoftenTheBody::PhysicsParams params;
    params.presetIndex = 3;
    params.softness = 8.0f;
    params.bounce = 6.5f;
    params.damping = 4.5f;
    params.gravity = 6.0f;
    params.breastScale = 1.15f;
    params.buttScale = 1.10f;
    params.bellyScale = 1.05f;
    params.legScale = 1.00f;
    params.ostimCollisions = true;
    params.bellyBulgeSpeed = 0.70f;

    const auto res = SoftenTheBody::WriteAllPhysicsConfigs(tempData, params);
    assert(res.ok && "WriteAllPhysicsConfigs should succeed");

    const auto plugins = tempData / "SKSE" / "Plugins";
    const auto smp = plugins / "hdtSkinnedMeshConfigs";
    for (const char* f : {
             "CBPConfig_3b.txt",
             "CBPConfig_3b_Gravity.txt",
             "CBPConfig_butt.txt",
             "CBPConfig_belly.txt",
             "CBPConfig_leg.txt",
             "CBPConfig_BreastAmplitude.txt",
             "CBPConfig_ButtAmplitude.txt",
             "CBPConfig_ZZ_SoftenTheBody.txt",
             "CBPCollisionConfig_Female.txt"}) {
        assert(std::filesystem::is_regular_file(plugins / f));
    }
    assert(std::filesystem::is_regular_file(smp / "SoftenTheBody_3BA_FullBody.xml"));
    assert(std::filesystem::is_regular_file(smp / "CBBE-3BBB-3BA.xml"));

    std::cout << "C++ PhysicsWriter test PASSED -> " << tempData << "\n";
    return 0;
}
