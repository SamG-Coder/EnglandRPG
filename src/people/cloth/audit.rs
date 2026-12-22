//! Optional layer audit for a complete fitting. Pose every item exactly as
//! articulate.comp does, then measure how much of an inner surface comes out
//! through the garment over it. No GPU, no pictures and no tolerance by eye.
//! "Seen" is the part of an overlap that nothing hides from at least one of 13
//! sides. The rest lies under a further garment or between two limbs.
//!
//!     CLOTH_FIT=.../resident.json cargo test --release audit_layers -- --ignored --nocapture
//!
//! CLOTH_POSES and CLOTH_ACTOR replay one actor of a recorded fight. Without
//! them the fitted walk is used. CLOTH_DUMP writes selected posed meshes.
//! CLOTH_BASE is a fitting that supplies any mesh missing from a trial.
//! CLOTH_WHERE lists so many places with the most overlap for every pair.
//! CLOTH_UNEVEN drops frames, so 17 to 100 ms pass between the poses.
//! CLOTH_ONLY=body,shirt counts just these layers, which is much quicker.
use super::*;
use crate::people::{
    Frame, JOINTS, Rigid, Walk,
    skeleton::{ARM, FOREARM, HAND, finger, limb},
    weights,
};
use anyhow::{Context, Result, ensure};
use serde::Deserialize;
use std::{
    collections::{BTreeMap, HashMap, HashSet},
    fs::File,
    io::{BufRead, BufReader, Read, Write},
    path::{Path, PathBuf},
    sync::{Mutex, atomic},
    time::Instant,
};

#[derive(Deserialize)]
struct Fitting {
    yaw: f32,
    motion: Walk,
    items: Vec<Item>,
}

#[derive(Deserialize)]
struct Item {
    slot: String,
    asset: String,
    vertices: usize,
    triangles: usize,
    fabric: Option<Fabric>,
    sections: Vec<Section>,
}

#[derive(Deserialize)]
struct Section {
    layer: String,
    triangles: usize,
}

#[derive(Deserialize)]
struct Pose {
    time: f32,
    root: [f32; 3],
    facing: [f32; 4],
    joints: Vec<[f32; 7]>,
}

/// Which tube of the clothing a point belongs to. A sleeve lying against the
/// ribs is not a hole in the shirt body, so only like is compared with like.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
enum Tube {
    Arm(usize),
    Trunk,
    Leg(usize),
    Bare,
}

struct Mesh {
    slot: String,
    rest: Vec<Vec3>,
    normal: Vec<Vec3>,
    faces: Vec<[u32; 3]>,
    tube: Vec<Tube>,
    /// Area share of each vertex in square metres.
    area: Vec<f32>,
    /// Within a few millimetres of an open edge.
    rim: Vec<bool>,
    /// Close to the armhole, where a sleeve and its body panel must meet.
    joined: Vec<bool>,
    skin: Vec<Weights>,
    links: Option<(Vec<Attachment>, bool)>,
}

fn floats(file: &mut impl Read, n: usize) -> Result<Vec<f32>> {
    let mut v = vec![0f32; n];
    file.read_exact(bytemuck::cast_slice_mut(&mut v))?;
    Ok(v)
}

