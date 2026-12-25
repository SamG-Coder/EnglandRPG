//! A fitted 8 mm contact field of solid tissue in the bind pose. An edge
//! leaves its cells cut, so a second blow in the same place goes deeper.
//! Nothing here is drawn.
mod solid;

use super::{
    armour::{Cover, Suit},
    flesh::Lost,
    response::{HEAD, region},
    wound::Depths,
};
use crate::people::{JOINTS, Region, Walk, weights};
use anyhow::{Context, Result, ensure};
use glam::{IVec3, Vec2, Vec3};
use sha2::{Digest, Sha256};
use std::{fs::File, io::Read, path::Path, sync::Arc};

const STEP: f32 = 0.008;
const SIZE: [usize; 3] = [128, 80, 256];
const COUNT: usize = SIZE[0] * SIZE[1] * SIZE[2];
const LIMIT: IVec3 = IVec3::new(SIZE[0] as i32, SIZE[1] as i32, SIZE[2] as i32);
const ORIGIN: Vec3 = Vec3::new(-64., -40., -6.);
pub(super) const SKIN: u8 = 1;
pub(super) const CLOTH: u8 = 2;
pub(super) const BONE: u8 = 4;
pub(super) const MUSCLE: u8 = 8;
pub(super) const ORGANS: u8 = 16;
pub(super) const VESSELS: u8 = 32;
/// Soft tissue between the skin and everything named above.
pub(super) const FLESH: u8 = 64;
/// An edge has already passed through this cell.
pub(super) const CUT: u8 = 128;
const ALL: u8 = SKIN | CLOTH | BONE | MUSCLE | ORGANS | VESSELS;

/// The box round every cell that one joint carries.
#[derive(Clone, Copy)]
pub(super) struct Bounds {
    pub joint: usize,
    lo: Vec3,
    hi: Vec3,
    /// Lowest and highest bone.
    bone: [f32; 2],
}

impl Bounds {
    pub fn overlap(&self, lo: Vec3, hi: Vec3) -> bool {
        self.lo.cmple(hi).all() && self.hi.cmpge(lo).all()
    }

    /// Clip a line in rest space, `pad` metres clear of the box. An axis
    /// parallel to a face is handled explicitly.
    pub fn interval(&self, start: Vec3, delta: Vec3, pad: f32) -> Option<[f32; 2]> {
        let (lo, hi) = (self.lo - pad, self.hi + pad);
        let (mut near, mut far) = (0f32, 1f32);
        for i in 0..3 {
            if delta[i].abs() < 1e-7 {
                if start[i] < lo[i] || start[i] > hi[i] {
                    return None;
                }
            } else {
                let a = (lo[i] - start[i]) / delta[i];
                let b = (hi[i] - start[i]) / delta[i];
                near = near.max(a.min(b));
                far = far.min(a.max(b));
                if near > far {
                    return None;
                }
            }
        }
        Some([near, far])
    }
}

/// The cells that make up one part of the body: those of a few joints, on
/// one side of the middle or on both when `side` is zero.
#[derive(Clone, Copy)]
pub(super) struct Share<'a> {
    pub joints: &'a [usize],
    pub side: f32,
}

impl Share<'_> {
    fn holds(&self, joint: usize, x: i32) -> bool {
        (x as f32 + ORIGIN.x + 0.5) * self.side >= 0. && self.joints.contains(&joint)
    }
}

/// Many of a crowd share one body. What a blade does to one of them is his
/// alone, and only then does he get cells of his own.
#[derive(Clone)]
pub(super) struct Anatomy {
    // Low byte = layer mask, high byte = dominant joint.
    voxels: Arc<Vec<u16>>,
    bounds: Vec<Bounds>,
    opened: Vec<u32>,
    /// Cells of the parts that have come off, and what they were.
    gone: Vec<(u32, u16)>,
    /// The pieces of armour in or over each cell, if he owns any.
    armour: Arc<Vec<Cover>>,
    /// Every cell in which something that he owns lies when he wears it, with
    /// one bit for each of those items.
    clothes: Arc<Vec<[u32; 2]>>,
    pub suit: Suit,
    /// Height of the hip joints.
    pub hip: f32,
}

