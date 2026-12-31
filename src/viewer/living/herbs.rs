//! Plants that he picks, and the bunches that dry at home. Each place where
//! something grows (assets/life/herbs.json) has its plant until he takes it.
//! He goes there, breaks it off low and puts it into the bosom of his cote.
//! Whoever knows it tells him its name. At home he hangs a bunch on a rail,
//! and some days later it is dry.
use super::{labour::sways, *};
use crate::{
    motion::{AWAY, Kind},
    parish::{PEGS, PEOPLE, Plant, Thing},
    people::{
        Rigid, Walk, joint,
        stroke::{Key, placed, seen},
        work::part,
    },
};
use glam::{Mat4, Quat};
use hands::{Course, Reach};
use legend::kept;
use rest::Approach;
use std::{
    collections::{BTreeMap, BTreeSet},
    f32::consts::{FRAC_PI_2, PI, TAU},
    sync::Arc,
};

pub(super) mod hands;
#[cfg(test)]
mod tests;

/// Metres at which he can take something, or hang it up, and at which somebody
/// tells him what he has there.
const REACH: f32 = 1.7;
const TALKS: f32 = 2.2;
/// So far from the ground he takes fruit from a twig, in metres. So near to
/// another bush the leaves of that one hide it.
const TWIGS: [f32; 2] = [0.92, 1.68];
const HIDES: f32 = 2.;
/// He turns by so many sixteenths at the most to get at a plant from another
/// side, and to have room before a peg.
const SIDES: [i32; 2] = [5, 1];
/// The plants near the lens are looked for again when it has gone so far.
const LOOKS: f32 = 0.5;
/// So many seconds his fingers need to close round something, and so steeply
/// broad leaves stand in his fist, in degrees.
const CLOSES: f32 = 0.3;
const STEEP: f32 = 80.;

/// The rail with the pegs on the north wall of his house, between the chest
/// and the post: its middle, how high it is above the floor, and how far apart
/// the pegs are.
const RAIL: Vec2 = Vec2::new(-9.58, 17.72);
const HANGS: f32 = 1.84;
const APART: f32 = 0.21;
/// The knot of a bunch hangs so far before the wall, and so far below the
/// rail, when its loop is over the peg. The model has its heads upwards.
const KNOT: [f32; 2] = [0.0675, 0.112];
const WALL: Vec2 = Vec2::Y;

/// X does this with them. The first numbers are those of the places.
const HANG: usize = 10_000;
const FETCH: usize = 20_000;
const ASK: usize = 30_000;
/// Who holds a model, by the same numbers.
const NAME: &str = "herbs";

/// How a bunch or a handful is, for the page of his things.
pub(super) fn state(thing: &Thing, worn: f32) -> &'static str {
    match (Plant::of(thing), worn) {
        (Some((_, true)), ..0.4) => "Dry and green.",
        (Some((_, true)), ..0.75) => "Dry.",
        (Some((_, true)), _) => "Dry and brittle.",
        (Some((plant, _)), _) if !plant.hangs() => {
            if worn < 0.5 {
                "Ripe."
            } else {
                "Soft."
            }
        }
        (_, ..0.5) => "Fresh.",
        (_, ..1.) => "Limp.",
        _ => "Withered.",
    }
}

/// How the wind bends what grows there, up to one. All that grows on the
/// ground has it from shaders/breeze.comp in the same way.
fn breeze(at: Vec2, t: f32, phase: f32) -> Vec2 {
    let (along, across) = (Vec2::new(0.96, -0.28), Vec2::new(0.28, 0.96));
    let (x, y) = (at.dot(along), at.dot(across));
    let front = 0.57 * (0.43 * x + 0.28 * y - 1.48 * t).sin()
        + 0.43 * (0.25 * x - 0.46 * y - 0.86 * t + 0.5).sin();
    let load = ((front + 0.72) / 1.57).clamp(0., 1.);
    let load = load * load * (3. - 2. * load);
    let wave = (1.53 * x + 0.66 * y - 5.04 * t + 0.62 * front).sin();
    let flurry = (3.57 * x - 2.36 * y - 9.76 * t + 0.65 * phase).sin();
    let bend = 0.10 + 0.55 * load + (0.12 + 0.08 * load) * wave + 0.085 * flurry;
    let twist = 0.12 * (0.88 * y - 0.26 * x + 1.71 * t).sin() + 0.06 * (4.16 * t + phase).cos();
    along * bend + across * twist
}

