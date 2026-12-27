//! A night on the watch with the constable (`parish::beat`). At the south end
//! of the lane he gives him a lantern and a staff. He goes up to the north end
//! and back twice, and is paid once he has brought them back.
use super::{rest::RATE, *};
use crate::{
    parish::{self, Beat, Errand, Met, Thing},
    people::{
        Rigid, Walk,
        stroke::{Held, hold, placed, seen},
        work::{Trunk, facing, part},
    },
    sound::Blow,
};
use doors::Doors;
use glam::{Mat3, Mat4, Quat};
use rest::Approach;
use staff::{Shoulder, Staff};
use std::sync::Arc;
use strays::Strays;

mod doors;
mod staff;
mod strays;
#[cfg(test)]
mod tests;

/// Who gives him the work, the place that he has for it, and the side before
/// him there. It is `watch-south` in assets/life/places.json.
const MASTER: &str = "henry-rogerson";
const SOUTH: [Vec2; 2] = [Vec2::new(-1.4, -66.), Vec2::Y];
/// The lantern for the player stands on the ground beside him, and its grip is
/// so high above that.
const SPARE: Vec2 = Vec2::new(-1.98, -66.12);
const GRIP: f32 = 0.337;
/// The other end of the lane, and how near he has to come to each of the two,
/// in metres.
const NORTH: Vec2 = Vec2::new(14.6, 57.6);
const ENDS: [f32; 2] = [4., 8.];
/// What the day needs in this trade.
const ROUND: &str = "round";
/// Hours after the midnight before it at which the constable goes to his place
/// and at which he leaves it, and the light of the morning.
const OUT: [f64; 2] = [19.1, 28.];
const LIGHT: f64 = 5.2;
/// He walks so fast, in metres a second.
const PACE: f32 = 1.3;
/// He stands where he should if he is no farther from it, and has turned round
/// so far.
const THERE: f32 = 0.13;
const TURNED: f32 = 0.97;
/// Metres at which he looks at whoever comes, at which they can give each other
/// something, and between them while they do so.
const LOOKS: f32 = 7.;
const NEAR: f32 = 2.8;
const APART: f32 = 1.05;
/// Metres after which he has been on his way.
const AWAY: f32 = 15.;
/// While he is on his way the night goes by so much faster, up to this hour.
const HASTE: f64 = 4.;
const SLOWLY: f64 = 2.;
/// So much less of a sound is left for every metre farther away.
const FADES: f32 = 0.8;

/// Seconds until the staff has gone from one hand to the other. In between it
/// stands in the middle for a while, and both have hold of it.
const GIVES: f32 = 2.1;
const COMES: [f32; 2] = [0., 0.75];
const GOES: [f32; 2] = [1.05, 1.95];
const TAKES: [f32; 2] = [0.35, 0.90];
const LEAVES: [f32; 2] = [1.00, 1.45];
/// The lantern goes with it.
const LANTERN: f32 = 1.15;
/// Seconds until the staff lies on the ground.
const FALLS: f32 = 0.75;
/// Seconds until he has it in his hand again, and until his hand is at it.
const LIFTS: f32 = 2.3;
const STOOPS: f32 = 1.0;
/// He stands so that his hand comes to it so far above its middle, so far to
/// his right and ahead of him. Its top lies to his left, and so far ahead of
/// that, in radians.
const AT: f32 = 0.16;
const LIES: Vec2 = Vec2::new(0.15, 0.5);
const SLANT: f32 = 1.1;
/// How far his palm looks back to his feet, in radians, and how deep he bends
/// at least.
const TILT: f32 = 1.3;
const DEEP: f32 = 0.5;

/// Seconds until he has tried a door. First he leans the staff against the
/// wall, then his fist goes to the door and strikes it twice, and he takes the
/// staff again.
const TRIES: f32 = 2.9;
const LEANS: [f32; 2] = [0., 0.75];
const REACHES: [f32; 2] = [0.70, 1.10];
const HITS: [f32; 2] = [1.22, 1.58];
const COMES_BACK: [f32; 2] = [1.78, 2.15];
const TAKES_IT: [f32; 2] = [2.10, 2.85];
/// So far his fist goes back between them, and so far its middle is from the
/// door when it strikes, in metres.
const BACK: f32 = 0.09;
const KNUCKLES: f32 = 0.055;
/// His thumb is up, and his palm looks to his left and a little back. So his
/// wrist is straight when he strikes.
const FIST: [Vec3; 2] = [Vec3::Z, Vec3::new(0.94, 0.34, 0.)];
/// So many doors one tries on a round at least.
const DOORS: usize = 2;