fn centre(i: usize) -> Vec3 {
    let x = i % SIZE[0];
    let row = i / SIZE[0];
    let y = row % SIZE[1];
    let z = row / SIZE[1];
    (Vec3::new(x as f32, y as f32, z as f32) + ORIGIN + 0.5) * STEP
}

fn index(p: Vec3) -> Option<usize> {
    let [x, y, z] = (p / STEP - ORIGIN)
        .floor()
        .as_ivec3()
        .to_array()
        .map(|v| v as usize);
    if x < SIZE[0] && y < SIZE[1] && z < SIZE[2] {
        Some((z * SIZE[1] + y) * SIZE[0] + x)
    } else {
        None
    }
}

/// What tools/combat/anatomy.py has written about exactly this outfit.
fn sealed(manifest: &Path, walk: &Walk, name: &str, kind: &[u8; 4]) -> Result<Vec<u8>> {
    let path = manifest.with_file_name(name);
    let mut reader = File::open(&path).with_context(|| {
        format!(
            "missing {} (run tools/combat/anatomy.py for this outfit)",
            path.display()
        )
    })?;
    let size = reader.metadata()?.len();
    ensure!(
        (44..=44 + 8 * COUNT as u64).contains(&size),
        "incorrect anatomy size"
    );
    let mut header = [0; 44];
    reader.read_exact(&mut header)?;
    let mut hash = Sha256::new();
    std::io::copy(&mut File::open(manifest)?.take(65537), &mut hash)?;
    ensure!(
        &header[..4] == kind
            && header[4..36] == hash.finalize()[..]
            && header[36..40] == walk.stature.to_le_bytes()
            && header[40..] == walk.spread().to_le_bytes(),
        "anatomy does not match the fitted character and wardrobe"
    );
    let mut bytes = vec![];
    reader.read_to_end(&mut bytes)?;
    Ok(bytes)
}

/// One byte for every cell.
fn field(manifest: &Path, walk: &Walk, name: &str, kind: &[u8; 4]) -> Result<Vec<u8>> {
    let bytes = sealed(manifest, walk, name, kind)?;
    ensure!(bytes.len() == COUNT, "incorrect anatomy size");
    Ok(bytes)
}

/// Which of his items lie in which cells. Men who were fitted before this was
/// asked have no such file, and their cloth is always there.
fn clothes(manifest: &Path, walk: &Walk, items: usize) -> Result<Vec<[u32; 2]>> {
    const NAME: &str = "clothes.hga";
    if !manifest.with_file_name(NAME).exists() {
        return Ok(vec![]);
    }
    let bytes = sealed(manifest, walk, NAME, b"HGC1")?;
    ensure!(bytes.len().is_multiple_of(8), "incorrect anatomy size");
    let cells: Vec<[u32; 2]> = (bytes.chunks_exact(8))
        .map(bytemuck::pod_read_unaligned)
        .collect();
    let known = |&[cell, own]: &[u32; 2]| (cell as usize) < COUNT && u64::from(own) >> items == 0;
    ensure!(
        cells.iter().all(known) && cells.is_sorted_by(|a, b| a[0] < b[0]),
        "invalid clothes in the anatomy"
    );
    Ok(cells)
}

impl Anatomy {
    pub fn load(manifest: &Path, walk: &Walk) -> Result<Self> {
        let mut anatomy = Self::build(field(manifest, walk, "anatomy.hga", b"HGA1")?, walk)?;
        anatomy.suit = Suit::read(manifest)?;
        if anatomy.suit.any() {
            anatomy.armour = field(manifest, walk, "armour.hga", b"HGW1")?.into();
        }
        anatomy.clothes = clothes(manifest, walk, anatomy.suit.items.len())?.into();
        anatomy.clothe();
        Ok(anatomy)
    }

    /// He wears these items from now on, one bit for each.
    pub fn put_on(&mut self, dress: u32) {
        if self.suit.dress != dress {
            self.suit.put_on(dress);
            self.clothe();
        }
    }

