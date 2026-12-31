//! Everything a sword can meet during one step. Both blades advance through
//! the same short parts, so a guard stops a cut only where it stands in the
//! way, and a body only by what the edge has to go through.
use super::{
    Blade, Did, Duel, Fighter, Footing, Frame, Intent,
    anatomy::Anatomy,
    arm::{Blow, Drive},
    armour, clash,
    cut::{self, Contact},
    flesh::Flesh,
    news::Shock,
    response::Site,
    sword::Span,
    wound::{self, Hit, Wound},
};
use crate::sound::Blow as Ring;
use glam::{Quat, Vec3};
use serde_json::json;

/// The two blades against each other, since they last came clear.
#[derive(Default)]
pub(super) struct Bind {
    apart: f32,
    impulse: f32,
    point: Vec3,
    told: bool,
}

/// A blow stopped by the other blade takes at least this much momentum.
const PARRY: f32 = 0.9;

/// With so much momentum two blades meet as hard as they can, and with so many
/// joules a blow does.
const HARD: f32 = 4.;
const HEAVY: f32 = 40.;
/// Joules that put a man off his own stroke.
const UNSETTLE: f32 = 4.;

/// What one body has been handed during the step.
#[derive(Clone, Copy, Default)]
struct Shove {
    impulse: Vec3,
    moment: Vec3,
}

impl Duel {
    pub(super) fn record(&mut self, event: serde_json::Value) {
        const EVENTS: usize = 256;
        if self.history.len() == EVENTS {
            self.history.pop_front();
        }
        self.history.push_back(event);
    }

    /// Move both swords through the step against the scenery, each other and
    /// both bodies. `frames` hold where the bodies will stand at its end.
    pub(super) fn contend(
        &mut self,
        frames: &[Frame; 2],
        intents: &[Intent; 2],
        floor: &Footing,
        dt: f32,
    ) {
        let now = self.fighters.each_ref().map(|f| f.sword.blade());
        let quick = self.fighters.each_ref().map(|f| f.clock(dt));
        let ahead: [Blade; 2] = std::array::from_fn(|i| self.fighters[i].sword.ahead(quick[i]));
        let mut near = std::mem::take(&mut self.near);
        let mut travel = 0f32;
        for (i, bodies) in near.iter_mut().enumerate() {
            for (k, near) in bodies.iter_mut().enumerate() {
                near.clear();
                let target = &self.fighters[k];
                let sword = &self.fighters[i].sword;
                // A held blade cannot turn on the hand that holds it.
                if let Some(last) = &target.last
                    && dt > 0.
                    && sword.moving()
                    && (i != k || !sword.held())
                {
                    let blades = [now[i], ahead[i]];
                    let far = cut::reach(&target.anatomy, blades, [last, &frames[k]], near);
                    travel = travel.max(far);
                }
            }
        }
        let crossing = self.fighters.iter().all(|f| f.sword.moving());
        if crossing {
            travel = travel.max(clash::reach(now, ahead));
        }
        let parts = cut::parts(travel);
        let [a, b] = &mut self.fighters;
        let spans: [Option<Span>; 2] = [
            open(a, &intents[0], quick[0], parts),
            open(b, &intents[1], quick[1], parts),
        ];
        let mut shoves = [Shove::default(); 2];
        for part in 0..parts {
            for (i, span) in spans.iter().enumerate() {
                if let Some(span) = span {
                    let f = &mut self.fighters[i];
                    let mut drive = drive(&intents[i], &mut f.muscles);
                    let met = self.bind.apart < 0.05 || f.touch.iter().any(Contact::engaged);
                    if let Some(drive) = &mut drive {
                        drive.blow = f.blow.take();
                    }
                    if let Some(drive) = drive.as_mut().filter(|_| met) {
                        // Nobody forces a blade that will not move.
                        // A man who stands in his guard holds on longer.
                        let give = if intents[i].sample.covering {
                            0.45
                        } else {
                            0.93
                        };
                        let slack = ((f.sword.strain() - 0.12) / 0.42).clamp(0., 1.);
                        drive.strength = drive.strength.map(|s| s * (1. - give * slack));
                    }
                    f.sword.part(span, drive.as_mut(), [0.; 4], part, floor);
                }
            }
            let [a, b] = &mut self.fighters;
            let h = dt / parts as f32;
            if crossing && let Some(c) = clash::touch(a.sword.blade(), b.sword.blade()) {
                self.bind.impulse += a.sword.meet(&mut b.sword, c.point, c.normal);
                self.bind.point = c.point;
                self.bind.apart = 0.;
            } else {
                self.bind.apart += h;
            }
            let t = (part + 1) as f32 / parts as f32;
            for (i, bodies) in near.iter().enumerate() {
                let (dt, h) = (quick[i], quick[i] / parts as f32);
                for (k, near) in bodies.iter().enumerate() {
                    if near.is_empty() && !self.fighters[i].touch[k].engaged() {
                        self.fighters[i].touch[k].clear(h);
                        continue;
                    }
                    let (own, other) = pair(&mut self.fighters, i);
                    let loose = !own.sword.held();
                    let Fighter {
                        sword,
                        touch,
                        anatomy,
                        ..
                    } = own;
                    let anatomy: &mut Anatomy = if i == k { anatomy } else { &mut other.anatomy };
                    let Some(body) = sword.body() else {
                        touch[k].away(anatomy, h);
                        continue;
                    };
                    let given = touch[k].press(body, anatomy, near, t, dt, h, loose);
                    if let Some((point, impulse, joint)) = given {
                        self.fighters[k].feel(point, impulse, joint);
                        shoves[k].impulse += impulse;
                        shoves[k].moment += point * impulse.length();
                    }
                }
            }
        }
        for (f, span) in self.fighters.iter_mut().zip(spans) {
            if let Some(span) = span {
                f.sword.close(span);
            }
        }
        self.near = near;
        for (f, shove) in self.fighters.iter_mut().zip(shoves) {
            f.support.knock(shove.impulse, f.burden);
        }
    }

