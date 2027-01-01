#include "PhysicsWriter.h"

#include <RE/Skyrim.h>
#include <SKSE/SKSE.h>
#include <spdlog/sinks/basic_file_sink.h>

#include <filesystem>
#include <memory>
#include <mutex>
#include <string>
#include <string_view>

namespace {

std::mutex g_statusMutex;
std::string g_lastStatus = "Ready";

void SetLastStatus(const std::string& msg) {
    std::lock_guard<std::mutex> lock(g_statusMutex);
    g_lastStatus = msg;
}

void RunConsoleCommandOnMainThread(std::string cmd) {
    auto* tasks = SKSE::GetTaskInterface();
    if (!tasks) {
        SKSE::log::warn("SKSE TaskInterface unavailable to execute '{}'", cmd);
        return;
    }
    tasks->AddTask([command = std::move(cmd)]() {
        const auto scriptFactory = RE::IFormFactory::GetConcreteFormFactoryByType<RE::Script>();
        if (!scriptFactory) {
            SKSE::log::warn("Could not obtain Script factory to execute '{}'", command);
            return;
        }
        std::unique_ptr<RE::Script> script{ scriptFactory->Create() };
        if (!script) {
            return;
        }
        script->SetCommand(command);
        script->CompileAndRun(nullptr);
        SKSE::log::info("Executed console command: {}", command);
    });
}

std::filesystem::path ResolveDataDir() {
    const auto exePath = std::filesystem::path(REL::Module::get().filePath());
    if (!exePath.empty() && exePath.has_parent_path()) {
        const auto candidate = exePath.parent_path() / "Data";
        std::error_code ec;
        if (std::filesystem::exists(candidate, ec)) {
            return candidate;
        }
    }
    return std::filesystem::path("Data");
}

bool PapyrusApplyPhysics(
    RE::StaticFunctionTag*,
    std::int32_t a_presetIndex,
    float a_softness,
    float a_bounce,
    float a_damping,
    float a_gravity,
    float a_breastScale,
    float a_buttScale,
    float a_bellyScale,
    float a_legScale,
    bool a_ostimCollisions,
    float a_bellyBulgeSpeed,
    bool a_reloadCBPC,
    bool a_reloadFSMP) {
    SoftenTheBody::PhysicsParams params;
    params.presetIndex = a_presetIndex;
    params.softness = a_softness;
    params.bounce = a_bounce;
    params.damping = a_damping;
    params.gravity = a_gravity;
    params.breastScale = a_breastScale;
    params.buttScale = a_buttScale;
    params.bellyScale = a_bellyScale;
    params.legScale = a_legScale;
    params.ostimCollisions = a_ostimCollisions;
    params.bellyBulgeSpeed = a_bellyBulgeSpeed;

    const auto dataDir = ResolveDataDir();
    SKSE::log::info("Writing physics configs to: {}", dataDir.string());
    const auto result = SoftenTheBody::WriteAllPhysicsConfigs(dataDir, params);
    SetLastStatus(result.message);

    if (!result.ok) {
        SKSE::log::error("ApplyPhysics failed: {}", result.message);
        return false;
    }

    SKSE::log::info("ApplyPhysics succeeded (preset={}, S={}, B={}, D={}, G={})",
                    a_presetIndex, a_softness, a_bounce, a_damping, a_gravity);

    if (a_reloadCBPC) {
        RunConsoleCommandOnMainThread("cbpc reload");
    }
    if (a_reloadFSMP) {
        RunConsoleCommandOnMainThread("smp reset");
    }
    return true;
}

RE::BSFixedString PapyrusGetLastStatus(RE::StaticFunctionTag*) {
    std::lock_guard<std::mutex> lock(g_statusMutex);
    return g_lastStatus;
}

bool RegisterPapyrusFunctions(RE::BSScript::IVirtualMachine* vm) {
    vm->RegisterFunction("ApplyPhysics", "SoftenTheBodyNative", PapyrusApplyPhysics);
    vm->RegisterFunction("GetLastStatus", "SoftenTheBodyNative", PapyrusGetLastStatus);
    return true;
}

void SetupLog() {
    auto logsFolder = SKSE::log::log_directory();
    if (!logsFolder) {
        return;
    }
    auto logFilePath = *logsFolder / "SoftenTheBody.log";
    auto fileLoggerPtr = std::make_shared<spdlog::sinks::basic_file_sink_mt>(logFilePath.string(), true);
    auto loggerPtr = std::make_shared<spdlog::logger>("SoftenTheBody", std::move(fileLoggerPtr));
    spdlog::set_default_logger(std::move(loggerPtr));
    spdlog::set_level(spdlog::level::info);
    spdlog::flush_on(spdlog::level::info);
}

}  // namespace

using namespace std::string_view_literals;

SKSEPluginInfo(
    .Version = REL::Version{ 1, 1, 0, 0 },
    .Name = "SoftenTheBody"sv,
    .Author = "SoftenTheBody"sv,
    .StructCompatibility = SKSE::StructCompatibility::Independent,
    .RuntimeCompatibility = SKSE::VersionIndependence::AddressLibrary
)

SKSEPluginLoad(const SKSE::LoadInterface* skse) {
    SKSE::Init(skse);
    SetupLog();
    SKSE::log::info("SoftenTheBody SKSE plugin loading...");

    if (auto* papyrus = SKSE::GetPapyrusInterface()) {
        if (papyrus->Register(RegisterPapyrusFunctions)) {
            SKSE::log::info("Registered SoftenTheBodyNative Papyrus functions.");
        }
    }
    return true;
}