    /// Leave cloth only where he has something on. What hangs in his pack
    /// stops no blade.
    fn clothe(&mut self) {
        let gone = std::mem::take(&mut self.gone);
        let worn = |old: u16, items: u32| {
            let on = items & self.suit.dress != 0;
            old & !u16::from(CLOTH) | if on { u16::from(CLOTH) } else { 0 }
        };
        let is = |[i, items]: &[u32; 2]| {
            let old = self.voxels[*i as usize];
            old == worn(old, *items)
        };
        if gone.is_empty() && self.clothes.iter().all(is) {
            return;
        }
        let voxels = Arc::make_mut(&mut self.voxels);
        for &(i, old) in &gone {
            voxels[i as usize] = old;
        }
        for &[i, items] in self.clothes.iter() {
            let cell = &mut voxels[i as usize];
            *cell = worn(*cell, items);
        }
        let lost = |(i, _)| (i, std::mem::take(&mut voxels[i as usize]));
        self.gone = gone.into_iter().map(lost).collect();
    }

    fn build(mut bytes: Vec<u8>, walk: &Walk) -> Result<Self> {
        ensure!(
            bytes.iter().fold(0, |all, mask| all | mask) == ALL,
            "incomplete anatomy layers"
        );
        let brain = solid::fill(&mut bytes);
        let mut bounds = std::array::from_fn::<_, JOINTS, _>(|joint| Bounds {
            joint,
            lo: Vec3::INFINITY,
            hi: Vec3::NEG_INFINITY,
            bone: [f32::MAX, f32::MIN],
        });
        let mut voxels = vec![0; COUNT];
        for (i, &(mut mask)) in bytes.iter().enumerate() {
            if mask == 0 {
                continue;
            }
            let p = centre(i);
            let j = weights(p, walk, Region::Body, None).dominant();
            // Glands and the roof of the throat lie outside the skull. A cut
            // through them bleeds, but only the brain ends a man at once.
            if mask & ORGANS != 0 && region(j) == HEAD && !brain.contains(&i) {
                mask = (mask & !ORGANS) | FLESH;
            }
            let b = &mut bounds[j];
            b.lo = b.lo.min(p - STEP * 0.501);
            b.hi = b.hi.max(p + STEP * 0.501);
            if mask & BONE != 0 {
                b.bone = [b.bone[0].min(p.z), b.bone[1].max(p.z)];
            }
            voxels[i] = mask as u16 | ((j as u16) << 8);
        }
        Ok(Self {
            voxels: voxels.into(),
            bounds: bounds.into_iter().filter(|b| b.lo.is_finite()).collect(),
            opened: Vec::new(),
            gone: Vec::new(),
            armour: Default::default(),
            clothes: Default::default(),
            suit: Suit::default(),
            hip: 0.876 + 0.696 * walk.stature,
        })
    }

    /// The cell at a bind-space point, if this joint carries it.
    #[inline]
    pub fn cell(&self, p: Vec3, joint: usize) -> Option<(usize, u8)> {
        let i = index(p)?;
        let v = self.voxels[i];
        (v as u8 != 0 && usize::from(v >> 8) == joint).then_some((i, v as u8))
    }

    /// The armour that he wears in this cell or over it.
    #[inline]
    pub fn cover(&self, cell: usize) -> Cover {
        let over = self.armour.get(cell);
        over.map_or(0, |pieces| pieces & self.suit.worn)
    }

    pub fn layer(&self, p: Vec3, joint: usize) -> u8 {
        self.cell(p, joint).map_or(0, |c| c.1)
    }

    /// Which way is out of whatever stops an edge in a cell with these
    /// layers. Bone turns an edge by its own surface, not by the skin above
    /// it, and armour by its own. Nothing is returned where tissue lies on
    /// every side.
    pub fn outward(&self, p: Vec3, layers: u8) -> Option<Vec3> {
        let solid = if layers & BONE != 0 {
            BONE
        } else if layers & !(CLOTH | CUT) == 0 {
            !CUT
        } else {
            !(CLOTH | CUT)
        };
        let mut sum = Vec3::ZERO;
        for i in 0..125 {
            let d = Vec3::new((i % 5) as f32, (i / 5 % 5) as f32, (i / 25) as f32) - 2.;
            let there = index(p + d * STEP).map_or(0, |i| self.voxels[i] as u8);
            if there & CUT == 0 && there & solid != 0 {
                sum -= d.normalize_or_zero();
            }
        }
        // A flat surface adds up to about thirty, an even surrounding to a
        // rounding error.
        (sum.length_squared() > 9.).then(|| sum.normalize())
    }

    pub fn bounds(&self) -> &[Bounds] {
        &self.bounds
    }

