//! Fixed-rate cloth on the actual fitted panel topology. The path tracer
//! sees the displaced triangles and normals, with the same history as skin.
mod asset;
mod constraints;
#[cfg(test)]
mod probe;
#[cfg(test)]
mod tests;

use super::{Frame, Region, Rigid, Walk, Weights, weights};
use crate::weather::Sample;
use asset::Node;
pub(crate) use asset::{Attachment, Budget, Fabric, Pattern};
use bytemuck::{Pod, Zeroable};
use constraints::Links;
use glam::{Quat, Vec3, Vec4};
use std::sync::Arc;

const RATE: f32 = 120.;
const STEP: f32 = 1. / RATE;
const ITERATIONS: usize = 6;

#[repr(C)]
#[derive(Clone, Copy, Zeroable, Pod)]
pub(crate) struct Correction {
    displacement: Vec4,
    rotation: Vec4,
}

impl Correction {
    const ID: Self = Self {
        displacement: Vec4::ZERO,
        rotation: Vec4::W,
    };
}

#[derive(Clone, Copy)]
struct Air {
    velocity: Vec3,
    moisture: f32,
}

struct Garment {
    nodes: Vec<Node>,
    cells: Vec<[u16; 4]>,
    weights: Vec<Weights>,
    mass: Vec<f32>,
    links: Links,
    positions: Vec<Vec3>,
    velocity: Vec<Vec3>,
    previous: Vec<Vec3>,
    goal: Vec<Vec3>,
    outward: Vec<Vec3>,
    normal: Vec<Vec3>,
    bind_normal: Vec<Vec3>,
    posed_normal: Vec<Vec3>,
    orientation: Vec<Quat>,
}

fn normals(points: &[Vec3], cells: &[[u16; 4]], dest: &mut [Vec3]) {
    dest.fill(Vec3::ZERO);
    for cell in cells {
        let [a, b, c, d] = cell.map(|k| points[k as usize]);
        let n = (c - a).cross(d - b);
        for &k in cell {
            dest[k as usize] += n;
        }
    }
    for n in dest {
        *n = n.normalize_or_zero();
    }
}

impl Garment {
    /// Reserve some of the free travel of this underlayer for the next
    /// garment. Adjacent outward-facing patches can slide. A patch on the
    /// far side of a limb or across a narrow inner seam cannot capture it.
    fn cover(&mut self, by_height: &[Node]) {
        const SEARCH: f32 = 0.035;
        for (i, inner) in self.nodes.iter_mut().enumerate() {
            if inner.travel <= 0.0015 {
                continue;
            }
            let mut limit = inner.travel;
            let start = by_height.partition_point(|v| v.point.z < inner.point.z - SEARCH);
            let end = by_height.partition_point(|v| v.point.z <= inner.point.z + SEARCH);
            for node in &by_height[start..end] {
                let delta = node.point - inner.point;
                let distance = delta.length_squared();
                if distance > SEARCH * SEARCH || inner.outward.dot(node.outward) < 0.24 {
                    continue;
                }
                let gap = delta.dot(node.outward);
                if gap < -0.003 {
                    continue;
                }
                let lateral = (distance - gap * gap).max(0.).sqrt();
                let fade = super::ramp(0.018, 0.029, lateral);
                let space = (0.39 * (gap - node.clearance - 0.003)).max(0.0013);
                limit = limit.min(space + (inner.travel - space) * fade);
            }
            inner.travel = limit;
            inner.clearance = inner.clearance.min(limit);
            self.mass[i] = (limit / 0.009).min(1.);
        }
    }

