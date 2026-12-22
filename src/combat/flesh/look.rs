//! What opened tissue looks like: colour, wetness and the small relief that
//! retraction and fat lobules leave. Distances in millimetres.
use super::field::Tissue;
use glam::{IVec3, Vec3, Vec4};

#[derive(Clone, Copy)]
pub(super) struct Look {
    pub colour: Vec3,
    pub rough: f32,
    /// Smooth noise that decides where blood lies in smears.
    pub blood: f32,
    /// How far this spot stands out into the opening.
    pub relief: f32,
    /// What the shader adds below the size of a face: threads of muscle at 1,
    /// the struts of spongy bone at -1.
    pub kind: f32,
}

impl Look {
    /// Texture coordinates of a point at `q` millimetres along its fibres, as
    /// shaders/flesh.glsl reads them. Exactly -2 would mean glass.
    pub fn uv(&self, q: Vec3) -> Vec4 {
        Vec4::new(q.x, q.y, -1. - 0.5 * self.kind, -400. - q.z)
    }

    /// The vertex has a slot for reflectance, which is the same on all opened
    /// tissue. It carries the smears instead, and the shader draws their edges.
    pub fn spec(&self) -> f32 {
        0.04 + 0.1 * self.blood
    }
}

/// A turn that keeps the lattice of the noise off the axes of the body, or it
/// would show in rows on a flat cut.
fn aslant(p: Vec3) -> Vec3 {
    Vec3::new(
        p.dot(Vec3::new(0.80, -0.36, 0.48)),
        p.dot(Vec3::new(0.60, 0.48, -0.64)),
        p.dot(Vec3::new(0., 0.80, 0.60)),
    )
}

pub(super) fn mix(a: f32, b: f32, t: f32) -> f32 {
    a + (b - a) * t
}

pub(super) fn step(a: f32, b: f32, x: f32) -> f32 {
    let t = ((x - a) / (b - a)).clamp(0., 1.);
    t * t * (3. - 2. * t)
}

fn hash(p: IVec3, salt: u32) -> u32 {
    let mut h = (p.x as u32)
        .wrapping_mul(0x8da6_b343)
        .wrapping_add((p.y as u32).wrapping_mul(0xd816_3841))
        .wrapping_add((p.z as u32).wrapping_mul(0xcb1a_b31f))
        .wrapping_add(salt.wrapping_mul(0x9e37_79b9));
    h ^= h >> 15;
    h = h.wrapping_mul(0x2c1b_3c6d);
    h ^= h >> 12;
    h = h.wrapping_mul(0x297a_2d39);
    h ^ (h >> 15)
}

pub(super) fn random(p: IVec3, salt: u32) -> f32 {
    (hash(p, salt) >> 8) as f32 / 16_777_216.
}

/// Smooth noise from 0 to 1 with a period of one.
pub(super) fn noise(p: Vec3, salt: u32) -> f32 {
    let base = p.floor();
    let f = p - base;
    let u = f * f * (3. - 2. * f);
    let base = base.as_ivec3();
    let mut sum = 0.;
    for k in 0..8 {
        let s = IVec3::new(k & 1, (k >> 1) & 1, k >> 2);
        let w = Vec3::select(s.cmpeq(IVec3::ONE), u, 1. - u).element_product();
        sum += w * random(base + s, salt);
    }
    sum
}

pub(super) fn cloudy(p: Vec3, salt: u32) -> f32 {
    (noise(p, salt) + 0.5 * noise(p * 2.03, salt + 1) + 0.25 * noise(p * 4.11, salt + 2)) / 1.75
}

/// Distance to the nearest cell centre, the margin to the next one, and a
/// random number for the cell.
pub(super) fn cells(p: Vec3, salt: u32) -> [f32; 3] {
    let p = aslant(p);
    let base = p.floor().as_ivec3();
    let mut best = [f32::MAX; 2];
    let mut owner = base;
    for z in -1..=1 {
        for y in -1..=1 {
            for x in -1..=1 {
                let c = base + IVec3::new(x, y, z);
                let jitter = Vec3::new(random(c, salt), random(c, salt + 7), random(c, salt + 13));
                let d = p.distance_squared(c.as_vec3() + 0.15 + 0.7 * jitter);
                if d < best[0] {
                    best = [d, best[0]];
                    owner = c;
                } else if d < best[1] {
                    best[1] = d;
                }
            }
        }
    }
    let [a, b] = best.map(f32::sqrt);
    [a, b - a, random(owner, salt + 29)]
}

/// One direction of fibres for each muscle on a cut surface, so that its
/// threads run on from face to face. shaders/flesh.glsl draws them.
pub(super) struct Threads([Vec3; 256]);