fn load(root: &Path, item: &Item, walk: &Walk, pattern: Option<&Pattern>) -> Result<Option<Mesh>> {
    let name = format!("{}.bin", item.asset);
    let mut path = root.join(&name);
    if let (false, Some(base)) = (path.exists(), std::env::var_os("CLOTH_BASE")) {
        path = Path::new(&base).join(name);
    }
    let mut file = BufReader::new(File::open(path)?);
    let raw = floats(&mut file, item.vertices * 16)?;
    let mut index = vec![0u32; item.triangles * 3];
    file.read_exact(bytemuck::cast_slice_mut(&mut index))?;
    // Only opaque skin matters on the body. Hair and eyes are separate.
    let mut faces = vec![];
    // Linen that came with the body moves with the hips, never with an arm.
    let mut lower = vec![item.slot != "body"; item.vertices];
    let mut at = 0;
    for s in &item.sections {
        let end = at + s.triangles;
        if s.layer == "cloth" {
            for &k in &index[at * 3..end * 3] {
                lower[k as usize] = true;
            }
        }
        if item.slot != "body" || matches!(s.layer.as_str(), "skin" | "cloth") {
            faces.extend(
                index[at * 3..end * 3]
                    .chunks_exact(3)
                    .map(|t| [t[0], t[1], t[2]]),
            );
        }
        at = end;
    }
    if faces.is_empty() {
        return Ok(None);
    }
    let mut ids = vec![u32::MAX; item.vertices];
    let mut used = vec![];
    for f in &mut faces {
        for k in f {
            let id = &mut ids[*k as usize];
            if *id == u32::MAX {
                *id = used.len() as u32;
                used.push(*k as usize);
            }
            *k = *id;
        }
    }
    let point = |i: usize| Vec3::from_slice(&raw[i * 16..]);
    let rest: Vec<_> = used.iter().map(|&i| point(i)).collect();
    let normal = used
        .iter()
        .map(|&i| Vec3::from_slice(&raw[i * 16 + 4..]))
        .collect();
    let skin: Vec<_> = rest
        .iter()
        .zip(&used)
        .map(|(&p, &i)| {
            let region = if lower[i] {
                Region::Lower
            } else {
                Region::Body
            };
            weights(p, walk, region, None)
        })
        .collect();
    let links = pattern.map(|p| {
        let list: Vec<_> = used.iter().map(|&i| p.attachments[i]).collect();
        (list, !p.sleeves.is_empty())
    });
    let h = walk.stature;
    let tube = rest
        .iter()
        .enumerate()
        .map(|(i, p)| {
            let side = usize::from(p.x > 0.);
            if let Some(pattern) = pattern.filter(|p| !p.sleeves.is_empty()) {
                let a = pattern.attachments[used[i]];
                let on = a
                    .corner
                    .iter()
                    .filter(|&&k| pattern.sleeves[k as usize] > 127)
                    .count();
                return if on >= 3 {
                    Tube::Arm(side)
                } else {
                    Tube::Trunk
                };
            }
            let leg = p.z < 0.80 + 0.696 * h && p.x.abs() > 0.012;
            if item.slot != "body" {
                return match item.slot.as_str() {
                    "girdle" | "buckle" => Tube::Trunk,
                    "braies" if !leg => Tube::Trunk,
                    _ => Tube::Leg(side),
                };
            }
            // The wearer's own neck, hands and head are meant to be seen.
            let joint = skin[i].dominant();
            let part = (joint >= limb(0) && joint < finger(0, 0)).then(|| (joint - limb(0)) % 8);
            match part {
                Some(ARM | FOREARM) => Tube::Arm(side),
                Some(HAND) => Tube::Bare,
                None if joint >= finger(0, 0) => Tube::Bare,
                _ if p.z > 1.40 + 0.956 * h => Tube::Bare,
                _ if leg => Tube::Leg(side),
                _ => Tube::Trunk,
            }
        })
        .collect();
    let mut area = vec![0f32; rest.len()];
    let mut edges = HashMap::<(u32, u32), u32>::new();
    for f in &faces {
        let [a, b, c] = f.map(|k| rest[k as usize]);
        let s = (b - a).cross(c - a).length() / 6.;
        for &k in f {
            area[k as usize] += s;
        }
    }
    // Seams duplicate vertices. Weld by position before looking for an edge.
    let key = |p: Vec3| (p * 20000.).round().as_ivec3().to_array();
    let mut weld = HashMap::new();
    let same: Vec<u32> = rest
        .iter()
        .enumerate()
        .map(|(i, &p)| *weld.entry(key(p)).or_insert(i as u32))
        .collect();
    if item.slot != "body" {
        for f in &faces {
            for i in 0..3 {
                let (a, b) = (same[f[i] as usize], same[f[(i + 1) % 3] as usize]);
                *edges.entry((a.min(b), a.max(b))).or_default() += 1;
            }
        }
    }
    let open: Vec<Vec3> = edges
        .iter()
        .filter(|e| *e.1 == 1)
        .map(|((a, _), _)| rest[*a as usize])
        .collect();
    let grid = Grid::new(&open, 0.012);
    let rim = rest
        .iter()
        .map(|&p| grid.nearest(&open, p, 0.012, |_| true).is_some())
        .collect();
    let mut joined = vec![false; rest.len()];
    if let Some(p) = pattern.filter(|p| !p.sleeves.is_empty()) {
        let on = |k: usize| p.sleeves[k] > 127;
        let mut seam: Vec<Vec3> = p
            .cells
            .iter()
            .filter(|c| c.iter().any(|&k| on(k.into())) && !c.iter().all(|&k| on(k.into())))
            .flat_map(|c| c.map(|k| p.nodes[k as usize].point))
            .collect();
        // The pieces of a hanging garment meet at nodes in the same place.
        let sides = [false, true].map(|side| {
            let own = p.nodes.iter().enumerate().filter(|&(k, _)| on(k) == side);
            own.map(|(_, n)| key(n.point)).collect::<HashSet<_>>()
        });
        let shared = sides[0].intersection(&sides[1]);
        seam.extend(shared.map(|&k| glam::IVec3::from(k).as_vec3() / 20000.));
        let near = Grid::new(&seam, 0.02);
        for (j, &p) in joined.iter_mut().zip(&rest) {
            *j = near.nearest(&seam, p, 0.045, |_| true).is_some();
        }
    }
    Ok(Some(Mesh {
        slot: item.slot.clone(),
        rest,
        normal,
        faces,
        tube,
        area,
        rim,
        joined,
        skin,
        links,
    }))
}

/// Uniform cells over a posed point set.
struct Grid {
    cell: f32,
    low: Vec3,
    size: [usize; 3],
    first: Vec<u32>,
    list: Vec<u32>,
}

impl Grid {
    fn new(points: &[Vec3], cell: f32) -> Self {
        let mut low = Vec3::INFINITY;
        let mut high = Vec3::NEG_INFINITY;
        for &p in points {
            low = low.min(p);
            high = high.max(p);
        }
        if points.is_empty() {
            (low, high) = (Vec3::ZERO, Vec3::ZERO);
        }
        let size = ((high - low) / cell)
            .as_uvec3()
            .to_array()
            .map(|k| k as usize + 1);
        let mut first = vec![0u32; size.iter().product::<usize>() + 1];
        let at = |p: Vec3| {
            let c = ((p - low) / cell).as_uvec3().to_array().map(|k| k as usize);
            c[0] + size[0] * (c[1] + size[1] * c[2])
        };
        for &p in points {
            first[at(p) + 1] += 1;
        }
        for i in 1..first.len() {
            first[i] += first[i - 1];
        }
        let mut fill = first.clone();
        let mut list = vec![0; points.len()];
        for (i, &p) in points.iter().enumerate() {
            let k = &mut fill[at(p)];
            list[*k as usize] = i as u32;
            *k += 1;
        }
        Self {
            cell,
            low,
            size,
            first,
            list,
        }
    }