    fn new(p: &Pattern, walk: &Walk, region: Region) -> Self {
        let rest: Vec<_> = p.nodes.iter().map(|v| v.point).collect();
        let blank = vec![Vec3::ZERO; rest.len()];
        let mut bind_normal = blank.clone();
        normals(&rest, &p.cells, &mut bind_normal);
        Self {
            nodes: p.nodes.clone(),
            cells: p.cells.clone(),
            weights: p
                .nodes
                .iter()
                .enumerate()
                .map(|(i, v)| {
                    weights(
                        v.point,
                        walk,
                        region,
                        p.sleeves.get(i).map(|&s| f32::from(s) / 255.),
                    )
                })
                .collect(),
            mass: p.nodes.iter().map(|v| (v.travel / 0.009).min(1.)).collect(),
            links: Links::new(&p.nodes, &p.cells, p.fabric),
            velocity: blank.clone(),
            previous: blank.clone(),
            goal: blank.clone(),
            outward: blank.clone(),
            normal: blank.clone(),
            posed_normal: blank,
            orientation: if p.sleeves.is_empty() {
                vec![]
            } else {
                vec![Quat::IDENTITY; rest.len()]
            },
            positions: rest,
            bind_normal,
        }
    }

    fn integrate(&mut self, frame: &Frame, reset: bool, air: Air, corrections: &mut [Correction]) {
        let bones = frame.joints.map(Rigid::dual);
        for i in 0..self.nodes.len() {
            let node = self.nodes[i];
            let skin = self.weights[i].resolve(&bones);
            let mut target = skin.point(node.point) + frame.root;
            if !self.orientation.is_empty() && node.point.z < 0.913 {
                // A loose skirt slides along a moving thigh. Use the
                // height of the pelvis as the hanging reference and
                // preserve clearance along the local garment normal.
                let hanging = frame.joints[super::skeleton::PELVIS].point(node.point) + frame.root;
                let drop = (target.z - hanging.z) * super::ramp(0.896, 0.605, node.point.z);
                target -= (skin.rotation * Vec3::Z) * (drop * 0.56);
            }
            let outward = skin.rotation * node.outward;
            let flow = (target - self.goal[i]) * RATE;
            self.outward[i] = outward;
            self.posed_normal[i] = skin.rotation * self.bind_normal[i];
            if let Some(orientation) = self.orientation.get_mut(i) {
                *orientation = skin.rotation;
            }
            self.goal[i] = target;
            if reset || node.travel == 0. {
                self.velocity[i] = Vec3::ZERO;
                self.positions[i] = target;
            } else {
                // Normal drag and friction with the moving underlayer.
                let v = self.velocity[i];
                let normal_speed = (v - air.velocity).dot(outward);
                let drag = outward * normal_speed * (0.018 / (1. + 0.65 * air.moisture));
                let grip = 0.086 + 0.057 * air.moisture;
                self.positions[i] += (v.lerp(flow, grip) - drag - Vec3::Z * (9.81 * STEP)) * STEP;
            }
        }
        // The contact plane follows the deformed patch. At a bending hip
        // the local surface tilt can differ from the thigh bone rotation.
        normals(&self.goal, &self.cells, &mut self.normal);
        for i in 0..self.nodes.len() {
            let from = self.posed_normal[i];
            let to = self.normal[i];
            if from.dot(to) > 0.12 {
                self.outward[i] = Quat::from_rotation_arc(from, to) * self.outward[i];
            }
        }
        self.links.reset();
        for _ in 0..ITERATIONS {
            self.links.project(&mut self.positions, &self.mass);
            if self.orientation.is_empty() {
                self.links
                    .relax(&mut self.positions, &self.goal, &self.mass);
            }
            for (i, point) in self.positions.iter_mut().enumerate() {
                let node = self.nodes[i];
                let n = self.outward[i];
                let mut drift = (*point - self.goal[i]) * 0.989;
                // Registered contact planes follow each side of the
                // fitting independently, even inside a narrow gusset.
                drift += n * (-node.clearance - n.dot(drift)).max(0.);
                *point = self.goal[i] + drift.clamp_length_max(node.travel);
            }
        }
        normals(&self.positions, &self.cells, &mut self.normal);
        for (i, c) in corrections.iter_mut().enumerate() {
            let point = self.positions[i];
            if !reset {
                self.velocity[i] = ((point - self.previous[i]) * RATE).clamp_length_max(5.);
            }
            self.previous[i] = point;
            let from = self.posed_normal[i];
            let to = self.normal[i];
            let rot = if from.dot(to) > 0.08 {
                Quat::from_rotation_arc(from, to)
            } else {
                Quat::IDENTITY
            };
            let (offset, turn) = if let Some(&orientation) = self.orientation.get(i) {
                (point - frame.root, rot * orientation)
            } else {
                (point - self.goal[i], rot)
            };
            *c = Correction {
                displacement: offset.extend(0.),
                rotation: Vec4::from_array(turn.to_array()),
            };
        }
    }
}

