// Optional, dynamically bound NVIDIA Streamline presentation support.
// Ash obtains the Vulkan entry from this module before creating an instance.
// The engine owns its Vulkan objects, the only SL viewport and all frame data.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <sl_security.h>
#include <vulkan/vulkan.h>
#include <sl_helpers.h>
#include <cstdio>
#include <cstring>
#include <iterator>
#include <memory>

namespace {
using Result = sl::Result;
constexpr auto fg = sl::kFeatureDLSS_G;
constexpr auto pcl = sl::kFeaturePCL;
constexpr auto reflex = sl::kFeatureReflex;

bool ok(const char* name, Result status) {
    if (status == Result::eOk) return true;
    std::fprintf(stderr, "Streamline %s: %s\n", name, sl::getResultAsStr(status));
    return false;
}

struct Session {
    HMODULE module{};
    bool initialized{};
    bool generation{};
    sl::ViewportHandle viewport{0};
    sl::FrameToken* frame{};
    bool told{}; // whether that frame has its camera already
    PFun_slInit* init{};
    PFun_slShutdown* shutdown{};
    PFun_slGetFeatureRequirements* requirements{};
    PFun_slIsFeatureSupported* supported{};
    PFun_slGetFeatureFunction* function{};
    PFun_slSetFeatureLoaded* load{};
    PFun_slFreeResources* release{};
    PFun_slGetNewFrameToken* token{};
    PFun_slSetTagForFrame* tag{};
    PFun_slSetConstants* constants{};
    PFun_slPCLSetMarker* marker{};
    PFun_slPCLSetOptions* pclOptions{};
    PFun_slPCLGetState* pclState{};
    PFun_slReflexGetState* reflexState{};
    PFun_slReflexSetOptions* reflexOptions{};
    PFun_slReflexSleep* sleep{};
    PFun_slDLSSGGetState* state{};
    PFun_slDLSSGSetOptions* options{};

    ~Session() {
        if (initialized) shutdown();
        if (module) FreeLibrary(module);
    }
    template<typename T>
    bool bind(T*& fn, const char* name) {
        fn = reinterpret_cast<T*>(GetProcAddress(module, name));
        if (!fn) std::fprintf(stderr, "Streamline missing export %s\n", name);
        return fn != nullptr;
    }
    template<typename T>
    bool resolve(sl::Feature id, T*& fn, const char* name) {
        void* address{};
        if (!ok(name, function(id, name, address)) || !address) return false;
        fn = reinterpret_cast<T*>(address);
        return true;
    }
};

// These plain records cross the FFI boundary. The SDK's versioned structures
// and enum types stay here and are always initialized by the matching headers.
struct Support {
    uint32_t pingMessage, reflex, maxGenerated, minDimension;
};
struct Guide {
    VkImage image;
    VkDeviceMemory memory;
    VkImageView view;
    VkFormat format;
    uint32_t width, height;
    VkImageUsageFlags usage;
};
struct Camera {
    float projection[16], inverse[16], currentToLast[16], lastToCurrent[16];
    float eye[3], up[3], right[3], forward[3];
    float jitter[2], nearZ, farZ, verticalFov, aspect;
    uint32_t reset;
};

sl::Resource texture(const Guide& image) {
    sl::Resource r{sl::ResourceType::eTex2d, image.image, image.memory, image.view, VK_IMAGE_LAYOUT_GENERAL};
    r.nativeFormat = image.format;
    r.width = image.width;
    r.height = image.height;
    r.mipLevels = 1;
    r.arrayLayers = 1;
    r.flags = 0;
    r.usage = image.usage;
    return r;
}
} // namespace

// The Vulkan loader owns this optional application-local layer. Only use
// the exact file beside the executable and never load a layer by bare name.
extern "C" bool er_sl_sync(const wchar_t* library, bool active) {
    const auto module = GetModuleHandleW(library);
    if (!module) return false;
    using Enable = bool(*)(bool);
    const auto enable = reinterpret_cast<Enable>(GetProcAddress(module, "er_generation_sync_enabled"));
    return enable && enable(active);
}

