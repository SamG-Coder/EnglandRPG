//! Surfaces that can carry blood, as one cell per voxel the fitted mesh
//! crosses. Each cell keeps its real area, so a film has a true volume and
//! a stain can only sit on the cloth, skin or steel that holds it.
use glam::{IVec3, Mat2, Vec2, Vec3};
use std::collections::HashMap;

/// Voxels along the edge of a brick, here and in contact.glsl.
pub(super) const SIDE: i32 = 8;
/// One pattern repeat is split into this many steps, for thread directions.
const THREAD: f32 = 4096.;

#[derive(Default)]
pub(super) struct Mesh {
    pub points: Vec<Vec3>,
    /// Weave chart in pattern repeats. Empty on skin and steel.
    pub threads: Vec<Vec2>,
    pub faces: Vec<[u32; 3]>,
}

#[derive(Clone, Copy, Default)]
struct Packed {
    offset: [u8; 3],
    normal: [i8; 3],
    area: u16,
}

struct Brick {
    at: IVec3,
    mask: [u64; 8],
    rank: [u16; 8],
    first: u32,
}

#[derive(Clone, Copy, Debug)]
pub(super) struct Cell {
    pub point: Vec3,
    pub normal: Vec3,
    /// Square millimetres of surface inside this voxel.
    pub area: f32,
}

pub(super) struct Sheet {
    /// Voxel edge in metres.
    pub step: f32,
    bricks: Vec<Brick>,
    cells: Vec<Packed>,
    threads: Vec<[u16; 2]>,
    table: Vec<u32>,
}

fn hash(at: IVec3) -> u32 {
    let key = (at.x as u32) & 1023 | ((at.y as u32) & 1023) << 10 | ((at.z as u32) & 1023) << 20;
    key.wrapping_mul(0x9e37_79b1) ^ (key >> 15)
}

/// Equal parts of every triangle, none longer than about half a voxel.
fn samples(step: f32, meshes: &[Mesh], mut f: impl FnMut(Vec3, Vec3, Vec2)) {
    for mesh in meshes {
        for ids in &mesh.faces {
            let [a, b, c] = ids.map(|i| mesh.points[i as usize]);
            let [u, v, w] = if mesh.threads.is_empty() {
                [Vec2::ZERO; 3]
            } else {
                ids.map(|i| mesh.threads[i as usize])
            };
            let longest = a
                .distance_squared(b)
                .max(b.distance_squared(c))
                .max(c.distance_squared(a))
                .sqrt();
            let k = (longest / (0.48 * step)).ceil().clamp(1., 96.) as u32;
            let part = 1. / k as f32;
            let normal = (b - a).cross(c - a) * (0.5 * part * part);
            let mut at = |s: f32, t: f32| {
                let r = 1. - s - t;
                f(a * r + b * s + c * t, normal, u * r + v * s + w * t);
            };
            for i in 0..k {
                for j in 0..k - i {
                    at((i as f32 + 1. / 3.) * part, (j as f32 + 1. / 3.) * part);
                    if i + j + 1 < k {
                        at((i as f32 + 2. / 3.) * part, (j as f32 + 2. / 3.) * part);
                    }
                }
            }
        }
    }
}

fn split(voxel: IVec3) -> (IVec3, IVec3) {
    (voxel >> 3, voxel & 7)
}

/// Nothing at all, where nobody stands.
impl Default for Sheet {
    fn default() -> Self {
        Self::build(0.003, &[])
    }
}

