//! A walkable outdoor export. Coordinates are local metres, east/north/up.
//! Only site-scale metadata is stored here. Mesh and material payloads keep
//! the same layout used for the Blender and TreeGen inspections.
use crate::{
    motion::Kind,
    scene::{Scene, map_address},
    tree,
};
use anyhow::{Context, Result, ensure};
use glam::{Mat4, Quat, Vec2, Vec3, Vec4};
use serde::Deserialize;
use std::{
    collections::{BTreeMap, BTreeSet},
    io::Read,
    path::Path,
};

// Two consecutive vec4s per rectangular aperture in shaders/frame.glsl.
const MAX_OPENINGS: usize = 24;
pub const WINDOW_WORDS: usize = MAX_OPENINGS * 2;
/// Volumes that make one room, for shaders/frame.glsl.
pub const MAX_INTERIORS: usize = 128;
/// Rooms of one place. The picture asks only for the one round the lens.
const ROOMS: usize = 8192;
/// Doors of one place that he can go through.
const DOORS: usize = 16_384;

// Limit each buffer independently. The vertex buffer must stay within
// a signed 2 GiB storage range, even with all planted meshes loaded. On the
// card a corner takes PACKED bytes, see accel/corners.rs.
pub const VERTEX_BUDGET: usize = 34_000_000;
pub const TRIANGLE_BUDGET: usize = 46_000_000;
pub(crate) const PACKED: usize = 36;
const _: () = assert!(VERTEX_BUDGET * PACKED <= i32::MAX as usize);
const _: () = assert!(TRIANGLE_BUDGET * 3 * size_of::<u32>() <= i32::MAX as usize);
// Each tree reuses two local BLASes. Limit the transform array separately
// from the full-detail geometry and texture budgets.
const PLANT_LIMIT: usize = 131_072;
// The top level structure numbers its instances with 24 bits and the film tag
// holds 28, so this is a bound on work and memory rather than on numbers.
const INSTANCE_LIMIT: usize = 1_572_864;
/// Points of the height field along one side, and solid boxes. A whole city
/// with a point every quarter of a metre has room in them, and what stands in
/// its houses.
const SIDE: usize = 8192;
const BARRIERS: usize = 524_288;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Site {
    /// Which of the places in a saved game this is.
    #[serde(default)]
    pub place: crate::parish::Place,
    pub lower: [f32; 2],
    pub pitch: f32,
    pub shape: [usize; 2],
    /// Row upon row. A large site has them in a file beside it, see `level`.
    #[serde(default)]
    pub height_mm: Vec<i32>,
    pub barriers: Vec<[f32; 4]>,
    #[serde(default)]
    pub plants: Vec<Plant>,
    /// Local mesh name to [x,y,z, radians, scale, dz/dx, dz/dy].
    #[serde(default)]
    pub patches: BTreeMap<String, Vec<[f32; 7]>>,
    /// The number of the first copy of each patch among all placements.
    #[serde(skip)]
    pub first: BTreeMap<String, usize>,
    /// How the copies of a patch look, one number for each. See looks.glsl.
    #[serde(default)]
    pub looks: BTreeMap<String, Vec<u16>>,
    /// What stops a hand, a lens and a look at the copies of a patch: boxes in
    /// its own axes, each from its lower to its upper corner.
    #[serde(default)]
    pub solids: BTreeMap<String, Vec<[f32; 6]>>,
    #[serde(skip)]
    pub instances: Vec<Placement>,
    #[serde(default)]
    pub trough: Option<crate::bread::Trough>,
    #[serde(default)]
    pub gate: Option<crate::gate::Gate>,
    #[serde(default)]
    pub fires: Vec<[f32; 4]>,
    #[serde(default)]
    pub interiors: Vec<Interior>,
    /// The doors of the houses that he can enter.
    #[serde(default)]
    pub doors: Vec<Door>,
    /// The stairs of those houses and the rooms above.
    #[serde(default)]
    pub lofts: Vec<crate::footing::lofts::Loft>,
    /// Louvres that smoke: where, and how thick the smoke is, up to one.
    #[serde(default)]
    pub smokes: Vec<[f32; 4]>,
    /// Where the soil is clay without chips of chalk: a direction, and how far
    /// along it the clay begins to end and has ended.
    #[serde(default)]
    pub clay: [f32; 4],
    /// Where the zero of this place lies, seen from that of the village. The
    /// clouds and the wind go over all places alike.
    #[serde(default)]
    pub stands: [f32; 3],
    /// How much of the haze and dust of a summer's day the air here is free of,
    /// from nought to almost one after a frost.
    #[serde(default)]
    pub clear: f32,
    /// How much a lens that looks into the sun scatters, against a human eye.
    #[serde(default)]
    pub glare: f32,
    /// Lanterns that hang outside all night: the grip, and which way it goes.
    #[serde(default)]
    pub lamps: Vec<[f32; 4]>,
    /// Where one can sit and lie here. The village has a list of its own.
    #[serde(default)]
    pub(crate) seats: Vec<crate::people::Seat>,
    /// The shores of ponds and rivers, for the living game, and the boxes that
    /// keep everybody else out of them.
    #[serde(default)]
    pub waters: Vec<crate::pond::Basin>,
    #[serde(default)]
    pub deep: Vec<[f32; 4]>,
    /// Whoever walks about here alone may go into them as well.
    #[serde(default)]
    pub open: bool,
    /// The fronts of the streets that have names.
    #[serde(default)]
    pub streets: Vec<Street>,
    /// The water that he can wade into, if anybody can.
    #[serde(skip)]
    pub pond: Option<std::sync::Arc<crate::pond::Waters>>,
}

