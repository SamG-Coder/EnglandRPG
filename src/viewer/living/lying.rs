//! What lies about: things that he has put down, and things of others. X
//! takes up what is before him. A thing without a model of its own is seen as
//! a folded cloth of its colour or as a bundle, never as nothing.
use super::*;
use crate::{
    footing::EYE,
    parish::{Kind, Lying, Moment, Slot, Sort, Thing},
    people::{Rigid, Walk, joint},
};
use glam::Vec2;
use legend::kept;
use objects::Spot;
use pack::whose;
use std::{f32::consts::FRAC_PI_4, sync::Arc};
use takes::{Held, Job};

mod takes;

/// Metres before his feet at which he puts something down. If there is
/// something already it goes farther away by this much, or to the side.
const BEFORE: f32 = 0.5;
const FARTHER: f32 = 0.15;
/// So much room his own feet need, and so far apart things lie.
const FEET: f32 = 0.25;
const APART: f32 = 0.03;
/// How near he has to be to take something up.
const REACH: f32 = 1.2;
/// What he looks straight at is what he means. This is the cosine of how far
/// beside it he may look.
const STRAIGHT: f32 = 0.985;
/// From farther away nobody sees what lies there.
const SIGHT: f32 = 40.;
/// Seconds of the village after which the sellers look at their boards again.
const LOOKS: f64 = 60.;
/// Things without a model of their own look like this.
const BUNDLE: &str = "bundle";
/// So deep it lies in the grass or in the dust.
const DEEP: f32 = 0.004;
/// No stone lifts it more than this, in metres.
const LIFTED: f32 = 0.03;
/// The ground is felt so far to each side at least, in metres.
const FEELS: f32 = 0.1;

struct Seen {
    model: &'static str,
    id: u64,
    spot: Spot,
    upright: bool,
    worn: f32,
}

#[derive(Default)]
pub(super) struct Things {
    seen: Vec<Seen>,
    walk: Option<Arc<Walk>>,
    /// He sits, lies or has something else to do. Then what he takes is his at
    /// once.
    pub kept: bool,
    /// He takes something up.
    job: Option<Job>,
    held: Option<Held>,
    /// How far his hand is from where it should be.
    missed: f32,
    aside: Vec3,
    /// When the sellers have last put something on their boards.
    set_out: Option<Moment>,
}

/// The same place is the same thing in the next picture.
fn number(it: &Lying) -> u64 {
    let [x, y, z] = it.at.map(|v| u64::from(v.to_bits()));
    x ^ y.rotate_left(21) ^ z.rotate_left(42)
}

/// A sword that he has taken up goes to his side if none is there and he has a
/// girdle on.
fn girds(now: &mut Now) {
    let man = &mut now.parish.man;
    if man.sword.is_none() && man.worn.contains_key(&Slot::Girdle) {
        let sword = |it: &Thing| {
            now.kinds
                .of(it)
                .is_some_and(|kind| kind.sort == Sort::Sword)
        };
        man.sword = man.held.take_if(|it| sword(it));
    }
}

/// He has put it into the bosom of his cote, where nobody sees it any more.
/// Food and drink stay in his hand.
fn stows(now: &mut Now) {
    let man = &mut now.parish.man;
    let kind = man.held.as_ref().and_then(|it| now.kinds.of(it));
    if kind.is_some_and(|kind| kind.meal.is_none()) {
        man.put_away();
    }
}

impl Things {
    pub fn settle(&mut self, walk: Option<Arc<Walk>>) {
        self.walk = walk;
    }

    /// He goes to where he can reach it.
    pub fn way(&self) -> Option<Way> {
        self.job.as_ref().map(Job::way)
    }

    pub fn aside(&self) -> Vec3 {
        self.aside
    }

    /// The sellers put a ware on their boards and take it in again. He sees
    /// nothing of it, and in a place that has only begun everything is there.
    fn sets_out(&mut self, now: &mut Now) {
        let last = self.set_out.map(|then| now.parish.now.since(then));
        if last.is_some_and(|since| (0. ..LOOKS).contains(&since)) {
            return;
        }
        self.set_out = Some(now.parish.now);
        let begins = last.is_none() && !now.parish.has_set_out();
        let dark = begins || now.passage.is_some_and(|it| it.dark() >= 1.);
        let eye = now.view.eye;
        now.parish
            .sets_out(|at| dark || at.distance(eye) > SIGHT + REACH);
    }

