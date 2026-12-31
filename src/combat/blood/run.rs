//! Beads and runs on skin, leather and steel. A bead holds on until it is
//! heavy enough, then slides, leaving a film behind it. The next one finds
//! the wet track easier, so runs feed each other and gather at low points.
use super::{
    field::{Field, Stuff},
    seep::drift,
    sheet::Cell,
    stage::room_of,
};
use crate::people::{Rigid, Weights};
#[cfg(test)]
use crate::scene::ROOMS;
use glam::Vec3;

/// Beads on one man and his blade, and on all together. Whoever has none yet
/// gets one all the same.
const OF_ONE: usize = 160;
const OF_ALL: usize = 640;
#[cfg(test)]
pub(super) const BEADS: usize = OF_ALL + ROOMS;
pub(super) const DT: f32 = 1. / 120.;
const G: f32 = 9.81;
/// Weight over surface tension for a bead of one cubic millimetre, at 1 g.
const BOND: f32 = 0.186;
/// Pull at which a bead lets go of a dry and of a wet surface.
const DRY: f32 = 0.92;
const WET: f32 = 0.34;
/// Largest bead that can hang from skin, cubic millimetres.
pub(super) const HANGING: f32 = 42.;
/// Seconds after which a resting bead has set.
const SET: f32 = 38.;

#[derive(Clone, Copy)]
pub(super) struct Bead {
    pub coat: usize,
    pub at: Vec3,
    pub normal: Vec3,
    /// Cubic millimetres.
    pub volume: f32,
    /// Metres per second in the space of the mesh.
    pub velocity: Vec3,
    /// From a bead on dry skin to a low swell in a stream that already runs.
    pub stream: f32,
    pub idle: f32,
    /// Seconds since it was last moved. Slow beads take fewer, longer steps.
    pub wait: f32,
    /// Where the picture last showed it, and how large.
    pub shown: (Vec3, f32),
    pub known: Option<Known>,
    /// Where its surface was in the world at the last tick.
    pub place: Option<Rigid>,
}

/// What lies around a bead. Looked up again after a few millimetres.
#[derive(Clone, Copy)]
pub(super) struct Known {
    pub at: Vec3,
    pub weights: Weights,
    /// Garment over this surface, the cell of it that is closest and how
    /// firmly it lies on, from zero to one.
    pub cover: Option<(usize, u32, f32)>,
}

impl Bead {
    /// Half width on the surface, in metres.
    pub fn radius(&self) -> f32 {
        // Large puddles spread out at a fixed depth.
        let r = 1.15 * self.volume.max(0.).cbrt();
        r.max((self.volume / (std::f32::consts::PI * 0.95)).sqrt()) * 0.001
    }

    /// Half length behind and in front of the middle, and half width.
    fn shape(&self) -> [f32; 3] {
        let r = self.radius();
        let back = (self.velocity.length() * 9.).min(1.1) + 4.2 * self.stream;
        let wide = 1. - 0.22 * self.stream;
        [r * (1. + back), r * (1. + 1.6 * self.stream), r * wide]
    }

    /// What is left dries where it lies. Returns what found no room.
    fn set(&self, field: &mut Field) -> f32 {
        let bead = self.swell(0.);
        field.spread(self.coat, self.at, bead.reach, self.volume, |c| {
            bead.height(c)
        })
    }

    /// Its outline, as the mean over squares `2 * half` wide if a picture has
    /// only that many places. A small bead would have corners otherwise.
    pub fn swell(&self, half: f32) -> Swell {
        let shape = self.shape();
        let mean = |[back, front, wide]: [f32; 3]| wide * 0.5 * (back + front);
        // From a cap towards a bump that is flat at its rim. This spread and
        // this share follow the exact mean to a few per cent.
        let soft = (13. * half * half / mean(shape)).min(1.);
        let more = 4. * (3. - soft) / (2. - soft);
        let shape = shape.map(|r| ((r * r / 6. + half * half / 3.) * more).sqrt());
        let [back, front, wide] = shape;
        let area = std::f32::consts::PI * mean(shape) * 1e6;
        Swell {
            coat: self.coat,
            at: self.at,
            normal: self.normal,
            way: self.velocity.normalize_or_zero(),
            reach: back,
            front,
            wide,
            peak: 6. * self.volume / ((3. - soft) * area),
            soft,
        }
    }
}

