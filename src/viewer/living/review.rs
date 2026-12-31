//! Somebody who plays from a list, with the same keys and the same mouse as
//! the player, while pictures are kept. `--smoke-village FOLDER` starts it
//! and `ENGLANDRPG_LIVE` holds the list. `ENGLANDRPG_FILM` names a file or a
//! pipe for what is filmed.
use super::*;
use crate::{
    parish::{Course, Did, Errand, Lock, Place, Slot, Stand},
    people::FACE,
    viewer::{input::Act, understudy::Understudy},
};
use glam::{EulerRot, Mat4, Quat, Vec2};
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, VecDeque},
    io::Write,
    path::Path,
};
mod figure;
mod flight;
mod times;
mod trace;
pub(in crate::viewer) use figure::Figures;
pub(super) use trace::Trace;

/// How near he comes to a place, in metres.
const NEAR: f32 = 0.08;
/// So many metres before him he looks on a road.
const SEES: f32 = 6.;
/// Seconds after which somebody who does not come on along a road is stuck.
const STUCK: f32 = 10.;

#[derive(Clone, Debug, serde::Deserialize)]
#[serde(rename_all = "kebab-case", deny_unknown_fields)]
enum Step {
    /// The clock goes on to this hour.
    Hour(f64),
    /// The weather from here on, by its name in weather.rs.
    Weather(crate::weather::Weather),
    /// Changes something in the state, named as in parish.json. Null takes it
    /// out.
    State(Value),
    /// Somebody takes off what he wears in this place, or puts on what he
    /// has for it.
    TakeOff(String, Slot),
    PutOn(String, Slot),
    /// One of the first two men is hurt without a blow, as in
    /// combat/flesh/review.rs. The next picture shows it.
    Wound(crate::combat::Event),
    /// This one is struck down by whoever he faces, or dead if it is true. A
    /// list cannot aim well enough for that.
    Fell(String, bool),
    /// A horse holds this pose from here on, by degrees about X, then Y, then Z
    /// for each joint that it names. Null lets him go on by himself.
    Beast(usize, Option<BTreeMap<String, [f32; 3]>>),
    /// A horse wears these things from here on, as his file names them.
    Tack(usize, Vec<String>),
    /// Shows a small thing from here on: its name, the place, and degrees
    /// about X, then Y, then Z.
    Put(String, [f32; 3], [f32; 3]),
    /// He is there at once, and looks to the second point.
    Stand([f32; 2], [f32; 2]),
    /// The same for somebody else, by his name in the story. He stays there
    /// until he is needed elsewhere.
    Bring(String, [f32; 2], [f32; 2]),
    Walk([f32; 2]),
    Run([f32; 2]),
    /// He goes along a road to its end, through the locks too.
    Road(Road),
    /// He turns to a point: east, north, up.
    Look([f32; 3]),
    /// He turns to somebody, by his name in the story.
    Face(String),
    /// One key, by its letter.
    Press(char),
    /// Whether the leaves of the yard gate are shut, the south one first.
    Gate([bool; 2]),
    /// The mouse clicks what is on the open page under this name, with the
    /// left or the right button.
    Click(String),
    RightClick(String),
    /// It rests there, or leaves the window.
    Point(Option<String>),
    /// The wheel turns by so many steps, up if there are more than none.
    Wheel(f32),
    /// The mouse is pressed at the first place, moves and is let go at the
    /// second, both as shares of the picture from its left and its top.
    Drag([f32; 2], [f32; 2]),
    /// Keys that stay down for so many seconds.
    Hold(String, f32),
    /// The mouse goes so far, right and up in counts, in so many seconds
    /// with its left button down. Then he lets go.
    Strike([f32; 2], f32),
    /// Whether the compass is seen from here on.
    Compass(bool),
    /// Several of these at once, as in a fight.
    Play(Hands),
    /// Seconds in which he does nothing.
    Wait(f32),
    /// The display of fireworks is at this second from here on.
    Fireworks(f32),
    /// Every picture of so many seconds from here on is filmed: its bare
    /// pixels go where `ENGLANDRPG_FILM` says.
    Film(f32),
    /// He does nothing until these words can be read on the screen.
    Until(String),
    /// He does nothing until the place behind the lock that he is near to can
    /// be shown.
    Fetched,
    /// Time goes by until the cart on which he sits has done so many metres of
    /// its way, in this place.
    Rides(f32),
    /// He does nothing until his journey has taken him to this place.
    Arrives(Place),
    /// Another lens for the pictures that follow, or his own again.
    Lens(Option<Lens>),
    /// How soft the lens of a talk leaves what is not to be looked at.
    Soft(speech::Soft),
    /// The lens goes from where it is to this one in so many seconds, while
    /// the next steps are played. Then it stays there.
    Glide(Lens, f32),
    /// The lens goes through all of these without a halt, while the next steps
    /// are played: its second, where it is, where it looks, and its angle.
    Drift(Vec<[f32; 8]>),
    Picture(String),
    /// Pictures of what he does next: their names, and the seconds from now.
    Pictures(Vec<(String, f32)>),
    /// What the pictures of the next so many seconds cost, for times.json.
    Time(String, f32),
    /// He is taken along a road, however fast, for flight.json.
    Fly(flight::Fly),
}