/// How the wind moves bushes and trees. The same as in shaders/deform.comp,
/// where the tallest of them sets the measure for all.
#[derive(Clone, Copy, Debug, Default)]
struct Sway(f32);

impl Sway {
    fn of(scene: &Scene) -> Self {
        let trees = scene.parts.iter().filter(|it| it.kind == Kind::Foliage);
        let corners = trees.flat_map(|it| {
            let first = 3 * it.first as usize;
            &scene.indices[first..first + 3 * it.count as usize]
        });
        let high = corners.map(|&i| scene.vertices[i as usize].position.z);
        Self(high.fold(0., f32::max))
    }

    /// How far all crowns lean at this time, about from -0.7 to 1.3.
    fn leans(self, t: f32) -> f32 {
        0.29 + 0.68 * (1.72 * t + 0.06 * self.0).sin() + 0.31 * (2.45 * t + 0.91 * self.0).sin()
    }

    /// How far a twig goes with its bush then, when the crowns lean by one.
    fn carries(self, twig: Vec3) -> Vec3 {
        let along = Vec3::new(0.96, -0.28, 0.);
        let low = self.0 / 6.;
        let u = (twig.z / low).clamp(0., 1.);
        let far = low * u * u * u * (1. - 0.5 * u) + (twig.z - low).max(0.);
        let tips = twig.dot(along) * u * u * (3. - 2. * u);
        let crown = 0.8 * (0.024 * self.0).min(0.14) / (self.0 - 0.5 * low);
        crown * (far * along - tips * Vec3::Z)
    }
}

/// A bush of the scene.
struct Bush<'a> {
    species: &'a str,
    root: Vec3,
    turn: Quat,
    size: f32,
    /// The size of the first of its kind. The wind bends that one, and all
    /// the others are copies of it.
    first: f32,
}

/// One place where something grows.
#[derive(Clone, Debug)]
struct Spot {
    plant: &'static Plant,
    /// The saved village knows it by this.
    key: String,
    model: &'static str,
    leaves: &'static [[f32; 2]],
    at: Vec3,
    turn: f32,
    /// How steeply the twig rises round which it sits.
    rise: f32,
    size: f32,
    /// A twig bears it, on this side of its bush.
    out: Option<Vec2>,
    /// So far the twig goes with its bush in the wind.
    sways: Vec3,
}

impl Spot {
    fn new(plant: &'static Plant, form: usize, at: Vec3, turn: f32, size: f32) -> Self {
        let form = form % plant.models.len();
        Self {
            plant,
            key: format!("{:.1} {:.1} {:.1}", at.x, at.y, at.z),
            model: &plant.models[form],
            leaves: plant.leaves.get(form).map_or(&[], |all| all),
            at,
            turn,
            rise: 0.,
            size,
            out: None,
            sways: Vec3::ZERO,
        }
    }

    fn turned(&self) -> Quat {
        Quat::from_rotation_z(self.turn) * Quat::from_rotation_x(self.rise)
    }

    /// As it grows. The wind has only so much of it.
    fn grows(&self, sway: Sway, wind: f32, share: f32) -> Mat4 {
        let size = Vec3::splat(self.size);
        let to = self.at + share * sway.leans(wind) * self.sways;
        let mut at = Mat4::from_scale_rotation_translation(size, self.turned(), to);
        let by = share * self.plant.bends * breeze(self.at.truncate(), wind, self.turn);
        at.z_axis += self.size * by.extend(0.).extend(0.);
        at
    }