    fn nearest(
        &self,
        points: &[Vec3],
        p: Vec3,
        reach: f32,
        keep: impl Fn(usize) -> bool,
    ) -> Option<(usize, f32)> {
        let lo = (p - reach - self.low) / self.cell;
        let hi = (p + reach - self.low) / self.cell;
        let mut best = None;
        let mut limit = reach * reach;
        let range = |k: usize| {
            let a = lo[k].floor().max(0.) as usize;
            let b = (hi[k].floor().max(-1.) as isize).min(self.size[k] as isize - 1);
            a..(b + 1).max(a as isize) as usize
        };
        for z in range(2) {
            for y in range(1) {
                for x in range(0) {
                    let c = x + self.size[0] * (y + self.size[1] * z);
                    for &i in &self.list[self.first[c] as usize..self.first[c + 1] as usize] {
                        let d = points[i as usize].distance_squared(p);
                        if d < limit && keep(i as usize) {
                            limit = d;
                            best = Some(i as usize);
                        }
                    }
                }
            }
        }
        best.map(|i| (i, limit.sqrt()))
    }
}

impl Mesh {
    /// The same arithmetic as articulate.comp.
    fn pose(
        &self,
        bones: &[[[f32; 4]; 2]; JOINTS],
        base: &[Vec3],
        moved: &[Correction],
    ) -> (Vec<Vec3>, Vec<Vec3>) {
        let mut points = Vec::with_capacity(self.rest.len());
        let mut normals = Vec::with_capacity(self.rest.len());
        for i in 0..self.rest.len() {
            let Some((links, fitted)) = &self.links else {
                let r = self.skin[i].resolve(bones);
                points.push(r.point(self.rest[i]));
                normals.push(r.rotation * self.normal[i]);
                continue;
            };
            let a = links[i];
            let [u, v] = a.uv.map(|t| f32::from(t) / 65535.);
            let mix = [(1. - u) * (1. - v), u * (1. - v), (1. - u) * v, u * v];
            let mut p = Vec3::ZERO;
            let mut n = self.normal[i];
            if !fitted {
                let r = self.skin[i].resolve(bones);
                p = r.point(self.rest[i]);
                n = r.rotation * n;
            }
            let mut turn = Vec4::ZERO;
            let mut anchor = Vec3::ZERO;
            for (k, w) in a.corner.into_iter().zip(mix) {
                let c = moved[k as usize];
                p += c.displacement.truncate() * w;
                turn += c.rotation * if turn.dot(c.rotation) < 0. { -w } else { w };
                anchor += base[k as usize] * w;
            }
            let turn = Quat::from_vec4(turn.normalize());
            if *fitted {
                p += turn * (self.rest[i] - anchor);
            }
            points.push(p);
            normals.push(turn * n);
        }
        (points, normals)
    }
}

/// Seen and whole overlap in cubes of 50 mm of the fitted pose.
type Places = HashMap<[i32; 3], [f64; 2]>;

/// Depth of the whole figure from one side. It tells an overlap that a player
/// can see from one that lies hidden between two legs or under a sleeve.
struct Look {
    right: Vec3,
    up: Vec3,
    toward: Vec3,
    low: Vec2,
    size: [usize; 2],
    depth: Vec<f32>,
}

const PIXEL: f32 = 0.002;

impl Look {
    /// From level all round to straight above, but not from under the ground.
    fn sides() -> impl Iterator<Item = Vec3> {
        let ring = |n: usize, rise: f32| {
            (0..n).map(move |k| {
                let a = k as f32 / n as f32 * std::f32::consts::TAU;
                Vec3::new(a.cos(), a.sin(), rise).normalize()
            })
        };
        ring(8, 0.).chain(ring(4, 1.)).chain([Vec3::Z])
    }

    fn new(toward: Vec3, meshes: &[Mesh], posed: &[(Vec<Vec3>, Vec<Vec3>)]) -> Self {
        let right = toward.any_orthonormal_vector();
        let up = toward.cross(right);
        let place = |p: &Vec3| Vec3::new(p.dot(right) / PIXEL, p.dot(up) / PIXEL, p.dot(toward));
        let flat: Vec<Vec<Vec3>> = posed
            .iter()
            .map(|(points, _)| points.iter().map(place).collect())
            .collect();
        let (mut low, mut high) = (Vec3::INFINITY, Vec3::NEG_INFINITY);
        for &p in flat.iter().flatten() {
            low = low.min(p);
            high = high.max(p);
        }
        let size = (high - low).truncate().as_uvec2().to_array();
        let size = size.map(|k| k as usize + 2);
        let mut look = Self {
            right,
            up,
            toward,
            low: low.truncate(),
            size,
            depth: vec![f32::NEG_INFINITY; size[0] * size[1]],
        };
        for (m, flat) in meshes.iter().zip(&flat) {
            for f in &m.faces {
                look.draw(f.map(|k| flat[k as usize]));
            }
        }
        look
    }

