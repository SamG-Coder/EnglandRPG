// DLSS Neural Rendering runs on the HUD-free display signal. Its feature,
// parameters, guides and history are independent of Super Resolution.
#include "ngx_image.h"
#include <windows.h>
#include <memory>
#include <new>

namespace {
// The public NGX SDK still reserves this slot. Do not infer support from
// the enum or the file version. Require successful creation and evaluation.
constexpr auto neural = static_cast<NVSDK_NGX_Feature>(18);

struct Feature {
    NVSDK_NGX_Parameter* params = nullptr;
    NVSDK_NGX_Handle* handle = nullptr;

    ~Feature() {
        if (handle) NVSDK_NGX_VULKAN_ReleaseFeature(handle);
        if (params) NVSDK_NGX_VULKAN_DestroyParameters(params);
    }
};

struct Controls {
    uint32_t style, autoMask, reset;
    float intensity, tone, structure, skin;
};

struct Source {
    ErImage colour, output, depth, motion, mask;
};

// Resource objects must remain alive until EvaluateFeature returns.
void bind(NVSDK_NGX_Parameter* p, const char* name, NVSDK_NGX_Resource_VK& resource,
          const char* x, const char* y, const char* width, const char* height, const ErImage& image) {
    p->Set(name, static_cast<void*>(&resource));
    p->Set(x, 0u);
    p->Set(y, 0u);
    p->Set(width, image.width);
    p->Set(height, image.height);
}
} // namespace

extern "C" int er_neural_create(VkDevice device, VkCommandBuffer cb,
    uint32_t w, uint32_t h, uint32_t preset, const wchar_t* file, Feature** result) {
    *result = nullptr;
    std::unique_ptr<Feature> feature(new(std::nothrow) Feature());
    if (!feature) return -1;
    auto r = NVSDK_NGX_VULKAN_AllocateParameters(&feature->params);
    if (NVSDK_NGX_FAILED(r)) return int(r);
    auto p = feature->params;
    p->Set(NVSDK_NGX_Parameter_CreationNodeMask, 1u);
    p->Set(NVSDK_NGX_Parameter_VisibilityNodeMask, 1u);
    p->Set("DLSSNR.Width", w);
    p->Set("DLSSNR.Height", h);
    p->Set("DLSSNR.Hint.Render.Preset", preset);
    p->Set("DLSSNR.ScalingRatio", 1.f);
    r = NVSDK_NGX_VULKAN_CreateFeature1(device, cb, neural, p, &feature->handle);
    if (NVSDK_NGX_FAILED(r) || !feature->handle) return NVSDK_NGX_FAILED(r) ? int(r) : -2;
    // Refuse a silently substituted DLL (app directory, different NGX installation).
    const bool selected = GetModuleHandleW(file) != nullptr;
    *result = feature.release();
    return selected ? 0 : -3;
}

extern "C" int er_neural_evaluate(const Feature* feature, VkCommandBuffer cb,
    const Source* src, const Controls* params) {
    if (!feature || !feature->handle || !src || !params) return -1;
    auto p = feature->params;
    auto colour = res(src->colour, false), output = res(src->output, true);
    auto depth = res(src->depth, false), motion = res(src->motion, false);
    auto mask = res(src->mask, false);
#define NR_IMAGE(key, resource, image) \
    bind(p, "DLSSNR." key, resource, "DLSSNR." key "SubrectBaseX", "DLSSNR." key "SubrectBaseY", \
        "DLSSNR." key "SubrectWidth", "DLSSNR." key "SubrectHeight", image)
    NR_IMAGE("Color", colour, src->colour);
    NR_IMAGE("Output", output, src->output);
    NR_IMAGE("Depth", depth, src->depth);
    NR_IMAGE("MVec", motion, src->motion);
    if (src->mask.image) NR_IMAGE("ControlMask", mask, src->mask);
#undef NR_IMAGE
    p->Set("DLSSNR.Enabled", 1u);
    p->Set("DLSSNR.Reset", params->reset);
    p->Set("DLSSNR.DepthInverted", 1u);
    // Current to previous in unjittered pixels of the motion-vector input.
    p->Set("DLSSNR.MVecScaleX", 1.f);
    p->Set("DLSSNR.MVecScaleY", 1.f);
    p->Set("DLSSNR.Style", params->style);
    p->Set("DLSSNR.Intensity", params->intensity);
    p->Set("DLSSNR.LocalToneStrength", params->tone);
    p->Set("DLSSNR.LocalStructureStrength", params->structure);
    p->Set("DLSSNR.SkinStructureStrength", params->skin);
    p->Set("DLSSNR.UseAutoMask", params->autoMask);
    // All UI is composited afterwards. No distortion or HUD correction.
    p->Set("DLSSNR.UICorrection", 0u);
    auto r = NVSDK_NGX_VULKAN_EvaluateFeature(cb, feature->handle, p);
    return NVSDK_NGX_SUCCEED(r) ? 0 : int(r);
}

extern "C" void er_neural_destroy(Feature* feature) {
    delete feature;
}