    /// Where his hand takes it.
    fn grip(&self) -> Vec3 {
        let [out, up] = self.plant.grip;
        let side = Vec2::from_angle(self.turn + FRAC_PI_2);
        self.at + self.size * (out * side).extend(up)
    }

    /// Where he looks for it.
    fn middle(&self) -> Vec3 {
        let up = if self.out.is_some() { -0.03 } else { 0.18 };
        self.at + Vec3::Z * up
    }

    /// What he does to get it, if he stands on ground of this height.
    fn reach(&self, ground: f32) -> Reach {
        let up = self.grip().z - ground;
        match self.out {
            Some(_) => Reach::Twig(up),
            None => Reach::Stem(up),
        }
    }

    /// Where he stands for it. He would rather go straight there.
    fn stands(&self, floor: &Footing, eye: Vec3) -> Option<[Vec2; 2]> {
        let at = self.grip().truncate();
        let ahead = match self.out {
            Some(out) => -out,
            None => (at - eye.truncate()).normalize_or(Vec2::Y),
        };
        let reach = self.reach(floor.ground_height(at));
        stands([at, ahead], SIDES[0], reach, floor, eye)
    }
}

/// Where he stands to have something there under his hand, and which way he
/// looks then: ahead, or else on the next side on which there is room and to
/// which there is a way. Without any he is not offered it.
fn stands(
    [at, ahead]: [Vec2; 2],
    sides: i32,
    reach: Reach,
    floor: &Footing,
    eye: Vec3,
) -> Option<[Vec2; 2]> {
    (0..=2 * sides).find_map(|k| {
        let side = if k % 2 == 0 { 1 } else { -1 };
        let turn = Vec2::from_angle((side * ((k + 1) / 2)) as f32 * TAU / 16.);
        let front = turn.rotate(ahead);
        let to = before(at, front, reach);
        (floor.clear(to) && Approach::find(floor, eye, to).is_some()).then_some([to, front])
    })
}

/// A leaf that rises from its foot, until it stands in his fist.
fn rises([turn, rise]: [f32; 2], share: f32) -> Mat4 {
    let (sin, cos) = turn.to_radians().sin_cos();
    let by = share * (STEEP - rise).to_radians();
    Mat4::from_axis_angle(Vec3::new(sin, -cos, 0.), by)
}

/// Where he stands, looking that way, to have something under his hand.
fn before(at: Vec2, front: Vec2, reach: Reach) -> Vec2 {
    let [x, y, _] = Course::of(reach).meets().hand;
    at - x * front.perp() + y * front
}

/// The bunch on a peg, as the model has it, with its knot at the origin.
fn hung(rail: Vec3, peg: usize) -> Rigid {
    let [out, down] = KNOT;
    let side = APART * (peg as f32 - 0.5 * (PEGS - 1) as f32);
    Rigid {
        rotation: Quat::from_rotation_y(PI),
        offset: rail + Vec3::new(side, 0., -down) - out * WALL.extend(0.),
    }
}

/// A bunch that he hangs up or takes down: its model and how dry it looks.
#[derive(Clone, Copy, Debug, PartialEq)]
struct Bunch {
    model: &'static str,
    dry: usize,
}

impl Bunch {
    /// A model has three states and its loop.
    const STATES: usize = 3;

    fn of(thing: &Thing, dried: f32) -> Option<Self> {
        let (plant, dry) = Plant::of(thing)?;
        let dry = match (dry, dried.max(thing.worn)) {
            (true, _) => 2,
            (_, ..0.5) => 0,
            (_, ..0.85) => 1,
            _ => 2,
        };
        let model = plant.bunch.as_deref()?;
        Some(Self { model, dry })
    }

    fn put(self, objects: &mut Objects, id: usize, at: Mat4) {
        let holder = (NAME, id as u64);
        if objects.put(self.model, holder, at) {
            for state in (0..Self::STATES).filter(|state| *state != self.dry) {
                objects.part(self.model, holder, state, AWAY);
            }
        }
    }
}