    fn draw(&mut self, corners: [Vec3; 3]) {
        let [a, b, c] = corners.map(|p| p - self.low.extend(0.));
        let first = a.min(b).min(c).ceil().max(Vec3::ZERO);
        let last = a.max(b).max(c).floor();
        let (u, v) = (b - a, c - a);
        let area = u.truncate().perp_dot(v.truncate());
        if area.abs() < 1e-9 || last.x < first.x || last.y < first.y {
            return;
        }
        for y in first.y as usize..=last.y as usize {
            for x in first.x as usize..=last.x as usize {
                let p = Vec2::new(x as f32, y as f32) - a.truncate();
                let s = p.perp_dot(v.truncate()) / area;
                let t = u.truncate().perp_dot(p) / area;
                if s >= 0. && t >= 0. && s + t <= 1. {
                    let at = &mut self.depth[y * self.size[0] + x];
                    *at = at.max(a.z + s * u.z + t * v.z);
                }
            }
        }
    }

    /// Nothing lies more than two millimetres in front of the point.
    fn sees(&self, p: Vec3) -> bool {
        let at = Vec2::new(p.dot(self.right), p.dot(self.up)) / PIXEL - self.low;
        let [x, y] = at.round().as_uvec2().to_array().map(|k| k as usize);
        p.dot(self.toward) > self.depth[y * self.size[0] + x] - 0.002
    }
}

#[derive(Default, Clone)]
struct Tally {
    covered: f64,
    through: f64,
    peak: f64,
    seen: f64,
    seen_peak: f64,
    worst: f32,
    worst_at: f32,
    frames: u32,
    places: Places,
    /// Seen overlap in every frame that has any.
    when: Vec<(f64, usize)>,
}

#[derive(Default)]
struct Overlap {
    covered: f64,
    area: f64,
    seen: f64,
    worst: f32,
    places: Places,
}

impl Overlap {
    fn add(&mut self, m: &Mesh, i: usize, p: Vec3, depth: f32, looks: &[Look]) {
        // Half a millimetre is below the thickness of either cloth.
        if depth > 0.0005 {
            let area = f64::from(m.area[i]);
            let seen = f64::from(u8::from(looks.iter().any(|l| l.sees(p)))) * area;
            self.area += area;
            self.seen += seen;
            self.worst = self.worst.max(depth);
            let place = (m.rest[i] / 0.05).floor().as_ivec3().to_array();
            let sum = self.places.entry(place).or_default();
            *sum = [sum[0] + seen, sum[1] + area];
        }
    }
}

/// Area of `inner` lying outside `outer` in square metres. Points near an
/// opening are not covered and points beyond reach have no partner. A calf
/// that is folded against the outside of a skirt faces it and has not come
/// through.
fn through(
    inner: (&Mesh, &[Vec3], &[Vec3]),
    outer: (&Mesh, &[Vec3], &[Vec3]),
    grid: &Grid,
    looks: &[Look],
) -> Overlap {
    let mut sum = Overlap::default();
    let (a, points, facing) = inner;
    let (b, over, normal) = outer;
    for i in 0..points.len() {
        if a.tube[i] == Tube::Bare || a.area[i] == 0. {
            continue;
        }
        let like = |k: usize| match (a.tube[i], b.tube[k]) {
            (Tube::Arm(x), Tube::Arm(y)) | (Tube::Leg(x), Tube::Leg(y)) => x == y,
            (Tube::Arm(_), _) | (_, Tube::Arm(_)) | (Tube::Trunk, Tube::Leg(_)) => false,
            _ => true,
        };
        let near = |reach| grid.nearest(over, points[i], reach, like);
        let Some((k, _)) = near(0.007).or_else(|| near(0.03)) else {
            continue;
        };
        if b.rim[k] {
            continue;
        }
        sum.covered += f64::from(a.area[i]);
        if facing[i].dot(normal[k]) > 0. {
            let p = points[i];
            sum.add(a, i, p, (p - over[k]).dot(normal[k]), looks);
        }
    }
    sum
}

/// Area of a sleeve that has sunk through the body panel of its own garment.
fn sunk(m: &Mesh, points: &[Vec3], normal: &[Vec3], grid: &Grid, looks: &[Look]) -> Overlap {
    let mut sum = Overlap::default();
    for i in 0..points.len() {
        if !matches!(m.tube[i], Tube::Arm(_)) || m.joined[i] || m.area[i] == 0. {
            continue;
        }
        sum.covered += f64::from(m.area[i]);
        let body = |k: usize| m.tube[k] == Tube::Trunk;
        let near = |reach| grid.nearest(points, points[i], reach, body);
        let Some((k, _)) = near(0.007).or_else(|| near(0.03)) else {
            continue;
        };
        if !m.rim[k] {
            let p = points[i];
            sum.add(m, i, p, (points[k] - p).dot(normal[k]), looks);
        }
    }
    sum
}

/// How far each cuff has slid from the wrist towards the fingers, in metres.
fn cuffs(m: &Mesh, points: &[Vec3], frame: &Frame, stature: f32) -> [f32; 2] {
    [0, 1].map(|side| {
        let hand = frame.joints[limb(side) + HAND];
        let back = hand.rotation.conjugate();
        let wrist = 0.854 + 0.478 * stature;
        let mut reach = f32::NEG_INFINITY;
        for (i, p) in points.iter().enumerate() {
            if m.tube[i] == Tube::Arm(side) && m.rim[i] {
                reach = reach.max(wrist - (back * (*p - hand.offset)).z);
            }
        }
        reach
    })
}

