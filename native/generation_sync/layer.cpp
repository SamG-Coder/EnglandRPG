// Private explicit Vulkan layer for EnglandRPG's single presentation device.
// The application enables it only for the affected, signed Streamline build.
// All commands, including extra dependencies, continue through the validation
// layer and driver. No validation settings, API results or logs are filtered.
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>
#include <vulkan/vk_layer.h>
#include <atomic>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace {
struct Dispatch {
    VkInstance instance{};
    VkDevice device{};
    PFN_vkGetInstanceProcAddr instanceProc{};
    PFN_GetPhysicalDeviceProcAddr physicalProc{};
    PFN_vkGetDeviceProcAddr deviceProc{};
    PFN_vkDestroyInstance destroyInstance{};
    PFN_vkDestroyDevice destroyDevice{};
    PFN_vkSetDebugUtilsObjectNameEXT name{};
    PFN_vkFreeCommandBuffers freeCommands{};
    PFN_vkDestroyImage destroyImage{};
    PFN_vkCmdPipelineBarrier barrier{};
    PFN_vkCmdClearColorImage clear{};
    PFN_vkCmdCopyImage copy{};
    PFN_vkCmdFillBuffer fill{};
    PFN_vkQueueSubmit legacySubmit{};
    PFN_vkQueueSubmit2 submit{};
    PFN_vkQueuePresentKHR present{};
    PFN_vkSetLatencyMarkerNV marker{};
    PFN_vkDestroySwapchainKHR destroySwapchain{};
    PFN_vkDestroySemaphore destroySemaphore{};
    PFN_vkCreateFence createFence{};
    PFN_vkDestroyFence destroyFence{};
    PFN_vkWaitForFences wait{};
    PFN_vkResetFences reset{};
} vk;

std::atomic<bool> enabled{false};

#include "commands.h"
#include "present.h"

VkResult VKAPI_CALL name(VkDevice device, const VkDebugUtilsObjectNameInfoEXT* info) {
    const auto result = vk.name(device, info);
    if (result != VK_SUCCESS || !info->pObjectName) return result;
    const std::string_view label(info->pObjectName);
    const auto id = info->objectHandle;
    if (info->objectType == VK_OBJECT_TYPE_COMMAND_BUFFER &&
        label == "nv.sl.dlss_g.cmdCtx.dlssg.command-buffer") {
        std::lock_guard lock(commands.mutex);
        commands.generation.insert(reinterpret_cast<VkCommandBuffer>(id));
    } else if (info->objectType == VK_OBJECT_TYPE_IMAGE &&
               label.find("nv.sl.dlss_g.clone.dlfg-output_") == 0) {
        std::lock_guard lock(commands.mutex);
        commands.fresh.insert(reinterpret_cast<VkImage>(id));
    } else if (info->objectType == VK_OBJECT_TYPE_SEMAPHORE &&
               label == "nv.sl.dlss_g.cmdCtx.pacer.present-semaphore") {
        std::lock_guard lock(pacer.mutex);
        pacer.release.try_emplace(reinterpret_cast<VkSemaphore>(id));
    }
    return result;
}

template<typename T>
T* link(const void* next, VkStructureType type) {
    for (auto p = static_cast<const VkBaseInStructure*>(next); p; p = p->pNext) {
        if (p->sType != type) continue;
        auto info = reinterpret_cast<T*>(const_cast<VkBaseInStructure*>(p));
        if (info->function == VK_LAYER_LINK_INFO) return info;
    }
    return nullptr;
}

VkResult VKAPI_CALL createInstance(const VkInstanceCreateInfo* info,
                                   const VkAllocationCallbacks* allocator, VkInstance* instance) {
    auto layer = link<VkLayerInstanceCreateInfo>(info->pNext, VK_STRUCTURE_TYPE_LOADER_INSTANCE_CREATE_INFO);
    if (!layer || vk.instance || !info->pApplicationInfo || !info->pApplicationInfo->pApplicationName ||
        std::strcmp(info->pApplicationInfo->pApplicationName, "EnglandRPG") != 0)
        return VK_ERROR_INITIALIZATION_FAILED;
    const auto next = layer->u.pLayerInfo;
    layer->u.pLayerInfo = next->pNext;
    vk.instanceProc = next->pfnNextGetInstanceProcAddr;
    vk.physicalProc = next->pfnNextGetPhysicalDeviceProcAddr;
    auto create = reinterpret_cast<PFN_vkCreateInstance>(vk.instanceProc(nullptr, "vkCreateInstance"));
    const auto result = create(info, allocator, instance);
    if (result == VK_SUCCESS) {
        vk.instance = *instance;
        vk.destroyInstance = reinterpret_cast<PFN_vkDestroyInstance>(vk.instanceProc(*instance, "vkDestroyInstance"));
    }
    return result;
}

void VKAPI_CALL destroyInstance(VkInstance instance, const VkAllocationCallbacks* allocator) {
    vk.destroyInstance(instance, allocator);
    vk = {};
}