/// A road, and the keys that stay down.
#[derive(Clone, Debug, serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Road {
    line: Course,
    /// The place in whose measures the line is, the way to York if none is named.
    #[serde(default = "way")]
    of: Place,
    keys: String,
}

fn way() -> Place {
    Place::Way
}

/// What both hands do for so many seconds.
#[derive(Clone, Debug, serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Hands {
    seconds: f32,
    /// Keys that stay down.
    #[serde(default)]
    keys: String,
    /// The right button stays down.
    #[serde(default)]
    guard: bool,
    /// He keeps the view on somebody, by his name in the story.
    #[serde(default)]
    eyes: Option<String>,
    /// When he presses the left button, for how long, and how far the mouse
    /// goes meanwhile, right and up in counts.
    #[serde(default)]
    strokes: Vec<(f32, f32, [f32; 2])>,
}

impl Hands {
    /// What the mouse buttons do now that so many seconds have passed.
    fn buttons(&self, seconds: f32, dt: f32, over: bool) -> Vec<Act> {
        let passed = |t: f32| t <= seconds && (t > seconds - dt || seconds == 0.);
        let mut acts = vec![];
        if self.guard && seconds == 0. {
            acts.push(Act::Guard(true));
        }
        for &(at, long, way) in &self.strokes {
            let end = at + long;
            if passed(at) {
                acts.push(Act::Strike(true));
            }
            if at < seconds && seconds - dt < end {
                let (motion, turn) = (Vec2::from(way) * dt / long, Vec2::ZERO);
                acts.push(Act::Point { motion, turn });
            }
            if passed(end) || over && at <= seconds && end > seconds {
                acts.push(Act::Strike(false));
            }
        }
        if self.guard && over {
            acts.push(Act::Guard(false));
        }
        acts
    }

    fn strikes(&self, seconds: f32) -> bool {
        let mut all = self.strokes.iter();
        all.any(|(at, long, _)| (*at..at + long).contains(&seconds))
    }
}

/// Where the pictures are taken from.
#[derive(Clone, Copy, Debug, PartialEq, serde::Deserialize)]
#[serde(untagged, deny_unknown_fields)]
pub(in crate::viewer) enum Lens {
    /// Beside a man, as he faces: to his left, behind him and up, in metres.
    /// It looks at him this far above his feet, or so far to his left and
    /// behind him, at what he holds.
    Beside {
        man: usize,
        from: [f32; 3],
        at: f32,
        #[serde(default)]
        to: [f32; 2],
        fov: f32,
        /// It goes with his head, wherever he looks.
        #[serde(default)]
        face: bool,
    },
    /// At a place in the village.
    Place {
        eye: [f32; 3],
        to: [f32; 3],
        fov: f32,
    },
}

impl Lens {
    pub fn camera(self, frames: &[Frame]) -> Option<scene::Camera> {
        match self {
            Self::Beside {
                man,
                from,
                at,
                to,
                fov,
                face,
            } => {
                let frame = frames.get(man)?;
                let to = Vec2::from(to).extend(at);
                if face {
                    let head = frame.joint(FACE[0]);
                    let [eye, to] = [from.into(), to].map(|it| head.point(it));
                    return scene::Camera::new(eye, to, fov).ok();
                }
                let turn = frame.facing.unwrap_or(glam::Quat::IDENTITY);
                // Water carries him no deeper than so.
                let deep = frame.bath.map_or(0., |over| (over - 1.45).max(0.));
                let place = |v: Vec3| frame.root + deep * Vec3::Z + turn * v;
                scene::Camera::new(place(from.into()), place(to), fov).ok()
            }
            Self::Place { eye, to, fov } => scene::Camera::new(eye.into(), to.into(), fov).ok(),
        }
    }

    /// Where the head of the man before it is, for a comparison of his face.
    pub fn sitter(self, frames: &[Frame]) -> Option<Rigid> {
        match self {
            Self::Beside { man, .. } => Some(frames.get(man)?.joint(FACE[0])),
            Self::Place { .. } => None,
        }
    }

    /// The lens so far on its way to another one of its kind, from 0 to 1.
    fn toward(self, end: Self, way: f32) -> Option<Self> {
        use Lens::{Beside, Place};
        Some(match (self, end) {
            (Beside { man, .. }, Beside { man: other, .. }) if man != other => return None,
            (
                Beside {
                    man,
                    from,
                    at,
                    to,
                    fov,
                    face,
                },
                Beside {
                    from: b,
                    at: high,
                    to: aside,
                    fov: wide,
                    ..
                },
            ) => {
                let [at, fov] = between([at, fov], [high, wide], way);
                let (from, to) = (between(from, b, way), between(to, aside, way));
                Beside {
                    man,
                    from,
                    at,
                    to,
                    fov,
                    face,
                }
            }
            (
                Place { eye, to, fov },
                Place {
                    eye: b,
                    to: aim,
                    fov: wide,
                },
            ) => {
                let [fov] = between([fov], [wide], way);
                let (eye, to) = (between(eye, b, way), between(to, aim, way));
                Place { eye, to, fov }
            }
            _ => return None,
        })
    }
}

