//! Synchronous image readback for replay diagnostics and the pause test.
use super::*;

fn from_half(bits: u16) -> f32 {
    let sign = (bits as u32 & 0x8000) << 16;
    let exponent = (bits >> 10) & 31;
    let mantissa = u32::from(bits & 1023);
    let magnitude = match exponent {
        0 => (mantissa as f32 * 2.0f32.powi(-24)).to_bits(),
        31 => 0x7f80_0000 | (mantissa << 13),
        e => ((u32::from(e) + 112) << 23) | (mantissa << 13),
    };
    f32::from_bits(sign | magnitude)
}

impl Renderer {
    /// The element type must match the storage image's texel format.
    pub(super) fn read_image<T: Pod>(
        &mut self,
        image: vk::Image,
        [width, height]: [u32; 2],
    ) -> Result<Vec<T>> {
        let bytes = std::mem::size_of::<T>() as u64 * u64::from(width) * u64::from(height);
        let dest = Buffer::new(&self.g, bytes, Usage::TRANSFER_DST, true)?;
        let cmd = self.q.begin()?;
        self.q.barrier(
            Stage::ALL_COMMANDS,
            Stage::TRANSFER,
            Access::MEMORY_WRITE,
            Access::TRANSFER_READ,
        );
        let region = vk::BufferImageCopy::default()
            .image_subresource(
                vk::ImageSubresourceLayers::default()
                    .aspect_mask(vk::ImageAspectFlags::COLOR)
                    .layer_count(1),
            )
            .image_extent(vk::Extent3D {
                width,
                height,
                depth: 1,
            });
        // The driver keeps its storage images in GENERAL. A read-only copy
        // can use that layout without modifying state behind NGX's back.
        unsafe {
            self.g.dev.cmd_copy_image_to_buffer(
                cmd,
                image,
                vk::ImageLayout::GENERAL,
                dest.raw,
                &[region],
            );
        }
        self.q.barrier(
            Stage::TRANSFER,
            Stage::HOST,
            Access::TRANSFER_WRITE,
            Access::HOST_READ,
        );
        self.q.stamp();
        self.q.finish(None)?;

        dest.read()
    }

    pub fn presented_hdr(&mut self) -> Result<Vec<[f32; 4]>> {
        let [_, _, _, output] = self
            .dlss
            .as_ref()
            .ok_or_else(|| anyhow::anyhow!("missing SR output"))?
            .diagnostic_images()?;
        let gain = self.place.loaded.gain;
        let data = self.read_image::<[u16; 4]>(output, self.film.output)?;
        let mut output = Vec::with_capacity(data.len());
        for pixel in data {
            let [r, g, b, _] = pixel.map(from_half);
            ensure!(
                r.is_finite() && g.is_finite() && b.is_finite(),
                "non-finite HDR"
            );
            output.push([r.max(0.) * gain, g.max(0.) * gain, b.max(0.) * gain, 1.]);
        }
        Ok(output)
    }
}

#[cfg(test)]
mod tests {
    use super::from_half;

    #[test]
    fn reads_binary16_from_black_to_the_brightest_finite_value() {
        assert_eq!(from_half(0), 0.);
        assert_eq!(from_half(0x8000).to_bits(), (-0.0f32).to_bits());
        assert_eq!(from_half(1), 2.0f32.powi(-24));
        assert_eq!(from_half(0x0400), 2.0f32.powi(-14));
        assert_eq!(from_half(0x3c00), 1.);
        assert_eq!(from_half(0xbe00), -1.5);
        assert_eq!(from_half(0x7bff), 65504.);
        assert_eq!(from_half(0x7c00), f32::INFINITY);
        assert!(from_half(0x7e00).is_nan());
    }
}