VkResult VKAPI_CALL createDevice(VkPhysicalDevice physical, const VkDeviceCreateInfo* info,
                                 const VkAllocationCallbacks* allocator, VkDevice* device) {
    auto layer = link<VkLayerDeviceCreateInfo>(info->pNext, VK_STRUCTURE_TYPE_LOADER_DEVICE_CREATE_INFO);
    if (!layer || vk.device) return VK_ERROR_INITIALIZATION_FAILED;
    const auto next = layer->u.pLayerInfo;
    layer->u.pLayerInfo = next->pNext;
    vk.deviceProc = next->pfnNextGetDeviceProcAddr;
    auto create = reinterpret_cast<PFN_vkCreateDevice>(next->pfnNextGetInstanceProcAddr(vk.instance, "vkCreateDevice"));
    const auto result = create(physical, info, allocator, device);
    if (result != VK_SUCCESS) return result;
    vk.device = *device;
#define BIND(field, function) vk.field = reinterpret_cast<PFN_##function>(vk.deviceProc(*device, #function))
    BIND(destroyDevice, vkDestroyDevice);
    BIND(name, vkSetDebugUtilsObjectNameEXT);
    BIND(freeCommands, vkFreeCommandBuffers);
    BIND(destroyImage, vkDestroyImage);
    BIND(barrier, vkCmdPipelineBarrier);
    BIND(clear, vkCmdClearColorImage);
    BIND(copy, vkCmdCopyImage);
    BIND(fill, vkCmdFillBuffer);
    BIND(legacySubmit, vkQueueSubmit);
    BIND(submit, vkQueueSubmit2);
    if (!vk.submit) BIND(submit, vkQueueSubmit2KHR);
    BIND(present, vkQueuePresentKHR);
    BIND(marker, vkSetLatencyMarkerNV);
    BIND(destroySwapchain, vkDestroySwapchainKHR);
    BIND(destroySemaphore, vkDestroySemaphore);
    BIND(createFence, vkCreateFence);
    BIND(destroyFence, vkDestroyFence);
    BIND(wait, vkWaitForFences);
    BIND(reset, vkResetFences);
#undef BIND
    return VK_SUCCESS;
}

void VKAPI_CALL destroyDevice(VkDevice device, const VkAllocationCallbacks* allocator) {
    enabled = false;
    pacer.close();
    commands.close();
    vk.destroyDevice(device, allocator);
    vk.device = nullptr;
}

PFN_vkVoidFunction VKAPI_CALL deviceProc(VkDevice device, const char* key);

PFN_vkVoidFunction deviceHook(const char* key) {
#define HOOK(api, fn) if (std::strcmp(key, #api) == 0) return reinterpret_cast<PFN_vkVoidFunction>(static_cast<PFN_##api>(fn))
    HOOK(vkGetDeviceProcAddr, deviceProc);
    HOOK(vkDestroyDevice, destroyDevice);
    HOOK(vkSetDebugUtilsObjectNameEXT, name);
    HOOK(vkFreeCommandBuffers, freeCommands);
    HOOK(vkDestroyImage, destroyImage);
    HOOK(vkCmdPipelineBarrier, barrier);
    HOOK(vkCmdClearColorImage, clearImage);
    HOOK(vkCmdCopyImage, copyImage);
    HOOK(vkCmdFillBuffer, fillBuffer);
    HOOK(vkQueueSubmit, legacySubmit);
    HOOK(vkQueueSubmit2, submit);
    HOOK(vkQueueSubmit2KHR, submit);
    HOOK(vkQueuePresentKHR, present);
    HOOK(vkSetLatencyMarkerNV, setMarker);
    HOOK(vkDestroySwapchainKHR, destroySwapchain);
    HOOK(vkDestroySemaphore, destroySemaphore);
    return nullptr;
}

PFN_vkVoidFunction VKAPI_CALL deviceProc(VkDevice device, const char* key) {
    const auto downstream = vk.deviceProc(device, key);
    if (downstream) {
        if (const auto hook = deviceHook(key)) return hook;
    }
    return downstream;
}

PFN_vkVoidFunction VKAPI_CALL instanceProc(VkInstance instance, const char* key) {
    HOOK(vkGetInstanceProcAddr, instanceProc);
    HOOK(vkCreateInstance, createInstance);
    HOOK(vkDestroyInstance, destroyInstance);
    HOOK(vkCreateDevice, createDevice);
    if (!vk.instanceProc) return nullptr;
    const auto downstream = vk.instanceProc(instance, key);
    if (downstream) {
        if (const auto hook = deviceHook(key)) return hook;
    }
    return downstream;
}
#undef HOOK

PFN_vkVoidFunction VKAPI_CALL physicalProc(VkInstance instance, const char* key) {
    return vk.physicalProc ? vk.physicalProc(instance, key) : nullptr;
}
} // namespace

extern "C" VKAPI_ATTR VkResult VKAPI_CALL
vkNegotiateLoaderLayerInterfaceVersion(VkNegotiateLayerInterface* version) {
    if (!version || version->loaderLayerInterfaceVersion < 2) return VK_ERROR_INITIALIZATION_FAILED;
    version->loaderLayerInterfaceVersion = 2;
    version->pfnGetInstanceProcAddr = instanceProc;
    version->pfnGetDeviceProcAddr = deviceProc;
    version->pfnGetPhysicalDeviceProcAddr = physicalProc;
    return VK_SUCCESS;
}

// Called by the owner after feature discovery, with no swapchain in flight.
extern "C" __declspec(dllexport) bool er_generation_sync_enabled(bool active) {
    if (!vk.device || !vk.name || !vk.legacySubmit || !vk.present) return false;
    enabled = active;
    return true;
}
