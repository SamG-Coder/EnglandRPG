//! Over the hills there is no road for a cart. The woman whose ponies they are
//! goes ahead on foot with the first one by the rope, and he rides behind on
//! another. She follows by herself as long as he lets her, and he may take the
//! reins, get down and lead her at any time. The two in front wait for him.
use super::*;
use crate::{
    parish::{Errand, Stand},
    viewer::input::Reins,
};

/// How far along its line each of them begins: she herself, her pony and his.
const BEGIN: [f32; 3] = [9.8, 7.65, 3.4];
/// She sees so far along the way, and looks farther once she has come so near to
/// that, in metres.
const GOES_ON: [f32; 2] = [16., 5.];
/// If he is so far behind she stops, and goes on when he is so near again.
const WAITS: [f32; 2] = [13., 8.];
/// Her pony keeps so far behind her along the way, which is narrow: there is no
/// room for both beside each other between the stones.
const AFTER: f32 = 2.15;
/// His pony keeps so far behind the other one along the way, hoof to hoof, and
/// goes by so much faster for each metre more than that.
const BEHIND: f32 = 4.1;
const CLOSES: f32 = 0.8;
const FASTEST: f32 = 1.5;
/// Whoever is so near to where she stands is she.
const HERSELF: f32 = 0.35;
/// Her pony looks so many seconds ahead.
const SOON: f32 = 0.5;
/// Seconds for which she stops at a time.
const STOPS_FOR: f64 = 0.6;

pub(in super::super) struct Ponies {
    leg: &'static Leg,
    travels: Travels,
    guide: usize,
    /// Her pony, and the one that he rides.
    first: usize,
    his: usize,
    lead: Lead,
    /// Pictures until she goes by herself, for she has been put here.
    put: u8,
    /// His pony goes after the other one by herself.
    follows: bool,
    heard: Option<[u32; 2]>,
    /// How far each has come: she and he.
    gone: [f32; 2],
    waits: bool,
    waited: f32,
    said: f32,
    solid: usize,
}

impl Ponies {
    pub fn at(place: Place, cast: &[String], all: &[Horse]) -> Option<Self> {
        let number = JOURNEY.leg(place)?;
        let leg = &JOURNEY.legs[number];
        if leg.by != By::Pony {
            return None;
        }
        let guide = cast.iter().position(|who| *who == leg.guide)?;
        let who = |id: &Option<String>| {
            let id = id.as_ref()?;
            all.iter().position(|it| it.own.id == *id)
        };
        let [first, his] = [who(&leg.horse)?, who(&leg.his)?];
        Some(Self {
            leg,
            travels: Travels {
                leg: number,
                ..Travels::default()
            },
            guide,
            first,
            his,
            lead: Lead::new(first, Vec3::ZERO, [Vec2::ZERO, Vec2::Y], true),
            put: 0,
            follows: true,
            heard: None,
            gone: [-1.; 2],
            waits: false,
            waited: 0.,
            said: 0.,
            solid: all[first].solid,
        })
    }

    pub fn first(&self) -> usize {
        self.first
    }

    /// They stand on this leg where he is, on his way.
    pub fn agrees(&mut self, parish: &Parish, all: &mut [Horse], floor: &Footing) {
        let Some(own) = parish.travels.filter(|it| it.here().place == parish.place) else {
            return;
        };
        let same = (own.leg, own.home) == (self.travels.leg, self.travels.home);
        let near = (own.gone - self.gone[1]).abs() < 12.;
        self.travels = own;
        if same && near && self.gone[0] >= 0. {
            return;
        }
        let from = own.gone.max(BEGIN[2]) - BEGIN[2];
        let most = self.leg.long() - 1.;
        let at = |k: usize| self.leg.at((from + BEGIN[k]).min(most), own.home);
        let [man, way] = at(0);
        sets_down(&mut all[self.first], self.first as u32, at(1), 0., floor);
        let _ = all[self.first].wear(&["halter", "blanket"]);
        let horse = &all[self.first];
        let here = horse.at();
        let here = here.extend(floor.ground_height(here));
        self.lead = Lead::new(self.first, here, [man, way], false);
        self.gone = [from + BEGIN[0], from + BEGIN[2]];
        (self.put, self.said) = (3, self.gone[1]);
        (self.follows, self.waits, self.waited) = (true, false, 0.);
    }

    /// She has just been put here and has this side before her.
    pub fn rider(&self, cast: &[String]) -> Option<(String, [Vec2; 2])> {
        let place = self.leg.at(self.gone[0], self.travels.home);
        (self.put > 0).then(|| (cast[self.guide].clone(), place))
    }

    /// What his pony does if he leaves it to her.
    pub fn reins(&mut self, mut reins: Reins, all: &[Horse]) -> Reins {
        let heard = self.heard.replace(reins.presses).unwrap_or(reins.presses);
        let pressed = [0, 1].map(|k| reins.presses[k] != heard[k]);
        // Whoever takes the reins has them until he lets her go on.
        self.follows = (self.follows || pressed[0]) && !pressed[1] && !reins.back;
        if !self.follows || reins.way.is_some() {
            return reins;
        }
        let [before, own] = [self.first, self.his].map(|i| &all[i].strider);
        let first = self.leg.gone(before.at(), self.travels.home)[0];
        // She keeps to the path, for beside it there are stones.
        let (way, closes) = self.follows(own, first, BEHIND);
        reins.way = way.try_normalize();
        let pace = before.speed().clamp(0., self.leg.pace) + closes;
        reins.limit = Some(pace.clamp(0., FASTEST).min(reins.limit.unwrap_or(f32::MAX)));
        reins
    }

