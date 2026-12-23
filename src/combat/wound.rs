//! What one blow did, measured in metres through the fitted layers and kept
//! in the bind space of the bone that carries it. Injury, opened flesh and
//! bleeding all read this record, so none of them guesses a depth of its own.
use super::{
    anatomy::{BONE, CLOTH, MUSCLE, ORGANS, SKIN, VESSELS},
    armour::Cover,
    response::region,
};
use glam::Vec3;
use serde::Serialize;

/// How far the edge travelled through each tissue, or the area it parted.
/// Layers overlap in the field, so these may add up to more than the total.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize)]
pub(crate) struct Depths {
    pub cloth: f32,
    pub skin: f32,
    pub muscle: f32,
    pub vessels: f32,
    pub organs: f32,
    pub bone: f32,
}

impl Depths {
    pub(super) fn join(&mut self, more: Self) {
        self.cloth += more.cloth;
        self.skin += more.skin;
        self.muscle += more.muscle;
        self.vessels += more.vessels;
        self.organs += more.organs;
        self.bone += more.bone;
    }

    /// Another `amount` in a cell with these layer bits.
    pub(super) fn add(&mut self, layers: u8, amount: f32) {
        for (bit, sum) in [
            (SKIN, &mut self.skin),
            (CLOTH, &mut self.cloth),
            (BONE, &mut self.bone),
            (MUSCLE, &mut self.muscle),
            (ORGANS, &mut self.organs),
            (VESSELS, &mut self.vessels),
        ] {
            if layers & bit != 0 {
                *sum += amount;
            }
        }
    }
}

/// One finished blow: where the edge went in and what it spent there.
#[derive(Clone, Copy, Debug)]
pub(super) struct Hit {
    pub joint: usize,
    /// World point and edge velocity against the body at first touch.
    pub point: Vec3,
    pub velocity: Vec3,
    /// Bind-space middle of the opening in the skin, under any clothing.
    pub entry: Vec3,
    /// Place along the blade, from the guard to the point.
    pub along: f32,
    pub layers: u8,
    /// Bind-space blade axis and edge travel, both unit length.
    pub spine: Vec3,
    pub inward: Vec3,
    /// Metres of skin parted along the blade, and the deepest travel below
    /// it with the tissue met on that line.
    pub length: f32,
    pub depth: f32,
    pub through: Depths,
    /// Square metres parted in every tissue.
    pub area: Depths,
    /// Work spent on this body, without what his armour took, and the same on
    /// a scale where a sound one-handed cut is about one.
    pub joules: f32,
    pub energy: f32,
    /// Seconds since the first touch.
    pub age: f32,
    /// The same opening as the last report from this blade, now deeper.
    pub again: bool,
    /// Pieces of armour that held against it.
    pub held: Cover,
}

impl Hit {
    /// Whether it opened flesh. An edge may go in by an older opening and
    /// never meet skin.
    pub fn cuts(self) -> bool {
        self.length > 0.
    }

    /// What stays of it on the man, if it is told at this time.
    pub fn wound(self, now: f32) -> Wound {
        Wound {
            joint: self.joint,
            entry: self.entry,
            along: self.spine,
            inward: self.inward,
            length: self.length,
            depth: self.depth,
            through: self.through,
            area: self.area,
            time: (now - self.age).max(0.),
        }
    }
}

#[derive(Clone, Copy, Debug)]
pub(crate) struct Wound {
    /// The bone that carries this opening, as in `people::skeleton`.
    pub joint: usize,
    /// Where the edge first met skin.
    pub entry: Vec3,
    /// Unit direction of the opened line, along the blade at that instant.
    pub along: Vec3,
    /// Unit direction the edge travelled, into the body.
    pub inward: Vec3,
    /// Skin opened along `along`, and how far the edge went below it.
    pub length: f32,
    pub depth: f32,
    pub through: Depths,
    /// Square metres parted in each tissue.
    pub area: Depths,
    /// Simulation time of the blow in seconds.
    pub time: f32,
}

impl Wound {
    pub(super) fn report(&self) -> serde_json::Value {
        serde_json::json!({"joint":self.joint,"time":self.time,"entry":self.entry.to_array(),
            "along":self.along.to_array(),"inward":self.inward.to_array(),
            "length":self.length,"depth":self.depth,"through":self.through,"area":self.area})
    }
}

/// Enough for any encounter. The oldest shallow cut gives way first.
pub(super) const WOUNDS: usize = 12;

pub(super) fn keep(wounds: &mut Vec<Wound>, new: Wound) {
    if wounds.len() == WOUNDS {
        let shallow = (0..WOUNDS)
            .min_by(|&a, &b| wounds[a].depth.total_cmp(&wounds[b].depth))
            .unwrap();
        if wounds[shallow].depth > new.depth {
            return;
        }
        wounds.remove(shallow);
    }
    wounds.push(new);
}

/// The blade that made the last wound in this part went further into it.
pub(super) fn deepen(wounds: &mut [Wound], new: Wound) {
    let part = region(new.joint);
    if let Some(old) = wounds.iter_mut().rev().find(|w| region(w.joint) == part) {
        let mut area = old.area;
        area.join(new.area);
        *old = Wound {
            area,
            time: old.time,
            ..new
        };
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn a_long_fight_keeps_its_deepest_wounds_in_order() {
        let cut = |depth, time| Wound {
            joint: 2,
            entry: Vec3::ZERO,
            along: Vec3::X,
            inward: Vec3::Y,
            length: 0.05,
            depth,
            through: Depths::default(),
            area: Depths::default(),
            time,
        };
        let mut wounds = Vec::new();
        for i in 0..40 {
            let depth = ((i * 7) % 40) as f32 * 0.001;
            keep(&mut wounds, cut(depth, i as f32));
        }
        assert_eq!(wounds.len(), WOUNDS);
        assert!(wounds.iter().all(|w| w.depth > 0.027));
        assert!(wounds.windows(2).all(|w| w[0].time < w[1].time));
    }
}
