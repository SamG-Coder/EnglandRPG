// Scoped to command buffers named by sl.dlss_g, never engine passes or SR.
// Object labels also let us distinguish a brand-new output from one that
// already contains an interpolated frame. Forget handles before driver reuse.
struct GenerationCommands {
    std::mutex mutex;
    std::unordered_set<VkCommandBuffer> generation;
    std::unordered_set<VkImage> fresh;
    std::atomic_uint transitions{}, clears{}, copies{}, fills{};

    bool tracks(VkCommandBuffer cmd) {
        if (!enabled) return false;
        std::lock_guard lock(mutex);
        return generation.count(cmd) != 0;
    }

    void close() {
        if (transitions || clears || copies || fills) {
            std::fprintf(stdout, "DLSS-G synchronization    %u initial layouts    %u clears    %u copies    %u fills\n",
                         transitions.load(), clears.load(), copies.load(), fills.load());
        }
        generation.clear();
        fresh.clear();
    }
} commands;

void VKAPI_CALL freeCommands(VkDevice device, VkCommandPool pool, uint32_t count,
                             const VkCommandBuffer* handles) {
    {
        std::lock_guard lock(commands.mutex);
        for (uint32_t i = 0; i < count; ++i) commands.generation.erase(handles[i]);
    }
    vk.freeCommands(device, pool, count, handles);
}

void VKAPI_CALL destroyImage(VkDevice device, VkImage image, const VkAllocationCallbacks* allocator) {
    {
        std::lock_guard lock(commands.mutex);
        commands.fresh.erase(image);
    }
    vk.destroyImage(device, image, allocator);
}

void VKAPI_CALL barrier(VkCommandBuffer cmd, VkPipelineStageFlags src, VkPipelineStageFlags dst,
                        VkDependencyFlags dependency, uint32_t memoryCount, const VkMemoryBarrier* memory,
                        uint32_t bufferCount, const VkBufferMemoryBarrier* buffers,
                        uint32_t count, const VkImageMemoryBarrier* images) {
    std::vector<VkImageMemoryBarrier> corrected;
    if (enabled && count) {
        std::lock_guard lock(commands.mutex);
        if (!commands.fresh.empty() && commands.generation.count(cmd)) {
            for (uint32_t i = 0; i < count; ++i) {
                // A new SDK output was never a transfer source. Discard its
                // undefined contents on the first transition into a write.
                const auto& b = images[i];
                if (!commands.fresh.erase(b.image)) continue;
                if (b.oldLayout != VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL ||
                    (b.newLayout != VK_IMAGE_LAYOUT_GENERAL &&
                     b.newLayout != VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL)) continue;
                if (corrected.empty()) corrected.assign(images, images + count);
                corrected[i].oldLayout = VK_IMAGE_LAYOUT_UNDEFINED;
                corrected[i].srcAccessMask = 0;
                ++commands.transitions;
            }
        }
    }
    vk.barrier(cmd, src, dst, dependency, memoryCount, memory, bufferCount, buffers, count,
               corrected.empty() ? images : corrected.data());
}

// This version transitions images for COMPUTE_SHADER and immediately uses
// transfer commands on them. Order both sides of each transfer. A barrier
// only between the copy and the next dispatch would miss its input hazard.
template<typename F>
void transfer(VkCommandBuffer cmd, std::atomic_uint& counter, F record) {
    if (!commands.tracks(cmd)) {
        record();
        return;
    }
    ++counter;
    constexpr VkAccessFlags access = VK_ACCESS_TRANSFER_READ_BIT | VK_ACCESS_TRANSFER_WRITE_BIT;
    const VkMemoryBarrier before{VK_STRUCTURE_TYPE_MEMORY_BARRIER, nullptr, VK_ACCESS_MEMORY_WRITE_BIT, access};
    vk.barrier(cmd, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT,
               0, 1, &before, 0, nullptr, 0, nullptr);
    record();
    const VkMemoryBarrier after{VK_STRUCTURE_TYPE_MEMORY_BARRIER, nullptr, access,
                                VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT};
    vk.barrier(cmd, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,
               0, 1, &after, 0, nullptr, 0, nullptr);
}

void VKAPI_CALL clearImage(VkCommandBuffer cmd, VkImage image, VkImageLayout layout,
                           const VkClearColorValue* value, uint32_t count, const VkImageSubresourceRange* ranges) {
    transfer(cmd, commands.clears, [&] { vk.clear(cmd, image, layout, value, count, ranges); });
}

void VKAPI_CALL copyImage(VkCommandBuffer cmd, VkImage src, VkImageLayout from, VkImage dst,
                          VkImageLayout to, uint32_t count, const VkImageCopy* copies) {
    transfer(cmd, commands.copies, [&] { vk.copy(cmd, src, from, dst, to, count, copies); });
}

void VKAPI_CALL fillBuffer(VkCommandBuffer cmd, VkBuffer buffer, VkDeviceSize offset,
                           VkDeviceSize size, uint32_t value) {
    transfer(cmd, commands.fills, [&] { vk.fill(cmd, buffer, offset, size, value); });
}
