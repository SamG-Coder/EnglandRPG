//! A flat cut right through a limb. Both ends get their true cross-section:
//! skin and muscle draw back from it, each by its own amount, and the bone
//! stands out between them.
use super::{
    field::{Block, Tissue},
    look,
    nets::{self, spread},
    patch::{Face, Kind, NEW, Node, Patch, Set},
    plane::{Outline, join},
    rig::{Chain, Hold},
    shell::Sheet,
};
use crate::people::{Walk, joint};
use glam::{IVec2, IVec3, Vec2, Vec3, Vec4};

const MM: f32 = 0.001;
/// How far along the limb the skin gives way.
pub(super) const REACH: f32 = 0.026;

/// How far from its cut edge a garment still moves.
fn drape(kind: Kind) -> f32 {
    if kind.tough() { 0.010 } else { 0.030 }
}

#[derive(Clone)]
pub(super) struct Sever {
    pub joint: usize,
    /// Larger faces than usual, where little room is left for them.
    pub coarse: f32,
    pub chain: Chain,
    pub origin: Vec3,
    /// Towards the part that comes away.
    pub normal: Vec3,
    u: Vec3,
    v: Vec3,
    /// Where the blade left the bone: towards the middle of him and back.
    exit: Vec3,
}

/// What a man has lost past a cut right through a limb. The blades, the blood
/// and the fight all ask here what is still on him, in the bind pose.
#[derive(Clone, Copy, Debug)]
pub(in crate::combat) struct Lost {
    chain: Chain,
    origin: Vec3,
    /// Towards the part that comes away.
    pub normal: Vec3,
}

impl Lost {
    #[cfg(test)]
    pub fn new(joint: usize, origin: Vec3, normal: Vec3) -> Self {
        let chain = Chain::of(joint).unwrap();
        Self {
            chain,
            origin,
            normal,
        }
    }

    /// Whether some of it may follow this joint. The pelvis also moves the
    /// top of both thighs.
    pub fn moves(&self, joint: usize) -> bool {
        let thigh = joint == joint::PELVIS && matches!(self.chain, Chain::Leg(_));
        thigh || Chain::of(joint) == Some(self.chain)
    }

    /// Whether this place went with it. `joint` finds what carries the place
    /// and is only asked past the cut.
    pub fn holds(&self, p: Vec3, joint: impl FnOnce() -> usize) -> bool {
        if self.past(p) <= 0. {
            return false;
        }
        let joint = joint();
        self.moves(joint) && (joint != joint::PELVIS || p.x * self.chain.side() > 0.)
    }

    /// Metres from the cut towards what came away.
    pub fn past(&self, p: Vec3) -> f32 {
        (p - self.origin).dot(self.normal)
    }

    /// The same place moved along the limb to the rim of the stump.
    pub fn rim(&self, p: Vec3) -> Vec3 {
        let way = self.chain.outward();
        p - way * ((self.past(p) + 0.003) / way.dot(self.normal).max(0.2))
    }

    /// Whether the hand that held the sword is part of it.
    pub fn armed(&self) -> bool {
        self.chain == Chain::Arm(0)
    }
}

