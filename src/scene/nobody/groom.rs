//! Keep complete fibres rooted on the retained part of the head. A beard
//! tip can hang below the neck seam, and a clipped fibre can point up.
use crate::scene::{
    Scene,
    hair::{RING, TUBE},
};
use anyhow::{Result, ensure};

/// The C++ emitter writes one root ring followed by one more ring per
/// segment. Keep the rigid strands first, then those that follow the neck.
/// Return the absolute index offset where the second group begins.
pub(super) fn crop(
    scene: &mut Scene,
    vertex: usize,
    index: usize,
    cut: f32,
    throat: f32,
) -> Result<usize> {
    let (points, ids) = (&mut scene.vertices, &mut scene.indices);
    ensure!(
        cut.is_finite()
            && throat.is_finite()
            && vertex <= points.len()
            && points.len() <= u32::MAX as usize
            && index <= ids.len()
            && (ids.len() - index).is_multiple_of(TUBE.len()),
        "invalid Nobody fibre range"
    );
    let mut next = vertex;
    let (mut dst, mut face) = (vertex, index);
    // Only the low fibres need scratch storage. One ring offset records
    // the entire 18-index strip between a pair of consecutive rings.
    let mut low = Vec::new();
    let mut offsets = Vec::new();
    let mut root = f32::NEG_INFINITY;
    let mut removed = 0;
    let mut following = 0;
    for i in (index..ids.len()).step_by(TUBE.len()) {
        let start = ids[i] as usize;
        let end = start + 2 * RING;
        ensure!(
            end <= points.len()
                && (start == next || (i != index && start + RING == next))
                && ids[i..i + TUBE.len()]
                    .iter()
                    .zip(TUBE)
                    .all(|(&v, k)| v == start as u32 + k),
            "broken Nobody fibre"
        );
        if start == next {
            // The attachment is the centre of the root, not a corner of
            // its triangular section. Test it once for the entire strand.
            root = points[start..start + RING]
                .iter()
                .map(|p| p.position.z)
                .sum::<f32>()
                / RING as f32;
            removed += usize::from(root < cut);
            following += usize::from(root >= cut && root < throat);
        }
        if root >= cut && root < throat {
            offsets.push((low.len() - (next - start)) as u32);
            low.extend_from_slice(&points[next..end]);
        } else if root >= cut {
            if dst != next {
                points.copy_within(next..end, dst);
                let base = (start - (next - dst)) as u32;
                for (v, k) in ids[face..face + TUBE.len()].iter_mut().zip(TUBE) {
                    *v = base + k;
                }
            }
            dst += end - next;
            face += TUBE.len();
        }
        next = end;
    }
    ensure!(next == points.len(), "unused Nobody fibre vertices");
    points.truncate(dst);
    ids.truncate(face);
    points.append(&mut low);
    for offset in offsets {
        ids.extend(TUBE.map(|k| dst as u32 + offset + k));
    }
    eprintln!("Nobody: removed {removed} fibres below the seam, {following} follow the neck");
    Ok(face)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::scene::Vertex;
    use bytemuck::Zeroable;
    use glam::Vec4;

    fn strand(scene: &mut Scene, heights: &[f32]) {
        for (i, &height) in heights.iter().enumerate() {
            let first = scene.vertices.len() as u32;
            if i > 0 {
                scene.indices.extend(TUBE.map(|k| first - RING as u32 + k));
            }
            for dz in [-0.002, 0.001, 0.001] {
                let mut v = Vertex::zeroed();
                v.position = Vec4::new(0., 0., height + dz, 0.4);
                scene.vertices.push(v);
            }
        }
    }

    #[test]
    fn keeps_whole_beard_tips_and_rebases_after_removed_roots() {
        let mut scene = Scene::empty();
        scene.vertices.resize(4, Vertex::zeroed());
        scene.indices.extend([2, 1, 3]);
        strand(&mut scene, &[1.025, 1.4]);
        strand(&mut scene, &[1.1, 0.8]);
        strand(&mut scene, &[0.8, 1.1, 1.2]);
        strand(&mut scene, &[1.001, 0.9, 0.7]);
        strand(&mut scene, &[1.2, 0.8, 0.6]);
        strand(&mut scene, &[0.2, 0.1]);
        let mut expected = Scene::empty();
        expected.vertices.resize(4, Vertex::zeroed());
        expected.indices.extend([2, 1, 3]);
        strand(&mut expected, &[1.1, 0.8]);
        strand(&mut expected, &[1.2, 0.8, 0.6]);
        let split = expected.indices.len();
        strand(&mut expected, &[1.025, 1.4]);
        strand(&mut expected, &[1.001, 0.9, 0.7]);
        assert_eq!(crop(&mut scene, 4, 3, 1., 1.05).unwrap(), split);
        assert_eq!(scene.indices, expected.indices);
        assert_eq!(
            bytemuck::cast_slice::<_, u8>(&scene.vertices),
            bytemuck::cast_slice::<_, u8>(&expected.vertices)
        );
        assert_eq!(
            crop(&mut scene, 4, 3, 1., 1.).unwrap(),
            expected.indices.len()
        );
        assert_eq!(crop(&mut scene, 4, 3, 1., 1.5).unwrap(), 3);
        assert_eq!(scene.indices, expected.indices);
        assert_eq!(crop(&mut scene, 4, 3, 2., 2.).unwrap(), 3);
        assert_eq!(scene.vertices.len(), 4);
        assert_eq!(scene.indices, [2, 1, 3]);
    }

    #[test]
    fn rejects_broken_tubes_even_if_the_root_is_below_the_cut() {
        let mut scene = Scene::empty();
        strand(&mut scene, &[0.5, 0.7]);
        scene.indices[3] += 1;
        assert!(crop(&mut scene, 0, 0, 1., 1.05).is_err());
    }
}
