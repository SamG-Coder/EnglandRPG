//! One blade against one body. The edge does work on every cell of uncut
//! tissue it enters, so speed, angle and what lies in the way decide how
//! deep it goes. A slow or flat blade only pushes, and so does one that has
//! armour before it. Flesh on both sides of a deep cut holds the blade until
//! it is drawn out.
use super::{
    Blade,
    anatomy::{Anatomy, BONE, Bounds, CLOTH, CUT, FLESH, MUSCLE, ORGANS, SKIN, VESSELS},
    armour::{self, Cover},
    response::{HEAD, REGIONS, region},
    sword::Body,
    wound::{Depths, Hit},
};
use crate::people::{Frame, Rigid};
use glam::Vec3;

const LANES: usize = 175;
/// The blade never crosses more than half a cell between two samples.
const STRIDE: f32 = 0.004;
/// A point opens a slot of this width as it is pushed in.
const POINT: f32 = 0.014;

/// Work in joules to part one square metre, tuned as a game model against
/// whole sections of the fitted limbs. A sound cut takes off a forearm and
/// stops in a thigh or a neck. Bone surfaces fill whole 8 mm cells, so the
/// figure for bone allows for more area than a real shaft has. The skull is
/// a closed vault of dense bone and takes far more.
fn cost(layers: u8, joint: usize) -> f32 {
    if layers & BONE != 0 {
        return if region(joint) == HEAD {
            33_000.
        } else {
            11_000.
        };
    }
    let bulk = if layers & MUSCLE != 0 {
        1_600.
    } else if layers & VESSELS != 0 {
        1_200.
    } else if layers & ORGANS != 0 {
        1_000.
    } else if layers & FLESH != 0 {
        700.
    } else {
        0.
    };
    bulk + if layers & SKIN != 0 { 1_600. } else { 0. }
        + if layers & CLOTH != 0 { 700. } else { 0. }
}

/// Newtons that a metre of blade can lean on a body without parting it,
/// and how much of that it needs to slide.
const PUSH: f32 = 9_000.;
const RUB: f32 = 0.28;
/// Joules in the lightest blow worth noticing.
const NOTICE: f32 = 1.2;
/// Drag on a metre of buried blade, along the cut and across it.
const DRAG: f32 = 120.;
const HOLD: f32 = 900.;
/// The slowest edge that opens skin or cloth, in metres a second. Bone has
/// to be struck. Leaning on it does nothing.
const BITE: f32 = 2.2;
const CHOP: f32 = 2.8;
/// Beyond this angle the flat lands instead of the edge.
const FLAT: f32 = 0.42;
/// The edge has stopped once it opens less than this, in m² a second.
const SETTLED: f32 = 0.02;

/// A joint that the blade may meet during this step.
#[derive(Clone, Copy)]
pub(super) struct Near {
    bounds: Bounds,
    from: Rigid,
    to: Rigid,
}

#[cfg(test)]
impl Near {
    pub fn joint(&self) -> usize {
        self.bounds.joint
    }
}

/// Collect the joints in reach of a moving blade. Returns the farthest it
/// travels relative to any of them.
pub(super) fn reach(
    anatomy: &Anatomy,
    blades: [Blade; 2],
    frames: [&Frame; 2],
    near: &mut Vec<Near>,
) -> f32 {
    near.clear();
    let mut travel = 0f32;
    let middle = (blades[0].base + blades[0].tip) * 0.5;
    if (middle - frames[1].root).truncate().length() > 2.4 {
        return 0.;
    }
    for bounds in anatomy.bounds() {
        let from = frames[0].joint(bounds.joint);
        let to = frames[1].joint(bounds.joint);
        let a = blades[0].local(from);
        let b = blades[1].local(to);
        let lo = a.base.min(a.tip).min(b.base).min(b.tip) - 0.04;
        let hi = a.base.max(a.tip).max(b.base).max(b.tip) + 0.04;
        if bounds.overlap(lo, hi) {
            travel = travel
                .max(a.base.distance(b.base))
                .max(a.tip.distance(b.tip));
            near.push(Near {
                bounds: *bounds,
                from,
                to,
            });
        }
    }
    travel
}