impl Sever {
    /// `joint` is the bone that the plane goes through. A blade along a limb
    /// cannot take it off, so the plane turns until it does. A neck is cut
    /// between the shoulders and the jaw.
    pub fn new(joint: usize, origin: Vec3, normal: Vec3, walk: &Walk) -> Option<Self> {
        let chain = Chain::of(joint)?;
        let foot = |i: usize| joint::limb(i) + joint::FOOT;
        let away = match chain {
            Chain::Head => Vec3::Z,
            Chain::Leg(i) if joint >= foot(i) => Vec3::new(0., -1., -1.).normalize(),
            _ => Vec3::NEG_Z,
        };
        let normal = normal.normalize_or(away);
        let normal = normal * if normal.dot(away) < 0. { -1. } else { 1. };
        let (origin, normal) = if chain == Chain::Head {
            let slope = |v: f32| v / normal.z.max(0.2);
            let (x, y) = (slope(normal.x), slope(normal.y));
            let normal = Vec3::new(x.clamp(-0.08, 0.08), y.clamp(-0.62, -0.48), 1.).normalize();
            let middle = Vec3::new(0., 0.01, 0.);
            let high = origin.z + (origin - middle).truncate().dot(normal.truncate()) / normal.z;
            let neck = 1.508 + 0.85 * walk.stature;
            let high = high.clamp(neck + 0.002, neck + 0.016);
            (Vec3::new(middle.x, middle.y, high), normal)
        } else {
            // Close to the trunk the cut slants, so that it ends in the armpit
            // or the crotch. What would be too steep moves down the limb.
            const STEEP: f32 = 0.55;
            const BELOW: f32 = 0.003;
            let root = chain.root(walk.stature);
            let mut normal = normal;
            for way in (0..6).flat_map(|_| &root).map(|p| *p - origin) {
                let high = way.dot(normal) + BELOW;
                if high > 0. {
                    normal = (normal - way * (high / way.length_squared())).normalize_or(away);
                }
            }
            if normal.dot(away) < STEEP {
                let flat = normal.reject_from_normalized(away).normalize_or_zero();
                normal = away * STEEP + flat * (1. - STEEP * STEEP).sqrt();
            }
            let high = |p: &Vec3| (*p - origin).dot(normal) + BELOW;
            let high = root.iter().map(high).fold(0., f32::max);
            (origin + away * (high / normal.dot(away)), normal)
        };
        let u = Vec3::X.reject_from_normalized(normal).normalize_or(Vec3::Y);
        Some(Self {
            joint,
            coarse: 1.,
            chain,
            origin,
            normal,
            u,
            v: normal.cross(u),
            exit: Vec3::new(-origin.x.signum(), 0.8, 0.)
                .reject_from_normalized(normal)
                .normalize_or(u),
        })
    }

    pub fn lost(&self) -> Lost {
        Lost {
            chain: self.chain,
            origin: self.origin,
            normal: self.normal,
        }
    }

    pub fn height(&self, p: Vec3) -> f32 {
        (p - self.origin).dot(self.normal)
    }

    /// Measure from the middle of the limb, wherever the blow met its skin.
    pub fn centre(&mut self, middle: Vec3) {
        if self.chain != Chain::Head {
            self.origin = middle - self.normal * self.height(middle);
        }
    }

    /// Whether a point of the skin belongs to the limb that is cut.
    pub fn owns(&self, p: Vec3, walk: &Walk) -> bool {
        if self.chain == Chain::Head {
            let flat = (p - self.origin).reject_from_normalized(self.normal);
            return flat.length() < 0.15;
        }
        self.chain.holds(p, walk.stature)
    }

    /// Where points may have followed a joint past the plane. Quick to tell.
    /// A thigh listens to its shin from far above the knee.
    pub fn near(&self, p: Vec3) -> bool {
        let side = self.chain.side();
        self.height(p) > -0.34 && (side == 0. || p.x * side > -0.03)
    }

    /// How far the skin's edge draws back at a point of the plane.
    fn retreat(&self, p: Vec3) -> f32 {
        let q = (p - self.origin) / MM;
        0.0024 * (0.7 + 0.6 * look::noise(q / 11., 101) + 0.25 * look::noise(q / 3.1, 102))
    }

    fn shift(&self, p: Vec3, side: i8, kind: Kind) -> Vec3 {
        let h = self.height(p);
        let s = f32::from(side.signum());
        let flat = p - self.normal * h;
        let inward = (self.origin - flat).normalize_or_zero();
        match kind {
            Kind::Skin => {
                let fade = (1. - h.abs() / REACH).max(0.);
                let curl = (-(h / 0.0011).powi(2)).exp();
                self.normal * (s * self.retreat(flat) * fade * fade) + inward * (0.0005 * curl)
            }
            Kind::Cloth { over, .. } => {
                let reach = drape(kind);
                let fade = (1. - h.abs() / reach).max(0.);
                let q = (flat - self.origin) / MM;
                let salt = 111 + (over * 5000.) as u32 + u32::from(side > 0) * 7;
                let wave = look::noise(q / 9., salt) + 0.45 * look::noise(q / 2.6, salt + 1);
                let near = (-(h / 0.006).powi(2)).exp();
                // A sleeve hangs free of the arm and slides a little.
                let back = if side < 0 { 0.0035 } else { 0.0010 };
                let soft = if kind.tough() { 0.2 } else { 1. };
                (self.normal * (s * (back * fade * fade + 0.0022 * near * (wave - 0.5)))
                    - inward * (0.0013 * near * (0.4 + wave)))
                    * soft
            }
        }
    }

