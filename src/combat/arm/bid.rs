//! What he asks of his arm from one step to the next. The goal may jump.
//! The bid moves towards it through angles that the joints can take, no
//! harder than his hand can turn the sword, and round his own body.
use super::{Angles, Arm, Make, Second, dot, inertia::Mass};
use crate::people::sword::{ArmCommand, Links, MAX, MIN, RATE, nearest};
use glam::Vec3;

/// Moment and force that a whole hand holds the sword with.
const MOMENT_NM: f32 = 8.5;
const FORCE_N: f32 = 75.;
/// How much of the forearm and the wrist he spends on it. The rest corrects
/// what goes wrong on the way.
const SPARE: f32 = 0.8;
/// The most that any mix of joints speeds up by at full strength, in
/// radians per second squared, whatever the sword would allow. The arm
/// itself has to be set off and stopped as well.
const HARD: f32 = 130.;
/// In a full swing the weight of the arm and the force of the shoulder and
/// the elbow set that limit instead. This is how much of their force he
/// uses, and how much the light turns of the forearm and the wrist count
/// against the rest.
const UPPER: f32 = 0.9;
const LIGHT: f32 = 0.4;
/// How fast the blade may close on his own body for each metre between.
const SHY: f32 = 12.;
/// So far away from where he wants it, in radians over all joints, for so
/// many seconds, the blade has caught somewhere on him, as under his free arm
/// while he draws it. Then nothing holds it back until it is there.
const CAUGHT: [f32; 2] = [0.6, 0.35];
const THERE: f32 = 0.3;

#[derive(Default)]
pub(in super::super) struct Bid {
    goal: Option<Angles>,
    angle: Angles,
    rate: Angles,
    /// Seconds for which it has been far from its goal.
    caught: f32,
}

/// The sword in his hand, and the share of a whole grip that he has on it.
#[derive(Clone, Copy)]
pub(in super::super) struct Held {
    pub make: &'static Make,
    pub firm: f32,
    /// What is left in the other arm, if that one has it too.
    pub second: f32,
}

fn map(f: impl Fn(usize) -> f32) -> Angles {
    std::array::from_fn(f)
}

impl Bid {
    /// Carry on from where the arm really is.
    pub fn resume(&mut self, angle: Angles, rate: Angles) {
        self.angle = angle;
        self.rate = rate;
    }

    /// `strength` is what is left at each joint, and `haste` how much of it
    /// he sets off with. Above one he puts his whole body into it.
    pub fn follow(
        &mut self,
        command: &mut ArmCommand,
        arm: &Arm,
        Held { make, firm, second }: Held,
        strength: Angles,
        haste: f32,
        h: f32,
    ) {
        let goal = command.angle;
        let Some(last) = self.goal.replace(goal) else {
            self.angle = goal;
            return;
        };
        if h <= 0. {
            command.angle = self.angle;
            return;
        }
        let all = haste.max(1.);
        let haste = haste.min(1.);
        let whole = ((all - 1.) / super::super::stroke::ALL).min(1.);
        let links = command.links(command.base, self.angle);
        let second = Second::of(command.second, second);
        let hold = Hold {
            spares: second.map_or((0., 0., [0.; 7]), |second| second.spares(&links)),
            make,
            still: self.still(make, command, &links, arm, h),
            limb: (whole > 0.)
                .then(|| Mass::limb(&links, self.rate, arm.heave, arm.twist.angular).0),
            most: arm.reserve(self.angle, self.rate, strength),
            firm: firm.max(0.15),
            all,
            whole,
            links: &links,
        };
        // The same force sets a heavier blade off and stops it more slowly.
        // In a full swing the whole arm turns with it and is the greater part.
        let heavy = make.swing().powf(1. - 0.6 * whole);
        let hard = HARD * all * arm.vigour(strength).clamp(0.1, 1.2) / heavy;
        let strain = |a: Angles| hold.strain(a).max(dot(a, a).sqrt() / hard);
        // A goal that jumps has no pace to match.
        let jump = (0..7).any(|i| (goal[i] - last[i]).abs() > 1.6 * RATE[i] * h);
        let mut want = if jump {
            [0.; 7]
        } else {
            map(|i| (goal[i] - last[i]) / h)
        };
        let gap = map(|i| goal[i] - self.angle[i]);
        let far = dot(gap, gap).sqrt();
        if far < THERE {
            self.caught = 0.;
        } else if far > CAUGHT[0] {
            self.caught += h;
        }
        if far > 1e-5 {
            // As fast as he can still stop from, here or once he is there.
            let way = gap.map(|v| v / far);
            let back = way.map(|v| -v);
            let end = command.links(command.base, goal);
            let there = Hold {
                spares: second.map_or((0., 0., [0.; 7]), |second| second.spares(&end)),
                make,
                still: Load::new(make, &end, Vec3::Z * 9.81, Vec3::ZERO),
                limb: None,
                most: arm.reserve(goal, [0.; 7], strength),
                firm: hold.firm,
                all,
                whole,
                links: &end,
            };
            let brake = strain(back).max(there.strain(back)) / haste;
            let close = (2. * 0.55 * far / brake).sqrt().min(30. * far);
            want = map(|i| want[i] + way[i] * close);
        }
        let fast = all + whole;
        let over = (0..7).fold(1f32, |m, i| m.max(want[i].abs() / (fast * RATE[i])));
        let push = map(|i| (want[i] / over - self.rate[i]) / h);
        // He may set off gently, but he always stops as hard as he can.
        let spend = if dot(push, self.rate) < 0. { 1. } else { haste };
        let ease = (strain(push) / spend).max(1.).recip();
        let mut push = push.map(|v| v * ease);
        if all > 1. {
            let full = map(|i| (want[i] / over - self.rate[i]) / h);
            let hard = hard * (1. + super::WHOLE * whole);
            let lag = hold.lag(full, hard * spend, self.angle);
            push = map(|i| push[i] + (lag[i] - push[i]) * whole);
        }
        self.rate = map(|i| self.rate[i] + push[i] * h);
        if self.caught < CAUGHT[1] {
            self.shy(command, &links);
        }
        self.angle = map(|i| (self.angle[i] + self.rate[i] * h).clamp(MIN[i], MAX[i]));
        command.angle = self.angle;
    }