impl Sheet {
    pub fn build(step: f32, meshes: &[Mesh]) -> Self {
        let scale = step.recip();
        // The mesh is ordered in space, so the last brick usually repeats.
        let mut ids: HashMap<IVec3, u32> = HashMap::new();
        let mut bricks: Vec<Brick> = Vec::new();
        let mut last = (IVec3::MAX, 0);
        samples(step, meshes, |p, _, _| {
            let (at, local) = split((p * scale).floor().as_ivec3());
            if at != last.0 {
                let next = bricks.len() as u32;
                let id = *ids.entry(at).or_insert(next);
                if id == next {
                    bricks.push(Brick {
                        at,
                        mask: [0; 8],
                        rank: [0; 8],
                        first: 0,
                    });
                }
                last = (at, id);
            }
            bricks[last.1 as usize].mask[local.z as usize] |= 1 << (local.y * 8 + local.x);
        });
        // The cell order must not depend on the hash map or on the file.
        bricks.sort_unstable_by_key(|b| (b.at.z, b.at.y, b.at.x));
        let mut total = 0;
        for b in &mut bricks {
            b.first = total;
            let mut count = 0;
            for (rank, layer) in b.rank.iter_mut().zip(b.mask) {
                *rank = count;
                count += layer.count_ones() as u16;
            }
            total += u32::from(count);
        }
        // `shares` keeps a weight above the number of a cell.
        assert!(total < 1 << 24);
        let mut table = vec![u32::MAX; (2 * bricks.len()).max(16).next_power_of_two()];
        let wrap = table.len() - 1;
        for (i, b) in bricks.iter().enumerate() {
            let mut slot = hash(b.at) as usize & wrap;
            while table[slot] != u32::MAX {
                slot = (slot + 1) & wrap;
            }
            table[slot] = i as u32;
        }
        let mut sheet = Self {
            step,
            bricks,
            cells: Vec::new(),
            threads: Vec::new(),
            table,
        };

        #[derive(Clone, Copy, Default)]
        struct Sum {
            area: f32,
            offset: Vec3,
            normal: Vec3,
            thread: Vec2,
            origin: Vec2,
            woven: f32,
        }
        let woven = meshes.iter().any(|m| !m.threads.is_empty());
        let mut sums = vec![Sum::default(); total as usize];
        let mut last = (IVec3::MAX, 0);
        samples(step, meshes, |p, normal, thread| {
            let q = p * scale;
            let voxel = q.floor();
            let (at, local) = split(voxel.as_ivec3());
            if at != last.0 {
                last = (at, sheet.brick(at).unwrap());
            }
            let sum = &mut sums[sheet.rank(last.1, local).unwrap() as usize];
            let area = normal.length();
            if sum.woven == 0. {
                sum.origin = thread;
            }
            // A seam in the chart keeps the direction of its first side.
            if thread.distance_squared(sum.origin) < 0.02 {
                sum.thread += (thread - sum.origin) * area;
                sum.woven += area;
            }
            sum.area += area;
            sum.offset += (q - voxel) * area;
            sum.normal += normal;
        });
        let unit = 1024. * scale * scale;
        for s in &sums {
            let a = s.area.max(1e-20);
            sheet.cells.push(Packed {
                offset: (s.offset / a * 256.).as_ivec3().to_array().map(|v| v as u8),
                normal: (s.normal.normalize_or(Vec3::Z) * 127.)
                    .round()
                    .to_array()
                    .map(|v| v as i8),
                area: (s.area * unit).round().clamp(1., 65535.) as u16,
            });
            if woven {
                let t = (s.origin + s.thread / s.woven.max(1e-20)) * THREAD;
                sheet
                    .threads
                    .push(t.round().to_array().map(|v| v as i32 as u16));
            }
        }
        sheet
    }

    pub fn len(&self) -> usize {
        self.cells.len()
    }

    pub fn bricks(&self) -> usize {
        self.bricks.len()
    }

    pub fn origin(&self, brick: u32) -> IVec3 {
        self.bricks[brick as usize].at
    }

    /// Centre of a brick in the space of the mesh.
    pub fn centre(&self, brick: u32) -> Vec3 {
        (self.origin(brick).as_vec3() + 0.5) * (SIDE as f32 * self.step)
    }

    /// Middle of the surface inside a brick, and the way it faces.
    pub fn middle(&self, brick: u32) -> (Vec3, Vec3) {
        let (mut point, mut normal) = (Vec3::ZERO, Vec3::ZERO);
        self.each(brick, |_, _, c| {
            point += c.point;
            normal += c.normal;
        });
        let point = point / self.range(brick).len() as f32;
        (point, normal.normalize_or(Vec3::Z))
    }