fn between<const N: usize>(a: [f32; N], b: [f32; N], way: f32) -> [f32; N] {
    std::array::from_fn(|i| a[i] + (b[i] - a[i]) * way)
}

/// A smooth way through all of the places. It neither sets off nor halts, so
/// that a film can begin and end in the middle of it.
fn drifts(all: &[[f32; 8]], seconds: f32) -> Lens {
    let last = all.len() - 2;
    let k = (all[1..=last].iter())
        .take_while(|it| it[0] <= seconds)
        .count();
    let (a, b) = (all[k], all[k + 1]);
    let long = (b[0] - a[0]).max(1e-3);
    let t = ((seconds - a[0]) / long).clamp(0., 1.);
    // How fast each number changes at a place, from its neighbours.
    let speed = |k: usize, n: usize| {
        let (from, to) = (all[k.saturating_sub(1)], all[(k + 1).min(last + 1)]);
        (to[n] - from[n]) / (to[0] - from[0]).max(1e-3)
    };
    let at: [f32; 8] = std::array::from_fn(|n| {
        let (p, q) = (speed(k, n) * long, speed(k + 1, n) * long);
        let (t2, t3) = (t * t, t * t * t);
        a[n] * (2. * t3 - 3. * t2 + 1.)
            + p * (t3 - 2. * t2 + t)
            + b[n] * (3. * t2 - 2. * t3)
            + q * (t3 - t2)
    });
    Lens::Place {
        eye: [at[1], at[2], at[3]],
        to: [at[4], at[5], at[6]],
        fov: at[7],
    }
}

/// A lens that is under way from one to another.
struct Glide {
    ends: [Lens; 2],
    length: f32,
    /// The picture in which it set off.
    begun: u32,
}

impl Glide {
    /// It sets off and arrives slowly.
    fn after(&self, seconds: f32) -> Option<Lens> {
        let way = (seconds / self.length).clamp(0., 1.);
        let [from, to] = self.ends;
        from.toward(to, way * way * (3. - 2. * way))
    }
}

#[derive(Debug, serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Play {
    /// Pictures a second.
    #[serde(default = "thirty")]
    hz: u32,
    /// Keeps what he would hear, too, and in which picture each one was taken
    /// that is kept.
    #[serde(default)]
    sound: bool,
    /// Keeps how so many of the people move, from the player on.
    #[serde(default)]
    trace: usize,
    /// And their whole bodies in one of so many pictures, as long as others
    /// are about to be kept.
    #[serde(default)]
    bodies: u32,
    steps: VecDeque<Step>,
}

fn thirty() -> u32 {
    30
}

fn key(letter: char) -> Result<K> {
    Ok(match letter {
        'W' => K::KeyW,
        'A' => K::KeyA,
        'S' => K::KeyS,
        'D' => K::KeyD,
        'E' => K::KeyE,
        'I' => K::KeyI,
        'L' => K::KeyL,
        'M' => K::KeyM,
        'N' => K::KeyN,
        'Q' => K::KeyQ,
        'R' => K::KeyR,
        'T' => K::KeyT,
        'X' => K::KeyX,
        'Z' => K::KeyZ,
        '^' => K::ShiftLeft,
        '⎋' => K::Escape,
        '↑' => K::ArrowUp,
        '↓' => K::ArrowDown,
        '←' => K::ArrowLeft,
        '→' => K::ArrowRight,
        '1' => K::Digit1,
        '2' => K::Digit2,
        '3' => K::Digit3,
        '4' => K::Digit4,
        '5' => K::Digit5,
        _ => bail!("no key {letter:?} in a review"),
    })
}

/// Every field that the change names, and nothing else.
fn change(state: &mut Value, by: &Value) {
    let (Value::Object(state), Value::Object(by)) = (&mut *state, by) else {
        *state = by.clone();
        return;
    };
    for (name, value) in by {
        if value.is_null() {
            state.remove(name);
        } else {
            change(state.entry(name).or_insert(Value::Null), value);
        }
    }
}

impl Living {
    /// He sits beside a carrier who has gone on so far at once.
    fn rides_on(&mut self, gone: f32) -> Result<()> {
        let there = self.parish.rides_to(gone, false);
        let (then, _) = there.context("he rides with nobody, or is farther already")?;
        ensure!(
            then.place == self.parish.place,
            "that is in {}",
            then.place.name()
        );
        self.parish = then;
        self.systems.horses.forget();
        Ok(())
    }

    fn change(&mut self, by: &Value) -> Result<()> {
        let mut state = serde_json::to_value(&self.parish)?;
        change(&mut state, by);
        let mut parish: Parish = serde_json::from_value(state)?;
        parish.man.put_girdle_on(&self.kinds);
        parish.check(&self.kinds)?;
        self.parish = parish;
        Ok(())
    }

