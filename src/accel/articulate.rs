//! Deform the original covered mesh, including every fibre, in-place.
//! Keep bind data resident. Only one small joint palette crosses the bus.
use super::{Queue, Staging, World, deform::History, kernel::Kernel};
use crate::{
    footing::Footing,
    gpu::{Buffer, Gpu, Usage},
    people::{Actor, Frame, JOINTS, Rigid, Weights, cloth, weights},
    scene::{Scene, Vertex},
};
use anyhow::{Context, Result};
#[cfg(test)]
mod tests;
use bytemuck::{Pod, Zeroable};
use glam::Vec3;
use std::{rc::Rc, sync::mpsc};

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
    position: u32,
    count: u32,
    cloth: u32,
    contact: u32,
}

/// Neighbouring parts, and a kernel that reaches only their vertices.
struct Group {
    kernel: Kernel<Dispatch>,
    parts: Vec<Dispatch>,
}

impl Group {
    /// Write the positions to the run of this turn. The first pose of all
    /// also stands in for the one before it.
    fn record(&self, q: &Queue, turn: usize, first: bool) {
        let pose = |turn| {
            for part in &self.parts {
                let groups = part.count.div_ceil(128);
                self.kernel.dispatch(q.cmd, turn, part, groups);
            }
        };
        if first {
            pose(turn ^ 1);
            World::settle(q);
        }
        pose(turn);
    }
}

/// Garments with their latest surface.
type Worn = (cloth::Simulation, Vec<cloth::Correction>);

pub(super) struct Skinner {
    /// The skin and all it carries follow the joints alone.
    body: Option<Group>,
    garments: Option<Group>,
    _binding: [Buffer; 2],
    palette: Buffer,
    _mapping: Buffer,
    motion: Buffer,
    /// Away while the thread pool solves it.
    cloth: Option<Worn>,
    solving: Option<mpsc::Receiver<Worn>>,
    time: Option<f32>,
    stale: bool,
    /// The joints of a new pose have been handed over.
    begun: bool,
}

/// How many parts come before the first garment.
pub(super) fn bare(actor: &Actor) -> usize {
    let garment = actor.pieces.iter().position(|p| p.cloth.is_some());
    garment.unwrap_or(actor.pieces.len())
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
        let count = actor.pieces.iter().map(|p| p.range.len()).sum();
        let (mut data, mut finish) = (Vec::new(), Vec::new());
        data.try_reserve_exact(count)?;
        finish.try_reserve_exact(count)?;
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
            let mut lids = piece.lids.iter().peekable();
            let first = piece.range.start;
            parts.push(Dispatch {
                cloth: attachment,
                contact: u32::from(s.actors.len() == 2),
                bind: data.len() as u32,
                vertex: first - prefix,
                position: first,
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
                    } else if let Some((_, lid)) = lids.next_if(|(k, _)| *k as usize == i) {
                        (rest, *lid)
                    } else {
                        (rest, weights(rest, &actor.walk, piece.region, None))
                    };
                data.push(Binding {
                    rest,
                    normal: v.normal.truncate(),
                    joint,
                    weight,
                });
                finish.push([v.position.w, v.normal.w]);
            }
        }
        if let Some(floor) = cloth.hangs().then(|| Footing::new(s)).flatten() {
            cloth.stand_on(move |p| floor.ground_height(p));
        }
        if attachments.is_empty() {
            attachments.push(cloth::Attachment::zeroed());
        }
        let mapping = stage.upload(&attachments, Usage::empty())?;
        let bytes = cloth.len().max(1) * size_of::<cloth::Correction>();
        let motion = Buffer::new(g, bytes as u64, Usage::STORAGE_BUFFER, true)?;
        let binding = stage.upload(&data, Usage::empty())?;
        let finish = stage.upload(&finish, Usage::empty())?;
        let palette = Buffer::new(g, (32 * JOINTS) as u64, Usage::STORAGE_BUFFER, true)?;
        let shader = include_bytes!(concat!(env!("OUT_DIR"), "/articulate.spv"));
        let group = |parts: &[Dispatch]| {
            let (Some(a), Some(b)) = (parts.first(), parts.last()) else {
                return Ok(None);
            };
            let (live, lead) = vertices.run::<Vertex>(a.vertex..b.vertex + b.count);
            let (places, start) = history.runs(a.position..b.position + b.count);
            let [binding, palette, mapping, motion, finish] =
                [&binding, &palette, &mapping, &motion, &finish].map(|b| b.desc()[0]);
            let parts = parts.iter().map(|p| Dispatch {
                vertex: p.vertex - a.vertex + lead,
                position: p.position - a.position + start,
                ..*p
            });
            let bound = places.map(|new| [binding, palette, live, new, mapping, motion, finish]);
            anyhow::Ok(Some(Group {
                parts: parts.collect(),
                kernel: Kernel::new(g, shader, bound)?,
            }))
        };
        let (body, garments) = parts.split_at(bare(actor));
        Ok(Self {
            body: group(body)?,
            garments: group(garments)?,
            _binding: [binding, finish],
            _mapping: mapping,
            motion,
            cloth: Some((cloth, Vec::new())),
            solving: None,
            palette,
            time: None,
            stale: false,
            begun: false,
        })
    }

    pub fn dirty(&self, frame: &Frame) -> bool {
        self.time != Some(frame.time) || self.stale
    }

    /// The vertices move, beyond a new entry in their history.
    pub fn moving(&self, frame: &Frame) -> bool {
        self.time != Some(frame.time)
    }

    /// Hand over a new pose and let the thread pool solve the clothing on it.
    /// A solve touches no graphics resource, so recording goes on meanwhile.
    pub fn start(&mut self, frame: &Frame, weather: crate::weather::Sample) -> Result<()> {
        if self.begun || !self.dirty(frame) {
            return Ok(());
        }
        self.palette.write_prefix(&frame.joints.map(Rigid::dual))?;
        self.begun = true;
        if let Some((mut cloth, mut surface)) = self.cloth.take_if(|(cloth, _)| cloth.len() != 0) {
            let (done, solved) = mpsc::channel();
            let frame = frame.clone();
            let solve = std::panic::AssertUnwindSafe(move || {
                surface.clear();
                surface.extend_from_slice(cloth.pose(&frame, weather));
                (cloth, surface)
            });
            rayon_core::spawn(move || {
                // A panic has printed its message. The pool would end the
                // process on the spot, so let the waiting frame fail instead.
                if let Ok(worn) = std::panic::catch_unwind(solve) {
                    // The other end is gone only when the renderer closes.
                    let _ = done.send(worn);
                }
            });
            self.solving = Some(solved);
        }
        Ok(())
    }

    /// Record the vertices of the body.
    pub fn pose(&self, q: &Queue, turn: usize) {
        if let Some(body) = &self.body {
            body.record(q, turn, self.time.is_none());
        }
    }

    /// Wait for the clothing and record its vertices. The pose is complete.
    pub fn clothe(&mut self, q: &Queue, turn: usize, frame: &Frame) -> Result<()> {
        if let Some(solved) = self.solving.take() {
            let worn = solved.recv().context("solving the clothing failed")?;
            self.motion.write_prefix(&worn.1)?;
            self.cloth = Some(worn);
        }
        if let Some(garments) = &self.garments {
            garments.record(q, turn, self.time.is_none());
        }
        // One more pass when the clock stops. The preceding position is
        // now the same vertex, without another acceleration-structure refit.
        self.stale = self.moving(frame);
        self.time = Some(frame.time);
        self.begun = false;
        Ok(())
    }
}