/// The outline of one bead, worked out once for all cells under it.
#[derive(Clone, Copy)]
pub(super) struct Swell {
    pub coat: usize,
    pub at: Vec3,
    normal: Vec3,
    way: Vec3,
    /// Half length behind the middle, which is the longest of the three.
    pub reach: f32,
    front: f32,
    wide: f32,
    peak: f32,
    /// How flat it is at its rim, from nothing to one.
    soft: f32,
}

impl Swell {
    /// Height in millimetres above a point of the surface.
    pub fn height(&self, c: &Cell) -> f32 {
        let d = c.point - self.at;
        let far = d.length_squared();
        if far > self.reach * self.reach {
            return 0.;
        }
        // A moving bead is drawn out behind and blunt in front.
        let s = d.dot(self.way);
        let long = if s < 0. { self.reach } else { self.front };
        let mut q = (far - s * s) / (self.wide * self.wide) + s * s / (long * long);
        if q >= 1. || c.normal.dot(self.normal) < 0.2 {
            return 0.;
        }
        // Surface tension keeps a small one round. The rim of a puddle
        // follows the skin.
        let loose = ((self.wide - 0.005) / 0.005).clamp(0., 1.);
        if loose > 0. {
            let rim = 0.75 * drift(c.point * 80.) + 0.25 * drift(c.point * 230.);
            q *= 1. + 1.3 * loose * rim;
            if q >= 1. {
                return 0.;
            }
        }
        let x = 1. - q;
        self.peak * x * (1. - self.soft + self.soft * x)
    }
}

/// What a bead meets while it moves.
pub(super) struct Local {
    /// Gravity less the motion of the surface, metres per second squared.
    pub pull: Vec3,
    /// Millimetres per second that cloth lying on this surface can take.
    pub thirst: f32,
    /// Where the surface is, and the world velocity of this point of it.
    pub place: Rigid,
    pub carry: Vec3,
}

pub(super) enum Left {
    /// It came off here in the world. `force` is what pulled at it, in
    /// metres per second squared.
    Fell {
        at: Vec3,
        volume: f32,
        velocity: Vec3,
        force: f32,
    },
    /// Cloth against the skin took it up, at this cell of that garment.
    Soaked {
        coat: usize,
        cell: u32,
        volume: f32,
        /// Surface, place and normal that it came from.
        from: (usize, Vec3, Vec3),
    },
}

#[derive(Default)]
pub(super) struct Runs {
    pub beads: Vec<Bead>,
    tick: u32,
    /// How wide each of them is, for `join`.
    radii: Vec<f32>,
}

impl Runs {
    pub fn clear(&mut self) {
        self.beads.clear();
        self.tick = 0;
    }

    pub fn volume(&self) -> f64 {
        self.beads.iter().map(|b| f64::from(b.volume)).sum()
    }

    /// Put blood on a surface as one bead. It joins a bead that is already
    /// there. When all are taken it becomes part of the nearest one on him.
    pub fn place(&mut self, coat: usize, at: Vec3, normal: Vec3, volume: f32) {
        if volume <= 0. {
            return;
        }
        let new = Bead {
            coat,
            at,
            normal,
            volume,
            velocity: Vec3::ZERO,
            stream: 0.,
            idle: 0.,
            wait: 0.,
            shown: (at, 0.),
            known: None,
            place: None,
        };
        let own = |b: &Bead| room_of(b.coat) == room_of(coat);
        let his = self.beads.iter().filter(|b| own(b)).count();
        let full = his >= OF_ONE || self.beads.len() >= OF_ALL;
        let near = self
            .beads
            .iter_mut()
            .filter(|b| b.coat == coat || full && own(b))
            .min_by(|a, b| {
                a.at.distance_squared(at)
                    .total_cmp(&b.at.distance_squared(at))
            });
        if let Some(b) = near
            && (full || b.at.distance(at) < 0.8 * (b.radius() + new.radius()))
        {
            b.volume += volume;
            b.idle = 0.;
        } else {
            self.beads.push(new);
        }
    }