/// What he does.
#[derive(Clone, Copy, Debug, PartialEq)]
enum What {
    Pick(usize),
    Hang(usize),
    Fetch(usize),
}

#[derive(Debug)]
struct Job {
    what: What,
    /// Where he stands for it, and which way he looks.
    stands: [Vec2; 2],
    /// He is still on his way there.
    approach: Option<Approach>,
    course: Course,
    at: f32,
    /// The parish knows of it.
    done: bool,
    /// What he hangs up or takes down.
    bunch: Option<Bunch>,
}

/// What he has in his hand.
#[derive(Clone, Copy, Debug)]
struct Held {
    at: Mat4,
    /// The same for its single leaves, and how far they have risen.
    leaves: Mat4,
    risen: f32,
}

#[derive(Default)]
pub(super) struct Herbs {
    walks: Vec<Arc<Walk>>,
    spots: Vec<Spot>,
    sway: Sway,
    /// The middle of the rail, if this is his village.
    rail: Option<Vec3>,
    /// Those places that can be seen now, and where the lens was when they
    /// were looked for.
    near: Vec<usize>,
    from: Option<Vec3>,
    /// Where nothing is left of it.
    bare: BTreeSet<usize>,
    /// What hangs on each peg, as it is seen now.
    hung: [Option<Bunch>; PEGS],
    /// Everybody's head but his own.
    heads: Vec<Vec3>,
    job: Option<Job>,
    held: Option<Held>,
    aside: Vec3,
    #[cfg(test)]
    missed: Option<f32>,
}

impl Herbs {
    pub fn settle(&mut self, walks: Vec<Arc<Walk>>, scene: &Scene, floor: &Footing) {
        let Some(site) = &scene.site else {
            return;
        };
        let bushes = site.plants.iter().map(|it| {
            let first = site.plants.iter().find(|p| p.species == it.species);
            Bush {
                species: &it.species,
                root: it.root.into(),
                turn: Quat::from_rotation_z(it.angle),
                size: it.scale,
                first: first.map_or(it.scale, |p| p.scale),
            }
        });
        self.walks = walks;
        self.sway = Sway::of(scene);
        self.spots = grown(bushes.collect(), self.sway, floor);
        let below = RAIL - 0.6 * WALL;
        self.rail = Some(RAIL.extend(floor.ground_height(below) + HANGS));
    }

    pub fn way(&self) -> Option<Way> {
        let Job {
            approach,
            stands: [to, front],
            ..
        } = self.job.as_ref()?;
        Some(match approach {
            Some(approach) => approach.way(*to, *front),
            None => Way {
                to: *to,
                front: Some(*front),
            },
        })
    }

    pub fn aside(&self) -> Vec3 {
        self.aside
    }

    /// It is another day, and what he has picked since may stand there again.
    pub fn forget(&mut self) {
        (self.near, self.from) = (vec![], None);
        self.bare.clear();
    }

    /// The nearest places, as many as there are models for. Nobody sees those
    /// change that are far away.
    fn looks(&mut self, now: &Now) {
        let eye = now.lens.eye;
        if self.from.is_none_or(|from| from.distance(eye) > LOOKS) {
            let far = |i: &usize| self.spots[*i].at.distance_squared(eye);
            let mut all: Vec<usize> = (0..self.spots.len()).collect();
            all.sort_by(|a, b| far(a).total_cmp(&far(b)));
            let mut left = BTreeMap::new();
            all.retain(|&i| {
                let model = self.spots[i].model;
                let left = left
                    .entry(model)
                    .or_insert_with(|| now.objects.count(model));
                *left > 0 && {
                    *left -= 1;
                    true
                }
            });
            let new = all.iter().filter(|i| !self.near.contains(i));
            for &i in new {
                let Spot { plant, key, .. } = &self.spots[i];
                if now.parish.grows(plant, key) {
                    self.bare.remove(&i);
                } else {
                    self.bare.insert(i);
                }
            }
            (self.near, self.from) = (all, Some(eye));
        }
        for &i in &self.near {
            let Spot { plant, key, at, .. } = &self.spots[i];
            if self.bare.contains(&i) && now.unseen(*at) && now.parish.grows(plant, key) {
                self.bare.remove(&i);
            }
        }
    }

