//! Reduced balance model. The gait proposes a leg pose. Actual soles
//! provide the normal impulse and bound the tangential force that can
//! accelerate the combined actor and sword.
#[cfg(test)]
mod tests;
use super::{Footing, Frame, Sword, Walk, burden::Burden};
use crate::people::{Sole, Stance};
use glam::{Vec2, Vec3};

const G: f32 = 9.80665;
pub(super) const MASS: f32 = 74.0;
/// No ground under a boot is steeper than this, in metres on a metre.
const STEEPEST: f32 = 0.7;
/// Whoever stands across an edge is carried by the part of his sole that lies
/// on it as if at least so much of it did.
const EDGE: f32 = 0.7;
/// On the stairs of a house a leg carries at least so much of what it does when
/// it is straight, however far it is bent.
const RAILED: f32 = 0.86;
/// So far above a step the rail carries him already, and so far it lets him
/// down, in metres.
const HELD: f32 = 0.10;
const HANGS: f32 = 0.12;
/// Metres per second squared that a man asks of his boots.
const PUSH: f32 = 6.5;

#[derive(Default, Clone, Copy, Debug, serde::Serialize)]
pub(super) struct Gauge {
    pub feet: [u8; 2],
    pub normal_n: [f32; 2],
    pub traction_n: f32,
    pub requested_n: f32,
    pub velocity: [f32; 2],
    pub com: [f32; 3],
    pub centre_pressure: [f32; 2],
    pub margin_m: f32,
    pub sinking_m: f32,
    pub airborne_s: f32,
    pub slip_m: f32,
    pub overbalance_s: f32,
}

#[derive(Default, Clone, Copy)]
struct Patch {
    capacity: f32,
    height: f32,
    centre: Vec2,
    normal: Vec3,
    pads: u8,
    radius: f32,
    /// How far the lowest part of the sole is above the ground.
    gap: f32,
}

impl Patch {
    fn sense(sole: Sole, floor: &Footing, strength: f32) -> Self {
        let points = [
            sole.heel[0],
            sole.heel[1],
            sole.ball,
            sole.toe[0],
            sole.toe[1],
        ];
        let above = |p: Vec3| p.z - floor.ground_height(p.truncate());
        let gap = points.map(above).into_iter().fold(f32::MAX, f32::min);
        let load = |p: Vec3| ((0.014 - above(p)) / 0.011).clamp(0., 1.);
        let mut weight = 0.;
        let mut centre = Vec2::ZERO;
        let mut pads = 0;
        for p in points {
            let load = load(p);
            if load > 0. {
                pads += 1;
            }
            centre += p.truncate() * load;
            weight += load;
        }
        // On a stone or in a rut the boot may rest on its toecap or on the
        // sides of its ball alone.
        let heel = 0.5 * (sole.heel[0] + sole.heel[1]);
        let across = 0.72 * (sole.heel[1] - sole.heel[0]);
        let middle = sole.ball.lerp(heel, 0.13);
        let cap = sole.ball.lerp(0.5 * (sole.toe[0] + sole.toe[1]), 1.42);
        for p in [cap, middle - across, middle + across] {
            let load = load(p).min((1. - weight).max(0.));
            centre += p.truncate() * load;
            weight += load;
        }
        // With a hand on the rail he lets himself down onto the next step and
        // does not drop the last bit.
        let held = floor.railed() && gap < HELD;
        if weight < 0.04 && !held || strength <= 0. {
            return Self {
                gap,
                ..Default::default()
            };
        }
        centre = if weight < 0.04 {
            sole.ball.truncate()
        } else {
            centre / weight
        };
        // The edge of a step beside the boot is no slope. What counts is the
        // flatter side of it.
        let here = floor.ground_height(centre);
        let falls = |d: Vec2| {
            let after = here - floor.ground_height(centre + d);
            let before = floor.ground_height(centre - d) - here;
            let flat = if after.abs() < before.abs() {
                after
            } else {
                before
            };
            let most = STEEPEST * d.length();
            if after * before > 0. {
                flat.clamp(-most, most)
            } else {
                0.
            }
        };
        let normal = Vec3::new(falls(Vec2::X * 0.09), falls(Vec2::Y * 0.09), 0.09).normalize();
        // A fully folded leg loses the leverage needed to carry the
        // pelvis. A heel or single toe still supports a limited impulse.
        let length = ((sole.reach - 0.42) / 0.33).clamp(0., 1.);
        let flex = (0.47 * sole.knee).cos().max(0.);
        // A man goes up a step of 20 cm on one leg, and on steep stairs he holds
        // on with a hand as well.
        let least = if floor.railed() { RAILED } else { 0. };
        let [length, flex] = [length, flex].map(|share| share.max(least));
        let edge = if Self::crosses(sole, floor) { EDGE } else { 0. };
        let contact = weight.min(1.).max(edge).max(least);
        let capacity = strength * length * flex * contact * normal.z * (1.72 + 0.17 * weight);
        let radius = points
            .iter()
            .map(|p| p.truncate().distance(centre))
            .fold(0.03, f32::max);
        Self {
            capacity,
            centre,
            normal,
            pads,
            radius,
            gap,
            height: here,
        }
    }

