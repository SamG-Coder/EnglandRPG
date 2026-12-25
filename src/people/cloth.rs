//! Fixed-rate cloth on the actual fitted panel topology. The path tracer
//! sees the displaced triangles and normals, with the same history as skin.
mod asset;
#[cfg(test)]
mod audit;
mod bend;
mod close;
mod constraints;
mod hung;
mod lanes;
mod live;
#[cfg(test)]
mod probe;
mod saddle;
mod skin;
mod sleeve;
mod support;
#[cfg(test)]
mod tests;

use super::{Frame, Region, Rigid, Walk, Weights, weights};
use crate::weather::Sample;
use asset::Node;
pub(crate) use asset::{Attachment, Budget, Fabric, Order, Pattern};
pub(crate) use bend::{Bend, bent};
use bytemuck::{Pod, Zeroable};
use close::Close;
use glam::{Quat, Vec2, Vec3, Vec4};
use lanes::{Lane, Points, Turns, WIDE, columns};
pub(crate) use saddle::Saddle;
use std::sync::Arc;

const RATE: f32 = 120.;
const STEP: f32 = 1. / RATE;

#[repr(C)]
#[derive(Clone, Copy, Zeroable, Pod)]
pub(crate) struct Correction {
    pub(crate) displacement: Vec4,
    pub(crate) rotation: Vec4,
}

impl Correction {
    pub(crate) const ID: Self = Self {
        displacement: Vec4::ZERO,
        rotation: Vec4::W,
    };

    #[inline(always)]
    fn eight(offset: Points, turn: Turns) -> [Self; WIDE] {
        let (Points { x, y, z }, v) = (offset, turn.v);
        columns([x, y, z, Lane::all(0.), v.x, v.y, v.z, turn.w]).map(|row| bytemuck::cast(row.0))
    }
}

/// The height of the water where there is none.
const DRY: f32 = -1.0e9;

#[derive(Clone, Copy)]
struct Air {
    velocity: Vec3,
    moisture: f32,
    /// Below this height there is still water in place of air.
    water: f32,
    /// Length of this integration step measured in 120 Hz ticks.
    ticks: f32,
}

/// One piece of clothing: close to the body, or hanging from it.
enum Garment {
    Close(Box<Close>),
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
            Self::Hung(g) => {
                let steps = if reset { hung::SETTLE } else { 1 };
                g.integrate(frame, steps, reset, air, None, Some(out));
            }
        }
    }
}

/// Whether a garment is on him. One that has just gone on starts from rest.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Worn {
    Off,
    Fresh,
    On,
}

