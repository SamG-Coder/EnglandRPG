//! The roads from one place to another (`assets/life/roads.json`). A road leaves
//! a place at its edge, and so many hours later he is at the other end of it.
//! Everything that he has on him comes along, and so does the horse below him
//! or at his rope.
use super::{Basis, Fell, Left, Lock, Parish, Place};
use glam::Vec2;
use serde::Deserialize;
use std::sync::LazyLock;

/// Kilometres in an hour of a man on foot and of a horse at a walk, and how
/// much of each hour they go. The rest of it they stand. R
const ON_FOOT: f64 = 4.8;
const RIDING: f64 = 6.4;
const GOES: f64 = 50. / 60.;
/// How far to each side the edge goes on beside the road, from where on he is
/// told where it leads, and how far he has to come back before he can leave
/// by it once more, in metres.
const BESIDE: f32 = 8.;
const TOLD: f32 = 14.;
const BACK: f32 = 1.5;
/// Where a horse stands that he has led there: to his right and behind him.
const LED: Vec2 = Vec2::new(0.62, -1.35);

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Road {
    pub from: Place,
    pub to: Place,
    leaves: [f32; 2],
    facing: [f32; 2],
    kilometres: f64,
    arrives: [f32; 2],
    #[serde(rename = "basis")]
    _basis: Basis,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct File {
    #[serde(rename = "about")]
    _about: String,
    roads: Vec<Road>,
    pub locks: Vec<Lock>,
}

pub(super) static ROADS: LazyLock<File> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/roads.json");
    serde_json::from_str(text).expect("assets/life/roads.json")
});

/// How far he is from the edge over which a road goes.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Edge {
    Far,
    /// He sees where it goes.
    Near,
    /// A step or two before it.
    Close,
    Over,
}

impl Road {
    pub fn between(from: Place, to: Place) -> Option<&'static Self> {
        ROADS.roads.iter().find(|it| it.from == from && it.to == to)
    }

    /// Those that leave this place.
    pub fn out_of(place: Place) -> impl Iterator<Item = &'static Self> {
        ROADS.roads.iter().filter(move |it| it.from == place)
    }

    /// Seconds of the whole way.
    pub fn lasts(&self, rides: bool) -> f64 {
        let pace = if rides { RIDING } else { ON_FOOT };
        self.kilometres / (pace * GOES) * 3600.
    }

    /// Where he is afterwards, and which way he looks.
    pub fn end(&self) -> [Vec2; 2] {
        let at = Vec2::from(self.arrives);
        [at, (Vec2::from(self.facing) - at).normalize()]
    }

    /// Which way it goes over the edge. Whoever comes from there looks the
    /// other way.
    fn out(&self) -> Vec2 {
        let back = Self::between(self.to, self.from).expect("a road goes both ways");
        (Vec2::from(self.leaves) - Vec2::from(back.arrives)).normalize()
    }

    /// A point on it, so many metres before the edge.
    #[cfg(test)]
    pub fn before(&self, metres: f32) -> Vec2 {
        Vec2::from(self.leaves) - metres * self.out()
    }

    pub fn edge(&self, at: Vec2) -> Edge {
        let (way, out) = (at - Vec2::from(self.leaves), self.out());
        let (on, beside) = (way.dot(out), way.perp_dot(out).abs());
        match on {
            _ if beside > BESIDE || on < -TOLD => Edge::Far,
            _ if on < -BACK => Edge::Near,
            _ if on < 0. => Edge::Close,
            _ => Edge::Over,
        }
    }
}

impl Place {
    pub const ALL: [Self; 14] = [
        Self::Wharram,
        Self::York,
        Self::Way,
        Self::Urquhart,
        Self::Galtres,
        Self::Border,
        Self::Drumochter,
        Self::Vale,
        Self::Wear,
        Self::Tweed,
        Self::Tay,
        Self::Mounth,
        Self::Ness,
        Self::Camp,
    ];