    /// The ground makes a step below the sole. No slope is so steep.
    fn crosses(sole: Sole, floor: &Footing) -> bool {
        const PARTS: usize = 5;
        let [heel, toe] = [sole.heel, sole.toe].map(|[a, b]| 0.5 * (a + b).truncate());
        let most = STEEPEST * heel.distance(toe) / PARTS as f32;
        let at = |i: usize| floor.ground_height(heel.lerp(toe, i as f32 / PARTS as f32));
        (0..PARTS).any(|i| (at(i + 1) - at(i)).abs() > most)
    }
}

/// How much more a leg carries in a run, and the speeds between which that
/// comes, in metres per second.
const SPRING: f32 = 0.45;
const RUNS: [f32; 2] = [1.8, 3.];
/// Whoever runs against a wall still comes down from his last stride. So fast
/// it is forgotten, in metres per second squared.
const SLOWS: f32 = 5.;

#[derive(Default)]
pub(super) struct Balance {
    pub gauge: Gauge,
    velocity: Vec2,
    vertical: f32,
    recoil: Vec2,
    speed: f32,
    /// How fast he has just run.
    runs: f32,
    /// How high the stride held his hips in the last two steps, and how fast
    /// it lets them fall, in metres per second squared.
    hips: [Option<f32>; 2],
    falls: f32,
    /// How far each boot has gone down with him, below where the stride holds
    /// it, since nothing carried him.
    lower: [f32; 2],
    /// Water carries him, and his feet are nowhere.
    pub floats: bool,
}

impl Balance {
    pub fn knock(&mut self, impulse: Vec3, burden: Burden) {
        self.recoil += impulse.truncate().clamp_length_max(26.) / burden.mass();
    }

    /// Take up this change of speed at once, as from another man who runs
    /// into him.
    pub fn shove(&mut self, by: Vec2) {
        self.recoil += by;
    }

    pub fn velocity(&self) -> Vec2 {
        self.velocity
    }

    /// The stride has posed him. His knees give as far as his legs do not
    /// carry him.
    pub fn apply(&mut self, walk: &Walk, frame: &mut Frame, dt: f32) {
        if self.floats {
            // His knees had hardly given, and he is let go softly.
            let sinking_m = self.gauge.sinking_m * (1. - 6. * dt).max(0.);
            *self = Self {
                gauge: Gauge {
                    sinking_m,
                    ..Default::default()
                },
                velocity: self.velocity,
                floats: true,
                ..Default::default()
            };
        }
        if dt > 0. {
            let z = frame.root.z;
            self.falls = match self.hips {
                [Some(last), Some(before)] => (2. * last - z - before) / (dt * dt),
                _ => 0.,
            };
            self.hips = [Some(z), self.hips[0]];
        }
        walk.compress(frame, -self.gauge.sinking_m, self.lower);
    }

