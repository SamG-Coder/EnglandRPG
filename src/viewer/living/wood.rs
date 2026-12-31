//! Rods for the fire (`parish::wood`). He cuts them from a hazel stool, one
//! after the other, for as long as he holds down the key. They fall beside
//! him. He binds them into a faggot, takes that on his shoulder and carries it
//! to whoever burns it. Whatever it is, he can set it down where he likes.
use super::{rest::RATE, *};
use crate::{
    footing::Obstacle,
    parish::{
        Thing,
        wood::{self, FAGGOT, Hazel, RODS, Rod, rods},
    },
    people::{
        Rigid, Walk,
        stroke::{Held, Key, hold, placed, seen},
        work::{Trunk, part},
    },
    sound::Blow,
};
use glam::{Mat3, Mat4, Quat};
use rest::Approach;
use std::sync::Arc;

mod strokes;
#[cfg(test)]
mod tests;

/// The old stubs of a stool are so wide.
const STUBS: f32 = 0.15;
/// The rods lie to his left, with their tips behind him. A faggot of them
/// would balance so far to the left of the stool and before it, as he sees it.
const HEAP: Vec2 = Vec2::new(0.76, 1.07);
/// From there to where the ground is felt for something so long, in metres.
const FEELS: [f32; 2] = [-0.8, 1.2];
/// The two bonds of a faggot, from where it balances, as
/// tools/blender/rods.py makes them, and how much wider they are at first.
const BONDS: [f32; wood::BONDS] = [-0.42, 0.38];
const LOOSE: f32 = 0.3;
/// The share of their way into the faggot that the rods have with none of
/// them, with one and with both.
const GATHERED: [f32; wood::BONDS + 1] = [0., 0.6, 1.];
/// How the rods lie that he has let go of: how far across the heap, how high,
/// how far along it, and how much aslant.
const FALLEN: [[f32; 4]; RODS] = [
    [0.02, 0.016, -0.86, 0.030],
    [-0.09, 0.017, -0.82, -0.045],
    [0.11, 0.016, -0.88, 0.055],
    [-0.03, 0.018, -0.80, -0.020],
    [0.17, 0.017, -0.84, 0.020],
    [-0.15, 0.016, -0.87, 0.050],
    [0.07, 0.043, -0.83, -0.060],
    [-0.06, 0.044, -0.89, 0.035],
    [0.13, 0.045, -0.81, -0.030],
    [-0.11, 0.042, -0.85, -0.050],
    [0.03, 0.068, -0.87, 0.060],
    [-0.02, 0.070, -0.82, -0.040],
];

/// Seconds until his hands are at the stool, and until the left one has got
/// from one rod to the next.
const TAKES: f32 = 0.6;
const REACHES: f32 = 0.55;
/// His hand pulls a rod aside, in radians: at first, and just before it is
/// off. It gives way in so many seconds.
const PULLS: [f32; 2] = [0.03, 0.15];
const GIVES: f32 = 0.09;
/// So near he has to be to a stool, to its rods or to a faggot, in metres.
const REACH: f32 = 2.4;
/// From farther away nobody sees them.
const SIGHT: f32 = 90.;
/// Where there is no room before him he looks for some to his sides, up to so
/// many radians and in steps of this size.
const AROUND: usize = 6;
const STEP: f32 = 0.52;
/// It slips from his shoulder in so many seconds, and lies so far to his left.
const SLIPS: f32 = 0.5;
const BESIDE: f32 = 0.45;

/// X does this. The first ids are the stools, then come their rods, and then
/// what lies about.
const WORK: usize = 0;
const DOWN: usize = 1;
const CUT: usize = 10;
const BIND: usize = 100;
const LIFT: usize = 1000;

/// So something stands there on the ground that looks this way.
fn stands(at: Vec2, front: Vec2, ground: impl Fn(Vec2) -> f32) -> Rigid {
    Rigid {
        rotation: Quat::from_rotation_z(front.x.atan2(-front.y)),
        offset: at.extend(ground(at)),
    }
}

/// So something long lies on the ground there. Its Z goes along it and its Y
/// looks up.
fn rests(at: Vec2, along: Vec2, ground: impl Fn(Vec2) -> f32) -> Rigid {
    let [low, high] = FEELS.map(|far| {
        let p = at + far * along;
        p.extend(ground(p))
    });
    let z = (high - low).normalize();
    let x = Vec3::Z.cross(z).normalize();
    let line = low.lerp(high, FEELS[0] / (FEELS[0] - FEELS[1]));
    Rigid {
        rotation: Quat::from_mat3(&Mat3::from_cols(x, z.cross(x), z)),
        offset: line.with_z(line.z.max(ground(at))),
    }
}