    fn dress(&mut self, who: &str, slot: Slot, on: bool) -> Result<()> {
        let kinds = &self.kinds;
        let done = match self.cast.iter().position(|name| name == who) {
            // The player keeps in his pack what he does not wear.
            Some(0) if on => {
                let man = &mut self.parish.man;
                let fits = |t| kinds.of(t).is_some_and(|k| k.slot == Some(slot));
                (man.pack.iter().rposition(fits)).is_some_and(|at| man.use_from_pack(at, kinds))
            }
            Some(0) => self.parish.man.take_off(slot),
            Some(_) => {
                let off = self.parish.taken_off.entry(who.into()).or_default();
                if on {
                    off.remove(&slot)
                } else {
                    slot != Slot::Braies && off.insert(slot)
                }
            }
            None => false,
        };
        let what = if on { "put on" } else { "take off" };
        ensure!(done, "{who} has no {slot:?} to {what}");
        Ok(())
    }
}

impl Live {
    /// Beside a portrait stand the lens and the head as they are in it, so
    /// that a place on the picture can be found on the head.
    fn save_sitter(&self, dir: &Path, name: &str) -> Result<()> {
        let Some(living) = &self.living else {
            return Ok(());
        };
        let Some((lens, head)) = living.stood.zip(living.sitter) else {
            return Ok(());
        };
        let own = json!({
            "eye": lens.eye.to_array(), "forward": lens.forward.to_array(), "fov": lens.fov,
            "head": { "rotation": head.rotation.to_array(), "offset": head.offset.to_array() },
        });
        Ok(std::fs::write(
            dir.join(format!("{name}.json")),
            own.to_string(),
        )?)
    }

    /// What the open page has under this name.
    fn named(&self, name: &str) -> Result<menu::Action> {
        let panel = self.pause_panel().context("no page is open")?;
        (panel.named(name)).with_context(|| format!("no {name:?} here"))
    }

    fn point_at(&mut self, name: &str) -> Result<()> {
        let action = self.named(name)?;
        let panel = self.pause_panel().context("no page is open")?;
        let at = self.in_window(panel.center(self.chain.output(), action));
        self.menu_pointer(Some(at));
        Ok(())
    }