    pub fn brick(&self, at: IVec3) -> Option<u32> {
        let wrap = self.table.len() - 1;
        let mut slot = hash(at) as usize & wrap;
        loop {
            let id = self.table[slot];
            if id == u32::MAX {
                return None;
            }
            if self.bricks[id as usize].at == at {
                return Some(id);
            }
            slot = (slot + 1) & wrap;
        }
    }

    /// The brick that owns a cell.
    pub fn owner(&self, cell: u32) -> u32 {
        self.bricks.partition_point(|b| b.first <= cell) as u32 - 1
    }

    /// Cell numbers of a brick, in the order of its voxels.
    pub fn range(&self, brick: u32) -> std::ops::Range<usize> {
        let b = brick as usize;
        let end = self
            .bricks
            .get(b + 1)
            .map_or(self.cells.len(), |n| n.first as usize);
        self.bricks[b].first as usize..end
    }

    fn rank(&self, brick: u32, local: IVec3) -> Option<u32> {
        let b = &self.bricks[brick as usize];
        let z = local.z as usize;
        let bit = local.y * 8 + local.x;
        let layer = b.mask[z];
        (layer >> bit & 1 != 0)
            .then(|| b.first + u32::from(b.rank[z]) + (layer & ((1u64 << bit) - 1)).count_ones())
    }

    fn unpack(&self, id: u32, voxel: IVec3) -> Cell {
        let c = self.cells[id as usize];
        let offset = Vec3::from_array(c.offset.map(|v| (f32::from(v) + 0.5) / 256.));
        let mm = self.step * 1000.;
        Cell {
            point: (voxel.as_vec3() + offset) * self.step,
            // Within one part in a hundred of unit length.
            normal: Vec3::from_array(c.normal.map(f32::from)) * (1. / 127.),
            area: f32::from(c.area) * (mm * mm / 1024.),
        }
    }

    /// Voxel index inside the brick and cell number, for a whole brick.
    pub fn voxels(&self, brick: u32, mut f: impl FnMut(usize, u32)) {
        let b = &self.bricks[brick as usize];
        let mut id = b.first;
        for (z, &layer) in b.mask.iter().enumerate() {
            let mut left = layer;
            while left != 0 {
                f(z * 64 + left.trailing_zeros() as usize, id);
                left &= left - 1;
                id += 1;
            }
        }
    }

    /// The same with the cells themselves.
    pub fn each(&self, brick: u32, mut f: impl FnMut(usize, u32, Cell)) {
        let corner = self.origin(brick) * SIDE;
        self.voxels(brick, |v, id| {
            let v3 = IVec3::new(v as i32 & 7, v as i32 >> 3 & 7, v as i32 >> 6);
            f(v, id, self.unpack(id, corner + v3));
        });
    }

    /// Where the middle of a voxel lies on the plane of its piece of surface.
    pub fn foot(&self, brick: u32, voxel: usize, c: &Cell) -> Vec3 {
        let v = voxel as i32;
        let voxel = self.origin(brick) * SIDE + IVec3::new(v & 7, v >> 3 & 7, v >> 6);
        let middle = (voxel.as_vec3() + 0.5) * self.step;
        middle - c.normal * (middle - c.point).dot(c.normal)
    }