/// He has something long on his shoulder, up to `share`. Returns where its
/// middle is, with its Z along it.
pub(super) fn bears(walk: &Walk, frame: &mut Frame, share: f32) -> Rigid {
    let load = strokes::lifts(strokes::LIFTS);
    let load = load.moved(Rigid::moved(share * labour::strokes::sways(walk, frame)));
    let hands = load.hands.map(|hand| {
        hand.map(|it| Held {
            share: share * it.share,
            ..it
        })
    });
    hold(walk, frame, Trunk::default(), hands);
    let him = Rigid {
        rotation: frame.facing.unwrap_or(Quat::IDENTITY),
        offset: frame.root,
    };
    him.then(load.thing)
}

/// How a faggot is turned on the ground, and how high its middle is.
fn lain() -> Rigid {
    let level = rests(Vec2::new(0., -strokes::BEFORE), Vec2::X, |_| 0.);
    level.undo().then(strokes::lifts(0.).thing)
}

fn fallen(k: usize) -> Rigid {
    let [across, high, along, aslant] = FALLEN[k];
    Rigid {
        rotation: Quat::from_rotation_y(aslant) * Quat::from_rotation_z(1.7 * k as f32),
        offset: Vec3::new(across, high, along),
    }
}

fn place(it: wood::Place) -> Rigid {
    Rigid {
        rotation: Quat::from_array(it.turn).normalize(),
        offset: it.at.into(),
    }
}

/// So much of the way from one place to another, in a straight line. The curve
/// of `Rigid::between` would take a rod that rolls through the ground.
fn between(from: Rigid, to: Rigid, share: f32) -> Rigid {
    Rigid {
        rotation: from.rotation.slerp(to.rotation, share),
        offset: from.offset.lerp(to.offset, share),
    }
}

/// Where he stands before something long, so that its butts are to his right,
/// and which way he looks there.
fn before(at: Vec2, along: Vec2) -> [Vec2; 2] {
    let front = -along.perp();
    [at - strokes::BEFORE * front, front]
}

/// A stool in the village.
struct Spot {
    hazel: &'static Hazel,
    /// The stool itself, and the heap of its rods.
    stool: Rigid,
    heap: Rigid,
    /// The way that he looks to cut it.
    front: Vec2,
}

impl Spot {
    fn new(hazel: &'static Hazel, floor: &Footing) -> Self {
        let [middle, front] = [hazel.at, hazel.faces].map(Vec2::from);
        let ground = |p: Vec2| floor.ground_height(p);
        let heap = middle + HEAP.x * front.perp() - HEAP.y * front;
        Self {
            hazel,
            stool: stands(middle, front, ground),
            heap: rests(heap, -front, ground),
            front,
        }
    }

    /// Where he stands to cut this rod, and which way he looks.
    fn stand(&self, k: usize) -> [Vec2; 2] {
        let rod = self.standing(&rods()[k.min(RODS - 1)]);
        let at = rod.offset.truncate() - strokes::STANDS * self.front;
        [at, self.front]
    }

    /// Where the heap is, and which way its tips look.
    fn lies(&self) -> [Vec2; 2] {
        [self.heap.offset.truncate(), -self.front]
    }

    /// Where he stands for one of the bonds.
    fn bond(&self, k: usize) -> [Vec2; 2] {
        let [at, along] = self.lies();
        before(at + BONDS[k] * along, along)
    }

    fn standing(&self, rod: &Rod) -> Rigid {
        self.stool.then(place(rod.stands))
    }
}

/// What he does at a stool.
#[derive(Debug)]
struct Cuts {
    /// The rod that is before him, and how many strokes it takes.
    rod: usize,
    needs: u32,
    hits: u32,
    /// Seconds since a stroke began, and since the rod came off.
    stroke: Option<f32>,
    lays: Option<f32>,
    /// Seconds that his left hand has been on its way to the rod, and both of
    /// them to their work.
    reach: f32,
    hands: f32,
    /// How far the rod is pulled aside.
    bend: f32,
    leaves: bool,
}

impl Cuts {
    fn new(rod: usize) -> Self {
        Self {
            rod,
            needs: 1,
            hits: 0,
            stroke: None,
            lays: None,
            reach: REACHES,
            hands: 0.,
            bend: 0.,
            leaves: false,
        }
    }

    fn at_work(&self) -> bool {
        self.hands >= TAKES
    }

