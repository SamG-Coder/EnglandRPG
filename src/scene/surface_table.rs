//! Address the Blender and TreeGen V01 records without changing their original
//! headers. Individual levels can lie beyond exact f32 integer range.
//! Keep all of their offsets in u32 words on both sides of the interface.
use super::{
    Kind, Scene, map_address, map_entries,
    surface_mips::{self, Chain},
};
use anyhow::{Result, ensure};
use std::{collections::BTreeSet, mem::size_of_val};

const SLOTS: usize = 1024;
const STRIDE: usize = 16;
const LIMIT: usize = 128 * 1024 * 1024;

fn slot(base: usize) -> usize {
    ((base as u32 >> 4).wrapping_mul(0x9e37_79b9) >> 22) as usize
}

pub(crate) fn append(s: &Scene, tables: &mut Vec<u32>) -> Result<(f32, usize, usize)> {
    if !s.paired_ground() {
        return Ok((0., 0, 0));
    }
    let data = &s.maps;
    // TreeGen prototypes follow the Blender records. Each prototype has
    // one material per part. Keep bark on its existing reconstruction path.
    let mut end = data.len();
    let mut leaves = BTreeSet::new();
    for p in s.parts.iter().filter(|p| p.kind == Kind::Foliage) {
        let uv = s.vertices[s.indices[3 * p.first as usize] as usize].uv;
        end = end.min(uv.z as usize);
        if uv.w > 0. && uv.w <= 1. {
            leaves.insert(uv.z as usize);
        }
    }
    let source = map_entries(data)?;
    let start = data.len() + tables.len();
    let addr = start.next_multiple_of(16);
    let mut total = addr + SLOTS * STRIDE;
    let mut maps = Vec::new();
    for base in source.into_iter().skip(2) {
        let (w, h) = (data[base] as usize, data[base + 1] as usize);
        let chain = if base >= end {
            if !leaves.contains(&base) || !Chain::leaf_size(w, h) {
                continue;
            }
            Chain::Leaf
        } else if w.max(h) >= 2
            && data[base + 2..base + 2 + w * h]
                .iter()
                .all(|p| p >> 24 == 255)
        {
            Chain::Opaque(1)
        } else {
            continue;
        };
        let next = total.next_multiple_of(16) + surface_mips::words(w, h, chain)?;
        if chain == Chain::Leaf && next > LIMIT {
            // A large pack may have room for the existing surface tables
            // alone. Missing leaf records use the original atlas.
            continue;
        }
        total = next;
        maps.push((base, w, h, chain));
    }
    if maps.is_empty() {
        return Ok((0., 0, 0));
    }

    ensure!(
        total <= LIMIT,
        "surface mip table exceeds V01 storage budget"
    );
    tables.try_reserve_exact(total - start)?;
    let prefix = addr - data.len();
    tables.resize(prefix + SLOTS * STRIDE, 0);
    let before = size_of_val(tables.as_slice());
    for &(base, w, h, chain) in &maps {
        // Match surfaceRecord in ground.glsl. A zero key is an empty slot.
        // [full address, last level, 1/2 (absent on leaves), 1/4, ...].
        let mut id = slot(base);
        let mut probes = 0;
        while tables[prefix + id * STRIDE] != 0 {
            probes += 1;
            ensure!(probes < 8, "excessive collisions in mip table");
            id = (id + 1) % SLOTS;
        }
        let head = prefix + id * STRIDE;
        tables[head] = base as u32;
        let last = chain.last(w, h);
        tables[head + 1] = last;
        let mut at = surface_mips::append(data, base, chain, tables)?;
        for level in chain.first()..=last {
            tables[head + 1 + level as usize] = at as u32;
            at += 2 + 3 * (w >> level).max(1) * (h >> level).max(1);
        }
        ensure!(
            at == data.len() + tables.len(),
            "wrong filtered record length"
        );
    }
    ensure!(
        data.len() + tables.len() == total && size_of_val(tables.as_slice()) > before,
        "invalid material tail"
    );
    Ok((map_address(addr)?, maps.len(), (total - start) * 4))
}

#[test]
fn gpu_index_has_ten_bits_and_preserves_carries() {
    for addr in [0, 1, 32, 33_472_544, 47_726_704, 76_333_568, 127_123_456] {
        let product = (addr as u64 >> 4) * 0x9e37_79b9;
        assert_eq!(slot(addr), ((product >> 22) & 1023) as usize);
    }
    assert!(1 + 8192usize.ilog2() < STRIDE as u32);
}
