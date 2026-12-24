//! What lies deep under other clothes is a part of its own. It shows only
//! without them, or once a blade has cut one of them open. Until then nobody
//! misses it, and in no pose can it come through what covers it.
use crate::{
    motion::{Kind, Part},
    nvidia::layers::Layer,
    people::{Actor, Wear, under},
    scene::Scene,
};

/// The faces to the front that `stay`, each of the two in the order in which
/// they were. Returns the numbers of the others.
pub(crate) fn sort(faces: &mut [[u32; 3]], stays: impl Fn(&[u32; 3]) -> bool) -> Vec<u32> {
    let mut aside = vec![];
    let mut to = 0;
    for i in 0..faces.len() {
        let face = faces[i];
        if stays(&face) {
            faces[to] = face;
            to += 1;
        } else {
            aside.push((i as u32, face));
        }
    }
    let (numbers, back): (_, Vec<_>) = aside.into_iter().unzip();
    faces[to..].copy_from_slice(&back);
    numbers
}

/// The same for whoever has read them from the file again and knows which.
pub(crate) fn sort_like(faces: &mut Vec<[u32; 3]>, deep: &[u32]) {
    let back: Vec<_> = deep.iter().map(|&i| faces[i as usize]).collect();
    let (mut i, mut next) = (0, deep.iter().peekable());
    faces.retain(|_| {
        let stays = next.next_if(|&&k| k == i).is_none();
        i += 1;
        stays
    });
    faces.extend(back);
}

/// `own` are the parts of his pieces, in the same order.
pub(super) fn split(scene: &mut Scene, man: &mut Actor, own: &[usize]) {
    let points = |k: usize| -> Vec<under::Place> {
        let range = &man.pieces[k].range;
        let own = scene.vertices[range.start as usize..range.end as usize].iter();
        own.map(|v| [v.position.truncate(), v.normal.truncate()])
            .collect()
    };
    let deep = |k: usize| {
        let piece = &man.pieces[k];
        let upper = (0..own.len()).filter(|i| man.pieces[*i].wear.item & piece.beneath != 0);
        let upper: Vec<_> = upper.collect();
        // One sees through between the rings of mail.
        let rings = |&i: &usize| scene.parts[own[i]].layer == Some(Layer::Metal);
        if upper.is_empty() || upper.iter().any(rings) {
            return None;
        }
        let upper: Vec<_> = upper.into_iter().map(points).collect();
        let (places, cloth) = (points(k), piece.cloth.is_some());
        let mut deep = under::deep(&places, &upper, cloth, &man.walk);
        if scene.parts[own[k]].layer != Some(Layer::Skin) {
            let below = under::skirted(&places, &upper, &man.walk);
            deep.iter_mut()
                .zip(below)
                .for_each(|(it, so)| *it = so.unwrap_or(*it));
        }
        Some(deep)
    };
    let deep: Vec<_> = (0..own.len()).map(deep).collect();
    // From the last one, so that the parts before it keep their numbers.
    for (k, &at) in own.iter().enumerate().rev() {
        let Some(deep) = &deep[k] else { continue };
        let piece = &mut man.pieces[k];
        let part = &scene.parts[at];
        let (first, count) = (part.first as usize, part.count as usize);
        let faces = &mut scene.indices.as_chunks_mut::<3>().0[first..first + count];
        let hidden = |id: u32| deep[(id - piece.range.start) as usize];
        let all = |face: &[u32; 3]| face.iter().all(|&id| hidden(id));
        if faces.iter().all(all) {
            continue;
        }
        let numbers = sort(faces, |face| !all(face));
        if numbers.is_empty() {
            continue;
        }
        let stays = count - numbers.len();
        let mut below = Part::new(&part.name, first + stays, numbers.len(), Kind::Skinned);
        below.actor = part.actor;
        below.layer = part.layer;
        below.placement = part.placement;
        below.wear = Wear {
            under: part.wear.under | piece.beneath,
            ..part.wear
        };
        piece.deep = numbers.into();
        scene.parts[at].count = stays as u32;
        scene.parts.insert(at + 1, below);
    }
}

#[test]
fn deep_faces_go_to_the_back_and_a_second_reader_finds_them_there() {
    let faces: Vec<[u32; 3]> = (0..9).map(|i| [i, i + 1, i + 2]).collect();
    let mut sorted = faces.clone();
    let deep = sort(&mut sorted, |f| ![1, 4, 5, 8].contains(&f[0]));
    assert_eq!(deep, [1, 4, 5, 8]);
    assert_eq!(
        sorted.iter().map(|f| f[0]).collect::<Vec<_>>(),
        [0, 2, 3, 6, 7, 1, 4, 5, 8]
    );
    let mut again = faces.clone();
    sort_like(&mut again, &deep);
    assert_eq!(again, sorted);
    sort_like(&mut again, &[]);
    assert_eq!(again, sorted);
}
