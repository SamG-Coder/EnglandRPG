//! An open cut. The blade's path is a flat blade-shaped region below the
//! skin. Tissue on either side of it draws apart, most at the skin and not at
//! all where the edge stopped, and carries the skin and cloth with it.
use super::{
    field::{Block, Tissue},
    look, nets,
    patch::{Face, Kind, NEW, Node, Patch},
    rig::Hold,
    shell::Sheet,
};
use crate::{combat::wound::Wound, people::joint};
use glam::{IVec3, Vec2, Vec3};
use std::collections::HashMap;

const MM: f32 = 0.001;

/// Where the plane of the cut meets the skin.
#[derive(Clone, Copy)]
struct Spot {
    /// Along the cut, and down from the entry.
    s: f32,
    d: f32,
    /// -1 at one tip, 1 at the other.
    u: f32,
    out: Vec3,
}

#[derive(Clone)]
pub(super) struct Cut {
    pub joint: usize,
    /// Larger faces than usual, where little room is left for them.
    pub coarse: f32,
    pub origin: Vec3,
    pub along: Vec3,
    pub across: Vec3,
    pub inward: Vec3,
    /// Edge of the opened region.
    half: f32,
    depth: f32,
    /// Half the opening at its widest, and how far the skin follows it.
    pub gape: f32,
    pub reach: f32,
    line: Vec<Spot>,
    /// How deep the affected skin lies at most.
    floor: f32,
    /// Distance to the skin on the far side.
    thick: f32,
    /// The way out along a bone that has snapped where the blade went into it.
    snapped: Option<Vec3>,
}

type Key = [i32; 3];
fn key(p: Vec3) -> Key {
    (p * 1e6).round().as_ivec3().to_array()
}

/// The skin's own line through a plane, joined up from single faces.
struct Section {
    points: Vec<(Vec3, Vec3)>,
    links: HashMap<Key, Vec<usize>>,
    /// Pairs of points.
    pieces: Vec<[usize; 2]>,
}

impl Section {
    fn new(
        skin: &Sheet,
        faces: &Faces,
        origin: Vec3,
        normal: Vec3,
        near: impl Fn(Vec3) -> bool,
    ) -> Self {
        let mut section = Self {
            points: vec![],
            links: HashMap::new(),
            pieces: vec![],
        };
        for &(i, corners) in faces {
            let h = corners.map(|p| (p - origin).dot(normal));
            if h.iter().all(|h| *h >= 0.) || h.iter().all(|h| *h < 0.) {
                continue;
            }
            if !near(corners[0]) && !near(corners[1]) && !near(corners[2]) {
                continue;
            }
            let ids = skin.faces[i as usize];
            let mut ends = vec![];
            for k in 0..3 {
                let l = (k + 1) % 3;
                if (h[k] >= 0.) == (h[l] >= 0.) {
                    continue;
                }
                let (a, b) = if corners[k].to_array() < corners[l].to_array() {
                    (k, l)
                } else {
                    (l, k)
                };
                let t = h[a] / (h[a] - h[b]);
                let p = corners[a].lerp(corners[b], t);
                let n = skin.normal(ids[a]).lerp(skin.normal(ids[b]), t);
                let to = section.points.len();
                section.points.push((p, n));
                section.links.entry(key(p)).or_default().push(to);
                ends.push(to);
            }
            if let [a, b] = ends[..] {
                section.pieces.push([a, b]);
            }
        }
        section
    }

    /// Follow the line from one end of a piece until it stops.
    fn follow(&self, mut piece: usize, mut end: usize, go: impl Fn(Vec3) -> bool) -> Vec<usize> {
        let mut path = vec![];
        let mut used = std::collections::HashSet::from([piece]);
        loop {
            let at = self.pieces[piece][end];
            path.push(at);
            if !go(self.points[at].0) {
                break;
            }
            let next = self.links[&key(self.points[at].0)]
                .iter()
                .map(|&p| (p / 2, p % 2))
                .find(|(q, _)| !used.contains(q));
            let Some((q, side)) = next else { break };
            used.insert(q);
            (piece, end) = (q, 1 - side);
        }
        path
    }
}

type Faces = [(u32, [Vec3; 3])];

/// First and last skin along a ray, as distances.
fn pierce(faces: &Faces, from: Vec3, dir: Vec3, reach: f32) -> Vec<(f32, u32)> {
    let mut hits = vec![];
    for &(i, [a, b, c]) in faces {
        let (e1, e2) = (b - a, c - a);
        let h = dir.cross(e2);
        let det = e1.dot(h);
        if det.abs() < 1e-14 {
            continue;
        }
        let s = from - a;
        let u = s.dot(h) / det;
        let q = s.cross(e1);
        let v = dir.dot(q) / det;
        let t = e2.dot(q) / det;
        if u >= 0. && v >= 0. && u + v <= 1. && (0.0..=reach).contains(&t) {
            hits.push((t, i));
        }
    }
    hits.sort_unstable_by(|a, b| a.0.total_cmp(&b.0));
    hits
}

