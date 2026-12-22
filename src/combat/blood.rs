//! Blood of an encounter. Wounds feed it, gravity and cloth move it, and it
//! dries. The fight reports its cuts here and advances the clock. Skin,
//! garments, blades and ground then hold what the shaders draw.
//!
//! `stage` runs everything in fixed steps and books each transfer, on the
//! thread that `worker` keeps for it. `sheet` and `field` say where blood can
//! lie and how much is there, `bleed`, `run`, `seep`, `droplet` and `ground`
//! move it, and `atlas` shows it. The whole model is a reduced one for a game
//! and makes no medical claim.
mod atlas;
mod bleed;
mod carry;
mod droplet;
mod field;
mod ground;
mod load;
mod rehearsal;
mod run;
mod seep;
mod sheet;
mod stage;
#[cfg(test)]
mod tests;
mod worker;

pub(crate) use atlas::Marks;
pub(crate) use rehearsal::Pass;

use super::{Footing, Frame, Make, Pose, STOWED, Walk, flesh::Lost, wound::Hit};
use crate::people::{Region, Weights, weights};
use anyhow::Result;
use bleed::Cut;
use carry::Bodies;
use glam::{Mat4, Vec3};
use stage::{Blow, Man, Stage};
use std::{cell::RefCell, path::Path, sync::Arc};
use worker::{Event, Line, Tick};

/// Without the fitted surfaces, as in tests of the fight alone, nobody
/// bleeds. Before the first cut there is nothing to do.
#[derive(Default)]
pub(super) struct Effects {
    line: Option<RefCell<Line>>,
    bodies: Bodies,
    /// Strongest flow of each body so far. Its share is the pressure left.
    peak: [f32; 2],
    /// Seconds since the men were made, as the thread counts them.
    clock: f64,
    /// Somebody has been cut in this encounter, and the thread has the
    /// ground of it.
    stained: bool,
    placed: bool,
}

fn skin(walks: Vec<Arc<Walk>>) -> impl Fn(usize, Vec3) -> Weights {
    move |actor, p| weights(p, &walks[actor], Region::Body, None)
}

fn read(
    paths: &[std::path::PathBuf; 2],
    walks: &[Arc<Walk>],
    makes: &'static [Make],
) -> Result<Stage> {
    let man = |i: usize| -> Result<Man> {
        let sheets = load::resident(&paths[i])?;
        let joint = |p| weights(p, &walks[i], Region::Body, None).dominant();
        let reach = load::reach(&sheets[0], joint);
        Ok(Man {
            sheets: sheets.map(Arc::new),
            reach,
        })
    };
    let (a, b) = rayon_core::join(|| man(0), || man(1));
    let blade = |make: &Make| Ok(Arc::new(load::sword(make)?));
    let rack = makes.iter().map(blade).collect::<Result<_>>()?;
    Ok(Stage::new([a?, b?], rack))
}

impl Effects {
    /// Start to read the skin and clothes of both fitted men, and every sword
    /// that they could have.
    pub fn prepare(paths: [&Path; 2], walks: [Arc<Walk>; 2], makes: &'static [Make]) -> Self {
        let paths = paths.map(Path::to_path_buf);
        let (walks, copy) = (walks.to_vec(), walks.to_vec());
        let line = Line::open(move || read(&paths, &walks, makes), skin(copy))
            .inspect_err(|e| eprintln!("No blood without a thread to move it: {e}"));
        Self {
            line: line.ok().map(RefCell::new),
            ..Default::default()
        }
    }

    /// Wait for the surfaces, and for the blood to reach this moment.
    pub fn ready(&self) {
        if let Some(line) = &self.line {
            let mut line = line.borrow_mut();
            line.turn(true, false);
            line.turn(true, false);
        }
    }

    /// Clean both men, their swords and the ground for another encounter.
    pub fn reset(&mut self) {
        if let Some(line) = &mut self.line
            && self.stained
        {
            let line = line.get_mut();
            line.clear();
            // What was not begun yet never counts on that side.
            self.clock = line.shown.clock;
        }
        self.peak = [0.; 2];
        (self.stained, self.placed) = (false, false);
    }

