//! Deform the original covered mesh, including every fibre, in-place.
//! Keep bind data resident. Only one small joint palette crosses the bus.
use super::{Staging, deform::History, kernel::Kernel};
use crate::{
    gpu::{Buffer, Gpu, Usage},
    people::{Actor, Frame, JOINTS, Rigid, Weights, weights},
    scene::Scene,
};
use anyhow::Result;
#[cfg(test)]
mod tests;
use ash::vk;
use bytemuck::{Pod, Zeroable};
use glam::{Quat, Vec3};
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
}

fn dual(t: Rigid) -> [[f32; 4]; 2] {
    let distance = Quat::from_xyzw(t.offset.x, t.offset.y, t.offset.z, 0.) * t.rotation;
    [t.rotation.to_array(), (distance * 0.5).to_array()]
}

pub(super) struct Skinner {
    kernel: Kernel<Dispatch>,
    _binding: Buffer,
    palette: Buffer,
    parts: Vec<Dispatch>,
    time: Option<f32>,
    stale: bool,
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
        for piece in &actor.pieces {
            let first = piece.range.start;
            parts.push(Dispatch {
                bind: data.len() as u32,
                vertex: first - prefix,
                previous: first - history.previous_base,
                count: piece.range.len() as u32,
            });
            for v in &s.vertices[first as usize..piece.range.end as usize] {
                let rest = v.position.truncate();
                let Weights { joint, weight } =
                    weights(rest, actor.walk.stature, piece.lower_cloth);
                data.push(Binding {
                    rest,
                    normal: v.normal.truncate(),
                    joint,
                    weight,
                });
            }
        }
        let binding = stage.upload(&data, Usage::empty())?;
        let palette = Buffer::new(g, (32 * JOINTS) as u64, Usage::STORAGE_BUFFER, true)?;
        let shader = include_bytes!(concat!(env!("OUT_DIR"), "/articulate.spv"));
        let kernel = Kernel::new(
            g,
            shader,
            &[&binding, &palette, vertices, &history.previous],
        )?;
        Ok(Self {
            kernel,
            _binding: binding,
            palette,
            parts,
            time: None,
            stale: false,
        })
    }

    pub fn dirty(&self, frame: &Frame) -> bool {
        self.time != Some(frame.time) || self.stale
    }

    pub fn advance(&mut self, cmd: vk::CommandBuffer, frame: &Frame) -> Result<bool> {
        let changed = self.time != Some(frame.time);
        self.palette.write_prefix(&frame.joints.map(dual))?;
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