extern "C" Session* er_sl_open(const wchar_t* directory, const wchar_t* interposer,
                               const wchar_t* reconstruction, const wchar_t* neural,
                               bool allowGeneration, PFN_vkGetInstanceProcAddr* entry) {
    if (!sl::security::verifyEmbeddedSignature(interposer)) return nullptr;
    auto s = std::make_unique<Session>();
    s->module = LoadLibraryExW(interposer, nullptr,
                               LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!s->module
        || !s->bind(*entry, "vkGetInstanceProcAddr")
        || !s->bind(s->init, "slInit")
        || !s->bind(s->shutdown, "slShutdown")
        || !s->bind(s->requirements, "slGetFeatureRequirements")
        || !s->bind(s->supported, "slIsFeatureSupported")
        || !s->bind(s->function, "slGetFeatureFunction")
        || !s->bind(s->load, "slSetFeatureLoaded")
        || !s->bind(s->release, "slFreeResources")
        || !s->bind(s->token, "slGetNewFrameToken")
        || !s->bind(s->tag, "slSetTagForFrame")
        || !s->bind(s->constants, "slSetConstants")) return nullptr;

    const sl::Feature features[]{pcl, reflex, fg};
    sl::Preferences pref{};
    pref.engine = sl::EngineType::eCustom;
    pref.projectId = "354e3c4a-afd3-44ed-b890-446f23910409";
    pref.engineVersion = "1.0";
    pref.renderAPI = sl::RenderAPI::eVulkan;
    pref.flags = sl::PreferenceFlags::eDisableCLStateTracking
               | sl::PreferenceFlags::eDisableDebugText
               | sl::PreferenceFlags::eUseFrameBasedResourceTagging;
    pref.featuresToLoad = features;
    pref.numFeaturesToLoad = allowGeneration ? 3 : 2;
    s->generation = allowGeneration;
    // sl.common initializes NGX during vkCreateDevice, before the engine's
    // separate SR and Neural Rendering features are created. Register every
    // verified feature directory with that first initialization.
    const wchar_t* paths[]{directory, reconstruction, neural};
    pref.pathsToPlugins = paths;
    pref.numPathsToPlugins = neural ? 3 : 2;
    pref.pathToLogsAndData = nullptr;
    if (GetEnvironmentVariableW(L"ENGLANDRPG_STREAMLINE_LOG", nullptr, 0)) {
        pref.logLevel = sl::LogLevel::eVerbose;
        pref.logMessageCallback = [](sl::LogType, const char* text) {
            std::fprintf(stderr, "%s\n", text);
        };
    }
    if (!ok("init", s->init(pref, sl::kSDKVersion))) return nullptr;
    s->initialized = true;
    return s.release();
}

extern "C" void er_sl_support(Session* s, VkPhysicalDevice device, Support* out) {
    sl::AdapterInfo adapter{};
    adapter.vkPhysicalDevice = device;
    if (!ok("PCL", s->supported(pcl, adapter))
        || !s->resolve(pcl, s->marker, "slPCLSetMarker")
        || !s->resolve(pcl, s->pclOptions, "slPCLSetOptions")
        || !s->resolve(pcl, s->pclState, "slPCLGetState")) return;
    sl::PCLOptions options{};
    options.idThread = GetCurrentThreadId();
    sl::PCLState stats{};
    if (!ok("PCL options", s->pclOptions(options))
        || !ok("PCL state", s->pclState(stats))) return;
    out->pingMessage = stats.statsWindowMessage;

    if (!ok("Reflex", s->supported(reflex, adapter))
        || !s->resolve(reflex, s->reflexState, "slReflexGetState")
        || !s->resolve(reflex, s->reflexOptions, "slReflexSetOptions")
        || !s->resolve(reflex, s->sleep, "slReflexSleep")) return;
    sl::ReflexState latency{};
    if (!ok("Reflex state", s->reflexState(latency)) || !latency.lowLatencyAvailable) return;
    out->reflex = 1;
    if (!s->generation) return;

    sl::FeatureRequirements req{};
    if (!ok("Frame Generation", s->supported(fg, adapter))
        || !ok("Frame Generation requirements", s->requirements(fg, req))
        || (req.flags & sl::FeatureRequirementFlags::eVulkanSupported) == 0
        || !s->resolve(fg, s->state, "slDLSSGGetState")
        || !s->resolve(fg, s->options, "slDLSSGSetOptions")) return;
    sl::DLSSGState state{};
    if (!ok("Frame Generation state", s->state(s->viewport, state, nullptr))) return;
    out->maxGenerated = state.numFramesToGenerateMax;
    out->minDimension = state.minWidthOrHeight;
}

// Only called when no swap chain exists. The proxy images must never be
// passed to the base Vulkan swapchain implementation or vice versa.
extern "C" bool er_sl_load_generation(Session* s, bool active) {
    return ok("Frame Generation loading", s->load(fg, active));
}

extern "C" bool er_sl_generation(Session* s, uint32_t multiplier) {
    sl::DLSSGOptions options{};
    if (multiplier > 1) {
        options.mode = sl::DLSSGMode::eOn;
        options.numFramesToGenerate = multiplier - 1;
        // The scene and the text above it move apart, see er_sl_inputs.
        options.enableUserInterfaceRecomposition = sl::Boolean::eTrue;
    }
    return ok("Frame Generation options", s->options(s->viewport, options));
}

extern "C" void er_sl_release(Session* s) {
    ok("Frame Generation release", s->release(fg, s->viewport));
}

