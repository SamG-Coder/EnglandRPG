//! Replace only the head of an already fitted resident. Body and clothing
//! retain their own materials, weights, patterns and order in the wardrobe.
use super::{Kind, Layer, Scene};
use crate::people::{Piece, Region, Stretch};
use crate::scene::hair::{RING, TUBE};
use anyhow::{Context, Result, ensure};

pub(super) fn strip(scene: &mut Scene, actor: usize) -> Result<()> {
    let man = scene
        .actors
        .get_mut(actor)
        .context("Nobody needs a resident with motion")?;
    ensure!(
        !man.flesh && man.near == 0 && man.walk.mouth.is_none(),
        "expected a single fitted resident"
    );
    let start = scene
        .parts
        .iter()
        .position(|p| p.actor == actor && p.kind == Kind::Skinned && p.layer == Some(Layer::Skin))
        .context("resident skin")?;
    let body = scene.parts[start].wear.item;
    let lo = man
        .strands
        .iter()
        .map(|s| s.to)
        .min()
        .context("resident body")?;
    let hi = man.strands.iter().map(|s| s.to + s.count).max().unwrap();
    let mut map = vec![0u32; (hi - lo) as usize + 1];
    let mut root_count = 0usize;
    let mut kept = 0usize;
    for part in scene.parts[start..]
        .iter()
        .take_while(|p| p.wear.item == body)
    {
        let faces = &scene.indices[3 * part.first as usize..][..3 * part.count as usize];
        match part.layer {
            // The body asset also owns his waist covering.
            Some(Layer::Skin | Layer::Cloth) => {
                let piece = man
                    .pieces
                    .iter()
                    .find(|p| p.range.contains(&faces[0]))
                    .context("missing resident body binding")?;
                map[(piece.range.start - lo) as usize..(piece.range.end - lo) as usize].fill(1);
            }
            Some(Layer::Hair) => {
                // Like scene::hair::gather, use the actual triangular rings.
                // Consecutive segments of one fibre share the entire end ring.
                let (segments, rest) = faces.as_chunks::<{ TUBE.len() }>();
                ensure!(rest.is_empty(), "incomplete resident hair tube");
                let mut last = None;
                let mut keep = false;
                for segment in segments {
                    let i = segment[0];
                    ensure!(
                        *segment == TUBE.map(|n| i + n) && i >= lo && i + (2 * RING) as u32 <= hi,
                        "resident hair topology"
                    );
                    if last != Some(i) {
                        let roots = &scene.vertices[i as usize..][..RING];
                        let z = roots.iter().map(|v| v.position.z).sum::<f32>() / RING as f32;
                        keep = z < 1.478 + man.walk.stature;
                        root_count += 1;
                        kept += usize::from(keep);
                    }
                    if keep {
                        map[(i - lo) as usize..][..2 * RING].fill(1);
                    }
                    last = Some(i + RING as u32);
                }
            }
            Some(Layer::Eyes) => {}
            _ => anyhow::bail!("unexpected layer on resident body"),
        }
    }

    // In-place prefix sum. map[k] now names the first surviving point at or
    // after k. A discarded corner and its successor have the same number.
    let mut next = lo;
    for (k, mark) in map.iter_mut().enumerate() {
        let keep = std::mem::replace(mark, next) != 0;
        if keep {
            scene.vertices[next as usize] = scene.vertices[lo as usize + k];
            next += 1;
        }
    }
    let removed = hi - next;
    scene.vertices.copy_within(hi as usize.., next as usize);
    scene
        .vertices
        .truncate(scene.vertices.len() - removed as usize);
    if !scene.wind.is_empty() {
        // Resident vertices are independent of the vegetation wind field.
        scene.wind.truncate(scene.vertices.len());
    }
    let remap = |i: u32| {
        if i >= hi {
            i - removed
        } else {
            map[(i - lo) as usize]
        }
    };
    let mut dst = scene.parts[start].first as usize * 3;
    for mut part in scene.parts.split_off(start) {
        ensure!(part.actor == actor && !part.lent, "resident must be last");
        let offset = part.first as usize * 3;
        let first = dst;
        for src in (offset..offset + part.count as usize * 3).step_by(3) {
            let [a, b, c] = scene.indices[src..][..3] else {
                unreachable!()
            };
            if remap(a) == remap(a + 1) {
                continue;
            }
            scene.indices[dst..dst + 3].copy_from_slice(&[a, b, c].map(remap));
            dst += 3;
        }
        if first != dst {
            part.first = (first / 3) as u32;
            part.count = ((dst - first) / 3) as u32;
            scene.parts.push(part);
        }
    }
    scene.indices.truncate(dst);
    man.pieces.retain_mut(|p| {
        p.range = remap(p.range.start)..remap(p.range.end);
        if p.wear.item == body {
            p.lids.clear();
        }
        !p.range.is_empty()
    });
    // Keep the file-to-scene correspondence for each retained run before
    // hair::gather moves the strand buffers to the tail of the scene.
    for run in std::mem::take(&mut man.strands) {
        let mut at = 0;
        while at < run.count {
            let start = at;
            let to = remap(run.to + at);
            while at < run.count && remap(run.to + at + 1) > remap(run.to + at) {
                at += 1;
            }
            if at > start {
                man.strands.push(Stretch {
                    from: run.from + start,
                    to,
                    count: at - start,
                });
            } else {
                at += 1;
            }
        }
    }
    eprintln!(
        "Resident head removed: {removed} vertices, retained {kept}/{root_count} body strands"
    );
    fitted_layers(scene, actor)
}

