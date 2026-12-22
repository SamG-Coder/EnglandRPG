//! Fill a flat outline with even triangles. Boundary points stay where they
//! are and keep their edges, because nothing else comes that close to them.
use glam::{DVec2, Vec2};

#[derive(Clone, Copy)]
struct Tri {
    v: [u32; 3],
    /// The face across the edge opposite each corner.
    n: [u32; 3],
}

const NONE: u32 = u32::MAX;

fn turn(a: DVec2, b: DVec2, c: DVec2) -> f64 {
    (b - a).perp_dot(c - a)
}

fn inside_circle(a: DVec2, b: DVec2, c: DVec2, p: DVec2) -> bool {
    let (a, b, c) = (a - p, b - p, c - p);
    let far = [a, b, c].map(|v| v.length_squared());
    let det = far[0] * b.perp_dot(c) - far[1] * a.perp_dot(c) + far[2] * a.perp_dot(b);
    det > 1e-12 * far.iter().sum::<f64>().powi(2)
}

struct Mesh {
    points: Vec<DVec2>,
    faces: Vec<Tri>,
}

impl Mesh {
    fn at(&self, i: u32) -> DVec2 {
        self.points[i as usize]
    }

    fn find(&self, p: DVec2, mut face: u32) -> u32 {
        for _ in 0..self.faces.len() + 8 {
            let t = self.faces[face as usize];
            let away = (0..3).find(|&k| {
                let (a, b) = (t.v[(k + 1) % 3], t.v[(k + 2) % 3]);
                turn(self.at(a), self.at(b), p) < -1e-12 && t.n[k] != NONE
            });
            match away {
                Some(k) => face = t.n[k],
                None => return face,
            }
        }
        face
    }

    fn relink(&mut self, face: u32, from: u32, to: u32) {
        if face != NONE {
            for n in &mut self.faces[face as usize].n {
                if *n == from {
                    *n = to;
                }
            }
        }
    }

    fn insert(&mut self, id: u32, start: u32) -> u32 {
        let p = self.at(id);
        let f = self.find(p, start);
        let t = self.faces[f as usize];
        let (g, h) = (self.faces.len() as u32, self.faces.len() as u32 + 1);
        let [a, b, c] = t.v;
        self.faces[f as usize] = Tri {
            v: [id, b, c],
            n: [t.n[0], g, h],
        };
        self.faces.push(Tri {
            v: [a, id, c],
            n: [f, t.n[1], h],
        });
        self.faces.push(Tri {
            v: [a, b, id],
            n: [f, g, t.n[2]],
        });
        self.relink(t.n[1], f, g);
        self.relink(t.n[2], f, h);
        // Restore the empty circles around the new point.
        let mut stack = vec![f, g, h];
        while let Some(f) = stack.pop() {
            let t = self.faces[f as usize];
            let Some(k) = t.v.iter().position(|&v| v == id) else {
                continue;
            };
            let other = t.n[k];
            if other == NONE {
                continue;
            }
            let o = self.faces[other as usize];
            let j = o.n.iter().position(|&n| n == f).unwrap();
            let far = o.v[j];
            let (b, c) = (t.v[(k + 1) % 3], t.v[(k + 2) % 3]);
            // Where points fall together, a turned edge could fold a face over.
            let q = self.at(far);
            let flat = turn(p, self.at(b), q).min(turn(p, q, self.at(c))) < 1e-13;
            if flat || !inside_circle(p, self.at(b), self.at(c), q) {
                continue;
            }
            // Turn the shared edge.
            let (tb, tc) = (t.n[(k + 1) % 3], t.n[(k + 2) % 3]);
            let ob = o.n[o.v.iter().position(|&v| v == b).unwrap()];
            let oc = o.n[o.v.iter().position(|&v| v == c).unwrap()];
            self.faces[f as usize] = Tri {
                v: [id, b, far],
                n: [oc, other, tc],
            };
            self.faces[other as usize] = Tri {
                v: [id, far, c],
                n: [ob, tb, f],
            };
            self.relink(oc, other, f);
            self.relink(tb, f, other);
            stack.push(f);
            stack.push(other);
        }
        f
    }
}

