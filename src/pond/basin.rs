//! Water that a scene brings with it: ponds, a stream, a river. Its bed is the
//! ground of the scene, so there is nothing to dig.
use anyhow::{Result, ensure};
use glam::{IVec2, Vec2};
use serde::Deserialize;

/// The chart of a shore has a point at each of these metres, and says how far
/// away it is up to this.
const PITCH: f32 = 0.25;
const REACH: f32 = 5.;
/// So many points the charts of a place have at the most.
const MOST: usize = 8_000_000;

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Basin {
    /// Its shore, once round.
    pub outline: Vec<[f32; 2]>,
    /// How high it stands: one point for still water, and a line of them for
    /// water that runs. Metres east, north and up.
    pub levels: Vec<[f32; 3]>,
}

/// Where on this stretch the point is nearest, from nought to one, and how far
/// away that is.
fn nearest(p: Vec2, a: Vec2, b: Vec2) -> (f32, f32) {
    let way = b - a;
    let t = ((p - a).dot(way) / way.length_squared().max(1e-9)).clamp(0., 1.);
    (t, p.distance(a + t * way))
}

impl Basin {
    pub fn check(all: &[Self]) -> Result<()> {
        let sound = |it: &Self| {
            let numbers = it
                .outline
                .iter()
                .flatten()
                .chain(it.levels.iter().flatten());
            it.outline.len() > 2 && !it.levels.is_empty() && numbers.copied().all(f32::is_finite)
        };
        ensure!(all.iter().all(sound), "invalid site waters");
        let points: f32 = all
            .iter()
            .map(|it| it.size().as_vec2().element_product())
            .sum();
        ensure!(points <= MOST as f32, "excessive site waters");
        Ok(())
    }

    fn corners(&self) -> impl Iterator<Item = Vec2> + Clone {
        self.outline.iter().copied().map(Vec2::from)
    }

    /// The box round it, with as much round that as the chart knows.
    fn sides(&self) -> [Vec2; 2] {
        let none = [Vec2::INFINITY, Vec2::NEG_INFINITY];
        let [lo, hi] = self
            .corners()
            .fold(none, |[lo, hi], q| [lo.min(q), hi.max(q)]);
        [lo - REACH, hi + REACH]
    }

    fn size(&self) -> IVec2 {
        let [lo, hi] = self.sides();
        ((hi - lo) / PITCH).ceil().as_ivec2() + 1
    }
}

/// A basin of which one knows everywhere at once how far it is to the shore.
#[derive(Clone, Debug)]
pub struct Chart {
    levels: Vec<[f32; 3]>,
    lo: Vec2,
    cols: usize,
    shore: Vec<f32>,
}

impl From<Basin> for Chart {
    fn from(it: Basin) -> Self {
        let ([lo, _], size) = (it.sides(), it.size());
        let [cols, rows] = [size.x as usize, size.y as usize];
        let at = |x: usize, y: usize| lo + PITCH * Vec2::new(x as f32, y as f32);
        let mut shore = vec![REACH; cols * rows];
        let mut turns = vec![vec![]; rows];
        for (a, b) in it.corners().zip(it.corners().cycle().skip(1)) {
            let low = ((a.min(b) - REACH - lo) / PITCH).max(Vec2::ZERO).as_uvec2();
            let high = ((a.max(b) + REACH - lo) / PITCH).ceil().as_uvec2();
            for y in low.y as usize..=(high.y as usize).min(rows - 1) {
                let p = at(0, y);
                if (a.y > p.y) != (b.y > p.y) {
                    turns[y].push(a.x + (p.y - a.y) / (b.y - a.y) * (b.x - a.x));
                }
                for x in low.x as usize..=(high.x as usize).min(cols - 1) {
                    let near = &mut shore[y * cols + x];
                    *near = near.min(nearest(at(x, y), a, b).1);
                }
            }
        }
        for (y, turns) in turns.iter().enumerate() {
            for x in 0..cols {
                let before = turns.iter().filter(|it| **it < at(x, y).x).count();
                if before % 2 == 0 {
                    shore[y * cols + x] *= -1.;
                }
            }
        }
        Self {
            levels: it.levels,
            lo,
            cols,
            shore,
        }
    }
}

impl Chart {
    /// Metres from the shore to this point in the water, and less than nothing
    /// outside of it. It says nothing about points that are far away.
    pub fn shore(&self, p: Vec2) -> Option<f32> {
        let at = (p - self.lo) / PITCH;
        let (cell, t) = (at.floor(), at - at.floor());
        let rows = self.shore.len() / self.cols;
        let last = IVec2::new(self.cols as i32 - 2, rows as i32 - 2);
        let cell = cell.as_ivec2();
        if cell.cmplt(IVec2::ZERO).any() || cell.cmpgt(last).any() {
            return None;
        }
        let i = cell.y as usize * self.cols + cell.x as usize;
        let row = |i: usize| self.shore[i] + (self.shore[i + 1] - self.shore[i]) * t.x;
        let (south, north) = (row(i), row(i + self.cols));
        Some(south + (north - south) * t.y)
    }

    /// How high it stands there.
    pub fn level(&self, p: Vec2) -> f32 {
        let at = |i: usize| Vec2::new(self.levels[i][0], self.levels[i][1]);
        let parts = (1..self.levels.len()).map(|i| (nearest(p, at(i - 1), at(i)), i));
        let near = parts.min_by(|a, b| a.0.1.total_cmp(&b.0.1));
        near.map_or(self.levels[0][2], |((t, _), i)| {
            let [from, to] = [self.levels[i - 1][2], self.levels[i][2]];
            from + (to - from) * t
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn river() -> Basin {
        Basin {
            outline: vec![[0., -5.], [100., -5.], [100., 5.], [0., 5.]],
            levels: vec![[0., 0., 3.], [50., 0., 2.], [60., 0., 1.], [100., 0., 1.]],
        }
    }

    #[test]
    fn it_knows_its_shore_and_how_high_it_stands() {
        let it = Chart::from(river());
        for (x, y, far) in [
            (50., 0., 5.),
            (50., 7., -2.),
            (-3., 4., -3.),
            (99., 0.3, 1.),
        ] {
            let shore = it.shore(Vec2::new(x, y)).unwrap();
            assert!((shore - far).abs() < 0.02, "{x} {y}: {shore}");
        }
        assert_eq!(it.shore(Vec2::new(110., 0.)), None);
        assert!((it.level(Vec2::new(25., 4.)) - 2.5).abs() < 1e-5);
        assert!((it.level(Vec2::new(55., -4.)) - 1.5).abs() < 1e-5);
        assert_eq!(it.level(Vec2::new(200., 0.)), 1.);
    }

    #[test]
    fn a_shore_that_is_no_shore_is_refused() {
        assert!(Basin::check(&[river(), river()]).is_ok());
        for spoils in [
            |it: &mut Basin| it.outline.truncate(2),
            |it: &mut Basin| it.levels.clear(),
            |it: &mut Basin| it.outline[1] = [f32::NAN, 0.],
            |it: &mut Basin| it.outline[1] = [9e5, 9e5],
        ] {
            let mut it = river();
            spoils(&mut it);
            assert!(Basin::check(&[it]).is_err());
        }
    }
}