fn frames(fit: &Fitting) -> Result<Vec<Frame>> {
    let Ok(path) = std::env::var("CLOTH_POSES") else {
        let end = ((fit.motion.end() + 0.6) * 60.) as usize;
        let facing = Quat::from_rotation_z(fit.yaw);
        return Ok((0..end)
            .map(|i| {
                let mut f = fit.motion.sample(i as f32 / 60.);
                f.facing = Some(facing);
                f.root = facing * f.root;
                f
            })
            .collect());
    };
    let actor: usize = std::env::var("CLOTH_ACTOR")
        .unwrap_or_default()
        .parse()
        .unwrap_or(0);
    BufReader::new(File::open(path)?)
        .lines()
        .map(|line| {
            let mut poses: Vec<Pose> = serde_json::from_str(&line?)?;
            ensure!(actor < poses.len(), "no such actor");
            let p = poses.swap_remove(actor);
            ensure!(p.joints.len() == JOINTS, "wrong skeleton");
            Ok(Frame {
                time: p.time,
                root: p.root.into(),
                facing: Some(Quat::from_array(p.facing).normalize()),
                joints: std::array::from_fn(|i| {
                    let [x, y, z, w, a, b, c] = p.joints[i];
                    Rigid {
                        rotation: Quat::from_xyzw(x, y, z, w).normalize(),
                        offset: Vec3::new(a, b, c),
                    }
                }),
            })
        })
        .collect()
}

/// Even ground through the places where both men of a recording stood.
fn slope() -> Result<Option<impl Fn(Vec2) -> f32 + Send + 'static>> {
    let Ok(path) = std::env::var("CLOTH_POSES") else {
        return Ok(None);
    };
    let mut points = vec![];
    for line in BufReader::new(File::open(path)?).lines().step_by(20) {
        let poses: Vec<Pose> = serde_json::from_str(&line?)?;
        points.extend(poses.iter().map(|p| Vec3::from(p.root)));
    }
    let centre = points.iter().sum::<Vec3>() / points.len() as f32;
    let (mut a, mut b) = (glam::Mat2::from_diagonal(Vec2::splat(0.01)), Vec2::ZERO);
    for p in points {
        let d = p - centre;
        a += glam::Mat2::from_cols(d.truncate() * d.x, d.truncate() * d.y);
        b += d.truncate() * d.z;
    }
    let grade = a.inverse() * b;
    Ok(Some(move |p: Vec2| {
        centre.z + grade.dot(p - centre.truncate())
    }))
}

struct Dressed {
    sim: Simulation,
    meshes: Vec<Mesh>,
    base: Vec<Vec3>,
    /// Ends and length of every thread of the hanging garments.
    threads: Vec<([usize; 2], f32)>,
}

/// Taut length of each step of the cloth from one node to the next.
fn threads(p: &Pattern, start: usize) -> Vec<([usize; 2], f32)> {
    let Some(hang) = &p.hang else {
        return vec![];
    };
    let mut all = vec![];
    let mut node = 0;
    for &shape in &hang.pieces {
        let [h, w] = shape.map(usize::from);
        for i in 0..h * w {
            let [right, up] = hang.threads[node].taut;
            let sides = [
                (i % w + 1 < w, node + 1, right),
                (i / w + 1 < h, node + w, up),
            ];
            for (_, other, taut) in sides.into_iter().filter(|s| s.0) {
                let chord = p.nodes[node].point.distance(p.nodes[other].point);
                all.push(([start + node, start + other], taut.max(chord)));
            }
            node += 1;
        }
    }
    all
}

fn dressed(path: &Path, fit: &Fitting) -> Result<Dressed> {
    let root = path.parent().context("fitting folder")?;
    let mut budget = Budget::default();
    let walk = Arc::new(serde_json::from_value::<Walk>(
        serde_json::from_reader::<_, serde_json::Value>(File::open(path)?)?["motion"].take(),
    )?);
    let mut sim = Simulation::new(walk.clone(), Quat::from_rotation_z(fit.yaw));
    if let Some(ground) = slope()? {
        sim.stand_on(ground);
    }
    let mut meshes = vec![];
    let mut base = vec![];
    let mut taut = vec![];
    let mut hung = (0, vec![]);
    let only = std::env::var("CLOTH_ONLY").unwrap_or_default();
    for item in &fit.items {
        let mut pattern = item
            .fabric
            .map(|f| {
                let name = root.join(format!("{}.cloth", item.asset));
                Pattern::load(&name, f, item.vertices, &mut budget)
            })
            .transpose()?;
        let mut start = base.len() as u16;
        if let Some(p) = &mut pattern {
            if p.rides {
                start = hung.0;
                p.sleeves.clone_from(&hung.1);
            } else if p.hang.is_some() {
                hung = (start, p.sleeves.clone());
            }
        }
        let wanted = only.is_empty() || only.split(',').any(|s| s == item.slot);
        let mut mesh = if wanted {
            load(root, item, &walk, pattern.as_ref())?
        } else {
            None
        };
        if let Some(p) = &pattern {
            sim.add(p, Region::Lower, &mut vec![]);
            taut.extend(threads(p, base.len()));
            if !p.rides {
                base.extend(p.nodes.iter().map(|n| n.point));
            }
            for (links, _) in mesh.iter_mut().filter_map(|m| m.links.as_mut()) {
                for a in links {
                    a.corner = a.corner.map(|k| k + start);
                }
            }
        }
        meshes.extend(mesh);
    }
    Ok(Dressed {
        sim,
        meshes,
        base,
        threads: taut,
    })
}