impl Threads {
    pub fn new(tissue: &[Tissue]) -> Self {
        let mut sum = [Vec3::ZERO; 256];
        for t in tissue {
            let s = &mut sum[Self::which(t)];
            *s += if t.grain.dot(*s) < 0. {
                -t.grain
            } else {
                t.grain
            };
        }
        sum[0] = Vec3::Z;
        Self(sum.map(|s| s.normalize_or(Vec3::Z)))
    }

    /// Fat and whatever lies on bone share one frame.
    fn which(t: &Tissue) -> usize {
        if t.flesh > -0.25 && t.bone < -1. {
            usize::from(t.name)
        } else {
            0
        }
    }

    /// A place in millimetres, with z along the fibres.
    pub fn place(&self, t: &Tissue, p: Vec3) -> Vec3 {
        let z = self.0[Self::which(t)];
        let x = z.any_orthonormal_vector();
        Vec3::new(p.dot(x), p.dot(z.cross(x)), p.dot(z))
    }
}

const DERMIS: Vec3 = Vec3::new(0.60, 0.36, 0.28);
const FAT: Vec3 = Vec3::new(0.80, 0.57, 0.24);
const FASCIA: Vec3 = Vec3::new(0.58, 0.42, 0.34);
const MUSCLE: Vec3 = Vec3::new(0.265, 0.070, 0.058);
const TENDON: Vec3 = Vec3::new(0.62, 0.55, 0.45);
pub(super) const CORTEX: Vec3 = Vec3::new(0.68, 0.56, 0.40);
const MARROW: Vec3 = Vec3::new(0.40, 0.13, 0.06);

/// One spot on a cut surface. `p` is its place in millimetres, `q` the same
/// along the fibres, `facing` how squarely the cut crosses them (1) or runs
/// along them (0).
pub(super) fn soft(t: &Tissue, p: Vec3, q: Vec3, facing: f32) -> Look {
    // Fat in lobules between fine walls.
    let [near, gap, tint] = cells(p / 2.7, 11);
    let wall = 1. - step(0.02, 0.16, gap);
    let mut colour = FAT * (0.84 + 0.26 * tint);
    colour = colour.lerp(FASCIA, 0.45 * wall);
    let mut relief = 0.55 * (0.62 - near) - 0.25 * wall;
    let mut rough = 0.34;
    let mut kind = 0.;
    // Muscle. The shader adds its bundles of threads.
    let muscle = step(-0.25, 0.25, t.flesh);
    if muscle > 0. {
        let long = Vec3::new(1., 1., 0.07);
        let [centre, margin, shade] = cells(q * long / 5.2, 31);
        let name = f32::from(t.name) / 255.;
        let mut red = MUSCLE * (0.80 + 0.28 * shade) * (0.86 + 0.28 * name);
        let belly = step(0.35, 0.75, t.tendon);
        red = red.lerp(TENDON * (0.86 + 0.2 * shade), belly);
        // Cut across, each muscle draws back by its own amount. Its middle
        // swells out again while its sheath holds the rim.
        let deep = t.flesh.max(0.);
        let back = mix(0.35, 0.5 + 1.7 * name, facing) * (1. - 0.8 * belly);
        let swell = mix(0.3, 1.9, facing) * (1. - (-deep / 2.4).exp()) * (1. - 0.7 * belly);
        let sag = 0.9 * facing * (cloudy(p / 8., 33) - 0.5);
        let bundle = 0.50 * (0.55 - centre) - 0.25 * (1. - step(0.02, 0.14, margin));
        relief = mix(
            relief,
            bundle + swell + sag - back.min(1.6 * deep + 0.2),
            muscle,
        );
        colour = colour.lerp(red, muscle);
        rough = mix(rough, 0.31, muscle);
        kind = muscle * (1. - 0.5 * belly);
    }
    // The white sheet around every muscle, a single one where two meet.
    let sheet = (1. - step(0.10, 0.42, (t.flesh + 0.12).abs())).max(t.seam);
    let sheet = sheet * step(0.8, 2., t.depth - 1.5);
    colour = colour.lerp(FASCIA * (0.80 + 0.3 * noise(p / 1.7, 3)), 0.62 * sheet);
    relief += 0.25 * sheet;
    if t.organ > -0.2 {
        let inside = step(-0.2, 0.3, t.organ);
        let (c, bumps) = match t.kind >> 2 {
            1 => (Vec3::new(0.42, 0.17, 0.15), 0.5),
            2 => (Vec3::new(0.55, 0.33, 0.28), 0.3),
            3 => (Vec3::new(0.16, 0.030, 0.022), 0.15),
            4 => (Vec3::new(0.24, 0.032, 0.026), 0.3),
            5 => (Vec3::new(0.52, 0.27, 0.20), 0.2),
            6 => (Vec3::new(0.63, 0.60, 0.53), 0.05),
            _ => (Vec3::new(0.40, 0.14, 0.11), 0.2),
        };
        colour = colour.lerp(c * (0.85 + 0.3 * noise(p / 2.2, 5)), inside);
        relief = mix(relief, bumps * (noise(p / 1.4, 6) - 0.5), inside);
        kind *= 1. - inside;
    }
    if t.tube > -0.25 {
        let inside = step(-0.25, 0.1, t.tube);
        let hollow = step(0.35, 0.8, t.tube);
        let rim = match t.kind & 3 {
            1 => Vec3::new(0.60, 0.33, 0.26),
            2 => Vec3::new(0.34, 0.13, 0.14),
            _ => Vec3::new(0.66, 0.56, 0.38),
        };
        let core = if t.kind & 3 == 3 {
            rim
        } else {
            Vec3::new(0.10, 0.004, 0.005)
        };
        colour = colour.lerp(rim.lerp(core, hollow), inside);
        let deep = if t.kind & 3 == 3 {
            0.6
        } else {
            -1.6 * hollow + 0.7 * (1. - hollow)
        };
        relief = mix(relief, deep, inside);
        kind *= 1. - inside;
    }
    // Skin is thicker on the back and scalp than here, but always pale.
    let hide = 1.75 + 0.35 * noise(p / 4., 9);
    let skin = 1. - step(hide - 0.3, hide + 0.25, t.depth);
    colour = colour.lerp(DERMIS * (0.88 + 0.22 * noise(p / 0.8, 10)), skin);
    relief = mix(relief, 0.12, skin);
    rough = mix(rough, 0.42, skin);
    let rim = 1. - step(0.12, 0.42, t.depth);
    colour = colour.lerp(Vec3::new(0.42, 0.17, 0.11), 0.6 * rim);
    Look {
        colour,
        rough,
        blood: 0.,
        relief,
        kind: kind * (1. - skin),
    }
}

