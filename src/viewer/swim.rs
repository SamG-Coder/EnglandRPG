//! The water of the pond and the man in it, 120 steps a second. He gets slower
//! the deeper he wades, and where it reaches his chest it carries him. Each
//! kick and each pull of his arms pushes him, and the water brakes him in
//! between, so he never goes evenly. What he wears pulls at him, and iron pulls
//! him down. docs/history/swimming.md says where the figures come from.
use super::{Footing, input::CameraKeys, player::Player};
use crate::{
    footing::EYE,
    people::{Frame, Swims},
    pond::Waters,
};
use glam::{Vec2, Vec3};
use std::f32::consts::{PI, TAU};

/// Metres of water in which he leaves the ground, and in which he stands up
/// again.
const FLOATS: f32 = 1.27;
const STANDS: f32 = 1.15;
/// Whoever does not go on stands in water that is no deeper than this. His
/// chin is over it.
const CHIN: f32 = 1.42;
/// Seconds from his feet to the water and back.
const LAUNCH: f32 = 1.1;
/// His eyes are so far over the water while it carries him. He gets no air any
/// more when they are less than this over it.
const OVER: f32 = 0.10;
const AIRS: f32 = 0.03;
/// Whoever has his hands full goes no deeper than this.
pub(super) const HANDS_FULL: f32 = 1.05;
/// What a metre of water takes from somebody who walks in it, for each metre a
/// second, and how that grows with the depth.
const WADES: f32 = 0.69;
const DEEPER: f32 = 1.3;
/// What thick rushes take from him besides, for each metre a second.
const RUSHES: f32 = 2.6;
/// What the water takes from his speed on each metre, and how much more from
/// one who drifts to the side.
const BRAKES: f32 = 0.7;
const ASIDE: f32 = 2.2;
/// Seconds that he works in a round of his stroke, and that he glides after
/// it, while he takes his time and when he hurries. The share of the round in
/// which he works.
const WORKS: [f32; 2] = [1.35, 1.02];
const GLIDES: [f32; 2] = [0.45, 0.13];
const WORK: f32 = 0.80;
/// From when to when the arms and the legs push, and how hard, in m/s2.
const ARMS: [f32; 3] = [0.10, 0.38, 1.8];
const LEGS: [f32; 3] = [0.51, 0.69, 3.8];
/// He draws up his legs, and that brakes him so many times more.
const DRAWS: [f32; 3] = [0.34, 0.56, 8.];
/// Newtons that he can hold up at the surface, and what pulls at him when he
/// has no strength left.
const HOLDS: f32 = 58.;
const SINKS: f32 = 14.;
/// Kilograms that the water has to move with him.
const MASS: f32 = 95.;
/// Seconds until he is out of breath when he keeps himself up, swims and swims
/// as hard as he can, and until he has it back on his feet.
const TIRES: [f32; 3] = [400., 170., 55.];
const RESTS: f32 = 26.;
/// Seconds that he lasts under water.
const AIR: f32 = 24.;
/// Seconds that he struggles at the surface when he has no breath left.
const STRUGGLES: f32 = 7.;

/// What the village knows of him, and the water has to know.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) struct Means {
    /// Newtons that his clothes and his iron weigh under water.
    pub weight: f32,
    /// How much more the water holds him than a naked man, as a share.
    pub cloth: f32,
    /// How well he has learnt it, up to one, and what his body has left.
    pub skill: f32,
    pub vigour: f32,
    /// Metres of water into which he can go now.
    pub deepest: f32,
}

impl Default for Means {
    fn default() -> Self {
        Self {
            weight: 6.,
            cloth: 0.4,
            skill: 0.,
            vigour: 1.,
            deepest: f32::INFINITY,
        }
    }
}

/// Up to one between two shares of a round, and back.
fn swell([from, to, most]: [f32; 3], at: f32) -> f32 {
    if (from..to).contains(&at) {
        most * (PI * (at - from) / (to - from)).sin().powi(2)
    } else {
        0.
    }
}