    /// An edge has gone through this cell and left nothing to resist it.
    pub fn part(&mut self, cell: usize) {
        let layers = self.voxels[cell] as u8;
        if layers != 0 && layers & CUT == 0 {
            Arc::make_mut(&mut self.voxels)[cell] |= CUT as u16;
            self.opened.push(cell as u32);
        }
    }

    /// Everything past a cut that took a limb off is no longer there to be
    /// met.
    pub fn lose(&mut self, lost: &Lost) {
        let all = self.bounds.iter().map(|b| b.joint);
        let joints: Vec<usize> = all.filter(|&j| lost.moves(j)).collect();
        let [first, last] = self.around(&[&joints]);
        let mut gone = vec![];
        for z in first.z..=last.z {
            for y in first.y..=last.y {
                for x in first.x..=last.x {
                    let p = IVec3::new(x, y, z);
                    let old = self.at(p);
                    let middle = (p.as_vec3() + ORIGIN + 0.5) * STEP;
                    if old as u8 != 0 && lost.holds(middle, || usize::from(old >> 8)) {
                        let i = (p.z * LIMIT.y + p.y) * LIMIT.x + p.x;
                        gone.push((i as u32, old));
                    }
                }
            }
        }
        let voxels = Arc::make_mut(&mut self.voxels);
        gone.iter().for_each(|&(i, _)| voxels[i as usize] = 0);
        self.gone.append(&mut gone);
    }

    /// Whole again, with every part back in its place.
    pub fn heal(&mut self) {
        if self.gone.is_empty() && self.opened.is_empty() {
            return;
        }
        let voxels = Arc::make_mut(&mut self.voxels);
        for (i, old) in self.gone.drain(..) {
            voxels[i as usize] = old;
        }
        for i in self.opened.drain(..) {
            voxels[i as usize] &= !(CUT as u16);
        }
    }

    /// Height of the lowest and the highest bone of these parts in the bind
    /// pose.
    pub fn span(&self, joints: &[usize]) -> [f32; 2] {
        let own = self.bounds.iter().filter(|b| joints.contains(&b.joint));
        own.fold([f32::MAX, f32::MIN], |[low, high], b| {
            [low.min(b.bone[0]), high.max(b.bone[1])]
        })
    }

    /// The cells round these joints, first and last.
    fn around(&self, joints: &[&[usize]]) -> [IVec3; 2] {
        let (mut lo, mut hi) = (Vec3::INFINITY, Vec3::NEG_INFINITY);
        for b in &self.bounds {
            if joints.iter().any(|j| j.contains(&b.joint)) {
                (lo, hi) = (lo.min(b.lo), hi.max(b.hi));
            }
        }
        [lo, hi].map(|p| (p / STEP - ORIGIN).floor().as_ivec3())
    }

    fn at(&self, p: IVec3) -> u16 {
        if p.cmplt(IVec3::ZERO).any() || p.cmpge(LIMIT).any() {
            return 0;
        }
        self.voxels[((p.z * LIMIT.y + p.y) * LIMIT.x + p.x) as usize]
    }

    /// Every cell that is part of him or of what he wears: its middle, its
    /// layers and its joint.
    pub fn each(&self, mut see: impl FnMut(Vec3, u8, usize)) {
        for (i, v) in self.voxels.iter().enumerate() {
            if *v as u8 != 0 {
                see(centre(i), *v as u8, usize::from(*v >> 8));
            }
        }
    }

    /// Square metres of each tissue across a limb at one height, whole and
    /// parted. A slanting cut counts by its shadow along the limb, which
    /// moves by `lean` metres sideways and back for every metre up. Only a
    /// cut through bone parts bone.
    pub fn section(&self, z: f32, part: Share, lean: Vec2) -> [Depths; 2] {
        const SPREAD: i32 = 6;
        let level = ((z / STEP - ORIGIN.z).floor() as i32).clamp(0, LIMIT.z - 1);
        let own = |p: IVec3| {
            let v = self.at(p);
            if v as u8 != 0 && part.holds(usize::from(v >> 8), p.x) {
                v as u8
            } else {
                0
            }
        };
        let steps: [IVec3; 2 * SPREAD as usize + 1] = std::array::from_fn(|k| {
            let up = k as i32 - SPREAD;
            (lean * up as f32).round().as_ivec2().extend(up)
        });
        let [first, last] = self.around(&[part.joints]);
        let (mut whole, mut parted) = (Depths::default(), Depths::default());
        for y in first.y..=last.y {
            for x in first.x..=last.x {
                let p = IVec3::new(x, y, level);
                let layers = own(p) & !CLOTH;
                if layers == 0 {
                    continue;
                }
                whole.add(layers, STEP * STEP);
                let through = steps.iter().fold(0, |all, &d| {
                    let there = own(p + d);
                    if there & CUT != 0 { all | there } else { all }
                });
                parted.add(layers & through, STEP * STEP);
            }
        }
        [whole, parted]
    }