    /// How far a hair moves with the skin it stands in.
    pub fn hair(&self, root: Vec3) -> Vec3 {
        let h = self.height(root);
        if h.abs() >= REACH {
            return Vec3::ZERO;
        }
        self.shift(root, if h > 0. { 1 } else { -1 }, Kind::Skin)
    }

    /// Cut one surface in two. Returns the piece to lay back, the side of
    /// each node, and the cut edges before anything moved.
    pub fn apply(
        &self,
        sheet: &Sheet,
        kind: Kind,
        mine: impl Fn(u32, Vec3) -> bool + Sync,
    ) -> (Patch, Vec<i8>, Vec<[Vec3; 2]>) {
        let (reach, fine) = match kind {
            Kind::Skin => (REACH, 0.00056),
            Kind::Cloth { .. } => (drape(kind), 0.00085),
        };
        let mut patch = sheet.lift(|face, corners| {
            let h = corners.map(|p| self.height(p));
            h.iter().any(|h| *h < reach)
                && h.iter().any(|h| *h > -reach)
                && corners.iter().any(|&p| mine(face, p))
        });
        if patch.faces.is_empty() {
            return (patch, vec![], vec![]);
        }
        patch.refine(|p| {
            let h = self.height(p).abs();
            if h >= reach {
                f32::INFINITY
            } else {
                (self.coarse * (fine + 0.27 * h)).min(0.006)
            }
        });
        let mut side = patch.split(self.origin, self.normal, 0.12 * fine, |_| true);
        let rim = patch.rim(&side);
        let edge = patch.part(&mut side, |_| true);
        if kind != Kind::Skin {
            patch.shed(&side, &edge);
        }
        patch.displace(&side, |p, side| self.shift(p, side, kind));
        if let Kind::Cloth { thread, .. } = kind
            && thread > 0.
        {
            patch.fray(&mut side, &edge, thread);
        }
        (patch, side, rim)
    }

    pub fn flat(&self, p: Vec3) -> Vec2 {
        let q = p - self.origin;
        Vec2::new(q.dot(self.u), q.dot(self.v)) / MM
    }

    fn world(&self, q: Vec2) -> Vec3 {
        self.origin + (self.u * q.x + self.v * q.y) * MM
    }

    /// The outline of the skin in the plane, in millimetres.
    pub fn outline(&self, rim: &[[Vec3; 2]]) -> Option<Outline> {
        let area = |ring: &Vec<Vec2>| {
            let next = ring.iter().cycle().skip(1);
            0.5 * ring
                .iter()
                .zip(next)
                .map(|(a, b)| a.perp_dot(*b))
                .sum::<f32>()
        };
        let mut loops: Vec<Vec<Vec2>> = join(rim)
            .into_iter()
            .map(|ring| ring.into_iter().map(|p| self.flat(p)).collect())
            .collect();
        loops.retain(|r| area(r).abs() > 6.);
        (!loops.is_empty()).then(|| Outline::new(loops))
    }

    /// Everything the section can show, in the bind pose.
    pub fn bounds(&self, outline: &Outline) -> [Vec3; 2] {
        let mut lo = Vec3::INFINITY;
        let mut hi = Vec3::NEG_INFINITY;
        for q in outline.loops.iter().flatten() {
            for z in [-0.012, 0.012] {
                let p = self.world(*q) + self.normal * z;
                lo = lo.min(p);
                hi = hi.max(p);
            }
        }
        [lo - 0.002, hi + 0.002]
    }

    /// What the blade went through, at each point of the section.
    pub fn face(&self, fill: &Fill, block: &Block) -> Vec<Spot> {
        let mut tissue = vec![Tissue::AIR; fill.points.len()];
        spread(&mut tissue, 0, &|i| {
            block.packed(self.world(fill.points[i]))
        });
        let threads = look::Threads::new(&tissue);
        let make = |i: usize| {
            let mm = (self.world(fill.points[i]) - self.origin) / MM;
            let tissue = tissue[i];
            let thread = threads.place(&tissue, mm);
            let facing = tissue.grain.dot(self.normal).abs();
            Spot {
                tissue,
                look: look::soft(&tissue, mm, thread, facing),
                thread,
            }
        };
        let mut spots = vec![make(0); fill.points.len()];
        spread(&mut spots, 0, &make);
        spots
    }