    /// What this step's contacts mean for the men behind the blades.
    pub(super) fn settle(
        &mut self,
        old: [Blade; 2],
        frames: &[Frame; 2],
        intents: &[Intent; 2],
        floor: &Footing,
    ) {
        for (i, intent) in intents.iter().enumerate() {
            let f = &mut self.fighters[i];
            let blade = f.sword.blade();
            if f.last.is_some() && intent.sample.effort > 0. && blade.blocked(old[i], floor) {
                f.sword.stop_at(
                    blade.tip,
                    (old[i].tip - blade.tip).normalize_or_zero(),
                    0.10,
                );
                f.stop(intent.sample.pose, 0.35);
                self.cue = ("Obstructed", 0.45);
                self.record(json!({"kind":"obstruction","by":i,"time":self.time()}));
            }
        }
        if self.bind.apart > 0.08 {
            self.bind = super::impact::Bind {
                apart: self.bind.apart,
                ..Default::default()
            };
        } else if !self.bind.told && self.bind.impulse > PARRY {
            self.bind.told = true;
            let attack = intents.each_ref().map(|m| m.sample.effort > 0.);
            for i in 0..2 {
                if attack[i] {
                    self.fighters[i].stop(intents[i].sample.pose, 0.39);
                    self.fighters[1 - i].parries += 1;
                    self.cue = ("Parried", 0.60);
                }
            }
            let Bind { impulse, point, .. } = self.bind;
            let blunt = |f: &Fighter| f.sword.make.is_blunt();
            let sound = if self.fighters.iter().any(blunt) {
                Ring::Sticks
            } else {
                Ring::Blades
            };
            self.rang = Some((sound, point));
            // The nearer blade says which way the other one came.
            let from = usize::from(attack[0]);
            let way = self.fighters[1 - from].sword.blade().tip - old[1 - from].tip;
            self.shakes(Shock {
                way: way.normalize_or_zero(),
                force: (impulse / HARD).min(1.) * 0.7,
                got: attack[1],
                steel: true,
            });
            self.record(json!({"kind":"parry","time":self.time(),"impulse":impulse,"point":point.to_array()}));
        }
        for i in 0..2 {
            for (k, frame) in frames.iter().enumerate() {
                let hits = self.fighters[i].touch[k].finish();
                self.strike(i, k, &hits, intents, frame);
            }
            let target = self.fighters[i].stuck.as_ref().map(|stuck| stuck.target);
            if let Some(target) = target {
                self.fighters[i].frees_the_blade(&frames[target], intents[i].sample.pose);
            }
        }
    }

