//! The bake marks only the cells that a surface crosses. Fill every closed
//! surface at load, so that an edge meets tissue all the way through.
use super::{BONE, COUNT, FLESH, MUSCLE, ORGANS, SIZE, SKIN, STEP, VESSELS};
use std::collections::HashSet;

const ROW: usize = SIZE[0];
const SLICE: usize = SIZE[0] * SIZE[1];
/// No marrow space comes near this. Only the skull closes round more.
const CRANIUM: f32 = 6.0e-4;
/// Cells of soft tissue kept over the deep layers. The permanent cover
/// hangs clear of the hips, and the gap below it holds only air.
const PADDING: usize = 4;

fn neighbours(i: usize) -> [usize; 6] {
    [i - 1, i + 1, i - ROW, i + ROW, i - SLICE, i + SLICE]
}

fn border(i: usize) -> bool {
    let (x, y, z) = (i % ROW, i % SLICE / ROW, i / SLICE);
    x == 0 || y == 0 || z == 0 || x == ROW - 1 || y == SIZE[1] - 1 || z == SIZE[2] - 1
}

/// Reach every cell from `stack` that is still unseen. Returns how many.
fn flood(seen: &mut [bool], stack: &mut Vec<usize>, mut found: impl FnMut(usize)) {
    while let Some(i) = stack.pop() {
        found(i);
        for n in neighbours(i) {
            if !seen[n] {
                seen[n] = true;
                stack.push(n);
            }
        }
    }
}

/// Returns the cells of the brain, which only the skull encloses.
pub(super) fn fill(cells: &mut [u8]) -> HashSet<usize> {
    assert_eq!(cells.len(), COUNT);
    let mut brain = HashSet::new();
    // The edge of the field is always open air and ends every search.
    let mut outside: Vec<bool> = cells.iter().map(|c| c & SKIN != 0).collect();
    let mut stack = Vec::new();
    for (i, seen) in outside.iter_mut().enumerate() {
        if border(i) {
            *seen = true;
        }
    }
    let start = SLICE + ROW + 1;
    outside[start] = true;
    stack.push(start);
    let mut air = vec![false; COUNT];
    flood(&mut outside, &mut stack, |i| air[i] = true);
    let inside: Vec<usize> = (0..COUNT).filter(|&i| !air[i] && !border(i)).collect();

    for layer in [BONE, ORGANS, MUSCLE, VESSELS] {
        // Everything the outside air can still reach without this surface.
        let mut seen = vec![true; COUNT];
        for &i in &inside {
            seen[i] = cells[i] & layer != 0;
        }
        for &i in &inside {
            if !seen[i] && neighbours(i).into_iter().any(|n| air[n]) {
                seen[i] = true;
                stack.push(i);
            }
        }
        flood(&mut seen, &mut stack, |_| {});
        for &i in &inside {
            if seen[i] {
                continue;
            }
            let mut cavity = Vec::new();
            seen[i] = true;
            stack.push(i);
            flood(&mut seen, &mut stack, |k| cavity.push(k));
            if layer == BONE && cavity.len() as f32 * STEP.powi(3) > CRANIUM {
                cavity.iter().for_each(|&k| cells[k] |= ORGANS);
                brain.extend(cavity);
            } else {
                cavity.iter().for_each(|&k| cells[k] |= layer);
            }
        }
    }
    let deep = |c: u8| c & (BONE | ORGANS | MUSCLE | VESSELS) != 0;
    let mut front: Vec<usize> = inside.iter().copied().filter(|&i| deep(cells[i])).collect();
    for _ in 0..PADDING {
        let mut next = Vec::new();
        for i in front {
            for n in neighbours(i) {
                if cells[n] & !super::CLOTH == 0 && !air[n] && !border(n) {
                    cells[n] |= FLESH;
                    next.push(n);
                }
            }
        }
        front = next;
    }
    brain
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_skull_holds_a_brain() {
        let mut cells = vec![0; COUNT];
        let place = |i: usize| [i % ROW, i % SLICE / ROW, i / SLICE].map(|v| v as f32);
        let far = |i: usize, c: [f32; 3]| {
            let p = place(i);
            (0..3).map(|k| (p[k] - c[k]).powi(2)).sum::<f32>().sqrt()
        };
        let (head, thigh) = ([64., 40., 200.], [64., 40., 60.]);
        for (i, cell) in cells.iter_mut().enumerate() {
            for (centre, skin, bone) in [(head, 20., 12.), (thigh, 20., 4.)] {
                let d = far(i, centre);
                if (skin - 1.2..skin).contains(&d) {
                    *cell |= SKIN;
                }
                if (bone - 1.2..bone).contains(&d) {
                    *cell |= BONE;
                }
            }
            // A gland in the cheek.
            if far(i, [80., 40., 200.]) < 1.5 {
                *cell |= ORGANS;
            }
        }
        let brain = fill(&mut cells);
        assert!(brain.len() > 4000, "{}", brain.len());
        assert!(brain.iter().all(|&i| far(i, head) < 12.));
        let at = |c: [usize; 3]| cells[(c[2] * SIZE[1] + c[1]) * ROW + c[0]];
        assert_eq!(at([64, 40, 200]), ORGANS);
        assert_eq!(at([80, 40, 200]), ORGANS);
        // Marrow is bone all the way through.
        assert_eq!(at([64, 40, 60]), BONE);
        assert_eq!(at([64, 40, 190]) & ORGANS, ORGANS);
    }
}