    /// Soft tissue across the whole section, seen from one side. `side` is
    /// -1 for what stays on the man, and `bone` stands out of it there.
    pub fn cap(
        &self,
        outline: &Outline,
        fill: &Fill,
        spots: &[Spot],
        side: i8,
        bone: &Patch,
    ) -> Patch {
        let out = self.normal * -f32::from(side);
        let blank = Node {
            rest: Vec3::ZERO,
            shift: Vec3::ZERO,
            normal: out,
            colour: Vec4::ZERO,
            uv: Vec4::ZERO,
            rough: 0.,
            spec: 0.,
            tie: bytemuck::Zeroable::zeroed(),
            piece: 0,
            hold: Hold::Soft,
            old: NEW,
        };
        let edge: usize = outline.loops.iter().map(Vec::len).sum();
        let cell = |q: Vec2| q.round().as_ivec2();
        let covered: Set<IVec2> = bone.nodes.iter().map(|n| cell(self.flat(n.rest))).collect();
        let make = |i: usize| {
            let q = fill.points[i];
            let rest = self.world(q);
            let skin = self.shift(rest, side, Kind::Skin);
            let margin = if i < edge { 0. } else { outline.margin(q, 3.) };
            let inside = look::step(0., 1.7, margin);
            let Spot {
                tissue,
                mut look,
                thread,
            } = spots[i];
            let mm = (rest - self.origin) / MM + self.normal * (if side < 0 { 60. } else { 0. });
            // Whole muscles let go of their other end and draw back far.
            let deep = look::mix(1., 1.9, look::step(-0.2, 1.2, tissue.flesh));
            // Below a bone the section has to stay out of its broken end.
            let bone = if covered.contains(&cell(q)) {
                tissue.bone
            } else {
                0.
            };
            let under = 7.5 * look::step(0.3, 1.4, bone);
            let back = ((0.9 - deep * look.relief).clamp(-2.2, 8.) + under) * MM;
            // Blood stands in the groove around each muscle.
            let groove = look::step(1.5, 0.3, tissue.flesh) * look::step(-0.5, 0., tissue.flesh);
            let pool = groove * look::step(1.4, 3., back / MM);
            look::smear(&mut look, mm / 6.5, 121, 1.6 * pool);
            Node {
                rest,
                shift: skin.lerp(-out * back, inside),
                colour: look.colour.extend(0.),
                uv: look.uv(thread),
                rough: look.rough,
                spec: look.spec(),
                ..blank
            }
        };
        let mut patch = Patch {
            nodes: vec![blank; fill.points.len()],
            ..Default::default()
        };
        spread(&mut patch.nodes, 0, &make);
        patch.faces = fill
            .faces
            .iter()
            .map(|&[a, b, c]| Face {
                ids: if side < 0 { [a, b, c] } else { [a, c, b] },
                old: NEW,
            })
            .collect();
        super::cut::smooth(&mut patch);
        patch
    }