#[test]
#[ignore = "uses a complete local fitting"]
fn audit_layers() -> Result<()> {
    let path = PathBuf::from(std::env::var("CLOTH_FIT")?);
    let fit: Fitting = serde_json::from_reader(File::open(&path)?)?;
    fit.motion.validate()?;
    let Dressed {
        mut sim,
        meshes,
        base,
        threads,
    } = dressed(&path, &fit)?;
    let frames = frames(&fit)?;
    let every: usize = std::env::var("CLOTH_EVERY")
        .ok()
        .and_then(|s| s.parse().ok())
        .unwrap_or(6);
    let dump = std::env::var_os("CLOTH_DUMP").map(PathBuf::from);
    let picks: Vec<usize> = std::env::var("CLOTH_FRAMES")
        .unwrap_or_default()
        .split(',')
        .filter_map(|s| s.trim().parse().ok())
        .collect();
    if let Some(folder) = &dump {
        std::fs::create_dir_all(folder)?;
        for m in &meshes {
            let mut f = File::create(folder.join(format!("{}.faces", m.slot)))?;
            f.write_all(bytemuck::cast_slice(&m.faces))?;
            let mut f = File::create(folder.join(format!("{}.rest", m.slot)))?;
            f.write_all(bytemuck::cast_slice(&m.rest))?;
        }
    }
    let mut shots = vec![];
    let mut gaps = [1, 4, 2, 6, 1, 3, 5, 2].into_iter().cycle();
    let uneven = std::env::var_os("CLOTH_UNEVEN").is_some();
    let (mut due, mut counted) = (0, None);
    let mut longest = (0., 0., 0.);
    for (n, frame) in frames.iter().enumerate() {
        if uneven && n < due {
            continue;
        }
        due = n + gaps.next().unwrap();
        let moved = sim.pose(frame, Sample::default());
        let reach = threads
            .iter()
            .map(|&([a, b], taut)| moved[a].displacement.distance(moved[b].displacement) / taut);
        let mut reach: Vec<f32> = reach.collect();
        if !reach.is_empty() {
            let at = reach.len() * 999 / 1000;
            let most = reach.iter().copied().fold(0., f32::max);
            let high = *reach.select_nth_unstable_by(at, f32::total_cmp).1;
            if high > longest.0 {
                longest = (high, most, frame.time);
            }
        }
        // The first pose in each span of frames, whatever the frame rate.
        let count = counted.replace(n / every) != Some(n / every);
        let save = dump.is_some() && picks.contains(&n);
        if count || save {
            shots.push((n, count, save, moved.to_vec()));
        }
        if let (true, Some(folder)) = (save, &dump) {
            for nodes in sim.inspect(frame.root) {
                let mut f = File::create(folder.join(format!("nodes-{n:04}.bin")))?;
                f.write_all(bytemuck::cast_slice(&nodes))?;
            }
        }
    }
    let tally = Mutex::new(BTreeMap::<(usize, usize), Tally>::new());
    let reach = Mutex::new(BTreeMap::<usize, [Vec<f32>; 2]>::new());
    let next = atomic::AtomicUsize::new(0);
    let work = || -> Result<()> {
        while let Some((n, count, save, moved)) =
            shots.get(next.fetch_add(1, atomic::Ordering::Relaxed))
        {
            let frame = &frames[*n];
            let bones = frame.joints.map(Rigid::dual);
            let posed: Vec<_> = meshes
                .iter()
                .map(|m| m.pose(&bones, &base, moved))
                .collect();
            if *save {
                let folder = dump.as_ref().unwrap();
                for (m, (p, v)) in meshes.iter().zip(&posed) {
                    let mut f = File::create(folder.join(format!("{}-{n:04}.posed", m.slot)))?;
                    f.write_all(bytemuck::cast_slice(p))?;
                    f.write_all(bytemuck::cast_slice(v))?;
                }
            }
            if !count {
                continue;
            }
            let looks: Vec<_> = Look::sides()
                .map(|side| Look::new(side, &meshes, &posed))
                .collect();
            for (o, outer) in meshes.iter().enumerate().skip(1) {
                if outer.slot == "buckle" {
                    continue;
                }
                let (points, normal) = &posed[o];
                let grid = Grid::new(points, 0.008);
                let note = |i: usize, found: Overlap| {
                    let mut all = tally.lock().unwrap();
                    let t = all.entry((i, o)).or_default();
                    t.frames += 1;
                    t.covered += found.covered;
                    t.through += found.area;
                    t.peak = t.peak.max(found.area);
                    t.seen += found.seen;
                    t.seen_peak = t.seen_peak.max(found.seen);
                    if found.seen > 0. {
                        t.when.push((found.seen, *n));
                    }
                    if found.worst > t.worst {
                        t.worst = found.worst;
                        t.worst_at = frame.time;
                    }
                    for (place, [seen, area]) in found.places {
                        let sum = t.places.entry(place).or_default();
                        *sum = [sum[0] + seen, sum[1] + area];
                    }
                };
                for (i, inner) in meshes[..o].iter().enumerate() {
                    if !inner.slot.starts_with("boot") && inner.slot != "girdle" {
                        let inner = (inner, &posed[i].0[..], &posed[i].1[..]);
                        note(i, through(inner, (outer, points, normal), &grid, &looks));
                    }
                }
                if outer.tube.contains(&Tube::Arm(0)) {
                    note(o, sunk(outer, points, normal, &grid, &looks));
                    let cuff = cuffs(outer, points, frame, fit.motion.stature);
                    let mut all = reach.lock().unwrap();
                    let list = all.entry(o).or_default();
                    for (l, c) in list.iter_mut().zip(cuff) {
                        l.push(c);
                    }
                }
            }
        }
        Ok(())
    };
    let workers = match std::env::var("CLOTH_WORKERS") {
        Ok(n) => n.parse()?,
        Err(_) => std::thread::available_parallelism()?.get().div_ceil(4),
    };
    std::thread::scope(|s| {
        let all: Vec<_> = (0..workers).map(|_| s.spawn(work)).collect();
        all.into_iter()
            .try_for_each(|t| t.join().expect("audit worker"))
    })?;
    let spots = std::env::var("CLOTH_WHERE")
        .ok()
        .and_then(|s| s.parse().ok())
        .unwrap_or(0);
    println!(
        "{} frames, {} counted, {} nodes",
        frames.len(),
        shots.len(),
        sim.len()
    );
    println!(
        "{:<26}{:>10}{:>10}{:>10}{:>10}{:>10}{:>9}{:>9}",
        "through (inner > outer)",
        "seen cm2",
        "peak",
        "in all",
        "peak",
        "% of area",
        "deep mm",
        "at s"
    );
    for ((i, o), t) in tally.lock().unwrap().iter() {
        if t.covered == 0. {
            continue;
        }
        let n = f64::from(t.frames);
        let name = if i == o {
            format!("{} sleeve in body", meshes[*o].slot)
        } else {
            format!("{} > {}", meshes[*i].slot, meshes[*o].slot)
        };
        println!(
            "{name:<26}{:>10.2}{:>10.2}{:>10.2}{:>10.2}{:>10.3}{:>9.1}{:>9.2}",
            t.seen / n * 1e4,
            t.seen_peak * 1e4,
            t.through / n * 1e4,
            t.peak * 1e4,
            t.through / t.covered * 100.,
            t.worst * 1000.,
            t.worst_at
        );
        let mut places: Vec<_> = t.places.iter().collect();
        let order = |[seen, area]: &[f64; 2]| seen + 0.001 * area;
        places.sort_unstable_by(|a, b| order(b.1).total_cmp(&order(a.1)));
        for (place, [seen, area]) in places.into_iter().take(spots) {
            let [x, y, z] = place.map(|k| k * 50 + 25);
            println!(
                "    at {x:>5}{y:>6}{z:>6} mm  seen {:.2} of {:.2} cm2",
                seen / n * 1e4,
                area / n * 1e4
            );
        }
        let mut when = t.when.clone();
        when.sort_unstable_by(|a, b| b.0.total_cmp(&a.0));
        for (seen, n) in when.into_iter().take(spots) {
            println!("    at frame {n}: seen {:.2} cm2", seen * 1e4);
        }
    }
    if !threads.is_empty() {
        println!(
            "longest threads at {:.2} s: 1 in 1000 above {:.3} of its length, most {:.3}",
            longest.2, longest.0, longest.1
        );
    }
    for (o, list) in reach.lock().unwrap().iter() {
        for (side, l) in ["right", "left"].iter().zip(list) {
            println!(
                "{} {side} cuff past the wrist: mean {:.1} mm, most {:.1} mm",
                meshes[*o].slot,
                l.iter().sum::<f32>() / l.len() as f32 * 1e3,
                l.iter().copied().fold(f32::NEG_INFINITY, f32::max) * 1e3
            );
        }
    }
    Ok(())
}