    /// One blow, with an entry for every part of the body that it opened.
    fn strike(
        &mut self,
        owner: usize,
        target: usize,
        hits: &[Hit],
        intents: &[Intent; 2],
        frame: &Frame,
    ) {
        let Some(&worst) = hits.iter().find(|h| !h.again).or(hits.first()) else {
            return;
        };
        let joules: f32 = hits.iter().map(|h| h.joules).sum();
        let mut off = false;
        let blunt = self.fighters[owner].sword.make.is_blunt();
        if blunt {
            // After the bout nothing counts any more.
            if self.fighters[owner].has_done() {
                return;
            }
            (self.fighters[target].response).knocked(worst.joint, joules);
        } else {
            for &hit in hits {
                off |= self.open_wound(owner, target, hit, frame);
            }
        }
        let parts: Vec<_> = hits.iter().map(|h| (h.joint, h.joules)).collect();
        let quick = self.fighters[owner].clock(1.);
        let time = (self.time() - worst.age / quick).max(0.);
        if worst.again {
            self.record(
                json!({"time":time,"kind":"deeper","by":owner,"target":target,
                "joint":worst.joint,"joules":joules,"parts":parts,"seconds":worst.age}),
            );
            return;
        }
        let sound = if worst.cuts() {
            Ring::Cut
        } else {
            armour::sounds(worst.held)
        };
        self.rang = Some((sound, worst.point));
        if owner != target {
            let [by, to] = [owner, target].map(|place| self.who[place]);
            self.fighters[target].struck_by = Some(by);
            let did = if worst.cuts() {
                Did::Wounded
            } else {
                Did::Struck
            };
            self.tell(by, to, did);
        }
        if owner == 0 || target == 0 {
            self.shakes(Shock {
                way: worst.velocity.normalize_or_zero(),
                force: (0.25 + joules / HEAVY).min(1.),
                got: target == 0,
                steel: false,
            });
        }
        let f = &mut self.fighters[target];
        f.gives(worst.velocity, joules);
        if !f.response.down() && joules > UNSETTLE {
            f.stop(intents[target].sample.pose, f.response.stagger + 0.10);
        }
        // Bind and world directions differ only by the joint that was cut.
        let out = -(frame.joint(worst.joint).rotation * worst.inward);
        let a = &mut self.fighters[owner];
        let loose = !a.sword.held();
        a.contacts += 1;
        // He follows through. Only a blade that will not go on is drawn out.
        if !loose && !off && a.touch[target].engaged() {
            a.stroke.slices();
            let bone = frame.joint(worst.joint).rotation.conjugate();
            a.stuck = Some(Stuck {
                target,
                joint: worst.joint,
                out: bone * out * (worst.depth + 0.03),
                still: 0.,
                tip: None,
            });
        }
        self.record(json!({"time":time, "kind":"contact", "by":owner,"target":target,
            "loose":loose,"cut":worst.cuts(),"point":worst.point.to_array(),"velocity":worst.velocity.to_array(),
            "blade_fraction":worst.along,"energy":(joules / 30.).min(1.2),"joules":joules,"parts":parts,
            "layers":worst.layers,"joint":worst.joint,"seconds":worst.age,"armour":worst.held}));
        let stopped = armour::cue(worst.held).filter(|_| !worst.cuts());
        self.cue = (
            match (owner, target, worst.cuts()) {
                (0, 0, _) => "Struck by your own blade",
                (_, 0, _) => stopped.unwrap_or("Struck"),
                _ if blunt => stopped.unwrap_or("A hit"),
                (_, _, true) => "Cut",
                _ => stopped.unwrap_or("Glancing blow"),
            },
            0.7,
        );
    }

    /// Take a limb off with all that goes with it: what a blade could still
    /// meet there, the way that blood runs and the sword in its hand.
    pub(super) fn sever(&mut self, man: usize, joint: usize, plane: [Vec3; 2], push: Vec3) {
        let room = self.room(man);
        let f = &mut self.fighters[man];
        let held = f.sword.held();
        let Some(lost) = (self.flesh).sever(self.who[man], joint, plane, push, held) else {
            return;
        };
        f.anatomy.lose(&lost);
        if held && lost.armed() {
            f.sword.leave();
        }
        self.effects.lose(room, lost);
    }

    /// Take a limb off where the edge went through, or let its bone give way.
    pub(super) fn part(&mut self, man: usize, site: Site, wound: Wound, off: bool, blow: Vec3) {
        let joint = site.joint(wound.joint);
        if off {
            let plane = [wound.entry, wound.along.cross(wound.inward)];
            // The blade is lighter than the limb and passes on little speed.
            self.sever(man, joint, plane, blow * 0.08);
            let stump = (Flesh::bone(joint), wound.entry);
            let f = &mut self.fighters[man];
            if let Some(fall) = &mut f.fall {
                fall.lose(stump.0, stump.1);
            }
            f.stumps.push(stump);
        } else {
            let point = wound.entry + wound.inward * wound.depth;
            let turn = Flesh::yielding(joint, wound.inward, 24.);
            let man = self.who[man];
            self.flesh.fracture(man, joint, point, turn, false);
        }
    }

    /// Blood can fly at anybody who has room for it.
    pub(super) fn mark_all(&mut self) {
        for who in self.rooms.into_iter().flatten() {
            self.marked[who] = true;
        }
    }