    /// Net ground impulse in the tangent plane. Holding a movement key
    /// cannot supply acceleration in the air or on a frictionless deck.
    pub fn travel(
        &mut self,
        stance: Stance,
        surface: Surface<'_>,
        from: Vec3,
        goal: Vec2,
        dt: f32,
    ) -> Vec3 {
        if dt <= 0. {
            return from;
        }
        if self.floats {
            let next = surface.floor.step(from, (goal * dt).extend(0.));
            self.velocity = (next - from).truncate() / dt;
            return next;
        }
        let Surface {
            floor,
            sword,
            grip,
            legs,
            burden,
        } = surface;
        let feet = std::array::from_fn::<_, 2, _>(|i| Patch::sense(stance.feet[i], floor, legs[i]));
        let mass = burden.mass();
        let mut com = burden.centre(&stance);
        if sword.held() && sword.moving() {
            let make = sword.make;
            let centre = sword.transform().transform_point3(Vec3::Z * make.centre);
            com = com.lerp(centre, make.mass / (mass + make.mass));
        }
        self.gauge.com = com.to_array();
        self.gauge.feet = feet.map(|f| f.pads);
        let mut p = from;
        self.velocity += self.recoil;
        self.recoil = Vec2::ZERO;
        let n = (dt * 120. - 0.0001).ceil().clamp(1., 16.) as usize;
        let h = dt / n as f32;
        let sunk = self.gauge.sinking_m;
        for _ in 0..n {
            self.step(com + (p - from), feet, goal, grip, mass, h);
            let proposed = self.velocity * h;
            let next = floor.step(p, proposed.extend(0.));
            let actual = (next - p).truncate();
            if actual.length() > proposed.length() + 1e-4 {
                // He has been set aside, which is no speed of his own.
                self.velocity = Vec2::ZERO;
            } else if actual.distance_squared(proposed) > 1e-10 {
                self.velocity = actual / h;
            }
            p = next;
        }
        self.gauge.velocity = self.velocity.to_array();
        // On the stairs of a house his hand on the rail stops him, unless a leg
        // has given out.
        if floor.railed() && legs.iter().all(|it| *it > 0.) && self.gauge.sinking_m > HANGS {
            self.gauge.sinking_m = HANGS;
            self.vertical = self.vertical.max(0.);
        }
        // Whoever falls takes his boots along until they meet the ground. If a
        // wall stops him between two strides, his stride does not land him.
        let fell = if self.gauge.airborne_s > 0. {
            (self.gauge.sinking_m - sunk).max(0.)
        } else {
            0.
        };
        for (lower, foot) in self.lower.iter_mut().zip(feet) {
            let most = (foot.gap + *lower).min(self.gauge.sinking_m).max(0.);
            *lower = (*lower + fell).min(most);
        }
        p
    }