impl Cut {
    /// `gape` is half the width of the opening, where something other than
    /// the skin's own tension decides it.
    pub fn new(skin: &Sheet, wound: &Wound, gape: Option<f32>) -> Option<Self> {
        const BACK: f32 = 0.045;
        let travel = wound.inward.normalize_or_zero();
        // The far side of the trunk is about this far away.
        let faces = &skin.around(wound.entry, 0.30)[..];
        let hits = pierce(faces, wound.entry - travel * BACK, travel, 0.10);
        let normal_of = |i: u32| {
            let ids = skin.faces[i as usize];
            ids.iter()
                .map(|&k| skin.normal(k))
                .sum::<Vec3>()
                .normalize_or(-travel)
        };
        let origin = hits
            .iter()
            .filter(|(_, i)| normal_of(*i).dot(travel) < 0.05)
            .min_by(|a, b| (a.0 - BACK).abs().total_cmp(&(b.0 - BACK).abs()))
            .map(|(t, i)| (wound.entry + travel * (t - BACK), normal_of(*i)));
        let (origin, facing) = origin.or_else(|| {
            // The travel only grazed him. Take the nearest skin instead.
            let near = |c: &[Vec3; 3]| ((c[0] + c[1] + c[2]) / 3.).distance_squared(wound.entry);
            faces
                .iter()
                .min_by(|a, b| near(&a.1).total_cmp(&near(&b.1)))
                .filter(|(_, c)| near(c) < 0.02 * 0.02)
                .map(|(i, c)| ((c[0] + c[1] + c[2]) / 3., normal_of(*i)))
        })?;
        // Average the skin's direction over a finger's width.
        let mut out = Vec3::ZERO;
        for &(i, c) in faces {
            if c[0].distance_squared(origin) < 0.009 * 0.009 {
                let n = normal_of(i);
                if n.dot(facing) > 0.2 {
                    out += n * (c[1] - c[0]).cross(c[2] - c[0]).length();
                }
            }
        }
        let out = out.normalize_or(facing);
        // The plane the blade moved in, no flatter to the skin than 45°.
        let mut across = wound
            .along
            .cross(travel)
            .normalize_or(out.any_orthonormal_vector());
        let lean = across.dot(out);
        const LEAN: f32 = 0.7;
        if lean.abs() > LEAN {
            let flat = across.reject_from_normalized(out);
            let flat = flat.normalize_or(out.cross(wound.along).normalize_or_zero());
            across = flat * (1. - LEAN * LEAN).sqrt() + out * LEAN * lean.signum();
        }
        let across = across.normalize();
        let inward = (-out).reject_from_normalized(across).normalize();
        let along = inward.cross(across);
        let mut cut = Self {
            joint: wound.joint,
            coarse: 1.,
            origin,
            along,
            across,
            inward,
            half: 0.5 * wound.length.clamp(0.02, 0.17),
            depth: (wound.depth * travel.dot(inward).max(0.5)).clamp(0.0025, 0.050),
            gape: 0.,
            reach: 0.,
            line: vec![],
            floor: 0.,
            thick: 0.,
            snapped: None,
        };
        // Leave a bridge on the far side of a thin part.
        let far = pierce(faces, origin + inward * 0.004, inward, 0.25)
            .iter()
            .find(|(_, i)| normal_of(*i).dot(inward) > 0.)
            .map_or(0.25, |(t, _)| t + 0.004);
        cut.thick = far;
        cut.depth = cut.depth.min(0.78 * far);
        cut.trace(skin, faces)?;
        let [a, b] = cut.tips();
        let length = b - a;
        // The scalp is bound down to the skull and gapes less.
        let bound = if wound.joint == joint::HEAD { 0.72 } else { 1. };
        let own = (0.050 * length + 0.27 * cut.depth)
            .min(0.15 * length)
            .clamp(0.0008, 0.0145);
        match gape {
            Some(gape) => cut.widen(gape, 3.2),
            None => cut.widen(bound * own, 5.),
        }
        Some(cut)
    }

    /// Open the lips this far. Skin follows them over some multiple of it.
    fn widen(&mut self, gape: f32, follow: f32) {
        self.gape = gape;
        self.reach = (follow * gape).clamp(0.014, 0.052);
        let deepest = self.line.iter().map(|p| p.d).fold(0., f32::max);
        let floor = self.depth.max(deepest).max(0.8 * self.reach) + 0.004;
        self.floor = floor.min(0.62 * self.thick);
    }

    /// The bone below has snapped, and the limb bends away from the blade.
    pub fn snap(&mut self, outward: Vec3) {
        self.snapped = Some(outward);
        self.widen((1.35 * self.gape).min(0.0165), 5.);
    }

