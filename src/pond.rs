//! The mill pond as the living village has it. The prepared village has a
//! shallow bed, and boxes that nobody sees keep everybody out of the water.
//! Here the bed goes down towards the middle, far enough to swim over it, and
//! the boxes stay for all but the one who may wade in. No other mode reads any
//! of this, so their pond is as it was.
use crate::{motion::Kind, scene::Scene, site::Site};
use anyhow::{Context, Result, ensure};
use glam::{Vec2, Vec3, Vec4Swizzles};
use serde::Deserialize;

const FILE: &str = include_str!("../assets/life/pond.json");
/// The boxes in the shallows are all as wide from south to north, in metres.
const BOX: f32 = 0.246;
/// What is so far below the water belongs to its bed. What grows at the edge
/// stays as it is.
const BELOW: f32 = 0.2;
/// No water lies on ground that is higher than this below its level.
const DRY: f32 = 0.004;

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Pond {
    version: u32,
    /// Where the outline and the depth come from.
    basis: String,
    pub level: f32,
    /// Northing, and how far west and east the water goes there. From north to
    /// south.
    shores: Vec<[f32; 3]>,
    /// How much deeper the middle is than in the prepared village, in metres,
    /// and between which distances from the shore that comes.
    deeper: f32,
    slope: [f32; 2],
}

impl Pond {
    pub fn read() -> Result<Self> {
        let it: Self = serde_json::from_str(FILE).context("assets/life/pond.json")?;
        let [near, far] = it.slope;
        ensure!(
            it.version == 1
                && !it.basis.is_empty()
                && it.level.is_finite()
                && it.shores.len() > 1
                && it.shores.is_sorted_by(|a, b| a[0] > b[0])
                && it.shores.iter().all(|[_, west, east]| west < east)
                && (0. ..3.).contains(&it.deeper)
                && 0. < near
                && near < far,
            "assets/life/pond.json is wrong"
        );
        Ok(it)
    }

    /// Metres from the shore to this point in the water, and less than nothing
    /// outside of it.
    pub fn shore(&self, p: Vec2) -> f32 {
        let last = self.shores.len() - 1;
        let at = (self.shores.partition_point(|row| row[0] > p.y)).clamp(1, last);
        let [north, south] = [self.shores[at - 1], self.shores[at]];
        let t = ((north[0] - p.y) / (north[0] - south[0])).clamp(0., 1.);
        let [west, east] = [1, 2].map(|i| north[i] + (south[i] - north[i]) * t);
        let ends = (self.shores[0][0] - p.y).min(p.y - self.shores[last][0]);
        (p.x - west).min(east - p.x).min(ends)
    }

    /// How far the bed goes down there.
    fn sinks(&self, p: Vec2) -> f32 {
        let [near, far] = self.slope;
        let t = ((self.shore(p) - near) / (far - near)).clamp(0., 1.);
        self.deeper * t * t * (3. - 2. * t)
    }

    /// Metres of water there, about as the prepared village and this file have
    /// it together. The bank is less than nothing.
    #[cfg(test)]
    pub fn bed(&self, p: Vec2) -> f32 {
        let shore = self.shore(p);
        match shore < 0. {
            true => (0.4 * shore).max(-0.5),
            false => 0.9 * (1. - (-0.6 * shore).exp()) + self.sinks(p),
        }
    }

    /// Metres of water over ground of this height.
    pub fn depth(&self, p: Vec2, ground: f32) -> f32 {
        let deep = self.level - ground;
        if deep > DRY && self.shore(p) > -1. {
            deep
        } else {
            0.
        }
    }

    /// One of the boxes that keep everybody on the bank.
    pub fn keeps_out(&self, [x0, y0, x1, y1]: [f32; 4]) -> bool {
        let middle = 0.5 * Vec2::new(x0 + x1, y0 + y1);
        ((y1 - y0) - BOX).abs() < 0.002 && self.shore(middle) > -1.
    }

    /// Lower the bed and what lies on it, and the ground under his feet with
    /// it. This goes before the meshes of the site are placed.
    pub fn dig(&self, scene: &mut Scene, site: &mut Site) {
        let bed = self.level - BELOW;
        for part in &scene.parts {
            if part.kind != Kind::Static || !part.name.starts_with("Ground |") {
                continue;
            }
            let corners = 3 * part.first as usize..3 * (part.first + part.count) as usize;
            let mut own = scene.indices[corners].to_vec();
            own.sort_unstable();
            own.dedup();
            for id in own {
                let v = &mut scene.vertices[id as usize];
                let p = v.position.xy();
                if v.position.z > bed || self.shore(p) < self.slope[0] {
                    continue;
                }
                let sinks = |by: Vec2| self.sinks(p + 0.05 * by) - self.sinks(p - 0.05 * by);
                let lean = Vec3::new(sinks(Vec2::X), sinks(Vec2::Y), 0.) * 10.;
                let normal = v.normal.xyz();
                v.normal = (normal + lean * normal.z).normalize().extend(v.normal.w);
                v.position.z -= self.sinks(p);
            }
        }
        for row in site.patches.values_mut().flatten() {
            if row[2] < self.level {
                row[2] -= self.sinks(Vec2::new(row[0], row[1]));
            }
        }
        let [wide, _] = site.shape;
        for (i, height) in site.height_mm.iter_mut().enumerate() {
            if *height as f32 * 0.001 > bed {
                continue;
            }
            let at = Vec2::new((i % wide) as f32, (i / wide) as f32);
            let p = Vec2::from(site.lower) + site.pitch * at;
            *height -= (1000. * self.sinks(p)).round() as i32;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_bed_goes_down_from_the_shore_without_a_step() {
        let pond = Pond::read().unwrap();
        let west = |d: f32| Vec2::new(-62.2 + d, -299.4);
        assert!(pond.shore(west(-0.5)) < 0. && (pond.shore(west(2.)) - 2.).abs() < 1e-3);
        assert!(pond.shore(Vec2::new(-51., -280.)) < -5.);
        assert_eq!(pond.sinks(west(1.)), 0.);
        let mut last = 0.;
        for i in 0..260 {
            let now = pond.sinks(west(0.05 * i as f32));
            // Nowhere steeper than one in four of what is added here.
            assert!((0. ..0.0135).contains(&(now - last)), "{i} {now}");
            last = now;
        }
        assert!((last - 1.3).abs() < 1e-3);
    }

    #[test]
    fn only_the_boxes_in_the_water_are_the_ponds() {
        let pond = Pond::read().unwrap();
        assert!(pond.keeps_out([-61.5, -300.1, -34.6, -299.854]));
        assert!(!pond.keeps_out([-61.5, -300.1, -34.6, -299.5]));
        assert!(!pond.keeps_out([10., 5., 12., 5.246]));
        let at = Vec2::new(-50., -302.);
        assert!((pond.depth(at, -17.) - 0.76).abs() < 1e-4);
        assert_eq!(pond.depth(at, -16.), 0.);
        assert_eq!(pond.depth(Vec2::new(20., 0.), -17.), 0.);
    }
}