/// Equal parts that keep every sample within half a cell of the last.
pub(super) fn parts(travel: f32) -> usize {
    ((travel / STRIDE).ceil() as usize).clamp(3, 48)
}

/// One place along the blade.
#[derive(Clone, Copy, Default)]
struct Lane {
    /// The cell under the edge, plus one.
    cell: u32,
    stamp: u32,
    parting: bool,
    /// How deep the edge now lies.
    sunk: f32,
    slit: Slit,
    /// Armour that it met on its way in and pushes before it.
    cover: Cover,
}

/// What one place along the blade has opened in one part of the body.
#[derive(Clone, Copy, Default)]
struct Slit {
    region: usize,
    depth: f32,
    through: Depths,
    /// Where it first met flesh, in the bind pose.
    entry: Option<Vec3>,
    joint: usize,
    spine: Vec3,
    inward: Vec3,
}

/// Everything parted since the edge last stood still.
struct Bite {
    point: Vec3,
    velocity: Vec3,
    /// Bind-space joint, place, blade axis and travel at first touch.
    first: (usize, Vec3, Vec3, Vec3),
    along: f32,
    parts: [Part; REGIONS],
    /// Work that the wearer feels.
    joules: f32,
    age: f32,
    /// Armour that has held so far.
    held: Cover,
}

#[derive(Clone, Copy, Default)]
struct Part {
    layers: u8,
    area: Depths,
    /// Its share of the work.
    work: f32,
}

#[derive(Clone, Copy)]
struct Touch {
    lane: usize,
    joint: usize,
    cell: usize,
    layers: u8,
    /// Area opened and distance covered each second at the present speed.
    rate: f32,
    pace: f32,
    across: f32,
    parts: bool,
}

pub(super) struct Contact {
    /// From one place on the blade that last met the body to the next.
    pitch: f32,
    lanes: Box<[Lane; LANES]>,
    /// Slits whose place along the blade has gone on into another part.
    past: Vec<(usize, Slit)>,
    touches: Vec<Touch>,
    bite: Option<Bite>,
    stamp: u32,
    engaged: bool,
    open: bool,
    /// One bit for every part of the body already reported open, and whether
    /// a blow with the flat was.
    told: u16,
    knocked: bool,
    quiet: f32,
    /// Seconds since this blade last lay in the body.
    apart: f32,
    /// The first joint opened and the way in, in its bind space.
    way: (usize, Vec3),
    /// Joules spent on armour since the blade came, and the pieces that it
    /// has come through.
    strain: f32,
    through: Cover,
}

impl Default for Contact {
    fn default() -> Self {
        Self {
            pitch: 0.,
            lanes: Box::new([Lane::default(); LANES]),
            past: vec![],
            touches: Vec::with_capacity(LANES),
            bite: None,
            stamp: 0,
            engaged: false,
            open: false,
            told: 0,
            knocked: false,
            quiet: 0.,
            apart: 1.,
            way: (0, Vec3::ZERO),
            strain: 0.,
            through: 0,
        }
    }
}

/// Weighted places along the blade, reduced to two equal points that carry
/// the same force and moment.
#[derive(Default)]
struct Spread {
    sum: f32,
    first: f32,
    second: f32,
    carry: Vec3,
    side: f32,
}

impl Spread {
    fn add(&mut self, along: f32, weight: f32, carry: Vec3, side: f32) {
        self.sum += weight;
        self.first += weight * along;
        self.second += weight * along * along;
        self.carry += carry * weight;
        self.side += side * weight;
    }

    fn pair(&self) -> [f32; 2] {
        let mean = self.first / self.sum;
        let half = (self.second / self.sum - mean * mean).max(0.).sqrt();
        [mean - half, mean + half]
    }
}

/// Armour that the blade leans on during one part of a step.
#[derive(Default)]
struct Guard {
    held: Cover,
    /// The point is driven at it.
    point: bool,
    /// The part of the weight whose work goes on into the wearer.
    felt: f32,
    /// More weight from the wearer beside the blade.
    beside: f32,
}

