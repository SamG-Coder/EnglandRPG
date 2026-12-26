//! What the pond does with him, besides carrying him (`viewer::swim`). It puts
//! out his torch, spoils his bread and soaks his clothes. It answers his arms
//! and legs with waves, drops and sounds, and whoever stays under it for too
//! long is dead.
use super::*;
use crate::{
    parish::{FIRE, Skill},
    people::Walk,
    renderer::Ripples,
    sound::Blow,
    viewer::swim::{HANDS_FULL, Means, Swimmer},
};
use drops::{Chance, Drops};
use glam::Vec4;
use std::sync::Arc;
use waves::{Part, Waves};

mod drops;
mod waves;

/// Somebody with a horse stays where that can stand, in metres of water.
const HORSE: f32 = 0.3;
/// So far up from his soles he is wet when he swims, and when he has been
/// under.
const NECK: f32 = 1.53;
const HAIR: f32 = 1.95;
/// The parish counts what it trains. Swimming makes strong as well.
const LEARNS: [(Skill, f32); 2] = [(Skill::Swimming, 1.), (Skill::Strength, 0.25)];
/// He is dry sooner so near to a hearth, in metres.
const WARM: f32 = 2.6;
/// Seconds from his last breath until it begins to be dark, and until it is.
const LASTS: [f32; 2] = [3.2, 5.];
/// Breath at which he begins to feel it.
const SHORT: f32 = 0.28;
/// What is left of his air when he feels that he has to get out.
const CHOKING: f32 = 0.7;
/// He drips for about so many seconds, and with so many drops a second at
/// first.
const DRIPS: f32 = 14.;
const POURS: f32 = 26.;
/// Something breaks the surface with a splash if it is as fast as this, in
/// metres a second.
const BREAKS: f32 = 0.75;
/// He beats foam into the water with what is faster than this, and no deeper
/// under it, in metres.
const FOAMS: f32 = 0.6;
const AIRY: f32 = 0.2;
const FROTHS: f32 = 4.8;
/// In so much water, in metres, his feet make no sound on the ground.
const WET: f32 = 0.12;
/// A foot that is as fast as this under water is on its way.
const STEPS: f32 = 0.55;

const DEEP: &str = "You cannot stand here     /     W   Swim     S   Stay where you are";
const WEARY: &str = "Your arms are getting heavy. Get back to the bank";
const DRAGGED: &str = "The iron pulls you under. Turn back";
const CHOKES: &str = "You need air. Walk back to the bank along the bottom";
const FULL: &str = "You need both hands to go any deeper";

/// What he has been told since he went in.
#[derive(Clone, Copy, Default)]
struct Told {
    deep: bool,
    weary: bool,
    dragged: bool,
    chokes: bool,
    full: bool,
}

#[derive(Default)]
pub(super) struct Swim {
    man: Option<Arc<Walk>>,
    hearths: Vec<Vec3>,
    chance: Chance,
    surface: Surface,
    told: Told,
    /// He was so deep in the water in the last picture that he swam.
    swam: bool,
    /// Seconds since he has come out, and the next drop from him.
    out: f32,
    drip: f32,
    /// Seconds since he has drowned.
    gone: f32,
    /// He is to begin anew with all his breath.
    anew: bool,
}

/// How the water answers whoever is in it: with waves and foam, with what flies
/// up from it, and with sounds.
#[derive(Default)]
pub(in crate::viewer) struct Surface {
    waves: Waves,
    drops: Drops,
    pub ripples: Option<Ripples>,
    parts: Vec<Part>,
    /// He was in it in the last picture. Where he was in his stroke, and which
    /// of his feet were on their way.
    pub wet: bool,
    stroke: f32,
    treads: f32,
    steps: [bool; 2],
    struck: Option<(Blow, Vec3, f32)>,
}

/// Whether something that goes on and comes round has just passed this share
/// of its round.
fn passes(from: f32, to: f32, share: f32) -> bool {
    (from - share).floor() < (to - share).floor()
}

