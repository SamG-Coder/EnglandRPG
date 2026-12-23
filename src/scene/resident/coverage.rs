//! Body hair below the clothes. Every fitted garment lists the strands that
//! it hides on the matching body. Where clothes can change, strands with the
//! same garments over them lie together, so that each group can show or stay
//! out of sight as a whole. Nothing is masked per ray.
use super::{Item, Layer, Section, Vertex};
use crate::people::Stretch;
use anyhow::{Context, Result, ensure};
use std::{collections::BTreeMap, fs::File, io::Read, path::Path};

/// The garments over each vertex of the body, one bit for each item in the
/// order of the manifest. Empty if none hides anything.
pub(super) fn read<'a>(
    folder: &Path,
    items: impl Iterator<Item = &'a Item> + Clone,
) -> Result<Vec<u32>> {
    let body = (items.clone())
        .find(|item| item.slot == "body")
        .context("missing body")?;
    let mut hidden = vec![];
    for (bit, item) in items.enumerate() {
        let Some(name) = &item.covers else { continue };
        ensure!(
            (item.fabric.is_some() || item.slot == "helmet") && super::identifier(name),
            "invalid strand cover"
        );
        if &body.asset != name {
            continue;
        }
        hidden.resize(body.vertices, 0);
        let mut f = File::open(folder.join(format!("{}.cover", item.asset)))?;
        let length = f.metadata()?.len();
        ensure!(
            length > 0 && length % 8 == 0 && length <= 8 * body.vertices as u64 / 6,
            "bad strand file size"
        );
        let mut bytes = vec![0; length as usize];
        f.read_exact(&mut bytes)?;
        let mut last = 0;
        for pair in bytes.chunks_exact(8) {
            let [first, end] = bytemuck::pod_read_unaligned::<[u32; 2]>(pair).map(|x| x as usize);
            ensure!(
                first >= last && end <= hidden.len() && end >= first + 6,
                "invalid strand interval"
            );
            for over in &mut hidden[first..end] {
                *over |= 1 << bit;
            }
            last = end;
        }
    }
    Ok(hidden)
}

/// Where a body keeps its vertices if whatever a garment hides is left out.
#[cfg(test)]
pub(super) fn left(hidden: &[u32]) -> Vec<Stretch> {
    let (mut from, mut to) = (0, 0);
    let mut kept = vec![];
    for run in hidden.chunk_by(|a, b| a == b) {
        let count = run.len() as u32;
        if run[0] == 0 {
            kept.push(Stretch { from, to, count });
            to += count;
        }
        from += count;
    }
    kept
}

/// Sort the vertices and faces of every section by the garments over them.
/// Each group becomes a section of its own, and the one that nothing hides
/// comes first. Unless he can `change`, all other groups are left out.
pub(super) fn sort(
    body: &mut Item,
    hidden: &[u32],
    change: bool,
    v: &mut [Vertex],
    indices: &mut [u32],
) -> Result<Vec<Stretch>> {
    ensure!(
        v.len() == hidden.len() && body.slot == "body",
        "wrong strand coverage"
    );
    let mut place = vec![u32::MAX; v.len()];
    let mut strands = vec![];
    let (mut from, mut to) = (0, 0);
    let (mut src, mut dest) = (0, 0);
    let mut left = body.sections.len();
    for section in std::mem::take(&mut body.sections) {
        let faces = src..src + 3 * section.triangles;
        src = faces.end;
        left -= 1;
        // The sections follow each other in the file, vertices and faces.
        let ids = &indices[faces.clone()];
        let top = ids.iter().max().map_or(from, |&i| i as usize + 1);
        ensure!(
            top <= v.len() && ids.iter().all(|&i| i as usize >= from),
            "overlapping sections under a strand cover"
        );
        let end = if left == 0 { v.len() } else { top };
        let over = &hidden[from..end];
        let runs = over.chunk_by(|a, b| a == b);

        // Where the next strand of each group goes.
        let mut next = BTreeMap::new();
        for run in runs.clone().filter(|run| change || run[0] == 0) {
            *next.entry(run[0]).or_insert(0) += run.len();
        }
        for next in next.values_mut() {
            let size = std::mem::replace(next, to);
            to += size;
        }
        // Hidden strands step aside while the others close their gaps.
        let mut aside = vec![];
        for run in runs {
            let old = from..from + run.len();
            from = old.end;
            let Some(next) = next.get_mut(&run[0]) else {
                continue;
            };
            strands.push(Stretch {
                from: old.start as u32,
                to: *next as u32,
                count: run.len() as u32,
            });
            for (k, place) in place[old.clone()].iter_mut().enumerate() {
                *place = (*next + k) as u32;
            }
            if run[0] == 0 {
                v.copy_within(old, *next);
            } else {
                aside.push((*next, v[old].to_vec()));
            }
            *next += run.len();
        }
        for (to, strand) in aside {
            v[to..to + strand.len()].copy_from_slice(&strand);
        }

        let start = dest;
        let mut aside: BTreeMap<u32, Vec<u32>> = BTreeMap::new();
        for at in faces.step_by(3) {
            let ids: [u32; 3] = std::array::from_fn(|k| indices[at + k]);
            let [under, b, c] = ids.map(|i| hidden[i as usize]);
            ensure!(
                [b, c] == [under; 2] && (under == 0 || section.layer == Layer::Hair),
                "partial strand or non-hair coverage"
            );
            let ids = ids.map(|i| place[i as usize]);
            if under == 0 {
                indices[dest..dest + 3].copy_from_slice(&ids);
                dest += 3;
            } else if change {
                aside.entry(under).or_default().extend(ids);
            }
        }
        let mut group = |under, size: usize| {
            if size != 0 {
                body.sections.push(Section {
                    layer: section.layer,
                    triangles: size / 3,
                    binding: section.binding,
                    under,
                });
            }
        };
        group(0, dest - start);
        for (under, ids) in aside {
            indices[dest..dest + ids.len()].copy_from_slice(&ids);
            dest += ids.len();
            group(under, ids.len());
        }
    }
    ensure!(dest > 0, "empty covered body");
    body.vertices = to;
    body.triangles = dest / 3;
    Ok(strands)
}

