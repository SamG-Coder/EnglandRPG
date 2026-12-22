//! Somebody who plays from a list, with the same keys and the same mouse as
//! the player, while pictures are kept. `--smoke-village FOLDER` starts it
//! and `ENGLANDRPG_LIVE` holds the list.
use super::*;
use crate::viewer::{input::Act, understudy::Understudy};
use glam::{EulerRot, Mat4, Quat, Vec2};
use serde_json::Value;
use std::collections::VecDeque;

/// How near he comes to a place, in metres.
const NEAR: f32 = 0.08;

#[derive(Clone, Debug, serde::Deserialize)]
#[serde(rename_all = "kebab-case", deny_unknown_fields)]
enum Step {
    /// The clock goes on to this hour.
    Hour(f64),
    /// Changes something in the state, named as in parish.json. Null takes it
    /// out.
    State(Value),
    /// Shows a small thing from here on: its name, the place, and degrees
    /// about X, then Y, then Z.
    Put(String, [f32; 3], [f32; 3]),
    /// He is there at once, and looks to the second point.
    Stand([f32; 2], [f32; 2]),
    Walk([f32; 2]),
    Run([f32; 2]),
    /// He turns to a point: east, north, up.
    Look([f32; 3]),
    /// One key, by its letter.
    Press(char),
    /// The mouse clicks what is on the open page under this name.
    Click(String),
    /// The mouse is pressed at the first place, moves and is let go at the
    /// second, both as shares of the picture from its left and its top.
    Drag([f32; 2], [f32; 2]),
    /// Keys that stay down for so many seconds.
    Hold(String, f32),
    /// The mouse goes so far, right and up in counts, in so many seconds
    /// with its left button down. Then he lets go.
    Strike([f32; 2], f32),
    /// Seconds in which he does nothing.
    Wait(f32),
    /// Another lens for the pictures that follow, or his own again.
    Lens(Option<Lens>),
    Picture(String),
    /// Pictures of what he does next: their names, and the seconds from now.
    Pictures(Vec<(String, f32)>),
}

/// Where the pictures are taken from.
#[derive(Clone, Copy, Debug, serde::Deserialize)]
#[serde(untagged, deny_unknown_fields)]
pub(in crate::viewer) enum Lens {
    /// Beside a man, as he faces: to his left, behind him and up, in metres.
    /// It looks at him this far above his feet.
    Beside {
        man: usize,
        from: [f32; 3],
        at: f32,
        fov: f32,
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
            Self::Beside { man, from, at, fov } => {
                let frame = frames.get(man)?;
                let turn = frame.facing.unwrap_or(glam::Quat::IDENTITY);
                let eye = frame.root + turn * Vec3::from(from);
                scene::Camera::new(eye, frame.root + Vec3::Z * at, fov).ok()
            }
            Self::Place { eye, to, fov } => scene::Camera::new(eye.into(), to.into(), fov).ok(),
        }
    }
}

#[derive(Debug, serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Play {
    /// Pictures a second.
    #[serde(default = "thirty")]
    hz: u32,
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
        'Q' => K::KeyQ,
        'T' => K::KeyT,
        'X' => K::KeyX,
        'Z' => K::KeyZ,
        '^' => K::ShiftLeft,
        '↑' => K::ArrowUp,
        '↓' => K::ArrowDown,
        '←' => K::ArrowLeft,
        '→' => K::ArrowRight,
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
    fn change(&mut self, by: &Value) -> Result<()> {
        let mut state = serde_json::to_value(&self.parish)?;
        change(&mut state, by);
        let parish: Parish = serde_json::from_value(state)?;
        parish.check(&self.kinds)?;
        self.parish = parish;
        Ok(())
    }
}

impl Live {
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
            Step::State(by) => {
                (self.living.as_mut().context("no living village")?).change(by)?;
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
            Step::Look(at) => {
                let way = Vec3::from(*at) - view.eye;
                Understudy::look(&view, way, dt, &mut acts) < 0.02
            }
            Step::Press(letter) => {
                let key = key(*letter)?;
                if self.pause.open() {
                    self.menu_key(key, false, o);
                } else {
                    self.press(key, o);
                }
                true
            }
            Step::Click(name) => {
                let panel = self.pause_panel().context("no page is open")?;
                let action = panel.named(name);
                self.send_click(o, action.with_context(|| format!("no {name:?} here"))?)?;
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
            Step::Wait(length) => seconds >= *length,
            Step::Lens(lens) => {
                self.living.as_mut().context("no living village")?.lens = *lens;
                self.renderer.cut();
                true
            }
            Step::Picture(_) | Step::Pictures(_) => true,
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

    pub(in crate::viewer) fn check_living(&mut self, o: &Options) -> Result<()> {
        let dir = o.smoke_village.as_ref().unwrap();
        fs::create_dir_all(dir)?;
        let text = std::env::var("ENGLANDRPG_LIVE").context("ENGLANDRPG_LIVE holds the list")?;
        let mut play: Play = serde_json::from_str(&text)?;
        ensure!((10..=240).contains(&play.hz), "10 to 240 pictures a second");
        self.replay_hz = play.hz as f32;
        self.input.focus(true);
        let dt = 1. / self.replay_hz;
        let mut begun = 0;
        let mut due: Vec<(String, u32)> = vec![];
        while let Some(step) = play.steps.front().cloned() {
            let i = self.frames;
            let seconds = (i - begun) as f32 * dt;
            ensure!(
                seconds < 60.,
                "stuck at {step:?}, he is at {}",
                self.renderer.camera.eye
            );
            let done = self.play(&step, seconds, dt, o)?;
            // An image that the window does not take is drawn again.
            let mut attempts = 0;
            while self.frames == i {
                attempts += 1;
                ensure!(attempts < 24, "the review stalled");
                self.draw(o)?;
            }
            match &step {
                Step::Picture(name) => due.push((name.clone(), i)),
                Step::Pictures(list) => {
                    let at = |after: f32| i + (after / dt).round() as u32;
                    due.extend(list.iter().map(|(name, after)| (name.clone(), at(*after))));
                }
                _ => {}
            }
            for (name, _) in due.extract_if(.., |(_, at)| *at <= i) {
                self.save_presented(dir, &name)?;
                let at = self
                    .living
                    .as_ref()
                    .context("no living village")?
                    .parish
                    .now;
                println!("{name}: {}. {}.", at.day_name(), at.hour_name());
            }
            if done {
                play.steps.pop_front();
                begun = self.frames;
            }
        }
        ensure!(due.is_empty(), "the list ends before {due:?}");
        let living = self.living.as_ref().context("no living village")?;
        living.parish.save(&dir.join("parish.json"))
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
            { "lens": null }, { "picture": "noon" }, { "state": { "man": { "drawn": true } } },
            { "put": ["whetstone", [1, 2, 3], [90, 0, 0]] }, { "strike": [[-300, 90], 0.5] },
            { "pictures": [["early", 0.1], ["late", 0.5]] }, { "click": "Russet cote" },
            { "drag": [[0.7, 0.5], [0.8, 0.5]] } ] }"#,
    )
    .unwrap();
    assert_eq!((play.hz, play.steps.len()), (30, 17));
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
    for letter in "WASDEILQTXZ^↑↓←→".chars() {
        key(letter).unwrap();
    }
    assert!(key('%').is_err());
}