/// What X does here. A door has the number of the first one and its own.
const TAKE: usize = 0;
const RETURN: usize = 1;
const LIFT: usize = 2;
const CALL: usize = 3;
const SEND: usize = 4;
const DOOR: usize = 5;

/// What he does with both feet on the ground.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Act {
    /// He gets lantern and staff from the constable, or gives them back.
    Gets,
    Returns,
    /// He takes the staff up from the ground.
    Lifts,
    /// He tries whether this door is shut.
    Tries(usize),
}

impl Act {
    /// The constable stands before him for it.
    fn is_with_him(self) -> bool {
        matches!(self, Self::Gets | Self::Returns)
    }
}

struct Doing {
    act: Act,
    /// Where he stands for it and looks, and how he goes there.
    to: Vec2,
    front: Vec2,
    approach: Option<Approach>,
    /// Seconds that he has been at it.
    age: f32,
}

#[derive(Default)]
pub(super) struct Watching {
    walks: Vec<Arc<Walk>>,
    doors: Doors,
    strays: Strays,
    /// He sits or lies somewhere.
    pub sits: bool,
    /// The staff in his hand, and in that of the constable.
    own: Option<Staff>,
    his: Option<Staff>,
    doing: Option<Doing>,
    /// The constable is needed at his place, and he stands there.
    open: bool,
    there: bool,
    /// The first picture has gone by.
    begun: bool,
    /// The player has been away from him since the last word.
    away: bool,
    /// The lantern that nobody has stands on the ground there.
    spare: Option<Vec3>,
    /// Where the staff is in this picture, and since when it falls.
    staff: Option<Mat4>,
    falls: Option<(Mat4, f32)>,
    brings: Vec<(String, [Vec2; 2])>,
    /// What has just come down, and where.
    struck: Option<(Blow, Vec3)>,
    /// A line that comes when the one before is over, and how long that is.
    later: Option<(String, f32)>,
    /// How far his hand is from the staff.
    #[cfg(test)]
    missed: f32,
}

/// Whether this lantern is the constable's.
fn is_his(it: &Thing) -> bool {
    it.kind == "lantern" && it.whose.as_deref() == Some(MASTER)
}

/// Whether the player still has it, or has put it down somewhere.
fn has_lantern(parish: &Parish) -> bool {
    let man = &parish.man;
    let lying = parish.lying.iter().map(|it| &it.thing);
    (man.torch.iter().chain(&man.pack).chain(lying)).any(is_his)
}

/// One that burns, with a new candle.
fn lantern() -> Thing {
    Thing {
        lit: true,
        whose: Some(MASTER.into()),
        ..Thing::new("lantern")
    }
}

/// The staff on the ground: its foot is there, and it points that way.
fn lying([x, y, way]: [f32; 3], floor: &Footing) -> Mat4 {
    let [foot, along] = [Vec2::new(x, y), Vec2::from_angle(way)];
    let high = |p: Vec2| p.extend(floor.ground_height(p) + staff::THICK);
    let [low, top] = [foot, foot + along * (staff::HIGH + staff::ABOVE)].map(high);
    let along = (top - low).normalize();
    let turn = facing(along, Vec3::Z);
    Mat4::from_rotation_translation(turn, low + along * staff::HIGH)
}

/// The staff on its way from the ground to his side. Its foot goes over the
/// ground, and its top comes up.
fn raised(down: Held, up: Held, share: f32) -> Held {
    let foot = |it: Held| it.thing.point(Vec3::NEG_Z * staff::HIGH);
    let foot = foot(down).lerp(foot(up), share);
    let rotation = down.thing.rotation.slerp(up.thing.rotation, share);
    Held {
        thing: Rigid {
            rotation,
            offset: foot + rotation * Vec3::Z * staff::HIGH,
        },
        ..up
    }
}

/// Which way it falls from there: ahead of him if there is room.
fn falls(foot: Vec2, front: Vec2, floor: &Footing) -> f32 {
    let long = staff::HIGH + staff::ABOVE;
    let way = |turn: f32| Vec2::from_angle(turn).rotate(front);
    let room = |turn: &f32| (1..=6).all(|k| floor.clear(foot + way(*turn) * long * k as f32 / 6.));
    let turns = [0., -0.5, 0.5, -1.0, -1.6, -2.2, 1.0, 3.1];
    way(turns.into_iter().find(room).unwrap_or(0.)).to_angle()
}

impl Watching {
    pub fn settle(&mut self, walks: Vec<Arc<Walk>>, floor: &mut Footing) {
        self.walks = walks;
        self.doors.settle(floor);
    }