/// Join single edges to closed outlines. Ends meet when they agree to a
/// micrometre. An outline that does not close is left out.
pub(super) fn join(edges: &[[glam::Vec3; 2]]) -> Vec<Vec<glam::Vec3>> {
    let key = |p: glam::Vec3| (p * 1e6).round().as_ivec3().to_array();
    let mut from: std::collections::HashMap<_, Vec<usize>> = Default::default();
    for (i, e) in edges.iter().enumerate() {
        from.entry(key(e[0])).or_default().push(i);
    }
    let mut used = vec![false; edges.len()];
    let mut loops = vec![];
    for start in 0..edges.len() {
        let mut ring = vec![];
        let mut next = Some(start).filter(|&i| !used[i]);
        while let Some(i) = next {
            used[i] = true;
            ring.push(edges[i][0]);
            if key(edges[i][1]) == key(edges[start][0]) {
                loops.push(std::mem::take(&mut ring));
                break;
            }
            next = from
                .get(&key(edges[i][1]))
                .and_then(|list| list.iter().copied().find(|&i| !used[i]));
        }
    }
    loops.retain(|r| r.len() > 2);
    loops
}

/// Closed outlines with a quick inside test.
pub(super) struct Outline {
    pub loops: Vec<Vec<Vec2>>,
    pub low: Vec2,
    pub high: Vec2,
    rows: Vec<Vec<[Vec2; 2]>>,
    row: f32,
}

impl Outline {
    pub fn new(loops: Vec<Vec<Vec2>>) -> Self {
        let all = || loops.iter().flatten().copied();
        let low = all().fold(Vec2::INFINITY, Vec2::min);
        let high = all().fold(Vec2::NEG_INFINITY, Vec2::max);
        let row = ((high.y - low.y) / 128.).max(1e-4);
        let mut rows = vec![vec![]; 129];
        for ring in &loops {
            for (i, &a) in ring.iter().enumerate() {
                let b = ring[(i + 1) % ring.len()];
                let (from, to) = (a.y.min(b.y), a.y.max(b.y));
                let first = ((from - low.y) / row) as usize;
                let last = ((to - low.y) / row) as usize;
                for list in &mut rows[first..=last.min(128)] {
                    list.push([a, b]);
                }
            }
        }
        Self {
            loops,
            low,
            high,
            rows,
            row,
        }
    }

    pub fn contains(&self, p: Vec2) -> bool {
        let k = (p.y - self.low.y) / self.row;
        if !(0.0..129.).contains(&k) {
            return false;
        }
        let mut inside = false;
        for [a, b] in &self.rows[k as usize] {
            if (a.y > p.y) != (b.y > p.y) && p.x < a.x + (b.x - a.x) * (p.y - a.y) / (b.y - a.y) {
                inside = !inside;
            }
        }
        inside
    }

    /// Distance to the outline, no further than `limit`.
    pub fn margin(&self, p: Vec2, limit: f32) -> f32 {
        let row = |y: f32| ((y - self.low.y) / self.row).clamp(0., 128.) as usize;
        let mut best = limit * limit;
        for list in &self.rows[row(p.y - limit)..=row(p.y + limit)] {
            for [a, b] in list {
                let e = *b - *a;
                let t = ((p - *a).dot(e) / e.length_squared().max(1e-20)).clamp(0., 1.);
                best = best.min(p.distance_squared(*a + e * t));
            }
        }
        best.sqrt()
    }

    pub fn area(&self) -> f32 {
        let ring = |r: &Vec<Vec2>| {
            let mut sum = 0.;
            for (i, a) in r.iter().enumerate() {
                sum += a.perp_dot(r[(i + 1) % r.len()]);
            }
            0.5 * sum
        };
        self.loops.iter().map(ring).sum::<f32>().abs()
    }