    /// A bunch looks drier when nobody looks at it.
    fn dries(&mut self, now: &Now) {
        let Some(rail) = self.rail else {
            return;
        };
        for peg in 0..PEGS {
            let it = now.parish.herbs.hung.get(&peg);
            let new = it.and_then(|it| Bunch::of(&it.thing, now.parish.dried(peg)?));
            let way = hung(rail, peg).offset - now.lens.eye;
            let behind = way.normalize_or_zero().dot(now.lens.forward) < 0.3;
            let same = |old: Bunch| new.is_some_and(|new| new.model == old.model);
            if !self.hung[peg].is_some_and(same) || behind || now.unseen(now.lens.eye + way) {
                self.hung[peg] = new;
            }
        }
    }

    /// What he does at a peg, and where he stands for it.
    fn at_peg(&self, id: usize, floor: &Footing, eye: Vec3) -> Option<(What, Reach, [Vec2; 2])> {
        let (what, peg, reach) = match id {
            FETCH.. => (What::Fetch(id - FETCH), id - FETCH, Reach::Down),
            _ => (What::Hang(id - HANG), id - HANG, Reach::Up),
        };
        let at = hung(self.rail?, peg).offset.truncate();
        let stands = stands([at, WALL], SIDES[1], reach, floor, eye)?;
        Some((what, reach, stands))
    }

    /// He begins with it, unless he has something in his hands.
    fn begins(&mut self, what: What, stands: [Vec2; 2], course: Course, now: &mut Now) {
        let man = &now.parish.man;
        if man.torch.is_some() || man.held.is_some() {
            now.say("Both your hands have to be free");
            return;
        }
        let bunch = match what {
            What::Pick(_) => None,
            What::Hang(_) => (now.parish.to_dry()).and_then(|at| Bunch::of(&man.pack[at], 0.)),
            What::Fetch(peg) => self.hung[peg],
        };
        let approach = Approach::find(now.floor, now.view.eye, stands[0]);
        self.job = approach.map(|approach| Job {
            what,
            stands,
            approach: Some(approach),
            course,
            at: 0.,
            done: false,
            bunch,
        });
    }

    /// One picture of what he does.
    fn goes(&mut self, now: &mut Now, frame: &Frame) {
        let bare = now.bout.as_ref().is_none_or(|bout| bout.duel.bare());
        let dark = now.passage.is_some_and(|it| it.dark() >= 1.);
        if now.fights() || !bare || dark || now.parish.is_held() {
            self.job = None;
        }
        let Some(job) = &mut self.job else {
            return;
        };
        let [to, front] = job.stands;
        if let Some(approach) = &mut job.approach {
            match approach.step(to, front, now, frame) {
                Some(true) => job.approach = None,
                Some(false) => self.job = None,
                None => {}
            }
            return;
        }
        job.at += now.dt;
        let [takes, leaves] = job.course.has;
        let counts = if matches!(job.what, What::Hang(_)) {
            leaves
        } else {
            takes
        };
        if job.at >= counts && !job.done {
            job.done = true;
            match job.what {
                What::Pick(i) => {
                    let Spot { plant, key, .. } = &self.spots[i];
                    now.parish.picks(plant, key);
                    self.bare.insert(i);
                }
                What::Hang(peg) => {
                    now.parish.hangs_up(peg);
                    self.hung[peg] = job.bunch;
                }
                What::Fetch(peg) => {
                    now.parish.takes_down(peg);
                    self.hung[peg] = None;
                }
            }
        }
        if job.at >= job.course.ends {
            self.job = None;
        }
    }