    /// Which parts of the scene are doors that can move.
    pub fn hang(&mut self, scene: &Scene) {
        self.doors.hang(scene);
    }

    /// He goes back to a morning, and nothing of this has happened.
    pub fn anew(&mut self) {
        *self = Self {
            walks: std::mem::take(&mut self.walks),
            doors: std::mem::take(&mut self.doors),
            ..Self::default()
        };
    }

    pub fn way(&self) -> Option<Way> {
        let it = self.doing.as_ref()?;
        Some(match &it.approach {
            Some(approach) => approach.way(it.to, it.front),
            None => Way {
                to: it.to,
                front: Some(it.front),
            },
        })
    }

    /// Who has to be where from the next picture on, once.
    pub fn brings(&mut self) -> Vec<(String, [Vec2; 2])> {
        std::mem::take(&mut self.brings)
    }

    /// How much faster the night goes by.
    pub fn haste(&self, parish: &Parish) -> f64 {
        let hour = parish.now.hour();
        let early = !(SLOWLY..12.).contains(&hour);
        let round = parish.beat.out && self.away && self.doing.is_none();
        let goes = round && !self.strays.waits();
        if goes && early { HASTE } else { 1. }
    }

    pub fn heard(&mut self, ears: scene::Camera) -> Option<Strike> {
        let (blow, at) = self.struck.take()?;
        let (way, right) = (at - ears.eye, ears.forward.cross(Vec3::Z));
        let side = way.normalize_or_zero().dot(right.normalize_or_zero());
        let near = way.length().max(1.).powf(-FADES);
        Some(Strike { blow, near, side })
    }

    /// Whether the constable has to be at the south end now.
    fn is_open(&self, now: &Now) -> bool {
        let parish = &*now.parish;
        let serves = parish.follows().is_some_and(|it| it.master == MASTER);
        let day = parish.service.day.filter(|_| serves);
        let hours = day.map(|day| parish.now.since(day) / 3600.);
        let night = hours.is_some_and(|hours| (OUT[0]..OUT[1]).contains(&hours));
        let sent = (parish.errands.get(MASTER)).is_some_and(|it| it.post.is_none());
        let lives = now.cast.iter().any(|who| who == MASTER) && !parish.is_dead(MASTER);
        (night || parish.beat.out) && lives && !sent
    }

    /// He goes to his place with a light and stays there, for as long as nobody
    /// else needs him.
    fn sends(&mut self, now: &mut Now, frames: &[Frame]) {
        let open = self.is_open(now);
        let was = std::mem::replace(&mut self.open, open);
        let far = |parish: &Parish| {
            let at = parish.folk.get(MASTER).map(|it| Vec2::from(it.at));
            at.is_none_or(|at| at.distance(SOUTH[0]) > LOOKS)
        };
        if open && (!self.begun || now.passed > 180.) && far(now.parish) {
            // Nobody sees him come.
            self.brings.push((MASTER.into(), SOUTH));
        }
        self.begun = true;
        self.there = false;
        let spare = open && !has_lantern(now.parish);
        self.spare = spare.then(|| SPARE.extend(now.floor.ground_height(SPARE)));
        let light = open && now.parish.needs_light()[0];
        if light {
            let light = || Thing {
                whose: None,
                ..lantern()
            };
            let lights = &mut now.parish.lights;
            lights.entry(MASTER.into()).or_insert_with(light);
        }
        if !open {
            if was {
                let mine = |it: &Errand| it.post.is_some();
                if now.parish.errands.get(MASTER).is_some_and(mine) {
                    now.parish.errands.remove(MASTER);
                }
                let own = now.parish.folk.get(MASTER);
                if own.is_none_or(|it| !it.place.starts_with("watch-")) {
                    now.parish.lights.remove(MASTER);
                }
            }
            return;
        }
        let eye = now.view.eye;
        let to_him = eye.truncate() - SOUTH[0];
        let side = match &self.doing {
            Some(it) if it.act.is_with_him() => -it.front,
            _ if to_him.length() < LOOKS => to_him.normalize_or(SOUTH[1]),
            _ => SOUTH[1],
        };
        let looks = if to_him.length() < LOOKS {
            eye
        } else {
            let far = SOUTH[0] + 9. * side;
            far.extend(now.floor.ground_height(far) + 1.3)
        };
        let errand = Errand {
            to: SOUTH[0].into(),
            near: 0.,
            pace: PACE,
            post: Some(parish::Stand {
                faces: side.into(),
                looks: looks.into(),
                busy: false,
                touches: false,
            }),
        };
        now.parish.errands.insert(MASTER.into(), errand);
        let i = now.cast.iter().position(|who| who == MASTER);
        self.there = i.and_then(|i| frames.get(i)).is_some_and(|frame| {
            let ahead = frame.facing.map_or(Vec3::NEG_Y, |q| q * Vec3::NEG_Y);
            let turned = ahead.truncate().normalize_or_zero().dot(side) > TURNED;
            turned && frame.root.truncate().distance(SOUTH[0]) < THERE
        });
    }