    /// Let the beads at some places dry there, as on a limb that has come off.
    /// Returns what found no room.
    pub fn dry(&mut self, field: &mut Field, mut there: impl FnMut(&Bead) -> bool) -> f32 {
        let mut rest = 0.;
        let mut i = 0;
        while i < self.beads.len() {
            let b = self.beads[i];
            if there(&b) {
                rest += b.set(field);
                self.show(field, &b);
                self.beads.swap_remove(i);
            } else {
                i += 1;
            }
        }
        rest
    }

    /// One tick for every bead that `local` describes. `end` says whether the
    /// surface stops short of a place that a bead is about to reach.
    pub fn step(
        &mut self,
        field: &mut Field,
        mut local: impl FnMut(&mut Bead) -> Local,
        end: impl Fn(&Bead, Vec3) -> bool,
        left: &mut Vec<Left>,
    ) {
        let mut i = 0;
        self.tick = self.tick.wrapping_add(1);
        while i < self.beads.len() {
            let mut b = self.beads[i];
            // A bead at rest only needs a look now and then, and a slow one
            // hardly crosses a cell in a sixtieth of a second.
            let ticks = match b.velocity.length_squared() {
                0. if b.idle > 0.25 => 8.,
                v if v < 0.12 * 0.12 => 2.,
                _ => 1.,
            };
            b.wait += DT;
            if b.wait < (ticks - 0.5) * DT {
                self.beads[i].wait = b.wait;
                i += 1;
                continue;
            }
            let keep = Self::travel(&mut b, field, &mut local, &end, left);
            if keep {
                b.wait = 0.;
                self.beads[i] = b;
                i += 1;
            } else {
                self.show(field, &b);
                self.beads.swap_remove(i);
            }
        }
        if self.tick.is_multiple_of(2) {
            self.join();
        }
        for i in 0..self.beads.len() {
            let b = self.beads[i];
            let r = b.shape()[0];
            let (p, was) = b.shown;
            // A swell in a stream hardly changes the picture as it passes.
            let far = 0.0006 + 0.0028 * b.stream;
            if p.distance_squared(b.at) > far * far || (r - was).abs() > 0.0003 + 0.12 * r {
                self.show(field, &b);
                self.beads[i].shown = (b.at, r);
            }
        }
    }

    /// Redraw the bricks under a bead, where it was and where it is.
    fn show(&self, field: &mut Field, b: &Bead) {
        let sheet = field.coats[b.coat].sheet.clone();
        let edge = 8. * sheet.step;
        let mut last = [u32::MAX; 24];
        let mut n = 0;
        let [back, front, wide] = b.shape();
        let dir = b.velocity.normalize_or_zero();
        // The middle line of the old and of the new outline.
        let lines = [
            (b.shown.0, b.shown.0 - dir * b.shown.1, b.shown.1 > 0.),
            (
                b.at + dir * (front - wide),
                b.at - dir * (back - wide),
                true,
            ),
        ];
        let half = wide + sheet.step;
        for (from, to, used) in lines {
            if !used {
                continue;
            }
            let parts = (from.distance(to) / (0.5 * edge)).ceil();
            for i in 0..=parts as usize {
                let p = from.lerp(to, i as f32 / parts.max(1.));
                let lo = ((p - half) / edge).floor().as_ivec3();
                let hi = ((p + half) / edge).floor().as_ivec3();
                for z in lo.z..=hi.z {
                    for y in lo.y..=hi.y {
                        for x in lo.x..=hi.x {
                            let Some(brick) = sheet.brick(glam::IVec3::new(x, y, z)) else {
                                continue;
                            };
                            if last.contains(&brick) {
                                continue;
                            }
                            last[n % 24] = brick;
                            n += 1;
                            if field.open(b.coat, brick) {
                                field.touch(b.coat, brick);
                            }
                        }
                    }
                }
            }
        }
    }