    /// His hand goes there, and what he takes goes with it.
    fn shows(&mut self, walk: &Walk, frame: &mut Frame) {
        self.held = None;
        #[cfg(test)]
        {
            self.missed = None;
        }
        let Some(job) = self.job.as_ref().filter(|it| it.approach.is_none()) else {
            return;
        };
        let (key, share, near) = job.course.at(job.at);
        // Where the thing grows or hangs, as he sees it, and where it is in
        // his hand then.
        let meets = job.course.meets();
        let spot = match job.what {
            What::Pick(i) => Some(&self.spots[i]),
            _ => None,
        };
        let there = match (spot, job.what, self.rail) {
            (Some(spot), ..) => Rigid {
                rotation: spot.turned(),
                offset: spot.grip(),
            },
            (_, What::Hang(peg) | What::Fetch(peg), Some(rail)) => hung(rail, peg),
            _ => return,
        };
        let there = seen(frame, there);
        let off = there.offset - Vec3::from(meets.hand);
        let by = near * off + (1. - near) * sways(walk, frame);
        let _missed = job.course.reaches(key.moved(by), share, walk, frame);
        #[cfg(test)]
        if share >= 1. {
            self.missed = Some(_missed);
        }

        // A plant stays where it is until his fingers have closed round it.
        let [takes, leaves] = job.course.has;
        let closed = job.course.there;
        let from = if spot.is_some() {
            closed - CLOSES
        } else {
            takes
        };
        if !(from..leaves).contains(&job.at) {
            return;
        }
        // A stem comes to lie along his fist. Fruit stays as it was in there,
        // and a bunch hangs down from it.
        let fist = |key: Key| key.held().thing.rotation;
        let first = fist(meets).conjugate() * there.rotation;
        let hand = Vec3::from(key.moved(by).hand);
        let held = match spot {
            Some(_) if job.at < closed => there,
            Some(it) => {
                let along = Quat::from_rotation_arc(first * Vec3::Z, Vec3::Z) * first;
                let laid = if it.out.is_none() { along } else { first };
                let lies = first.slerp(laid, part(closed, takes, job.at));
                Rigid {
                    rotation: fist(key) * lies,
                    offset: hand,
                }
            }
            None => Rigid {
                offset: hand,
                ..there
            },
        };
        let hides = job.course.hides(job.at);
        let mut at = placed(frame, held);
        let chest = Vec3::new(0., -0.02, 1.16 + 0.8 * walk.stature);
        let inside = frame.joint(joint::CHEST).point(chest);
        at.w_axis = (at.w_axis.truncate().lerp(inside, hides)).extend(1.);
        at *= Mat4::from_scale(Vec3::splat(1. - 0.7 * hides));
        let risen = part(closed - CLOSES, closed, job.at);
        let (mut core, mut leaves) = (at, at);
        if let Some(spot) = spot {
            let [narrow, long] = spot.plant.gathers;
            let [out, up] = spot.plant.grip;
            let grip = Mat4::from_translation(-Vec3::new(0., out, up));
            let gathered = Vec3::ONE.lerp(Vec3::new(narrow, narrow, long), risen);
            core *= Mat4::from_scale(spot.size * gathered) * grip;
            leaves *= Mat4::from_scale(Vec3::splat(spot.size)) * grip;
        }
        self.held = Some(Held {
            at: core,
            leaves,
            risen,
        });
    }
}