    /// The cells that share in each voxel of a brick, for a picture. It takes
    /// a value for that of the foot, but a cell only knows the mean of its own
    /// piece of surface, which may be a corner of the voxel. Outlines would
    /// get steps from that. One word for each cell with its weight of up to
    /// 127 in the upper byte, and the highest bit on the last of a voxel.
    pub fn shares(&self, brick: u32) -> Box<[u32]> {
        let reach = 1.15 * self.step;
        let mut out = Vec::new();
        self.each(brick, |voxel, id, c| {
            let foot = self.foot(brick, voxel, &c);
            let (u, v) = c.normal.any_orthonormal_pair();
            let mut some = [(id, 1e-9f32, Vec2::ZERO); 64];
            let (mut n, mut all, mut pull, mut wide) = (0, 0., Vec2::ZERO, Mat2::ZERO);
            self.near(foot, reach, |_, id, o| {
                let away = o.point - foot;
                let w = o.area * (1. - away.length() / reach);
                if w > 0. && o.normal.dot(c.normal) > 0.2 && n < some.len() {
                    let d = Vec2::new(away.dot(u), away.dot(v)) / self.step;
                    some[n] = (id, w, d);
                    n += 1;
                    all += w;
                    pull += w * d;
                    wide += Mat2::from_cols(w * d.x * d, w * d.y * d);
                }
            });
            // Balance them about the foot, so that an even slope stays even.
            let wide = wide + Mat2::from_diagonal(Vec2::splat(0.005 * all + 1e-9));
            let tilt = wide.inverse() * -pull;
            let some = &mut some[..n.max(1)];
            let mut most = 0f32;
            for (_, w, d) in some.iter_mut() {
                *w *= (1. + tilt.dot(*d)).clamp(0., 3.);
                most = most.max(*w);
            }
            for (id, w, _) in some {
                let w = (*w / most * 127.).round() as u32;
                if w > 0 {
                    out.push(*id | w << 24);
                }
            }
            *out.last_mut().unwrap() |= 1 << 31;
        });
        out.into()
    }

    /// Every cell with its voxel in the box around `p`, brick by brick.
    pub fn near(&self, p: Vec3, radius: f32, mut f: impl FnMut(u32, u32, Cell)) {
        let scale = self.step.recip();
        let lo = ((p - radius) * scale).floor().as_ivec3();
        let hi = ((p + radius) * scale).floor().as_ivec3();
        let (from, to): (IVec3, IVec3) = (lo >> 3, hi >> 3);
        for z in from.z..=to.z {
            for y in from.y..=to.y {
                for x in from.x..=to.x {
                    let at = IVec3::new(x, y, z);
                    let Some(brick) = self.brick(at) else {
                        continue;
                    };
                    let corner = at * SIDE;
                    let a = (lo - corner).max(IVec3::ZERO);
                    let b = (hi - corner).min(IVec3::splat(SIDE - 1));
                    let row = (0xffu64 >> (7 - (b.x - a.x))) << a.x;
                    let Brick {
                        mask, rank, first, ..
                    } = &self.bricks[brick as usize];
                    for k in a.z..=b.z {
                        let layer = mask[k as usize];
                        let first = first + u32::from(rank[k as usize]);
                        for j in a.y..=b.y {
                            let mut left = layer & row << (j * 8);
                            if left == 0 {
                                continue;
                            }
                            // Numbers go up by one along a row.
                            let mut id =
                                first + (layer & ((left & left.wrapping_neg()) - 1)).count_ones();
                            while left != 0 {
                                let i = left.trailing_zeros() as i32 & 7;
                                left &= left - 1;
                                f(brick, id, self.unpack(id, corner + IVec3::new(i, j, k)));
                                id += 1;
                            }
                        }
                    }
                }
            }
        }
    }

    pub fn cell(&self, id: u32) -> Cell {
        let brick = self.owner(id);
        let b = &self.bricks[brick as usize];
        let nth = id - b.first;
        let z = b.rank.partition_point(|&r| u32::from(r) <= nth) - 1;
        let mut left = b.mask[z];
        for _ in 0..nth - u32::from(b.rank[z]) {
            left &= left - 1;
        }
        let bit = left.trailing_zeros() as i32;
        self.unpack(id, b.at * SIDE + IVec3::new(bit & 7, bit >> 3, z as i32))
    }

    /// The closest cell in the voxel holding `p` or beside it.
    pub fn touch(&self, p: Vec3) -> Option<(u32, Cell)> {
        let mut best = (f32::INFINITY, None);
        self.near(p, self.step, |_, id, c| {
            let d = c.point.distance_squared(p);
            if d < best.0 {
                best = (d, Some((id, c)));
            }
        });
        best.1
    }