    /// What the sword takes from the hand while no joint speeds up: its
    /// weight, its swing and the way his shoulder moves.
    fn still(&self, make: &Make, command: &ArmCommand, links: &Links, arm: &Arm, h: f32) -> Load {
        let base = command.base;
        let middle =
            |links: &Links| (links.hilt.w_axis + links.hilt.z_axis * make.centre).truncate();
        let away = |t: f32| {
            let angle = map(|i| self.angle[i] + self.rate[i] * t);
            middle(&command.links(base, angle)) - base.position
        };
        let here = middle(links) - base.position;
        let swing = (away(h) - here - (here - away(-h))) / (h * h);
        let heave = arm.heave.linear + arm.heave.angular.cross(here);
        Load::new(
            make,
            links,
            swing + heave + Vec3::Z * 9.81,
            arm.heave.angular,
        )
    }

    /// The nearer the blade is to his own legs, trunk, head or free arm,
    /// the slower it may close on them.
    fn shy(&mut self, command: &ArmCommand, links: &Links) {
        let grip = links.hilt.w_axis.truncate();
        let blade = command
            .steel()
            .map(|s| grip + links.hilt.z_axis.truncate() * s);
        for _ in 0..2 {
            for rod in &command.own {
                let [p, q] = nearest(blade, rod.ends);
                let away = p - q;
                let far = away.length();
                if !(1e-4..rod.radius + 0.45).contains(&far) {
                    continue;
                }
                let turn = map(|i| (away / far).dot(links.carry(i, p - grip).0));
                let least = -SHY * (far - rod.radius);
                let short = least.min(1.) - dot(turn, self.rate);
                if short > 0. {
                    let share = short / dot(turn, turn).max(0.01);
                    self.rate = map(|i| self.rate[i] + turn[i] * share);
                }
            }
        }
    }
}

/// Force and moment that the hand gives the sword, about the middle of the
/// handle.
struct Load {
    force: Vec3,
    moment: Vec3,
}

impl Load {
    /// To speed its middle and its turning up like this.
    fn new(make: &Make, links: &Links, speed: Vec3, spin: Vec3) -> Self {
        let Make {
            transverse, axial, ..
        } = *make;
        let axis = links.hilt.z_axis.truncate();
        let force = speed * make.mass;
        let turn = spin * transverse + axis * (axis.dot(spin) * (axial - transverse));
        Self {
            force,
            moment: turn + (axis * make.centre).cross(force),
        }
    }

    /// What joint `i` has to give for it.
    fn at(&self, links: &Links, i: usize) -> f32 {
        let lever = links.hilt.w_axis.truncate() - links.pivot[i];
        links.axis[i].dot(self.moment + lever.cross(self.force))
    }
}

/// Share of what is left of `most` that he would need.
fn part(want: f32, held: f32, most: f32) -> f32 {
    want / (most - held).max(0.25 * most + 0.2)
}

