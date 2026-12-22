//! Turn a signed distance into triangles with one vertex per crossed cell.
use super::patch::Groups;
use glam::{IVec3, Vec3};

/// Fill a list on all worker threads.
pub(super) fn spread<T: Send>(out: &mut [T], first: usize, f: &(impl Fn(usize) -> T + Sync)) {
    if out.len() <= 4096 {
        for (i, v) in out.iter_mut().enumerate() {
            *v = f(first + i);
        }
        return;
    }
    let half = out.len() / 2;
    let (a, b) = out.split_at_mut(half);
    rayon_core::join(|| spread(a, first, f), || spread(b, first + half, f));
}

/// Change every element on all worker threads.
pub(super) fn each<T: Send>(list: &mut [T], first: usize, f: &(impl Fn(usize, &mut T) + Sync)) {
    share(list, first, 2048, f);
}

/// The same with at most `few` elements in one piece of work.
pub(super) fn share<T: Send>(
    list: &mut [T],
    first: usize,
    few: usize,
    f: &(impl Fn(usize, &mut T) + Sync),
) {
    if list.len() <= few {
        for (i, v) in list.iter_mut().enumerate() {
            f(first + i, v);
        }
        return;
    }
    let half = list.len() / 2;
    let (a, b) = list.split_at_mut(half);
    rayon_core::join(
        || share(a, first, few, f),
        || share(b, first + half, few, f),
    );
}

pub(super) struct Surface {
    pub points: Vec<Vec3>,
    pub normals: Vec<Vec3>,
    pub faces: Vec<[u32; 3]>,
}

impl Surface {
    /// Drop every island without a point that passes `held`.
    pub fn keep(&mut self, held: impl Fn(Vec3) -> bool) {
        let mut groups = Groups::new(self.points.len(), self.faces.iter().copied());
        let mut good = vec![false; self.points.len()];
        for (i, &p) in self.points.iter().enumerate() {
            good[groups.of(i as u32) as usize] |= held(p);
        }
        let mut place = vec![u32::MAX; self.points.len()];
        let mut count = 0;
        for i in 0..place.len() {
            if good[groups.of(i as u32) as usize] {
                place[i] = count;
                self.points[count as usize] = self.points[i];
                self.normals[count as usize] = self.normals[i];
                count += 1;
            }
        }
        self.points.truncate(count as usize);
        self.normals.truncate(count as usize);
        self.faces.retain(|f| place[f[0] as usize] != u32::MAX);
        for face in &mut self.faces {
            *face = face.map(|i| place[i as usize]);
        }
    }
}

