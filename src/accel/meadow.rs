//! Per-plant compliance. Only instanced, ground-relative templates have a
//! planting plane at local z=0. Never bend direct terrain or building meshes.
use super::*;
use glam::{Vec2, Vec3};

#[derive(Clone, Copy, Pod, Zeroable)]
#[repr(C)]
pub(super) struct Stem {
    id: u32,
    scale: f32,
    limit: f32,
    phase: f32,
}

// Maximum lateral travel in metres per metre of unbent height.
// A new or mixed mesh stays rigid until its roots have been checked.
fn compliance(name: &str) -> f32 {
    let Some((kind, number)) = name.rsplit_once(' ') else {
        return 0.;
    };
    if number.len() != 2 || !number.bytes().all(|b| b.is_ascii_digit()) {
        return 0.;
    }
    match kind {
        "Wayside | Bent" | "Wayside | Bent tips" | "Wayside | Rough pasture" => 0.078,
        "Chalk grassland | Quaking grass" => 0.094,
        "Chalk grassland | Harebell" => 0.061,
        "Chalk grassland | Sheep fescue" => 0.038,
        "Banks | Spent grass" | "Dale | Spent grass" => 0.073,
        "Fields | Dale slope"
        | "Fields | Fallow"
        | "Banks | Sedge"
        | "Dale | Sedge"
        | "Wayside | Wet sedge"
        | "Grazing | Sheltered" => 0.055,
        "Pasture | Rising" | "Wayside | Scattered blades" => 0.050,
        "Banks | Rush sprays"
        | "Dale | Rush sprays"
        | "Pasture | Low sprays"
        | "Wayside | Ribwort" => 0.043,
        "Pasture | Combed"
        | "Grazing | New growth"
        | "Grazing | Grazed fans"
        | "Wayside | Burnet"
        | "Wayside | Daisy"
        | "Banks | Short bank"
        | "Bank turf | Fresh crowns" => 0.038,
        "Eaves | Worn shoots"
        | "Eaves | Torn grass"
        | "Eaves | Wall foot"
        | "Pasture | Close bite"
        | "Fields | Grazed croft"
        | "Wayside | Grazed"
        | "Wayside | Short edge"
        | "Wayside | Cropped tufts"
        | "Wayside | Wall"
        | "Wayside | Short runners"
        | "Bank turf | Broken runs"
        | "Bank turf | Tread fringe"
        | "Grazing | Torn ends" => 0.028,
        "Banks | Curled dock" | "Grazing | Flattened" => 0.018,
        "Fields | Cut grain" | "Pasture | Stubble" => 0.012,
        "Banks | Brooklime" => 0.008,
        _ => 0.,
    }
}

pub(super) fn stems(s: &Scene) -> Vec<Stem> {
    let Some(site) = &s.site else {
        return vec![];
    };
    let table = s
        .parts
        .iter()
        .map(|p| {
            if p.kind == Kind::Static && site.patches.contains_key(&p.name) {
                compliance(&p.name)
            } else {
                0.
            }
        })
        .collect::<Vec<_>>();
    site.instances
        .iter()
        .enumerate()
        .filter_map(|(i, p)| {
            let limit = table[p.prototype];
            if limit == 0. {
                return None;
            }
            // Vary the fine ripple by placement, independently of camera,
            // iteration order and frame history.
            let at = p.matrix.w_axis;
            let key = at.x.to_bits().wrapping_mul(0x9e37_79b9) ^ at.y.to_bits().rotate_left(7);
            let phase = (key >> 8) as f32 * (std::f32::consts::TAU / 16777216.);
            Some(Stem {
                id: (s.parts.len() + i) as u32,
                scale: p.matrix.z_axis.z,
                limit,
                phase,
            })
        })
        .collect()
}

impl Stem {
    pub(super) fn slot(&self) -> usize {
        self.id as usize
    }

    // Independently check the shear envelope and fitted tangent on the
    // data actually consumed by the ray query, including its rest pose.
    pub(super) fn accepts(&self, base: Mat4, pose: Mat4, time: f32) -> bool {
        let mut fixed = pose;
        fixed.z_axis = base.z_axis;
        if fixed != base || pose.z_axis.w != 0. || !pose.is_finite() {
            return false;
        }
        if time == 0. || time == 86400. {
            return pose == base;
        }
        let drift = pose.z_axis.truncate().truncate() / self.scale;
        let gradient = Vec2::new(
            base.x_axis.z * base.x_axis.x + base.y_axis.z * base.y_axis.x,
            base.x_axis.z * base.x_axis.y + base.y_axis.z * base.y_axis.y,
        ) / self.scale.powi(2);
        let expected = Vec3::new(drift.x, drift.y, 1. + drift.dot(gradient)) * self.scale;
        drift.length() <= self.limit + 1e-6 && pose.z_axis.truncate().abs_diff_eq(expected, 2e-6)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_certified_rooted_templates_can_sway() {
        for name in [
            "Wayside | Chalk 01",
            "Eaves | Sill straw 01",
            "Hearth | Coals 01",
            "Grazing | New growth",
            "Fields | Cut grain xy",
            "Banks | Sedge stands",
        ] {
            assert_eq!(compliance(name), 0.);
        }
        assert!(compliance("Banks | Spent grass 01") > compliance("Banks | Curled dock 01"));
        assert!(compliance("Banks | Brooklime 02") > 0.);
        let stiff = compliance("Chalk grassland | Sheep fescue 01");
        let flower = compliance("Chalk grassland | Harebell 02");
        let seed = compliance("Chalk grassland | Quaking grass 03");
        assert!(0. < stiff && stiff < flower && flower < seed && seed < 0.1);
    }

    #[test]
    fn displacement_is_parallel_to_the_seed_bed() {
        let stem = Stem {
            id: 42,
            scale: 2.,
            limit: 0.05,
            phase: 0.,
        };
        let mut base = Mat4::from_scale(Vec3::splat(2.));
        base.x_axis.z = 1.;
        let mut gust = base;
        gust.z_axis = Vec4::new(0.08, 0., 2.04, 0.);
        assert!(stem.accepts(base, gust, 2.));
        assert!(!stem.accepts(base, gust, 0.));
        gust.z_axis.z = 2.;
        assert!(!stem.accepts(base, gust, 2.));
        gust.z_axis = Vec4::new(0.12, 0., 2.06, 0.);
        assert!(!stem.accepts(base, gust, 2.));
    }
}

#[test]
fn the_same_plant_bends_alike_wherever_it_grows() {
    for kind in ["Spent grass 01", "Sedge 02", "Rush sprays 01"] {
        let [bank, dale] = ["Banks", "Dale"].map(|place| compliance(&format!("{place} | {kind}")));
        assert!(bank > 0. && bank == dale, "{kind}");
    }
    assert_eq!(compliance("Dale | Rough chalk 01"), 0.);
}