/// The linen was sewn to the blue wool on the same hanging surface. Only
/// independent garments need the inward allowance for sliding under a cote.
fn fitted_layers(scene: &mut Scene, actor: usize) -> Result<()> {
    let man = &mut scene.actors[actor];
    let item = |name: &str| man.items.iter().position(|v| v == name).map(|k| 1u32 << k);
    let (Some(shirt), Some(cote)) = (item("linen-shirt"), item("blue-wool-cote")) else {
        return Ok(());
    };
    let mut order = crate::people::cloth::Order::default();
    let (mut linen, mut wool) = (None, None);
    for piece in &man.pieces {
        if let Some(pattern) = &piece.cloth {
            let start = order.first(pattern);
            if piece.wear.item == shirt {
                linen = Some(start);
            } else if piece.wear.item == cote {
                wool = Some(start);
            }
        }
    }
    if linen.is_none() || linen != wool {
        return Ok(());
    }
    for piece in &mut man.pieces {
        if piece.wear.item == shirt {
            piece.beneath &= !cote;
        }
    }
    let Some(braies) = item("short-linen") else {
        return Ok(());
    };
    let Some(piece) = man.pieces.iter_mut().find(|p| p.wear.item == braies) else {
        return Ok(());
    };
    // The wide skirt is farther away than the normal coverage search in
    // under::deep. Above the hips the braies lie entirely under both layers.
    // Keep the lower legs and cuffs in view from below the hem.
    let hips = 0.84 + 0.69 * man.walk.stature;
    let at = scene
        .parts
        .iter()
        .position(|p| p.actor == actor && p.wear == piece.wear)
        .context("missing resident braies")?;
    let part = &scene.parts[at];
    let first = part.first as usize;
    let before = part.count as usize;
    let count = before + piece.deep.len();
    let faces = &mut scene.indices.as_chunks_mut::<3>().0[first..first + count];
    let numbers = cover_waist(faces, &piece.deep, |id| {
        scene.vertices[id as usize].position.z > hips
    });
    let dst = count - numbers.len();
    if dst == before {
        return Ok(());
    }
    ensure!(dst > 0, "missing braies cuffs");
    if piece.deep.is_empty() {
        let mut below = crate::motion::Part::new(&part.name, first + dst, numbers.len(), part.kind);
        below.actor = actor;
        below.layer = part.layer;
        below.placement = part.placement;
        below.wear = part.wear;
        below.wear.under |= shirt | cote;
        scene.parts.insert(at + 1, below);
    } else {
        let below = &mut scene.parts[at + 1];
        ensure!(
            below.wear.item == braies && below.count as usize == piece.deep.len(),
            "invalid covered braies range"
        );
        below.first = (first + dst) as u32;
        below.count = numbers.len() as u32;
    }
    scene.parts[at].count = dst as u32;
    piece.deep = numbers.into();
    eprintln!(
        "Resident: {} more waistband faces under the hanging shirt and cote",
        before - dst
    );
    Ok(())
}

/// Walk the original file order across the two runs made by layers::split.
/// Preserve its deep faces and their original numbers for later reads.
fn cover_waist(faces: &mut [[u32; 3]], previous: &[u32], above: impl Fn(u32) -> bool) -> Vec<u32> {
    let before = faces.len() - previous.len();
    let mut hidden = Vec::new();
    let mut numbers = Vec::new();
    let (mut visible, mut deep, mut dst) = (0, 0, 0);
    for i in 0..faces.len() as u32 {
        let covered = previous.get(deep) == Some(&i);
        let face = if covered {
            deep += 1;
            faces[before + deep - 1]
        } else {
            visible += 1;
            faces[visible - 1]
        };
        if covered || face.into_iter().all(&above) {
            hidden.push(face);
            numbers.push(i);
        } else {
            faces[dst] = face;
            dst += 1;
        }
    }
    faces[dst..].copy_from_slice(&hidden);
    numbers
}