    fn travel(
        b: &mut Bead,
        field: &mut Field,
        local: &mut impl FnMut(&mut Bead) -> Local,
        end: &impl Fn(&Bead, Vec3) -> bool,
        left: &mut Vec<Left>,
    ) -> bool {
        let here = local(b);
        let dt = b.wait;
        b.place = Some(here.place);
        let force = here.pull.length();
        let fell = |at: Vec3, volume: f32, velocity: Vec3| Left::Fell {
            at: here.place.point(at),
            volume,
            velocity: here.carry + here.place.rotation * velocity,
            force,
        };
        let sheet = field.coats[b.coat].sheet.clone();
        let base = field.coats[b.coat].base;
        let steel = field.coats[b.coat].stuff == Stuff::Steel;
        b.idle += dt;
        let r = b.radius();
        if here.thirst > 0. {
            // Cloth lying on the skin drinks through the whole footprint.
            let area = std::f32::consts::PI * r * r * 1e6;
            let v = (here.thirst * area * dt).min(b.volume);
            b.volume -= v;
            if let Some((coat, cell, _)) = b.known.and_then(|k| k.cover) {
                left.push(Left::Soaked {
                    coat,
                    cell,
                    volume: v,
                    from: (b.coat, b.at, b.normal),
                });
            }
            if b.volume < 0.4 {
                field.spread(b.coat, b.at, 0.0015, b.volume, |_| 1.);
                return false;
            }
        }
        let normal = b.normal;
        let lift = here.pull.dot(normal);
        let tangent = here.pull - normal * lift;
        let strength = tangent.length();
        // Beads fall when they hang too heavily or are thrown off.
        let limit = HANGING * G / lift.max(0.35 * strength).max(1e-3);
        if (lift > 0.25 * strength && b.volume > limit) || b.volume * lift.max(strength) > 2400. {
            let gone = b.volume * if steel { 0.86 } else { 0.76 };
            b.volume -= gone;
            // Under a garment it falls no further than that.
            left.push(match b.known.and_then(|k| k.cover) {
                Some((coat, cell, _)) => Left::Soaked {
                    coat,
                    cell,
                    volume: gone,
                    from: (b.coat, b.at, b.normal),
                },
                None => fell(b.at + normal * r, gone, b.velocity),
            });
            b.idle = 0.;
        }
        let dir = tangent / strength.max(1e-6);
        // Look at the film just ahead and to both sides.
        let side = normal.cross(dir);
        let mut film = [0f32; 3];
        let mut seen = [1e-6f32; 3];
        {
            let ahead = b.at + dir * r;
            sheet.near(ahead, 0.0024, |_, id, c| {
                let d = c.point - ahead;
                let k = match d.dot(side) {
                    x if x < -0.0008 => 0,
                    x if x > 0.0008 => 2,
                    _ => 1,
                };
                film[k] += field.slick((base + id) as usize) * c.area;
                seen[k] += c.area;
            });
        }
        let film_ahead = film[1] / seen[1] * 28.;
        let film: [f32; 3] = std::array::from_fn(|k| (film[k] / seen[k] * 28.).min(1.));
        let wet = film[1].max(0.5 * (film[0] + film[2]));
        let flat = wet * (b.velocity.length() * 120.).min(1.);
        b.stream += (flat - b.stream) * (1. - (-dt / 0.16).exp());
        let hold = (DRY + (WET - DRY) * wet) * if steel { 0.72 } else { 1. };
        let bond = b.volume.max(0.).powf(2. / 3.) * BOND * strength / G;
        // A resting bead needs a little more to start again.
        let start = if b.velocity.length_squared() > 1e-6 {
            0.86
        } else {
            1.
        };
        let thick = (b.idle / SET).min(1.);
        let target = if bond > hold * start * (1. + 2. * thick) {
            0.075 * (bond - 0.8 * hold) * (1. - 0.6 * thick)
        } else {
            0.
        };
        let speed = b.velocity.length();
        // Fine folds of the skin turn a run a little, always the same way.
        let bend = 1.4 * drift(b.at * 38.) + drift(b.at * 170.) + 0.6 * drift(b.at * 420.) - 1.5;
        let steer = 0.62 * bend + 0.5 * (film[2] - film[0]);
        let heading = (dir + side * steer * if steel { 0.35 } else { 1. }).normalize_or(dir);
        let ease = 1. - (-dt / 0.045).exp();
        let mut v = b.velocity + (heading * target - b.velocity) * ease;
        v -= normal * v.dot(normal);
        if target == 0. && speed < 0.0015 {
            v = Vec3::ZERO;
        }
        b.velocity = v.clamp_length_max(if steel { 2.5 } else { 0.4 });
        let moved = b.velocity * dt;
        if moved != Vec3::ZERO {
            b.idle = (b.idle - 2. * dt).max(0.);
            match sheet.settle(b.at + moved, normal) {
                Some((p, n)) if p.distance(b.at) < 0.004 + 2. * moved.length() && !end(b, p) => {
                    b.at = p;
                    b.normal = n;
                }
                _ => {
                    // At an edge, a stump or the sword point it hangs and
                    // grows.
                    let v = b.velocity;
                    b.velocity = Vec3::ZERO;
                    if b.volume * strength > 26. * G {
                        let gone = 0.85 * b.volume;
                        b.volume -= gone;
                        left.push(fell(b.at, gone, v));
                    }
                    return true;
                }
            }
            // The faster it goes, the thicker the film it leaves.
            let far = moved.length() * 1000.;
            let half = 0.78 * r;
            let film = (0.030 + 0.86 * (b.velocity.length() * 0.0714).powf(2. / 3.))
                * if steel { 0.30 } else { 1. };
            // A stream that keeps running wears a deeper bed.
            let bed = (0.13 - 0.028 * film_ahead).max(0.) * 0.10 * if steel { 0.3 } else { 1. };
            let give = ((film * (1. - 0.9 * wet) + bed) * far * half * 1800.).min(b.volume);
            let at = b.at - b.velocity.normalize_or_zero() * (0.45 * r);
            let rest = field.spread(b.coat, at, half, give, |c| {
                1.05 - c.point.distance_squared(at) / (half * half)
            });
            b.volume -= give - rest;
        }
        if b.volume < 0.25 || b.idle > SET {
            let rest = b.set(field);
            if rest > 0. {
                left.push(fell(b.at, rest, Vec3::ZERO));
            }
            return false;
        }
        true
    }