impl Swim {
    pub fn settle(&mut self, scene: &Scene) {
        self.man = scene.actors.first().map(|man| man.walk.clone());
        let fires = scene.hearths().iter();
        self.hearths = fires.map(|f| Vec3::new(f[0], f[1], f[2])).collect();
    }

    /// It is another day, on which nothing of this has happened.
    pub fn forget(&mut self) {
        let (man, hearths) = (self.man.take(), std::mem::take(&mut self.hearths));
        *self = Self {
            man,
            hearths,
            anew: true,
            ..Self::default()
        };
    }

    pub fn has_drowned(&self) -> bool {
        self.gone > 0.
    }

    pub fn dark(&self) -> f32 {
        let [from, to] = LASTS;
        ((self.gone - from) / (to - from)).clamp(0., 1.)
    }

    /// His feet make no sound on the ground.
    pub fn wades(&self) -> bool {
        self.surface.wet
    }

    pub fn heard(&mut self, ears: scene::Camera) -> Option<Strike> {
        self.surface.heard(ears)
    }

    /// What the water has to know of him.
    fn means(now: &Now, bout: &Bout) -> Means {
        let man = &now.parish.man;
        let armed = bout.duel.on_guard() || !bout.duel.bare();
        Means {
            weight: man.sinks(now.kinds),
            cloth: man.drags(),
            skill: man.skills.grown(Skill::Swimming),
            vigour: man.body.vigour(),
            deepest: if now.parish.mounted.is_some() || now.parish.rope.is_some() {
                HORSE
            } else if armed || now.loaded() || pack::full(now.parish).is_some() {
                HANDS_FULL
            } else {
                f32::INFINITY
            },
        }
    }

    /// The water gets at everything that he has on him.
    fn soaks(&mut self, now: &mut Now, swimmer: &Swimmer) {
        let how = swimmer.how();
        if how.depth > 0.05 {
            let to = if swimmer.is_under() || how.sunk > 0.05 {
                HAIR
            } else if how.afloat > 0.5 {
                NECK
            } else {
                how.depth.min(NECK)
            };
            now.parish.man.soaks(to);
        } else if (self.hearths.iter()).any(|it| it.distance(now.view.eye) < WARM) {
            now.parish.man.dries((FIRE - 1.) * now.passed);
        }
        if how.afloat < 0.4 && !swimmer.is_under() {
            self.swam = false;
            return;
        }
        now.parish.man.put_away();
        if let Some(mut torch) = now.parish.man.torch.take() {
            if std::mem::take(&mut torch.lit) {
                now.say("The water puts out your light");
            }
            now.parish.man.carry(torch);
        }
        if !std::mem::replace(&mut self.swam, true) && now.parish.man.spoils() > 0 {
            now.say("The water has spoiled your bread");
        }
        if !swimmer.has_drowned() {
            let share = 0.5 + 0.5 * how.ahead;
            let learns = LEARNS.map(|(skill, by)| (skill, by * share));
            now.parish.trains(&learns, now.passed);
        }
    }

    /// He hears once what he has to know.
    fn tells(&mut self, now: &mut Now, swimmer: &Swimmer) {
        if swimmer.how().depth <= 0. {
            self.told = Told {
                deep: self.told.deep,
                ..Told::default()
            };
            return;
        }
        let held = swimmer.means.deepest <= HANDS_FULL;
        let told = &mut self.told;
        let all = [
            (&mut told.dragged, swimmer.is_dragged(), DRAGGED, 1.05),
            (&mut told.chokes, swimmer.air < CHOKING, CHOKES, 0.),
            (&mut told.full, held, FULL, swimmer.means.deepest - 0.06),
            (&mut told.weary, swimmer.breath < SHORT, WEARY, 1.),
            (&mut told.deep, swimmer.floats(), DEEP, 1.),
        ];
        let line = all.into_iter().find_map(|(told, is, line, from)| {
            let due = is && swimmer.how().depth > from && !std::mem::replace(told, true);
            due.then_some(line)
        });
        if let Some(line) = line {
            now.say(line);
        }
    }