    /// One picture of how he takes something up.
    fn goes(&mut self, now: &mut Now, frame: &Frame) {
        let Some(job) = &mut self.job else {
            return;
        };
        let bare = now.bout.as_ref().is_none_or(|bout| bout.duel.bare());
        let dark = now.passage.is_some_and(|it| it.dark() >= 1.);
        let which = job.which(&now.parish.lying);
        let lost = !job.has_it() && which.is_none();
        let ends = now.fights() || !bare || dark || now.parish.is_held() || lost;
        match job.goes(now, frame).filter(|_| !ends) {
            Some(true) => {
                // Whoever sees it says something.
                which.and_then(|i| now.parish.take(i));
            }
            Some(false) => {}
            None => {
                if job.has_it() {
                    girds(now);
                    stows(now);
                }
                self.job = None;
            }
        }
    }
}

/// What something covers as seen from above: everything so near to a line.
#[derive(Clone, Copy, Debug)]
struct Cover {
    ends: [Vec2; 2],
    near: f32,
}

impl Cover {
    /// Half its width and half its length, with the long side across the way
    /// that `turn` looks.
    fn new(at: Vec2, turn: f32, half: Vec2) -> Self {
        let along = (half.y - half.x) * Vec2::from_angle(turn).perp();
        Self {
            ends: [at - along, at + along],
            near: half.x,
        }
    }

    /// Metres between two of them. Less than nothing if they overlap.
    fn from(self, other: Self) -> f32 {
        let ([a, b], [c, d]) = (self.ends, other.ends);
        let side = |a: Vec2, b: Vec2, p: Vec2| (b - a).perp_dot(p - a);
        let cross = side(a, b, c) * side(a, b, d) < 0. && side(c, d, a) * side(c, d, b) < 0.;
        let to = |p: Vec2, a: Vec2, b: Vec2| {
            let along = (p - a).dot(b - a) / (b - a).length_squared().max(1e-9);
            p.distance(a.lerp(b, along.clamp(0., 1.)))
        };
        let far = [to(a, c, d), to(b, c, d), to(c, a, b), to(d, a, b)];
        let far = far.into_iter().fold(f32::MAX, f32::min);
        let far = if cross { 0. } else { far };
        far - self.near - other.near
    }
}

/// The model that is seen where it lies: its own, a folded cloth, a bundle.
fn model(objects: &Objects, kind: &Kind) -> Option<&'static str> {
    let like = kind.lies.as_deref().unwrap_or_default();
    let mut all = [kind.id.as_str(), like, BUNDLE].into_iter();
    (all.find(|name| objects.count(name) > 0)).map(|name| kept(name.into()))
}

/// A cup stands, and everything else lies.
fn upright(kind: &Kind) -> bool {
    kind.sort == Sort::Drink
}

/// The place nearest to the one before his feet where nothing else is
/// covered, and how it lies there.
fn spot(lying: &[Cover], half: Vec2, floor: &Footing, eye: Vec3, front: f32) -> (Vec3, f32) {
    let feet = eye.truncate();
    let him = Cover::new(feet, 0., Vec2::splat(FEET));
    // He cannot reach through a wall or down from a bank.
    let reaches = |p: Vec2| {
        let way = (p - feet).extend(0.);
        floor.step(eye, way).distance(eye + way) < 0.2
    };
    let mut ways: Vec<_> = (0..6)
        .flat_map(|far| (-3..=4_i32).map(move |turn| (far, turn)))
        .collect();
    ways.sort_by_key(|(far, turn)| far + turn.abs());
    let mut best = (f32::MIN, eye, front);
    for (far, turn) in ways {
        let turn = front + turn as f32 * FRAC_PI_4;
        let way = (BEFORE + FARTHER * far as f32) * Vec2::from_angle(turn);
        let it = Cover::new(feet + way, turn, half);
        let [a, b] = it.ends;
        if ![feet + way, a, b].into_iter().all(reaches) {
            continue;
        }
        let free = lying.iter().chain([&him]).map(|other| it.from(*other));
        let free = free.fold(APART, f32::min);
        if free > best.0 {
            best = (free, floor.step(eye, way.extend(0.)), turn);
        }
        if free >= APART {
            break;
        }
    }
    (best.1 - EYE * Vec3::Z, best.2)
}