    /// The constable says something, and whoever is near hears it.
    fn says(&self, line: &str, now: &mut Now) -> f32 {
        if now.view.eye.truncate().distance(SOUTH[0]) < 2. * LOOKS {
            now.tell(MASTER, line)
        } else {
            0.
        }
    }

    /// A new night begins, and whatever was left of the last one is over.
    fn begins(&mut self, now: &mut Now) {
        let serves = now.parish.follows().is_some_and(|it| it.master == MASTER);
        let night = now.parish.service.day.filter(|_| serves);
        let hour = now.parish.now.hour();
        let light = (LIGHT..OUT[0]).contains(&hour);
        // Until it is light he can still bring them back.
        let late = light || now.passed > 180. && now.parish.beat.night != night;
        if now.parish.beat.out && late {
            now.parish.beat.out = false;
            now.parish.beat.kept = true;
            self.takes_back(now);
            self.doing = None;
            now.say("Henry Rogerson has fetched his lantern and his staff");
        }
        if now.parish.beat.night != night && !now.parish.beat.out {
            let kept = now.parish.beat.kept;
            now.parish.beat = Beat {
                night,
                kept,
                ..Beat::default()
            };
        }
    }

    /// The constable's lantern goes back to him, wherever it is.
    fn takes_back(&mut self, now: &mut Now) {
        now.parish.man.torch.take_if(|it| is_his(it));
        now.parish.man.pack.retain(|it| !is_his(it));
        now.parish.lying.retain(|it| !is_his(&it.thing));
        now.parish.beat.lies = None;
        (self.own, self.falls) = (None, None);
    }

    /// He has the lantern in his hand. What was there goes into his pack.
    fn lights(&mut self, now: &mut Now) {
        let man = &mut now.parish.man;
        man.pack.retain(|it| !is_his(it));
        if let Some(old) = man.torch.replace(lantern()).filter(|it| !is_his(it)) {
            man.carry(Thing { lit: false, ..old });
        }
    }

    /// He has been round once more.
    fn counts(&mut self, now: &mut Now) {
        now.parish.beat.turned = false;
        let Ok(calling) = now.parish.on_duty() else {
            return;
        };
        let rank = now.parish.rank(calling);
        let wage = now.parish.did_task(ROUND);
        let line = if now.parish.next_task().is_some() {
            self.lights(now);
            let beat = &mut now.parish.beat;
            let doors = std::mem::take(&mut beat.tried).len();
            match (beat.gate, beat.met) {
                (Some(true), _) => "gate",
                (_, Some(Met::Sent)) => "sent",
                (_, Some(Met::Passed)) => "passed",
                _ if doors < DOORS && self.doors.can_move() => "quick",
                _ => "again",
            }
        } else if now.parish.rank(calling) > rank {
            "grown"
        } else {
            "paid"
        };
        let lasts = self.says(calling.says(line), now);
        self.later = wage.map(|wage| (trade::paid(&wage, "for the night"), lasts));
    }

    /// Where he is on his round.
    fn goes_round(&mut self, now: &mut Now) {
        let eye = now.view.eye.truncate();
        self.away |= eye.distance(SOUTH[0]) > AWAY;
        if !now.parish.beat.out {
            return;
        }
        if !now.parish.beat.turned && eye.distance(NORTH) < ENDS[1] {
            now.parish.beat.turned = true;
            now.say("This is the north end of the lane");
        }
        if now.gate.as_ref().is_some_and(|gate| gate.closed())
            && let Some(shut) = &mut now.parish.beat.gate
        {
            *shut = true;
        }
        let back = self.there && self.away && eye.distance(SOUTH[0]) < ENDS[0];
        if back && now.parish.beat.turned && self.has_more(now) {
            self.away = false;
            self.counts(now);
        }
    }

    /// Another round comes after this one.
    fn has_more(&self, now: &Now) -> bool {
        let task = now.parish.next_task().filter(|it| it.id == ROUND);
        task.is_some_and(|it| now.parish.done(&it.id) + 1 < it.times)
    }