    /// Seconds a step has lasted, in and whether it is over out.
    fn play(&mut self, step: &Step, seconds: f32, dt: f32, o: &Options) -> Result<bool> {
        let view = self.renderer.camera;
        let mut acts = vec![];
        let mut held = vec![];
        let done = match step {
            Step::Hour(hour) => {
                (self.living.as_mut().context("no living village")?).go_on_to(*hour);
                true
            }
            Step::Rides(gone) => {
                (self.living.as_mut().context("no living village")?).rides_on(*gone)?;
                true
            }
            Step::Weather(weather) => {
                self.playback.weather = *weather;
                true
            }
            Step::Fireworks(second) => {
                let (_, clock) = self.fireworks.as_mut().context("no display")?;
                *clock = *second;
                true
            }
            Step::State(by) => {
                (self.living.as_mut().context("no living village")?).change(by)?;
                true
            }
            Step::TakeOff(who, slot) | Step::PutOn(who, slot) => {
                let living = self.living.as_mut().context("no living village")?;
                living.dress(who, *slot, matches!(step, Step::PutOn(..)))?;
                true
            }
            Step::Wound(event) => {
                let duel = &mut self.bout.as_mut().context("no two men")?.duel;
                duel.steady();
                duel.injure(event);
                true
            }
            Step::Fell(who, dead) => {
                let living = self.living.as_ref().context("no living village")?;
                let man = living.cast.iter().position(|it| it == who);
                let man = man.context("nobody of that name")?;
                let duel = &mut self.bout.as_mut().context("no two men")?.duel;
                let by = if man == 0 { duel.second() } else { 0 };
                let did = if *dead { Did::Killed } else { Did::Felled };
                duel.fells(man, by, did);
                true
            }
            Step::Beast(who, bends) => {
                let living = self.living.as_mut().context("no living village")?;
                let bends = bends.clone().map(|it| it.into_iter().collect::<Vec<_>>());
                living.systems.horses.hold(*who, bends.as_deref())?;
                true
            }
            Step::Tack(who, things) => {
                let living = self.living.as_mut().context("no living village")?;
                let things: Vec<_> = things.iter().map(String::as_str).collect();
                living.systems.horses.wear(*who, &things)?;
                true
            }
            Step::Put(name, at, turn) => {
                let [x, y, z] = turn.map(f32::to_radians);
                let turn = Quat::from_euler(EulerRot::ZYX, z, y, x);
                let at = Mat4::from_rotation_translation(turn, (*at).into());
                let living = self.living.as_mut().context("no living village")?;
                living.review.push((name.clone(), at));
                true
            }
            Step::Stand(at, to) => {
                let floor = self.footing.as_ref().context("no ground")?;
                let (at, to) = (Vec2::from(*at), Vec2::from(*to));
                ensure!(floor.clear(at), "he cannot stand at {at}");
                let eye = floor.step(at.extend(0.), Vec3::ZERO);
                self.visit(chase::control(eye, (to - at).extend(0.)));
                true
            }
            Step::Bring(who, at, to) => {
                let living = self.living.as_mut().context("no living village")?;
                let [at, to] = [at, to].map(|p| Vec2::from(*p));
                let floor = self.footing.as_ref().context("no ground")?;
                // He stays there and has time to talk.
                let post = Stand {
                    faces: (to - at).into(),
                    looks: to.extend(floor.ground_height(to) + 1.5).into(),
                    busy: false,
                    touches: false,
                    sits: false,
                };
                let errand = Errand {
                    to: at.into(),
                    near: 0.,
                    pace: 1.25,
                    post: Some(post),
                };
                living.parish.errands.insert(who.clone(), errand);
                living.systems.folk.bring(who, [at, to - at]);
                self.renderer.cut();
                true
            }
            Step::Walk(to) | Step::Run(to) => {
                let way = Vec2::from(*to) - view.eye.truncate();
                let far = way.length();
                let level = way.normalize_or(view.forward.truncate());
                let off = Understudy::look(&view, level.extend(-0.2), dt, &mut acts);
                if far > NEAR && (off < 0.12 || off < 0.6 && far > 2.) {
                    held.push(K::KeyW);
                    if matches!(step, Step::Run(_)) && far > 1.2 {
                        held.push(K::ShiftLeft);
                    }
                }
                far <= NEAR
            }
            Step::Road(road) => {
                let here = self.living.as_ref().context("no living village")?;
                let by = Lock::through(here.parish.place, road.of);
                let by = by.context("no locks lead there")?.truncate();
                let at = view.eye.truncate() + by;
                let along = road.line.along(at)[0];
                let way = road.line.at(along + SEES) - at;
                Understudy::look(&view, way.normalize().extend(-0.2), dt, &mut acts);
                held = road.keys.chars().map(key).collect::<Result<_>>()?;
                along >= road.line.long() - 1.
            }
            Step::Look(at) => {
                let way = Vec3::from(*at) - view.eye;
                Understudy::look(&view, way, dt, &mut acts) < 0.02
            }
            Step::Face(who) => {
                let living = self.living.as_ref().context("no living village")?;
                let floor = self.footing.as_ref().context("no ground")?;
                let him = living.parish.folk.get(who);
                let at = Vec2::from(him.with_context(|| format!("where is {who}?"))?.at);
                let breast = at.extend(floor.ground_height(at) + 1.3);
                Understudy::look(&view, breast - view.eye, dt, &mut acts) < 0.02
            }
            Step::Compass(shown) => {
                let living = self.living.as_mut().context("no living village")?;
                living.shows_points = *shown;
                true
            }
            Step::Gate(shut) => {
                let floor = self.footing.as_mut().context("no ground")?;
                let gate = self.gate.as_mut().context("no gate")?;
                gate.set(floor, *shut);
                true
            }
            Step::Press(letter) => {
                let key = key(*letter)?;
                if key == K::Escape {
                    self.menu_back();
                } else if self.pause.open() {
                    self.menu_key(key, false, o);
                } else if key == K::KeyR {
                    self.begin_again()?;
                } else {
                    self.press(key, o);
                }
                true
            }
            Step::Click(name) => {
                let action = self.named(name)?;
                self.send_click(o, action)?;
                true
            }
            Step::RightClick(name) => {
                self.point_at(name)?;
                self.drop_pointed();
                self.menu_pointer(None);
                true
            }
            Step::Point(name) => {
                match name {
                    Some(name) => self.point_at(name)?,
                    None => self.menu_pointer(None),
                }
                true
            }
            Step::Wheel(steps) => {
                self.menu_wheel(*steps);
                true
            }
            Step::Drag(from, to) => {
                let output = self.chain.output();
                let place = |at: [f32; 2]| {
                    let at = std::array::from_fn(|i| (at[i] * output[i] as f32) as u32);
                    Some(self.in_window(at))
                };
                let [from, to] = [*from, *to].map(place);
                self.menu_pointer(from);
                self.menu_click(true, o);
                self.menu_pointer(to);
                self.menu_click(false, o);
                self.menu_pointer(None);
                true
            }
            Step::Hold(letters, length) => {
                held = letters.chars().map(key).collect::<Result<_>>()?;
                seconds >= *length
            }
            Step::Strike(way, length) => {
                if seconds == 0. {
                    acts.push(Act::Strike(true));
                }
                let (motion, turn) = (Vec2::from(*way) * dt / *length, Vec2::ZERO);
                acts.push(Act::Point { motion, turn });
                let over = seconds >= *length;
                if over {
                    acts.push(Act::Strike(false));
                }
                over
            }
            Step::Play(hands) => {
                held = hands.keys.chars().map(key).collect::<Result<_>>()?;
                let over = seconds >= hands.seconds;
                acts.extend(hands.buttons(seconds, dt, over));
                if let Some(who) = hands.eyes.as_ref().filter(|_| !hands.strikes(seconds)) {
                    let living = self.living.as_ref().context("no living village")?;
                    let floor = self.footing.as_ref().context("no ground")?;
                    let him = living.parish.folk.get(who);
                    let at = Vec2::from(him.with_context(|| format!("where is {who}?"))?.at);
                    let breast = at.extend(floor.ground_height(at) + 1.2);
                    Understudy::look(&view, breast - view.eye, dt, &mut acts);
                }
                over
            }
            Step::Wait(length) => seconds >= *length,
            Step::Until(words) => {
                let living = self.living.as_ref().context("no living village")?;
                let said = Some(self.cue.0).filter(|_| self.cue.1 > 0.);
                let down = self.bout.as_ref().is_some_and(|bout| bout.duel.down());
                let hint = if down { living.fallen() } else { living.hint() };
                let spoken = living.spoken().map(|(page, _)| page);
                spoken.or(said).unwrap_or(hint).contains(words.as_str())
            }
            Step::Arrives(place) => {
                let living = self.living.as_ref().context("no living village")?;
                living.parish.place == *place
            }
            Step::Fetched => self.locks.next().is_some_and(|(_, there)| there),
            Step::Lens(lens) => {
                self.living.as_mut().context("no living village")?.lens = *lens;
                self.renderer.cut();
                true
            }
            Step::Soft(soft) => {
                let living = self.living.as_mut().context("no living village")?;
                living.systems.speech.soft = *soft;
                true
            }
            Step::Glide(..)
            | Step::Drift(_)
            | Step::Fly(_)
            | Step::Picture(_)
            | Step::Pictures(_)
            | Step::Film(_)
            | Step::Time(..) => true,
        };
        if self.pause.open() {
            for k in held {
                self.pause.turn_key(k, !done);
            }
            held = vec![];
        }
        self.input.hold_for_review(if done { &[] } else { &held });
        for act in acts {
            self.input.note(act);
        }
        Ok(done)
    }