impl Living {
    /// He puts something down before his feet.
    pub(super) fn put_down(&mut self, thing: Thing, floor: &Footing, eye: Vec3, front: f32) {
        let half = |thing: &Thing| {
            let kind = self.kinds.of(thing)?;
            let model = model(&self.objects, kind)?;
            self.objects.covers(model, upright(kind))
        };
        let half = |thing: &Thing| half(thing).unwrap_or(Vec2::splat(0.1));
        let lying: Vec<_> = (self.parish.lying.iter())
            .map(|it| Cover::new(Vec3::from(it.at).truncate(), it.turn, half(&it.thing)))
            .collect();
        let (at, turn) = spot(&lying, half(&thing), floor, eye, front);
        self.parish.puts_down(thing, at.to_array(), turn);
    }
}

impl System for Things {
    fn offers(&self, now: &Now) -> Vec<Offer> {
        if now.loaded() || now.fights() || self.job.is_some() {
            return vec![];
        }
        let line = |(id, it): (usize, &Lying)| {
            let kind = now.kinds.of(&it.thing)?;
            // Too large for his hand (wood.rs).
            if kind.sort == Sort::Wood {
                return None;
            }
            // His left hand takes up a torch from the ground, if it is free.
            // See torch.rs.
            let low = || it.low(now.floor.ground_height(Vec3::from(it.at).truncate()));
            if kind.is_torch() && (it.thing.lit || now.parish.man.torch.is_none() && low()) {
                return None;
            }
            Some(Offer {
                at: it.at.into(),
                reach: REACH,
                line: kept(format!("Take {}", whose(&it.thing, kind))),
                id,
            })
        };
        let way = |it: &Lying| Vec3::from(it.at) - now.view.eye;
        let straight = |it: &Lying| way(it).normalize_or_zero().dot(now.view.forward);
        // Whoever wants to buy does not steal because he has not looked where.
        let on_a_board = |it: &Lying| now.parish.is_set_out(it) && straight(it) <= STRAIGHT;
        let mut near: Vec<_> = (now.parish.lying.iter().enumerate())
            .filter(|(_, it)| (way(it) + EYE * Vec3::Z).length() < 2. * REACH)
            .filter(|(_, it)| !on_a_board(it))
            .collect();
        // Of things that lie close together he means the one he looks at, and
        // with food in his hand he wants to eat unless he looks at something.
        let meant = (near.iter().copied())
            .filter(|(_, it)| way(it).truncate().length() < REACH && straight(it) > STRAIGHT)
            .max_by(|a, b| straight(a.1).total_cmp(&straight(b.1)));
        let held = now.parish.man.held.as_ref();
        let eats = (held.and_then(|it| now.kinds.of(it))).is_some_and(|kind| kind.meal.is_some());
        if eats || meant.is_some() {
            near = meant.into_iter().collect();
        }
        near.into_iter().filter_map(line).collect()
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        let free = self.walk.is_some() && !self.kept && now.at_peace();
        let empty = now.parish.man.held.is_none() && !now.parish.is_held();
        if free && empty {
            let it = &now.parish.lying[id];
            let how = self.seen.iter().find(|seen| seen.id == number(it));
            self.job = how.and_then(|how| Job::of(it, how, now));
        }
        if self.job.is_none() {
            // Whoever sees it says something.
            now.parish.take(id);
            girds(now);
        }
        Ok(())
    }

    /// Whoever wants to walk somewhere else does.
    fn press(&mut self, key: K, _now: &mut Now) -> Result<bool> {
        if matches!(key, K::KeyW | K::KeyA | K::KeyS | K::KeyD) {
            self.job.take_if(|it| !it.is_there());
        }
        Ok(false)
    }

