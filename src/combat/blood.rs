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
mod floor;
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

use super::{Footing, Frame, Make, Pose, STOWED, Walk, Wood, flesh::Lost, wound::Hit};
use crate::{
    people::{Region, Weights, weights},
    scene::ROOMS,
};
use anyhow::Result;
use bleed::Cut;
use carry::Bodies;
use floor::Floor;
use glam::{Mat4, Vec3};
use stage::{Blow, Man, Stage};
use std::{
    cell::RefCell,
    path::{Path, PathBuf},
    sync::Arc,
};
use worker::{Event, Line, Tick};

/// Without the fitted surfaces, as in tests of the fight alone, nobody
/// bleeds. Before the first cut there is nothing to do. Those who can bleed
/// at one time are told apart by their rooms.
#[derive(Default)]
pub(super) struct Effects {
    line: Option<RefCell<Line>>,
    bodies: Bodies,
    /// Strongest flow of each body so far. Its share is the pressure left.
    peak: [f32; ROOMS],
    /// Somebody else has had a room since the start.
    entered: bool,
    /// Seconds since the men were made, as the thread counts them.
    clock: f64,
    /// Somebody has been cut in this encounter, and the thread has the
    /// ground of it.
    stained: bool,
    placed: bool,
    /// The block that stands on it.
    wood: Option<Wood>,
}

/// One of those who can bleed, at one step of the fight.
#[derive(Clone, Copy)]
pub(super) struct Bleeds<'a> {
    pub frame: &'a Frame,
    pub sword: Mat4,
    pub make: &'static Make,
    /// How fast he loses blood.
    pub flow: f32,
}

fn skin(walks: Vec<Arc<Walk>>) -> impl Fn(usize, Vec3) -> Weights {
    move |actor, p| weights(p, &walks[actor], Region::Body, None)
}

fn read(paths: &[Option<PathBuf>], walks: &[Arc<Walk>], makes: &'static [Make]) -> Result<Stage> {
    let man = |(path, walk): (&PathBuf, &Arc<Walk>)| -> Result<Man> {
        let sheets = load::resident(path)?;
        let joint = |p| weights(p, walk, Region::Body, None).dominant();
        let reach = load::reach(&sheets[0], joint);
        Ok(Man {
            sheets: sheets.map(Arc::new),
            reach,
        })
    };
    // The light people of a crowd are read when somebody comes at them.
    let light = |path: &PathBuf| -> Result<bool> {
        let text: serde_json::Value = serde_json::from_slice(&std::fs::read(path)?)?;
        Ok(text["light"] == true)
    };
    let mut men: Vec<_> = paths.iter().map(|_| Ok(None)).collect();
    let mut crowd = vec![];
    rayon_core::scope(|scope| {
        for ((slot, path), walk) in men.iter_mut().zip(paths).zip(walks) {
            let own = path
                .as_ref()
                .map(|path| Ok::<_, anyhow::Error>((path, light(path)?)));
            crowd.push(None);
            match own.transpose() {
                Ok(Some((path, true))) => {
                    let (path, walk) = (path.clone(), walk.clone());
                    *crowd.last_mut().unwrap() = Some((path, walk));
                }
                Ok(Some((path, false))) => {
                    scope.spawn(move |_| *slot = man((path, walk)).map(Some));
                }
                Ok(None) => {}
                Err(e) => *slot = Err(e),
            }
        }
    });
    // One who cannot be read does not bleed. All the others do.
    let missing = |reason: &anyhow::Error| eprintln!("Nobody sees him bleed: {reason:#}");
    let men = (men.into_iter())
        .map(|man: Result<Option<Man>>| man.inspect_err(missing).unwrap_or_default())
        .collect();
    let later = move |who: usize| {
        let (path, walk) = crowd.get(who)?.as_ref()?;
        let read = man((path, walk));
        read.inspect_err(missing).ok()
    };
    let blade = |make: &Make| Ok(Arc::new(load::sword(make)?));
    let rack = makes.iter().map(blade).collect::<Result<_>>()?;
    Ok(Stage::new(men, rack).with(Box::new(later)))
}

impl Effects {
    /// Start to read the skin and clothes of everybody who can bleed, and
    /// every sword that they could have. Whoever cannot has no path.
    pub fn prepare(paths: &[Option<&Path>], walks: Vec<Arc<Walk>>, makes: &'static [Make]) -> Self {
        let paths: Vec<_> = paths.iter().map(|it| it.map(Path::to_path_buf)).collect();
        let copy = walks.clone();
        // Nobody bleeds in a place that is only being fetched.
        let beside = crate::beside::is_on();
        let read = move || read(&paths, &walks, makes);
        let read = move || {
            if beside {
                crate::beside::alone(read)?
            } else {
                read()
            }
        };
        let line = Line::open(read, skin(copy))
            .inspect_err(|e| eprintln!("No blood without a thread to move it: {e}"));
        Self {
            line: line.ok().map(RefCell::new),
            ..Default::default()
        }
        .begun()
    }

