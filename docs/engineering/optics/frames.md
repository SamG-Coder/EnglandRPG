# Matched frames

[Optical controls](README.md) · [Moving reflection](reflection.md)

The native column shows the raw path estimate after display conversion. Each Cycles view uses the same geometry, camera, source and sample count. PNG clips bright values at display white. Use the linear measurements for highlights. Open an image at original size to inspect edges.

## Clear sphere

[Editable Blender control](../../../fixtures/optics/glass.blend) · [Measured values](reports/glass-check.json) · 448² at 4096 samples per pixel

| Phase | Native Vulkan | Cycles OptiX |
|---|---|---|
| 0.00 | ![Native glass at 0](captures/glass-n000.png) | ![Cycles glass at 0](captures/glass-p000.png) |
| 0.50 | ![Native glass at 0.5](captures/glass-n050.png) | ![Cycles glass at 0.5](captures/glass-p050.png) |
| 1.00 | ![Native glass at 1](captures/glass-n100.png) | ![Cycles glass at 1](captures/glass-p100.png) |
| 0.50 at 8192 samples | ![Native long paths](captures/glass-deep-native.png) | ![Independent Cycles repeat](captures/glass-deep-cycles.png) |

## Critical angle

[Editable Blender control](../../../fixtures/optics/prism.blend) · [Measured values](reports/prism-check.json) · 384² at 2048 samples per pixel

| Phase | Native Vulkan | Cycles OptiX |
|---|---|---|
| 0.00 | ![Native prism at 0](captures/prism-n000.png) | ![Cycles prism at 0](captures/prism-p000.png) |

## Absorbing slab

[Editable Blender control](../../../fixtures/optics/slab.blend) · [Measured values](reports/slab-check.json) · 128² at 2048 samples per pixel

| Phase | Native Vulkan | Cycles OptiX |
|---|---|---|
| 0.00 | ![Native slab at 0](captures/slab-n000.png) | ![Cycles slab at 0](captures/slab-p000.png) |
| 1.00 | ![Native slab at 1](captures/slab-n100.png) | ![Cycles slab at 1](captures/slab-p100.png) |

## Water enclosed in glass

[Editable Blender control](../../../fixtures/optics/stack.blend) · [Measured values](reports/stack-check.json) · 128² at 2048 samples per pixel

| Phase | Native Vulkan | Cycles OptiX |
|---|---|---|
| 0.00 | ![Native stack at 0](captures/stack-n000.png) | ![Cycles stack at 0](captures/stack-p000.png) |
| 1.00 | ![Native stack at 1](captures/stack-n100.png) | ![Cycles stack at 1](captures/stack-p100.png) |

## Roughness ladder

[Editable Blender control](../../../fixtures/optics/ggx.blend) · [Measured values](reports/ggx-check.json) · 384² at 2048 samples per pixel

| Phase | Native Vulkan | Cycles OptiX |
|---|---|---|
| 0.00 | ![Native ggx at 0](captures/ggx-n000.png) | ![Cycles ggx at 0](captures/ggx-p000.png) |
| 0.50 | ![Native ggx at 0.5](captures/ggx-n050.png) | ![Cycles ggx at 0.5](captures/ggx-p050.png) |
| 1.00 | ![Native ggx at 1](captures/ggx-n100.png) | ![Cycles ggx at 1](captures/ggx-p100.png) |

## Oblique reflection

[Editable Blender control](../../../fixtures/optics/grazing.blend) · [Measured values](reports/grazing-check.json) · 128² at 2048 samples per pixel

| Phase | Native Vulkan | Cycles OptiX |
|---|---|---|
| 0.00 | ![Native grazing at 0](captures/grazing-n000.png) | ![Cycles grazing at 0](captures/grazing-p000.png) |
| 0.50 | ![Native grazing at 0.5](captures/grazing-n050.png) | ![Cycles grazing at 0.5](captures/grazing-p050.png) |
| 1.00 | ![Native grazing at 1](captures/grazing-n100.png) | ![Cycles grazing at 1](captures/grazing-p100.png) |

## Near-hemispherical illumination

[Editable Blender control](../../../fixtures/optics/furnace.blend) · [Measured values](reports/furnace-check.json) · 128² at 4096 samples per pixel

| Phase | Native Vulkan | Cycles OptiX |
|---|---|---|
| 0.00 | ![Native furnace at 0](captures/furnace-n000.png) | ![Cycles furnace at 0](captures/furnace-p000.png) |
| 0.47 | ![Native furnace at 0.47](captures/furnace-n047.png) | ![Cycles furnace at 0.47](captures/furnace-p047.png) |
| 1.00 | ![Native furnace at 1](captures/furnace-n100.png) | ![Cycles furnace at 1](captures/furnace-p100.png) |

## Single leaf

[Editable Blender control](../../../fixtures/optics/sheet.blend) · [Measured values](reports/sheet-check.json) · 192² at 2048 samples per pixel

| Phase | Native Vulkan | Cycles OptiX |
|---|---|---|
| 0.00 | ![Native sheet at 0](captures/sheet-n000.png) | ![Cycles sheet at 0](captures/sheet-p000.png) |
| 1.00 | ![Native sheet at 1](captures/sheet-n100.png) | ![Cycles sheet at 1](captures/sheet-p100.png) |

## Overlapping leaves

[Editable Blender control](../../../fixtures/optics/leaf.blend) · [Measured values](reports/leaf-check.json) · 320² at 2048 samples per pixel

| Phase | Native Vulkan | Cycles OptiX |
|---|---|---|
| 0.00 | ![Native leaf at 0](captures/leaf-n000.png) | ![Cycles leaf at 0](captures/leaf-p000.png) |

## Reflected motion

[Editable Blender control](../../../fixtures/optics/mirror.blend) · [Measured values](reports/mirror-check.json) · 384² at 2048 samples per pixel

| Phase | Native Vulkan | Cycles OptiX |
|---|---|---|
| 0.00 | ![Native mirror at 0](captures/mirror-n000.png) | ![Cycles mirror at 0](captures/mirror-p000.png) |
| 0.50 | ![Native mirror at 0.5](captures/mirror-n050.png) | ![Cycles mirror at 0.5](captures/mirror-p050.png) |
| 1.00 | ![Native mirror at 1](captures/mirror-n100.png) | ![Cycles mirror at 1](captures/mirror-p100.png) |