    fn keeps_him(&self) -> bool {
        self.job.as_ref().is_some_and(Job::is_there)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        (self.held, self.missed, self.aside) = (None, 0., Vec3::ZERO);
        self.sets_out(now);
        if let (Some(walk), Some(frame)) = (self.walk.clone(), frames.first_mut()) {
            self.goes(now, frame);
            if let Some(job) = &self.job {
                let waist = Vec3::Z * (0.965 + 0.69 * walk.stature);
                let stood = frame.joint(joint::WAIST).point(waist);
                (self.held, self.missed) = job.shows(&walk, frame);
                self.aside = frame.joint(joint::WAIST).point(waist) - stood;
            }
        }
        let far = |it: &Lying| now.lens.eye.distance(it.at.into());
        let bared = doom::bared(now.parish, now.floor);
        let mut all: Vec<_> = (now.parish.lying.iter().chain(&bared))
            .map(|it| (far(it), it))
            .filter(|(far, _)| *far < SIGHT)
            .collect();
        all.sort_by(|a, b| a.0.total_cmp(&b.0));
        let before = std::mem::take(&mut self.seen);
        for (_, it) in all {
            let kind = now.kinds.of(&it.thing);
            // A torch is still seen by its own light, and wood.rs shows its own.
            let own = |kind: &&Kind| kind.is_torch() || kind.sort == Sort::Wood;
            let Some(kind) = kind.filter(|kind| !own(kind)) else {
                continue;
            };
            let Some(model) = model(now.objects, kind) else {
                continue;
            };
            let id = number(it);
            let upright = upright(kind);
            // It does not move, so the ground below it is felt once.
            let known = before.iter().find(|seen| seen.id == id);
            let spot = known.map_or_else(
                || {
                    let half = now.objects.covers(model, upright).unwrap_or_default();
                    rests(now.floor, it.at.into(), it.turn, half)
                },
                |seen| seen.spot,
            );
            self.seen.push(Seen {
                model,
                id,
                spot,
                upright,
                worn: it.thing.worn,
            });
        }
        Ok(())
    }

    fn show(&self, _parish: &Parish, objects: &mut Objects, _pose: &mut Pose) {
        if let Some((job, held)) = self.job.as_ref().zip(self.held) {
            job.put(held, objects);
        }
        // The nearest come first, and nobody misses the others.
        let mut left = std::collections::BTreeMap::new();
        for it in &self.seen {
            let left = (left.entry(it.model)).or_insert_with(|| objects.count(it.model));
            if *left > 0 {
                *left -= 1;
                let holder = ("lying", it.id);
                objects.lay(it.model, holder, it.spot, it.upright);
                eat::left_over(objects, it.model, holder, it.worn);
            }
        }
    }
}

/// How something of this size rests there. What lies on a table lies level.
fn rests(floor: &Footing, at: Vec3, turn: f32, half: Vec2) -> Spot {
    let eye = at + EYE * Vec3::Z;
    let on_the_ground =
        floor.clear(at.truncate()) && (floor.step(eye, Vec3::ZERO).z - eye.z).abs() < 0.05;
    let (z, up) = if on_the_ground {
        let height = |p: Vec2| floor.ground_height(at.truncate() + p);
        bed(height, turn, half.max(Vec2::splat(FEELS)))
    } else {
        (at.z, Vec3::Z)
    };
    let at = at.with_z(z - DEEP);
    Spot { at, turn, up }
}