/// Every place where something grows here: those that the file names, and the
/// twigs that he can reach.
fn grown(bushes: Vec<Bush>, sway: Sway, floor: &Footing) -> Vec<Spot> {
    let mut all = vec![];
    for plant in Plant::all() {
        for (k, &[x, y, turn, size]) in plant.places.iter().enumerate() {
            let at = Vec2::new(x, y);
            let at = at.extend(floor.ground_height(at));
            all.push(Spot::new(plant, k, at, turn.to_radians(), size));
        }
        for bush in &bushes {
            let twigs = plant.on.get(bush.species).into_iter().flatten();
            let twigs = twigs.enumerate().filter_map(|(k, twig)| {
                let at = bush.first * Vec3::from(twig.at());
                let grows = |v: Vec3| bush.turn * (bush.size / bush.first * v);
                let out = grows(at).truncate().normalize();
                let way = twig.way().map(|it| it.map(f32::to_radians));
                let side = match way {
                    Some([turn, _]) => {
                        (bush.turn * Quat::from_rotation_z(turn) * Vec3::X).truncate()
                    }
                    None => out,
                };
                let side = side.to_angle() - FRAC_PI_2;
                let mut spot = Spot::new(plant, k, bush.root + grows(at), side, 1.);
                spot.rise = way.map_or(0., |[_, rise]| rise);
                spot.out = Some(out);
                spot.sways = grows(sway.carries(at));
                let ground = floor.ground_height(spot.at.truncate());
                let high = (TWIGS[0]..TWIGS[1]).contains(&(spot.grip().z - ground));
                let to = before(spot.grip().truncate(), -out, spot.reach(ground));
                let hides = |it: &&Bush| it.root.truncate().distance(to) < HIDES * it.size;
                let others = bushes.iter().filter(|it| it.root != bush.root);
                let seen = others.filter(hides).count() == 0;
                (high && seen && floor.clear(to)).then_some(spot)
            });
            let twigs: Vec<_> = twigs.collect();
            // Some of them, all round the bush.
            let some = plant.each.min(twigs.len());
            all.extend((0..some).map(|k| twigs[k * twigs.len() / some].clone()));
        }
    }
    all
}

impl System for Herbs {
    fn has_target(&self, id: usize) -> bool {
        // Until he hangs it up, the place below the peg is empty.
        !(HANG..FETCH).contains(&id)
    }

    fn offers(&self, now: &Now) -> Vec<Offer> {
        if self.job.is_some() || !now.at_peace() {
            return vec![];
        }
        let (parish, eye) = (&*now.parish, now.view.eye);
        let far = |at: Vec3| at.truncate().distance(eye.truncate());
        let offer = |at, reach, line: String, id| Offer {
            at,
            reach,
            line: kept(line),
            id,
        };
        let grows = |(id, it): (usize, &Spot)| {
            let there = far(it.at) < REACH && parish.grows(it.plant, &it.key);
            (there && it.stands(now.floor, eye).is_some()).then(|| {
                let line = format!("Pick the {}", parish.calls(it.plant));
                offer(it.middle(), REACH, line, id)
            })
        };
        let mut all: Vec<_> = (self.spots.iter().enumerate()).filter_map(grows).collect();
        for (who, &at) in now.cast.iter().zip(&self.heads).skip(1) {
            let near = far(at) < TALKS && parish.awake(who);
            let wants = parish.would_learn(who).filter(|_| near);
            if let (Some((plant, _)), Some(him)) = (wants, PEOPLE.get(who)) {
                let line = format!("Ask {} about the {}", him.known(), parish.calls(plant));
                all.push(offer(at, TALKS, line, ASK + all.len()));
            }
        }
        let Some(rail) = self.rail.filter(|rail| far(*rail) < REACH) else {
            return all;
        };
        let fresh = parish.to_dry().map(|at| &parish.man.pack[at]);
        all.extend((0..PEGS).filter_map(|peg| {
            let hangs = parish.herbs.hung.get(&peg).map(|it| &it.thing);
            let (plant, dry) = Plant::of(hangs.or(fresh)?)?;
            let name = parish.calls(plant);
            let (id, line) = match (hangs, dry) {
                (None, _) => (HANG, format!("Hang up the {name} to dry")),
                (_, true) => (FETCH, format!("Take down the dry {name}")),
                (_, false) => (FETCH, format!("Take down the {name}")),
            };
            self.at_peg(id + peg, now.floor, eye)?;
            Some(offer(hung(rail, peg).offset, REACH, line, id + peg))
        }));
        all
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        match id {
            ASK.. => {
                let told = now.cast.iter().zip(&self.heads).skip(1);
                let far = |at: Vec3| (at - now.view.eye).normalize().dot(now.view.forward);
                let told = told.filter_map(|(who, &at)| {
                    let (plant, line) = now.parish.would_learn(who)?;
                    let near = at.distance(now.view.eye) < 2. * TALKS && now.parish.awake(who);
                    near.then_some((far(at), who, plant, line))
                });
                let told = told.max_by(|a, b| a.0.total_cmp(&b.0));
                if let Some((_, who, plant, line)) = told {
                    now.tell(who, line);
                    now.parish.learns_name(plant);
                }
            }
            HANG.. => {
                let there = self.at_peg(id, now.floor, now.view.eye);
                if let Some((what, reach, stands)) = there {
                    self.begins(what, stands, Course::of(reach), now);
                }
            }
            _ => {
                let stands = self.spots.get(id);
                let stands = stands.and_then(|it| it.stands(now.floor, now.view.eye));
                if let Some(stands) = stands {
                    let reach = self.spots[id].reach(now.floor.ground_height(stands[0]));
                    self.begins(What::Pick(id), stands, Course::of(reach), now);
                }
            }
        }
        Ok(())
    }

