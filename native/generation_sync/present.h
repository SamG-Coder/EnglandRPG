// Streamline 2.14's pacer independently rotates binary wait semaphores.
// Reuse requires retirement by the presentation engine, not just completion
// of the rendering submission. Present fences avoid stalling the entire GPU.
struct PresentLease {
    VkFence fence{};
    VkSwapchainKHR pending{};

    VkResult retire() {
        if (!pending) return VK_SUCCESS;
        const auto status = vk.wait(vk.device, 1, &fence, VK_TRUE, UINT64_MAX);
        if (status != VK_SUCCESS) return status;
        pending = {};
        return vk.reset(vk.device, 1, &fence);
    }

    void close() {
        if (fence) {
            retire();
            vk.destroyFence(vk.device, fence, nullptr);
            fence = {};
        }
    }
};

struct Pacer {
    std::mutex mutex;
    std::unordered_map<VkSemaphore, PresentLease> release;
    unsigned presentations{}, reuses{};

    VkResult beforeSignal(VkSemaphore semaphore) {
        const auto it = release.find(semaphore);
        if (it == release.end() || !it->second.pending) return VK_SUCCESS;
        const auto status = it->second.retire();
        if (status == VK_SUCCESS) ++reuses;
        return status;
    }

    void close() {
        if (presentations) {
            std::fprintf(stdout, "DLSS-G pacer    %u fenced presents    %u semaphore reuses\n",
                         presentations, reuses);
        }
        for (auto& entry : release) entry.second.close();
        release.clear();
    }
} pacer;

VkResult VKAPI_CALL submit(VkQueue queue, uint32_t count, const VkSubmitInfo2* info, VkFence fence) {
    if (enabled) {
        std::lock_guard lock(pacer.mutex);
        for (uint32_t i = 0; i < count; ++i) {
            for (uint32_t j = 0; j < info[i].signalSemaphoreInfoCount; ++j) {
                const auto status = pacer.beforeSignal(info[i].pSignalSemaphoreInfos[j].semaphore);
                if (status != VK_SUCCESS) return status;
            }
        }
    }
    return vk.submit(queue, count, info, fence);
}

// Streamline uses the original entry point when the device was created
// without synchronization2, e.g. when opacity micromaps are unavailable.
VkResult VKAPI_CALL legacySubmit(VkQueue queue, uint32_t count, const VkSubmitInfo* info, VkFence fence) {
    if (enabled) {
        std::lock_guard lock(pacer.mutex);
        for (uint32_t i = 0; i < count; ++i) {
            for (uint32_t j = 0; j < info[i].signalSemaphoreCount; ++j) {
                const auto status = pacer.beforeSignal(info[i].pSignalSemaphores[j]);
                if (status != VK_SUCCESS) return status;
            }
        }
    }
    return vk.legacySubmit(queue, count, info, fence);
}

VkResult VKAPI_CALL present(VkQueue queue, const VkPresentInfoKHR* info) {
    if (!enabled) return vk.present(queue, info);
    std::lock_guard lock(pacer.mutex);
    if (info->swapchainCount != 1 || info->waitSemaphoreCount != 1) return vk.present(queue, info);
    auto it = pacer.release.find(info->pWaitSemaphores[0]);
    if (it == pacer.release.end()) return vk.present(queue, info);
    for (auto p = static_cast<const VkBaseInStructure*>(info->pNext); p; p = p->pNext) {
        if (p->sType == VK_STRUCTURE_TYPE_SWAPCHAIN_PRESENT_FENCE_INFO_EXT)
            return vk.present(queue, info);
    }
    auto& lease = it->second;
    if (!lease.fence) {
        const VkFenceCreateInfo create{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO, nullptr, 0};
        const auto result = vk.createFence(vk.device, &create, nullptr, &lease.fence);
        if (result != VK_SUCCESS) return result;
    }
    if (const auto result = lease.retire(); result != VK_SUCCESS) return result;
    VkSwapchainPresentFenceInfoEXT retire{VK_STRUCTURE_TYPE_SWAPCHAIN_PRESENT_FENCE_INFO_EXT,
                                        info->pNext, 1, &lease.fence};
    auto request = *info;
    request.pNext = &retire;
    const auto status = vk.present(queue, &request);
    // KHR presentation still enqueues the wait for a rejected surface or
    // retired swapchain, unlike host allocation failures or device loss.
    if (status == VK_SUCCESS || status == VK_SUBOPTIMAL_KHR ||
        status == VK_ERROR_OUT_OF_DATE_KHR || status == VK_ERROR_SURFACE_LOST_KHR ||
        status == VK_ERROR_FULL_SCREEN_EXCLUSIVE_MODE_LOST_EXT) {
        lease.pending = info->pSwapchains[0];
        ++pacer.presentations;
    }
    return status;
}

// Reflex markers on the SDK's generation thread and presents on the pacer
// thread both require exclusive host access to the same real swapchain.
void VKAPI_CALL setMarker(VkDevice device, VkSwapchainKHR swapchain, const VkSetLatencyMarkerInfoNV* info) {
    if (!enabled) return vk.marker(device, swapchain, info);
    std::lock_guard lock(pacer.mutex);
    vk.marker(device, swapchain, info);
}

void VKAPI_CALL destroySwapchain(VkDevice device, VkSwapchainKHR swapchain, const VkAllocationCallbacks* allocator) {
    std::lock_guard lock(pacer.mutex);
    for (auto& entry : pacer.release) {
        if (entry.second.pending == swapchain) entry.second.close();
    }
    vk.destroySwapchain(device, swapchain, allocator);
}

void VKAPI_CALL destroySemaphore(VkDevice device, VkSemaphore semaphore, const VkAllocationCallbacks* allocator) {
    {
        std::lock_guard lock(pacer.mutex);
        if (auto it = pacer.release.find(semaphore); it != pacer.release.end()) {
            it->second.close();
            pacer.release.erase(it);
        }
    }
    vk.destroySemaphore(device, semaphore, allocator);
}