impl Guard {
    /// The weight of one place along a blade that does not part what is there.
    /// `pitch` is the length of the blade that the place stands for.
    fn add(&mut self, pitch: f32, held: Cover, deep: bool, thrust: bool) -> f32 {
        if held == 0 {
            self.felt += pitch;
            return pitch;
        }
        let push = armour::push(held, deep);
        self.point |= thrust;
        self.held |= held;
        self.beside = self.beside.max(armour::DENT * push);
        self.felt += pitch * push * armour::felt(held, deep);
        pitch * push
    }
}

impl Contact {
    pub fn reset(&mut self) {
        *self = Self::default();
    }

    /// Whether this blade lies in the body now.
    pub fn engaged(&self) -> bool {
        self.engaged
    }

    /// Time passes with the body out of reach.
    pub fn clear(&mut self, h: f32) {
        self.apart += h;
    }

    /// The blade does not lie in the body any more.
    pub fn away(&mut self, anatomy: &mut Anatomy, h: f32) {
        self.stamp += 1;
        self.leave(anatomy);
        if std::mem::take(&mut self.engaged) {
            self.apart = 0.;
            (self.strain, self.through) = (0., 0);
        }
        self.apart += h;
    }

    /// Metres of blade held deep enough to need drawing out.
    #[cfg(test)]
    pub fn buried(&self) -> f32 {
        self.lanes
            .iter()
            .filter(|l| l.cell != 0 && l.sunk > 0.012)
            .count() as f32
            * self.pitch
    }