    /// He goes on with the list where a road leads him.
    pub(in crate::viewer) fn check_living(
        mut self,
        el: &ActiveEventLoop,
        o: &mut Options,
    ) -> Result<()> {
        let dir = o.smoke_village.clone().context("a folder")?;
        fs::create_dir_all(&dir)?;
        let text = std::env::var("ENGLANDRPG_LIVE").context("ENGLANDRPG_LIVE holds the list")?;
        let mut play: Play = serde_json::from_str(&text)?;
        ensure!((10..=240).contains(&play.hz), "10 to 240 pictures a second");
        self.replay_hz = play.hz as f32;
        self.input.focus(true);
        let dt = 1. / self.replay_hz;
        let mut begun = 0;
        let mut due: Vec<(String, u32)> = vec![];
        let mut glide: Option<Glide> = None;
        let mut drift: Option<(Vec<[f32; 8]>, u32)> = None;
        let mut times = times::Times::default();
        let mut flight = flight::Flight::default();
        let mut tape = None;
        if play.sound {
            self.renderer.listen()?;
            self.audio = Some(crate::sound::Output::monitor());
            tape = Some(crate::sound::Tape::new(play.hz)?);
        }
        ensure!(
            play.bodies == 0 || self.figures.is_some(),
            "bodies are kept for those of a trace"
        );
        if play.trace > 0 {
            let trace = Trace::new(self.rig.walks().iter().take(play.trace));
            self.living.as_mut().context("no living village")?.trace = Some(trace);
        }
        let first = self.frames;
        let mut taken = BTreeMap::new();
        let film = std::env::var_os("ENGLANDRPG_FILM");
        let open = |path| std::fs::OpenOptions::new().write(true).open(path);
        let mut film = film.map(open).transpose().context("where the film goes")?;
        let (mut films, mut rolls) = (vec![], 0);
        // Where he was on a road when he last came on, and when that was.
        let mut came = (self.renderer.camera.eye, self.frames);
        while let Some(step) = play.steps.front().cloned() {
            let i = self.frames;
            let seconds = (i - begun) as f32 * dt;
            // Reading a place takes as long as the disk does, and it is two
            // kilometres to York.
            let long = matches!(step, Step::Fetched | Step::Arrives(_));
            let most = if long || matches!(step, Step::Road(_) | Step::Fly(_)) {
                1800.
            } else {
                60.
            };
            ensure!(
                seconds < most,
                "stuck at {step:?}, he is at {}",
                self.renderer.camera.eye
            );
            let eye = self.renderer.camera.eye;
            if !matches!(step, Step::Road(_)) || eye.distance(came.0) > 2. {
                came = (eye, i);
            }
            let stands = (i - came.1) as f32 * dt;
            ensure!(stands < STUCK, "stuck on the road at {eye}");
            let mut done = self.play(&step, seconds, dt, o)?;
            if let Step::Fly(fly) = &step {
                done = self.flies(fly, &mut flight)?;
            }
            let living = self.living.as_mut().context("no living village")?;
            match (&step, living.lens) {
                (Step::Lens(_), _) => (glide, drift) = (None, None),
                (Step::Drift(all), _) => {
                    ensure!(all.len() > 1, "a lens drifts between two places at least");
                    drift = Some((all.clone(), i));
                    self.renderer.cut();
                }
                (Step::Glide(to, length), from) => {
                    let ends = [from.context("a lens glides from another one")?, *to];
                    glide = Some(Glide {
                        ends,
                        length: *length,
                        begun: i,
                    });
                }
                _ => {}
            }
            if let Some(glide) = &glide {
                let lens = glide.after((i - glide.begun) as f32 * dt);
                living.lens = Some(lens.context("a lens glides to one of its kind")?);
            }
            if let Some((all, begun)) = &drift {
                living.lens = Some(drifts(all, (i - begun) as f32 * dt));
            }
            // An image that the window does not take is drawn again.
            let mut attempts = 0;
            while self.frames == i {
                attempts += 1;
                ensure!(attempts < 24, "the review stalled");
                self.draw(o)?;
            }
            if let (Some(tape), Some(audio)) = (&mut tape, &self.audio) {
                audio.onto(tape);
            }
            times.take(self.pacing.gpu_ms.unwrap_or(0.), &self.renderer.q.passes);
            match &step {
                Step::Time(name, length) => times.begin(name, (length / dt).round() as u32),
                Step::Picture(name) => due.push((name.clone(), i)),
                Step::Film(length) => {
                    ensure!(film.is_some() && i >= rolls, "one film after the other");
                    let count = (length / dt).round() as u32;
                    films.push([i - first, count]);
                    rolls = i + count;
                }
                Step::Pictures(list) => {
                    let at = |after: f32| i + (after / dt).round() as u32;
                    due.extend(list.iter().map(|(name, after)| (name.clone(), at(*after))));
                }
                _ => {}
            }
            if let Some(figures) = self.figures.as_mut().filter(|_| !due.is_empty()) {
                let kept = due.iter().any(|(_, at)| *at <= i);
                figures.take(&mut self.renderer, &dir, i - first, kept)?;
            }
            for (name, _) in due.extract_if(.., |(_, at)| *at <= i) {
                self.save_presented(&dir, &name)?;
                self.save_sitter(&dir, &name)?;
                let living = self.living.as_mut();
                if let Some(trace) = living.and_then(|it| it.trace.as_mut()) {
                    trace.name(&name);
                }
                taken.insert(name.clone(), i - first);
                let living = self.living.as_ref().context("no living village")?;
                let (at, place) = (living.parish.now, living.parish.place);
                println!("{name}: {}. {}.", at.day_name(), at.hour_name(place));
            }
            if let Some(film) = film.as_mut().filter(|_| i < rolls) {
                film.write_all(&self.filmed_pixels()?)?;
            }
            if done {
                play.steps.pop_front();
                begun = self.frames;
            }
            self.passes_locks(o)?;
            if let Some(way) = self.sets_out(o)? {
                self = self.travels(el, o, way)?;
            }
        }
        ensure!(due.is_empty(), "the list ends before {due:?}");
        ensure!(self.frames >= rolls, "the list ends before the film");
        let r = &self.renderer;
        let card = json!({"memory":r.g.memory_stats(),"structures":r.place.world.report});
        std::fs::write(dir.join("card.json"), card.to_string())?;
        if let Some(tape) = tape {
            tape.save(&dir.join("sound.wav"))?;
            let taken = json!({"hz": play.hz, "taken": taken, "films": films});
            std::fs::write(dir.join("sound.json"), taken.to_string())?;
        }
        if let Some(times) = times.report() {
            std::fs::write(dir.join("times.json"), times.to_string())?;
        }
        if let Some(flight) = flight.report() {
            std::fs::write(dir.join("flight.json"), flight.to_string())?;
        }
        let living = self.living.as_ref().context("no living village")?;
        if let Some(trace) = &living.trace {
            trace.save(&dir, play.hz)?;
        }
        living.parish.save(&dir.join("parish.json"))?;
        self.figures.take().map_or(Ok(()), |it| it.save(&dir))
    }
}