/// A door of a house. Its leaf hangs shut as one of the copies of a patch.
/// Parts of the scene that are called like that patch and then "turns" and a
/// number can take its place while it opens. See src/viewer/living/doors.rs.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Door {
    pub leaf: String,
    pub copy: usize,
    /// The foot of its hinge, which way the shut leaf goes from there, and its
    /// size against the patch. The house lies to the left of that way.
    pub at: [f32; 3],
    pub yaw: f32,
    pub size: f32,
    pub wide: f32,
    pub high: f32,
    /// The number of the house.
    pub house: u32,
    /// It never opens.
    pub barred: bool,
    /// Somebody sells there, so it is never locked by day.
    pub tended: bool,
}

/// One side of a street, along its houses.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Street {
    pub name: String,
    pub line: Vec<[f32; 2]>,
}

#[derive(Clone, Copy, Debug)]
pub struct Placement {
    pub prototype: usize,
    pub matrix: Mat4,
    pub look: u16,
}

pub(crate) fn drape([x, y, z, yaw, scale, dx, dy]: [f32; 7]) -> Result<Mat4> {
    let anchor = Vec3::new(x, y, z);
    ensure!(
        anchor.is_finite()
            && anchor.abs().max_element() < 10000.
            && yaw.is_finite()
            && (0.1..=4.).contains(&scale)
            && dx.hypot(dy) <= 2.,
        "invalid patch placement"
    );
    // The slope is measured in world axes. Apply it after the heading,
    // otherwise blades on opposite sides of a patch can leave the ground.
    let mut tilt = Mat4::from_translation(anchor);
    tilt.x_axis.z = dx;
    tilt.y_axis.z = dy;
    Ok(tilt
        * Mat4::from_scale_rotation_translation(
            Vec3::splat(scale),
            Quat::from_rotation_z(yaw),
            Vec3::ZERO,
        ))
}

/// The exposure control follows the eye across a doorway. Opening rectangles
/// offer path proposals only. They never emit light or bypass occlusion.
#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Interior {
    pub center: [f32; 3],
    pub half: [f32; 3],
    pub angle: f32,
    pub stops: f32,
    /// Further eye adaptation towards the darker left and right bays.
    #[serde(default)]
    pub ends: [f32; 2],
    /// Midpoint xyz, horizontal half edge xy, vertical half extent.
    #[serde(default)]
    pub openings: Vec<[f32; 6]>,
}

impl Interior {
    fn local_eye(&self, eye: Vec3) -> Vec3 {
        Quat::from_rotation_z(-self.angle) * (eye - Vec3::from(self.center))
    }

