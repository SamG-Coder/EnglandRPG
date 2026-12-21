//! The bake marks only the cells that a surface crosses. Fill every closed
//! surface at load, so that an edge meets tissue all the way through.
use super::{BONE, COUNT, FLESH, MUSCLE, ORGANS, SIZE, SKIN, STEP, VESSELS};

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

pub(super) fn fill(cells: &mut [u8]) {
    assert_eq!(cells.len(), COUNT);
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
            let brain = layer == BONE && cavity.len() as f32 * STEP.powi(3) > CRANIUM;
            for k in cavity {
                cells[k] |= if brain { ORGANS } else { layer };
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
}