fn ease(t: f32) -> f32 {
    let t = t.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

/// `now` goes towards `goal` by at most so much.
fn towards(now: f32, goal: f32, most: f32) -> f32 {
    now + (goal - now).clamp(-most, most)
}

/// Whoever the water can carry: somebody with a body to look at, or somebody
/// who looks out of his own eyes (`wade`).
pub(super) trait Floats {
    fn facing(&self) -> Vec2;
    fn velocity(&self) -> Vec3;
    /// It carries him on at this speed. Returns where he is then.
    fn drifts(&mut self, floor: &Footing, eye: Vec3, by: Vec3, facing: Vec2, dt: f32) -> Vec3;
}

impl Floats for Player {
    fn facing(&self) -> Vec2 {
        self.facing()
    }
    fn velocity(&self) -> Vec3 {
        self.velocity()
    }
    fn drifts(&mut self, floor: &Footing, eye: Vec3, by: Vec3, facing: Vec2, dt: f32) -> Vec3 {
        self.drifts(floor, eye, by, facing, dt)
    }
}

#[derive(Clone, Debug)]
pub(super) struct Swimmer {
    pub means: Means,
    how: Swims,
    /// He has just come here, and is at once as he would be.
    fresh: bool,
    floats: bool,
    /// He wants to get on in the water.
    goes: bool,
    /// On his way between his feet and the water, up to one.
    launch: f32,
    velocity: Vec2,
    turns: f32,
    hard: f32,
    /// How fast he goes down, and the seconds that he has been at the end of
    /// his strength.
    falls: f32,
    spent: f32,
    /// What is left of his breath, and of the air in him, up to one.
    pub breath: f32,
    pub air: f32,
    /// His eyes are so much higher than those of somebody who stands on the
    /// bed.
    lift: f32,
    /// Where they were last, and where they would have been on the bed.
    eyes: [Vec3; 2],
    under: bool,
}

impl Default for Swimmer {
    fn default() -> Self {
        Self {
            means: Means::default(),
            how: Swims::default(),
            fresh: true,
            floats: false,
            goes: false,
            launch: 0.,
            velocity: Vec2::ZERO,
            turns: 0.,
            hard: 0.,
            falls: 0.,
            spent: 0.,
            breath: 1.,
            air: 1.,
            lift: 0.,
            eyes: [Vec3::ZERO; 2],
            under: false,
        }
    }
}

impl Swimmer {
    /// He is somewhere else at once.
    pub fn anew(&mut self) {
        *self = Self {
            means: self.means,
            breath: self.breath,
            air: self.air,
            ..Self::default()
        };
    }

    /// He has not drowned after all, since it is another day.
    pub fn revive(&mut self) {
        (self.breath, self.air) = (1., 1.);
        self.anew();
    }

    pub fn how(&self) -> &Swims {
        &self.how
    }

    /// Where his eyes would be if he stood on the bed. It is the same place
    /// to the last bit as before he was lifted, or he would seem to land.
    pub fn lowers(&self, eye: Vec3) -> Vec3 {
        let [seen, stood] = self.eyes;
        if eye == seen {
            stood
        } else {
            eye - self.lift * Vec3::Z
        }
    }

    /// Where they are.
    pub fn lifts(&mut self, eye: Vec3) -> Vec3 {
        self.eyes = [eye + self.lift * Vec3::Z, eye];
        self.eyes[0]
    }

    /// He is not on his feet, or not yet again.
    pub fn carries(&self) -> bool {
        self.how.afloat > 0.
    }

    pub fn floats(&self) -> bool {
        self.floats
    }

    /// He gets no air.
    pub fn is_under(&self) -> bool {
        self.under
    }

    pub fn has_drowned(&self) -> bool {
        self.air <= 0.
    }

    /// How hard he swims, up to one.
    pub fn haste(&self) -> f32 {
        self.hard
    }

    /// How much of his pace the water and what grows in it leave to somebody
    /// who goes so fast on land.
    pub fn slows(&self, depth: f32, reeds: f32, pace: f32) -> f32 {
        let holds = WADES * (1. + 0.3 * self.means.cloth);
        1. / (1. + (holds * depth.powf(DEEPER) + RUSHES * reeds) * pace)
    }

    /// Newtons that he can hold up now.
    fn holds(&self) -> f32 {
        if self.breath <= 0. {
            return 0.;
        }
        let fresh = 0.35 + 0.65 * ease(self.breath / 0.2);
        HOLDS * fresh * (1. + 0.35 * self.means.skill) * self.means.vigour
    }

    /// What he wears is too heavy for him.
    pub fn is_dragged(&self) -> bool {
        self.means.weight > HOLDS * (1. + 0.35 * self.means.skill)
    }

    /// Where he wants to go in the water. Whoever goes back keeps himself up
    /// where he is.
    fn wish(&self, keys: &CameraKeys, forward: Vec3) -> Option<Vec2> {
        let way = keys.way(forward).filter(|_| keys.axes.y >= 0.);
        way.filter(|_| !self.has_drowned())
    }

    /// One step of somebody whom the water carries. Returns where his eyes
    /// would be if he stood there.
    pub fn goes(
        &mut self,
        player: &mut impl Floats,
        keys: &CameraKeys,
        floor: &Footing,
        [eye, forward]: [Vec3; 2],
        dt: f32,
    ) -> Vec3 {
        if self.fresh {
            self.takes_up(player);
        }
        let wish = self.wish(keys, forward);
        self.goes = wish.is_some();
        let skill = self.means.skill;
        let facing = Vec2::new(self.how.yaw.sin(), -self.how.yaw.cos());
        let off = wish.map_or(0., |way| facing.angle_to(way));
        // He turns while he swims, and first if he has to go back.
        let most = (1.0 + 0.5 * skill) * (1. + 0.7 * (1. - self.how.ahead));
        let turn = (1.8 * off).clamp(-most, most);
        self.turns = towards(self.turns, turn, 3.2 * dt);
        self.how.yaw += self.turns * dt;
        self.how.leans = -self.turns;
        let goes = f32::from(wish.is_some()) * (1. - ease((off.abs() - 1.) / 1.2));
        let calm = 1. - self.how.struggles.max(self.how.limp);
        if goes > 0. && self.how.ahead <= 0. {
            // He stretches out and begins with his legs.
            self.how.stroke = 0.50;
        }
        self.how.ahead = towards(self.how.ahead, goes * calm, 1.5 * dt);
        let hurries = keys.hurries() && wish.is_some() && self.breath > 0.08;
        self.hard = towards(self.hard, f32::from(hurries), 1.4 * dt);

        let at = self.how.stroke.rem_euclid(1.);
        let pace = |[slow, fast]: [f32; 2]| slow + (fast - slow) * self.hard;
        let glides = pace(GLIDES) * (1. + 0.8 * skill * (1. - self.hard));
        let tired = 1. + 0.35 * (1. - ease(self.breath / 0.35));
        let work = WORK / (pace(WORKS) * tired);
        let glide = (1. - WORK) / (glides * tired);
        // From working to gliding and back it goes over softly.
        let rests = ease((at - WORK + 0.03) / 0.06) * (1. - ease((at - 0.97) / 0.03));
        let rate = work + (glide - work) * rests;
        self.how.stroke += rate * dt;

        let strong = (1. + 0.9 * skill) * (1. + 0.25 * self.hard) * self.means.vigour;
        let weak = 0.45 + 0.55 * ease(self.breath / 0.3);
        // Faster limbs push harder.
        let push = (swell(ARMS, at) + swell(LEGS, at)) * strong * weak;
        let struggle = 0.10 * self.how.struggles * f32::from(wish.is_some());
        let facing = Vec2::new(self.how.yaw.sin(), -self.how.yaw.cos());
        let brakes = BRAKES * (1. + self.means.cloth) * (1. + swell(DRAWS, at) * self.how.ahead);
        let [along, across] = [facing, facing.perp()].map(|axis| self.velocity.dot(axis));
        let brake = |v: f32, share: f32| v / (1. + (share * v.abs() + 0.05) * dt);
        let along = brake(along, brakes) + (push * self.how.ahead + struggle) * dt;
        let still = 1. + 0.5 * (1. - self.how.ahead) * dt;
        let across = brake(across, ASIDE * brakes);
        self.velocity = (facing * along + facing.perp() * across) / still;

        let next = player.drifts(floor, eye, self.velocity.extend(0.), facing, dt);
        if dt > 0. {
            // What stops him takes his speed.
            let went = (next - eye).truncate() / dt;
            if went.length() < self.velocity.length() - 1e-3 {
                self.velocity = went;
            }
        }
        next
    }

    fn takes_up(&mut self, player: &impl Floats) {
        let facing = player.facing();
        self.how.yaw = facing.x.atan2(-facing.y);
        self.velocity = player.velocity().truncate();
        self.turns = 0.;
    }

    /// Whoever cannot swim now does not go on where it gets too deep, and
    /// nobody where the rushes are too thick.
    pub fn stays_dry(&self, floor: &Footing, [from, to]: [Vec3; 2]) -> Vec3 {
        let stops = |it: &Waters| it.stops(from.truncate(), to.truncate());
        let to = floor.pond().map_or(to, |it| stops(it).extend(to.z));
        let [was, now] = [from, to].map(|p| floor.depth(p.truncate()));
        let deepest = self.means.deepest;
        if now <= deepest || now <= was {
            return to;
        }
        let p = from.truncate();
        let rise = |v: Vec2| floor.depth(p + 0.1 * v) - floor.depth(p - 0.1 * v);
        let down = Vec2::new(rise(Vec2::X), rise(Vec2::Y)).normalize_or_zero();
        let step = (to - from).truncate();
        let along = step - down * step.dot(down).max(0.);
        let next = floor.step(from, along.extend(0.));
        if floor.depth(next.truncate()) > was.max(deepest) {
            from
        } else {
            next
        }
    }

    /// What the water does with him where he is now. His eyes are those of
    /// somebody who stands on the bed.
    pub fn step(&mut self, floor: &Footing, player: &impl Floats, eye: Vec3, dt: f32) {
        let bed = eye.z - EYE;
        let depth = floor.depth(eye.truncate());
        self.how.depth = depth;
        self.how.level = floor.water_level(eye.truncate()).unwrap_or(bed);
        let gone = self.has_drowned();
        let load = self.means.weight;
        let floats = match self.floats {
            true => depth > STANDS && (self.goes || depth > CHIN || gone),
            false => {
                let wades = player.velocity().truncate().length() > 0.1;
                depth > FLOATS && (wades || depth > CHIN) && (self.holds() > load || gone)
            }
        };
        if floats && !self.floats {
            self.takes_up(player);
            (self.falls, self.how.sunk) = (0., 0.);
            self.goes = true;
            // He goes in stretched out if he comes in fast.
            self.how.stroke = 0.50;
            self.how.ahead = 0.;
        }
        self.floats = floats;
        let goal = f32::from(floats);
        self.launch = match self.fresh {
            true => goal,
            false => towards(self.launch, goal, dt / LAUNCH),
        };
        self.fresh = false;
        self.how.afloat = ease(self.launch);

        // He goes down where he cannot hold what pulls at him.
        let bottom = (depth - EYE + OVER).max(0.);
        let exhausted = self.breath <= 0.;
        self.spent = if exhausted && !gone {
            self.spent + dt
        } else {
            0.
        };
        if self.floats {
            let holds = if self.spent > 0. && self.spent < STRUGGLES {
                // The last of it comes and goes.
                (SINKS + load) * (0.86 + 0.75 * (TAU * 0.31 * self.spent).cos())
            } else {
                self.holds()
            };
            let pull = if exhausted || gone {
                load + SINKS
            } else {
                load
            };
            let free = (pull - holds).clamp(-60., 160.) / MASS;
            self.falls += (free - (1.6 * self.falls.abs() + 0.5) * self.falls) * dt;
            let deepest = if gone { bottom + 0.35 } else { bottom };
            let sunk = self.how.sunk + self.falls * dt;
            self.how.sunk = sunk.clamp(0., deepest);
            if self.how.sunk != sunk {
                self.falls = 0.;
            }
            if self.how.sunk >= bottom && bottom > 0. && !gone {
                // His feet are on the bed, under water.
                self.floats = false;
            }
        } else {
            self.how.sunk = towards(self.how.sunk, bottom, dt);
        }

        let high = self.how.level + OVER - self.how.sunk;
        self.lift = self.how.afloat * (high - eye.z);
        self.under = depth > 0. && eye.z + self.lift < self.how.level + AIRS;
        self.breathes(depth, dt);
    }

    fn breathes(&mut self, depth: f32, dt: f32) {
        let gone = self.has_drowned();
        if self.under && depth > 0. {
            let panics = 1. + 0.5 * self.how.struggles;
            self.air = (self.air - panics * dt / AIR).max(0.);
        } else if !gone {
            self.air = (self.air + dt / 3.).min(1.);
        }
        let [stays, swims, hurries] = TIRES;
        if self.floats || self.under {
            let swim = 1. / swims + (1. / hurries - 1. / swims) * self.hard;
            let cost = 1. / stays + (swim - 1. / stays) * self.how.ahead;
            let heavy = 1. + (self.means.weight / 26.).powi(2) + 0.35 * self.means.cloth;
            let easy = 1. - 0.6 * self.means.skill;
            self.breath = (self.breath - cost * heavy * easy * dt / self.means.vigour).max(0.);
        } else if !gone {
            self.breath = (self.breath + dt / RESTS).min(1.);
        }
        let dragged = self.is_dragged() && depth > 1.3;
        let fights = self.breath <= 0. || self.under || dragged;
        let goal = f32::from(fights && !gone);
        self.how.struggles = towards(self.how.struggles, goal, 1.6 * dt);
        self.how.limp = towards(self.how.limp, f32::from(gone), 0.6 * dt);
        self.how.treads += (0.78 + 0.1 * self.how.struggles) * dt;
        // Nobody keeps that up for long.
        self.how.beats += (1.5 - 0.5 * (1. - self.air)) * (1. - 0.8 * self.how.limp) * dt;
    }

    pub fn pose(&self, player: &Player, frame: &mut Frame) {
        if self.how.depth > 0. || self.how.afloat > 0. {
            player.man().swim(frame, &self.how);
        }
    }
}

#[cfg(test)]
mod tests;