    /// The first two have their rooms.
    fn begun(mut self) -> Self {
        self.bodies = Bodies::default();
        self.bodies.reach(1);
        self
    }

    /// The room belongs to this man from now on. What lies on him and what
    /// lay on the one before is kept for each of them.
    pub fn enter(&mut self, room: usize, man: usize) {
        self.peak[room] = 0.;
        self.bodies.reach(room);
        self.entered = true;
        if let Some(line) = &mut self.line {
            let line = line.get_mut();
            line.tell(Event::Enter(room, man));
            // One of a crowd is read now, beside the pictures, and not at the
            // first cut.
            line.turn(false, false);
        }
    }

    /// This man has washed while nobody saw him, and bleeds no more. His next
    /// wound counts from its own strength.
    pub fn wash(&mut self, room: Option<usize>, man: usize) {
        if let Some(room) = room {
            self.peak[room] = 0.;
        }
        if let Some(line) = &mut self.line {
            line.get_mut().tell(Event::Wash(man));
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

    /// Clean everybody, their swords and the ground for another encounter. The
    /// first two have their rooms again.
    pub fn reset(&mut self) {
        if let Some(line) = &mut self.line
            && (self.stained || self.entered)
        {
            let line = line.get_mut();
            line.clear();
            // What was not begun yet never counts on that side.
            self.clock = line.shown.clock;
        }
        self.peak = [0.; ROOMS];
        (self.stained, self.placed, self.entered) = (false, false, false);
        self.wood = None;
    }

    /// A block stands there from now on, or none.
    pub fn stands(&mut self, wood: Option<Wood>) {
        (self.wood, self.placed) = (wood, false);
    }

    /// The cords of a whip lay along these lines on whoever is in this room.
    pub fn lash(&mut self, room: usize, frame: &Frame, lines: Vec<Vec<Vec3>>) {
        if let Some(line) = &mut self.line {
            self.bodies.set(room, frame);
            line.get_mut().tell(Event::Lash(room, lines));
            self.stained = true;
        }
    }

    /// So many seconds go by at once.
    pub fn dry(&mut self, seconds: f32) {
        if let Some(line) = self.line.as_mut().filter(|_| self.stained) {
            line.get_mut().tell(Event::Dry(seconds));
        }
    }

    /// One stroke has met the body of `target`, which stands as in `frame`.
    /// It was the sword of `owner`, unless something else has cut him.
    pub fn contact(
        &mut self,
        owner: Option<usize>,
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

    /// Let `dt` seconds pass for whoever is in each room.
    pub fn advance(&mut self, men: [Option<Bleeds>; ROOMS], dt: f32, floor: &Footing) {
        for (peak, man) in self.peak.iter_mut().zip(&men) {
            *peak = peak.max(man.as_ref().map_or(0., |man| man.flow));
        }
        let Some(line) = self.line.as_mut().filter(|_| self.stained) else {
            return;
        };
        let line = line.get_mut();
        if !std::mem::replace(&mut self.placed, true) {
            let ground = floor.clone();
            let wood = self.wood;
            line.tell(Event::Floor(Box::new(Floor { ground, wood })));
        }
        for (room, man) in men.iter().enumerate() {
            if let Some(man) = man {
                self.bodies.set(room, man.frame);
            }
        }
        let mut pressure = [1.; ROOMS];
        for ((left, man), peak) in pressure.iter_mut().zip(&men).zip(self.peak) {
            if let Some(man) = man.as_ref().filter(|_| peak != 0.) {
                *left = man.flow / peak;
            }
        }
        self.clock += f64::from(dt);
        line.tell(Event::Tick(Box::new(Tick {
            bodies: self.bodies.clone(),
            swords: men.map(|man| man.map_or(STOWED.matrix(), |man| man.sword)),
            makes: men.map(|man| man.map_or_else(Default::default, |man| man.make)),
            aloft: floor.aloft.clone(),
            pressure,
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

#[cfg(test)]
pub(super) fn cells(path: &Path) -> Result<[[usize; 2]; 4]> {
    Ok(load::resident(path)?.map(|sheet| [sheet.len(), sheet.bricks()]))
}