    /// One stroke has met the body of `target`, which stands as in `frame`.
    pub fn contact(
        &mut self,
        owner: usize,
        target: usize,
        hit: Hit,
        frame: &Frame,
        (sword, make): (Mat4, &'static Make),
    ) {
        let Some(line) = &mut self.line else {
            return;
        };
        if !hit.cuts() {
            return;
        }
        self.bodies.set(target, frame);
        let cut = Cut {
            actor: target,
            joint: hit.joint,
            entry: hit.entry,
            along: hit.spine,
            inward: hit.inward,
            length: hit.length,
            depth: hit.depth,
            area: hit.area,
        };
        let blow = Blow {
            owner,
            sword,
            make,
            along: hit.along,
            velocity: hit.velocity,
            energy: hit.energy,
        };
        let blow = Event::Blow(Box::new((cut, blow, self.bodies.clone())));
        line.get_mut().tell(blow);
        self.stained = true;
    }

    /// The last cut has taken this from a man. What lay on it stays there,
    /// and his blood now leaves him at the stump.
    pub fn lose(&mut self, man: usize, lost: Lost) {
        if let Some(line) = self.line.as_mut().filter(|_| self.stained) {
            line.get_mut().tell(Event::Lose(man, lost));
        }
    }

    /// Let `dt` seconds pass. `flow` is how fast each body loses blood.
    pub fn advance(
        &mut self,
        frames: &[Frame; 2],
        (swords, makes): ([Mat4; 2], [&'static Make; 2]),
        flow: [f32; 2],
        dt: f32,
        floor: &Footing,
    ) {
        for (peak, flow) in self.peak.iter_mut().zip(flow) {
            *peak = peak.max(flow);
        }
        let Some(line) = self.line.as_mut().filter(|_| self.stained) else {
            return;
        };
        let line = line.get_mut();
        if !std::mem::replace(&mut self.placed, true) {
            line.tell(Event::Room(Box::new(floor.clone())));
        }
        for (actor, frame) in frames.iter().enumerate() {
            self.bodies.set(actor, frame);
        }
        let left = |i: usize| match self.peak[i] {
            0. => 1.,
            peak => flow[i] / peak,
        };
        self.clock += f64::from(dt);
        line.tell(Event::Tick(Box::new(Tick {
            bodies: self.bodies.clone(),
            swords,
            makes,
            pressure: [left(0), left(1)],
            dt,
        })));
    }

    /// Draw the drops where they were `behind` seconds ago, and hand every
    /// changed stain to the picture. Stains are one picture late.
    pub fn apply(&self, pose: &mut Pose, slots: &[usize], behind: f32) {
        let line = self.line.as_ref().filter(|_| self.stained);
        let mut line = line.map(|line| line.borrow_mut());
        if let Some(line) = &mut line {
            line.turn(false, false);
        }
        for (i, part) in slots.iter().enumerate() {
            pose.transforms[*part] = line
                .as_ref()
                .and_then(|line| line.shown.drops[i].map(|drop| (drop, line.shown.clock)))
                .map_or_else(
                    || STOWED.matrix(),
                    |(drop, clock)| drop.transform(behind - (self.clock - clock) as f32),
                );
        }
        pose.marks = line.map(|line| line.marks.clone());
    }

    pub fn report(&self) -> serde_json::Value {
        let Some(line) = self.line.as_ref().filter(|_| self.stained) else {
            return serde_json::json!({});
        };
        let mut line = line.borrow_mut();
        line.settle();
        let [wounds, beads, wet, pages, tiles, landed] = line.shown.gauge;
        let [pictures, work, worst, wait, longest] = line.work;
        let each = 1. / pictures.max(1.);
        serde_json::json!({"wounds":wounds,"beads":beads,"wet_cells":wet,"pages":pages,
            "ground_tiles":tiles,"landed":landed,"microlitres":line.shown.balance,
            "thread_ms":{"mean":work*each,"worst":worst},
            "waited_ms":{"mean":wait*each,"worst":longest}})
    }
}