    /// Along, across and inward.
    pub fn local(&self, p: Vec3) -> Vec3 {
        let p = p - self.origin;
        Vec3::new(p.dot(self.along), p.dot(self.across), p.dot(self.inward))
    }

    fn world(&self, p: Vec3) -> Vec3 {
        self.origin + self.along * p.x + self.across * p.y + self.inward * p.z
    }

    /// Depth the edge reached. Above the skin beyond both ends.
    fn edge(&self, s: f32) -> f32 {
        let t = s / self.half;
        if t.abs() < 1. {
            self.depth * (1. - t * t).powf(0.6)
        } else {
            -0.8 * (s.abs() - self.half)
        }
    }

    fn trace(&mut self, skin: &Sheet, faces: &Faces) -> Option<()> {
        let bound = self.half + 0.03;
        let section = Section::new(skin, faces, self.origin, self.across, |p| {
            p.distance_squared(self.origin) < (bound + 0.05).powi(2)
        });
        let flat = |i: usize| {
            let p = self.local(section.points[i].0);
            Vec2::new(p.x, p.z)
        };
        let start = section
            .pieces
            .iter()
            .enumerate()
            .filter(|(_, p)| section.points[p[0]].1.dot(self.inward) < 0.1)
            .min_by(|a, b| {
                let r = |p: &[usize; 2]| (flat(p[0]) + flat(p[1])).length_squared();
                r(a.1).total_cmp(&r(b.1))
            })?
            .0;
        let [a, b] = section.pieces[start];
        let right = usize::from(flat(b).x > flat(a).x);
        let go = |p: Vec3| {
            let q = self.local(p);
            q.x.abs() < bound && q.z < self.edge(q.x) + 0.002
        };
        let mut path = section.follow(start, 1 - right, go);
        path.reverse();
        path.extend(section.follow(start, right, go));
        // Keep the part that runs forwards.
        let middle = path
            .iter()
            .enumerate()
            .min_by(|a, b| {
                flat(*a.1)
                    .length_squared()
                    .total_cmp(&flat(*b.1).length_squared())
            })?
            .0;
        let mut kept = vec![path[middle]];
        for &i in &path[middle + 1..] {
            if flat(i).x <= flat(*kept.last().unwrap()).x + 1e-6 {
                if flat(i).x < flat(*kept.last().unwrap()).x - 0.001 {
                    break;
                }
                continue;
            }
            kept.push(i);
        }
        kept.reverse();
        for &i in path[..middle].iter().rev() {
            if flat(i).x >= flat(*kept.last().unwrap()).x - 1e-6 {
                if flat(i).x > flat(*kept.last().unwrap()).x + 0.001 {
                    break;
                }
                continue;
            }
            kept.push(i);
        }
        kept.reverse();
        let mut line: Vec<Spot> = kept
            .iter()
            .map(|&i| {
                let q = flat(i);
                Spot {
                    s: q.x,
                    d: q.y,
                    u: 0.,
                    out: section.points[i].1.normalize_or(-self.inward),
                }
            })
            .collect();
        // Trim to where the edge came back out of the skin.
        let below = |p: &Spot| p.d - self.edge(p.s);
        let centre = line
            .iter()
            .position(|p| below(p) < 0. && p.s.abs() < 0.6 * self.half)?;
        let tip = |a: &Spot, b: &Spot| {
            let (mut lo, mut hi) = (0., 1.);
            for _ in 0..24 {
                let t = 0.5 * (lo + hi);
                let p = Spot {
                    s: look::mix(a.s, b.s, t),
                    d: look::mix(a.d, b.d, t),
                    ..*a
                };
                if below(&p) < 0. { lo = t } else { hi = t }
            }
            Spot {
                s: look::mix(a.s, b.s, lo),
                d: look::mix(a.d, b.d, lo),
                ..*a
            }
        };
        let last = (centre..line.len()).find(|&i| below(&line[i]) >= 0.);
        if let Some(i) = last {
            line[i] = tip(&line[i - 1], &line[i]);
            line.truncate(i + 1);
        }
        let first = (0..centre).rev().find(|&i| below(&line[i]) >= 0.);
        if let Some(i) = first {
            line[i] = tip(&line[i + 1], &line[i]);
            line.drain(..i);
        }
        if line.len() < 4 || line[line.len() - 1].s - line[0].s < 0.008 {
            return None;
        }
        // Length along the skin, and a direction that varies smoothly.
        let mut run = vec![0f32];
        for w in line.windows(2) {
            let d = Vec2::new(w[1].s - w[0].s, w[1].d - w[0].d).length();
            run.push(run[run.len() - 1] + d);
        }
        let total = run[run.len() - 1];
        let raw: Vec<Vec3> = line.iter().map(|p| p.out).collect();
        for (i, p) in line.iter_mut().enumerate() {
            p.u = 2. * run[i] / total - 1.;
            let mut sum = Vec3::ZERO;
            for (k, n) in raw.iter().enumerate() {
                let r = (run[k] - run[i]) / 0.006;
                if r.abs() < 1. {
                    sum +=
                        *n * (1. - r * r) * (run[(k + 1).min(run.len() - 1)] - run[k.max(1) - 1]);
                }
            }
            p.out = sum.normalize_or(*raw.get(i).unwrap());
        }
        self.line = line;
        Some(())
    }