    /// Beads that touch become one.
    fn join(&mut self) {
        let mut radius = std::mem::take(&mut self.radii);
        radius.clear();
        radius.extend(self.beads.iter().map(Bead::radius));
        let mut i = 0;
        while i < self.beads.len() {
            let a = self.beads[i];
            let other = (i + 1..self.beads.len()).find(|&j| {
                let b = &self.beads[j];
                let near = (0.72 + 0.9 * a.stream * b.stream) * (radius[i] + radius[j]);
                b.coat == a.coat
                    && b.at.distance_squared(a.at) < near * near
                    && b.normal.dot(a.normal) > 0.
            });
            let Some(j) = other else {
                i += 1;
                continue;
            };
            let b = self.beads[j];
            // The heavier one stays in place and takes the other in.
            let (big, small) = if a.volume >= b.volume { (a, b) } else { (b, a) };
            let share = small.volume / (a.volume + b.volume);
            let mut one = big;
            one.volume += small.volume;
            one.velocity += (small.velocity - big.velocity) * share;
            one.idle = big.idle * (1. - share) * (1. - share);
            // Both old places are drawn again, the smaller one through the
            // wide margin that a moving bead always has.
            one.shown = (
                big.shown.0,
                big.shown
                    .1
                    .max(big.shown.0.distance(small.shown.0) * 0.5 + small.shown.1),
            );
            self.beads[i] = one;
            self.beads.swap_remove(j);
            radius[i] = one.radius();
            radius[j] = radius[self.beads.len()];
        }
        self.radii = radius;
    }
}

#[test]
fn nobody_takes_the_blood_of_somebody_else() {
    let mut runs = Runs::default();
    let far = |i: usize| Vec3::new(0.05 * (i % 20) as f32, 0.05 * (i / 20) as f32, 0.);
    for i in 0..2 * OF_ONE {
        runs.place(4, far(i), Vec3::Z, 1.);
    }
    assert_eq!(runs.beads.len(), OF_ONE);
    // Everybody has beads of his own, even when all of them together are taken.
    for man in 2..ROOMS {
        for i in 0..OF_ONE {
            runs.place(4 * man, far(i), Vec3::Z, 1.);
        }
    }
    assert!(runs.beads.len() <= BEADS);
    for man in 1..ROOMS {
        let own = runs.beads.iter().filter(|b| room_of(b.coat) == man);
        let volume: f32 = own.map(|b| b.volume).sum();
        let shed = if man == 1 { 2 * OF_ONE } else { OF_ONE };
        assert!((volume - shed as f32).abs() < 1e-2, "{man} has {volume}");
    }
    runs.join();
    let all = (ROOMS * OF_ONE) as f64;
    assert!((runs.volume() - all).abs() < 0.1);
}