/// What his hand, forearm and wrist hold at one moment, and could hold.
struct Hold<'a> {
    make: &'a Make,
    links: &'a Links,
    still: Load,
    /// The weight of the arm itself, where he goes to the limit of it.
    limb: Option<Mass>,
    most: [[f32; 2]; 7],
    /// What the other hand takes over of the moment and the force, and at
    /// each joint.
    spares: (f32, f32, Angles),
    firm: f32,
    /// One, or more when he puts all he has into it, and how far his whole
    /// body goes along.
    all: f32,
    whole: f32,
}

impl Hold<'_> {
    /// What the sword asks of the hand if the joints speed up like this.
    fn load(&self, a: Angles) -> Load {
        let arm = self.links.hilt.z_axis.truncate() * self.make.centre;
        let mut speed = Vec3::ZERO;
        let mut spin = Vec3::ZERO;
        for (i, rate) in a.into_iter().enumerate() {
            let (shift, turn) = self.links.carry(i, arm);
            speed += shift * rate;
            spin += turn * rate;
        }
        Load::new(self.make, self.links, speed, spin)
    }

    /// Share of what his fingers have left that this would take.
    fn fist(&self, load: &Load) -> f32 {
        let along = |want: Vec3, held: Vec3, most: f32| {
            let way = want.normalize_or_zero();
            part(want.length(), held.dot(way), most)
        };
        let (moment, force, _) = self.spares;
        let moment = MOMENT_NM * self.firm + SPARE * moment;
        let moment = along(load.moment, self.still.moment, moment);
        // A closed fist gives way to a turn long before it gives way to a
        // pull along the arm.
        let pull = FORCE_N * (1. + 1.25 * self.whole) * self.firm + force;
        moment.max(along(load.force, self.still.force, pull))
    }

    /// The shoulder and the elbow go on as hard as they can. Where the blade
    /// is too heavy for the wrist it stays behind, and comes round later.
    fn lag(&self, push: Angles, hard: f32, angle: Angles) -> Angles {
        let bulk = |a: Angles| {
            let a = map(|i| a[i] * if i < 4 { 1. } else { LIGHT });
            dot(a, a).sqrt()
        };
        let fit = |a: Angles| {
            let load = self.load(a);
            let strain = self.fist(&load).max(bulk(a) / hard);
            let strain = strain.max(self.upper(a, &load));
            a.map(|v| v / strain.max(1.))
        };
        // The arm sets the pace. The blade only holds it back as far as the
        // hand has to turn it.
        let strain = self.upper(push, &self.load(push)).max(bulk(push) / hard);
        let mut a = push.map(|v| v / strain.max(1.));
        let fist = SPARE * MOMENT_NM * self.firm;
        for _ in 0..3 {
            for i in (4..7).rev() {
                let spares = SPARE * self.spares.2[i];
                let most =
                    (self.most[i]).map(|v| ((SPARE * self.all).min(1.) * v).min(fist) + spares);
                let now = self.load(a).at(self.links, i) + self.still.at(self.links, i);
                let over = now - now.clamp(-most[0], most[1]);
                let stop = if over > 0. {
                    angle[i] - MIN[i]
                } else {
                    MAX[i] - angle[i]
                };
                if over == 0. || stop < 0.03 {
                    continue;
                }
                let mut unit = [0.; 7];
                unit[i] = 1.;
                a[i] -= over / self.load(unit).at(self.links, i).max(0.01);
            }
        }
        fit(a)
    }

    /// Share of what the shoulder and the elbow have left that arm and sword
    /// together would take.
    fn upper(&self, a: Angles, load: &Load) -> f32 {
        let Some(limb) = &self.limb else { return 0. };
        (0..4).fold(0., |worst, i| {
            let want = dot(limb.matrix[i], a) + load.at(self.links, i);
            let held = (self.still.at(self.links, i) - limb.loads[i]) * want.signum();
            let most = UPPER * self.most[i][usize::from(want > 0.)] + SPARE * self.spares.2[i];
            worst.max(part(want.abs(), held, most))
        })
    }

    /// Share of what he has left that the sword would take up if the joints
    /// sped up like this.
    fn strain(&self, a: Angles) -> f32 {
        let load = self.load(a);
        (4..7).fold(self.fist(&load), |worst, i| {
            let want = load.at(self.links, i);
            let most = (SPARE * self.all).min(1.) * self.most[i][usize::from(want > 0.)]
                + SPARE * self.spares.2[i];
            let held = self.still.at(self.links, i) * want.signum();
            worst.max(part(want.abs(), held, most))
        })
    }
}