    /// One step of time. Returns whether the edge has just gone into the wood.
    fn step(&mut self, pulls: bool, dt: f32) -> bool {
        let rests = self.stroke.is_none() && self.lays.is_none();
        self.leaves |= self.rod >= RODS;
        if !self.leaves {
            self.hands = (self.hands + dt).min(TAKES);
        } else if rests {
            self.hands -= dt;
        }
        let mut bites = false;
        if let Some(at) = &mut self.stroke {
            let before = *at;
            *at += dt;
            bites = (before..*at).contains(&strokes::BITES);
            if *at >= strokes::STROKE {
                self.stroke = None;
            }
        }
        self.hits += u32::from(bites);
        if bites && self.hits >= self.needs {
            self.lays = Some(0.);
        } else if let Some(at) = &mut self.lays {
            *at += dt;
            if *at >= strokes::LANDS {
                (self.lays, self.hits, self.bend) = (None, 0, 0.);
                (self.rod, self.reach) = (self.rod + 1, 0.);
            }
        } else {
            self.reach = (self.reach + dt).min(REACHES);
        }
        let ready = self.at_work() && self.reach >= REACHES && !self.leaves;
        if ready && pulls && self.stroke.is_none() && self.lays.is_none() {
            self.stroke = Some(0.);
        }
        if self.lays.is_none() && self.reach >= REACHES {
            let share = self.hits as f32 / self.needs as f32;
            let pull = PULLS[0] + share * (PULLS[1] - PULLS[0]);
            let goal = if self.leaves { 0. } else { pull };
            self.bend += (goal - self.bend) * (dt / GIVES).min(1.);
        }
        bites
    }

    /// The rod that he has in his hand or cuts at, as it stands with the pull
    /// of his hand.
    fn stands(&self, spot: &Spot) -> Option<Rigid> {
        let own = spot.standing(rods().get(self.rod)?);
        // To his left, and a little towards him.
        let way = spot.stool.rotation * Vec3::new(-0.35, 0.94, 0.);
        Some(Rigid {
            rotation: Quat::from_axis_angle(way, self.bend) * own.rotation,
            ..own
        })
    }
}

/// Where he goes, and what for.
#[derive(Clone, Copy, Debug)]
enum Next {
    Cuts,
    Binds(usize),
    Lifts([f32; 3]),
    Lowers,
}

#[derive(Debug)]
enum Does {
    Goes(Approach, Next),
    Cuts(Cuts),
    /// One of the bonds, and seconds of it.
    Binds(usize, f32),
    Lifts(f32),
    Lowers(f32),
}

#[derive(Debug)]
struct Job {
    does: Does,
    /// The stool that it belongs to, if it is one.
    at: usize,
    /// Where he stands for it, and which way he looks.
    spot: [Vec2; 2],
    /// He wants to do something else as soon as he can.
    stops: bool,
}

/// Something that he has let fall from his shoulder: where that was, where it
/// lies, and seconds since then.
struct Slips {
    from: Rigid,
    to: [f32; 3],
    age: f32,
}

/// A stool, its rods while they belong to it, and their bonds.
struct Stands {
    stool: Mat4,
    rods: Option<[Mat4; RODS]>,
    bonds: [Option<Mat4>; wood::BONDS],
}

/// Where all of it is in this picture.
#[derive(Default)]
struct Sight {
    stools: Vec<Stands>,
    faggots: Vec<(u64, Mat4)>,
    hatchet: Option<Mat4>,
}

#[derive(Default)]
pub(super) struct Wood {
    walk: Option<Arc<Walk>>,
    spots: Vec<Spot>,
    job: Option<Job>,
    /// Seconds that the picture is ahead of the last step.
    ahead: f32,
    slips: Option<Slips>,
    /// What he has on his shoulder, as it was in the last picture.
    load: Option<Rigid>,
    sight: Sight,
    /// Where he stands and which way his front looks.
    stands: [Vec2; 2],
    aside: Vec3,
    /// What has just come down, and where.
    struck: Option<(Blow, Vec3)>,
    /// How far his hands are from what they hold.
    #[cfg(test)]
    missed: [Option<f32>; 2],
}

impl Wood {
    pub fn settle(&mut self, walk: Option<Arc<Walk>>, place: Place, floor: &mut Footing) {
        self.walk = walk;
        self.spots = (wood::stools(place).iter())
            .map(|it| Spot::new(it, floor))
            .collect();
        for it in &self.spots {
            floor.put(Obstacle {
                centre: it.stool.offset.truncate(),
                along: it.front,
                half: Vec2::splat(STUBS),
            });
        }
    }

    pub fn way(&self) -> Option<Way> {
        let Job { does, spot, .. } = self.job.as_ref()?;
        let [to, front] = *spot;
        Some(match does {
            Does::Goes(it, _) => it.way(to, front),
            _ => Way {
                to,
                front: Some(front),
            },
        })
    }

    pub fn aside(&self) -> Vec3 {
        self.aside
    }