    fn tips(&self) -> [f32; 2] {
        [self.line[0].s, self.line[self.line.len() - 1].s]
    }

    fn spot(&self, s: f32) -> Spot {
        let k = self.line.partition_point(|p| p.s <= s);
        if k == 0 {
            return Spot {
                s,
                u: -1.,
                ..self.line[0]
            };
        }
        if k == self.line.len() {
            return Spot {
                s,
                u: 1.,
                ..self.line[k - 1]
            };
        }
        let (a, b) = (&self.line[k - 1], &self.line[k]);
        let t = (s - a.s) / (b.s - a.s).max(1e-9);
        Spot {
            s,
            d: look::mix(a.d, b.d, t),
            u: look::mix(a.u, b.u, t),
            out: a.out.lerp(b.out, t).normalize_or(a.out),
        }
    }

    /// The opening from tip to tip, 1 in the middle. `away` is 0 at the cut
    /// and 1 where the skin no longer follows it. There the movement also
    /// ends more gently towards both tips, or a crease would show. The change
    /// from lip to rim is gradual too, or skin beside the lip would fold.
    pub fn lens(u: f32, away: f32) -> f32 {
        (1. - u * u).max(0.).powf(0.85 + 2.4 * away * (2. - away))
    }

    /// Half the gap between the lips.
    fn width(&self, u: f32, away: f32) -> f32 {
        self.gape * Self::lens(u, away)
    }

    /// The direction in which the far lip slides over the body.
    fn slip(&self, out: Vec3) -> Vec3 {
        self.across
            .reject_from_normalized(out)
            .normalize_or(self.across)
    }

    /// How far tissue at `p` moves when the cut opens. `side` decides for a
    /// point on the cut itself.
    pub fn shift(&self, p: Vec3, side: i8) -> Vec3 {
        let q = self.local(p);
        if q.y.abs() >= self.reach {
            return Vec3::ZERO;
        }
        let spot = self.spot(q.x);
        let r = q.y.abs() / self.reach;
        let w = self.width(spot.u, r);
        if w <= 0. {
            return Vec3::ZERO;
        }
        let height = (self.edge(q.x) - spot.d).max(0.006);
        let x = ((q.z - spot.d) / height).clamp(0., 1.);
        let sink = (1. - x * x).sqrt();
        let fade = (1. - r) * (1. - r);
        let sign = if q.y.abs() > 2e-6 {
            q.y.signum()
        } else {
            f32::from(side.signum())
        };
        (self.slip(spot.out) * (sign * w * fade) + spot.out * self.lip(q.y.abs(), w)) * sink
    }

    /// How far a hair moves with the skin it stands in.
    pub fn hair(&self, root: Vec3) -> Vec3 {
        let q = self.local(root);
        let [a, b] = self.tips();
        if q.y.abs() >= self.reach || q.x < a || q.x > b {
            return Vec3::ZERO;
        }
        // The same line may cross another part of him further out or in.
        if (q.z - self.spot(q.x).d).abs() > 0.012 {
            return Vec3::ZERO;
        }
        self.shift(root, 1)
    }

    /// Height over the plane where the blade went through the skin, and through
    /// whatever stands on it.
    pub fn blade(&self, p: Vec3) -> Option<f32> {
        let q = self.local(p);
        let [a, b] = self.tips();
        let over = self.spot(q.x).d - q.z;
        (q.x > a && q.x < b && (-0.004..0.03).contains(&over)).then_some(q.y)
    }

    /// Lips stand up a little and turn over at the very edge.
    fn lip(&self, away: f32, w: f32) -> f32 {
        let rise = away / (0.34 * self.reach);
        let turn = away / 0.0006;
        0.17 * w * (-rise * rise).exp() - (0.09 * w).min(0.0004) * (-turn * turn).exp()
    }

    /// Whether a point on the plane lies on the parted region.
    pub fn open(&self, p: Vec3) -> bool {
        let q = self.local(p);
        let [a, b] = self.tips();
        q.x > a + 1e-5 && q.x < b - 1e-5 && q.z < self.edge(q.x) - 1e-5
    }

    fn cloth_width(&self, s: f32, kind: Kind, away: f32) -> f32 {
        let Kind::Cloth { over, .. } = kind else {
            return 0.;
        };
        let [a, b] = self.tips();
        let half = 0.5 * (b - a) + 0.007;
        let u = (s - 0.5 * (a + b)) / half;
        let give = if kind.tough() { 0.5 } else { 1.12 };
        let ends = 0.8 + 1.8 * away;
        (give * self.gape + 0.0012 + over) * (1. - u * u).max(0.).powf(ends)
    }

