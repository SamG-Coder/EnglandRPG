//! The pieces of a garment as rectangular grids, each with a margin of one
//! row and at least one column. Sewn edges continue across the margin.
use super::super::asset::Hang;
use super::lanes::{Field, WIDE};
use glam::Vec3;

/// Most columns in one piece.
pub(super) const SPAN: usize = 64;

/// One row of a piece.
#[derive(Clone, Copy)]
pub(super) struct Row {
    pub first: u32,
    pub lanes: u32,
    /// Slots between this row and the next. Zero for the last row.
    pub up: u32,
}

pub(super) struct Grid {
    pub size: usize,
    /// Place of each node of the file.
    pub slot: Vec<u32>,
    pub rows: Vec<Row>,
    /// First slot of every eight nodes, and the slots between their rows.
    pub lanes: Vec<[u32; 2]>,
    /// The same for rows with another above, the even ones first.
    pub pairs: [Vec<[u32; 2]>; 2],
    /// First slots of eight nodes and of those two and four rows on.
    pub spans: [Vec<[u32; 2]>; 2],
    /// Slots of each sewn group and where the groups end.
    seams: Vec<u32>,
    ends: Vec<u32>,
    /// Margin slots and the nodes that lie there across a seam.
    pub ghosts: Vec<[u32; 2]>,
    /// Margin slots beyond an open edge, with the last two nodes before it.
    pub rims: Vec<[u32; 3]>,
    /// Neighbours of every slot: left, right, down, up. Itself at an edge.
    pub next: Vec<[u32; 4]>,
}

impl Grid {
    pub fn new(hang: &Hang) -> Self {
        let mut grid = Self {
            size: 0,
            slot: vec![],
            rows: vec![],
            lanes: vec![],
            pairs: [vec![], vec![]],
            spans: Default::default(),
            seams: vec![],
            ends: vec![],
            ghosts: vec![],
            rims: vec![],
            next: vec![],
        };
        let mut strides = vec![];
        for &shape in &hang.pieces {
            let [h, w] = shape.map(usize::from);
            let stride = w.next_multiple_of(WIDE) + WIDE;
            let first = grid.size + stride + WIDE;
            for r in 0..h {
                let row = first + r * stride;
                let last = r + 1 == h;
                grid.rows.push(Row {
                    first: row as u32,
                    lanes: w.div_ceil(WIDE) as u32,
                    up: if last { 0 } else { stride as u32 },
                });
                for c in (0..w).step_by(WIDE) {
                    let lane = [(row + c) as u32, stride as u32];
                    grid.lanes.push(lane);
                    if !last {
                        grid.pairs[r % 2].push(lane);
                    }
                }
                grid.slot.extend((0..w).map(|c| (row + c) as u32));
                strides.extend((0..w).map(|_| stride));
            }
            for (level, spans) in grid.spans.iter_mut().enumerate() {
                let step = 2 << level;
                for turn in 0..2 {
                    for r in (0..h.saturating_sub(step)).filter(|r| r / step % 2 == turn) {
                        for c in (0..w).step_by(WIDE) {
                            let i = first + r * stride + c;
                            spans.push([i as u32, (i + step * stride) as u32]);
                        }
                    }
                }
            }
            grid.size = first + (h + 1) * stride + WIDE;
        }
        for (i, seam) in hang.seams.iter().enumerate() {
            if i > 0 && hang.seams[i - 1][1] != seam[1] {
                grid.ends.push(i as u32);
            }
            grid.seams.push(grid.slot[seam[0] as usize]);
        }
        grid.ends.push(grid.seams.len() as u32);
        grid.next = (0..grid.size as u32).map(|i| [i; 4]).collect();
        for (node, thread) in hang.threads.iter().enumerate() {
            let at = grid.slot[node];
            let stride = strides[node] as u32;
            let beside = [at - 1, at + 1, at - stride, at + stride];
            let opposite = [at + 1, at - 1, at + stride, at - stride];
            for side in 0..4 {
                let there = grid.slot[thread.next[side] as usize];
                grid.next[at as usize][side] = there;
                if there == at {
                    grid.rims.push([beside[side], at, opposite[side]]);
                } else if there != beside[side] {
                    grid.ghosts.push([beside[side], there]);
                }
            }
        }
        grid
    }

    /// Bring sewn nodes together. Each piece moves its own copy of a node from
    /// the common place. The furthest moves count most, so the pull of one
    /// piece is not diluted by all the others that meet in the armpit.
    #[inline(always)]
    pub fn weld(&self, x: &mut Field, base: &mut [Vec3]) {
        for (group, base) in self.groups().zip(base) {
            let mut sum = Vec3::ZERO;
            let mut all = 1e-9;
            for &i in group {
                let moved = x.get(i as usize) - *base;
                let size = moved.length();
                sum += moved * size;
                all += size;
            }
            *base += sum / all;
            for &i in group {
                x.set(i as usize, *base);
            }
        }
    }

    /// The common place of every sewn group.
    #[inline(always)]
    pub fn gather(&self, x: &Field, base: &mut Vec<Vec3>) {
        base.clear();
        base.extend(self.groups().map(|g| x.get(g[0] as usize)));
    }

    pub fn groups(&self) -> impl Iterator<Item = &[u32]> {
        let mut first = 0;
        self.ends.iter().map(move |&end| {
            let group = &self.seams[first..end as usize];
            first = end as usize;
            group
        })
    }

    /// Fill the margins from the pieces across each seam.
    #[inline(always)]
    pub fn join(&self, x: &mut Field) {
        for &[to, from] in &self.ghosts {
            x.set(to as usize, x.get(from as usize));
        }
    }

    /// Continue the cloth in a straight line past its open edges.
    #[inline(always)]
    pub fn extend(&self, x: &mut Field) {
        for &[to, a, b] in &self.rims {
            x.set(to as usize, 2. * x.get(a as usize) - x.get(b as usize));
        }
    }
}
