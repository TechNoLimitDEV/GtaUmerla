// SPDX-License-Identifier: GPL-3.0-only
// Veyra FX, 2026-12-18. Only the presentation thread touches the ReShade runtime.
#pragma once
#include <windows.h>
#include <atomic>
#include <bit>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
#include <utility>

namespace veyra::fx {
inline constexpr const char* presets[] = {
    "Off", "Amber", "Arctic", "CRT", "Clear", "Desert", "Dusk", "Emerald", "Film",
    "Glacier", "Neon", "Noir", "Pastel", "Pulse", "Shadow", "VHS", "Vice"
};
enum State { Off, Pending, Running, Unsupported, Failed };
inline std::atomic<int> selected{0};
inline std::atomic<int> state{Off};
inline bool selectPreset(int index) noexcept {
    if (index < 0 || index >= static_cast<int>(std::size(presets))) return false;
    selected.store(index);
    return true;
}

class Runtime final {
    // crosire/reshade dc744a0, include/reshade.hpp, Windows x64 runtime ABI.
    using Create = bool (*)(unsigned, void*, void*, void*, const char*, void**);
    using Action = void (*)(void*);
    Action update_ = nullptr;
    Action destroy_ = nullptr;
    void* instance_ = nullptr;
    int current_ = 0;
    std::filesystem::path scratch_;

    static std::string utf8(const std::filesystem::path& path) {
        const auto bytes = path.u8string();
        return {reinterpret_cast<const char*>(bytes.data()), bytes.size()};
    }
    static HMODULE module(const std::filesystem::path& root) {
        // Keep the module loaded until exit. It may own worker threads.
        static HMODULE dll = nullptr;
        if (dll) return dll;
        if (!SetEnvironmentVariableW(L"RESHADE_DISABLE_GRAPHICS_HOOK", L"1") ||
            !SetEnvironmentVariableW(L"RESHADE_DISABLE_INPUT_HOOK", L"1") ||
            !SetEnvironmentVariableW(L"RESHADE_DISABLE_NETWORK_HOOK", L"1")) return nullptr;
        dll = LoadLibraryExW((root / L"ReShade64.dll").c_str(), nullptr,
                             LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
        return dll;
    }
    bool open(int index, void* device, void* queue, void* swap) {
        namespace fs = std::filesystem;
        std::wstring path(32768, L'\0');
        const DWORD count = GetModuleFileNameW(nullptr, path.data(), static_cast<DWORD>(path.size()));
        if (!count || count >= path.size()) return false;
        path.resize(count);
        const auto root = fs::path(path).parent_path() / L"VeyraFX";
        const auto source = root / "Presets" / (std::string(presets[index]) + ".ini");
        if (!fs::is_regular_file(source) || !fs::is_regular_file(root / "Shaders" / "Coast.fx"))
            return false;
        const auto dll = module(root);
        if (!dll) return false;
        const auto create = std::bit_cast<Create>(GetProcAddress(dll, "ReShadeCreateEffectRuntime"));
        update_ = std::bit_cast<Action>(GetProcAddress(dll, "ReShadeUpdateAndPresentEffectRuntime"));
        destroy_ = std::bit_cast<Action>(GetProcAddress(dll, "ReShadeDestroyEffectRuntime"));
        if (!create || !update_ || !destroy_) return false;

        // Do not let ReShade save over the shipped preset, even on a read-only install.
        static std::atomic<unsigned> serial{0};
        auto dir = fs::temp_directory_path() / ("VeyraFX-" + std::to_string(GetCurrentProcessId()) +
            "-" + std::to_string(GetTickCount64()) + "-" + std::to_string(++serial));
        if (!fs::create_directory(dir)) return false;
        scratch_ = std::move(dir);
        const auto active = scratch_ / "Active.ini";
        const auto ini = scratch_ / "ReShade.ini";
        fs::copy_file(source, active);
        std::ofstream config(ini, std::ios::trunc);
        config << "[GENERAL]\nEffectSearchPaths=" << utf8(root / "Shaders" / "**")
               << "\nTextureSearchPaths=" << utf8(root / "Textures" / "**")
               << "\nPresetPath=" << utf8(active)
               << "\nPresetTransitionDuration=0\n[OVERLAY]\nTutorialProgress=4\nShowPresetName=0\nShowFPS=0\n";
        config.close();
        if (!config) return false;
        constexpr unsigned d3d12 = 0xc000;
        return create(d3d12, device, queue, swap, utf8(ini).c_str(), &instance_) && instance_;
    }
    void release() noexcept {
        if (instance_) destroy_(std::exchange(instance_, nullptr));
        if (!scratch_.empty()) {
            try {
                std::error_code ec;
                std::filesystem::remove(scratch_ / "Active.ini", ec);
                std::filesystem::remove(scratch_ / "ReShade.ini", ec);
                std::filesystem::remove(scratch_, ec);
            } catch (...) { /* best effort on shutdown */ }
            scratch_.clear();
        }
        current_ = 0;
    }
public:
    Runtime() = default;
    Runtime(const Runtime&) = delete;
    Runtime& operator=(const Runtime&) = delete;
    ~Runtime() { release(); }
    bool active() const noexcept { return instance_ != nullptr; }
    void reset() noexcept {
        release();
        state.store(selected.load() ? Pending : Off);
    }
    template<class Idle>
    void render(void* device, void* queue, void* swap, bool supported, Idle idle) {
        const int request = selected.load();
        const int next = supported ? request : 0;
        if (current_ != next) {
            if (active() && !idle()) { state.store(Pending); return; }
            release();
            if (next) {
                bool ok = false;
                try { ok = open(next, device, queue, swap); } catch (...) { ok = false; }
                if (!ok) release();
                current_ = next; // Latch failure until selection or swapchain changes.
                state.store(ok ? Running : Failed);
            }
        }
        if (active()) {
            update_(instance_);
        } else if (!next) {
            const int wanted = request ? Unsupported : Off;
            if (state.load() != wanted) state.store(wanted);
        }
    }
};
} // namespace veyra::fx