    /// The end of each bone, standing out of the soft tissue.
    pub fn bone(&self, outline: &Outline, side: i8, block: &Block) -> Patch {
        const DEEP: f32 = 9.;
        let out = self.normal * -f32::from(side);
        let (x, y) = (self.u, out.cross(self.u));
        let place = |q: Vec3| self.origin + (x * q.x + y * q.y + out * q.z) * MM;
        let mut patch = Patch::default();
        let shafts = block.shafts(outline.low, outline.high, |q| self.world(q));
        if shafts.is_empty() {
            return patch;
        }
        // A thigh or a foot shows far more bone than a wrist, from further off.
        let area: f32 = shafts.iter().map(|s| s.radius * s.radius).sum();
        let pitch = 0.45 * (area / 111.).sqrt().clamp(1., 1.4) * self.coarse;
        // The same plane seen from the other end is a mirror image.
        let turned = |q: Vec2| {
            let p = self.world(q) - self.origin;
            Vec2::new(p.dot(x), p.dot(y)) / MM
        };
        let shafts: Vec<(Vec2, f32)> = shafts
            .iter()
            .map(|s| (turned(s.middle), s.radius))
            .collect();
        let corners = shafts.iter().map(|s| (s.0 - 1.7 * s.1, s.0 + 1.7 * s.1));
        let (lo, hi) = corners.fold((Vec2::INFINITY, Vec2::NEG_INFINITY), |(lo, hi), (a, b)| {
            (lo.min(a), hi.max(b))
        });
        let low = (lo - 2.5).extend(-DEEP);
        let span = (hi + 2.5).extend(6.) - low;
        let exit = Vec2::new(self.exit.dot(x), self.exit.dot(y));
        let solid = |q: Vec3| {
            // Only the skin of the bone near the break needs any detail.
            let bone = block.bone(place(q));
            if bone < -0.6 || q.z < -7.2 {
                return bone;
            }
            let flat = q.truncate();
            let from = |s: &(Vec2, f32)| flat.distance(s.0) - s.1;
            let (middle, radius) = shafts
                .iter()
                .copied()
                .min_by(|a, b| from(a).total_cmp(&from(b)))
                .unwrap_or_default();
            // The blade leaves a smooth face. The last of a shaft snaps: a
            // ragged spur stays on the man, and the part lacks it.
            let past = (flat - middle).dot(exit) / radius.max(1.);
            let snap = look::step(0.38, 0.62, past + 0.5 * (look::noise(q / 3.7, 135) - 0.5));
            let long = Vec3::new(1., 1., 0.22);
            let ragged = 0.6
                + 3.4 * look::noise(q * long / 2.3, 137)
                + 1.2 * look::noise(q * long / 0.9, 138);
            let face = 0.18 * (look::noise(q / 3.4, 131) - 0.5) - 0.1;
            let face = face - f32::from(side) * snap * ragged;
            // One or two chips along the rim.
            let chip = look::step(0.70, 0.84, look::noise(q * long / 6.8, 133));
            let rim = look::step(2.4, 0.3, bone);
            bone.min(face - 1.1 * chip * rim - q.z)
        };
        let mut surface = nets::extract(
            low,
            pitch,
            (span / pitch).ceil().as_ivec3() + IVec3::ONE,
            solid,
            |q| q.z > 1. - DEEP,
        );
        // A sliver that ends before it reaches the limb would float.
        surface.keep(|q| q.z < 2. - DEEP);
        for (q, n) in surface.points.iter().zip(&surface.normals) {
            let rest = place(*q);
            let mm = (rest - self.origin) / MM;
            let mut look = look::bone(&block.sample(rest), mm);
            let base = look::step(-1.5, -4.5, q.z + 1.5 * (look::noise(mm / 1.9, 143) - 0.5));
            look::smear(&mut look, mm / 5., 141, 1.2 * base);
            patch.nodes.push(Node {
                rest,
                shift: Vec3::ZERO,
                normal: x * n.x + y * n.y + out * n.z,
                colour: look.colour.extend(0.),
                uv: look.uv(mm),
                rough: look.rough,
                spec: look.spec(),
                tie: bytemuck::Zeroable::zeroed(),
                piece: 0,
                hold: Hold::Soft,
                old: NEW,
            });
        }
        patch
            .faces
            .extend(surface.faces.iter().map(|&ids| Face { ids, old: NEW }));
        patch
    }
}

/// One point of the section, the same for both ends.
#[derive(Clone, Copy)]
pub(super) struct Spot {
    tissue: Tissue,
    look: look::Look,
    thread: Vec3,
}

/// Triangles across the section, shared by both ends.
pub(super) struct Fill {
    pub points: Vec<Vec2>,
    pub faces: Vec<[u32; 3]>,
}

impl Fill {
    pub fn new(outline: &Outline, coarse: f32) -> Self {
        // About the same number of faces for a wrist and a thigh.
        let pitch = (outline.area() / 13_000.).sqrt().clamp(0.55, 1.1) * coarse;
        let (points, faces) = outline.fill(pitch);
        Self { points, faces }
    }
}