#[test]
fn a_review_is_read_from_a_short_list() {
    let play: Play = serde_json::from_str(
        r#"{ "steps": [
            { "hour": 12.5 }, { "stand": [[1, 2], [3, 4]] }, { "walk": [1, 2] },
            { "look": [1, 2, 3] }, { "press": "X" }, { "hold": ["W^", 2.5] }, { "wait": 1 },
            { "lens": { "man": 0, "from": [0, -2, 1.5], "at": 1.2, "fov": 40 } },
            { "lens": { "eye": [0, 0, 2], "to": [0, 5, 1], "fov": 50 } },
            { "lens": null }, { "soft": "rays" }, { "picture": "noon" }, { "state": { "man": { "drawn": true } } },
            { "put": ["whetstone", [1, 2, 3], [90, 0, 0]] }, { "strike": [[-300, 90], 0.5] },
            { "pictures": [["early", 0.1], ["late", 0.5]] }, { "click": "Russet cote" },
            { "time": ["walk", 10] },
            { "drag": [[0.7, 0.5], [0.8, 0.5]] }, { "point": "Loaf" }, { "point": null },
            { "wheel": -1 }, { "right-click": "Loaf" }, { "until": "Give it back" },
            { "take-off": ["william", "shirt"] }, { "put-on": ["william", "shirt"] },
            { "wound": { "open": { "man": 0, "entry": [0, -0.1, 1.3], "along": [1, 0, 0],
                "inward": [0, 1, 0], "length": 0.1, "depth": 0.02 } } },
            { "beast": [0, { "head": [10, 0, 0] }] }, { "beast": [0, null] },
            { "tack": [0, ["halter", "lead"]] },
            { "face": "nicholas" }, { "bring": ["nicholas", [1, 2], [3, 4]] },
            { "film": 2.5 },
            { "glide": [{ "eye": [0, 0, 2], "to": [0, 5, 1], "fov": 50 }, 4] } ] }"#,
    )
    .unwrap();
    assert_eq!((play.hz, play.steps.len()), (30, 34));
    assert!(matches!(
        play.steps[7],
        Step::Lens(Some(Lens::Beside { man: 0, .. }))
    ));
    assert!(matches!(
        play.steps[8],
        Step::Lens(Some(Lens::Place { .. }))
    ));
    assert!(matches!(play.steps[9], Step::Lens(None)));
    let mut living = Living::new(vec!["william".into()], &["short-linen".into()], None).unwrap();
    let bread = serde_json::json!([{ "kind": "loaf", "count": 2 }]);
    let by = serde_json::json!({ "man": { "pack": bread, "body": { "hunger": 0.5 } } });
    let tired = living.parish.man.body.tired;
    living.change(&by).unwrap();
    let man = &living.parish.man;
    assert_eq!((man.pack[0].count, man.body.hunger), (2, 0.5));
    assert_eq!(man.body.tired, tired);
    let wrong = serde_json::json!({ "man": { "pack": [{ "kind": "crown", "count": 1 }] } });
    assert!(living.change(&wrong).is_err() && living.parish.man.pack.len() == 1);
    for letter in "WASDEILNQTXZ^⎋↑↓←→".chars() {
        key(letter).unwrap();
    }
    assert!(key('%').is_err());
}