/// Time only the solver, once with every worker and once on a single thread.
#[test]
#[ignore = "uses a complete local fitting"]
fn time_outfit() -> Result<()> {
    let path = PathBuf::from(std::env::var("CLOTH_FIT")?);
    let fit: Fitting = serde_json::from_reader(File::open(&path)?)?;
    let frames = frames(&fit)?;
    let root = path.parent().context("fitting folder")?;
    let build = || -> Result<Simulation> {
        let mut budget = Budget::default();
        let walk = Arc::new(serde_json::from_value::<Walk>(
            serde_json::from_reader::<_, serde_json::Value>(File::open(&path)?)?["motion"].take(),
        )?);
        let mut sim = Simulation::new(walk, Quat::from_rotation_z(fit.yaw));
        for item in &fit.items {
            if let Some(f) = item.fabric {
                let name = root.join(format!("{}.cloth", item.asset));
                let p = Pattern::load(&name, f, item.vertices, &mut budget)?;
                sim.add(&p, Region::Lower, &mut vec![]);
            }
        }
        Ok(sim)
    };
    let steps = ((frames.last().unwrap().time - frames[0].time) * RATE)
        .round()
        .max(1.);
    let run = |sim: &mut Simulation| {
        let mut each = Vec::with_capacity(frames.len());
        for f in &frames {
            let start = Instant::now();
            std::hint::black_box(sim.pose(f, Sample::default()).len());
            each.push(start.elapsed().as_secs_f64() * 1e3);
        }
        each.sort_unstable_by(f64::total_cmp);
        let total: f64 = each.iter().sum();
        (total, each[each.len() / 2], each[each.len() * 99 / 100])
    };
    let one = rayon_core::ThreadPoolBuilder::new()
        .num_threads(1)
        .build()?;
    for round in 0..3 {
        let mut sim = build()?;
        let (wall, mid, high) = run(&mut sim);
        let mut sim = build()?;
        let (cpu, _, _) = one.install(|| run(&mut sim));
        println!(
            "round {round}: {} nodes, {} frames. All workers {:.3} ms per frame (median {mid:.3}, 99% {high:.3}), {:.3} per 120 Hz step. One thread {:.3} ms per frame, {:.3} per step",
            sim.len(),
            frames.len(),
            wall / frames.len() as f64,
            wall / f64::from(steps),
            cpu / frames.len() as f64,
            cpu / f64::from(steps),
        );
    }
    Ok(())
}