    /// Resist one part of a step. `t` is the place within the step of `dt`
    /// seconds and `h` the length of the part. A loose blade must first have
    /// been clear of the body. Returns the impulse handed to the body and
    /// where it acts.
    #[allow(clippy::too_many_arguments)]
    pub fn press(
        &mut self,
        body: &mut Body,
        anatomy: &mut Anatomy,
        near: &[Near],
        t: f32,
        dt: f32,
        h: f32,
        loose: bool,
    ) -> Option<(Vec3, Vec3, usize)> {
        self.stamp += 1;
        self.touches.clear();
        let blade = body.blade();
        let length = blade.make.length();
        let half_width = |along| blade.make.half_width(along);
        let pitch = length / (LANES - 1) as f32;
        self.pitch = pitch;
        let axis = (blade.tip - blade.base) / length;
        let flat = axis.cross(blade.edge);
        let mut force = Spread::default();
        let mut hold = Spread::default();
        let mut blunt = Spread::default();
        let mut outward = Vec3::ZERO;
        let mut stopped = 0;
        let mut guard = Guard::default();
        for n in near {
            let joint = n.bounds.joint;
            let place = n.from.between(n.to, t);
            let turn = place.rotation.conjugate();
            let local = blade.local(place);
            let spine = (local.tip - local.base) / length;
            let Some([u, v]) = n.bounds.interval(local.base, local.tip - local.base, 0.022) else {
                continue;
            };
            let drift = |p: Vec3| (n.to.point(p) - n.from.point(p)) / dt;
            let carry = [drift(local.base), drift(local.tip)];
            let speed = [
                turn * (body.velocity_at(blade.base - body.position) - carry[0]),
                turn * (body.velocity_at(blade.tip - body.position) - carry[1]),
            ];
            let end = (LANES - 1) as f32;
            for i in (u * end) as usize..=((v * end).ceil() as usize).min(LANES - 1) {
                let lane = &mut self.lanes[i];
                if lane.stamp == self.stamp {
                    continue;
                }
                let along = i as f32 / end;
                let v = speed[0].lerp(speed[1], along);
                let across = v - spine * v.dot(spine);
                let leading = across.dot(local.edge);
                let side = if leading < 0. { -1. } else { 1. };
                let p =
                    local.base + spine * (along * length) + local.edge * (side * half_width(along));
                let Some((cell, layers)) = anatomy.cell(p, joint) else {
                    continue;
                };
                if !self.engaged && (loose && self.apart < 0.10) {
                    self.apart = 0.;
                    return None;
                }
                lane.stamp = self.stamp;
                let pace = across.length();
                let total = v.length().max(1e-4);
                let thrust = if i == LANES - 1 {
                    v.dot(spine).max(0.)
                } else {
                    0.
                };
                let rate = pitch * pace + POINT * thrust;
                let fresh = layers & CUT == 0;
                let edge = leading.abs() / pace.max(1e-4);
                let swift = if layers & BONE != 0 {
                    total > CHOP
                } else {
                    self.open || total > BITE
                };
                let body_cell = layers & !(CLOTH | CUT) != 0;
                // What it meets on the way in stays before the edge. One that
                // came by a gap has nothing before it, though the flesh there
                // lies under armour too.
                let over = anatomy.cover(cell) & !self.through;
                if lane.cell == 0 || !body_cell {
                    lane.cover |= over;
                }
                let held = if fresh { lane.cover & over } else { 0 };
                let solid = body_cell || held != 0;
                let sharp = !blade.make.is_blunt() && (edge > FLAT || thrust > pace);
                let parts = fresh && held == 0 && swift && sharp;
                let mut load = if solid { DRAG * pitch } else { 0. };
                let moving = carry[0].lerp(carry[1], along);
                if parts {
                    // Only what it opens sideways suffers from a poor angle.
                    let angle = edge.max(FLAT).powi(-4);
                    let opened = pitch * pace * angle + POINT * thrust;
                    load += cost(layers, joint) * opened / total;
                } else if fresh && solid {
                    // Deep inside there is no surface. The edge then stays
                    // where it is, whichever way it is pushed.
                    if stopped % 8 == 0 {
                        let out = anatomy.outward(p, layers).unwrap_or(-v / total);
                        outward += place.rotation * out;
                    }
                    stopped += 1;
                    let weight = guard.add(pitch, held, body_cell, thrust > pace);
                    blunt.add(along, weight, moving, side);
                }
                force.add(along, load, moving, side);
                let deep = (lane.sunk * 25.).min(1.) * pitch;
                if body_cell && deep > 0. {
                    hold.add(along, deep, moving, side);
                }
                let struck = solid && fresh && total > BITE;
                if (parts || struck) && self.bite.is_none() {
                    let q = blade.base
                        + axis * (along * length)
                        + blade.edge * (side * half_width(along));
                    self.bite = Some(Bite {
                        point: q,
                        velocity: place.rotation * v,
                        first: (joint, p, spine.normalize(), v / total),
                        along,
                        parts: [Part::default(); REGIONS],
                        joules: 0.,
                        age: 0.,
                        held: 0,
                    });
                    self.quiet = 0.;
                }
                let region = region(joint);
                let slit = &mut lane.slit;
                if parts && slit.region != region {
                    let old = std::mem::replace(
                        slit,
                        Slit {
                            region,
                            ..Slit::default()
                        },
                    );
                    if old.entry.is_some() {
                        self.past.push((i, old));
                    }
                }
                if parts && body_cell && slit.entry.is_none() {
                    slit.entry = Some(p);
                    slit.joint = joint;
                    slit.spine = spine.normalize();
                    slit.inward = across.normalize_or(v / total);
                    if !self.open {
                        self.open = true;
                        self.way = (joint, slit.inward);
                    }
                }
                let inward = if slit.entry.is_some() {
                    slit.inward
                } else if self.way.0 == joint {
                    self.way.1
                } else {
                    Vec3::ZERO
                };
                self.touches.push(Touch {
                    lane: i,
                    joint,
                    cell,
                    layers,
                    rate,
                    pace: pace + thrust,
                    across: across.dot(inward),
                    parts,
                });
            }
        }
        if self.touches.is_empty() {
            self.away(anatomy, h);
            return None;
        }
        self.engaged = true;

        let mut given = Vec3::ZERO;
        let mut centre = Vec3::ZERO;
        let mut pushed = 0.;
        let mut share = 0.;
        let mut work = 0.;
        if force.sum > 0. {
            let carry = force.carry / force.sum;
            let side = force.side / force.sum;
            for along in force.pair() {
                let q = blade.base
                    + axis * (along * length)
                    + blade.edge * (side * half_width(along.clamp(0., 1.)));
                let arm = q - body.position;
                let v = body.velocity_at(arm) - carry;
                let speed = v.length();
                if speed < 1e-6 {
                    continue;
                }
                let dir = v / speed;
                let mass = body.effective_mass(arm, dir);
                let j = (0.5 * force.sum * h).min(mass * speed);
                body.impulse(arm, -dir * j);
                given += dir * j;
                centre += q * j;
                pushed += j;
                // What is left of the speed carries the edge through this part.
                share += 0.5 * (1. - j / (mass * speed));
                work += j * speed - 0.5 * j * j / mass;
            }
        }
        let outward = outward.normalize_or_zero();
        let mut leant = 0.;
        if blunt.sum > 0. && outward != Vec3::ZERO {
            let carry = blunt.carry / blunt.sum;
            let side = blunt.side / blunt.sum;
            for along in blunt.pair() {
                let q = blade.base
                    + axis * (along * length)
                    + blade.edge * (side * half_width(along.clamp(0., 1.)));
                let arm = q - body.position;
                let v = body.velocity_at(arm) - carry;
                let into = -v.dot(outward);
                if into <= 0. {
                    continue;
                }
                let mass = body.effective_mass(arm, outward);
                let j = (0.5 * PUSH * (blunt.sum + guard.beside) * h).min(mass * into);
                body.impulse(arm, outward * j);
                given -= outward * j;
                centre += q * j;
                pushed += j;
                work += j * into - 0.5 * j * j / mass;
                leant += j * into - 0.5 * j * j / mass;
                let slide = (body.velocity_at(arm) - carry).reject_from_normalized(outward);
                if let Some(dir) = slide.try_normalize() {
                    let mass = body.effective_mass(arm, dir);
                    let rub = (RUB * j).min(mass * slide.length());
                    body.impulse(arm, -dir * rub);
                    given += dir * rub;
                }
            }
        }
        if hold.sum > 0. {
            let carry = hold.carry / hold.sum;
            for along in hold.pair() {
                let q = blade.base + axis * (along * length);
                let arm = q - body.position;
                let slip = (body.velocity_at(arm) - carry).dot(flat);
                let limit = 0.5 * HOLD * hold.sum * h;
                let j = (slip * body.effective_mass(arm, flat)).clamp(-limit, limit);
                body.impulse(arm, -flat * j);
                // He gives with a tug that he can feel coming.
                given += flat * (0.35 * j);
            }
        }
        let point = if pushed > 0. {
            centre / pushed
        } else {
            (blade.base + blade.tip) * 0.5
        };

        let mut opened = 0.;
        for k in 0..self.touches.len() {
            let touch = self.touches[k];
            let lane = &mut self.lanes[touch.lane];
            if lane.cell != touch.cell as u32 + 1 {
                if lane.cell != 0 && lane.parting {
                    anatomy.part(lane.cell as usize - 1);
                }
                lane.cell = touch.cell as u32 + 1;
                lane.parting = false;
            }
            let body_cell = touch.layers & !(CLOTH | CUT) != 0;
            if body_cell {
                lane.sunk = (lane.sunk + touch.across * h * share).max(0.);
            }
            if !touch.parts {
                continue;
            }
            lane.parting = true;
            let area = touch.rate * h * share;
            let distance = touch.pace * h * share;
            let layers = touch.layers & !CUT;
            lane.slit.through.add(layers, distance);
            if body_cell {
                lane.slit.depth += distance;
                opened += area;
            }
            if let Some(bite) = &mut self.bite {
                let part = &mut bite.parts[region(touch.joint)];
                part.layers |= layers;
                part.area.add(layers, area);
                part.work += area * cost(layers, touch.joint);
            }
        }
        self.leave(anatomy);
        if guard.held != 0 {
            self.strain += leant;
            if armour::opens(guard.held, self.strain, guard.point) {
                self.through |= guard.held;
            }
            work -= leant * (1. - guard.felt / blunt.sum);
        }
        if let Some(bite) = &mut self.bite {
            bite.joules += work;
            bite.age += h;
            bite.held |= guard.held;
        }
        self.quiet = if opened > SETTLED * h {
            0.
        } else {
            self.quiet + h
        };
        let joint = self.touches[self.touches.len() / 2].joint;
        (given != Vec3::ZERO).then_some((point, given, joint))
    }

