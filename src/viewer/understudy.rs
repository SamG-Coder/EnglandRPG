//! Somebody who plays the week with the same keys and the same mouse as the
//! player. The review shows him at it, and a test lets him do it on the real
//! ground without a picture.
use super::{
    input::{Act, look_gain},
    work::{self, Work},
    *,
};
use crate::week::Week;
use glam::Vec2;
use std::collections::VecDeque;

/// How near he comes to a place that he goes to, and how fast he turns.
const NEAR: f32 = 0.07;
const TURN: f32 = 2.6;
/// How far down he looks as he goes.
const DOWN: f32 = -0.2;
/// Before he takes hold of anything he has stood still this long.
const PAUSE: f32 = 0.35;

#[derive(Clone, Copy, Debug)]
enum Task {
    Walk(Vec2),
    Run(Vec2),
    /// Look there and press the key.
    Use(Vec3),
    /// Give the load time to turn to where he looks.
    Turn(f32),
    /// Swing this leaf of the gate, which stands shut when he comes from the
    /// yard and open when he comes from the lane.
    Leaf(usize),
}

pub(super) struct Understudy {
    /// The part of the week that his tasks belong to.
    part: Option<(usize, bool)>,
    tasks: VecDeque<Task>,
    keys: [bool; 2],
    waited: f32,
    last: f32,
}

/// Places in the yard before the gate and in the lane behind it.
const YARD: Vec2 = Vec2::new(-2.9, 9.7);
const LANE: Vec2 = Vec2::new(0.9, 9.7);

/// How he swings a leaf. From the yard he pulls it open, and then goes round
/// its end.
fn swing(gate: &gate::Gate, i: usize) -> Vec<Task> {
    let hand = gate.hand(i);
    let (before, stand) = if gate.shut()[i] > 0.5 {
        (YARD, hand.truncate() - Vec2::X * 0.72)
    } else {
        (LANE, gate.beside(i))
    };
    let mut tasks = vec![Task::Walk(before), Task::Walk(stand), Task::Use(hand)];
    if before == YARD {
        let round = Vec2::new(-2.75, [7.1, 12.3][i]);
        tasks.extend([round, YARD].map(Task::Walk));
    }
    tasks
}

impl Understudy {
    pub fn new() -> Self {
        Self {
            part: None,
            tasks: VecDeque::new(),
            keys: [false; 2],
            waited: 0.,
            last: f32::MAX,
        }
    }

    /// What he has to do before the picture goes dark again.
    fn plan(
        &mut self,
        (day, paid): (usize, bool),
        gate: &gate::Gate,
        [lift, down]: [Vec3; 2],
        smith: Vec3,
    ) {
        use Task::*;
        let way = bread::ROUTE.map(Vec2::from);
        let yard = [way[1], way[2]];
        let t = &mut self.tasks;
        t.clear();
        let shut = gate.closed();
        if shut {
            t.extend(yard.map(Walk));
            t.extend([Leaf(0), Leaf(1)]);
        }
        if day < 3 {
            if shut {
                t.extend([Walk(way[2]), Walk(way[1]), Walk(way[0])]);
            }
            t.push_back(Use(lift + Vec3::Z * 0.1));
            for &place in &way[1..] {
                t.extend([Turn(1.35), Walk(place)]);
            }
            t.extend([Turn(1.35), Use(down + Vec3::Z * 0.1)]);
            t.extend(way[3..way.len() - 1].iter().rev().map(|&p| Run(p)));
            t.extend([Leaf(0), Leaf(1)]);
        } else if !paid {
            let to = (way[3] - smith.truncate()).normalize();
            t.extend([Walk(way[3]), Walk(smith.truncate() + to * 1.25)]);
            t.push_back(Use(smith - Vec3::Z * 0.3));
        } else {
            t.extend([Walk(way[3]), Walk(way[2]), Walk(work::DOOR)]);
        }
    }

    fn hold(&mut self, keys: [bool; 2], acts: &mut Vec<Act>) {
        for (i, key) in [K::KeyW, K::ShiftLeft].into_iter().enumerate() {
            if self.keys[i] != keys[i] {
                acts.push(Act::Key(key, keys[i]));
            }
        }
        self.keys = keys;
    }

    /// Turn towards this heading and pitch. Returns what is still missing.
    pub fn look(view: &scene::Camera, to: Vec3, dt: f32, acts: &mut Vec<Act>) -> f32 {
        let f = view.forward;
        let yaw = (to.x.atan2(to.y) - f.x.atan2(f.y) + std::f32::consts::PI)
            .rem_euclid(std::f32::consts::TAU)
            - std::f32::consts::PI;
        let pitch = to.normalize().z.asin() - f.z.asin();
        let off = Vec2::new(yaw, pitch);
        let turn = off.clamp_length_max(TURN * dt) / look_gain(view.fov);
        if turn != Vec2::ZERO {
            acts.push(Act::Point {
                motion: turn * 500.,
                turn,
            });
        }
        off.length()
    }

