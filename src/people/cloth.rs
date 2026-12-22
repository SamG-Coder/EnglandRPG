//! Fixed-rate cloth on the actual fitted panel topology. The path tracer
//! sees the displaced triangles and normals, with the same history as skin.
mod asset;
#[cfg(test)]
mod audit;
mod constraints;
mod hung;
mod live;
#[cfg(test)]
mod probe;
mod sleeve;
mod support;
#[cfg(test)]
mod tests;

use super::{Frame, Region, Rigid, Walk, Weights, weights};
use crate::weather::Sample;
use asset::Node;
pub(crate) use asset::{Attachment, Budget, Fabric, Pattern};
use bytemuck::{Pod, Zeroable};
use constraints::Weave;
use glam::{Quat, Vec2, Vec3, Vec4};
use std::sync::Arc;

const RATE: f32 = 120.;
const STEP: f32 = 1. / RATE;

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
    /// Length of this integration step measured in 120 Hz ticks.
    ticks: f32,
}

/// One piece of clothing: close to the body, or hanging from it.
enum Garment {
    Close(Close),
    Hung(Box<hung::Hung>),
}

impl Garment {
    fn len(&self) -> usize {
        match self {
            Self::Close(g) => g.nodes.len(),
            Self::Hung(g) => g.len(),
        }
    }

    /// Nodes that can move against the body.
    #[cfg(test)]
    fn free(&self) -> usize {
        match self {
            Self::Close(g) => g.nodes.iter().filter(|n| n.travel > 0.).count(),
            Self::Hung(g) => g.free(),
        }
    }

    /// One step at 120 Hz to the given pose.
    fn tick(&mut self, frame: &Frame, reset: bool, air: Air, out: &mut [Correction]) {
        match self {
            Self::Close(g) => g.integrate(frame, reset, air, Some(out)),
            Self::Hung(g) => g.integrate(frame, 1, reset, air, None, Some(out)),
        }
    }
}

struct Close {
    nodes: Vec<Node>,
    /// Nothing on this garment can move against the body.
    still: bool,
    cells: Vec<[u16; 4]>,
    weights: Vec<Weights>,
    weave: Weave,
    tailoring: Option<support::Tailoring>,
    positions: Vec<Vec3>,
    velocity: Vec<Vec3>,
    offsets: Vec<Vec3>,
    goal: Vec<Vec3>,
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

// A sewn panel can fold across its support normal. Use the shortest-arc
// quaternion (cross, 1 + dot) down to a 75° fold, then taper its turn
// continuously. A collapsed or fully reversed cell has no reliable axis.
fn panel_turn(from: Vec3, to: Vec3, sewn: bool) -> Quat {
    let cosine = from.dot(to);
    const LIMIT: f32 = 0.25;
    if sewn && cosine < LIMIT {
        let scalar = 1. + 2. * LIMIT - cosine;
        Quat::from_vec4(from.cross(to).extend(scalar).normalize())
    } else if cosine > 0.08 {
        Quat::from_rotation_arc(from, to)
    } else {
        Quat::IDENTITY
    }
}

impl Close {
    /// Reserve some of the free travel of this underlayer for the next
    /// garment. Adjacent outward-facing patches can slide. A patch on the
    /// far side of a limb or across a narrow inner seam cannot capture it.
    fn cover(&mut self, by_height: &[Node]) {
        const SEARCH: f32 = 0.035;
        for inner in &mut self.nodes {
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
                // The remaining space also has to accommodate interpolation
                // between nodes when the two patterns flex independently.
                let space = (0.22 * (gap - node.clearance - 0.003)).max(0.0005);
                limit = limit.min(space + (inner.travel - space) * fade);
            }
            inner.travel = limit;
            inner.clearance = inner.clearance.min(limit);
        }
    }