    fn cloth_shift(&self, p: Vec3, side: i8, kind: Kind) -> Vec3 {
        let q = self.local(p);
        let reach = self.cloth_reach(kind);
        let r = q.y.abs() / reach;
        if r >= 1. {
            return Vec3::ZERO;
        }
        let w = self.cloth_width(q.x, kind, r);
        if w <= 0. {
            return Vec3::ZERO;
        }
        let spot = self.spot(q.x);
        let sign = if q.y.abs() > 2e-6 {
            q.y.signum()
        } else {
            f32::from(side.signum())
        };
        // Threads give way unevenly, and each cut edge falls its own way.
        let layer = self.cloth_width(0.5 * (self.tips()[0] + self.tips()[1]), kind, 0.) * 900.;
        let wave = look::noise(Vec3::new(q.x / 0.011, sign * 3.1, layer), 61)
            + 0.4 * look::noise(Vec3::new(q.x / 0.0032, sign * 5.7, layer), 63);
        let near = (-(q.y.abs() / 0.007).powi(2)).exp();
        let soft = if kind.tough() { 0.25 } else { 1. };
        let open = w * (1. - r) * (1. - r) * (1. + soft * near * 0.30 * (wave - 0.7));
        let rise = soft * w * near * (0.16 + 0.32 * wave);
        self.slip(spot.out) * (sign * open) + spot.out * rise
    }

    fn cloth_reach(&self, kind: Kind) -> f32 {
        match kind {
            Kind::Cloth { over, .. } if !kind.tough() => {
                (4.6 * (self.gape + over)).clamp(0.016, 0.058)
            }
            _ => (2.4 * self.gape).clamp(0.010, 0.022),
        }
    }

    /// Cut one surface and draw it open. Returns the piece to lay back.
    pub fn apply(&self, sheet: &Sheet, kind: Kind, mine: impl Fn(u32) -> bool + Sync) -> Patch {
        let [a, b] = self.tips();
        let (reach, margin, top, fine) = match kind {
            Kind::Skin => (self.reach, 0.006, -0.012, 0.00062),
            // The skirt of a coat hangs far in front of a thigh.
            Kind::Cloth { .. } => (self.cloth_reach(kind), 0.012, -0.22, 0.00095),
        };
        let lo = Vec3::new(
            a - margin,
            -reach,
            self.line.iter().map(|p| p.d).fold(0., f32::min) + top,
        );
        let hi = Vec3::new(b + margin, reach, self.floor);
        let inside = |p: Vec3| {
            let q = self.local(p);
            q.cmpge(lo).all() && q.cmple(hi).all()
        };
        let mut patch = sheet.lift(|face, corners| {
            let q = corners.map(|p| self.local(p));
            let low = q[0].min(q[1]).min(q[2]);
            let high = q[0].max(q[1]).max(q[2]);
            low.cmple(hi).all() && high.cmpge(lo).all() && mine(face)
        });
        if patch.faces.is_empty() {
            return patch;
        }
        patch.refine(|p| {
            if !inside(p) {
                return f32::INFINITY;
            }
            let q = self.local(p);
            let beyond = (a - q.x).max(q.x - b).max(0.);
            (self.coarse * (fine + 0.27 * q.y.hypot(beyond))).min(0.006)
        });
        let mut side = patch.split(self.origin, self.across, 0.12 * fine, inside);
        match kind {
            Kind::Skin => {
                patch.part(&mut side, |p| inside(p) && self.open(p));
                patch.displace(&side, |p, side| self.shift(p, side));
            }
            Kind::Cloth { thread, .. } => {
                let edge = patch.part(&mut side, |p| {
                    inside(p) && self.cloth_width(self.local(p).x, kind, 0.) > 1e-6
                });
                patch.displace(&side, |p, side| self.cloth_shift(p, side, kind));
                if thread > 0. {
                    patch.fray(&mut side, &edge, thread);
                }
            }
        }
        patch
    }

    /// Part a newer cavity where it runs through this one.
    pub fn cross(&self, walls: &mut Patch) {
        let [lo, hi] = self.bounds();
        let near = walls
            .nodes
            .iter()
            .any(|n| n.rest.cmpge(lo - self.reach).all() && n.rest.cmple(hi + self.reach).all());
        if !near {
            return;
        }
        let mut side = walls.split(self.origin, self.across, 0.00004, |p| self.open(p));
        walls.part(&mut side, |p| self.open(p));
        walls.displace(&side, |p, side| self.shift(p, side));
    }