/// How many nodes lie inside the skin, judged by the nearest of all places.
fn under(nodes: &[[f32; 8]], places: &[[f32; 8]]) -> usize {
    let split = |k: usize| places.iter().map(|q| q[k]).collect::<Vec<f32>>();
    let [x, y, z] = [0, 1, 2].map(split);
    let mut d = vec![0f32; places.len()];
    nodes
        .iter()
        .filter(|p| {
            for (k, d) in d.iter_mut().enumerate() {
                let [a, b, c] = [x[k] - p[0], y[k] - p[1], z[k] - p[2]];
                *d = a * a + b * b + c * c;
            }
            let least = d.iter().copied().fold(f32::INFINITY, f32::min);
            let q = &places[d.iter().position(|&v| v == least).unwrap()];
            let over: f32 = (0..3).map(|k| (p[k] - q[k]) * q[k + 4]).sum();
            over < -0.003 && least < 0.0049
        })
        .count()
}

/// Threads and contacts of the solver alone over time, without any mesh.
#[test]
#[ignore = "uses a complete local fitting"]
fn trace_outfit() -> Result<()> {
    let path = PathBuf::from(std::env::var("CLOTH_FIT")?);
    let fit: Fitting = serde_json::from_reader(File::open(&path)?)?;
    let mut frames = frames(&fit)?;
    // Hold one pose to see whether the cloth comes to rest in it.
    if let Ok(n) = std::env::var("CLOTH_HOLD") {
        frames.truncate(n.parse::<usize>()? + 1);
        let mut last = frames[frames.len() - 1].clone();
        for _ in 0..180 {
            last.time += 1. / 60.;
            frames.push(last.clone());
        }
    }
    let root = path.parent().context("fitting folder")?;
    let mut budget = Budget::default();
    let walk = Arc::new(serde_json::from_value::<Walk>(
        serde_json::from_reader::<_, serde_json::Value>(File::open(&path)?)?["motion"].take(),
    )?);
    let mut sim = Simulation::new(walk, Quat::from_rotation_z(fit.yaw));
    if let Some(ground) = slope()? {
        sim.stand_on(ground);
    }
    let mut all = vec![];
    for item in &fit.items {
        if let Some(f) = item.fabric {
            let name = root.join(format!("{}.cloth", item.asset));
            let p = Pattern::load(&name, f, item.vertices, &mut budget)?;
            if p.hang.is_some() {
                sim.add(&p, Region::Lower, &mut vec![]);
                all.extend(threads(&p, 0));
            }
        }
    }
    let mut body = std::env::var("CLOTH_BODY")
        .ok()
        .map(File::create)
        .transpose()?;
    let mut trace = std::env::var("CLOTH_TRACE")
        .ok()
        .map(File::create)
        .transpose()?;
    let every: usize = std::env::var("CLOTH_EVERY").map_or(Ok(5), |n| n.parse())?;
    let mut sum = [0.; 4];
    let mut line = String::new();
    let (mut bare, mut most) = (0, (0, 0));
    for (n, frame) in frames.iter().enumerate() {
        let moved = sim.pose(frame, Sample::default());
        let long = |&([a, b], taut): &([usize; 2], f32)| {
            moved[a].displacement.distance(moved[b].displacement) / taut
        };
        let reach: Vec<f32> = all.iter().map(long).collect();
        let over = |limit: f32| reach.iter().filter(|&&r| r > limit).count() as f32;
        let hung = sim.inspect(frame.root);
        if let Some(to) = trace.as_mut().filter(|_| n % every == 0) {
            for nodes in &hung {
                to.write_all(bytemuck::cast_slice(nodes))?;
            }
            if let Some(to) = &mut body {
                to.write_all(bytemuck::cast_slice(&sim.places(frame.root)))?;
            }
        }
        let nodes = &hung[0];
        if n % 4 == 0 {
            let k = under(nodes, &sim.places(frame.root));
            bare += k;
            most = most.max((k, n));
        }
        let deep = nodes.iter().filter(|x| x[3] < -0.01).count() as f32;
        let now = [
            100. * over(1.1) / reach.len() as f32,
            over(1.5),
            reach.iter().copied().fold(0., f32::max),
            deep,
        ];
        for (s, v) in sum.iter_mut().zip(now) {
            *s += v;
        }
        if n % 30 == 0 {
            line += &format!(" {:.1}/{:.0}/{:.1}/{:.0}", now[0], now[1], now[2], now[3]);
        }
    }
    let n = frames.len() as f32;
    println!(
        "mean: {:.2} % of threads above 1.1, {:.1} above 1.5, longest {:.2}, {:.1} nodes 10 mm deep, {:.1} in the skin, most {} at {} |{line}",
        sum[0] / n,
        sum[1] / n,
        sum[2] / n,
        sum[3] / n,
        bare as f32 / (frames.len().div_ceil(4)) as f32,
        most.0,
        most.1,
    );
    Ok(())
}