    fn new(p: &Pattern, walk: &Walk, region: Region) -> Self {
        let rest: Vec<_> = p.nodes.iter().map(|v| v.point).collect();
        let blank = vec![Vec3::ZERO; rest.len()];
        let mut bind_normal = blank.clone();
        normals(&rest, &p.cells, &mut bind_normal);
        let nodes = support::fitted_nodes(p, walk);
        Self {
            still: nodes.iter().all(|n| n.travel == 0.),
            nodes,
            tailoring: support::Tailoring::new(p, walk),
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
            weave: Weave::new(&p.nodes, &p.cells, p.fabric, !p.sleeves.is_empty()),
            velocity: blank.clone(),
            offsets: blank.clone(),
            goal: blank.clone(),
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

    fn integrate(
        &mut self,
        frame: &Frame,
        reset: bool,
        air: Air,
        corrections: Option<&mut [Correction]>,
    ) {
        let bones = frame.joints.map(Rigid::dual);
        let support = self.tailoring.as_ref().map(|fit| fit.pose(frame));
        let ticks = air.ticks;
        let rate = ticks.recip();
        for i in 0..self.nodes.len() {
            let node = self.nodes[i];
            let skin = self.weights[i].resolve(&bones);
            let outward = skin.rotation * node.outward;
            let body = skin.point(node.point);
            let target = support
                .as_ref()
                .map_or(body, |s| s.point(i, skin, node, body, outward))
                + frame.root;
            let flow = (target - self.goal[i]) * rate;
            let relative = self.positions[i] - self.goal[i];
            if corrections.is_some() {
                self.posed_normal[i] = skin.rotation * self.bind_normal[i];
                if let Some(orientation) = self.orientation.get_mut(i) {
                    *orientation = skin.rotation;
                }
            }
            self.goal[i] = target;
            // Store motion in metres per tick. Damp the difference from
            // the moving support so a constant stride doesn't pull cloth back.
            self.offsets[i] = if reset || node.travel == 0. {
                Vec3::ZERO
            } else {
                let v = self.velocity[i];
                let drag = outward
                    * (v - air.velocity * STEP).dot(outward)
                    * (0.023 / (1. + 0.65 * air.moisture));
                let grip = 0.090 + 0.085 * air.moisture;
                let lag = (v - flow) * (1. - grip * ticks)
                    - drag * ticks
                    - Vec3::Z * (9.81 * STEP * STEP * ticks);
                let spring = 0.032 + 0.085 * (1. - (node.travel / 0.024).min(1.));
                (relative + lag * ticks) * (1. - spring * ticks * ticks)
            };
            self.normal[i] = outward;
        }
        self.weave.drape(&mut self.offsets, &self.goal);
        for (i, point) in self.positions.iter_mut().enumerate() {
            let node = self.nodes[i];
            let n = self.normal[i];
            let offset = self.offsets[i];
            let contact = offset + n * (-node.clearance - n.dot(offset)).max(0.);
            let next = self.goal[i] + contact.clamp_length_max(node.travel);
            self.velocity[i] = if reset {
                Vec3::ZERO
            } else {
                ((next - *point) * rate).clamp_length_max(5. * STEP)
            };
            *point = next;
        }
        let Some(corrections) = corrections else {
            return;
        };
        normals(&self.positions, &self.cells, &mut self.normal);
        for (i, c) in corrections.iter_mut().enumerate() {
            let point = self.positions[i];
            let from = self.posed_normal[i];
            let to = self.normal[i];
            let rot = panel_turn(from, to, !self.orientation.is_empty());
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
    solve: &(impl Fn(&mut Garment, &mut [Correction]) + Sync),
) {
    if garments.len() <= 1 || out.len() < 1500 {
        let mut dest = out;
        for garment in garments {
            let (piece, tail) = dest.split_at_mut(garment.len());
            solve(garment, piece);
            dest = tail;
        }
        return;
    }
    let (a, b) = garments.split_at_mut(garments.len() / 2);
    let (left, right) = out.split_at_mut(a.iter().map(Garment::len).sum());
    rayon_core::join(
        || solve_panels(a, left, solve),
        || solve_panels(b, right, solve),
    );
}

/// Height of the ground in metres at a place in the scene.
type Terrain = Box<dyn Fn(Vec2) -> f32 + Send>;

/// Two adjacent fixed steps, blended at the render clock. Seek from a
/// bounded pre-roll on discontinuities instead of carrying velocity across.
pub(crate) struct Simulation {
    walk: Arc<Walk>,
    local_drift: Vec3,
    garments: Vec<Garment>,
    /// First node of the last hanging garment.
    hung: u16,
    ground: Option<Terrain>,
    tick: Option<u32>,
    previous: Option<Frame>,
    substeps: Vec<Frame>,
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
            hung: 0,
            ground: None,
            tick: None,
            previous: None,
            substeps: Vec::new(),
            last: vec![],
            next: vec![],
            draw: vec![],
        }
    }

    /// Cloth of a man who falls comes to rest on this ground.
    pub fn stand_on(&mut self, height: impl Fn(Vec2) -> f32 + Send + 'static) {
        self.ground = Some(Box::new(height));
    }

    /// Whether any piece hangs freely enough to reach the ground.
    pub fn hangs(&self) -> bool {
        self.garments.iter().any(|g| matches!(g, Garment::Hung(_)))
    }

    pub fn add(&mut self, p: &Pattern, region: Region, out: &mut Vec<Attachment>) {
        let base = self.next.len() as u16;
        let first = if p.rides { self.hung } else { base };
        out.extend(p.attachments.iter().map(|a| Attachment {
            corner: a.corner.map(|k| k + first),
            uv: a.uv,
        }));
        if p.rides {
            return;
        }
        if let Some(hang) = &p.hang {
            // It keeps clear of the inner layers by itself.
            let cloth = Box::new(hung::Hung::new(p, hang, &self.walk));
            self.garments.push(Garment::Hung(cloth));
            self.hung = base;
        } else {
            let mut by_height = p.nodes.clone();
            by_height.sort_unstable_by(|a, b| a.point.z.total_cmp(&b.point.z));
            for inner in &mut self.garments {
                if let Garment::Close(inner) = inner {
                    inner.cover(&by_height);
                }
            }
            self.garments
                .push(Garment::Close(Close::new(p, &self.walk, region)));
        }
        let end = base as usize + p.nodes.len();
        self.next.resize(end, Correction::ID);
        self.last.resize(end, Correction::ID);
        self.draw.resize(end, Correction::ID);
    }

    pub fn len(&self) -> usize {
        self.next.len()
    }

    /// State of the nodes of every hanging garment.
    #[cfg(test)]
    fn inspect(&self, root: Vec3) -> Vec<Vec<[f32; 8]>> {
        let hung = self.garments.iter().filter_map(|g| match g {
            Garment::Hung(h) => Some(h.inspect(root)),
            Garment::Close(_) => None,
        });
        hung.collect()
    }

    /// Where the first hanging garment looks for the body.
    #[cfg(test)]
    fn places(&self, root: Vec3) -> Vec<[f32; 8]> {
        let mut hung = self.garments.iter().filter_map(|g| match g {
            Garment::Hung(h) => Some(h.places(root)),
            Garment::Close(_) => None,
        });
        hung.next().unwrap_or_default()
    }

    fn solve(&mut self, tick: u32, reset: bool, air: Air) {
        let f = self.walk.sample(tick as f32 * STEP);
        std::mem::swap(&mut self.next, &mut self.last);
        solve_panels(&mut self.garments, &mut self.next, &|g, out| {
            g.tick(&f, reset, air, out);
        });
        self.tick = Some(tick);
    }

    pub fn sample(&mut self, now: f32, weather: Sample) -> &[Correction] {
        self.previous = None;
        let air = Air {
            velocity: self.local_drift * weather.drift * 6.5,
            moisture: weather.wetness,
            ticks: 1.,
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