    /// A sampling target only. The projected footprint of the dominant
    /// sun-facing aperture suggests directions toward likely floor returns.
    /// Every proposal is traced against the same scene as a BSDF sample.
    pub fn sun_footprint(&self, sun: Vec3) -> [Vec4; 3] {
        let mut result = [Vec4::ZERO; 3];
        if sun.z <= 0.05 {
            return result;
        }
        let slope = sun.truncate() / sun.z;
        let floor = self
            .openings
            .iter()
            .map(|o| o[2] - o[5])
            .fold(f32::INFINITY, f32::min);
        let center = Vec3::from(self.center).truncate();
        for &[x, y, z, dx, dy, h] in &self.openings {
            let wall = Vec2::new(x, y);
            let u = Vec2::new(dx, dy);
            let v = -slope * h;
            let det = u.perp_dot(v);
            let area = 4. * det.abs();
            if area <= 0.01_f32.max(result[0].w) || u.perp_dot(wall - center) * det >= 0. {
                continue;
            }
            let p = (wall - slope * (z - floor)).extend(floor);
            if self.margin(p) < -0.5 {
                continue;
            }
            result = [
                p.extend(area),
                Vec4::new(u.x, u.y, v.y / det, -v.x / det),
                Vec4::new(v.x, v.y, -u.y / det, u.x / det),
            ];
        }
        result
    }

    /// Keep lens adaptation independent of the sampling guide. The camera
    /// picks the primary volume, including just outside a doorway.
    pub fn at_eye(rooms: &[Self], eye: Vec3) -> (f32, Option<&Self>) {
        let mut stops = 0.0_f32;
        let mut nearest = None;
        let mut best = -1.2;
        for room in rooms {
            let local = room.local_eye(eye);
            let margin = room.local_margin(local);
            if margin > best {
                best = margin;
                nearest = Some(room);
            }
            stops = stops.max(room.local_adjustment(local, margin));
        }
        (stops, nearest)
    }

    fn local_margin(&self, local: Vec3) -> f32 {
        (Vec3::from(self.half) - local.abs()).min_element()
    }

    pub fn margin(&self, eye: Vec3) -> f32 {
        self.local_margin(self.local_eye(eye))
    }

    /// Local ray origin, half extents and the horizontal axis of the room.
    /// Keep this independent of eye adaptation, including at open doorways.
    fn air_bounds(&self, eye: Vec3) -> [Vec4; 2] {
        let (sin, cos) = self.angle.sin_cos();
        [
            self.local_eye(eye).extend(cos),
            Vec3::from(self.half).extend(sin),
        ]
    }

    /// Several bounds can describe a single interior with one shared
    /// list of world-space openings. Keep the primary volume first so
    /// crossing between bays won't expose the far wall to outdoor haze.
    pub fn air_space(
        &self,
        rooms: &[Self],
        eye: Vec3,
        out: &mut [[Vec4; 2]; MAX_INTERIORS],
    ) -> usize {
        out[0] = self.air_bounds(eye);
        let mut count = 1;
        if !self.openings.is_empty() {
            for other in rooms {
                let same = !std::ptr::eq(self, other) && self.openings == other.openings;
                if same && count < out.len() {
                    out[count] = other.air_bounds(eye);
                    count += 1;
                }
            }
        }
        count
    }

    pub fn adjustment(&self, eye: Vec3) -> f32 {
        let local = self.local_eye(eye);
        self.local_adjustment(local, self.local_margin(local))
    }

    fn local_adjustment(&self, local: Vec3, margin: f32) -> f32 {
        let t = (0.5 + margin / 1.64).clamp(0., 1.);
        let x = local.x / self.half[0];
        let falloff = (x.abs() * 1.37).min(1.);
        let extra = self.ends[(x > 0.) as usize] * falloff * falloff * (3. - 2. * falloff);
        (self.stops + extra) * t * t * (3. - 2. * t)
    }