    /// He is at it, and not on his way there.
    fn at_work(&self) -> bool {
        match self.job.as_ref().map(|it| &it.does) {
            Some(Does::Cuts(it)) => it.at_work(),
            Some(Does::Binds(..)) => true,
            _ => false,
        }
    }

    /// The day goes by as fast as at any other work.
    pub fn haste(&self) -> f64 {
        if self.at_work() { labour::HASTE } else { 1. }
    }

    /// He can let go of it with a key.
    pub fn holds_on(&self) -> bool {
        (self.job.as_ref()).is_some_and(|it| matches!(it.does, Does::Cuts(_)))
    }

    /// The stroke that he hears.
    pub fn heard(&mut self, ears: scene::Camera) -> Option<Strike> {
        let (blow, at) = self.struck.take()?;
        let (near, side) = labour::from(at, ears);
        Some(Strike { blow, near, side })
    }

    /// What lies there and could go on his shoulder.
    fn is_load(thing: &Thing) -> bool {
        thing.kind == FAGGOT
    }

    /// The way to a place from where he is, if there is one.
    fn goes(spot: [Vec2; 2], at: usize, next: Next, now: &Now) -> Option<Job> {
        let approach = Approach::find(now.floor, now.view.eye, spot[0])?;
        Some(Job {
            does: Does::Goes(approach, next),
            at,
            spot,
            stops: false,
        })
    }

    /// He sets down what he has on his shoulder. For that he turns to where
    /// there is room for all of it.
    fn lowers(&self, now: &Now) -> Job {
        let [at, front] = self.stands;
        let turned = |k: usize| {
            let side = if k.is_multiple_of(2) { 1. } else { -1. };
            Vec2::from_angle(side * STEP * k.div_ceil(2) as f32).rotate(front)
        };
        let free = |front: &Vec2| {
            let middle = at + strokes::BEFORE * *front;
            let ends = FEELS.map(|far| middle + 1.1 * far * front.perp());
            let high = |p: Vec2| now.floor.ground_height(p);
            let level = |p: Vec2| (high(p) - high(at)).abs() < 0.35;
            rest::free(now.floor, now.view.eye.z, [at, middle])
                && ends
                    .iter()
                    .all(|p| level(*p) && rest::free(now.floor, now.view.eye.z, [middle, *p]))
        };
        let front = (0..=AROUND).map(turned).find(free).unwrap_or(front);
        Job {
            does: Does::Goes(Approach::default(), Next::Lowers),
            at: 0,
            spot: [at, front],
            stops: false,
        }
    }

    /// Everything stops at once, and what he has on his shoulder falls.
    fn drops(&mut self, now: &mut Now) {
        self.job = None;
        if now.parish.man.shoulder.is_none() {
            return;
        }
        let [at, front] = self.stands;
        let at = at + BESIDE * front.perp();
        let to = at.extend(now.floor.ground_height(at)).to_array();
        now.parish.sets_down(to, (-front).to_angle());
        self.slips = self.load.take().map(|from| Slips { from, to, age: 0. });
    }

    /// He gets there, or one thing follows the other.
    fn follows(&mut self, now: &mut Now, frame: &Frame) {
        let Some(job) = &mut self.job else {
            return;
        };
        let [to, front] = job.spot;
        let done = match &mut job.does {
            Does::Goes(approach, next) => {
                let next = *next;
                match approach.step(to, front, now, frame) {
                    Some(true) => match next {
                        Next::Cuts => {
                            let id = &self.spots[job.at].hazel.id;
                            job.does = Does::Cuts(Cuts::new(now.parish.stool(id).cut));
                            false
                        }
                        Next::Binds(k) => {
                            job.does = Does::Binds(k, 0.);
                            false
                        }
                        Next::Lifts(at) => {
                            let i = now.parish.lying.iter().position(|it| it.at == at);
                            job.does = Does::Lifts(0.);
                            !i.is_some_and(|i| now.parish.shoulders(i))
                        }
                        Next::Lowers => {
                            job.does = Does::Lowers(0.);
                            false
                        }
                    },
                    Some(false) => true,
                    None => false,
                }
            }
            Does::Cuts(it) => it.leaves && it.hands <= 0.,
            Does::Binds(k, at) => {
                *at += now.dt;
                let (k, over) = (*k, *at >= strokes::BINDS);
                if over {
                    let spot = &self.spots[job.at];
                    let [_, along] = spot.lies();
                    let at = spot.heap.offset.to_array();
                    now.parish.binds(&spot.hazel.id, at, along.to_angle());
                    if k + 1 < BONDS.len() && !job.stops {
                        let next = Next::Binds(k + 1);
                        self.job = Self::goes(spot.bond(k + 1), job.at, next, now);
                        return;
                    }
                }
                over
            }
            Does::Lifts(at) => {
                *at += now.dt;
                *at >= strokes::LIFTS
            }
            Does::Lowers(at) => {
                *at += now.dt;
                let over = *at >= strokes::LIFTS;
                if over {
                    let [at, along] = [to + strokes::BEFORE * front, front.perp()];
                    let at = at.extend(now.floor.ground_height(at));
                    now.parish.sets_down(at.to_array(), along.to_angle());
                }
                over
            }
        };
        if done {
            self.job = None;
        }
    }

