#pragma once
#include <vulkan/vulkan.h>
#include <cstdint>
#include "nvsdk_ngx_vk.h"
#include "nvsdk_ngx_helpers_vk.h"

struct ErImage {
    VkImage image;
    VkImageView view;
    VkFormat format;
    uint32_t width;
    uint32_t height;
};

inline NVSDK_NGX_Resource_VK res(const ErImage& i, bool rw) {
    VkImageSubresourceRange r = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
    return NVSDK_NGX_Create_ImageView_Resource_VK(i.view, i.image, r, i.format, i.width, i.height, rw);
}
