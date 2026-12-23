//! The yard called le Stable, where men and horses have their places. The list
//! is `assets/life/yard.json`, which tools/blender/stable.py writes.
use glam::{Vec2, Vec3};
use serde::Deserialize;
use std::sync::LazyLock;

/// A place on the ground, and what somebody who stands there has before him.
#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Spot {
    at: [f32; 3],
    faces: [f32; 2],
}

#[derive(Debug, Deserialize)]
struct Stall {
    id: String,
    horse: Spot,
    ring: [f32; 3],
}

#[derive(Debug, Deserialize)]
struct Tie {
    at: [f32; 3],
    horse: Spot,
}

#[derive(Debug, Deserialize)]
struct Rail {
    ties: Vec<Tie>,
}

#[derive(Debug, Deserialize)]
struct Close {
    #[cfg(test)]
    fence: Vec<[f32; 2]>,
    horses: Vec<Spot>,
}

#[derive(Debug, Deserialize)]
struct Yard {
    stalls: Vec<Stall>,
    rail: Rail,
    close: Close,
}

static YARD: LazyLock<Yard> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/yard.json");
    serde_json::from_str(text).expect("assets/life/yard.json")
});

/// The corners between which the yard and its close lie, from the wall at the
/// lane to the far fence. C
const AREA: [Vec2; 2] = [Vec2::new(-1.2, -82.6), Vec2::new(19., -62.4)];

/// A place for a horse, and the ring that his rope goes to there.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Place {
    pub at: Vec2,
    pub faces: Vec2,
    pub tie: Option<Vec3>,
}

impl Spot {
    fn with(self, tie: Option<[f32; 3]>) -> Place {
        Place {
            at: Vec3::from(self.at).truncate(),
            faces: self.faces.into(),
            tie: tie.map(Into::into),
        }
    }
}

impl Place {
    /// A stall by its name, or "rail" and "close" with a number.
    pub(super) fn of(name: &str) -> Option<Self> {
        let yard = &*YARD;
        if let Some(stall) = yard.stalls.iter().find(|it| it.id == name) {
            return Some(stall.horse.with(Some(stall.ring)));
        }
        let (row, number) = name.split_once(' ')?;
        let number: usize = number.parse().ok()?;
        match row {
            "rail" => (yard.rail.ties.get(number)).map(|it| it.horse.with(Some(it.at))),
            "close" => (yard.close.horses.get(number)).map(|it| it.with(None)),
            _ => None,
        }
    }
}

/// Every ring and every place at the rail where a rope can be tied.
pub fn ties() -> impl Iterator<Item = Vec3> {
    let rail = YARD.rail.ties.iter().map(|it| it.at);
    rail.chain(YARD.stalls.iter().map(|it| it.ring))
        .map(Into::into)
}

/// Whether this is in the yard of le Stable or in its close.
pub fn is_yard(at: Vec2) -> bool {
    at.cmpge(AREA[0]).all() && at.cmple(AREA[1]).all()
}

/// Whether this is within the fence of the close, where there is grass.
#[cfg(test)]
pub fn is_close(at: Vec2) -> bool {
    let fence = &YARD.close.fence;
    let mut inside = false;
    for (i, a) in fence.iter().enumerate() {
        let (a, b) = (Vec2::from(*a), Vec2::from(fence[(i + 1) % fence.len()]));
        if (a.y > at.y) != (b.y > at.y) {
            let x = a.x + (at.y - a.y) * (b.x - a.x) / (b.y - a.y);
            inside ^= at.x < x;
        }
    }
    inside
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_place_of_a_horse_lies_in_the_yard() {
        for name in ["north", "middle", "south", "rail 0", "rail 1"] {
            let place = Place::of(name).unwrap();
            let tie = place.tie.unwrap();
            // A rope of two paces reaches from his head to the ring.
            assert!(tie.truncate().distance(place.at) < 1.5, "{name}");
            assert!(place.faces.dot(tie.truncate() - place.at) > 0., "{name}");
            assert!(is_yard(place.at) && !is_close(place.at), "{name}");
        }
        for n in 0..3 {
            let place = Place::of(&format!("close {n}")).unwrap();
            assert!(place.tie.is_none() && is_yard(place.at) && is_close(place.at));
        }
        assert_eq!(ties().count(), 5);
        for name in ["", "rail", "rail 2", "west", "barn 0"] {
            assert!(Place::of(name).is_none(), "{name}");
        }
        // The lane and the green are neither.
        for at in [Vec2::new(-1.9, -68.), Vec2::new(13., 22.)] {
            assert!(!is_yard(at) && !is_close(at));
        }
    }
}