    /// The hatchet goes on in steps of its own.
    fn swings(&mut self, now: &mut Now) {
        let pulls = now.bout.as_ref().is_some_and(|bout| bout.pulls());
        self.ahead += now.dt * RATE;
        let whole = (self.ahead + 1e-3).floor();
        self.ahead = (self.ahead - whole).max(0.);
        let Some(job) = &mut self.job else {
            return;
        };
        let Does::Cuts(it) = &mut job.does else {
            return;
        };
        let spot = &self.spots[job.at];
        for _ in 0..whole as u32 {
            if let Some(rod) = rods().get(it.rod) {
                it.needs = now.parish.strokes(rod.thick);
                if it.step(pulls, 1. / RATE) {
                    self.struck = Some((Blow::Hatchet, spot.standing(rod).offset));
                    if it.lays == Some(0.) {
                        now.parish.cuts(&spot.hazel.id);
                    }
                }
            } else {
                it.step(false, 1. / RATE);
            }
        }
        let free = it.lays.is_some_and(|at| at > strokes::LETS_GO);
        job.spot = spot.stand(it.rod + usize::from(free));
    }

    /// Both his hands at the stool. Returns where the rod is that he is at.
    fn cuts(&mut self, walk: &Walk, frame: &mut Frame) -> Option<(usize, Rigid)> {
        let Some(Job {
            does: Does::Cuts(it),
            at,
            ..
        }) = &self.job
        else {
            return None;
        };
        let spot = &self.spots[*at];
        let [to, front] = spot.stand(it.rod);
        let ground = spot.stool.offset.z;
        let world = stands(to, front, |_| ground);
        let own = seen(frame, world);
        let home = world.undo();
        // Where the next one stands, or where the last one stood.
        let near = |k: usize| home.then(spot.standing(&rods()[k.min(RODS - 1)]));
        let lays = it.lays.unwrap_or(0.);
        let rod = it.stands(spot).map(|rod| home.then(rod));
        let last = near(it.rod.saturating_sub(1)).offset;
        let come = part(0., REACHES, it.reach);
        let goal = last.lerp(near(it.rod).offset, come);
        // He comes back for a rod as he went away with the last one, and the
        // hatchet comes with him.
        let turned = it.lays.unwrap_or(strokes::LETS_GO * (1. - come));
        let [back, down] = strokes::turns(turned);
        let down = it.lays.map_or(1. - come, |_| down);
        // His hands go with him to where he stands for the next one.
        let next = home.point(spot.stand(it.rod + 1)[0].extend(ground));
        let step = part(strokes::LETS_GO, strokes::GOES_ON, lays) * next;
        let right = strokes::cuts(it.stroke.unwrap_or(0.), goal);
        let right = strokes::hangs(right, down).moved(step);
        let (left, _) = strokes::lays(turned, rod.unwrap_or(near(it.rod)));
        let left = left.moved(step);
        let trunk = strokes::stoops(right, left, back);
        let share = part(0., TAKES, it.hands);
        let there = |key: Key| {
            let held = key.held();
            Some(Held {
                thing: own.then(held.thing),
                share,
                ..held
            })
        };
        let hands = [there(right), there(left)];
        let _missed = hold(walk, frame, trunk, hands);
        #[cfg(test)]
        if share >= 1. {
            self.missed = _missed.map(Some);
        }
        self.sight.hatchet = hands[0]
            .filter(|_| share > 0.3)
            .map(|it| placed(frame, it.thing));
        let rod = rod?;
        let gone = if it.lays.is_some() {
            let (_, held) = strokes::lays(lays.min(strokes::LETS_GO), rod);
            strokes::falls(held, home.then(spot.heap).then(fallen(it.rod)), lays)
        } else {
            rod
        };
        Some((it.rod, world.then(gone)))
    }