    /// Points of the parted skin's edge, from tip to tip.
    fn lips(&self, skin: &Patch) -> Vec<Vec3> {
        let [a, b] = self.tips();
        let mut found: Vec<(f32, Vec3)> = skin
            .nodes
            .iter()
            .filter_map(|n| {
                let q = self.local(n.rest);
                (q.y.abs() < 2e-6
                    && (a - 0.004..=b + 0.004).contains(&q.x)
                    && (q.z - self.spot(q.x).d).abs() < 0.0015)
                    .then_some((q.x, n.rest))
            })
            .collect();
        found.sort_unstable_by(|a, b| a.0.total_cmp(&b.0));
        found.dedup_by(|a, b| a.1 == b.1 || (a.0 - b.0).abs() < 1e-6);
        // One closed point beyond each end.
        let first = found.iter().position(|p| self.open(p.1)).unwrap_or(0);
        let last = found.iter().rposition(|p| self.open(p.1)).unwrap_or(0);
        found[first.saturating_sub(1)..(last + 2).min(found.len())]
            .iter()
            .map(|p| p.1)
            .collect()
    }

    /// Both walls of the cavity, still flat. They hang from the skin's edge.
    pub fn walls(&self, skin: &Patch, block: &Block) -> Patch {
        let lips = self.lips(skin);
        // Lay out both walls first, then look up every point at once.
        let mut patch = Patch::default();
        let mut spots: Vec<Point> = vec![];
        let mut last: Option<[Vec<u32>; 2]> = None;
        for lip in lips {
            let q = self.local(lip);
            let spot = self.spot(q.x);
            let (w, h) = (self.width(spot.u, 0.), self.edge(q.x) - q.z);
            let open = self.open(lip) && w > 0. && h > 0.;
            let mut columns = [vec![], vec![]];
            let rows = if open { self.rows(w, h) } else { vec![0.] };
            for (c, column) in columns.iter_mut().enumerate() {
                for (j, &angle) in rows.iter().enumerate() {
                    column.push(spots.len() as u32);
                    spots.push(Point {
                        lip,
                        spot,
                        size: Vec2::new(w, h),
                        angle,
                        sign: if c == 0 { -1. } else { 1. },
                        first: j == 0,
                    });
                }
            }
            // The two walls share their floor, or the whole closed end.
            let (a, b) = columns.split_at_mut(1);
            *b[0].last_mut().unwrap() = *a[0].last().unwrap();
            if let Some(before) = &last {
                for c in 0..2 {
                    strip(&mut patch.faces, &before[c], &columns[c], c == 0);
                }
            }
            last = Some(columns);
        }
        let mut tissue = vec![Default::default(); spots.len()];
        nets::spread(&mut tissue, 0, &|i| {
            let p = &spots[i];
            block.packed(p.rest(self) + self.across * (p.sign * 0.0004 * p.angle.cos()))
        });
        let threads = look::Threads::new(&tissue);
        if let Some(first) = spots.first() {
            patch.nodes = vec![self.wall(first, &threads, &tissue[0]); spots.len()];
            nets::spread(&mut patch.nodes, 0, &|i| {
                self.wall(&spots[i], &threads, &tissue[i])
            });
        }
        patch
    }

    /// Even steps down a wall that ends flat, as angles from 0 to a quarter
    /// turn.
    fn rows(&self, w: f32, h: f32) -> Vec<f32> {
        const N: usize = 48;
        let at = |i: usize| {
            let (sin, cos) = (std::f32::consts::FRAC_PI_2 * i as f32 / N as f32).sin_cos();
            Vec2::new(w * cos, h * sin)
        };
        let mut run = [0f32; N + 1];
        for i in 1..=N {
            run[i] = run[i - 1] + at(i).distance(at(i - 1));
        }
        let steps = (run[N] / (0.00048 * self.coarse)).ceil().clamp(1., 160.) as usize;
        let mut k = 0;
        (0..=steps)
            .map(|i| {
                let goal = run[N] * i as f32 / steps as f32;
                while k + 1 < N && run[k + 1] < goal {
                    k += 1;
                }
                let t = (goal - run[k]) / (run[k + 1] - run[k]).max(1e-9);
                std::f32::consts::FRAC_PI_2 * (k as f32 + t.clamp(0., 1.)) / N as f32
            })
            .collect()
    }