    /// Cells that no part of the edge lies in any more.
    fn leave(&mut self, anatomy: &mut Anatomy) {
        for lane in self.lanes.iter_mut() {
            if lane.cell != 0 && lane.stamp != self.stamp {
                if lane.parting {
                    anatomy.part(lane.cell as usize - 1);
                }
                lane.cell = 0;
                lane.parting = false;
                lane.cover = 0;
            }
        }
    }

    /// The finished blow, once the edge has stopped or come out again. It has
    /// one entry for every part of the body it opened, the worst first. A
    /// blade that then goes deeper reports the same openings again.
    pub fn finish(&mut self) -> Vec<Hit> {
        let fresh = self.told == 0;
        let least = if fresh { NOTICE } else { 0.2 };
        if let Some(bite) = &self.bite
            && self.engaged
        {
            let [quiet, age] = if fresh { [0.022, 0.10] } else { [0.050, 0.16] };
            // Slow sawing adds up until there is something to tell.
            if self.quiet < quiet && bite.age < age || !fresh && bite.joules < least {
                return vec![];
            }
        }
        let mut hits = self.bite.take().map_or(vec![], |bite| self.describe(&bite));
        let joules: f32 = hits.iter().map(|h| h.joules).sum();
        if joules < least {
            hits.clear();
        }
        for hit in &hits {
            if hit.cuts() {
                self.told |= 1 << region(hit.joint);
            } else {
                self.knocked = true;
            }
        }
        // Out again and ready for another blow. A flat that bounces is one.
        if !self.engaged && (self.open || self.knocked && self.apart > 0.08) {
            *self = Self {
                apart: self.apart,
                stamp: self.stamp,
                ..Self::default()
            };
        }
        hits
    }