    /// Whoever wants to walk somewhere else does.
    fn press(&mut self, key: K, _now: &mut Now) -> Result<bool> {
        if matches!(key, K::KeyW | K::KeyA | K::KeyS | K::KeyD) {
            self.job.take_if(|it| it.approach.is_some());
        }
        Ok(false)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        self.aside = Vec3::ZERO;
        let Some(walk) = self.walks.first().cloned() else {
            return Ok(());
        };
        self.looks(now);
        let head = Vec3::Z * 1.62;
        self.heads.clear();
        (self.heads).extend(frames.iter().map(|it| it.joint(joint::HEAD).point(head)));
        self.goes(now, &frames[0]);
        self.dries(now);
        let waist = Vec3::Z * (0.965 + 0.69 * walk.stature);
        let stood = frames[0].joint(joint::WAIST).point(waist);
        self.shows(&walk, &mut frames[0]);
        self.aside = frames[0].joint(joint::WAIST).point(waist) - stood;
        Ok(())
    }

    fn show(&self, _parish: &Parish, objects: &mut Objects, pose: &mut Pose) {
        let job = self.job.as_ref().filter(|it| it.approach.is_none());
        for &i in &self.near {
            let (spot, holder) = (&self.spots[i], (NAME, i as u64));
            let his = job.filter(|it| it.what == What::Pick(i));
            // The wind has nothing of it any more once his hand is there.
            let free = his.map_or(1., |it| {
                let closes = it.course.there - CLOSES;
                1. - part(closes - CLOSES, closes, it.at)
            });
            let at = spot.grows(self.sway, pose.wind, free);
            if !objects.put(spot.model, holder, at) {
                continue;
            }
            // What he takes is the first part of it, and the second one stays.
            // Broad leaves are the others.
            let held = self.held.filter(|_| his.is_some());
            if held.is_none() && !self.bare.contains(&i) {
                continue;
            }
            let at = held.map_or(AWAY, |it| it.at);
            objects.part(spot.model, holder, 0, at);
            for (k, &leaf) in spot.leaves.iter().enumerate() {
                let at = held.map_or(AWAY, |it| it.leaves * rises(leaf, it.risen));
                objects.part(spot.model, holder, 2 + k, at);
            }
        }
        let Some(rail) = self.rail else {
            return;
        };
        let board = Mat4::from_rotation_translation(Quat::from_rotation_z(-FRAC_PI_2), rail);
        objects.put("herb-rail", (NAME, HANG as u64), board);
        for (peg, bunch) in self.hung.iter().enumerate() {
            if let Some(bunch) = bunch {
                bunch.put(objects, HANG + peg, hung(rail, peg).matrix());
            }
        }
        let bunch = job.and_then(|it| it.bunch);
        if let (Some(bunch), Some(held)) = (bunch, self.held) {
            bunch.put(objects, FETCH, held.at);
        }
    }

    fn keeps_him(&self) -> bool {
        self.job.as_ref().is_some_and(|it| it.approach.is_none())
    }
}
