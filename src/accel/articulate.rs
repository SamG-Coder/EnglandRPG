//! Deform the original covered mesh, including every fibre, in-place.
//! Keep bind data resident. Only one small joint palette crosses the bus.
use super::{Staging, deform::History, kernel::Kernel};
use crate::{
    gpu::{Buffer, Gpu, Queue, Usage},
    people::{Actor, Frame, JOINTS, Rigid, Weights, cloth, weights},
    scene::Scene,
};
use anyhow::Result;
mod opened;
#[cfg(test)]
mod tests;
use ash::vk;
use bytemuck::{Pod, Zeroable};
use glam::Vec3;
pub(crate) use opened::{AROUND, Arm, EXTRA, Edit, Follow, Girth, Opened, Runs, Stiff};
use std::rc::Rc;

fn shader() -> &'static [u8] {
    include_bytes!(concat!(env!("OUT_DIR"), "/articulate.spv"))
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Zeroable, Pod)]
pub(crate) struct Binding {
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
    binding: Buffer,
    palette: Buffer,
    mapping: Buffer,
    motion: Buffer,
    cloth: cloth::Simulation,
    parts: Vec<Dispatch>,
    time: Option<f32>,
    stale: bool,
    extra: Option<opened::Extra>,
    shape: opened::Shape,
}

/// 10 bits per axis, in the same volume as articulate.comp. Fits
/// the entire standing body with at most 1 mm error in height.
fn rest_word(p: Vec3) -> [u16; 2] {
    let q = ((p + Vec3::new(1., 1., 0.05)) * 500.)
        .round()
        .clamp(Vec3::ZERO, Vec3::splat(1023.))
        .as_uvec3();
    let word = q.x | (q.y << 10) | (q.z << 20);
    [word as u16, (word >> 16) as u16]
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
        // One spare record holds still, for cloth that has come away.
        let bytes = (cloth.len() + 1) * size_of::<cloth::Correction>();
        let motion = Buffer::new(g, bytes as u64, Usage::STORAGE_BUFFER, true)?;
        motion.write(&vec![cloth::Correction::ID; cloth.len() + 1])?;
        let binding = stage.upload(&data, Usage::empty())?;
        let joints = JOINTS + if actor.spare.is_some() { EXTRA } else { 0 };
        let palette = Buffer::new(g, (32 * joints) as u64, Usage::STORAGE_BUFFER, true)?;
        let kernel = Kernel::new(
            g,
            shader(),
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
            binding,
            mapping,
            motion,
            cloth,
            palette,
            parts,
            time: None,
            stale: false,
            extra: None,
            shape: Default::default(),
        })
    }

    pub fn dirty(&self, frame: &Frame) -> bool {
        self.time != Some(frame.time) || self.stale
    }

    pub fn advance(
        &mut self,
        q: &Queue,
        cmd: vk::CommandBuffer,
        frame: &Frame,
        weather: crate::weather::Sample,
        opened: Option<&[(u8, Rigid)]>,
    ) -> Result<bool> {
        let changed = self.time != Some(frame.time);
        let rows = &mut self.shape.rows;
        rows.clear();
        rows.extend(frame.joints.iter().map(|j| j.dual()));
        if let Some(opened) = opened {
            rows.resize(JOINTS + EXTRA, Rigid::ID.dual());
            for (row, joint) in opened {
                rows[usize::from(*row)] = joint.dual();
            }
        }
        self.palette.write_prefix(rows)?;
        if self.cloth.len() != 0 {
            self.motion.write_prefix(self.cloth.pose(frame, weather))?;
        }
        self.settle(q, cmd);
        for part in &self.parts {
            self.kernel.dispatch(cmd, part, part.count.div_ceil(128));
        }
        if let Some(extra) = &self.extra {
            extra.dispatch(cmd, &extra.runs);
        }
        self.time = Some(frame.time);
        // One more pass when the clock stops. The preceding position is
        // now the same vertex, without another acceleration-structure refit.
        self.stale = changed;
        Ok(changed)
    }
}