    /// Whether he has a hand for the staff.
    fn holds(&self, now: &Now) -> bool {
        now.at_peace() && !self.sits && now.parish.man.held.is_none() && !now.parish.is_held()
    }

    /// What he could do here.
    fn wants(&self, now: &Now) -> Vec<(usize, Vec3, f32, &'static str)> {
        let out = now.parish.beat.out;
        if let Some(lies) = now.parish.beat.lies {
            let at = lying(lies, now.floor).transform_point3(Vec3::ZERO);
            return vec![(LIFT, at, 1.6, "Take up the staff")];
        }
        let mut all = vec![];
        let to_him = SOUTH[0] - now.view.eye.truncate();
        let ahead = now.view.forward.truncate().normalize_or_zero();
        let before = to_him.length() < NEAR && to_him.dot(ahead) > 0.6 * to_him.length();
        let due = !out && now.parish.next_task().is_some() || out && self.away;
        if self.there && before && due && now.parish.asked.is_none() {
            let (id, line) = if out {
                (RETURN, "Give back the lantern and the staff")
            } else {
                (TAKE, "Take the lantern and the staff")
            };
            // Rather than talk to him.
            let at = now.view.eye + 0.02 * now.view.forward;
            all.push((id, at, 1., line));
        }
        if !out {
            return all;
        }
        all.extend(self.strays.wants(now).map(|(stands, at, reach)| {
            if stands {
                let line = "Send him home       N   Let him pass";
                (SEND, at, reach, line)
            } else {
                (CALL, at, reach, "Call: Who goes there?")
            }
        }));
        let tried = |i: &usize| now.parish.beat.tried.contains(i);
        let doors = self.doors.shut().filter(|(i, _)| !tried(i));
        all.extend(doors.map(|(i, at)| {
            let at = at.extend(now.floor.ground_height(Doors::stand(i)[0]) + 1.3);
            (DOOR + i, at, NEAR, "Try whether the door is shut")
        }));
        all
    }

    /// A free place before the constable, and the way there.
    fn before(now: &Now) -> Option<(Approach, [Vec2; 2])> {
        let eye = now.view.eye;
        let straight = (eye.truncate() - SOUTH[0]).normalize_or(SOUTH[1]);
        let turns = [0., 0.4, -0.4, 0.8, -0.8, 1.3, -1.3, 1.9, -1.9];
        turns.into_iter().find_map(|turn| {
            let side = Vec2::from_angle(turn).rotate(straight);
            let to = SOUTH[0] + APART * side;
            let way = Approach::find(now.floor, eye, to)?;
            Some((way, [to, -side]))
        })
    }

    /// He goes there, does it, and is done with it.
    fn does(&mut self, now: &mut Now, frame: &Frame) {
        let Some(it) = &mut self.doing else {
            return;
        };
        if now.fights() || !now.at_peace() || self.sits {
            self.doing = None;
            return;
        }
        if let Some(approach) = &mut it.approach {
            match approach.step(it.to, it.front, now, frame) {
                Some(true) => it.approach = None,
                Some(false) => self.doing = None,
                None => {}
            }
            return;
        }
        let (act, before) = (it.act, it.age);
        // He waits until the constable has turned to him.
        if !act.is_with_him() || self.there || before > 0. {
            it.age += now.dt;
        }
        let age = it.age;
        let comes = |at: f32| before < at && at <= age;
        match act {
            Act::Gets => {
                if comes(1e-4) {
                    let what = if now.parish.beat.kept {
                        "left"
                    } else if now.parish.service.missed > 0 {
                        "away"
                    } else {
                        "first"
                    };
                    now.parish.beat.kept = false;
                    if let Some(calling) = now.parish.follows() {
                        self.says(calling.says(what), now);
                    }
                }
                if comes(LANTERN) {
                    self.lights(now);
                }
                if age >= GIVES {
                    now.parish.beat.out = true;
                    let open = now.gate.as_ref().is_some_and(|gate| gate.open());
                    now.parish.beat.gate = open.then_some(false);
                    self.own = Some(Staff::beside(frame));
                    (self.his, self.doing, self.away) = (None, None, false);
                }
            }
            Act::Returns => {
                if comes(LANTERN) {
                    now.parish.man.torch.take_if(|it| is_his(it));
                }
                if age >= GIVES {
                    let round = now.parish.beat.turned;
                    now.parish.beat.out = false;
                    self.takes_back(now);
                    (self.doing, self.away) = (None, false);
                    if round {
                        self.counts(now);
                    }
                }
            }
            Act::Lifts => {
                if let Some(lies) = now.parish.beat.lies.filter(|_| comes(1e-4)) {
                    self.falls = Some((lying(lies, now.floor), FALLS));
                }
                if comes(STOOPS) {
                    now.parish.beat.lies = None;
                }
                if age >= LIFTS {
                    self.own = Some(Staff::beside(frame));
                    self.doing = None;
                }
            }
            Act::Tries(i) => {
                if HITS.into_iter().any(comes) {
                    self.doors.shake(i);
                    self.struck = Some((Blow::Door, Doors::hand(i, now.floor)));
                }
                if comes(HITS[1]) {
                    now.parish.beat.tried.insert(i);
                    now.say("The door is shut");
                }
                if age >= TRIES {
                    self.own = Some(Staff::beside(frame));
                    self.doing = None;
                }
            }
        }
    }

