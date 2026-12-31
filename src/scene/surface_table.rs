//! Address the Blender and TreeGen V01 records without changing their original
//! headers. Individual levels can lie beyond exact f32 integer range.
//! Keep all of their offsets in u32 words on both sides of the interface.
use super::{
    Kind, Scene, fold, map_address, map_entries, next_map, next_record,
    surface_mips::{self, Chain},
};
use crate::{
    bulk,
    crowd::{GRAIN, Sheet},
    nvidia::layers::Layer,
};
use anyhow::{Context, Result, ensure};
use std::{collections::BTreeSet, mem::size_of_val, ops::Range};

const SLOTS: usize = 1024;
const STRIDE: usize = 16;
const LIMIT: usize = 128 * 1024 * 1024;
const PEOPLE: usize = super::FIGHTERS + super::resident::NEIGHBOURS;
pub(super) const MAX_WORDS: usize = LIMIT + PEOPLE * super::resident::MATERIAL_WORDS;
// Level offsets are always below 2^31. The high bit describes the stored
// planes to surfaceLevel() in ground.glsl. Original V01 words stay intact.
const PAIR: u32 = 1 << 31;

fn slot(base: usize) -> usize {
    ((base as u32 >> 4).wrapping_mul(0x9e37_79b9) >> 22) as usize
}

/// The slot in which the shader finds this map, if it has room for it.
fn free(table: &[u32], base: usize) -> Option<usize> {
    let slots = (0..8).map(|k| (slot(base) + k) % SLOTS);
    slots.into_iter().find(|id| table[id * STRIDE] == 0)
}

fn all(texels: &[u32], test: impl Fn(u32) -> bool + Sync) -> bool {
    let pass = |_, piece: &[u32]| {
        ensure!(piece.iter().all(|&p| test(p)), "another kind of surface");
        Ok(())
    };
    bulk::check(texels, pass).is_ok()
}

/// The smaller maps that `append` has made.
#[derive(Default)]
pub(crate) struct Smaller {
    /// Where the list of them lies, or 0 without one.
    pub address: f32,
    /// How many maps have some, and the bytes of all with the list.
    pub count: usize,
    pub bytes: usize,
    /// Where those of each map lie.
    pub chains: Vec<Range<usize>>,
}