    /// Whether uncut tissue still joins the parts past a cut to the body,
    /// moving only through the limb between them. Cells of `to` count from
    /// `top` metres up and belong to the limb below that.
    pub fn joined(&self, from: &[usize], limb: Share, to: &[usize], top: f32) -> bool {
        let [lo, hi] = self.around(&[from, limb.joints]);
        // One cell more all round, so that no neighbour lies outside the box.
        let (first, last) = (lo - 1, hi + 1);
        let size = (last - first + 1).max(IVec3::ZERO);
        let rows = [1, size.x, size.x * size.y];
        let top = (top / STEP - ORIGIN.z).ceil() as i32;
        let uncut = |p: IVec3| -> Option<usize> {
            let v = self.at(p);
            let near = (p.x as f32 + ORIGIN.x + 0.5) * limb.side >= 0.;
            (near && v as u8 & CUT == 0 && v as u8 & !CLOTH != 0).then_some(usize::from(v >> 8))
        };
        let inside = |p: IVec3| p.cmpge(first).all() && p.cmple(last).all();
        let place = |p: IVec3| (p - first).dot(IVec3::from_array(rows)) as usize;
        let mut seen = vec![false; size.element_product() as usize];
        let mut stack = Vec::new();
        for z in first.z..=last.z {
            for y in first.y..=last.y {
                for x in first.x..=last.x {
                    let p = IVec3::new(x, y, z);
                    if uncut(p).is_some_and(|j| from.contains(&j)) {
                        seen[place(p)] = true;
                        stack.push(p);
                    }
                }
            }
        }
        while let Some(p) = stack.pop() {
            for d in [IVec3::X, IVec3::Y, IVec3::Z] {
                for n in [p - d, p + d] {
                    let Some(joint) = uncut(n) else { continue };
                    if n.z >= top && to.contains(&joint) {
                        return true;
                    }
                    let along = [from, limb.joints, to].iter().any(|j| j.contains(&joint));
                    if along && inside(n) && !std::mem::replace(&mut seen[place(n)], true) {
                        stack.push(n);
                    }
                }
            }
        }
        false
    }
}

#[cfg(test)]
pub(super) mod tests {
    use super::*;
    use crate::people::joint;

    /// Shells for a level walker, from the same rounded limbs as the fall:
    /// one garment, skin, muscle, a vessel beside each bone, and organs.
    pub(crate) fn mannequin(walk: &Walk) -> Anatomy {
        dressed(walk, 0.013, |_| 0)
    }