extern "C" bool er_sl_reflex(Session* s, uint32_t mode) {
    sl::ReflexOptions options{};
    if (mode == 1) options.mode = sl::ReflexMode::eLowLatency;
    if (mode == 2) options.mode = sl::ReflexMode::eLowLatencyWithBoost;
    return ok("Reflex options", s->reflexOptions(options));
}

extern "C" bool er_sl_sleep(Session* s) {
    // One sleep across non-blocking acquire retries. But a frame that has its
    // camera and was never shown is lost, for no other one may take its token.
    if (s->frame && !s->told) return true;
    s->told = false;
    if (!ok("frame token", s->token(s->frame, nullptr)) || !s->frame) return false;
    return !s->sleep || ok("Reflex sleep", s->sleep(*s->frame));
}

extern "C" bool er_sl_mark(Session* s, uint32_t marker) {
    return s->frame && ok("PCL marker", s->marker(static_cast<sl::PCLMarker>(marker), *s->frame));
}

extern "C" uint32_t er_sl_message(const MSG* msg) {
    return msg->message;
}

extern "C" bool er_sl_post_present(Session* s, uint32_t* count) {
    s->frame = nullptr;
    s->told = false;
    if (!count) return true;
    sl::DLSSGState state{};
    if (!ok("Frame Generation present", s->state(s->viewport, state, nullptr))) return false;
    *count = state.numFramesActuallyPresented;
    if (state.status != sl::DLSSGStatus::eOk) {
        std::fprintf(stderr, "Streamline Frame Generation status 0x%x\n", unsigned(state.status));
        return false;
    }
    return true;
}

// The guides are depth, motion, the scene without its text and the share of
// it that the text covers.
extern "C" bool er_sl_inputs(Session* s, VkCommandBuffer cmd, const Camera& camera,
                             const Guide* guides, const uint32_t* rect) {
    if (!s->frame) return false;
    sl::Constants c{};
    static_assert(sizeof(c.cameraViewToClip) == sizeof(camera.projection));
    std::memcpy(&c.cameraViewToClip, camera.projection, sizeof(camera.projection));
    std::memcpy(&c.clipToCameraView, camera.inverse, sizeof(camera.inverse));
    std::memcpy(&c.clipToPrevClip, camera.currentToLast, sizeof(camera.currentToLast));
    std::memcpy(&c.prevClipToClip, camera.lastToCurrent, sizeof(camera.lastToCurrent));
    auto vector = [](const float* p) { return sl::float3{p[0], p[1], p[2]}; };
    c.cameraPos = vector(camera.eye);
    c.cameraUp = vector(camera.up);
    c.cameraRight = vector(camera.right);
    c.cameraFwd = vector(camera.forward);
    c.cameraNear = camera.nearZ;
    c.cameraFar = camera.farZ;
    c.cameraFOV = camera.verticalFov;
    c.cameraAspectRatio = camera.aspect;
    c.cameraPinholeOffset = {0.f, 0.f};
    c.jitterOffset = {camera.jitter[0], camera.jitter[1]};
    c.mvecScale = {1.f / guides[0].width, 1.f / guides[0].height};
    c.depthInverted = sl::Boolean::eTrue;
    c.cameraMotionIncluded = sl::Boolean::eTrue;
    c.motionVectors3D = sl::Boolean::eFalse;
    c.reset = camera.reset ? sl::Boolean::eTrue : sl::Boolean::eFalse;
    if (!ok("camera constants", s->constants(c, *s->frame, s->viewport))) return false;
    s->told = true;
    auto depth = texture(guides[0]);
    auto motion = texture(guides[1]);
    auto scene = texture(guides[2]);
    auto cover = texture(guides[3]);
    const sl::Extent region{rect[1], rect[0], rect[2], rect[3]};
    const sl::Extent render{0, 0, depth.width, depth.height};
    const sl::Extent shown{0, 0, scene.width, scene.height};
    constexpr auto life = sl::ResourceLifecycle::eValidUntilPresent;
    const sl::ResourceTag tags[]{
        {&depth, sl::kBufferTypeDepth, life, &render},
        {&motion, sl::kBufferTypeMotionVectors, life, &render},
        {&scene, sl::kBufferTypeHUDLessColor, life, &shown},
        {&cover, sl::kBufferTypeUIAlpha, life, &shown},
        {nullptr, sl::kBufferTypeBackbuffer, life, &region},
    };
    return ok("frame tags", s->tag(*s->frame, s->viewport, tags,
                                   static_cast<uint32_t>(std::size(tags)), cmd));
}

extern "C" void er_sl_shutdown(Session* s) {
    if (s->initialized) {
        ok("shutdown", s->shutdown());
        s->initialized = false;
    }
}

// Keep the dispatch table mapped until vkDestroyDevice / vkDestroyInstance.
extern "C" void er_sl_close(Session* s) {
    delete s;
}