/// Bone, either its own surface or a face that the blade made.
pub(super) fn bone(t: &Tissue, p: Vec3) -> Look {
    let wall = (f32::from(t.name) / 50.).clamp(1., 3.6);
    let grain = 0.90 + 0.18 * cloudy(p / Vec3::new(0.7, 0.7, 5.), 41);
    let mut colour = CORTEX * grain;
    // Small feeding holes and the thin red skin that covers bone.
    let [near, _, chance] = cells(p / 2.1, 43);
    let hole = (1. - step(0.05, 0.13, near)) * step(0.62, 0.7, chance);
    colour = colour.lerp(Vec3::new(0.28, 0.05, 0.035), 0.8 * hole);
    let film = step(0.45, 0.75, cloudy(p / 6., 47));
    let cut = step(0.25, 0.5, t.bone);
    colour = colour.lerp(Vec3::new(0.50, 0.23, 0.17), 0.55 * film * (1. - cut));
    // Spongy inside, where the shader draws the struts.
    let spongy = step(wall - 0.2, wall + 0.3, t.bone);
    let marrow = MARROW.lerp(CORTEX, 0.22 + 0.26 * noise(p / 3.1, 53));
    colour = colour.lerp(marrow, spongy);
    Look {
        colour,
        rough: 0.38,
        blood: 0.,
        relief: 0.,
        kind: -spongy,
    }
}

/// Blood that stays on a cut face: a thin wash with `more` where it gathers,
/// and smears. Those end in a clear edge, so the shader draws them.
pub(super) fn smear(look: &mut Look, p: Vec3, salt: u32, more: f32) {
    // Bend the noise, or its lattice would show along those edges.
    let bend = [4, 5, 6].map(|k| cloudy(p * 1.7 + k as f32 * 5.3, salt + k) - 0.5);
    look.blood = cloudy(aslant(p) + 1.5 * Vec3::from(bend), salt);
    wet(look, 0.10 + 0.22 * step(0.30, 0.55, look.blood) + more);
}

/// Cover a surface with a film of blood `depth` sixths of a millimetre thick.
/// It lets red through and hardly any green or blue.
pub(super) fn wet(look: &mut Look, depth: f32) {
    let through = (Vec3::new(-0.32, -3.4, -4.3) * depth.max(0.)).exp();
    let film = Vec3::new(0.086, 0.0030, 0.0032);
    look.colour = look.colour * through + film * (1. - through);
    let cover = 1. - (-2.2 * depth.max(0.)).exp();
    look.rough = mix(look.rough, 0.17, cover);
}