/// The skin and its neck fibres use the existing neck blend. The eyes and
/// upper groom are rigid head attachments. All points are in the fitted pose.
pub(super) fn bind(scene: &mut Scene, actor: usize, first_part: usize) -> Result<()> {
    let man = scene.actors.get_mut(actor).context("resident")?;
    let body = scene.parts[..first_part]
        .iter()
        .find(|p| p.actor == actor && p.kind == Kind::Skinned && p.layer == Some(Layer::Skin))
        .context("resident skin")?;
    let (wear, placement) = (body.wear, body.placement);
    let skin = scene.parts.get(first_part).context("missing Nobody head")?;
    ensure!(
        skin.layer == Some(Layer::Skin),
        "expected Nobody head skin first"
    );
    let start = skin.first;
    let mut place = man
        .pieces
        .iter()
        .take_while(|p| p.wear.item == wear.item)
        .count();
    for (k, part) in scene.parts[first_part..].iter_mut().enumerate() {
        part.actor = actor;
        part.placement = placement;
        part.wear = wear;
        let fibre = part.kind == Kind::Skinned && part.layer == Some(Layer::Hair);
        if k != 0 && !fibre {
            part.kind = Kind::Head;
            continue;
        }
        part.kind = Kind::Skinned;
        let ids = &scene.indices[3 * part.first as usize..][..3 * part.count as usize];
        let first = *ids.iter().min().context("empty head part")?;
        let end = *ids.iter().max().unwrap() + 1;
        ensure!(
            !fibre || ((end - first) as usize).is_multiple_of(RING),
            "incomplete neck fibre"
        );
        man.pieces.insert(
            place,
            Piece {
                range: first..end,
                wear,
                over: 0,
                beneath: 0,
                deep: Default::default(),
                region: Region::Body,
                sewn: vec![],
                // In the triangle fallback, every vertex in a ring follows
                // its centre, just as it does in the round-thread path.
                link: if fibre { RING } else { 1 },
                cloth: None,
                lids: vec![],
            },
        );
        place += 1;
    }
    // The acceleration builder counts bare parts up to the first garment.
    // Preserve the order of hair runs for gather(). Vertices can stay put.
    let at = scene.parts[..first_part]
        .iter()
        .rposition(|p| {
            p.actor == actor
                && matches!(p.kind, Kind::Head | Kind::Skinned)
                && p.wear.item == wear.item
        })
        .context("resident body")?
        + 1;
    if at < first_part {
        let dest = scene.parts[at].first;
        let faces = scene.indices.len() / 3 - start as usize;
        let parts = scene.parts.len() - first_part;
        scene.indices[3 * dest as usize..].rotate_right(3 * faces);
        for part in &mut scene.parts[at..first_part] {
            part.first += faces as u32;
        }
        for part in &mut scene.parts[first_part..] {
            part.first -= start - dest;
        }
        scene.parts[at..].rotate_right(parts);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::motion::Part;
    use crate::people::{Actor, Wear, tests::level};
    use crate::scene::{Vertex, hair};
    use bytemuck::Zeroable;
    use glam::{Mat4, Quat, Vec3, Vec4};

    #[test]
    fn waistband_keeps_cuffs_and_source_face_numbers() {
        use crate::scene::resident::layers;
        let source: Vec<_> = (0..10).map(|i| [i, i + 1, i + 2]).collect();
        let mut faces = source.clone();
        let prior = layers::sort(&mut faces, |f| ![2, 7].contains(&f[0]));
        let covered = cover_waist(&mut faces, &prior, |i| i >= 5);
        assert_eq!(covered, [2, 5, 6, 7, 8, 9]);
        assert_eq!(faces[3], [4, 5, 6]);
        let mut reloaded = source;
        layers::sort_like(&mut reloaded, &covered);
        assert_eq!(faces, reloaded);
        assert_eq!(cover_waist(&mut faces, &covered, |i| i >= 5), covered);
        assert_eq!(faces, reloaded);
    }

    #[test]
    fn replacement_preserves_body_strands_and_wardrobe() -> Result<()> {
        let mut scene = Scene::empty();
        let mut man = Actor {
            walk: level(0.).into(),
            beast: None,
            pieces: vec![],
            rotation: Quat::IDENTITY,
            fights: false,
            flesh: false,
            items: vec!["body".into(), "shirt".into()],
            dress: 3,
            near: 0,
            wide: vec![0.; 2],
            strands: vec![Stretch {
                from: 0,
                to: 3,
                count: 25,
            }],
            bare: None,
        };
        let placement = Mat4::from_translation(Vec3::new(1., 2., 3.));
        let mut point = Vertex::zeroed();
        point.uv = Vec4::new(0., 0., -1., 0.);
        point.normal.w = 0.036;
        scene.vertices.resize(31, point);
        scene.vertices[13..25]
            .iter_mut()
            .for_each(|v| v.position.z = 1.6);
        scene.indices.extend([0, 1, 2]);
        scene.parts.push(Part::new("room", 0, 1, Kind::Static));
        // The first vertex of the skin is no longer in any triangle.
        for (range, layer, item, ids) in [
            (3..7, Layer::Skin, 1, vec![4, 5, 6]),
            (7..10, Layer::Eyes, 1, vec![7, 8, 9]),
            (10..25, Layer::Hair, 1, hair::groom(10, &[3, 2])),
            (25..28, Layer::Cloth, 1, vec![25, 26, 27]),
            (28..31, Layer::Linen, 2, vec![28, 29, 30]),
        ] {
            let mut part = Part::new(
                "resident",
                scene.indices.len() / 3,
                ids.len() / 3,
                Kind::Skinned,
            );
            part.placement = placement;
            part.wear = Wear { item, under: 0 };
            part.layer = Some(layer);
            man.pieces.push(Piece {
                range,
                wear: part.wear,
                over: 0,
                beneath: 0,
                deep: Default::default(),
                region: Region::Body,
                sewn: vec![],
                link: 1,
                cloth: None,
                lids: vec![],
            });
            scene.indices.extend(ids);
            scene.parts.push(part);
        }
        scene.actors.push(man);
        strip(&mut scene, 0)?;
        assert_eq!(scene.vertices.len(), 22);
        assert_eq!(scene.actors[0].pieces[1].range, 7..16);
        assert_eq!(scene.actors[0].pieces[3].range, 19..22);
        assert_eq!(scene.vertices[15].position.z, 1.6);
        assert_eq!(scene.people().unwrap().vertex, 3);
        let first = scene.parts.len();
        point.normal.w = 0.046521;
        scene.vertices.resize(40, point);
        for (k, ring) in scene.vertices[28..].chunks_exact_mut(RING).enumerate() {
            for v in ring {
                v.uv = Vec4::new(0.25, -0.5 - k as f32, -1., 0.);
            }
        }
        for (layer, kind, ids) in [
            (Layer::Skin, Kind::Head, vec![22, 23, 24]),
            (Layer::Eyes, Kind::Head, vec![25, 26, 27]),
            (Layer::Hair, Kind::Head, hair::groom(28, &[2])),
            (Layer::Hair, Kind::Skinned, hair::groom(34, &[2])),
        ] {
            let mut part = Part::new(
                "Nobody | test",
                scene.indices.len() / 3,
                ids.len() / 3,
                kind,
            );
            part.layer = Some(layer);
            scene.indices.extend(ids);
            scene.parts.push(part);
        }
        bind(&mut scene, 0, first)?;
        hair::gather(&mut scene);
        assert_eq!(scene.actors[0].pieces[3].range, 22..25);
        assert_eq!(scene.actors[0].pieces[4].range, 34..40);
        assert_eq!(scene.actors[0].pieces[4].link, RING);
        assert_eq!(scene.actors[0].pieces[5].range, 19..22);
        assert_eq!(scene.parts[4].layer, Some(Layer::Skin));
        assert_eq!(scene.parts[5].layer, Some(Layer::Eyes));
        assert_eq!(scene.parts[6].kind, Kind::Head);
        assert_eq!(scene.parts[7].kind, Kind::Skinned);
        assert_eq!(scene.parts[7].placement, placement);
        assert_eq!(scene.parts[8].layer, Some(Layer::Linen));
        assert_eq!(scene.hair.as_ref().unwrap().vertex, 28);
        assert_eq!(scene.hair.as_ref().unwrap().specular, 0.046521);
        assert_eq!(scene.vertices[28].uv, Vec4::new(0.25, -0.5, -1., 0.));
        assert_eq!(scene.vertices[39].uv, Vec4::new(0.25, -3.5, -1., 0.));
        assert_eq!(scene.vertices[7].normal.w, 0.036);
        assert_eq!(scene.vertices[7].uv, Vec4::new(0., 0., -1., 0.));
        let mut preceding = 0;
        let mut parts: Vec<_> = scene.parts.iter().collect();
        parts.sort_by_key(|p| p.first);
        for p in parts {
            assert_eq!(p.first, preceding);
            preceding += p.count;
        }
        assert_eq!(3 * preceding as usize, scene.indices.len());
        Ok(())
    }
}