    /// His hands at a bond.
    fn binds(&mut self, walk: &Walk, frame: &mut Frame) {
        let Some(Job {
            does: Does::Binds(k, seconds),
            at,
            ..
        }) = self.job
        else {
            return;
        };
        let faggot = self.spots[at].heap.then(lain());
        let bond = seen(frame, faggot).point(Vec3::Z * BONDS[k]);
        let (trunk, hands) = strokes::binds(seconds, bond);
        let _missed = hold(walk, frame, trunk, hands);
        #[cfg(test)]
        if hands[0].is_some_and(|it| it.share >= 1.) {
            self.missed = _missed.map(Some);
        }
    }

    /// How far the rods of a stool have come into their faggot, and where its
    /// bonds are.
    fn bound(&self, i: usize, bonds: usize) -> (f32, [Option<Mat4>; wood::BONDS]) {
        let at = match &self.job {
            Some(Job {
                does: Does::Binds(k, seconds),
                at,
                ..
            }) if (*at, *k) == (i, bonds) => *seconds,
            _ => 0.,
        };
        let tight = part(strokes::WINDS, strokes::TIGHT, at);
        let faggot = self.spots[i].heap.then(lain()).matrix();
        let wound = |n: usize| {
            let there = n < bonds || n == bonds && at >= strokes::WINDS;
            let loose = if n < bonds { 0. } else { LOOSE * (1. - tight) };
            let middle = Mat4::from_translation(Vec3::Z * BONDS[n]);
            let wide = Mat4::from_scale(Vec3::new(1. + loose, 1. + loose, 1.));
            there.then(|| faggot * middle * wide * middle.inverse())
        };
        let come = part(strokes::GATHERS, strokes::TIGHT, at);
        let next = GATHERED[(bonds + 1).min(wood::BONDS)];
        (
            GATHERED[bonds] + come * (next - GATHERED[bonds]),
            std::array::from_fn(wound),
        )
    }

    /// The faggot between the ground and his shoulder, or on it.
    fn carries(&mut self, walk: &Walk, frame: &mut Frame, ground: impl Fn(Vec2) -> f32) {
        let does = self.job.as_ref().map(|it| (&it.does, it.spot));
        let (at, spot) = match does {
            Some((Does::Lifts(at), spot)) => (*at, Some(spot)),
            Some((Does::Lowers(at), spot)) => (strokes::LIFTS - at, Some(spot)),
            _ => (strokes::LIFTS, None),
        };
        let mut load = strokes::lifts(at);
        if let Some([to, front]) = spot {
            // At first it lies as the ground does.
            let world = stands(to, front, &ground);
            let lies = rests(to + strokes::BEFORE * front, front.perp(), &ground);
            let off = world.undo().then(lies).then(lain());
            let off = off.then(strokes::lifts(0.).thing.undo());
            let still = 1. - part(strokes::GRASPS, 0.6 * strokes::LIFTS, at);
            load = load.moved(Rigid::ID.between(off, still));
            let up = part(0.8 * strokes::LIFTS, strokes::LIFTS, at);
            load = load.moved(Rigid::ID.between(seen(frame, world), 1. - up));
        }
        let up = part(0.8 * strokes::LIFTS, strokes::LIFTS, at);
        let sway = up * labour::strokes::sways(walk, frame);
        load = load.moved(Rigid::moved(sway));
        let trunk = if spot.is_some() {
            load.trunk
        } else {
            Trunk::default()
        };
        let _missed = hold(walk, frame, trunk, load.hands);
        #[cfg(test)]
        for (i, it) in load.hands.iter().enumerate() {
            self.missed[i] = it.filter(|it| it.share >= 1.).map(|_| _missed[i]);
        }
        let him = Rigid {
            rotation: frame.facing.unwrap_or(Quat::IDENTITY),
            offset: frame.root,
        };
        let place = him.then(load.thing);
        self.sight.faggots.push((0, place.matrix()));
        self.load = Some(place);
    }
}

impl System for Wood {
    fn waits(&self, bound: Bound) -> bool {
        !matches!(bound, Bound::Nothing | Bound::Shoulder)
    }