pub(crate) fn append(s: &Scene, tables: &mut Vec<u32>, omitted: usize) -> Result<Smaller> {
    if s.maps == [0] {
        return Ok(Smaller::default());
    }
    let data = &s.maps;
    ensure!(
        omitted.is_multiple_of(16) && omitted < data.len(),
        "invalid resident map offset"
    );
    // The shader keeps the original logical addresses. Count only words
    // that actually remain in the storage buffer against its byte limit.
    let resident = &data[omitted..];
    // Keep the Village and its filtered mip levels on the same budget.
    // Only what is appended with a layer of its own, such as clothes, things
    // and painted walls, can draw on the separately capped allowance.
    let limit = if (s.parts.iter()).any(|p| p.layer.is_some_and(|l| l != Layer::Water)) {
        MAX_WORDS
    } else {
        LIMIT
    };
    // A room can start with a material at word zero, and combined scenes
    // may place TreeGen records before or after the other opaque surfaces.
    // Each foliage part refers to one atlas. Bark is filtered separately.
    let mut foliage = BTreeSet::new();
    let mut leaves = BTreeSet::new();
    for p in s.parts.iter().filter(|p| p.kind == Kind::Foliage) {
        let uv = s.vertices[s.indices[3 * p.first as usize] as usize].uv;
        foliage.insert(uv.z as usize);
        if uv.w > 0. && uv.w <= 1. {
            leaves.insert(uv.z as usize);
        }
    }
    // Each garment refers to one swatch. Its stitches may have none. Waves on
    // broad water that are too far away to be seen still spread the light.
    let mut woven = BTreeSet::new();
    for p in s.parts.iter().filter(|p| !p.lent) {
        if matches!(
            p.layer,
            Some(Layer::Linen | Layer::Wool | Layer::Leather | Layer::Water)
        ) {
            let corners = &s.indices[3 * p.first as usize..][..3 * p.count as usize];
            let mut addresses = corners.iter().map(|&i| s.vertices[i as usize].uv.z);
            woven.extend(addresses.find(|&z| z >= 0.).map(|z| z as usize));
        }
    }
    let source = map_entries(data)?;
    let start = data.len() + tables.len();
    let addr = next_map(start);
    let mut total = addr + SLOTS * STRIDE;
    let mut maps = Vec::new();
    let paired = if s.paired_ground() { 2 } else { 0 };
    for base in source.into_iter().skip(paired) {
        let (w, h, planes) = fold::shape(&data[base..]);
        let chain = if foliage.contains(&base) {
            if !leaves.contains(&base) || !Chain::leaf_size(w, h) {
                continue;
            }
            Chain::Leaf
        } else if w.max(h) >= 2 && planes == 2 {
            if woven.contains(&base) {
                Chain::Woven
            } else {
                Chain::OpaquePair
            }
        } else if w.max(h) >= 2 && all(&data[base + 2..][..w * h], |p| p >> 24 == 255) {
            let orm = base + 2 + 2 * w * h;
            if all(&data[orm..][..w * h], |p| p >> 16 == 0xff00) {
                if woven.contains(&base) {
                    Chain::Woven
                } else {
                    Chain::OpaquePair
                }
            } else {
                Chain::Opaque(1)
            }
        } else {
            continue;
        };
        ensure!(base >= omitted, "filtered source omitted from map buffer");
        let words = surface_mips::words(w, h, chain)?;
        let next = omitted + next_record(total - omitted, words) + words;
        if next - omitted > limit {
            // Omit optional levels if a valid source pack leaves no space
            // in the addressable tail. Its original maps remain available.
            continue;
        }
        total = next;
        maps.push((base, w, h, chain));
    }
    if maps.is_empty() {
        return Ok(Smaller::default());
    }

    tables.try_reserve_exact(total - start)?;
    let prefix = addr - data.len();
    tables.resize(prefix + SLOTS * STRIDE, 0);
    let before = size_of_val(tables.as_slice());
    let wanted: Vec<_> = (maps.iter())
        .map(|&(base, _, _, chain)| (base - omitted, chain))
        .collect();
    let places = surface_mips::append(resident, &wanted, tables)?;
    let mut chains = Vec::with_capacity(maps.len());
    for (&(base, w, h, chain), place) in maps.iter().zip(places) {
        // Match surfaceRecord in ground.glsl. A zero key is an empty slot.
        // [address + 1, last level, 1/2 (absent on leaves), 1/4, ...].
        let id = free(&tables[prefix..], base).context("excessive collisions in mip table")?;
        let head = prefix + id * STRIDE;
        tables[head] = base as u32 + 1;
        let last = chain.last(w, h);
        tables[head + 1] = last;
        let mut at = omitted + place;
        let end = at + surface_mips::words(w, h, chain)?;
        let flags = if chain.planes() == 2 { PAIR } else { 0 };
        for level in chain.first()..=last {
            tables[head + 1 + level as usize] = at as u32 | flags;
            at += 2 + chain.planes() * (w >> level).max(1) * (h >> level).max(1);
        }
        ensure!(at == end, "wrong filtered record length");
        chains.push(omitted + place..end);
    }
    ensure!(
        data.len() + tables.len() == total && size_of_val(tables.as_slice()) > before,
        "invalid material tail"
    );
    Ok(Smaller {
        address: map_address(addr)?,
        count: maps.len(),
        bytes: (total - start) * 4,
        chains,
    })
}

/// The list that `append` has put there.
pub(crate) fn list<'a>(s: &Scene, address: f32, tables: &'a mut [u32]) -> &'a mut [u32] {
    &mut tables[address as usize - s.maps.len()..][..SLOTS * STRIDE]
}

/// A map of people with all smaller ones behind it, as `lend` wants them, and
/// where each of those begins. Nothing for one that says more than colour,
/// slope and roughness.
pub(crate) fn ready(record: &[u32], woven: bool) -> Result<Option<(Vec<u32>, Vec<u32>)>> {
    let Some(mut words) = fold::folded(record) else {
        return Ok(None);
    };
    let chain = if woven {
        Chain::Woven
    } else {
        Chain::OpaquePair
    };
    let (w, h, _) = fold::shape(&words);
    let mut smaller = vec![];
    let mut at = surface_mips::append(&words, &[(0, chain)], &mut smaller)?[0];
    words.append(&mut smaller);
    let mut levels = vec![];
    for level in 1..=chain.last(w, h) {
        levels.push(u32::try_from(at)?);
        at += 2 + chain.planes() * (w >> level).max(1) * (h >> level).max(1);
    }
    ensure!(at == words.len(), "wrong filtered record length");
    Ok(Some((words, levels)))
}

