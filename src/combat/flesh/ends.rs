//! The near end of a broken bone, where it comes out through the skin.
use super::{
    cut::Cut,
    field::Block,
    look, nets,
    patch::{Face, NEW, Node, Patch},
    rig::Hold,
};
use crate::{combat::wound::Wound, people::cloth::Bend};
use glam::{IVec3, Quat, Vec2, Vec3};

const MM: f32 = 0.001;
/// How far the bone stands out of the skin, in millimetres.
const PROUD: f32 = 13.;

pub(super) struct End {
    /// The tear in the skin: where, which way, how long and half how wide.
    entry: Vec3,
    along: Vec3,
    inward: Vec3,
    length: f32,
    width: f32,
    pub bone: Patch,
}

/// One bone near its break, in cells of a millimetre. The other bones of the
/// limb may pass close by and stay out of it.
struct Shaft {
    near: Vec<bool>,
    low: Vec3,
    high: Vec3,
    /// Middle and highest point of each slice across it.
    slices: Vec<(Vec2, f32)>,
}

impl Shaft {
    const SIDE: i32 = 48;
    /// How far it is followed towards the body and past the break.
    const BACK: i32 = 34;
    const PAST: i32 = 48;

    fn index(p: IVec3) -> Option<usize> {
        let q = p + IVec3::new(Self::SIDE, Self::SIDE, Self::BACK);
        let wide = 2 * Self::SIDE + 1;
        let size = IVec3::new(wide, wide, Self::BACK + Self::PAST + 1);
        let inside = q.cmpge(IVec3::ZERO).all() && q.cmplt(size).all();
        inside.then(|| (q.x + size.x * (q.y + size.y * q.z)) as usize)
    }

    fn new(seed: Vec2, solid: impl Fn(Vec3) -> f32) -> Option<Self> {
        let wide = (2 * Self::SIDE + 1) as usize;
        let long = (Self::BACK + Self::PAST + 1) as usize;
        let mut seen = vec![false; wide * wide * long];
        let mut cells = vec![seed.extend(0.).round().as_ivec3()];
        seen[Self::index(cells[0])?] = true;
        let mut next = 0;
        while let Some(&p) = cells.get(next) {
            next += 1;
            for step in IVec3::AXES.into_iter().flat_map(|a| [a, -a]) {
                if let Some(i) = Self::index(p + step)
                    && !seen[i]
                    && solid((p + step).as_vec3()) > 0.4
                {
                    seen[i] = true;
                    cells.push(p + step);
                }
            }
        }
        let mut slices = vec![(Vec2::ZERO, f32::MIN, 0.); long];
        let mut near = vec![false; seen.len()];
        for &p in &cells {
            let q = p.as_vec3();
            let slice = &mut slices[(p.z + Self::BACK) as usize];
            *slice = (slice.0 + q.truncate(), slice.1.max(q.y), slice.2 + 1.);
            for k in 0..27 {
                let step = IVec3::new(k % 3, k / 3 % 3, k / 9) - 1;
                if let Some(i) = Self::index(p + step) {
                    near[i] = true;
                }
            }
        }
        let points = || cells.iter().map(|p| p.as_vec3());
        Some(Self {
            near,
            low: points().fold(Vec3::INFINITY, Vec3::min),
            high: points().fold(Vec3::NEG_INFINITY, Vec3::max),
            slices: slices
                .into_iter()
                .map(|(sum, top, n): (Vec2, f32, f32)| (sum / n.max(1.), top))
                .collect(),
        })
    }

    fn has(&self, q: Vec3) -> bool {
        Self::index(q.round().as_ivec3()).is_some_and(|i| self.near[i])
    }

    /// Middle and top of the slice nearest to this height that has any bone.
    fn slice(&self, z: f32) -> (Vec2, f32) {
        let z = z.clamp(self.low.z, self.high.z).round() as i32;
        self.slices[(z + Self::BACK) as usize]
    }
}

/// Muscles draw the broken ends aside, and past each other once one of them has
/// gone through the skin.
pub(super) fn slip(axis: Vec3, turn: Quat, through: bool) -> Vec3 {
    let away = (turn * axis).reject_from_normalized(axis);
    let (aside, up) = if through {
        (0.010, 0.012)
    } else {
        (0.004, 0.001)
    };
    away.normalize_or_zero() * aside - axis * up
}

