//! Deform the original covered mesh, including every fibre, in-place.
//! Keep bind data resident. Only one small joint palette crosses the bus.
use super::{Staging, deform::History, kernel::Kernel};
use crate::{
    gpu::{Buffer, Gpu, Usage},
    people::{Actor, Frame, JOINTS, Rigid, Weights, cloth, weights},
    scene::Scene,
};
use anyhow::Result;
#[cfg(test)]
mod tests;
use ash::vk;
use bytemuck::{Pod, Zeroable};
use glam::Vec3;
use std::rc::Rc;

#[repr(C)]
#[derive(Clone, Copy, Zeroable, Pod)]
struct Binding {
    rest: Vec3,
    joint: [u8; 4],
    normal: Vec3,
    weight: [u16; 2],
}

#[repr(C)]
#[derive(Clone, Copy, Zeroable, Pod)]
struct Dispatch {
    bind: u32,
    vertex: u32,
    previous: u32,
    count: u32,
    cloth: u32,
    contact: u32,
}

pub(super) struct Skinner {
    kernel: Kernel<Dispatch>,
    _binding: Buffer,
    palette: Buffer,
    _mapping: Buffer,
    motion: Buffer,
    cloth: cloth::Simulation,
    parts: Vec<Dispatch>,
    time: Option<f32>,
    stale: bool,
}

/// Steps of 0.6 mm in the same box as articulate.comp. It holds the entire
/// standing body, and every word stays an ordinary number as a float.
fn rest_word(p: Vec3) -> [u16; 2] {
    let q = ((p + Vec3::new(0.42, 0.33, 0.045)) * 1625.)
        .round()
        .clamp(Vec3::ZERO, Vec3::new(1364., 1039., 2997.))
        .as_uvec3();
    let word = (q.z * 1040 + q.y) * 1365 + q.x;
    [word as u16, (word >> 16) as u16]
}

#[test]
fn rest_words_are_ordinary_floats_and_lead_back_within_a_third_of_a_millimetre() {
    let (lo, hi) = (
        Vec3::new(-0.42, -0.33, -0.045),
        Vec3::new(0.419, 0.309, 1.799),
    );
    for i in 0..200_000u32 {
        let t = (Vec3::new(0.754_878, 0.569_84, 0.430_16) * i as f32).fract();
        let p = lo + (hi - lo) * t;
        let [a, b] = rest_word(p);
        let code = u32::from(a) | u32::from(b) << 16;
        // The two steps of articulate.comp and contact.glsl.
        let shift = |high| if high { 0x0180_0000 } else { 0x0080_0000 };
        let bits = code + shift(code >= 0x7f00_0000);
        assert!(f32::from_bits(bits).is_normal(), "{bits:x}");
        let back = bits - shift(bits >= 0x8000_0000);
        let row = back / 1365;
        let q = [back % 1365, row % 1040, row / 1040].map(|v| v as f32);
        let error = Vec3::from_array(q) / 1625. + lo - p;
        assert!(error.abs().max_element() < 0.00032, "{p} {error}");
    }
}

impl Skinner {
    pub fn upload(
        g: &Rc<Gpu>,
        stage: &mut Staging<'_>,
        s: &Scene,
        actor: &Actor,
        vertices: &Buffer,
        history: &History,
        prefix: u32,
    ) -> Result<Self> {
        let mut parts = Vec::with_capacity(actor.pieces.len());
        let mut data = Vec::new();
        data.try_reserve_exact(actor.pieces.iter().map(|p| p.range.len()).sum())?;
        let mut cloth = cloth::Simulation::new(actor.walk.clone(), actor.rotation);
        let mut attachments = Vec::new();
        for piece in &actor.pieces {
            let attachment = if let Some(pattern) = &piece.cloth {
                let start = attachments.len() as u32;
                cloth.add(pattern, piece.region, &mut attachments);
                start
            } else {
                u32::MAX
            };
            let first = piece.range.start;
            parts.push(Dispatch {
                cloth: attachment,
                contact: u32::from(s.actors.len() == 2),
                bind: data.len() as u32,
                vertex: first - prefix,
                previous: first - history.previous_base,
                count: piece.range.len() as u32,
            });
            for (i, v) in s.vertices[first as usize..piece.range.end as usize]
                .iter()
                .enumerate()
            {
                let rest = v.position.truncate();
                // The spare high byte selects a cloth-cell frame. Attached
                // vertices need only their residual and original normal.
                let (rest, Weights { joint, weight }) =
                    if let Some(anchor) = piece.cloth.as_ref().and_then(|p| p.anchor(i)) {
                        (
                            rest - anchor,
                            Weights {
                                joint: [0, 0, 0, 1],
                                // With a cloth-cell anchor the weight word
                                // is free. Preserve the original point for
                                // marks, before subtracting the anchor.
                                weight: if s.actors.len() == 2 {
                                    rest_word(rest)
                                } else {
                                    [0, 0]
                                },
                            },
                        )
                    } else {
                        (rest, weights(rest, &actor.walk, piece.region, None))
                    };
                data.push(Binding {
                    rest,
                    normal: v.normal.truncate(),
                    joint,
                    weight,
                });
            }
        }
        if attachments.is_empty() {
            attachments.push(cloth::Attachment::zeroed());
        }
        let mapping = stage.upload(&attachments, Usage::empty())?;
        let bytes = cloth.len().max(1) * size_of::<cloth::Correction>();
        let motion = Buffer::new(g, bytes as u64, Usage::STORAGE_BUFFER, true)?;
        let binding = stage.upload(&data, Usage::empty())?;
        let palette = Buffer::new(g, (32 * JOINTS) as u64, Usage::STORAGE_BUFFER, true)?;
        let shader = include_bytes!(concat!(env!("OUT_DIR"), "/articulate.spv"));
        let kernel = Kernel::new(
            g,
            shader,
            &[
                &binding,
                &palette,
                vertices,
                &history.previous,
                &mapping,
                &motion,
            ],
        )?;
        Ok(Self {
            kernel,
            _binding: binding,
            _mapping: mapping,
            motion,
            cloth,
            palette,
            parts,
            time: None,
            stale: false,
        })
    }

    pub fn dirty(&self, frame: &Frame) -> bool {
        self.time != Some(frame.time) || self.stale
    }

    pub fn advance(
        &mut self,
        cmd: vk::CommandBuffer,
        frame: &Frame,
        weather: crate::weather::Sample,
    ) -> Result<bool> {
        let changed = self.time != Some(frame.time);
        self.palette.write_prefix(&frame.joints.map(Rigid::dual))?;
        if self.cloth.len() != 0 {
            self.motion.write_prefix(self.cloth.pose(frame, weather))?;
        }
        for part in &self.parts {
            self.kernel.dispatch(cmd, part, part.count.div_ceil(128));
        }
        self.time = Some(frame.time);
        // One more pass when the clock stops. The preceding position is
        // now the same vertex, without another acceleration-structure refit.
        self.stale = changed;
        Ok(changed)
    }
}
