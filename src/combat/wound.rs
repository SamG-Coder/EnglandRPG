//! What one blow did, measured in metres through the fitted layers and kept
//! in the bind space of the bone that carries it. Injury, opened flesh and
//! bleeding all read this record, so none of them guesses a depth of its own.
use super::anatomy::{BONE, CLOTH, MUSCLE, ORGANS, SKIN, VESSELS};
use glam::Vec3;
use serde::Serialize;

/// Distance the edge travelled through each tissue. Layers overlap in the
/// field, so these may add up to more than the total depth.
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
    /// One step of `distance` metres through a cell with these layer bits.
    pub(super) fn add(&mut self, layers: u8, distance: f32) {
        for (bit, sum) in [
            (SKIN, &mut self.skin),
            (CLOTH, &mut self.cloth),
            (BONE, &mut self.bone),
            (MUSCLE, &mut self.muscle),
            (ORGANS, &mut self.organs),
            (VESSELS, &mut self.vessels),
        ] {
            if layers & bit != 0 {
                *sum += distance;
            }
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
    /// Simulation time of the blow in seconds.
    pub time: f32,
}

impl Wound {
    pub(super) fn report(&self) -> serde_json::Value {
        serde_json::json!({"joint":self.joint,"time":self.time,"entry":self.entry.to_array(),
            "along":self.along.to_array(),"inward":self.inward.to_array(),
            "length":self.length,"depth":self.depth,"through":self.through})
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