    /// The surface answers whatever of him moves near it.
    fn stirs(&mut self, now: &Now, swimmer: &Swimmer, frame: &Frame) {
        let Some(man) = &self.man else {
            self.surface.wet = swimmer.how().depth > WET;
            return;
        };
        let parts = man.parts(frame);
        let (eye, dt) = (now.view.eye, now.dt);
        let Some(level) = self.surface.stirs(now.floor, eye, parts, swimmer, dt) else {
            return;
        };
        self.runs_off(now, level);
        self.surface.settles(now.floor, eye, level, dt);
    }

    /// Water runs down from whatever of him is out of it.
    fn runs_off(&mut self, now: &Now, level: f32) {
        let wet = now.parish.man.wet;
        self.out = if self.surface.wet {
            0.
        } else {
            self.out + now.dt
        };
        let Some(wet) = wet.filter(|_| self.out < 6. * DRIPS) else {
            return;
        };
        let much = (wet.to / NECK).min(1.) * (-self.out / DRIPS).exp();
        self.drip += much * POURS * now.dt;
        while self.drip >= 1. {
            self.drip -= 1.;
            let [which, aside, along] = std::array::from_fn(|_| self.chance.next());
            let which = (which * self.surface.parts.len() as f32) as usize;
            let Some((at, r)) = self.surface.parts.get(which).copied() else {
                return;
            };
            let from = at + Vec3::new((aside - 0.5) * r, (along - 0.5) * r, -0.9 * r);
            let feet = now.view.eye.z - 1.6;
            if from.z > level + 0.03 && from.z - feet < wet.to {
                self.surface.drops.drip(from);
                if aside < 0.3 {
                    self.surface
                        .sounds(Blow::Drip, from, 0.10 + 0.2 * along * much);
                }
            }
        }
    }
}

impl Surface {
    pub fn heard(&mut self, ears: scene::Camera) -> Option<Strike> {
        let (blow, at, loud) = self.struck.take()?;
        let (near, side) = labour::from(at, ears);
        let near = near * loud;
        Some(Strike { blow, near, side })
    }

    /// Of two sounds in one picture he hears the louder one.
    fn sounds(&mut self, blow: Blow, at: Vec3, loud: f32) {
        if self.struck.is_none_or(|it| it.2 < loud) {
            self.struck = Some((blow, at, loud.min(1.2)));
        }
    }

    /// It answers whatever of him moves near it. `parts` are those of him in
    /// the order of `Walk::parts`. Returns how high the water stands, if there
    /// is any in this place.
    pub fn stirs(
        &mut self,
        floor: &Footing,
        eye: Vec3,
        parts: Vec<Part>,
        swimmer: &Swimmer,
        dt: f32,
    ) -> Option<f32> {
        let how = *swimmer.how();
        self.wet = how.depth > WET;
        let pond = floor.pond()?;
        // Far below him if there is no water round about.
        let level = pond.level(eye.truncate()).unwrap_or(f32::MIN);
        let near = Self::near(floor, eye, level);
        let last = std::mem::replace(&mut self.parts, parts);
        let still = dt <= 0. || last.len() != self.parts.len() || !near;
        if !still {
            let both = last.iter().zip(&self.parts);
            let works = how.afloat * swimmer.haste().max(how.struggles);
            let moved: Vec<_> = both.map(|(was, is)| (was.0, is.0, is.1)).collect();
            for (was, is, r) in moved {
                let speed = (is - was) / dt;
                let hard = speed.length();
                let near = (1. - (level - is.z - r).max(0.) / AIRY).max(0.);
                if works * near > 0. && is.z - r < level && hard > FOAMS {
                    let much = works * near * ((hard - FOAMS) / 1.1).min(1.);
                    let more = FROTHS * much * dt;
                    self.waves.froths(is.truncate(), 0.9 * r + 0.02, more);
                }
                let [from, to] = [was, is].map(|it| it.z - level);
                let breaks = (from - 0.4 * r) * (to - 0.4 * r) < 0.;
                let dry = floor.depth(is.truncate()) <= 0.;
                if !breaks || dry || !(BREAKS..8.).contains(&hard) {
                    continue;
                }
                let strong = (hard - BREAKS) * (r / 0.05).min(2.);
                self.drops
                    .splash(is.truncate().extend(level + 0.005), speed);
                self.sounds(Blow::Splash, is, 0.16 + 0.24 * strong);
            }
            // A leg that goes through the shallows.
            for (i, foot) in [9, 16].into_iter().enumerate() {
                let pace = (self.parts[foot].0 - last[foot].0).truncate().length() / dt;
                let goes = pace > STEPS && self.parts[foot].0.z < level && how.afloat < 0.5;
                if goes && !std::mem::replace(&mut self.steps[i], goes) {
                    let deep = (how.depth / 0.8).min(1.);
                    let at = self.parts[foot].0;
                    self.sounds(
                        Blow::Wade,
                        at,
                        (0.10 + 0.14 * pace.min(3.) / 3.) * (0.6 + deep),
                    );
                }
                self.steps[i] = goes;
            }
            if how.ahead > 0.4 && how.afloat > 0.5 {
                let loud = 0.42 + 0.38 * swimmer.haste();
                let before = self.stroke;
                if passes(before, how.stroke, 0.16) {
                    self.sounds(Blow::Stroke, self.parts[0].0, loud);
                }
                if passes(before, how.stroke, 0.57) {
                    self.sounds(Blow::Stroke, self.parts[1].0, 0.8 * loud);
                }
            } else if how.afloat > 0.5 && passes(self.treads, how.treads, 0.25) {
                self.sounds(Blow::Stroke, self.parts[3].0, 0.30);
            }
        }
        (self.stroke, self.treads) = (how.stroke, how.treads);
        Some(level)
    }