    /// The same man in clothes that end `out` metres off his skin, with these
    /// pieces of armour over each place.
    pub(crate) fn dressed(walk: &Walk, out: f32, over: impl Fn(Vec3) -> Cover) -> Anatomy {
        let h = walk.stature;
        let spine = [
            (0.876 + 0.696 * h, 0.146),
            (1.015 + 0.74 * h, 0.144),
            (1.274 + 0.86 * h, 0.147),
            (1.447 + 0.956 * h, 0.06),
            (1.605 + h, 0.095),
        ]
        .map(|(z, r)| (Vec3::Z * z, r));
        let mut rods: Vec<_> = spine.windows(2).map(|w| (w[0], w[1])).collect();
        for side in [-1., 1.] {
            let at = |x: f32, y: f32, z: f32, r: f32| (Vec3::new(x * side, y, z), r);
            for limb in [
                [
                    at(0.204, 0.019, 1.409 + 0.956 * h, 0.061),
                    at(0.220, 0.016, 1.111 + 0.674 * h, 0.046),
                    at(0.246, -0.041, 0.854 + 0.478 * h, 0.031),
                    at(0.235, -0.040, 0.758 + 0.478 * h, 0.033),
                ],
                [
                    at(0.087, 0.004, 0.876 + 0.696 * h, 0.09),
                    at(0.086, -0.015, 0.482 + 0.414 * h, 0.055),
                    at(0.087, 0.006, 0.069, 0.043),
                    at(0.087, -0.140, 0.044, 0.036),
                ],
            ] {
                rods.extend(limb.windows(2).map(|w| (w[0], w[1])));
            }
        }
        let mut bytes = vec![0; COUNT];
        for (i, byte) in bytes.iter_mut().enumerate() {
            let p = centre(i);
            // Distance to the axis and depth below the skin of the nearest rod.
            let (axis, depth, trunk) = rods
                .iter()
                .enumerate()
                .map(|(k, &((a, ra), (b, rb)))| {
                    let t = ((p - a).dot(b - a) / a.distance_squared(b)).clamp(0., 1.);
                    let d = p.distance(a.lerp(b, t));
                    (d, ra + (rb - ra) * t - d, k < 2)
                })
                .max_by(|a, b| a.1.total_cmp(&b.1))
                .unwrap();
            for (inside, layer) in [
                ((-out..-0.004).contains(&depth), CLOTH),
                ((-0.004..0.006).contains(&depth), SKIN),
                (depth >= 0.006 && axis > 0.016, MUSCLE),
                (depth > 0. && (0.016..0.024).contains(&axis), VESSELS),
                (depth > 0. && axis <= 0.016, BONE),
                (trunk && depth > 0.045, ORGANS),
            ] {
                if inside {
                    *byte |= layer;
                }
            }
        }
        let mut anatomy = Anatomy::build(bytes, walk).unwrap();
        anatomy.armour = (0..COUNT)
            .map(|i| over(centre(i)))
            .collect::<Vec<_>>()
            .into();
        // Every piece is an item of its own here.
        anatomy.suit.items = (0..Cover::BITS).map(|i| 1 << i).collect();
        anatomy.suit.put_on(u32::MAX);
        anatomy
    }

    #[test]
    fn cloth_in_his_pack_stops_nothing() {
        let walk = crate::people::tests::level(0.);
        let mut man = mannequin(&walk);
        let whole = man.voxels.clone();
        // What he has on becomes two items that overlap at the hips.
        let shirt = |i: usize| centre(i).z > 0.9;
        let hose = |i: usize| centre(i).z < 1.;
        let cloth = |v: u16| v as u8 & CLOTH != 0;
        let all: Vec<usize> = (0..COUNT).filter(|&i| cloth(whole[i])).collect();
        man.clothes = (all.iter())
            .map(|&i| [i as u32, u32::from(shirt(i)) << 1 | u32::from(hose(i)) << 2])
            .collect::<Vec<_>>()
            .into();
        man.put_on(0b111);
        assert!(man.voxels == whole);
        let check = |man: &Anatomy, worn: &dyn Fn(usize) -> bool| {
            assert!(all.iter().all(|&i| cloth(man.voxels[i]) == worn(i)));
            let bare = |v: &[u16]| v.iter().map(|v| v & !u16::from(CLOTH)).collect::<Vec<_>>();
            assert!(bare(&man.voxels) == bare(&whole));
        };
        man.put_on(0b011);
        check(&man, &shirt);
        man.put_on(0b100);
        check(&man, &hose);
        man.put_on(0b001);
        check(&man, &|_| false);
        // A cell that held nothing but cloth is not there to be met.
        let only = all.iter().find(|&&i| whole[i] as u8 == CLOTH).unwrap();
        let carrier = usize::from(whole[*only] >> 8);
        assert!(man.cell(centre(*only), carrier).is_none());

        // A lost arm stays away whatever he puts on, and comes back in that.
        let forearm = joint::limb(1) + joint::FOREARM;
        let at = Vec3::new(0.232, 0., 0.98);
        man.lose(&Lost::new(forearm, at, Vec3::NEG_Z));
        let gone: Vec<u32> = man.gone.iter().map(|g| g.0).collect();
        assert!(gone.len() > 500);
        man.put_on(0b111);
        assert!(gone.iter().all(|&i| man.voxels[i as usize] == 0));
        man.heal();
        assert!(man.voxels == whole);
    }
}