    fn wall(&self, point: &Point, threads: &look::Threads, tissue: &Tissue) -> Node {
        let &Point {
            spot,
            size: Vec2 { x: w, y: h },
            angle,
            sign: s,
            first,
            ..
        } = point;
        let (sin, cos) = angle.sin_cos();
        let slip = self.slip(spot.out);
        let rest = point.rest(self);
        let top = slip * (s * w) + spot.out * self.lip(0., w);
        let into =
            (slip * (-s * h.max(1e-5) * cos) - self.inward * (w * sin)).normalize_or(spot.out);
        let mm = (rest - self.origin) / MM;
        let facing = tissue.grain.dot(into).abs();
        // Both walls were one before the cut. They no longer match.
        let place = mm + self.across * if cos > 1e-3 { s * 40. } else { 0. };
        let q = threads.place(tissue, place);
        let mut look = look::soft(tissue, place, q, facing);
        // The blade leaves a thin wash, a few streaks and a little blood at the
        // bottom. Light comes in through the lips alone, so more than that
        // would hide the tissue. What wells up later is not decided here.
        let deep = h * sin / MM;
        let stain = look::cloudy(place / 5.5, 71);
        let runs = look::cloudy(place / Vec3::new(2.2, 2.2, 14.), 73);
        let pool = look::step(0.80, 1., sin) * 1.5;
        let film = 0.06 + 0.7 * look::step(0.5, 0.8, stain) + 0.6 * look::step(0.55, 0.75, runs);
        look::wet(&mut look, film * look::step(0., 1.6, deep).max(0.25) + pool);
        let limit = 0.38 * (w * cos).max(0.35 * w) / MM;
        let relief = if first {
            0.
        } else {
            // Both walls end level where they meet.
            let floor = look::step(0.02, 0.35, cos);
            look.relief.clamp(-limit.max(0.2), limit) * look::step(0., 0.8, deep) * floor
        };
        Node {
            rest,
            shift: top * cos + into * (relief * MM),
            normal: into,
            colour: look.colour.extend(0.),
            uv: look.uv(q),
            rough: look.rough,
            spec: look.spec(),
            tie: bytemuck::Zeroable::zeroed(),
            piece: 0,
            hold: Hold::Soft,
            old: NEW,
        }
    }

    /// How far beyond the walls bone is drawn. The ends of a broken one move
    /// against them.
    fn spare(&self) -> f32 {
        if self.snapped.is_some() {
            0.005
        } else {
            0.0012
        }
    }

    /// Whether bone at a point of the cut's own space lies bare in the cavity,
    /// or this close behind its walls.
    fn bares(&self, q: Vec3, spare: f32) -> bool {
        let spot = self.spot(q.x);
        let h = (self.edge(q.x) - spot.d).max(1e-4);
        let x = ((q.z - spot.d) / h).clamp(0., 1.);
        let w = self.width(spot.u, 0.) * (1. - x * x).sqrt();
        q.y.abs() < w + spare + 0.0004 && q.z < self.edge(q.x) + spare && q.z > spot.d
    }

    /// The bone that the cavity lays bare, with the notch the edge left. One
    /// that snapped shows both its ends. What `others` already show is theirs.
    pub fn bone(&self, block: &Block, others: &[Cut]) -> Patch {
        let [a, b] = self.tips();
        let mut patch = Patch::default();
        let spare = self.spare();
        let side = self.gape + spare + 0.0003;
        let top = self.line.iter().map(|p| p.d).fold(0., f32::min);
        let lo = Vec3::new(a, -side, top);
        let hi = Vec3::new(b, side, self.depth + spare + 0.0018);
        let span = hi - lo;
        // Skip the fine grid where no bone lies near.
        let coarse = (span / 0.002).ceil().as_ivec3() + 1;
        let near = (0..coarse.element_product()).any(|i| {
            let p = IVec3::new(
                i % coarse.x,
                i / coarse.x % coarse.y,
                i / (coarse.x * coarse.y),
            );
            let q = lo + p.as_vec3() * 0.002;
            q.z < self.edge(q.x) + 0.002 && block.bone(self.world(q)) > -0.5
        });
        if !near {
            return patch;
        }
        // Both surfaces meet in a narrow seam, a little inside the older one.
        let [low, high] = self.bounds();
        let others: Vec<(&Cut, f32, [f32; 2])> = others
            .iter()
            .filter(|c| {
                let [lo, hi] = c.bounds();
                lo.cmple(high).all() && hi.cmpge(low).all()
            })
            .map(|c| (c, c.spare() - 0.0008, c.tips()))
            .collect();
        let taken = |p: Vec3| {
            others.iter().any(|(cut, spare, [a, b])| {
                let q = cut.local(p);
                (*a..*b).contains(&q.x) && cut.bares(q, *spare)
            })
        };
        const PITCH: f32 = 0.00045;
        let kerf = |q: Vec3| {
            let up = self.edge(q.x) - q.z;
            let half = 0.00030 + 0.07 * up.max(0.);
            (q.y.abs() - half).max(-up) / MM
        };
        // Past the edge the last of the bone tore.
        let end = |q: Vec3, side: f32| {
            let mm = q / MM;
            let up = (self.edge(q.x) - q.z) / MM;
            let torn = look::step(0.3, -1.6, up);
            let rough = 5.0 * (look::noise(Vec3::new(mm.x, 3., mm.z) / 3.1, 87) - 0.5)
                + 2.2 * (look::noise(Vec3::new(mm.x, 5., mm.z) / 1.2, 89) - 0.5);
            side * (mm.y - torn * rough) - 0.15 - 0.07 * up.max(0.)
        };
        let ends: &[f32] = if self.snapped.is_some() {
            &[-1., 1.]
        } else {
            &[0.]
        };
        for &side in ends {
            let cut = |q: Vec3| {
                if side == 0. { kerf(q) } else { end(q, side) }
            };
            let far = self.snapped.map(|out| side * self.across.dot(out) > 0.);
            let hold = match far {
                None => Hold::Soft,
                Some(false) => Hold::Near,
                Some(true) => Hold::Far,
            };
            let surface = nets::extract(
                lo,
                PITCH,
                (span / PITCH).ceil().as_ivec3() + 1,
                |q| block.bone(self.world(q)).min(cut(q)),
                |q| self.bares(q, spare) && !taken(self.world(q)),
            );
            let first = patch.nodes.len() as u32;
            for (q, n) in surface.points.iter().zip(&surface.normals) {
                let rest = self.world(*q);
                let normal = self.along * n.x + self.across * n.y + self.inward * n.z;
                let mm = (rest - self.origin) / MM;
                let mut look = look::bone(&block.sample(rest), mm);
                let notch = look::step(0.5, 0., cut(*q).abs());
                look::smear(&mut look, mm / 4.5, 83, 0.8 * notch);
                patch.nodes.push(Node {
                    rest,
                    shift: Vec3::ZERO,
                    normal,
                    colour: look.colour.extend(0.),
                    uv: look.uv(mm),
                    rough: look.rough,
                    spec: look.spec(),
                    tie: bytemuck::Zeroable::zeroed(),
                    piece: 0,
                    hold,
                    old: NEW,
                });
            }
            let faces = surface.faces.iter();
            patch.faces.extend(faces.map(|ids| Face {
                ids: ids.map(|i| i + first),
                old: NEW,
            }));
        }
        patch
    }

