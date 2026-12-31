// Adapted from SmartImposter, native/dlss_shim.cpp. See SmartImposter-LICENSE.txt.
// NVIDIA Super Resolution, DLAA and Ray Reconstruction on Vulkan.
//
// The NGX headers are C++ (overloads, default arguments) with the parameter plumbing in inline
// helpers, so they cannot be called from Rust directly. This file is only compiled when the
// DLSS SDK is found (build.rs, DLSS_SDK=<path to the SDK root with include/ and lib/>). The SDK
// and the nvngx_dlss.dll runtime are NVIDIA's and are not part of this repository.

#include "ngx_image.h"
#include <cstring>
#include "nvsdk_ngx_helpers_dlssd_vk.h"

namespace {
NVSDK_NGX_Parameter* g_params = nullptr;
NVSDK_NGX_Handle* g_feature = nullptr;
VkDevice g_device = VK_NULL_HANDLE;
bool g_init = false;

// NGX 310.9.16 transitions two private RR-F images for shader writes and
// immediately clears them. A clear is a transfer write. Supply the missing
// dependency at the actual command through NGX's Vulkan dispatch callbacks.
// A barrier outside Evaluate would be too early or too late.
PFN_vkGetDeviceProcAddr deviceProc = nullptr;
PFN_vkGetInstanceProcAddr instanceProc = nullptr;
PFN_vkCmdPipelineBarrier pipelineBarrier = nullptr;
PFN_vkCmdClearColorImage clearColor = nullptr;

VKAPI_ATTR void VKAPI_CALL clearAfterTransition(VkCommandBuffer cb, VkImage image, VkImageLayout layout,
    const VkClearColorValue* value, uint32_t count, const VkImageSubresourceRange* ranges) {
    VkMemoryBarrier dependency{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    dependency.srcAccessMask = VK_ACCESS_MEMORY_WRITE_BIT;
    dependency.dstAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
    pipelineBarrier(cb, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT,
                    0, 1, &dependency, 0, nullptr, 0, nullptr);
    clearColor(cb, image, layout, value, count, ranges);
}

VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL ngxDeviceProc(VkDevice dev, const char* name) {
    if (std::strcmp(name, "vkCmdClearColorImage") == 0)
        return reinterpret_cast<PFN_vkVoidFunction>(clearAfterTransition);
    return deviceProc(dev, name);
}

VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL ngxInstanceProc(VkInstance instance, const char* name) {
    if (std::strcmp(name, "vkGetDeviceProcAddr") == 0)
        return reinterpret_cast<PFN_vkVoidFunction>(ngxDeviceProc);
    if (std::strcmp(name, "vkCmdClearColorImage") == 0)
        return reinterpret_cast<PFN_vkVoidFunction>(clearAfterTransition);
    return instanceProc(instance, name);
}

// Random project id for this engine (NGX_ENGINE_TYPE_CUSTOM requires a GUID-style id).
const char* kProjectId = "354e3c4a-afd3-44ed-b890-446f23910409";
}

struct ErDlssEval {
    ErImage color;        // scene-linear HDR at input resolution
    ErImage output;       // reconstructed HDR at display resolution
    ErImage depth;        // reverse Z, 1 at the near plane and 0 at infinity
    ErImage motion;       // previous minus current, unjittered input pixels
    float jitter_x;       // sub-pixel offset of this frame's samples, render pixels
    float jitter_y;
    uint32_t render_w;
    uint32_t render_h;
    int32_t reset;
    float frame_time_ms;
    const ErImage* ray;   // diffuse, specular, normals/roughness, reflected motion
};

extern "C" {

// Instance / device extensions NGX needs (call before creating the Vulkan instance/device).
int er_dlss_required_extensions(uint32_t* inst_count, const char*** inst_exts, uint32_t* dev_count, const char*** dev_exts) {
    unsigned ic = 0, dc = 0;
    NVSDK_NGX_Result r = NVSDK_NGX_VULKAN_RequiredExtensions(&ic, inst_exts, &dc, dev_exts);
    *inst_count = ic;
    *dev_count = dc;
    return NVSDK_NGX_SUCCEED(r) ? 0 : (int)r;
}

// Initialise NGX and check that Super Resolution is available. dll_dir is searched for
// nvngx_dlss.dll (besides the executable's folder); data_dir receives NGX logs.
// Returns 0 when DLSS Super Resolution can be used, otherwise an NGX result code (or -2: not available).
int er_dlss_init(VkInstance instance, VkPhysicalDevice pd, VkDevice device, PFN_vkGetInstanceProcAddr gipa,
                 PFN_vkGetDeviceProcAddr gdpa, const wchar_t* dll_dir, const wchar_t* data_dir, bool guard_clears,
                 const wchar_t* neural_dir) {
    if (guard_clears) {
        deviceProc = gdpa;
        instanceProc = gipa;
        pipelineBarrier = reinterpret_cast<PFN_vkCmdPipelineBarrier>(gdpa(device, "vkCmdPipelineBarrier"));
        clearColor = reinterpret_cast<PFN_vkCmdClearColorImage>(gdpa(device, "vkCmdClearColorImage"));
        if (!pipelineBarrier || !clearColor) return -5;
        gdpa = ngxDeviceProc;
        gipa = ngxInstanceProc;
    }
    NVSDK_NGX_FeatureCommonInfo info;
    std::memset(&info, 0, sizeof(info));
    const wchar_t* paths[] = {dll_dir, neural_dir};
    info.PathListInfo.Path = paths;
    info.PathListInfo.Length = neural_dir ? 2 : 1;
    info.LoggingInfo.MinimumLoggingLevel = NVSDK_NGX_LOGGING_LEVEL_OFF;
    NVSDK_NGX_Result r = NVSDK_NGX_VULKAN_Init_with_ProjectID(kProjectId, NVSDK_NGX_ENGINE_TYPE_CUSTOM, "1.0", data_dir, instance, pd,
                                                              device, gipa, gdpa, &info, NVSDK_NGX_Version_API);
    if (NVSDK_NGX_FAILED(r)) return (int)r;
    g_init = true;
    g_device = device;
    r = NVSDK_NGX_VULKAN_GetCapabilityParameters(&g_params);
    if (NVSDK_NGX_FAILED(r)) return (int)r;
    int available = 0;
    NVSDK_NGX_Parameter_GetI(g_params, NVSDK_NGX_Parameter_SuperSampling_Available, &available);
    return available ? 0 : -2;
}

bool er_dlss_supports_rr() {
    int available = 0;
    return g_params && NVSDK_NGX_SUCCEED(NVSDK_NGX_Parameter_GetI(g_params,
        NVSDK_NGX_Parameter_SuperSamplingDenoising_Available, &available)) && available;
}

// Order is shared with nvidia::ScaleMode. The model hint is scoped to
// the active input ratio. A driver profile can override a requested model.
struct ErProfile {
    NVSDK_NGX_PerfQuality_Value quality;
    const char* sr;
    const char* rr;
};

#define PROFILE(q, k) { NVSDK_NGX_PerfQuality_Value_##q, NVSDK_NGX_Parameter_DLSS_Hint_Render_Preset_##k, NVSDK_NGX_Parameter_RayReconstruction_Hint_Render_Preset_##k }
static constexpr ErProfile profiles[] = {
    PROFILE(MaxQuality, Quality),
    PROFILE(Balanced, Balanced),
    PROFILE(MaxPerf, Performance),
    PROFILE(UltraPerformance, UltraPerformance),
    PROFILE(DLAA, DLAA),
};
#undef PROFILE

int er_dlss_create(VkCommandBuffer cb, uint32_t render_w, uint32_t render_h,
                   uint32_t out_w, uint32_t out_h, uint32_t mode, uint32_t model, uint32_t ray) {
    if (!g_params || g_feature || mode >= sizeof(profiles)/sizeof(profiles[0])) return -1;
    const auto& profile = profiles[mode];
    const bool rr = ray != 0;
    int available = 0;
    const auto enabled = rr ? NVSDK_NGX_Parameter_SuperSamplingDenoising_Available : NVSDK_NGX_Parameter_SuperSampling_Available;
    NVSDK_NGX_Parameter_GetI(g_params, enabled, &available);
    if (!available) return -2;

    const auto hintKey = rr ? profile.rr : profile.sr;
    const unsigned int preset = rr ? (ray == 1 ? 0 : ray) : model;
    NVSDK_NGX_Parameter_SetUI(g_params, hintKey, preset);
    constexpr int flags = NVSDK_NGX_DLSS_Feature_Flags_IsHDR |
                          NVSDK_NGX_DLSS_Feature_Flags_MVLowRes |
                          NVSDK_NGX_DLSS_Feature_Flags_DepthInverted |
                          NVSDK_NGX_DLSS_Feature_Flags_AutoExposure;
    NVSDK_NGX_Result r;
    if (rr) {
        NVSDK_NGX_DLSSD_Create_Params p{};
        p.InDenoiseMode = NVSDK_NGX_DLSS_Denoise_Mode_DLUnified;
        p.InRoughnessMode = NVSDK_NGX_DLSS_Roughness_Mode_Packed;
        p.InUseHWDepth = NVSDK_NGX_DLSS_Depth_Type_HW;
        p.InWidth = render_w;
        p.InHeight = render_h;
        p.InTargetWidth = out_w;
        p.InTargetHeight = out_h;
        p.InPerfQualityValue = profile.quality;
        p.InFeatureCreateFlags = flags;
        r = NGX_VULKAN_CREATE_DLSSD_EXT1(g_device, cb, 1, 1, &g_feature, g_params, &p);
    } else {
        NVSDK_NGX_DLSS_Create_Params p{};
        p.Feature.InWidth = render_w;
        p.Feature.InHeight = render_h;
        p.Feature.InTargetWidth = out_w;
        p.Feature.InTargetHeight = out_h;
        p.Feature.InPerfQualityValue = profile.quality;
        p.InFeatureCreateFlags = flags;
        r = NGX_VULKAN_CREATE_DLSS_EXT1(g_device, cb, 1, 1, &g_feature, g_params, &p);
    }
    if (NVSDK_NGX_FAILED(r)) return (int)r;
    unsigned int hint = 0;
    int quality = -1;
    r = NVSDK_NGX_Parameter_GetUI(g_params, hintKey, &hint);
    // Automatic selection may resolve to a concrete preset during creation.
    if (preset && (NVSDK_NGX_FAILED(r) || hint != preset)) return -3;
    r = NVSDK_NGX_Parameter_GetI(g_params, NVSDK_NGX_Parameter_PerfQualityValue, &quality);
    return NVSDK_NGX_SUCCEED(r) && quality == profile.quality ? 0 : -4;
}

int er_dlss_evaluate(VkCommandBuffer cb, const ErDlssEval* e) {
    if (!g_feature) return -1;
    auto color = res(e->color, false), output = res(e->output, true);
    auto depth = res(e->depth, false), motion = res(e->motion, false);
    auto guides = [&](auto& p) {
        p.pInDepth = &depth;
        p.pInMotionVectors = &motion;
        p.InJitterOffsetX = e->jitter_x;
        p.InJitterOffsetY = e->jitter_y;
        p.InRenderSubrectDimensions.Width = e->render_w;
        p.InRenderSubrectDimensions.Height = e->render_h;
        p.InReset = e->reset;
        p.InMVScaleX = 1.0f;
        p.InMVScaleY = 1.0f;
        p.InPreExposure = 1.0f;
        p.InExposureScale = 1.0f;
        p.InFrameTimeDeltaInMsec = e->frame_time_ms;
    };
    NVSDK_NGX_Result r;
    if (e->ray) {
        auto diffuse = res(e->ray[0], false), specular = res(e->ray[1], false);
        auto normals = res(e->ray[2], false), reflections = res(e->ray[3], false);
        NVSDK_NGX_VK_DLSSD_Eval_Params p{};
        guides(p);
        p.pInColor = &color;
        p.pInOutput = &output;
        p.pInNormals = &normals;
        p.pInDiffuseAlbedo = &diffuse;
        p.pInSpecularAlbedo = &specular;
        p.pInMotionVectorsReflections = &reflections;
        r = NGX_VULKAN_EVALUATE_DLSSD_EXT(cb, g_feature, g_params, &p);
    } else {
        NVSDK_NGX_VK_DLSS_Eval_Params p{};
        guides(p);
        p.Feature.pInColor = &color;
        p.Feature.pInOutput = &output;
        r = NGX_VULKAN_EVALUATE_DLSS_EXT(cb, g_feature, g_params, &p);
    }
    return NVSDK_NGX_SUCCEED(r) ? 0 : (int)r;
}

void er_dlss_shutdown(void) {
    if (g_feature) NVSDK_NGX_VULKAN_ReleaseFeature(g_feature);
    g_feature = nullptr;
    if (g_params) NVSDK_NGX_VULKAN_DestroyParameters(g_params);
    g_params = nullptr;
    if (g_init) NVSDK_NGX_VULKAN_Shutdown1(g_device);
    g_init = false;
    g_device = VK_NULL_HANDLE;
}

} // extern "C"