    /// Smooth surface point and unit normal near `p`, from the cells that
    /// face the same way. Nothing if the sheet is further than two voxels.
    pub fn settle(&self, p: Vec3, facing: Vec3) -> Option<(Vec3, Vec3)> {
        let reach = 1.6 * self.step;
        let soft = -0.25 / (self.step * self.step);
        let (mut total, mut point, mut normal) = (0., Vec3::ZERO, Vec3::ZERO);
        self.near(p, reach, |_, _, c| {
            if c.normal.dot(facing) < 0.1 {
                return;
            }
            let near = (1. + soft * c.point.distance_squared(p)).max(0.);
            let w = c.area * near * near * near;
            total += w;
            point += c.point * w;
            normal += c.normal * w;
        });
        if total <= 1e-6 {
            return None;
        }
        let normal = normal.normalize_or(facing);
        let centre = point / total;
        Some((p - normal * (p - centre).dot(normal), normal))
    }

    /// Direction from one cell to another along the two sets of threads, in
    /// pattern repeats. Nothing across a seam or on an unwoven surface.
    pub fn along_threads(&self, a: u32, b: u32) -> Option<(Vec2, [u16; 2])> {
        let from = *self.threads.get(a as usize)?;
        let to = *self.threads.get(b as usize)?;
        let step = Vec2::from_array(std::array::from_fn(|i| {
            f32::from(to[i].wrapping_sub(from[i]) as i16) / THREAD
        }));
        (step.length_squared() < 0.02).then_some((step, from))
    }
}

#[cfg(test)]
pub(in crate::combat::blood) mod tests {
    use super::*;

    /// A sheet on `origin + u * x + v * y`, with one repeat per 80 mm.
    pub(in crate::combat::blood) fn flat(origin: Vec3, u: Vec3, v: Vec3) -> Mesh {
        let n = (u.length().max(v.length()) / 0.0027).ceil() as u32;
        let mut mesh = Mesh::default();
        for j in 0..=n {
            for i in 0..=n {
                let t = Vec2::new(i as f32, j as f32) / n as f32;
                mesh.points.push(origin + u * t.x + v * t.y);
                mesh.threads
                    .push(t * Vec2::new(u.length(), v.length()) / 0.08);
                if i < n && j < n {
                    let a = j * (n + 1) + i;
                    let b = a + n + 1;
                    mesh.faces.extend([[a, a + 1, b + 1], [a, b + 1, b]]);
                }
            }
        }
        mesh
    }

    #[test]
    fn cells_keep_the_area_and_plane_of_an_oblique_sheet() {
        let u = Vec3::new(0.11, 0.03, 0.02);
        let v = Vec3::new(-0.02, 0.01, 0.13);
        let mesh = flat(Vec3::new(-0.05, 0.02, 0.7), u, v);
        let sheet = Sheet::build(0.003, &[mesh]);
        let normal = u.cross(v).normalize();
        let mut area = 0.;
        for id in 0..sheet.len() as u32 {
            let c = sheet.cell(id);
            area += c.area;
            assert!((c.normal.dot(normal) - 1.).abs() < 0.01);
            assert!((c.point - Vec3::new(-0.05, 0.02, 0.7)).dot(normal).abs() < 2e-5);
        }
        let real = u.cross(v).length() * 1e6;
        assert!((area / real - 1.).abs() < 0.002, "{area} {real}");
        // A plane crosses about one and a half voxels per voxel area.
        assert!((1.0..2.2).contains(&(sheet.len() as f32 * 9. / real)));
    }