    /// Outline points first, in order, then points `pitch` apart inside.
    pub fn fill(&self, pitch: f32) -> (Vec<Vec2>, Vec<[u32; 3]>) {
        let mut points: Vec<Vec2> = self.loops.iter().flatten().copied().collect();
        let size = self.high - self.low;
        let rows = (size.y / (pitch * 0.866)) as i32 + 1;
        for j in 0..=rows {
            // Go back and forth, so the next point always lies close by.
            let n = (size.x / pitch) as i32 + 1;
            for i in 0..=n {
                let i = if j % 2 == 0 { i } else { n - i };
                let cell = glam::IVec3::new(i, j, 7);
                let loose = Vec2::new(super::look::random(cell, 1), super::look::random(cell, 2));
                let at = Vec2::new(i as f32 + 0.5 * (j % 2) as f32, j as f32 * 0.866)
                    + 0.30 * (loose - 0.5);
                let p = self.low + at * pitch;
                if self.contains(p) && self.margin(p, 0.62 * pitch) >= 0.61 * pitch {
                    points.push(p);
                }
            }
        }
        let scale = f64::from(1. / size.max_element().max(1e-6));
        let middle = (self.low + size * 0.5).as_dvec2();
        let count = points.len() as u32;
        let mut mesh = Mesh {
            points: points
                .iter()
                .map(|p| (p.as_dvec2() - middle) * scale)
                .collect(),
            faces: vec![Tri {
                v: [count, count + 1, count + 2],
                n: [NONE; 3],
            }],
        };
        mesh.points.extend([
            DVec2::new(-40., -30.),
            DVec2::new(40., -30.),
            DVec2::new(0., 50.),
        ]);
        // An outline that runs through one place twice takes its first point.
        let mut places = std::collections::HashSet::new();
        let mut last = 0;
        for id in 0..count {
            if places.insert(points[id as usize].to_array().map(f32::to_bits)) {
                last = mesh.insert(id, last);
            }
        }
        let faces = mesh
            .faces
            .iter()
            .filter(|t| {
                t.v.iter().all(|&v| v < count) && {
                    let [a, b, c] = t.v.map(|v| points[v as usize]);
                    self.contains((a + b + c) / 3.)
                }
            })
            .map(|t| t.v)
            .collect();
        (points, faces)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A fold of skin can leave a spur: the outline steps to a point and
    /// straight back, so that it runs through one place twice.
    #[test]
    fn an_outline_may_have_spurs() {
        for seed in 0..400 {
            let random = |i: usize, salt| {
                super::super::look::random(glam::IVec3::new(i as i32, seed, 3), salt)
            };
            let mut ring = vec![];
            for i in 0..120 {
                let t = (i as f32 + 0.6 * random(i, 1)) / 120. * std::f32::consts::TAU;
                let p = Vec2::new(t.cos() * 9., t.sin() * 6.);
                ring.push(p);
                if random(i, 2) < 0.2 {
                    let way = Vec2::new(random(i, 3) - 0.5, random(i, 4) - 0.5);
                    ring.extend([p + 0.7 * way, p]);
                }
            }
            let outline = Outline::new(vec![ring]);
            let (points, faces) = outline.fill(0.9);
            let area = |f: &[u32; 3]| {
                let [a, b, c] = f.map(|i| points[i as usize]);
                0.5 * (b - a).perp_dot(c - a)
            };
            assert!(faces.iter().all(|f| area(f) > -1e-4));
            let (sum, whole) = (faces.iter().map(area).sum::<f32>(), outline.area());
            assert!((sum - whole).abs() < 0.001 * whole, "{seed}: {sum} {whole}");
        }
    }

    #[test]
    fn a_ring_fills_without_gaps_or_overlap() {
        let ring = |r: f32, n: usize, back: bool| -> Vec<Vec2> {
            (0..n)
                .map(|i| {
                    let t = i as f32 / n as f32 * std::f32::consts::TAU;
                    let t = if back { -t } else { t };
                    Vec2::new(t.cos() * r, t.sin() * r * 0.8)
                })
                .collect()
        };
        let outline = Outline::new(vec![ring(30., 330, false), ring(8., 90, true)]);
        let (points, faces) = outline.fill(0.6);
        let mut area = 0.;
        let mut edges = std::collections::HashMap::new();
        for f in &faces {
            let [a, b, c] = f.map(|i| points[i as usize]);
            let s = (b - a).perp_dot(c - a) * 0.5;
            assert!(s > 0.);
            area += s;
            for k in 0..3 {
                *edges.entry((f[k], f[(k + 1) % 3])).or_insert(0) += 1;
            }
        }
        assert!(
            (area - outline.area()).abs() < 0.001 * area,
            "{area} {}",
            outline.area()
        );
        assert!(edges.values().all(|&n| n == 1));
        // Every open edge joins two neighbours on one outline.
        let open = edges.keys().filter(|e| !edges.contains_key(&(e.1, e.0)));
        assert_eq!(open.count(), 420);
    }
}