    /// He is so near to the water that something of him can stir it.
    fn near(floor: &Footing, eye: Vec3, level: f32) -> bool {
        let shore = floor.pond().map(|it| it.shore(eye.truncate()));
        eye.z - level < 3. && shore.is_some_and(|it| it > -4.)
    }

    /// What has flown up falls back, and the waves go on.
    pub fn settles(&mut self, floor: &Footing, eye: Vec3, level: f32, dt: f32) {
        let Some(pond) = floor.pond() else {
            return;
        };
        let met = self
            .drops
            .advance(dt, |p| match pond.shore(p.truncate()) > 0. {
                true => pond.level(p.truncate()).unwrap_or(level),
                false => floor.ground_height(p.truncate()),
            });
        met.iter().for_each(|at| self.waves.drop(*at));
        let near = Self::near(floor, eye, level);
        let parts = if near { self.parts.clone() } else { vec![] };
        self.waves.advance(pond, parts, dt);
        self.ripples = self.waves.show();
    }

    pub fn show(&self, objects: &mut Objects) {
        self.drops.show(objects);
    }
}

impl System for Swim {
    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        let Some(bout) = now.bout.take() else {
            return Ok(());
        };
        if std::mem::take(&mut self.anew) {
            bout.swim.revive();
        }
        bout.swim.means = Self::means(now, bout);
        self.soaks(now, &bout.swim);
        self.tells(now, &bout.swim);
        if let Some(frame) = frames.first() {
            self.stirs(now, &bout.swim, frame);
        }
        self.gone = if bout.swim.has_drowned() {
            self.gone + now.dt.max(1e-3)
        } else {
            0.
        };
        now.bout = Some(bout);
        Ok(())
    }

    fn show(&self, parish: &Parish, objects: &mut Objects, pose: &mut Pose) {
        pose.ripples.clone_from(&self.surface.ripples);
        pose.soaked = (parish.man.wet).map_or(Vec4::ZERO, |it| Vec4::new(it.to, it.share, 0., 0.));
        self.surface.show(objects);
    }
}

impl Living {
    /// He has drowned, though nobody has struck him down.
    pub fn has_drowned(&self) -> bool {
        self.systems.swim.has_drowned()
    }

    /// His feet are in the water.
    pub fn wades(&self) -> bool {
        self.systems.swim.wades()
    }
}

#[cfg(test)]
mod tests;