    /// The staff goes from the hand of one to that of the other, who stands
    /// before him. The frames are those of the giver and of the taker.
    fn passes(&mut self, age: f32, now: &Now, frames: &mut [Frame], who: [usize; 2]) {
        let ground = |p: Vec2| now.floor.ground_height(p);
        let Some(walks) = self.walks.get(who[0]).zip(self.walks.get(who[1])) else {
            return;
        };
        let walks = [walks.0, walks.1];
        let ends = [0, 1].map(|k| {
            let frame = &frames[who[k]];
            let at = placed(frame, Staff::at_rest(walks[k], frame, ground).thing);
            let foot = at.transform_point3(Vec3::NEG_Z * staff::HIGH);
            (foot, at.transform_vector3(Vec3::Z))
        });
        let middle = 0.5 * (frames[who[0]].root + frames[who[1]].root);
        let middle = middle.truncate();
        let middle = middle.extend(ground(middle));
        let [comes, goes] = [COMES, GOES].map(|[a, b]| part(a, b, age));
        let foot = ends[0].0.lerp(middle, comes).lerp(ends[1].0, goes);
        let lift = |t: f32| 0.05 * (std::f32::consts::PI * t).sin();
        let foot = foot + Vec3::Z * (lift(comes) + lift(goes));
        let up = (ends[0].1.lerp(Vec3::Z, comes).lerp(ends[1].1, goes)).normalize();
        let shares = [
            1. - part(LEAVES[0], LEAVES[1], age),
            part(TAKES[0], TAKES[1], age),
        ];
        for k in 0..2 {
            let (i, walk, share) = (who[k], walks[k], shares[k]);
            let frame = &mut frames[i];
            let [low, high] = [foot, foot + up].map(|p| seen(frame, Rigid::moved(p)).offset);
            let held = Held {
                share,
                ..Shoulder::of(walk, frame).grasp(low, high)
            };
            if k == usize::from(age > 0.5 * (GOES[0] + COMES[1])) {
                self.staff = Some(placed(frame, held.thing));
            }
            let _missed = hold(walk, frame, Trunk::default(), [Some(held), None]);
            #[cfg(test)]
            if i == 0 && share >= 1. {
                self.missed = _missed[0];
            }
        }
    }

    /// He bends down to it, and has it beside him when he stands again.
    fn lifts(&mut self, age: f32, now: &Now, frame: &mut Frame) {
        let ground = |p: Vec2| now.floor.ground_height(p);
        let Some(walk) = self.walks.first() else {
            return;
        };
        let up = Staff::at_rest(walk, frame, ground);
        let down = self.falls.map(|(at, _)| at).or(self.staff);
        let Some(down) = down else { return };
        let (_, turn, at) = down.to_scale_rotation_translation();
        let thing = seen(
            frame,
            Rigid {
                rotation: turn,
                offset: at,
            },
        );
        let along = thing.rotation * Vec3::Z;
        let palm = Quat::from_axis_angle(along, TILT) * Vec3::NEG_Z;
        let down = Held {
            thing: Rigid {
                rotation: facing(along, palm),
                offset: thing.offset,
            },
            ..up
        };
        let share = part(STOOPS, LIFTS - 0.2, age);
        let held = Held {
            share: part(0.1, STOOPS, age),
            ..raised(down, up, share)
        };
        let trunk = Trunk {
            deep: DEEP * held.share * (1. - share),
            most: 1.35,
            ..Trunk::default()
        };
        let [_missed, _] = hold(walk, frame, trunk, [Some(held), None]);
        if age >= STOOPS {
            self.staff = Some(placed(frame, held.thing));
        }
    }