    pub fn apertures(&self, out: &mut [glam::Vec4; WINDOW_WORDS]) -> usize {
        for (&[x, y, z, dx, dy, h], pair) in self.openings.iter().zip(out.chunks_exact_mut(2)) {
            let width = dx.hypot(dy);
            pair[0] = glam::Vec4::new(x, y, z, h);
            pair[1] = glam::Vec4::new(dx, dy, width.recip(), 4. * width * h);
        }
        self.openings.len()
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Plant {
    pub species: String,
    pub root: [f32; 3],
    pub angle: f32,
    pub scale: f32,
}

pub(crate) fn validate_hearths(fires: &[[f32; 4]]) -> Result<()> {
    ensure!(
        fires.len() <= 8
            && fires
                .iter()
                .all(|f| f.iter().all(|v| v.is_finite() && v.abs() < 10000.)
                    && (0.0..=50.).contains(&f[3])),
        "invalid hearth source"
    );
    Ok(())
}

impl Site {
    /// Instance-only layers may reuse any species already in the base scene.
    /// Preserve the original record order, including the first occurrence
    /// that defines a prototype's local scale and wind solver.
    pub(crate) fn append_plantings(&mut self, source: impl Read) -> Result<()> {
        const MAX_BYTES: u64 = 32 << 20;
        let mut bytes = Vec::new();
        source.take(MAX_BYTES + 1).read_to_end(&mut bytes)?;
        ensure!(
            bytes.len() as u64 <= MAX_BYTES,
            "planting file exceeds 32 MiB"
        );
        let rows: Vec<Plant> =
            serde_json::from_slice(&bytes).context("reading TreeGen placements")?;
        ensure!(
            self.plants.len() + rows.len() <= PLANT_LIMIT,
            "excessive TreeGen plant count"
        );
        let species: BTreeSet<_> = self.plants.iter().map(|p| p.species.as_str()).collect();
        for row in &rows {
            ensure!(
                species.contains(row.species.as_str()),
                "unknown planting prototype {}",
                row.species
            );
            row.validate()?;
        }
        self.plants.extend(rows);
        Ok(())
    }

    pub fn upper(&self) -> Vec2 {
        Vec2::from(self.lower)
            + self.pitch * Vec2::new((self.shape[0] - 1) as f32, (self.shape[1] - 1) as f32)
    }

    pub(crate) fn validate(&self) -> Result<()> {
        let [w, h] = self.shape;
        validate_hearths(&self.fires)?;
        ensure!(
            self.smokes.len() <= 1024
                && self.lamps.len() <= 64
                && (self.smokes.iter().chain(&self.lamps))
                    .all(|v| v.iter().all(|v| v.is_finite() && v.abs() < 10000.))
                && self.smokes.iter().all(|v| (0.0..=1.).contains(&v[3]))
                && (self.clay.iter().chain(&self.stands)).all(|v| v.is_finite())
                && (0.0..=0.95).contains(&self.clear)
                && (0.0..=1.).contains(&self.glare)
                && (self.clay == [0.; 4] || self.clay[2] < self.clay[3]),
            "invalid smoke, lantern, air or clay"
        );
        ensure!(
            (self.looks.iter())
                .all(|(name, all)| self.patches.get(name).map(Vec::len) == Some(all.len())),
            "a look for each copy"
        );
        ensure!(
            self.solids.iter().all(|(name, boxes)| {
                let whole = |b: &[f32; 6]| {
                    b.iter().all(|v| v.is_finite() && v.abs() < 1000.)
                        && (0..3).all(|k| b[k] < b[k + 3])
                };
                self.patches.contains_key(name) && boxes.iter().all(whole)
            }),
            "invalid solids of a patch"
        );
        ensure!(
            self.doors.len() <= DOORS
                && self.doors.iter().all(|it| {
                    let copies = self.patches.get(&it.leaf).map_or(0, Vec::len);
                    let sizes = [it.size, it.wide, it.high];
                    it.copy < copies
                        && it.at.iter().chain([&it.yaw]).all(|v| v.is_finite())
                        && sizes.iter().all(|v| (0.1..10.).contains(v))
                }),
            "invalid door"
        );
        ensure!(
            self.lofts.len() <= ROOMS && crate::footing::lofts::Loft::check(&self.lofts),
            "invalid upper room"
        );
        crate::people::check_seats(&self.seats)?;
        ensure!(
            self.interiors.len() <= ROOMS
                && self.interiors.iter().all(|r| {
                    Vec3::from(r.center).is_finite()
                        && r.angle.is_finite()
                        && (0.0..=10.).contains(&r.stops)
                        && r.ends.iter().all(|v| (0.0..=10. - r.stops).contains(v))
                        && r.half.iter().all(|v| (0.01..=100.).contains(v))
                        && r.openings.len() <= MAX_OPENINGS
                        && r.openings.iter().all(|v| {
                            v.iter().all(|s| s.is_finite() && s.abs() <= 10000.)
                                && (0.01..=50.).contains(&v[3].hypot(v[4]))
                                && (0.01..=50.).contains(&v[5])
                        })
                }),
            "invalid interior exposure volume"
        );
        ensure!(
            (2..=SIDE).contains(&w)
                && (2..=SIDE).contains(&h)
                && self.height_mm.len() == w * h
                && self.height_mm.iter().all(|n| n.unsigned_abs() < 500_000)
                && (0.025..=2.0).contains(&self.pitch)
                && Vec2::from(self.lower).is_finite()
                && self.upper().is_finite(),
            "invalid outdoor height field"
        );
        ensure!(
            self.plants.len() <= PLANT_LIMIT,
            "excessive TreeGen plant count"
        );
        ensure!(
            self.barriers.len() <= BARRIERS
                && self
                    .barriers
                    .iter()
                    .all(|b| b.iter().all(|v| v.is_finite()) && b[0] <= b[2] && b[1] <= b[3]),
            "invalid outdoor collision geometry"
        );
        for p in &self.plants {
            p.validate()?;
        }
        Ok(())
    }

    /// Reads the heights of a site that keeps them in a file of its own, two
    /// bytes to each, or four where the land is higher than thirty metres.
    pub fn level(&mut self, mesh: &Path) -> Result<()> {
        if !self.height_mm.is_empty() {
            return Ok(());
        }
        let path = mesh.with_extension("heights");
        let bytes = std::fs::read(&path).with_context(|| format!("reading {}", path.display()))?;
        let [w, h] = self.shape;
        let points = w.saturating_mul(h);
        ensure!(
            w <= SIDE && h <= SIDE && [2 * points, 4 * points].contains(&bytes.len()),
            "the heights do not fit the site"
        );
        self.height_mm = if bytes.len() == 2 * points {
            let high = |b: &[u8]| i32::from(i16::from_le_bytes([b[0], b[1]]));
            bytes.chunks_exact(2).map(high).collect()
        } else {
            let high = |b: &[u8]| i32::from_le_bytes([b[0], b[1], b[2], b[3]]);
            bytes.chunks_exact(4).map(high).collect()
        };
        Ok(())
    }

    pub fn place(&mut self, scene: &mut Scene, mesh: &Path) -> Result<()> {
        self.validate()?;
        self.instances.clear();
        self.first.clear();
        if let Some(work) = &mut self.trough {
            work.bind(scene)?;
        }
        if let Some(gate) = &mut self.gate {
            gate.bind(scene)?;
        }
        for (name, placements) in &self.patches {
            let mut candidates = scene
                .parts
                .iter()
                .enumerate()
                .filter(|(_, p)| p.name == *name);
            let (prototype, part) = candidates.next().context("missing field patch geometry")?;
            ensure!(
                part.kind == Kind::Static
                    && candidates.next().is_none()
                    && !placements.is_empty()
                    && scene.parts.len() + self.instances.len() + placements.len()
                        <= INSTANCE_LIMIT,
                "invalid static field patch {name}"
            );
            self.first.insert(name.clone(), self.instances.len());
            let looks = self.looks.get(name).map_or(&[][..], Vec::as_slice);
            for (i, &row) in placements.iter().enumerate() {
                self.instances.push(Placement {
                    prototype,
                    matrix: drape(row)?,
                    look: looks.get(i).copied().unwrap_or(0),
                });
            }
        }
        let directory = mesh.parent().context("missing site folder")?.join("trees");
        let mut recipes: BTreeMap<&str, (usize, f32)> = BTreeMap::new();
        for p in &self.plants {
            if let Some(&(first, size)) = recipes.get(p.species.as_str()) {
                let matrix = Mat4::from_scale_rotation_translation(
                    Vec3::splat(p.scale / size),
                    Quat::from_rotation_z(p.angle),
                    p.root.into(),
                );
                // A TreeGen recipe has one bark and one leaf BLAS. Share
                // the local wind deformation and both sets of previous positions.
                for prototype in first..first + 2 {
                    self.instances.push(Placement {
                        prototype,
                        matrix,
                        look: 0,
                    });
                }
                continue;
            }
            let name = directory.join(format!("{}.treegen", p.species));
            let mut source = tree::load(&name)
                .with_context(|| format!("opening planted tree {}", name.display()))?;
            ensure!(
                scene.vertices.len() + source.vertices.len() <= VERTEX_BUDGET
                    && (scene.indices.len() + source.indices.len()) / 3 <= TRIANGLE_BUDGET,
                "site exceeds native geometry budget"
            );
            // Keep foliage in the local rest frame for the wind solver.
            ensure!(source.parts.len() == 2, "expected bark and leaf geometry");
            recipes.insert(&p.species, (scene.parts.len(), p.scale));
            let placement =
                Mat4::from_rotation_translation(Quat::from_rotation_z(p.angle), p.root.into());
            let addresses = {
                if scene.maps == [0] {
                    scene.maps.clear();
                }
                // TGE1 has a bark and a leaf record. Pad both, even on a
                // very large site where only every eighth word is exact.
                let split = 2 + 3 * source.maps[0] as usize * source.maps[1] as usize;
                [&source.maps[..split], &source.maps[split..]].map(|plane| {
                    let first = scene.maps.len().next_multiple_of(16);
                    scene.maps.resize(first, 0);
                    scene.maps.extend_from_slice(plane);
                    first
                })
            };
            ensure!(
                scene.maps.len() <= crate::scene::MAP_WORDS,
                "excessive site textures"
            );
            for v in &mut source.vertices {
                v.position = (v.position.truncate() * p.scale).extend(v.position.w);
                v.uv.z = map_address(addresses[usize::from(v.uv.z > 0.)])?;
            }
            let base = scene.vertices.len() as u32;
            for part in &mut source.parts {
                part.placement = placement;
                part.first += (scene.indices.len() / 3) as u32;
            }
            scene.wind.resize(scene.vertices.len(), 0);
            scene.wind.append(&mut source.wind);
            scene.vertices.append(&mut source.vertices);
            scene
                .indices
                .extend(source.indices.into_iter().map(|id| id + base));
            scene.parts.append(&mut source.parts);
        }
        ensure!(
            scene.parts.len() + self.instances.len() <= INSTANCE_LIMIT,
            "site exceeds the motion buffer's instance id range"
        );
        Ok(())
    }
}

impl Plant {
    fn validate(&self) -> Result<()> {
        ensure!(
            !self.species.is_empty()
                && self.species.len() <= 64
                && self
                    .species
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || b == b'-')
                && Vec3::from(self.root).is_finite()
                && self.angle.is_finite()
                && (0.25..=3.).contains(&self.scale),
            "invalid TreeGen planting record"
        );
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn placement_layers_preserve_the_prototype_and_reject_partial_updates() {
        let mut s: Site = serde_json::from_str(
            r#"{
            "lower":[0,0],"pitch":1,"shape":[2,2],"height_mm":[0,0,0,0],"barriers":[],
            "plants":[{"species":"oak","root":[0,0,0],"angle":0,"scale":0.8}]}"#,
        )
        .unwrap();
        let row = r#"{"species":"oak","root":[2,3,1],"angle":0.5,"scale":1.2}"#;
        for invalid in [
            row.replace("oak", "unknown"),
            row.replace("1.2", "-1"),
            "null".to_owned(),
        ] {
            assert!(
                s.append_plantings(format!("[{row},{invalid}]").as_bytes())
                    .is_err()
            );
            assert_eq!(s.plants.len(), 1);
        }
        s.append_plantings(format!("[{row}]").as_bytes()).unwrap();
        assert_eq!(s.plants[0].scale, 0.8);
        assert_eq!(s.plants[1].root, [2., 3., 1.]);
    }

    #[test]
    fn world_slope_is_applied_after_plant_heading() {
        let m = drape([17., 6., -2., std::f32::consts::FRAC_PI_2, 1.25, 0.35, -0.2]).unwrap();
        let actual = m.transform_point3(Vec3::new(0.3, 0.4, 0.1));
        let expected = Vec3::new(16.5, 6.375, -2. - 0.5 * 0.35 - 0.375 * 0.2 + 0.125);
        assert!(actual.abs_diff_eq(expected, 2.0e-6));
        assert!(m.determinant() > 0.);
        let up = m
            .inverse()
            .transpose()
            .transform_vector3(Vec3::Z)
            .normalize();
        assert!(up.abs_diff_eq(Vec3::new(-0.35, 0.2, 1.).normalize(), 2.0e-6));
        for i in 0..7 {
            let mut a = [1.; 7];
            a[i] = f32::NAN;
            assert!(drape(a).is_err());
        }
        assert!(drape([1., 1., 1., 1., 0., 0., 0.]).is_err());
        assert!(drape([1., 1., 1., 1., 1., 1.8, 1.8]).is_err());
    }

    #[test]
    fn reject_invalid_plant_and_ragged_ground() {
        let mut s = Site {
            place: Default::default(),
            lower: [-7.0, -3.0],
            pitch: 0.25,
            shape: [3, 2],
            height_mm: vec![0; 6],
            barriers: vec![[-5.0, 7.5, -3.0, 8.0]],
            plants: vec![],
            patches: BTreeMap::new(),
            solids: Default::default(),
            doors: vec![],
            lofts: vec![],
            first: BTreeMap::new(),
            looks: BTreeMap::new(),
            instances: vec![],
            trough: None,
            gate: None,
            fires: vec![],
            interiors: vec![],
            smokes: vec![],
            clay: [0.; 4],
            stands: [0.; 3],
            clear: 0.,
            glare: 0.,
            lamps: vec![],
            seats: vec![],
            waters: vec![],
            deep: vec![],
            open: false,
            streets: vec![],
            pond: None,
        };
        assert!(s.validate().is_ok());
        assert_eq!(s.upper(), Vec2::new(-6.5, -2.75));
        s.patches.insert("Tiles".into(), vec![[0.; 7]; 2]);
        s.looks.insert("Tiles".into(), vec![9]);
        assert!(s.validate().is_err());
        s.looks.insert("Tiles".into(), vec![9, 74]);
        assert!(s.validate().is_ok());
        s.height_mm.pop();
        assert!(s.validate().is_err());
        // Two bytes to each height, in a file beside the site.
        let mesh = std::env::temp_dir().join(format!("heights-{}.bin", std::process::id()));
        let kept = mesh.with_extension("heights");
        s.height_mm.clear();
        assert!(s.level(&mesh).is_err());
        std::fs::write(&kept, [0, 0, 1, 0, 255, 255, 0, 1, 0, 255]).unwrap();
        assert!(s.level(&mesh).is_err());
        std::fs::write(&kept, [0, 0, 1, 0, 255, 255, 0, 1, 0, 255, 7, 0]).unwrap();
        s.level(&mesh).unwrap();
        assert_eq!(s.height_mm, [0, 1, -1, 256, -256, 7]);
        // On a hill they have four.
        let hill = [0, 1, -1, 60_000, -60_000, 7];
        std::fs::write(&kept, hill.map(i32::to_le_bytes).concat()).unwrap();
        s.height_mm.clear();
        s.level(&mesh).unwrap();
        std::fs::remove_file(kept).unwrap();
        assert_eq!(s.height_mm, hill);
        s.plants.push(Plant {
            species: "../unexpected".into(),
            root: [0.; 3],
            angle: 1.2,
            scale: 1.,
        });
        assert!(s.validate().is_err());
        s.plants[0].species = "elder-1".into();
        assert!(s.validate().is_ok());
        s.plants.resize_with(PLANT_LIMIT + 1, || Plant {
            species: "elder-1".into(),
            root: [0.; 3],
            angle: 0.,
            scale: 1.,
        });
        assert!(s.validate().is_err());
        s.plants.pop();
        assert!(s.validate().is_ok());
        s.plants.truncate(1);
        s.smokes = vec![[0., 1., 2., 1.5]];
        assert!(s.validate().is_err());
        s.smokes.clear();
        s.clay = [1., 0., 20., 10.];
        assert!(s.validate().is_err());
        s.clay[3] = 30.;
        assert!(s.validate().is_ok());
        s.clear = 1.;
        assert!(s.validate().is_err());
        s.clear = 0.8;
        s.glare = -1.;
        assert!(s.validate().is_err());
        s.glare = 0.2;
        assert!(s.validate().is_ok());
        s.fires = vec![[0., 1., 2., 1.]; 9];
        assert!(s.validate().is_err());
        s.fires.clear();
        s.interiors.push(Interior {
            center: [0.; 3],
            half: [2.; 3],
            angle: 0.,
            stops: 2.,
            ends: [0.; 2],
            openings: vec![[0., -1., 2., 0.3, 0.4, 0.7]],
        });
        assert!(s.validate().is_ok());
        let mut out = [glam::Vec4::ZERO; WINDOW_WORDS];
        assert_eq!(s.interiors[0].apertures(&mut out), 1);
        assert_eq!(out[0].w, 0.7);
        assert_eq!(out[1].z, 2.);
        assert_eq!(out[1].w, 1.4);
        s.interiors[0]
            .openings
            .resize(MAX_OPENINGS, [0., -1., 2., 0.3, 0.4, 0.7]);
        assert!(s.validate().is_ok());
        assert_eq!(s.interiors[0].apertures(&mut out), MAX_OPENINGS);
        assert_eq!(out[WINDOW_WORDS - 1].w, 1.4);
        s.interiors[0].openings.push([0., -1., 2., 0.3, 0.4, 0.7]);
        assert!(s.validate().is_err());
        s.interiors[0].openings = vec![[0., 0., 1., 0., 0., 1.]];
        assert!(s.validate().is_err());
    }

    #[test]
    fn sun_footprint_has_the_area_and_inverse_basis_of_the_projected_door() {
        let mut room = Interior {
            center: [10., -2., 2.],
            half: [4., 3., 2.],
            angle: 0.,
            stops: 4.,
            ends: [0.; 2],
            openings: vec![[10., -5., 1., 0.6, 0., 1.], [12., -5., 1.6, 0.2, 0., 0.3]],
        };
        let light = Vec3::new(0.75, -1., 1.).normalize();
        let [target, u, v] = room.sun_footprint(light);
        assert!(target.abs_diff_eq(Vec4::new(9.25, -4., 0., 2.4), 1.0e-5));
        for [x, y] in [[0.3, -0.2], [-1., 1.], [1., 1.]] {
            let p = x * Vec2::new(u.x, u.y) + y * Vec2::new(v.x, v.y);
            assert!((p.dot(Vec2::new(u.z, u.w)) - x).abs() < 1.0e-5);
            assert!((p.dot(Vec2::new(v.z, v.w)) - y).abs() < 1.0e-5);
        }
        for direction in [Vec3::X, Vec3::Z, -light, Vec3::new(0., 1., 1.).normalize()] {
            assert_eq!(room.sun_footprint(direction), [Vec4::ZERO; 3]);
        }
        room.openings.clear();
        assert_eq!(room.sun_footprint(light), [Vec4::ZERO; 3]);
    }

    #[test]
    fn connected_bays_share_air_bounds_in_camera_order() {
        let base = Interior {
            center: [0., 0., 1.],
            half: [4., 2., 2.],
            angle: 0.,
            stops: 3.,
            ends: [0.; 2],
            openings: vec![[0., 2., 1., 0.5, 0., 0.75]],
        };
        let mut rooms = vec![base; 4];
        rooms[1].center[0] = 7.;
        rooms[2].openings.clear();
        rooms[3].openings.clear();
        let mut bounds = [[Vec4::ZERO; 2]; MAX_INTERIORS];
        let eye = Vec3::new(6., 0., 1.);
        let primary = Interior::at_eye(&rooms, eye).1.unwrap();
        assert_eq!(primary.air_space(&rooms, eye, &mut bounds), 2);
        assert_eq!(bounds[0][0].x, -1.);
        assert_eq!(bounds[1][0].x, 6.);
        assert_eq!(rooms[2].air_space(&rooms, eye, &mut bounds), 1);
    }

    #[test]
    fn exposure_tracks_an_oblique_door_and_fades_outside() {
        let zone = Interior {
            center: [1., 0., 1.],
            half: [4., 2., 1.8],
            angle: std::f32::consts::FRAC_PI_2,
            stops: 3.,
            ends: [2., 1.],
            openings: vec![],
        };
        let view = |eye| Interior::at_eye(std::slice::from_ref(&zone), eye);
        let inside = Vec3::new(1., 3., 1.);
        let (stops, selected) = view(inside);
        assert_eq!(stops, zone.adjustment(inside));
        let [eye, half] = selected.unwrap().air_bounds(inside);
        assert!(eye.truncate().abs_diff_eq(Vec3::new(3., 0., 0.), 1.0e-5));
        assert!(eye.w.abs() < 1.0e-6 && (half.w - 1.).abs() < 1.0e-6);
        assert!(view(Vec3::new(6., 0., 1.)).1.is_none());
        let at = |x| zone.adjustment(Vec3::new(x, 0., 1.));
        assert_eq!(at(1.), 3.);
        assert!((at(3.) - 1.5).abs() < 1e-5);
        assert!(at(3.25) < at(3.));
        assert_eq!(at(4.), 0.);
        assert_eq!(zone.adjustment(Vec3::new(1., -3., 1.)), 5.);
        assert_eq!(zone.adjustment(Vec3::new(1., 3., 1.)), 4.);
    }
}