    fn offers(&self, now: &Now) -> Vec<Offer> {
        let eye = now.view.eye;
        // Wherever he looks.
        let here = |line, id| Offer {
            at: eye + 0.02 * now.view.forward,
            reach: 1.,
            line,
            id,
        };
        if let Some(job) = &self.job {
            let asked = now.parish.asked.is_some();
            let cuts = matches!(&job.does, Does::Cuts(it) if !it.leaves) && !asked;
            return cuts
                .then(|| here("Hold to cut", WORK))
                .into_iter()
                .collect();
        }
        if !now.at_peace() {
            return vec![];
        }
        if let Some(load) = &now.parish.man.shoulder {
            let down = Offer {
                at: eye.with_z(eye.z - 1.6),
                reach: 1.,
                line: names("Set down", load, now),
                id: DOWN,
            };
            return vec![down];
        }
        let near = |at: Vec2, to: Vec2| {
            at.distance(eye.truncate()) < REACH && Approach::find(now.floor, eye, to).is_some()
        };
        let offer = |at: Vec3, line, id| Offer {
            at,
            reach: REACH,
            line,
            id,
        };
        let stools = self.spots.iter().enumerate().filter_map(|(i, spot)| {
            let done = now.parish.stool(&spot.hazel.id);
            let (at, heap) = (spot.stool.offset, spot.heap.offset);
            if done.cut < RODS {
                near(at.truncate(), spot.stand(done.cut)[0])
                    .then(|| offer(at + 0.7 * Vec3::Z, "Cut the rods", CUT + i))
            } else {
                (!done.is_empty() && near(heap.truncate(), spot.bond(done.bonds)[0]))
                    .then(|| offer(heap + 0.1 * Vec3::Z, "Bind the rods", BIND + i))
            }
        });
        let loads = now.parish.lying.iter().enumerate().filter_map(|(i, it)| {
            let at = Vec3::from(it.at);
            let along = Vec2::from_angle(it.turn);
            let there =
                Self::is_load(&it.thing) && near(at.truncate(), before(at.truncate(), along)[0]);
            there.then(|| offer(at + 0.1 * Vec3::Z, names("Lift", &it.thing, now), LIFT + i))
        });
        stools.chain(loads).collect()
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        if id == WORK {
            return Ok(());
        }
        let man = &mut now.parish.man;
        if id != DOWN {
            if man.torch.is_some() {
                now.say("Both your hands have to be free");
                return Ok(());
            }
            if (CUT..BIND).contains(&id) && man.hatchet().is_none() {
                now.say(match now.parish.place {
                    Place::Urquhart => "You need a hatchet. The smith in the castle sells one.",
                    _ => "You need a hatchet. Your mother has one at the chopping block.",
                });
                return Ok(());
            }
            man.put_away();
        }
        self.job = match id {
            DOWN => Some(self.lowers(now)),
            CUT..BIND => {
                let at = id - CUT;
                self.spots.get(at).and_then(|it| {
                    let stand = it.stand(now.parish.stool(&it.hazel.id).cut);
                    Self::goes(stand, at, Next::Cuts, now)
                })
            }
            BIND..LIFT => {
                let at = id - BIND;
                self.spots.get(at).and_then(|it| {
                    let k = now.parish.stool(&it.hazel.id).bonds;
                    Self::goes(it.bond(k), at, Next::Binds(k), now)
                })
            }
            _ => now.parish.lying.get(id - LIFT).and_then(|it| {
                let [x, y, _] = it.at;
                let spot = before(Vec2::new(x, y), Vec2::from_angle(it.turn));
                Self::goes(spot, 0, Next::Lifts(it.at), now)
            }),
        };
        Ok(())
    }

    /// Whoever wants to walk lets go first.
    fn press(&mut self, key: K, _now: &mut Now) -> Result<bool> {
        if matches!(key, K::KeyW | K::KeyA | K::KeyS | K::KeyD)
            && let Some(job) = &mut self.job
        {
            job.stops = true;
            match &mut job.does {
                Does::Goes(..) => self.job = None,
                Does::Cuts(it) => it.leaves = true,
                _ => {}
            }
        }
        Ok(false)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        self.aside = Vec3::ZERO;
        self.sight = Sight::default();
        #[cfg(test)]
        {
            self.missed = [None; 2];
        }
        let Some(walk) = self.walk.clone() else {
            return Ok(());
        };
        let front = frames[0].facing.map_or(Vec3::NEG_Y, |q| q * Vec3::NEG_Y);
        let front = front.truncate().normalize_or(Vec2::NEG_Y);
        self.stands = [frames[0].root.truncate(), front];
        let bare = now.bout.as_ref().is_none_or(|bout| bout.duel.bare());
        let dark = now.passage.is_some_and(|it| it.dark() >= 1.);
        if now.fights() || !bare || dark || now.parish.is_held() {
            self.drops(now);
        }
        // What he has sold he sets down for whoever has bought it.
        let sold = (now.parish.man.shoulder.as_ref()).is_some_and(|it| it.whose.is_some());
        if sold && self.job.is_none() && now.dt > 0. {
            self.job = Some(self.lowers(now));
        }
        let worked = self.at_work();
        self.follows(now, &frames[0]);
        self.swings(now);
        if worked {
            now.parish.works_wood(now.passed);
        }
        self.minds(now);

        let frame = &mut frames[0];
        let middle = |frame: &Frame| {
            let waist = Vec3::Z * (0.965 + 0.69 * walk.stature);
            frame.joint(crate::people::joint::WAIST).point(waist)
        };
        let stood = middle(frame);
        let cut = self.cuts(&walk, frame);
        self.binds(&walk, frame);
        self.load = None;
        if now.parish.man.shoulder.is_some() {
            let floor = &*now.floor;
            self.carries(&walk, frame, |p| floor.ground_height(p));
        }
        self.aside = middle(frame) - stood;
        self.sees(now, cut);
        Ok(())
    }