#[test]
fn a_lens_glides_to_another_one_of_its_kind() {
    let place = |x: f32| Lens::Place {
        eye: [x, 1., 2.],
        to: [x, 6., 1.],
        fov: 40. + x,
    };
    let beside = |man: usize, x: f32| Lens::Beside {
        man,
        from: [x, -2., 1.5],
        at: 1. + x,
        to: [x, 0.],
        fov: 40. + x,
        face: false,
    };
    for ends in [[place(0.), place(8.)], [beside(1, 0.), beside(1, 8.)]] {
        let glide = Glide {
            ends,
            length: 4.,
            begun: 0,
        };
        assert_eq!(glide.after(0.), Some(ends[0]));
        assert_eq!(glide.after(2.), ends[0].toward(ends[1], 0.5));
        assert_eq!([glide.after(4.), glide.after(9.)], [Some(ends[1]); 2]);
        // Slow at first, faster in the middle.
        let near = ends[0].toward(ends[1], 0.05);
        let far = |lens: Option<Lens>| match lens.unwrap() {
            Lens::Place { eye, .. } => eye[0],
            Lens::Beside { from, .. } => from[0],
        };
        assert!(far(glide.after(0.4)) < far(near) && far(near) < far(glide.after(1.)));
    }
    assert_eq!(beside(1, 0.).toward(beside(2, 0.), 0.5), None);
    assert_eq!(beside(1, 0.).toward(place(0.), 0.5), None);
}

#[test]
fn a_review_changes_the_clothes_of_everybody() {
    let items = ["short-linen", "linen-shirt"].map(str::to_owned);
    let cast = ["william", "alan"].map(str::to_owned);
    let mut living = Living::new(cast.into(), &items, None).unwrap();
    let before = living.parish.clone();
    for (who, slot) in [("william", Slot::Shirt), ("alan", Slot::Cote)] {
        assert!(living.dress(who, slot, true).is_err());
        living.dress(who, slot, false).unwrap();
        assert!(living.dress(who, slot, false).is_err());
        assert!(living.dress(who, Slot::Braies, false).is_err());
    }
    let man = &living.parish.man;
    let packed = man.pack.iter().any(|thing| thing.kind == "linen-shirt");
    assert!(!man.worn.contains_key(&Slot::Shirt) && packed);
    assert!(living.parish.taken_off["alan"].contains(&Slot::Cote));
    living.dress("william", Slot::Shirt, true).unwrap();
    living.dress("alan", Slot::Cote, true).unwrap();
    assert_eq!(living.parish.man, before.man);
    assert!(living.parish.taken_off["alan"].is_empty());
    assert!(living.dress("nobody", Slot::Shirt, false).is_err());
}