    fn describe(&self, bite: &Bite) -> Vec<Hit> {
        let work: f32 = bite.parts.iter().map(|p| p.work).sum();
        let blow = Hit {
            joint: bite.first.0,
            point: bite.point,
            velocity: bite.velocity,
            entry: bite.first.1,
            along: bite.along,
            layers: 0,
            spine: bite.first.2,
            inward: bite.first.3,
            length: 0.,
            depth: 0.,
            through: Depths::default(),
            area: Depths::default(),
            joules: bite.joules,
            energy: 0.,
            age: bite.age,
            again: false,
            held: bite.held,
        };
        let mut hits = vec![];
        for (r, part) in bite.parts.iter().enumerate() {
            let mut slits: Vec<(usize, &Slit)> = self
                .past
                .iter()
                .map(|(i, slit)| (*i, slit))
                .chain(self.lanes.iter().map(|l| &l.slit).enumerate())
                .filter(|(_, s)| s.region == r && s.entry.is_some())
                .collect();
            slits.sort_unstable_by_key(|(i, _)| *i);
            let Some((_, deepest)) = slits
                .iter()
                .max_by(|a, b| a.1.depth.total_cmp(&b.1.depth))
                .filter(|(_, s)| part.work > 0. && s.depth >= 0.0015)
            else {
                continue;
            };
            let (middle, slit) = slits[slits.len() / 2];
            let entry = slit.entry.unwrap_or_default();
            hits.push(Hit {
                joint: slit.joint,
                entry,
                along: middle as f32 / (LANES - 1) as f32,
                layers: part.layers,
                spine: slit.spine,
                inward: slit.inward,
                length: slits.len() as f32 * self.pitch,
                depth: deepest.depth,
                through: deepest.through,
                area: part.area,
                joules: bite.joules * part.work / work,
                again: self.told & 1 << r != 0,
                ..blow
            });
        }
        if hits.is_empty() && self.told == 0 && !self.knocked {
            // The flat, or an edge that never got through the skin.
            hits.push(blow);
        }
        for hit in &mut hits {
            hit.energy = (hit.joules / 30.).min(1.2);
        }
        hits.sort_by(|a, b| b.joules.total_cmp(&a.joules));
        hits
    }
}