/// Tell the shader where a map with smaller ones will be when it is there.
/// `end` is where the last one ends, and `table` where the list lies among the
/// words. The card does without the first `bias` words. Returns where this one
/// begins.
pub(crate) fn lend(
    sheet: &Sheet,
    end: usize,
    bias: usize,
    table: Option<&mut [u32]>,
) -> Result<usize> {
    let grain = GRAIN as usize;
    let mut base = bias + (end - bias).next_multiple_of(grain);
    if let Some(table) = table {
        let id = loop {
            if let Some(id) = free(table, base) {
                break id;
            }
            base += grain;
        };
        let own = &mut table[id * STRIDE..][..STRIDE];
        ensure!(sheet.levels.len() + 2 <= STRIDE, "too many smaller maps");
        (own[0], own[1]) = (base as u32 + 1, sheet.levels.len() as u32);
        let flags = if sheet.planes == 2 { PAIR } else { 0 };
        for (word, level) in own[2..].iter_mut().zip(&sheet.levels) {
            *word = (base as u32 + level) | flags;
        }
    }
    map_address(base)?;
    ensure!(base + sheet.words < PAIR as usize, "too many maps");
    Ok(base)
}

#[test]
fn the_first_room_material_can_start_at_zero() {
    let mut s = Scene::load(std::path::Path::new("fixtures/room/room.json")).unwrap();
    s.maps = vec![2, 2];
    s.maps.extend([0xff80_8080; 4]);
    s.maps.extend([0xffff_8080; 4]);
    s.maps.extend([0xff40_a0ff; 4]);
    let mut tables = vec![42; 3];
    let made = append(&s, &mut tables, 0).unwrap();
    let (address, count, bytes) = (made.address, made.count, made.bytes);
    assert_eq!(count, 1);
    assert_eq!(bytes, 4 * (tables.len() - 3));
    assert_eq!(&tables[..3], &[42; 3]);
    let head = address as usize - s.maps.len() + slot(0) * STRIDE;
    assert_eq!(&tables[head..head + 2], &[1, 1]);
    let last = tables[head + 2] as usize - s.maps.len();
    assert_eq!(&tables[last..last + 2], &[1, 1]);
    assert_eq!(tables[last + 2], s.maps[2]);
    assert_eq!(tables[last + 4], s.maps[10]);
    // Without the metallic fraction the two-plane version is exact.
    s.maps[10..].fill(0xff00_a0ff);
    let mut two = vec![42; 3];
    let Smaller { count, bytes, .. } = append(&s, &mut two, 0).unwrap();
    assert_eq!(count, 1);
    assert_eq!(bytes + 4, 4 * (tables.len() - 3));
    assert_eq!(two[head + 2], tables[head + 2] | PAIR);
    assert_eq!(two[last + 2], 0xa080_8080);
    assert_eq!(two[last + 3], tables[last + 3]);
    s.maps[11] ^= 1 << 24;
    let mut transmitted = vec![42; 3];
    append(&s, &mut transmitted, 0).unwrap();
    assert_eq!(transmitted[head + 2] & PAIR, 0);
}

#[test]
fn only_a_worn_map_keeps_its_relief_as_roughness() {
    let mut s = Scene::load(std::path::Path::new("fixtures/room/room.json")).unwrap();
    // Two threads lean apart. The mean normal of the pair is level.
    s.maps = vec![2, 1, 0xff80_8080, 0xff80_8080, 0xffee_8040, 0xffee_80c0];
    s.maps.extend([0xff00_80ff; 2]);
    let first = 3 * s.parts[0].first as usize;
    let corner = s.indices[first + 1] as usize;
    s.vertices[corner].uv.z = 0.;
    let level = |s: &Scene| {
        let mut tables = vec![];
        append(s, &mut tables, 0).unwrap();
        tables[tables.len() - 2..].to_vec()
    };
    let plain = level(&s);
    assert_eq!(plain[0], 0x8080_8080);
    s.parts[0].layer = Some(Layer::Wool);
    let worn = level(&s);
    assert_eq!(worn[1], plain[1]);
    assert_eq!(worn[0] & 0x00ff_ffff, plain[0] & 0x00ff_ffff);
    assert!(worn[0] >> 24 > plain[0] >> 24);
}

#[test]
fn gpu_index_has_ten_bits_and_preserves_carries() {
    for addr in [0, 1, 32, 33_472_544, 47_726_704, 76_333_568, 127_123_456] {
        let product = (addr as u64 >> 4) * 0x9e37_79b9;
        assert_eq!(slot(addr), ((product >> 22) & 1023) as usize);
    }
    assert!(1 + 8192usize.ilog2() < STRIDE as u32);
}