/// Different pieces share the pose and reserved clearances, never
/// particles. Preserve projection order within each sewn piece. Nothing is
/// done for whatever is off. The others learn whether they are fresh.
fn solve_panels(
    garments: &mut [Garment],
    worn: &mut [Worn],
    out: &mut [Correction],
    solve: &(impl Fn(&mut Garment, bool, &mut [Correction]) + Sync),
) {
    if garments.len() <= 1 || out.len() < 1500 {
        let mut dest = out;
        for (garment, worn) in garments.iter_mut().zip(worn) {
            let (piece, tail) = dest.split_at_mut(garment.len());
            if *worn != Worn::Off {
                solve(garment, *worn == Worn::Fresh, piece);
                *worn = Worn::On;
            }
            dest = tail;
        }
        return;
    }
    let half = garments.len() / 2;
    let (a, b) = garments.split_at_mut(half);
    let (inner, outer) = worn.split_at_mut(half);
    let (left, right) = out.split_at_mut(a.iter().map(Garment::len).sum());
    rayon_core::join(
        || solve_panels(a, inner, left, solve),
        || solve_panels(b, outer, right, solve),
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
    worn: Vec<Worn>,
    /// The garment whose nodes move each piece of clothing. A cote moves
    /// with the shirt, which has to go on even while nobody sees it.
    carriers: Vec<usize>,
    order: Order,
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
            worn: vec![],
            carriers: vec![],
            order: Order::default(),
            ground: None,
            tick: None,
            previous: None,
            substeps: Vec::new(),
            last: vec![],
            next: vec![],
            draw: vec![],
        }
    }

    /// He goes on in the place of this one, whose measures lie so far from
    /// those of the other one. His clothes hang and swing as they did there,
    /// and only the ground is that of this place. Both are of the same man.
    pub fn takes_over(&mut self, from: &mut Self, by: Vec3) {
        std::mem::swap(self, from);
        std::mem::swap(&mut self.ground, &mut from.ground);
        for (it, by) in [(self, by), (from, -by)] {
            it.previous.iter_mut().for_each(|frame| frame.shift(by));
        }
    }

    /// Cloth of a man who falls comes to rest on this ground.
    pub fn stand_on(&mut self, height: impl Fn(Vec2) -> f32 + Send + 'static) {
        self.ground = Some(Box::new(height));
    }

    /// What hangs on him by now stays on his shoulders, also when he bends
    /// down to the ground and turns to one side for his work.
    pub fn hold_necks(&mut self) {
        for garment in &mut self.garments {
            if let Garment::Hung(cloth) = garment {
                cloth.hold_neck(&self.walk);
            }
        }
    }

    /// Whether any piece hangs freely enough to reach the ground.
    pub fn hangs(&self) -> bool {
        self.garments.iter().any(|g| matches!(g, Garment::Hung(_)))
    }

    pub fn add(&mut self, p: &Pattern, region: Region, out: &mut Vec<Attachment>) {
        let base = self.next.len() as u16;
        let first = self.order.first(p) as u16;
        out.extend(p.attachments.iter().map(|a| Attachment {
            corner: a.corner.map(|k| k + first),
            uv: a.uv,
        }));
        if p.rides {
            let hung = |g: &Garment| matches!(g, Garment::Hung(_));
            let under = self.garments.iter().rposition(hung);
            let under = under.expect("something hangs below it");
            self.carriers.push(under);
            if first == base {
                // It slides on that and has places of its own.
                let Garment::Hung(cloth) = &mut self.garments[under] else {
                    unreachable!()
                };
                cloth.carry(p);
                self.grow(p.nodes.len());
            }
            return;
        }
        self.carriers.push(self.garments.len());
        self.worn.push(Worn::Fresh);
        if let Some(hang) = &p.hang {
            // It keeps clear of the inner layers by itself.
            let cloth = Box::new(hung::Hung::new(p, hang, &self.walk));
            self.garments.push(Garment::Hung(cloth));
        } else {
            let mut by_height = p.nodes.clone();
            by_height.sort_unstable_by(|a, b| a.point.z.total_cmp(&b.point.z));
            for inner in &mut self.garments {
                if let Garment::Close(inner) = inner {
                    inner.cover(&by_height);
                }
            }
            let cloth = Box::new(Close::new(p, &self.walk, region));
            self.garments.push(Garment::Close(cloth));
        }
        self.grow(p.nodes.len());
    }

    fn grow(&mut self, nodes: usize) {
        for all in [&mut self.next, &mut self.last, &mut self.draw] {
            all.resize(all.len() + nodes, Correction::ID);
        }
    }

    pub fn len(&self) -> usize {
        self.next.len()
    }

    /// Which of the pieces he wears from now on, in the order in which they
    /// were added.
    pub fn wear(&mut self, pieces: impl Iterator<Item = bool>) {
        let mut needed = vec![false; self.garments.len()];
        for (&garment, on) in self.carriers.iter().zip(pieces) {
            needed[garment] |= on;
        }
        for (worn, needed) in self.worn.iter_mut().zip(needed) {
            if !needed {
                *worn = Worn::Off;
            } else if *worn == Worn::Off {
                *worn = Worn::Fresh;
            }
        }
        self.tick = None;
    }

    /// The weave as it was last drawn in a live pose.
    pub(crate) fn state(&self) -> &[Correction] {
        &self.next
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
        let solve = |g: &mut Garment, fresh: bool, out: &mut [Correction]| {
            g.tick(&f, reset || fresh, air, out);
        };
        solve_panels(&mut self.garments, &mut self.worn, &mut self.next, &solve);
        self.tick = Some(tick);
    }

    pub fn sample(&mut self, now: f32, weather: Sample) -> &[Correction] {
        self.previous = None;
        let air = Air {
            velocity: self.local_drift * weather.drift * 6.5,
            moisture: weather.wetness,
            water: DRY,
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