    /// Everything this cut can touch below the skin, in the bind pose.
    pub fn bounds(&self) -> [Vec3; 2] {
        let [a, b] = self.tips();
        let mut lo = Vec3::INFINITY;
        let mut hi = Vec3::NEG_INFINITY;
        for x in [a, b] {
            for y in [-self.gape, self.gape] {
                for z in [self.line.iter().map(|p| p.d).fold(0., f32::min), self.depth] {
                    let p = self.world(Vec3::new(x, y, z));
                    lo = lo.min(p);
                    hi = hi.max(p);
                }
            }
        }
        [lo - 0.004, hi + 0.004]
    }
}

/// One point of a wall before anything is known about its tissue.
struct Point {
    lip: Vec3,
    spot: Spot,
    /// Half the opening and the height of the wall here.
    size: Vec2,
    angle: f32,
    sign: f32,
    first: bool,
}

impl Point {
    fn rest(&self, cut: &Cut) -> Vec3 {
        self.lip + cut.inward * (self.size.y.max(0.) * self.angle.sin())
    }
}

/// Join two columns that may have different numbers of points.
fn strip(faces: &mut Vec<Face>, a: &[u32], b: &[u32], flip: bool) {
    let (mut i, mut j) = (0, 0);
    while i + 1 < a.len() || j + 1 < b.len() {
        let next = |k: usize, n: usize| (k + 1) as f32 / (n.max(2) - 1) as f32;
        let left = j + 1 >= b.len() || (i + 1 < a.len() && next(i, a.len()) <= next(j, b.len()));
        let ids = if left {
            i += 1;
            [a[i - 1], b[j], a[i]]
        } else {
            j += 1;
            [a[i], b[j - 1], b[j]]
        };
        if ids[0] == ids[1] || ids[1] == ids[2] || ids[0] == ids[2] {
            continue;
        }
        faces.push(Face {
            ids: if flip { [ids[0], ids[2], ids[1]] } else { ids },
            old: NEW,
        });
    }
}

/// Smooth normals from the faces themselves, keeping the side they face.
pub(super) fn smooth(patch: &mut Patch) {
    let mut sum = vec![Vec3::ZERO; patch.nodes.len()];
    for f in &patch.faces {
        let [a, b, c] = f.ids.map(|i| patch.nodes[i as usize].place());
        let n = (b - a).cross(c - a);
        for &i in &f.ids {
            sum[i as usize] += n;
        }
    }
    for (node, n) in patch.nodes.iter_mut().zip(sum) {
        let n = n.normalize_or(node.normal);
        node.normal = if n.dot(node.normal) < 0. { -n } else { n };
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_opening_is_widest_in_the_middle_and_closed_at_its_tips() {
        for away in [0., 0.2, 1.] {
            assert_eq!([-1., 0., 1.].map(|u| Cut::lens(u, away)), [0., 1., 0.]);
            let steps: Vec<f32> = (0..=50).map(|i| Cut::lens(i as f32 / 50., away)).collect();
            assert!(steps.is_sorted_by(|a, b| a > b));
        }
        // Skin that hardly follows the cut settles before it reaches the tip.
        let end = |away| Cut::lens(0.98, away) / Cut::lens(0.9, away);
        assert!(end(1.) < 0.3 * end(0.));
    }
}