/// Different pieces share the pose and reserved clearances, never
/// particles. Preserve projection order within each sewn piece.
fn solve_panels(
    garments: &mut [Garment],
    out: &mut [Correction],
    frame: &Frame,
    reset: bool,
    air: Air,
) {
    if garments.len() <= 1 || out.len() < 1500 {
        let mut dest = out;
        for garment in garments {
            let (piece, tail) = dest.split_at_mut(garment.nodes.len());
            garment.integrate(frame, reset, air, piece);
            dest = tail;
        }
        return;
    }
    let (a, b) = garments.split_at_mut(garments.len() / 2);
    let (left, right) = out.split_at_mut(a.iter().map(|g| g.nodes.len()).sum());
    rayon_core::join(
        || solve_panels(a, left, frame, reset, air),
        || solve_panels(b, right, frame, reset, air),
    );
}

/// Two adjacent fixed steps, blended at the render clock. Seek from a
/// bounded pre-roll on discontinuities instead of carrying velocity across.
pub(crate) struct Simulation {
    walk: Arc<Walk>,
    local_drift: Vec3,
    garments: Vec<Garment>,
    tick: Option<u32>,
    last: Vec<Correction>,
    next: Vec<Correction>,
    draw: Vec<Correction>,
}

impl Simulation {
    pub fn new(walk: Arc<Walk>, rotation: Quat) -> Self {
        Self {
            walk,
            // The same horizontal fall vector as the renderer, rotated
            // back into actor space. The dry control has no rain drift.
            local_drift: rotation.conjugate() * Vec3::new(1., 0.33, 0.),
            garments: vec![],
            tick: None,
            last: vec![],
            next: vec![],
            draw: vec![],
        }
    }

    pub fn add(&mut self, p: &Pattern, region: Region, out: &mut Vec<Attachment>) {
        let base = self.next.len() as u16;
        if !self.garments.is_empty() {
            let mut by_height = p.nodes.clone();
            by_height.sort_unstable_by(|a, b| a.point.z.total_cmp(&b.point.z));
            for inner in &mut self.garments {
                inner.cover(&by_height);
            }
        }
        self.garments.push(Garment::new(p, &self.walk, region));
        out.extend(p.attachments.iter().map(|a| Attachment {
            corner: a.corner.map(|k| k + base),
            uv: a.uv,
        }));
        let end = base as usize + p.nodes.len();
        self.next.resize(end, Correction::ID);
        self.last.resize(end, Correction::ID);
        self.draw.resize(end, Correction::ID);
    }

    pub fn len(&self) -> usize {
        self.next.len()
    }

    fn solve(&mut self, tick: u32, reset: bool, air: Air) {
        let f = self.walk.sample(tick as f32 * STEP);
        std::mem::swap(&mut self.next, &mut self.last);
        solve_panels(&mut self.garments, &mut self.next, &f, reset, air);
        self.tick = Some(tick);
    }

    pub fn sample(&mut self, now: f32, weather: Sample) -> &[Correction] {
        let air = Air {
            velocity: self.local_drift * weather.drift * 6.5,
            moisture: weather.wetness,
        };
        let t = now * RATE;
        let end = t.floor() as u32 + 1;
        if self.tick.is_none_or(|k| k > end || end - k > 32) {
            self.solve(end.saturating_sub(32), true, air);
        }
        let current = self.tick.unwrap();
        for i in current + 1..=end {
            self.solve(i, false, air);
        }
        for ((out, a), b) in self.draw.iter_mut().zip(&self.last).zip(&self.next) {
            out.displacement = a.displacement.lerp(b.displacement, t.fract());
            let sign = if a.rotation.dot(b.rotation) < 0. {
                -1.
            } else {
                1.
            };
            out.rotation = a.rotation.lerp(b.rotation * sign, t.fract());
        }
        &self.draw
    }
}
