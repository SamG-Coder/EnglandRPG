//! Most surfaces say no more than their colour, slope and roughness. Their
//! records spend three words on a texel and fill the rest with constants. The
//! folded form keeps the roughness in the alpha byte of the colour and leaves
//! the third plane out, as the smaller copies do (surface_mips.rs). A ray
//! still reads the same bytes.
use super::{Scene, map_address, map_entries, next_map};
use anyhow::{Result, ensure};
use std::collections::{BTreeMap, BTreeSet};

/// The highest bit in the width of a record marks a folded one.
pub(crate) const FOLDED: u32 = 1 << 31;

/// Width, height and planes from the first two words of a record.
pub(crate) fn shape(header: &[u32]) -> (usize, usize, usize) {
    let folded = header[0] & FOLDED != 0;
    let planes = if folded { 2 } else { 3 };
    ((header[0] & !FOLDED) as usize, header[1] as usize, planes)
}

/// Whether the constants of a full record can be left out.
fn plain(texels: &[u32]) -> bool {
    let (colour, rest) = texels.split_at(texels.len() / 3);
    let (_, orm) = rest.split_at(colour.len());
    colour.iter().all(|c| c >> 24 == 255) && orm.iter().all(|v| v >> 16 == 0xff00)
}

impl Scene {
    /// Fold every record that allows it and send its surfaces to the new
    /// place. Returns how many words that saves. Nothing that looks up a map
    /// by its old address may run after this.
    pub(crate) fn fold_maps(&mut self) -> Result<usize> {
        let entries = map_entries(&self.maps)?;
        if entries.is_empty() {
            return Ok(0);
        }
        // Leaves, water and the ground with its two layers use the third plane
        // or the alpha. What nobody uses may belong to somebody after all.
        let (mut used, mut kept, mut second) = (BTreeSet::new(), BTreeSet::new(), BTreeSet::new());
        let mut last = [f32::NAN; 2];
        for uv in self.vertices.iter().map(|v| [v.uv.z, v.uv.w]) {
            if uv[0] >= 0. && uv != last {
                last = uv;
                let at = uv[0] as usize;
                used.insert(at);
                if uv[1] != 0. {
                    kept.insert(at);
                }
                if uv[1] < 0. {
                    let (w, h, planes) = shape(&self.maps[at..]);
                    second.insert(at + 2 + planes * w * h);
                }
            }
        }
        kept.extend(&second);
        // Where each of them goes, and whether it is folded there. Tight ones
        // of an older export may need room between them that they do not have.
        let (mut moves, mut end, mut late) = (Vec::with_capacity(entries.len()), 0, 0);
        for &at in &entries {
            let (w, h, planes) = shape(&self.maps[at..]);
            let texels = &self.maps[at + 2..at + 2 + planes * w * h];
            let folds = planes == 3 && used.contains(&at) && !kept.contains(&at) && plain(texels);
            // The second layer of the ground follows the first without a gap.
            let to = if second.contains(&at) {
                end
            } else {
                next_map(end)
            };
            moves.push((at, to, folds));
            late = late.max(to.saturating_sub(at));
            end = to + 2 + if folds { 2 * w * h } else { texels.len() };
        }
        // A whole city has gigabytes of them, so nothing is copied. From front
        // to back none is written over before it has been read.
        let maps = &mut self.maps;
        let had = maps.len();
        if late > 0 {
            maps.resize(had + late, 0);
            maps.copy_within(..had, late);
        }
        let mut done = 0;
        for &(at, to, folds) in &moves {
            let from = at + late;
            let (w, h, planes) = shape(&maps[from..]);
            maps[done..to].fill(0);
            if folds {
                let n = w * h;
                (maps[to], maps[to + 1]) = (w as u32 | FOLDED, h as u32);
                for i in 0..n {
                    let (c, orm) = (maps[from + 2 + i], maps[from + 2 + 2 * n + i]);
                    maps[to + 2 + i] = (c & 0x00ff_ffff) | ((orm & 0xff00) << 16);
                }
                maps.copy_within(from + 2 + n..from + 2 + 2 * n, to + 2 + n);
                done = to + 2 + 2 * n;
            } else {
                let words = 2 + planes * w * h;
                maps.copy_within(from..from + words, to);
                done = to + words;
            }
        }
        maps.truncate(done);
        let saved = had.saturating_sub(done);
        let moved: BTreeMap<_, _> = moves.iter().map(|&(at, to, _)| (at, to)).collect();
        let mut last = [f32::NAN; 2];
        for v in &mut self.vertices {
            if v.uv.z >= 0. {
                if v.uv.z != last[0] {
                    last = [v.uv.z, map_address(moved[&(v.uv.z as usize)])?];
                }
                v.uv.z = last[1];
            }
        }
        self.layers = self.layers.moved(|at| moved.get(&at).copied())?;
        ensure!(
            map_entries(&self.maps)?.into_iter().eq(moved.into_values()),
            "folded maps out of place"
        );
        Ok(saved)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::Path;

    /// One record. A plain one holds nothing but colour, slope and roughness.
    fn record(w: u32, h: u32, seed: u32, plain: bool) -> Vec<u32> {
        let hash = |i: u32| (i + seed).wrapping_mul(0x9e37_79b9) ^ seed;
        let n = w * h;
        let mut data = vec![w, h];
        data.extend((0..n).map(|i| hash(i) | 0xff00_0000));
        data.extend((n..2 * n).map(hash));
        let rest = if plain { 0xff00_00ff } else { 0xff40_00ff };
        data.extend((2 * n..3 * n).map(|i| hash(i) & 0xff00 | rest));
        data
    }

    /// Colour, slope and roughness of a texel, whatever the form.
    fn texel(maps: &[u32], at: usize, i: usize) -> [u32; 3] {
        let (w, h, planes) = shape(&maps[at..]);
        let plane = |k: usize| maps[at + 2 + k * w * h + i];
        let rough = if planes == 2 {
            plane(0) >> 24
        } else {
            plane(2) >> 8 & 255
        };
        [plane(0) & 0x00ff_ffff, plane(1), rough]
    }

    #[test]
    fn a_folded_map_says_the_same_and_its_surfaces_find_it() {
        let mut s = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        // Two layers of ground, a plain map, one with metal, a leaf, and one
        // that no surface uses.
        let kinds = [
            (4, 4, true),
            (4, 4, true),
            (5, 3, true),
            (3, 3, false),
            (8, 8, true),
            (2, 7, true),
        ];
        let mut old = vec![];
        s.maps.clear();
        for (seed, (w, h, plain)) in (1..).zip(kinds) {
            if old.len() != 1 {
                s.maps.resize(s.maps.len().next_multiple_of(16), 0);
            }
            old.push(s.maps.len());
            s.maps.extend(record(w, h, seed, plain));
        }
        for v in &mut s.vertices {
            v.uv.z = -1.;
        }
        for (v, (map, w)) in (s.vertices.iter_mut()).zip([(0, -1.5), (2, 0.), (3, 0.), (4, 1.)]) {
            (v.uv.z, v.uv.w) = (old[map] as f32, w);
        }
        let before = s.maps.clone();
        let saved = s.fold_maps().unwrap();
        assert_eq!(saved, before.len() - s.maps.len());
        // A word for each of fifteen texels, less what rounding takes back.
        assert_eq!(saved, 16);
        let new: Vec<_> = map_entries(&s.maps).unwrap().into_iter().collect();
        let folded: Vec<_> = new.iter().map(|&at| s.maps[at] & FOLDED != 0).collect();
        assert_eq!(folded, [false, false, true, false, false, false]);
        assert_eq!(new[1], 2 + 3 * 16);
        for (&a, &b) in old.iter().zip(&new) {
            let (w, h, _) = shape(&before[a..]);
            assert_eq!((w, h), (shape(&s.maps[b..]).0, shape(&s.maps[b..]).1));
            for i in 0..w * h {
                assert_eq!(texel(&before, a, i), texel(&s.maps, b, i));
            }
        }
        for (v, map) in s.vertices.iter().zip([0, 2, 3, 4]) {
            assert_eq!(v.uv.z as usize, new[map]);
        }
        // Nothing is left to do.
        assert_eq!(s.fold_maps().unwrap(), 0);
    }

    /// An older export has no room between its maps. If some of them get
    /// shorter, the next ones still have to begin where they may.
    #[test]
    fn tight_maps_find_room_as_well() {
        let mut s = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        let kinds = [(5, 3, false), (3, 3, true), (8, 8, true), (2, 7, false)];
        let mut old = vec![];
        s.maps.clear();
        for (seed, (w, h, plain)) in (1..).zip(kinds) {
            old.push(s.maps.len());
            s.maps.extend(record(w, h, seed, plain));
        }
        for v in &mut s.vertices {
            v.uv.z = -1.;
        }
        for (v, at) in s.vertices.iter_mut().zip(&old) {
            (v.uv.z, v.uv.w) = (*at as f32, 0.);
        }
        let before = s.maps.clone();
        s.fold_maps().unwrap();
        for (v, (&a, (w, h, plain))) in s.vertices.iter().zip(old.iter().zip(kinds)) {
            let b = v.uv.z as usize;
            assert_eq!(b, next_map(b));
            let planes = if plain { 2 } else { 3 };
            assert_eq!(shape(&s.maps[b..]), (w as usize, h as usize, planes));
            for i in 0..(w * h) as usize {
                assert_eq!(texel(&before, a, i), texel(&s.maps, b, i));
            }
        }
    }
}