    pub fn of(name: &str) -> Option<Self> {
        let is = |it: &Self| it.name().eq_ignore_ascii_case(name);
        Self::ALL.into_iter().find(is)
    }

    pub fn name(self) -> &'static str {
        match self {
            Self::Wharram => "Wharram",
            Self::York => "York",
            Self::Way => "Way",
            Self::Urquhart => "Urquhart",
            Self::Galtres => "Galtres",
            Self::Border => "Border",
            Self::Drumochter => "Drumochter",
            Self::Vale => "Vale",
            Self::Wear => "Wear",
            Self::Tweed => "Tweed",
            Self::Tay => "Tay",
            Self::Mounth => "Mounth",
            Self::Ness => "Ness",
            Self::Camp => "Camp",
        }
    }
}

impl super::Man {
    /// Good gear spares him some of the weariness of a long road. Only one
    /// bit and one pair of irons go on the horse, even if he carries spares.
    fn road_wear(&mut self, rides: bool, km: f32) -> f32 {
        use super::Slot::*;
        let mut ease = 0.;
        for (&slot, thing) in &mut self.worn {
            let (lasts, helps) = match slot {
                Boots if !rides => (if thing.kind == "shoes" { 320. } else { 640. }, 0.10),
                Hose | Cote | Hood | Shirt => (1200., 0.02),
                _ => continue,
            };
            ease += helps * (1. - thing.worn);
            thing.worn = (thing.worn + km / lasts).min(1.);
        }
        // The loop rubs on the girdle where it takes the weight of the sword.
        if self.sword.is_some()
            && let Some(case) = &mut self.scabbard
        {
            for piece in [Some(case), self.worn.get_mut(&Girdle)]
                .into_iter()
                .flatten()
            {
                ease += 0.01 * (1. - piece.worn);
                piece.worn = (piece.worn + km / 1800.).min(1.);
            }
        }
        if rides {
            for id in ["bit", "stirrups"] {
                let best = self
                    .pack
                    .iter()
                    .enumerate()
                    .filter(|(_, t)| t.kind == id && t.worn < 1.)
                    .min_by(|(_, a), (_, b)| a.worn.total_cmp(&b.worn));
                if let Some(mut gear) = best.map(|(i, _)| i).and_then(|i| self.unpack(i)) {
                    ease += 0.1 * (1. - gear.worn);
                    gear.worn = (gear.worn + km / 640.).min(1.);
                    self.carry(gear);
                }
            }
        }
        ease
    }
}

impl Parish {
    /// The stable is there, and whoever owns a horse.
    pub fn is_in_village(&self) -> bool {
        self.place == Place::Wharram
    }

    /// Where he goes on. Whoever was dead when it was saved goes back to the
    /// last morning.
    pub fn goes_on_in(&self) -> Place {
        let dead = self.fell == Some(Fell::Dead);
        let morning = self.morning.as_ref().filter(|_| dead);
        morning.map_or(self.place, |it| it.place)
    }

    /// He goes the whole road, and is at the other end of it. It takes the
    /// hours that it takes, and he gets hungry and tired on it.
    pub fn travels(&mut self, road: &Road) {
        let rides = self.mounted.is_some();
        let ease = self.man.road_wear(rides, road.kilometres as f32);
        let before = self.man.body.tired;
        self.pass(road.lasts(rides), false);
        self.man.body.tired -= (self.man.body.tired - before).max(0.) * ease;
        self.arrives(road.to);
        let [at, way] = road.end();
        self.stood = Some([at.extend(0.).into(), way.extend(-0.1).into()]);
        let stands = if rides {
            at
        } else {
            at + LED.x * -way.perp() + LED.y * way
        };
        let led = self.rope.as_ref().or(self.mounted.as_ref());
        if let Some(left) = led.and_then(|id| self.left.get_mut(id)) {
            *left = Left {
                at: stands.into(),
                faces: way.into(),
                since: self.now,
                tie: None,
                place: road.to,
                ..*left
            };
        }
    }
}