    /// The way behind whoever has come so far, for a horse that keeps so far
    /// behind.
    fn follows(&self, horse: &Strider, first: f32, behind: f32) -> (Vec2, f32) {
        let along = self.leg.gone(horse.at(), self.travels.home)[0];
        let [on, _] = self.leg.at(along + SEES, self.travels.home);
        let pace = CLOSES * (first - along - behind);
        (on - horse.at(), pace)
    }

    pub fn ends_leg(&self) -> bool {
        let long = self.leg.long();
        self.travels.next().is_some() && self.gone[0] > long - 3. && self.gone[1] > long - END
    }

    pub fn has_waited(&self) -> bool {
        self.waited > WAITED
    }

    pub fn advance(&mut self, now: &mut Now, frames: &[Frame], all: &mut [Horse], men: &[Vec2]) {
        let own = now.parish.travels.filter(|it| it.leg == self.travels.leg);
        let (Some(own), home) = (own, self.travels.home) else {
            return;
        };
        self.put = self.put.saturating_sub(1);
        let she = frames[self.guide].root;
        let who = &self.leg.guide;
        self.gone[0] = self.leg.gone(she.truncate(), home)[0];
        self.gone[1] = self.leg.gone(all[self.his].at(), home)[0];
        if let Some(it) = &mut now.parish.travels {
            (it.gone, it.up) = (self.gone[1], now.parish.mounted.is_some());
        }
        let apart = self.gone[0] - self.gone[1];
        self.waits = apart > WAITS[usize::from(self.waits)];
        let end = self.leg.long() - 1.;
        let there = self.gone[0] > end - 1.;
        self.waited = if there { self.waited + now.dt } else { 0. };
        if self.put == 0 && !there {
            if self.waits {
                let him = now.view.eye.truncate();
                now.parish.call(who, him, STOPS_FOR * hours::PACE);
            }
            let [far, near] = GOES_ON;
            let errand = now.parish.errands.get(who).copied();
            let left = errand.map(|it| self.leg.gone(it.to.into(), home)[0] - self.gone[0]);
            if left.is_none_or(|left| left < near) {
                let [to, way] = self.leg.at((self.gone[0] + far).min(end), home);
                let looks = (to + 8. * way).extend(she.z + 1.4);
                let errand = Errand {
                    to: to.into(),
                    near: 0.,
                    pace: self.leg.pace,
                    post: Some(Stand {
                        faces: way.into(),
                        looks: looks.into(),
                        busy: false,
                        touches: false,
                    }),
                };
                now.parish.errands.insert(who.clone(), errand);
            }
        }

        // Her pony goes behind her on his rope.
        let horse = &mut all[self.first];
        self.lead.feels(she.truncate(), now.dt);
        let him = body(horse.at(), horse.strider.bearing());
        let solid = std::mem::replace(&mut now.floor.moving[self.solid], neighbours::NOWHERE);
        let room = Room::new(now.floor, him, men);
        let holds = self.lead.holds(&horse.strider);
        let has = |at: Vec2, bearing: f32| room.has(at, bearing) && holds(at, bearing);
        let (way, closes) = self.follows(&horse.strider, self.gone[0], AFTER);
        let goes = self.lead.speed().min(self.leg.pace) + closes;
        let wish = Want {
            speed: goes.clamp(0., FASTEST),
            turn: TURNS * ahead(horse.strider.bearing()).angle_to(way),
        };
        // She herself goes on before him. Whatever else stands on the path, he
        // finds a way round it on his rope.
        let others: Vec<Vec2> = (men.iter().copied())
            .filter(|at| at.distance(she.truncate()) > HERSELF)
            .collect();
        let path = Room::new(now.floor, him, &others);
        let clear = |at: Vec2, bearing: f32| path.has(at, bearing) && holds(at, bearing);
        let free = wish.speed < 0.05 || horse.strider.fits(wish, SOON, clear).is_some();
        let want = if free {
            wish
        } else {
            self.lead.wants(&horse.strider, has)
        };
        let ground = |p| now.floor.ground_height(p);
        horse.strider.advance(now.dt, want, ground, has);
        now.floor.moving[self.solid] = solid;

        let quiet = now.cue.is_none() && now.passage.is_none();
        let before = std::mem::replace(&mut self.said, self.gone[1]);
        if quiet
            && own.up
            && before < self.gone[1]
            && let Some(line) = self.leg.says([before, self.gone[1]], home)
        {
            now.tell(who, line);
        }
    }

    /// Her hand is at the rope, which hangs between the two of them.
    pub fn poses(
        &mut self,
        walks: &[Arc<Walk>],
        frames: &mut [Frame],
        horse: &Horse,
        (floor, dt): (&Footing, f32),
    ) {
        let Some(halter) = horse.point("halter").filter(|_| self.put == 0) else {
            return;
        };
        let frame = &mut frames[self.guide];
        let hand = self.lead.hand(frame, halter);
        let trunk = crate::people::work::Trunk::default();
        walks[self.guide].work(frame, trunk, [Some(hand), None]);
        let ground = |p| floor.ground_height(p);
        self.lead.swings([halter, hand.at], ground, dt);
    }

    pub fn show(&self, objects: &mut Objects) {
        let pieces = self.lead.rope().into_iter().flat_map(|rope| rope.pieces());
        for (i, at) in pieces.enumerate() {
            objects.put(rope::MODEL, ("carrier", 100 + i as u64), at);
        }
    }

    pub fn bodies(&self, horse: &Horse) -> Vec<Body> {
        let way = ahead(horse.strider.bearing());
        PARTS
            .map(|part| Body {
                at: horse.at() + part * way,
                velocity: horse.strider.speed() * way,
            })
            .into()
    }
}