/// How something stiff rests on uneven ground: with the slope that the ground
/// has below all of it, and on the highest place there. Returns the height of
/// its middle and the way that its upper side looks.
fn bed(height: impl Fn(Vec2) -> f32, turn: f32, half: Vec2) -> (f32, Vec3) {
    const PLACES: i32 = 3;
    let wide = Vec2::from_angle(turn);
    let sides = [wide * half.x, wide.perp() * half.y];
    let all = (-PLACES..=PLACES).flat_map(|x| (-PLACES..=PLACES).map(move |y| [x, y]));
    let all: Vec<_> = all
        .map(|n| {
            let [u, v] = n.map(|n| n as f32 / PLACES as f32);
            (u, v, height(u * sides[0] + v * sides[1]))
        })
        .collect();
    // The plane that is nearest to all of them.
    let sum = |of: fn(&(f32, f32, f32)) -> f32| all.iter().map(of).sum::<f32>();
    let middle = sum(|it| it.2) / all.len() as f32;
    let spread = sum(|it| it.0 * it.0);
    let rises = [sum(|it| it.0 * it.2), sum(|it| it.1 * it.2)].map(|it| it / spread);
    let above = |(u, v, z): &(f32, f32, f32)| z - middle - u * rises[0] - v * rises[1];
    let lift = all.iter().map(above).fold(0., f32::max).min(LIFTED);
    let grade = wide * rises[0] / half.x + wide.perp() * rises[1] / half.y;
    (middle + lift, (-grade).extend(1.).normalize())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        footing::Obstacle,
        people::stroke::search::{bends, turns},
        viewer::living::folk::tests::Stage,
    };

    /// He has a table before him that is as high as this, or nothing. The thing
    /// lies so far in from its edge.
    fn stage(
        scene: &scene::Scene,
        (high, deep): (Option<f32>, f32),
        kind: &str,
        turn: f32,
    ) -> Stage {
        let mut it = Stage::with("alan", Vec2::new(10., 0.));
        it.living.objects = Objects::new(scene);
        if high.is_some() {
            it.floor.put(Obstacle {
                centre: Vec2::new(11.1, 0.),
                along: Vec2::X,
                half: Vec2::new(0.4, 0.8),
            });
        }
        it.living.systems.lying.settle(Some(it.bout.duel.walk(0)));
        it.living.parish.lying.clear();
        let at = [10.7 + deep, 0.1, high.unwrap_or(0.)];
        it.living.parish.lay(Thing::new(kind), at, turn);
        it.view = chase::control(it.view.eye, (Vec3::from(at) - it.view.eye).normalize());
        it.draw(0.);
        it
    }

    fn with_models(keep: impl Fn(&str) -> bool) -> scene::Scene {
        let mut models = scene::objects::list().unwrap();
        models.retain(|m| keep(&m.name));
        let room = "fixtures/room/room.json".as_ref();
        let scene = scene::Scene::load_for_view(room, None, None, &[], &[], &models).unwrap();
        assert!(!scene.objects.is_empty());
        scene
    }

    fn pickup(kind: &str, high: Option<f32>, limits: [[f32; 2]; 2]) {
        let scene = with_models(|name| name == kind);
        let mut it = stage(&scene, (high, 0.2), kind, 0.2);
        it.living.parish.man.sword = None;
        it.draw(1. / 30.);
        assert!(it.press(K::KeyX));
        assert!(it.living.systems.lying.job.is_some());
        let mut feet = soles::Soles::new(&it, 0);
        feet.until(&mut it, |s| s.living.systems.lying.job.is_none());
        assert!(!it.living.parish.lying.iter().any(|x| x.thing.kind == kind));
        feet.check(&mut it, kind, limits);
    }

    #[test]
    fn soles_taking_a_loaf() {
        pickup("loaf", None, [[1.6, 0.8], [2.6, 0.4]]);
    }

    #[test]
    fn soles_taking_a_sword() {
        pickup("forfeit", None, [[8.4, 58.], [5.4, 3.]]);
    }

    #[test]
    fn soles_taking_a_whetstone() {
        pickup("whetstone", None, [[8.7, 57.], [5.5, 3.]]);
    }

    #[test]
    fn soles_taking_a_cup_from_a_table() {
        pickup("ale-cup", Some(0.78), [[3.0, 2.], [4.2, 0.4]]);
    }

    #[test]
    fn his_hand_goes_to_what_he_takes_and_it_never_hurts() {
        let scene = with_models(|_| true);
        let all = [
            ("loaf", "loaf"),
            ("cheese", "cheese"),
            ("ale-cup", "ale-cup"),
            ("whetstone", "whetstone"),
            ("hatchet", "hatchet"),
            ("linen-shirt", "folded-linen"),
            ("forfeit", "forfeit"),
        ];
        let scene = &scene;
        std::thread::scope(|threads| {
            for (kind, model) in all {
                threads.spawn(move || takes_it(scene, kind, model));
            }
        });
    }

    /// He takes it from everywhere where it may lie.
    fn takes_it(scene: &scene::Scene, kind: &str, model: &str) {
        for (high, deep, turn, hz) in [
            (None, 0.2, 0.2, 30.),
            (None, 0.2, 1.9, 60.),
            (Some(0.45), 0.2, -0.4, 60.),
            (Some(0.78), 0.2, 0.1, 60.),
            (Some(0.78), 0.2, 2.8, 144.),
            (Some(0.80), 0.4, 0.4, 60.),
            (Some(0.80), 0.48, -0.3, 60.),
            (Some(1.05), 0.2, 0.5, 30.),
        ] {
            let name = format!("{kind} at {high:?}, {deep} in, turned by {turn} at {hz} Hz");
            let mut it = stage(scene, (high, deep), kind, turn);
            (it.living.parish.man.sword, it.living.parish.man.held) = (None, None);
            it.draw(1. / hz);
            assert!(it.press(K::KeyX), "{name}: {}", it.living.hint());
            assert!(it.living.systems.lying.job.is_some(), "{name}: at once");
            let (mut missed, mut worst, mut fast, mut stood) = (0f32, [0f32; 6], 0f32, 0.);
            let (mut last, mut when) = (None, [0f32; 7]);
            let mut pose = scene.pose(crate::motion::Time::default()).unwrap();
            for _ in 0..(12. * hz) as usize {
                it.draw(1. / hz);
                let things = &it.living.systems.lying;
                let Some(job) = &things.job else {
                    break;
                };
                let time = job.time();
                if things.keeps_him() {
                    stood += 1. / hz;
                }
                if things.keeps_him() {
                    // All the way there and back, not only where he holds it.
                    let walk = it.bout.duel.walk(0);
                    let now = bends(&walk, &it.frames[0], 0).map(f32::abs);
                    let [out, across] = turns(&walk, &it.frames[0], 0);
                    let now = [now[0], now[1], now[2], out, -out, across];
                    if std::env::var("TRACE").is_ok_and(|it| name.contains(&it)) {
                        println!("{name} {time:.2}: {now:4.0?}");
                    }
                    for k in 0..6 {
                        if now[k] > worst[k] {
                            (worst[k], when[k]) = (now[k], time);
                        }
                    }
                }
                if job.hand_is_there() {
                    missed = missed.max(things.missed);
                }
                let objects = &mut it.living.objects;
                for (_, system) in it.living.systems.all() {
                    system.show(&it.living.parish, objects, &mut pose);
                }
                let at = objects.anywhere(model);
                if let (Some(a), Some(b)) = (last, at) {
                    let speed = Vec3::distance(a, b) * hz;
                    if speed > fast {
                        (fast, when[6]) = (speed, time);
                    }
                }
                last = at;
                objects.show(&mut pose);
            }
            println!(
                "{name:>50}: {stood:.1} s, {:3.0} mm, {worst:3.0?}, {fast:.1} m/s, at {when:.2?}",
                1e3 * missed
            );
            assert!(it.living.systems.lying.job.is_none(), "{name}");
            // Food is still in his hand, and nothing else is.
            let man = &it.living.parish.man;
            let (held, side) = (man.held.as_ref(), man.sword.as_ref());
            let eats = held.is_some_and(|it| it.kind == kind);
            let meal = it.living.kinds.of(&Thing::new(kind)).unwrap().meal;
            assert_eq!((eats, held.is_none()), (meal.is_some(), meal.is_none()));
            let packed = man.pack.iter().any(|it| it.kind == kind);
            assert!(eats || packed || side.is_some_and(|it| it.kind == kind));
            assert!(missed < 0.01 && fast < 5., "{name}");
            let most = [40., 78., 136., 30., 80., 20.];
            assert!(worst.iter().zip(most).all(|(a, b)| *a < b), "{name}");
        }
    }

    fn level() -> Footing {
        Footing::level([Vec2::splat(-4.), Vec2::splat(4.)], Vec2::ZERO).unwrap()
    }

    #[test]
    fn he_puts_things_down_before_his_feet_and_beside_each_other() {
        let floor = level();
        let eye = floor.step(Vec3::ZERO, Vec3::ZERO);
        // Folded cloths, a loaf and swords, as they come.
        let sizes = [
            [0.14, 0.18],
            [0.13, 0.13],
            [0.07, 0.45],
            [0.14, 0.18],
            [0.12, 0.16],
        ];
        let mut lying: Vec<Cover> = vec![];
        for (i, half) in sizes.into_iter().cycle().take(14).enumerate() {
            let half = Vec2::from(half);
            let (at, turn) = spot(&lying, half, &floor, eye, 0.3);
            let way = (at - eye).truncate();
            if i == 0 {
                assert!(way.normalize().dot(Vec2::from_angle(0.3)) > 0.999, "{way}");
            }
            assert!((at.z - eye.z + EYE).abs() < 0.05, "{at}");
            // It lies across his way, not on his feet and not on the others.
            let it = Cover::new(at.truncate(), turn, half);
            assert!(way.normalize().dot(Vec2::from_angle(turn)) > 0.999);
            assert!((0.4..1.3).contains(&way.length()), "{i} {way}");
            assert!(it.from(Cover::new(eye.truncate(), 0., Vec2::splat(FEET))) >= APART);
            for other in &lying {
                assert!(i > 9 || it.from(*other) >= APART, "{i} {}", it.from(*other));
            }
            lying.push(it);
        }
    }

    #[test]
    fn nothing_goes_through_a_wall_or_is_out_of_reach() {
        let floor = level().with_solids(&[[1., -4., 1.2, 4.]]);
        let half = Vec2::new(0.07, 0.45);
        // His face to the wall it lies beside him, along the wall.
        let close = floor.step(floor.step(Vec3::ZERO, Vec3::ZERO), 3. * Vec3::X);
        assert!((0.7..0.8).contains(&close.x), "{close}");
        let (at, turn) = spot(&[], half, &floor, close, 0.);
        let [a, b] = Cover::new(at.truncate(), turn, half).ends;
        assert!(
            a.x.max(b.x) < 1. && at.distance(close) > BEFORE,
            "{at} {turn}"
        );
        // Where nobody can stand it lies at his feet.
        let lost = 500. * Vec3::X;
        assert_eq!(
            spot(&[], half, &floor, lost, 0.4),
            (lost - EYE * Vec3::Z, 0.4)
        );
    }

    fn around(floor: &mut Footing, view: scene::Camera) -> Around<'_> {
        Around {
            floor,
            bout: None,
            errand: None,
            gate: None,
            view,
            lens: view,
            weather: Default::default(),
        }
    }

    #[test]
    fn a_sword_from_the_ground_goes_to_his_side_if_none_is_there() {
        for has in [None, Some("castile")] {
            let mut living = Living::new(vec!["william".into()], &[], None).unwrap();
            living.parish.lying.clear();
            living.parish.man.sword = has.map(Thing::new);
            living.parish.lay(Thing::new("forfeit"), [0.6, 0., 0.], 0.);
            let mut floor = level();
            let view = scene::Camera::new(EYE * Vec3::Z, 0.6 * Vec3::X, 60.).unwrap();
            living
                .advance(0.1, around(&mut floor, view), &mut vec![])
                .unwrap();
            assert_eq!(living.hint(), "X   Take the forfeited sword");
            assert!(living.press(K::KeyX, around(&mut floor, view)));
            let man = &living.parish.man;
            let [side, hand] = [&man.sword, &man.held].map(|it| Some(it.as_ref()?.kind.as_str()));
            let there = Some("forfeit");
            assert_eq!(
                (side, hand),
                has.map_or((there, None), |has| (Some(has), there))
            );
        }
    }

    #[test]
    fn he_takes_what_he_looks_at_also_behind_something_nearer() {
        let mut living = Living::new(vec!["william".into()], &[], None).unwrap();
        living.parish.lying.clear();
        let [loaf, cup] = [Vec3::new(1., 0., 0.8), Vec3::new(0.7, 0.1, 0.8)];
        living.parish.lay(Thing::new("loaf"), loaf.into(), 0.);
        living.parish.lay(Thing::new("ale-cup"), cup.into(), 0.);
        let mut floor = level();
        let mut hint = |living: &mut Living, at: Vec3, takes: bool| {
            let view = scene::Camera::new(EYE * Vec3::Z, at, 60.).unwrap();
            assert!(!takes || living.press(K::KeyX, around(&mut floor, view)));
            living
                .advance(0.1, around(&mut floor, view), &mut vec![])
                .unwrap();
            living.hint()
        };
        let bite = "X   Take a bite of the loaf of whole wheat";
        assert_eq!(hint(&mut living, cup, false), "X   Take the cup of ale");
        let line = hint(&mut living, loaf, false);
        assert_eq!(line, "X   Take the loaf of whole wheat");
        assert_eq!(hint(&mut living, loaf, true), bite);
        assert_eq!(hint(&mut living, loaf, true), bite);
        assert_eq!(hint(&mut living, cup, false), "X   Take the cup of ale");
        assert_eq!(
            hint(&mut living, cup, true),
            "X   Drink from the cup of ale"
        );
    }

    #[test]
    fn things_lie_as_the_ground_does_and_level_on_a_table() {
        let floor = level().rising(Vec2::new(0.1, 0.));
        let p = Vec2::new(1., 1.);
        let at = floor.step(p.extend(EYE), Vec3::ZERO) - EYE * Vec3::Z;
        let half = Vec2::new(0.1, 0.4);
        let on = rests(&floor, at, 0.4, half);
        assert!(
            on.up.abs_diff_eq(Vec3::new(-0.1, 0., 1.).normalize(), 0.01),
            "{on:?}"
        );
        assert!((on.at.z - at.z + DEEP).abs() < 0.005, "{on:?} {at}");
        let table = at + 0.8 * Vec3::Z;
        let on = rests(&floor, table, 0.4, half);
        assert_eq!((on.at, on.up), (table - DEEP * Vec3::Z, Vec3::Z));
    }

    #[test]
    fn nothing_goes_into_uneven_ground_and_nothing_hangs_in_the_air() {
        let half = Vec2::new(0.15, 0.2);
        // Ruts, a bank, and a stone as high as his knee.
        let ruts = |p: Vec2| 0.01 * (17. * p.x).sin() + 0.007 * (23. * p.y + 1.).cos();
        let bank = |p: Vec2| 0.3 * p.x - 0.1 * p.y + ruts(p);
        for turn in [0., 0.7, 2., 4.5] {
            for ground in [&ruts as &dyn Fn(Vec2) -> f32, &bank] {
                let (z, up) = bed(ground, turn, half);
                let gaps = (0..400).map(|i| {
                    let [u, v] = [i % 20, i / 20].map(|n| n as f32 / 9.5 - 1.);
                    let p = Vec2::from_angle(turn).rotate(Vec2::new(u, v) * half);
                    z - p.dot(up.truncate()) / up.z - ground(p)
                });
                let gaps: Vec<_> = gaps.collect();
                let least = gaps.iter().copied().fold(f32::MAX, f32::min);
                let mean = gaps.iter().sum::<f32>() / 400.;
                assert!(least.abs() < 0.003, "{turn}: {least}");
                assert!((0.003..0.02).contains(&mean), "{turn}: {mean}");
            }
        }
        let stone = |p: Vec2| if p.length() < 0.05 { 0.5 } else { 0. };
        assert!(bed(stone, 0., half).0 < 0.05);
    }

    #[test]
    fn two_lines_are_as_far_apart_as_their_nearest_points() {
        let line = |a: [f32; 2], b: [f32; 2]| Cover {
            ends: [a.into(), b.into()],
            near: 0.1,
        };
        let one = line([0., 0.], [2., 0.]);
        for (other, far) in [
            (line([1., -1.], [1., 1.]), -0.2),
            (line([1., 0.5], [1., 1.]), 0.3),
            (line([3., 0.], [4., 0.]), 0.8),
            (line([5., 4.], [5., 4.]), 4.8),
        ] {
            assert!((one.from(other) - far).abs() < 1e-5);
            assert!((other.from(one) - far).abs() < 1e-5);
        }
    }
}