#[cfg(test)]
mod tests {
    use super::*;
    use bytemuck::Zeroable;

    fn body(sections: &str, vertices: usize, triangles: usize) -> Item {
        serde_json::from_str(&format!(
            r#"{{"slot":"body","asset":"model","vertices":{vertices},"triangles":{triangles},
            "sections":[{sections}]}}"#
        ))
        .unwrap()
    }

    fn three() -> Item {
        let sections = ["skin", "hair", "cloth"]
            .map(|layer| format!(r#"{{"layer":"{layer}","triangles":1}}"#))
            .join(",");
        body(&sections, 9, 3)
    }

    /// Vertices that remember their place in the file.
    fn marked(count: usize) -> Vec<Vertex> {
        let mut v = vec![Vertex::zeroed(); count];
        for (i, v) in v.iter_mut().enumerate() {
            v.position.x = i as f32;
        }
        v
    }

    #[test]
    fn covered_fibre_can_only_remove_whole_hair_triangles() {
        let mut mesh = three();
        let mut v = marked(9);
        let mut ids = [0, 1, 2, 3, 4, 5, 6, 7, 8];
        let mut mask = [0; 9];
        mask[3..6].fill(1);
        let kept = sort(&mut mesh, &mask, false, &mut v, &mut ids).unwrap();
        assert_eq!(&ids[..6], &[0, 1, 2, 3, 4, 5]);
        assert_eq!(
            (mesh.vertices, mesh.triangles, mesh.sections.len()),
            (6, 2, 2)
        );
        assert_eq!(mesh.sections[1].layer, Layer::Cloth);
        assert_eq!(v[3].position.x, 6.);
        assert_eq!(kept, left(&mask));
        for change in [false, true] {
            for i in [0, 3, 6] {
                mask.fill(0);
                mask[i] = 1;
                let mut ids = [0, 1, 2, 3, 4, 5, 6, 7, 8];
                assert!(sort(&mut three(), &mask, change, &mut marked(9), &mut ids).is_err());
            }
        }
    }

    #[test]
    fn strands_with_the_same_clothes_over_them_lie_together() {
        // Skin, eight strands of one face each, and lashes behind them.
        let sections = r#"{"layer":"skin","triangles":1},{"layer":"hair","triangles":8},
            {"layer":"hair","triangles":1}"#;
        let over = [0, 2, 6, 0, 2, 4, 6, 0];
        let mut hidden = vec![0; 30];
        for (k, &over) in over.iter().enumerate() {
            hidden[3 + 3 * k..6 + 3 * k].fill(over);
        }
        let mut mesh = body(sections, 30, 10);
        let mut v = marked(30);
        let mut ids: Vec<u32> = (0..30).collect();
        let strands = sort(&mut mesh, &hidden, true, &mut v, &mut ids).unwrap();
        let groups: Vec<_> = (mesh.sections.iter())
            .map(|s| (s.under, s.triangles))
            .collect();
        assert_eq!(groups, [(0, 1), (0, 3), (2, 2), (4, 1), (6, 2), (0, 1)]);
        assert_eq!((mesh.vertices, mesh.triangles), (30, 10));
        // Every face still has its own three vertices, each group a range.
        let mut at = 0;
        let mut end = 0;
        for section in &mesh.sections {
            let own = &ids[3 * at..3 * (at + section.triangles)];
            for face in own.chunks_exact(3) {
                let old = [0, 1, 2].map(|k| v[face[k] as usize].position.x as usize);
                assert!(old[0].is_multiple_of(3) && old == [old[0], old[0] + 1, old[0] + 2]);
                assert_eq!(hidden[old[0]], section.under);
            }
            assert_eq!(own.iter().min(), Some(&end));
            end = own.iter().max().unwrap() + 1;
            at += section.triangles;
        }
        assert_eq!((at, end), (10, 30));
        // And the way there is known for each of them.
        assert_eq!(strands.iter().map(|s| s.count).sum::<u32>(), 30);
        assert!(strands.is_sorted_by_key(|s| s.from));
        for s in strands {
            for k in 0..s.count {
                assert_eq!(v[(s.to + k) as usize].position.x, (s.from + k) as f32);
            }
        }
    }

    #[test]
    fn a_man_who_cannot_change_keeps_only_what_shows() {
        let sections = r#"{"layer":"hair","triangles":4}"#;
        let hidden = [0, 0, 0, 8, 8, 8, 0, 0, 0, 2, 2, 2];
        let sorted = |change| {
            let (mut mesh, mut v) = (body(sections, 12, 4), marked(12));
            let mut ids: Vec<u32> = (0..12).collect();
            sort(&mut mesh, &hidden, change, &mut v, &mut ids).unwrap();
            (mesh, v, ids)
        };
        let (mesh, v, ids) = sorted(false);
        let (whole, all, faces) = sorted(true);
        assert_eq!((mesh.vertices, mesh.triangles), (6, 2));
        assert_eq!((whole.vertices, whole.triangles), (12, 4));
        // What shows is the same either way.
        assert_eq!(ids[..6], faces[..6]);
        assert!((0..6).all(|i| v[i].position.x == all[i].position.x));
        assert_eq!(whole.sections[0].triangles, mesh.sections[0].triangles);
    }
}