    /// What he does until the next picture, and whether he presses X now.
    pub fn play(
        &mut self,
        view: &scene::Camera,
        work: &Work,
        gate: &gate::Gate,
        errand: &bread::Errand,
        smith: Vec3,
        dt: f32,
    ) -> (Vec<Act>, bool) {
        let mut acts = vec![];
        let part = work.week.part();
        if part != self.part {
            self.part = part;
            self.tasks.clear();
            self.last = f32::MAX;
            self.waited = 0.;
            if let Some(part) = part {
                self.plan(part, gate, errand.boards(), smith);
            }
        }
        self.waited += dt;
        let handling = gate.busy() || errand.handling_now();
        if let (Some(&Task::Leaf(i)), false) = (self.tasks.front(), handling) {
            self.tasks.pop_front();
            for task in swing(gate, i).into_iter().rev() {
                self.tasks.push_front(task);
            }
        }
        let Some(&task) = self.tasks.front().filter(|_| !handling) else {
            self.hold([false; 2], &mut acts);
            self.waited = 0.;
            return (acts, false);
        };
        let mut done = false;
        let mut press = false;
        match task {
            Task::Walk(to) | Task::Run(to) => {
                let way = to - view.eye.truncate();
                let far = way.length();
                let level = way.normalize_or(view.forward.truncate());
                let off = Self::look(view, level.extend(DOWN), dt, &mut acts);
                // Past it is as good as there.
                done = far < NEAR || (far < 0.35 && far > self.last);
                self.last = far;
                let runs = matches!(task, Task::Run(_)) && far > 1.2;
                let goes = !done && (off < 0.12 || off < 0.6 && far > 2.);
                self.hold([goes, goes && runs], &mut acts);
            }
            Task::Turn(seconds) => {
                self.hold([false; 2], &mut acts);
                if let Some(&(Task::Walk(to) | Task::Run(to))) = self.tasks.get(1) {
                    let way = (to - view.eye.truncate()).normalize_or(view.forward.truncate());
                    Self::look(view, way.extend(DOWN), dt, &mut acts);
                }
                done = self.waited > seconds;
            }
            Task::Use(at) => {
                self.hold([false; 2], &mut acts);
                let off = Self::look(view, at - view.eye, dt, &mut acts);
                press = off < 0.02 && self.waited > PAUSE;
                done = press;
            }
            Task::Leaf(_) => {}
        }
        if done {
            self.tasks.pop_front();
            self.last = f32::MAX;
            self.waited = 0.;
        }
        (acts, press)
    }

    /// What he is at, for a message when he gets stuck.
    pub fn doing(&self) -> String {
        format!(
            "part {:?}, {:?}, {} more",
            self.part,
            self.tasks.front(),
            self.tasks.len()
        )
    }
}

/// How a review shows the week. `ENGLANDRPG_WORK` can hold another one.
#[derive(serde::Deserialize)]
#[serde(default, deny_unknown_fields)]
struct Case {
    /// Pictures a second, and seconds after which it stops.
    hz: u32,
    until: f32,
    /// The day it begins with, from nought.
    day: usize,
    /// He does not wait for the lines in the dark.
    hasty: bool,
    /// Seconds after which a picture is kept.
    pictures: Vec<f32>,
    /// A lens this far from a hand of his, the left one if the first number
    /// is above nought.
    close: Option<[f32; 3]>,
}

impl Default for Case {
    fn default() -> Self {
        Self {
            hz: 20,
            until: f32::MAX,
            day: 0,
            hasty: false,
            pictures: vec![],
            close: None,
        }
    }
}

impl Live {
    /// Let him play the week and keep a picture of every new thing.
    pub(super) fn check_work(&mut self, o: &Options) -> Result<()> {
        let dir = o.smoke_village.as_ref().unwrap();
        fs::create_dir_all(dir)?;
        let case: Case = match std::env::var("ENGLANDRPG_WORK") {
            Ok(text) => serde_json::from_str(&text)?,
            Err(_) => Case::default(),
        };
        ensure!((10..=240).contains(&case.hz), "10 to 240 pictures a second");
        self.replay_hz = case.hz as f32;
        self.input.focus(true);
        self.close = case.close.map(|offset| (0, offset.into()));
        if let Some(work) = &mut self.work {
            work.week = Week::from(case.day);
        }
        let dt = 1. / self.replay_hz;
        let mut man = Understudy::new();
        let mut kept = case.pictures.iter().peekable();
        let mut said = "";
        let mut played = None;
        let mut attempts = 0;
        loop {
            let i = self.frames;
            let seconds = i as f32 * dt;
            attempts += 1;
            ensure!(attempts < i + 24, "the review of the week stalled");
            ensure!(seconds < 1500., "stuck at {}", man.doing());
            let (Some(work), Some(bout), Some(gate), Some(errand)) =
                (&self.work, &self.bout, &self.gate, &self.errand)
            else {
                bail!("no week to review");
            };
            ensure!(!bout.duel.down(), "he fell at {}", man.doing());
            if played != Some(i) {
                played = Some(i);
                let smith = bout.duel.other().0;
                let c = self.renderer.camera;
                let (acts, press) = man.play(&c, work, gate, errand, smith, dt);
                let press = press || case.hasty && work.week.still();
                for act in acts {
                    match act {
                        Act::Key(k, down) => {
                            let state = if down {
                                ElementState::Pressed
                            } else {
                                ElementState::Released
                            };
                            self.input.key(k, state, false, false);
                        }
                        act => self.input.note(act),
                    }
                }
                if press {
                    self.press(K::KeyX, o);
                }
            }
            self.draw(o)?;
            if self.frames == i {
                continue;
            }
            let week = &self.work.as_ref().unwrap().week;
            let line = week.line().filter(|(_, alpha)| *alpha >= 1.);
            let over = week.over();
            if let Some((line, _)) = line
                && line != said
            {
                said = line;
                println!("{seconds:6.1} s  {line}");
                if !case.hasty {
                    self.save_presented(dir, &format!("line-{:05.0}", 10. * seconds))?;
                }
            }
            if kept.next_if(|at| **at <= seconds).is_some() {
                self.save_presented(dir, &format!("work-{:05.0}", 10. * seconds))?;
            }
            if over || seconds > case.until {
                return Ok(());
            }
        }
    }
}