    /// Blood, injury and the record of one opening, new or deeper. Says
    /// whether it took a limb off.
    fn open_wound(&mut self, owner: usize, target: usize, hit: Hit, frame: &Frame) -> bool {
        let sword = &self.fighters[owner].sword;
        let sword = (sword.transform(), sword.make);
        let rooms = [owner, target].map(|place| self.room(place));
        (self.effects).contact(Some(rooms[0]), rooms[1], hit, frame, sword);
        if hit.cuts() {
            self.mark_all();
        }
        let now = self.time();
        let f = &mut self.fighters[target];
        let change = f.response.hit(hit, &f.anatomy);
        let wound = hit.wound(now);
        if hit.again {
            wound::deepen(&mut f.wounds, wound);
        } else if hit.cuts() {
            wound::keep(&mut f.wounds, wound);
        }
        if let Some((site, off)) = change {
            self.part(target, site, wound, off, hit.velocity);
            let kind = if off { "severed" } else { "broken" };
            self.record(
                json!({"kind":kind,"time":now,"target":target,"limb":site.name(),
                "index":site.index(),"joint":hit.joint,"entry":hit.entry.to_array()}),
            );
        }
        let f = &mut self.fighters[target];
        if f.response.disarmed() {
            f.sword.drop();
            f.stroke.cancel_input();
        }
        change.is_some_and(|(_, off)| off)
    }
}

/// A blade in somebody that is slower than this for so long will not come
/// through, in metres and seconds. Then he draws it out in this time.
const STICKS: (f32, f32) = (1.6, 0.05);
const DRAWS_OUT: f32 = 0.30;

/// A blade in somebody. The way out of the wound and the place of the point
/// go along with the joint that it is in.
pub(super) struct Stuck {
    target: usize,
    joint: usize,
    out: Vec3,
    /// Seconds for which it has hardly moved in there.
    still: f32,
    tip: Option<Vec3>,
}

impl Fighter {
    /// Draw the blade out of somebody if it does not go on through him.
    fn frees_the_blade(&mut self, other: &Frame, pose: crate::people::Guard) {
        // He holds it, so it goes by the clock of his arm.
        let step = self.clock(super::STEP);
        let Some(stuck) = &mut self.stuck else {
            return;
        };
        if !self.touch[stuck.target].engaged() || !self.sword.held() {
            self.stuck = None;
            return;
        }
        let bone = other.joint(stuck.joint);
        let tip = bone.rotation.conjugate() * (self.sword.blade().tip - bone.offset);
        let last = stuck.tip.replace(tip);
        if last.is_some_and(|last| tip.distance(last) < STICKS.0 * step) {
            stuck.still += step;
        } else {
            stuck.still = 0.;
        }
        if stuck.still < STICKS.1 {
            return;
        }
        let out = bone.rotation * stuck.out;
        self.stuck = None;
        if let Some(last) = &self.last {
            let held = self.walk.guard(last, self.sword.placement(), pose);
            let turn = last.facing.unwrap_or(Quat::IDENTITY).conjugate();
            self.stroke.withdraw(held, turn * out, DRAWS_OUT);
            self.goes_on_from_here();
        }
    }

    /// Keep what struck his sword arm until the arm next moves.
    fn feel(&mut self, point: Vec3, impulse: Vec3, joint: usize) {
        let joints = match joint {
            6 => 3,
            7 => 5,
            8 | 21..=35 => 7,
            _ => return,
        };
        let old = self.blow.map_or(Vec3::ZERO, |b| b.impulse);
        self.blow = Some(Blow {
            point,
            impulse: old + impulse,
            joints,
        });
    }
}

fn pair(fighters: &mut [Fighter; 2], i: usize) -> (&mut Fighter, &mut Fighter) {
    let [a, b] = fighters;
    if i == 0 { (a, b) } else { (b, a) }
}

fn drive<'a>(intent: &'a Intent, arm: &'a mut super::arm::Arm) -> Option<Drive<'a>> {
    intent.command.as_ref().map(|target| Drive {
        target,
        arm,
        strength: intent.strength,
        blow: None,
        second: intent.second,
    })
}

impl Fighter {
    /// One step of a sword that can meet nothing but the ground.
    pub(super) fn swings_alone(&mut self, intent: &Intent, floor: &Footing, dt: f32) {
        let parts = cut::parts(0.);
        let Some(span) = open(self, intent, self.clock(dt), parts) else {
            return;
        };
        for part in 0..parts {
            let mut drive = drive(intent, &mut self.muscles);
            (self.sword).part(&span, drive.as_mut(), [0.; 4], part, floor);
        }
        self.sword.close(span);
    }
}

fn open(f: &mut Fighter, intent: &Intent, dt: f32, parts: usize) -> Option<Span> {
    let mut drive = drive(intent, &mut f.muscles);
    f.sword.open(drive.as_mut(), None, dt, parts)
}