    /// He leans the staff against the wall beside a door, strikes the door
    /// with his fist, and takes the staff again.
    fn knocks(&mut self, i: usize, age: f32, now: &Now, frame: &mut Frame) {
        let ground = |p: Vec2| now.floor.ground_height(p);
        let Some(walk) = self.walks.first() else {
            return;
        };
        let own = Staff::at_rest(walk, frame, ground);
        let see = |p: Vec3| seen(frame, Rigid::moved(p)).offset;
        let [foot, top] = Doors::leans(i, now.floor).map(see);
        let during =
            |a: [f32; 2], b: [f32; 2]| part(a[0], a[1], age) * (1. - part(b[0], b[1], age));
        let leans = during(LEANS, TAKES_IT);
        let mut held = staff::between(own, Shoulder::of(walk, frame).grasp(foot, top), leans);
        // It does not scrape over the ground.
        held.thing.offset.z += 0.05 * (std::f32::consts::PI * leans).sin();
        let far = HITS.map(|hit| ((age - hit).abs() / 0.17).min(1.));
        let far = far[0].min(far[1]);
        let door = see(Doors::hand(i, now.floor));
        let fist = Held {
            thing: Rigid {
                rotation: facing(FIST[0], FIST[1]),
                offset: door + Vec3::Y * (KNUCKLES + BACK * far * (2. - far)),
            },
            at: 0.,
            share: during(REACHES, COMES_BACK),
            ..held
        };
        self.staff = Some(placed(frame, held.thing));
        let mut _missed = [0.; 2];
        for hand in [held, fist] {
            _missed = hold(walk, frame, Trunk::default(), [Some(hand), None]);
        }
        #[cfg(test)]
        {
            self.missed = if fist.share >= 1. { _missed[0] } else { 0. };
        }
    }

    /// Where the staff is now, and whoever has it holds it.
    fn staffs(&mut self, now: &mut Now, frames: &mut [Frame]) {
        let floor = &*now.floor;
        let ground = |p: Vec2| floor.ground_height(p);
        let master = now.cast.iter().position(|who| who == MASTER);
        let master = master.filter(|i| *i < frames.len());
        let doing = self.doing.as_ref().filter(|it| it.approach.is_none());
        let doing = doing.map(|it| (it.act, it.age));
        #[cfg(test)]
        {
            self.missed = 0.;
        }
        if let Some((act, age)) = doing.filter(|(act, _)| act.is_with_him())
            && let Some(i) = master
        {
            let who = if act == Act::Gets { [i, 0] } else { [0, i] };
            self.passes(age, now, frames, who);
            return;
        }
        if !now.parish.beat.out {
            self.own = None;
            let open = self.open && !now.fights();
            let Some(i) = master.filter(|_| open) else {
                (self.his, self.staff) = (None, None);
                return;
            };
            let (Some(walk), frame) = (self.walks.get(i), &mut frames[i]) else {
                return;
            };
            let his = self.his.get_or_insert_with(|| Staff::beside(frame));
            let held = his.step(walk, frame, now.dt, ground);
            self.staff = Some(placed(frame, held.thing));
            hold(walk, frame, Trunk::default(), [Some(held), None]);
            return;
        }
        self.his = None;
        match doing {
            Some((Act::Lifts, age)) => return self.lifts(age, now, &mut frames[0]),
            Some((Act::Tries(i), age)) => return self.knocks(i, age, now, &mut frames[0]),
            _ => {}
        }
        if let Some(lies) = now.parish.beat.lies {
            self.own = None;
            let rest = lying(lies, floor);
            self.staff = Some(match &mut self.falls {
                Some((from, age)) if *age < FALLS => {
                    *age += now.dt;
                    let t = (*age / FALLS).min(1.);
                    if t >= 1. {
                        self.struck = Some((Blow::Staff, rest.transform_point3(Vec3::ZERO)));
                    }
                    let share = t.powf(2.3);
                    let [a, b] = [*from, rest].map(|it| it.to_scale_rotation_translation());
                    // It turns about its foot.
                    let foot =
                        |(_, turn, at): (Vec3, Quat, Vec3)| at - turn * Vec3::Z * staff::HIGH;
                    let turn = a.1.slerp(b.1, share);
                    let foot = foot(a).lerp(foot(b), share);
                    Mat4::from_rotation_translation(turn, foot + turn * Vec3::Z * staff::HIGH)
                }
                _ => rest,
            });
            return;
        }
        let (Some(walk), frame) = (self.walks.first(), &mut frames[0]) else {
            return;
        };
        if !self.holds(now) {
            // He needs his hand for something else, and it falls.
            let rest = || placed(frame, Staff::at_rest(walk, frame, ground).thing);
            let at = self.staff.unwrap_or_else(rest);
            let foot = at.transform_point3(Vec3::NEG_Z * staff::HIGH);
            let front = frame.facing.map_or(Vec3::NEG_Y, |q| q * Vec3::NEG_Y);
            let way = falls(foot.truncate(), front.truncate(), floor);
            now.parish.beat.lies = Some([foot.x, foot.y, way]);
            self.falls = Some((at, 0.));
            (self.own, self.staff) = (None, Some(at));
            return;
        }
        let own = self.own.get_or_insert_with(|| Staff::beside(frame));
        let held = own.step(walk, frame, now.dt, ground);
        let at = placed(frame, held.thing);
        if own.set {
            let foot = at.transform_point3(Vec3::NEG_Z * staff::HIGH);
            self.struck = Some((Blow::Staff, foot));
        }
        self.staff = Some(at);
        let _missed = hold(walk, frame, Trunk::default(), [Some(held), None]);
        #[cfg(test)]
        {
            self.missed = _missed[0];
        }
    }
}