    #[test]
    fn shares_draw_an_even_slope_without_steps() {
        let (u, v) = (Vec3::new(0.05, 0.012, 0.004), Vec3::new(-0.006, 0.01, 0.06));
        let sheet = Sheet::build(0.00125, &[flat(Vec3::splat(0.03), u, v)]);
        let value = |p: Vec3| p.dot(u.normalize()) * 1000.;
        let (mut raw, mut drawn, mut count) = (0., 0., 0.);
        for brick in 0..sheet.bricks() as u32 {
            let shares = sheet.shares(brick);
            let mut shares = shares.iter();
            sheet.each(brick, |voxel, _, c| {
                let foot = sheet.foot(brick, voxel, &c);
                let (mut sum, mut all) = (0., 0.);
                for share in shares.by_ref() {
                    let w = (share >> 24 & 127) as f32;
                    sum += w * value(sheet.cell(share & 0xff_ffff).point);
                    all += w;
                    if share >> 31 == 1 {
                        break;
                    }
                }
                // At the rim of the sheet some of the cells are missing.
                let d = foot - 0.03;
                let [s, t] = [u, v].map(|a| d.dot(a) / a.length_squared());
                if (0.06..0.94).contains(&s) && (0.06..0.94).contains(&t) {
                    raw += (value(c.point) - value(foot)).powi(2);
                    drawn += (sum / all - value(foot)).powi(2);
                    count += 1.;
                }
            });
            assert!(shares.next().is_none());
        }
        let [raw, drawn] = [raw, drawn].map(|sum: f32| (sum / count).sqrt());
        assert!(count > 1500. && raw > 0.1, "{count} {raw}");
        assert!(drawn < 0.1 * raw, "{drawn} {raw}");
    }

    #[test]
    fn neighbourhoods_agree_with_an_exhaustive_search() {
        let mesh = flat(Vec3::ZERO, Vec3::new(0.09, 0.02, 0.), Vec3::Z * 0.08);
        let sheet = Sheet::build(0.003, &[mesh]);
        let p = Vec3::new(0.049, 0.011, 0.047);
        let mut found = vec![];
        sheet.near(p, 0.007, |brick, id, c| {
            assert_eq!(brick, sheet.owner(id));
            assert!(sheet.range(brick).contains(&(id as usize)));
            assert!(c.point.distance(sheet.cell(id).point) < 1e-7);
            found.push(id);
        });
        let voxel = |p: Vec3| (p / 0.003).floor().as_ivec3();
        let (lo, hi) = (voxel(p - 0.007), voxel(p + 0.007));
        let mut all: Vec<_> = (0..sheet.len() as u32)
            .filter(|&i| {
                let v = voxel(sheet.cell(i).point);
                v.cmpge(lo).all() && v.cmple(hi).all()
            })
            .collect();
        found.sort_unstable();
        all.sort_unstable();
        assert!(found.len() > 20);
        assert_eq!(found, all);
        let mut each = vec![];
        for brick in 0..sheet.bricks() as u32 {
            sheet.each(brick, |_, id, _| each.push(id));
        }
        assert!(each.iter().copied().eq(0..sheet.len() as u32));
    }

    #[test]
    fn a_point_settles_on_a_curved_surface_and_threads_have_a_direction() {
        let mut tube = Mesh::default();
        const N: u32 = 96;
        for j in 0..=N {
            for i in 0..=N {
                let a = i as f32 * std::f32::consts::TAU / N as f32;
                let z = j as f32 * 0.002;
                tube.points
                    .push(Vec3::new(0.04 * a.cos(), 0.04 * a.sin(), z));
                tube.threads.push(Vec2::new(a * 0.5, z / 0.08));
                if i < N && j < N {
                    let k = j * (N + 1) + i;
                    let up = k + N + 1;
                    tube.faces.extend([[k, k + 1, up + 1], [k, up + 1, up]]);
                }
            }
        }
        let sheet = Sheet::build(0.00125, &[tube]);
        for degrees in (0..360).step_by(17) {
            let (y, x) = (degrees as f32).to_radians().sin_cos();
            let out = Vec3::new(x, y, 0.);
            let (p, n) = sheet
                .settle(out * 0.0407 + Vec3::Z * 0.1, out)
                .unwrap_or_else(|| panic!("lost the tube at {degrees}"));
            assert!((p.truncate().length() - 0.04).abs() < 0.0002);
            assert!(n.dot(out) > 0.997);
        }
        assert!(sheet.settle(Vec3::new(0.05, 0., 0.1), Vec3::X).is_none());
        // Far from the seam of the pattern.
        let side = |z| sheet.touch(Vec3::new(-0.024, 0.032, z)).unwrap().0;
        let (low, high) = (side(0.05), side(0.058));
        let (along, _) = sheet.along_threads(low, high).unwrap();
        assert!(along.y > 0.06 && along.x.abs() < 0.02, "{along}");
    }
}