    fn step(&mut self, com: Vec3, feet: [Patch; 2], goal: Vec2, friction: f32, mass: f32, dt: f32) {
        let g = &mut self.gauge;
        // The same legs have to drive and to carry what he wears as well.
        let left = MASS / mass;
        let push = PUSH * left;
        let target = ((goal - self.velocity) * 17.).clamp_length_max(push);
        // A leg that comes down in a run springs back with more than it could
        // press slowly (Munro et al. 1987: 2.5 times his weight at 3 m/s).
        self.runs = (self.runs - SLOWS * dt).max(self.velocity.length());
        let spring = 1. + SPRING * ((self.runs - RUNS[0]) / (RUNS[1] - RUNS[0])).clamp(0., 1.);
        let capacity = feet.map(|f| f.capacity * left * G * spring);
        let max_load = capacity[0] + capacity[1];
        // Between two strides of a run nothing carries him. He falls in his
        // stride then, and must not fall the same way a second time.
        let aloft = 1. - (max_load / G).min(1.);
        let falls = G - aloft * self.falls.clamp(0., G);
        let load = (falls + g.sinking_m * 380. - self.vertical * 34.).clamp(0., max_load);
        self.vertical += (load - falls) * dt;
        g.sinking_m = (g.sinking_m - self.vertical * dt).max(0.);
        g.airborne_s = if load < 0.2 * G {
            g.airborne_s + dt
        } else {
            0.
        };
        let [a, b] = feet;
        let axis = b.centre - a.centre;
        let line =
            |p: Vec2| ((p - a.centre).dot(axis) / axis.length_squared().max(1e-7)).clamp(0., 1.);
        let floor_z = if max_load > 0. {
            (a.height * capacity[0] + b.height * capacity[1]) / max_load
        } else {
            0.
        };
        let height = (com.z - floor_z).clamp(0.45, 1.5);
        let x = com.truncate();
        let wish = x - target.clamp_length_max(3.4) * (height / G);
        let weight = if load > 0. {
            let minimum = (1. - capacity[0] / load).max(0.);
            line(wish).clamp(minimum, (capacity[1] / load).min(1.).max(minimum))
        } else {
            0.
        };
        g.normal_n = [(1. - weight) * load * mass, weight * load * mass];
        let support = a.centre.lerp(b.centre, weight);
        g.centre_pressure = support.to_array();
        let normal = a.normal.lerp(b.normal, weight).normalize_or(Vec3::Z);
        // Velocity carries the centre of mass beyond its current position.
        // Reserve another step while walking. Repeated failures, rather
        // than a single planted-foot transition, lose balance.
        let extrapolated = x + self.velocity * (height / G).sqrt();
        let closest = line(extrapolated);
        // A foot that only stands on its toe holds him with as much of his
        // weight as it can carry.
        let most = |i: usize| (capacity[i] / load.max(1e-3)).min(1.);
        let closest = if a.pads == 0 {
            closest.max(1. - most(0))
        } else if b.pads == 0 {
            closest.min(most(1))
        } else {
            closest
        };
        let margin = a.radius + (b.radius - a.radius) * closest
            - extrapolated.distance(a.centre.lerp(b.centre, closest));
        g.margin_m = if max_load > 0. { margin } else { -height };
        let slope = normal.truncate() * (load / normal.z.max(0.2));
        // He pushes off and brakes no harder than dry ground would let him,
        // uphill and down and with what weight is on his boots. They slide
        // where the ground gives him less.
        let most = push * (load / G).min(1.);
        let demand = (target - slope).clamp_length_max(most);
        let available = friction * load;
        let drive = demand.clamp_length_max(available);
        g.traction_n = drive.length() * mass;
        g.requested_n = demand.length() * mass;
        self.velocity += (slope + drive) * dt;
        let slipping = demand.length() > available + 0.02;
        let slip = if slipping && load > 0. {
            (goal - self.velocity).length() * dt
        } else {
            0.
        };
        g.slip_m = (g.slip_m + slip - dt * if slipping { 0. } else { 0.93 }).max(0.);
        self.speed += (self.velocity.length() - self.speed) * (dt * 16.).min(1.);
        // Downhill the ground itself drives him on, and he is as far ahead of
        // his boots as that takes.
        let ahead = slope.dot(self.velocity.normalize_or_zero()).max(0.) * (height / G);
        let reach = 0.22 + 0.30 * self.speed + ahead;
        let unstable = (max_load > 0. && margin < -reach) || g.slip_m > 0.82;
        g.overbalance_s = (g.overbalance_s + dt * if unstable { 1. } else { -1.3 }).max(0.);
    }

    pub fn failed(&self) -> bool {
        self.gauge.sinking_m > 0.175 || self.gauge.overbalance_s > 0.26
    }
}

pub(super) struct Surface<'a> {
    pub floor: &'a Footing,
    pub sword: &'a Sword,
    pub grip: f32,
    pub legs: [f32; 2],
    pub burden: Burden,
}