/// `f` is positive inside. Faces keep to cells whose centre passes `keep`.
pub(super) fn extract(
    low: Vec3,
    pitch: f32,
    size: IVec3,
    f: impl Fn(Vec3) -> f32 + Sync,
    keep: impl Fn(Vec3) -> bool,
) -> Surface {
    let count = size.element_product() as usize;
    let at = |i: usize| {
        let i = i as i32;
        IVec3::new(i % size.x, i / size.x % size.y, i / (size.x * size.y))
    };
    let index = |p: IVec3| (p.x + size.x * (p.y + size.y * p.z)) as usize;
    let mut value = vec![0f32; count];
    spread(&mut value, 0, &|i| f(low + at(i).as_vec3() * pitch));
    let mut result = Surface {
        points: vec![],
        normals: vec![],
        faces: vec![],
    };
    let mut cell = vec![u32::MAX; count];
    let corner = |k: i32| IVec3::new(k & 1, (k >> 1) & 1, k >> 2);
    for (i, own) in cell.iter_mut().enumerate() {
        let p = at(i);
        if (p + 1).cmpge(size).any() {
            continue;
        }
        let v: [f32; 8] = std::array::from_fn(|k| value[index(p + corner(k as i32))]);
        let inside = v.iter().filter(|v| **v > 0.).count();
        if inside == 0 || inside == 8 || !keep(low + (p.as_vec3() + 0.5) * pitch) {
            continue;
        }
        let (mut sum, mut n) = (Vec3::ZERO, 0.);
        for a in 0..8 {
            for axis in [1, 2, 4] {
                let b = a | axis;
                if b == a || (v[a] > 0.) == (v[b] > 0.) {
                    continue;
                }
                let t = v[a] / (v[a] - v[b]);
                sum += corner(a as i32)
                    .as_vec3()
                    .lerp(corner(b as i32).as_vec3(), t);
                n += 1.;
            }
        }
        let local = sum / n;
        let slope = |axis: usize| {
            let mut s = 0.;
            for (k, v) in v.iter().enumerate() {
                let c = corner(k as i32).as_vec3();
                let mut w = if c[axis] > 0. { 1. } else { -1. };
                for other in 0..3 {
                    if other != axis {
                        w *= if c[other] > 0. {
                            local[other]
                        } else {
                            1. - local[other]
                        };
                    }
                }
                s += w * v;
            }
            s
        };
        *own = result.points.len() as u32;
        result.points.push(low + (p.as_vec3() + local) * pitch);
        result
            .normals
            .push(-Vec3::new(slope(0), slope(1), slope(2)).normalize_or(Vec3::Z));
    }
    for i in 0..count {
        let p = at(i);
        for axis in 0..3 {
            let mut next = p;
            next[axis] += 1;
            if next[axis] >= size[axis] || (value[i] > 0.) == (value[index(next)] > 0.) {
                continue;
            }
            let (u, v) = ((axis + 1) % 3, (axis + 2) % 3);
            if p[u] == 0 || p[v] == 0 {
                continue;
            }
            let around = [(1, 1), (0, 1), (0, 0), (1, 0)].map(|(a, b)| {
                let mut c = p;
                c[u] -= a;
                c[v] -= b;
                cell[index(c)]
            });
            if around.contains(&u32::MAX) {
                continue;
            }
            let [a, b, c, d] = around;
            let quad = if value[i] > 0. {
                [[a, b, c], [a, c, d]]
            } else {
                [[a, c, b], [a, d, c]]
            };
            result.faces.extend(quad);
        }
    }
    result
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn a_ball_is_closed_and_faces_outwards() {
        let ball = extract(
            Vec3::splat(-1.2),
            0.1,
            IVec3::splat(25),
            |p| 1. - p.length(),
            |_| true,
        );
        let mut edges = std::collections::HashMap::new();
        let mut volume = 0.;
        for f in &ball.faces {
            let [a, b, c] = f.map(|i| ball.points[i as usize]);
            volume += a.dot(b.cross(c)) / 6.;
            for k in 0..3 {
                *edges.entry((f[k], f[(k + 1) % 3])).or_insert(0) += 1;
            }
        }
        assert!((volume - 4.19).abs() < 0.1, "volume {volume}");
        assert!(
            edges
                .iter()
                .all(|(e, n)| *n == 1 && edges.contains_key(&(e.1, e.0)))
        );
        for (p, n) in ball.points.iter().zip(&ball.normals) {
            assert!((p.length() - 1.).abs() < 0.02 && p.normalize().dot(*n) > 0.98);
        }
    }

    #[test]
    fn an_island_that_holds_on_to_nothing_is_dropped() {
        let two = |p: Vec3| {
            let tall = 0.5 - p.truncate().length();
            let small = 0.4 - p.distance(Vec3::new(1.5, 0., 1.));
            tall.max(small)
        };
        let size = IVec3::new(35, 15, 25);
        let mut both = extract(Vec3::new(-0.7, -0.7, 0.), 0.1, size, two, |_| true);
        let all = both.faces.len();
        both.keep(|p| p.z < 0.2);
        assert!(both.points.iter().all(|p| p.x < 0.6));
        assert!(both.faces.len() > all / 2 && both.faces.len() < all);
        let used = both.faces.iter().flatten().max().unwrap();
        assert_eq!(*used as usize + 1, both.points.len());
        assert_eq!(both.normals.len(), both.points.len());
    }
}