impl System for Watching {
    fn waits(&self, bound: Bound) -> bool {
        !matches!(bound, Bound::Nothing | Bound::Load)
    }

    fn offers(&self, now: &Now) -> Vec<Offer> {
        if self.doing.is_some() || !self.holds(now) {
            return vec![];
        }
        let offer = |(id, at, reach, line)| Offer {
            at,
            reach,
            line,
            id,
        };
        self.wants(now).into_iter().map(offer).collect()
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        let (act, way) = match id {
            TAKE => (Act::Gets, Self::before(now)),
            RETURN => (Act::Returns, Self::before(now)),
            CALL => {
                self.strays.called();
                now.say("You call: Who goes there?");
                return Ok(());
            }
            SEND => {
                self.strays.told(Met::Sent, now);
                return Ok(());
            }
            door @ DOOR.. => {
                let [to, front] = Doors::stand(door - DOOR);
                let way = Approach::find(now.floor, now.view.eye, to);
                (Act::Tries(door - DOOR), way.map(|way| (way, [to, front])))
            }
            _ => {
                let Some([x, y, way]) = now.parish.beat.lies else {
                    return Ok(());
                };
                let left = Vec2::from_angle(way + SLANT);
                let hand = Vec2::new(x, y) + Vec2::from_angle(way) * (staff::HIGH + AT);
                let front = -left.perp();
                let to = hand + LIES.x * left - LIES.y * front;
                let way = Approach::find(now.floor, now.view.eye, to);
                (Act::Lifts, way.map(|way| (way, [to, front])))
            }
        };
        self.doing = way.map(|(approach, [to, front])| Doing {
            act,
            to,
            front,
            approach: Some(approach),
            age: 0.,
        });
        Ok(())
    }

    /// Whoever wants to walk on does not go there.
    fn press(&mut self, key: K, now: &mut Now) -> Result<bool> {
        if matches!(key, K::KeyW | K::KeyA | K::KeyS | K::KeyD) {
            self.doing.take_if(|it| it.approach.is_some());
        }
        let lets = key == K::KeyN && matches!(self.strays.wants(now), Some((true, ..)));
        if lets {
            self.strays.told(Met::Passed, now);
        }
        Ok(lets)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        if self.walks.is_empty() {
            return Ok(());
        }
        self.begins(now);
        self.sends(now, frames);
        self.goes_round(now);
        self.brings.extend(self.strays.advance(now));
        let others: Vec<Vec2> = (frames.iter().skip(1))
            .map(|it| it.root.truncate())
            .collect();
        self.doors.advance(now, &others);
        self.does(now, &frames[0]);
        if let Some((_, left)) = &mut self.later {
            *left -= now.dt;
        }
        if let Some((line, _)) = self.later.take_if(|(_, left)| *left <= 0.) {
            now.say(line);
        }
        self.staffs(now, frames);
        Ok(())
    }

    fn show(&self, _parish: &Parish, objects: &mut Objects, pose: &mut Pose) {
        self.doors.show(pose);
        if let Some(at) = self.spare {
            // On the model +X is up, and +Z goes along the grip.
            let along = Vec2::from_angle(0.4).extend(0.);
            let turn = Mat3::from_cols(Vec3::Z, along.cross(Vec3::Z), along);
            let pose = Mat4::from_mat3_translation(turn, at + Vec3::Z * GRIP);
            objects.put("lantern", ("watching", 0), pose);
        }
        if let Some(at) = self.staff {
            objects.put("staff", ("watching", 0), at);
        }
    }

    fn keeps_him(&self) -> bool {
        (self.doing.as_ref()).is_some_and(|it| it.approach.is_none())
    }
}