    fn show(&self, _parish: &Parish, objects: &mut Objects, _pose: &mut Pose) {
        let away = crate::motion::AWAY;
        for (i, it) in self.sight.stools.iter().enumerate() {
            let holder = ("wood", i as u64);
            objects.put("hazel-stool", holder, it.stool);
            let Some(rods) = &it.rods else {
                continue;
            };
            objects.put("hazel-rods", holder, it.stool);
            for (rod, at) in wood::rods().iter().zip(rods) {
                objects.part("hazel-rods", holder, rod.part, *at);
                objects.part("hazel-rods", holder, RODS + rod.part, *at);
            }
            if it.bonds.iter().any(Option::is_some) {
                let holder = ("wood", u64::MAX - i as u64);
                objects.put(FAGGOT, holder, away);
                for (k, at) in it.bonds.iter().enumerate() {
                    objects.part(FAGGOT, holder, 1 + k, at.unwrap_or(away));
                }
            }
        }
        for (id, at) in &self.sight.faggots {
            objects.put(FAGGOT, ("wood", *id), *at);
        }
        if let Some(at) = self.sight.hatchet {
            objects.put("hatchet", ("wood", 0), at);
        }
    }

    /// While he binds he goes from one bond to the other by himself.
    fn keeps_him(&self) -> bool {
        let goes = |it: &Job| matches!(it.does, Does::Goes(..));
        self.job.as_ref().is_some_and(|it| !goes(it))
    }
}

/// "Lift the faggot of hazel"
fn names(does: &str, thing: &Thing, now: &Now) -> &'static str {
    let what = now.kinds.of(thing).map(|kind| pack::whose(thing, kind));
    legend::kept(format!("{does} {}", what.unwrap_or_default()))
}

impl Wood {
    /// Whoever has bought one brings it in when nobody looks.
    fn minds(&mut self, now: &mut Now) {
        if let Some(it) = &mut self.slips {
            it.age += now.dt;
        }
        self.slips.take_if(|it| it.age >= SLIPS);
        let bought = |it: &parish::Lying| {
            Self::is_load(&it.thing) && it.thing.whose.is_some() && now.unseen(it.at.into())
        };
        if let Some(i) = now.parish.lying.iter().position(bought) {
            now.parish.stows(i);
        }
    }

    /// Everything that is not in his hands.
    fn sees(&mut self, now: &Now, cut: Option<(usize, Rigid)>) {
        let at_work = self.job.as_ref().map(|it| it.at);
        for (i, spot) in self.spots.iter().enumerate() {
            let done = now.parish.stool(&spot.hazel.id);
            let own = at_work == Some(i);
            let (come, bonds) = self.bound(i, done.bonds);
            let faggot = spot.heap.then(lain());
            let rod = |k: usize| {
                let rod = &rods()[k];
                match cut.filter(|(n, _)| own && *n == k) {
                    Some((_, at)) => at,
                    None if k >= done.cut => spot.standing(rod),
                    None => {
                        let lies = spot.heap.then(fallen(k));
                        between(lies, faggot.then(place(rod.bound)), come)
                    }
                }
            };
            let near = spot.stool.offset.distance(now.lens.eye) < SIGHT;
            let rods = (near && !done.is_empty()).then(|| std::array::from_fn(|k| rod(k).matrix()));
            self.sight.stools.push(Stands {
                stool: spot.stool.matrix(),
                rods,
                bonds,
            });
        }
        for it in now
            .parish
            .lying
            .iter()
            .filter(|it| Self::is_load(&it.thing))
        {
            let at = Vec3::from(it.at);
            if at.distance(now.lens.eye) > SIGHT {
                continue;
            }
            let ground = |p: Vec2| now.floor.ground_height(p);
            let lies = rests(at.truncate(), Vec2::from_angle(it.turn), ground).then(lain());
            // The same place is the same one in the next picture.
            let [x, y, _] = it.at.map(|v| u64::from(v.to_bits()));
            let id = 1 + (x ^ y.rotate_left(32)) / 2;
            let lies = match &self.slips {
                Some(slip) if slip.to == it.at => {
                    between(slip.from, lies, (slip.age / SLIPS).powi(2))
                }
                _ => lies,
            };
            self.sight.faggots.push((id, lies.matrix()));
        }
    }
}