impl End {
    pub fn new(block: &Block, bend: &Bend, coarse: f32) -> Option<Self> {
        let (point, axis) = (bend.point, bend.axis);
        let away = (bend.turn * axis).reject_from_normalized(axis);
        let out = -away.try_normalize()?;
        let across = axis.cross(out);
        let place = |q: Vec3| point + (across * q.x + out * q.y + axis * q.z) * MM;
        let local = |p: Vec3| {
            let p = (p - point) / MM;
            Vec3::new(p.dot(across), p.dot(out), p.dot(axis))
        };
        let solid = |q: Vec3| block.bone(place(q));
        // The outermost bone leaves the skin. The others stay inside.
        let corner = Vec2::splat(Shaft::SIDE as f32);
        let all = block.shafts(-corner, corner, |q| place(q.extend(0.)));
        let first = all.iter().max_by(|a, b| a.high.y.total_cmp(&b.high.y))?;
        let shaft = Shaft::new(first.middle, solid)?;
        // Where the bent limb takes the skin that lies over a line of it.
        let skin = |x: f32, t: f32| {
            let mut q = Vec3::new(x, shaft.slice(t).0.y, t);
            for _ in 0..40 {
                let depth = block.sample(place(q)).depth;
                if depth < 0.05 {
                    break;
                }
                q.y += depth.max(0.3);
            }
            (q, local(bend.carry(place(q))))
        };
        // The shaft goes straight on while the limb leaves it, until its end
        // stands clear.
        let line = (-24..=64).map(|t| skin(shaft.slice(t as f32).0.x, t as f32).1);
        let clear = line
            .into_iter()
            .find(|p| p.z > 6. && p.y <= shaft.slice(p.z).1 - PROUD);
        let long = clear.map_or(38., |p| p.z).clamp(18., 38.);
        // The skin that it goes through, in rows across the limb.
        let mut rows: Vec<(f32, f32, f32)> = vec![];
        for t in -30..=64 {
            let t = t as f32;
            let middle = shaft.slice(t).0.x;
            let hit = (-14..=14).map(|i| middle + 1.2 * i as f32).filter(|&x| {
                let p = skin(x, t).1;
                p.z < long && shaft.has(p) && solid(p) > -0.4
            });
            let [low, high] = hit.fold([f32::MAX, f32::MIN], |[a, b], x| [a.min(x), b.max(x)]);
            if low <= high {
                rows.push((t, low, high));
            }
        }
        let [begin, end] = [rows.first()?.0, rows.last()?.0];
        if end - begin < 6. {
            return None;
        }
        // The tear runs along the bone and opens as far as the bone needs.
        let n = rows.len() as f32;
        let middle = |r: &(f32, f32, f32)| 0.5 * (r.1 + r.2);
        let (t0, x0) = rows
            .iter()
            .fold((0., 0.), |(t, x), r| (t + r.0 / n, x + middle(r) / n));
        let (top, bottom) = rows.iter().fold((0., 0.), |(a, b), r| {
            let t = r.0 - t0;
            (a + t * (middle(r) - x0), b + t * t)
        });
        let slope = (top / bottom.max(1.)).clamp(-0.4, 0.4);
        let half = 0.5 * rows.iter().map(|r| r.2 - r.1).fold(0., f32::max);
        let mut tear = (0., 0., f32::MAX);
        for more in [4., 6., 8., 11., 14.] {
            let (from, to) = (begin - more, end + 0.5 * more + 2.);
            let need = rows.iter().map(|r| {
                let line = x0 + slope * (r.0 - t0);
                let wide = (r.2 - line).max(line - r.1) + 0.8;
                let u = (2. * r.0 - from - to) / (to - from);
                wide / Cut::lens(u, 0.)
            });
            tear = (from, to, need.fold(0., f32::max));
            if tear.2 < half + 2.5 {
                break;
            }
        }
        let (from, to, width) = tear;
        let t = 0.5 * (from + to);
        let entry = place(skin(x0 + slope * (t - t0), t).0);
        // Where the bone comes out, as seen from its own end.
        let mouth = skin(middle(&rows[0]), begin).1.z;
        let field = |q: Vec3| {
            let bone = solid(q);
            if bone < -0.6 || q.z < long - 17. {
                return bone;
            }
            // A slanting break with splinters along its edge.
            let side = q.truncate() - shaft.slice(long).0;
            let slant = 1.05 * side.y + 0.40 * side.x;
            let rough = 4.6 * (look::noise(q * Vec3::new(1., 1., 0.25) / 3.4, 151) - 0.5)
                + 2.0 * (look::noise(q * Vec3::new(1., 1., 0.4) / 1.3, 152) - 0.5);
            let face = long - 4. + slant.clamp(-8., 7.) + rough - q.z;
            bone.min(face)
        };
        let pitch = 0.42 * (first.radius / 7.).sqrt().clamp(1., 1.45) * coarse;
        // Further in, nobody can see it.
        let from = from - 4.;
        let low = (shaft.low - 2.).with_z(from.max(shaft.low.z - 2.));
        let span = (shaft.high + 2.).min(Vec3::new(f32::MAX, f32::MAX, long + 9.)) - low;
        let surface = nets::extract(
            low,
            pitch,
            (span / pitch).ceil().as_ivec3() + 1,
            field,
            |q| q.z > from.max(shaft.low.z) + 1. && shaft.has(q),
        );
        let mut bone = Patch::default();
        for (q, n) in surface.points.iter().zip(&surface.normals) {
            let rest = place(*q);
            let mut look = look::bone(&block.sample(rest), *q);
            // Wiped clean by the skin it went through, wet where it rests.
            let base = look::step(mouth + 8., mouth + 1., q.z);
            look::smear(&mut look, *q / 4.2, 161, 1.4 * base);
            bone.nodes.push(Node {
                rest,
                shift: Vec3::ZERO,
                normal: across * n.x + out * n.y + axis * n.z,
                colour: look.colour.extend(0.),
                uv: look.uv(*q),
                rough: look.rough,
                spec: look.spec(),
                tie: bytemuck::Zeroable::zeroed(),
                piece: 0,
                hold: Hold::Near,
                old: NEW,
            });
        }
        bone.faces = surface
            .faces
            .iter()
            .map(|&ids| Face { ids, old: NEW })
            .collect();
        Some(Self {
            entry,
            along: (axis + across * slope).normalize(),
            inward: -out,
            length: (to - from) * MM,
            width: (width * MM).clamp(0.004, 0.013),
            bone,
        })
    }

    /// Half the width of the hole that it tears.
    pub fn width(&self) -> f32 {
        self.width
    }

    /// The tear, as a cut along the limb on the outside of the bend.
    pub fn wound(&self, joint: usize) -> Wound {
        Wound {
            joint,
            entry: self.entry,
            along: self.along,
            inward: self.inward,
            length: self.length,
            depth: 0.014,
            through: Default::default(),
            area: Default::default(),
            time: -1.,
        }
    }
}
