//! A cut that bleeds. How fast comes from the skin, flesh and vessels the
//! edge went through. The blood gathers at the lowest part of the opening,
//! wets its lips, soaks the cloth that lies on them and runs away below.
use super::{
    carry::down,
    field::Field,
    run::Runs,
    seep::{Hang, Seep, drift},
    sheet::Cell,
};
use crate::{
    combat::{flesh::Lost, wound::Depths},
    people::{Rigid, joint},
};
use glam::{Vec3, Vec4};

/// Places along one cut where blood can leave it.
const OUTLETS: usize = 13;
/// Seconds between two rounds of pouring.
pub(super) const TURN: f32 = 1. / 15.;

/// What the blow did, in the bind space of the body.
#[derive(Clone, Copy)]
pub(super) struct Cut {
    pub actor: usize,
    pub joint: usize,
    pub entry: Vec3,
    pub along: Vec3,
    pub inward: Vec3,
    pub length: f32,
    pub depth: f32,
    /// Square metres parted in each tissue.
    pub area: Depths,
}

/// One of the sources: microlitres per second at first, and the seconds in
/// which clotting slows it to a third.
#[derive(Clone, Copy)]
struct Vein {
    rate: f32,
    clots: f32,
}

#[derive(Clone, Copy, Default)]
struct Outlet {
    s: f32,
    skin: Option<(Vec3, Vec3)>,
    /// Nearest point of each garment and how firmly it lies on the skin.
    cloth: [Option<(Vec3, f32)>; 2],
    ease: f32,
    held: f32,
}

pub(super) struct Wound {
    pub cut: Cut,
    pub age: f32,
    /// Start of the noise for everything this stroke marks.
    pub seed: f32,
    /// Drops that the stroke has thrown so far.
    pub thrown: usize,
    /// Unit direction across the opening, along the skin.
    across: Vec3,
    outlets: [Outlet; OUTLETS],
    count: usize,
    veins: [Vein; 2],
    vessel: Vein,
    /// Blood that the stroke itself brought out along the whole line, how
    /// much of it is still to come and all of it.
    first: [f32; 2],
    beat: f32,
    covered: bool,
    /// Middle of the stump and the way out of it, if it took a limb off.
    stump: Option<(Vec3, Vec3)>,
    /// It is on a part that has come off, where nothing presses blood out.
    pub dry: bool,
    /// Microlitres that have left it so far.
    pub spent: f64,
}

/// Both great vessels of a cut neck. His heart is empty after a few beats.
const NECK: Vein = Vein {
    rate: 14_000.,
    clots: 6.,
};

fn rates(cut: &Cut) -> ([Vein; 2], Vein) {
    // Microlitres per second for a metre of opened skin and for a square
    // metre of flesh or of vessels. A hand's breadth through skin and a thumb
    // deep in working muscle then loses about 100 millilitres in the first
    // minute. What the record does not name is fat and the sheets between
    // the muscles.
    let a = &cut.area;
    let named = a.cloth + a.skin + a.muscle + a.vessels + a.organs + a.bone;
    let fat = (0.6 * cut.length * cut.depth - named).max(0.);
    let skin = 2600. * cut.length;
    let deep = 760_000. * a.muscle + 200_000. * (a.organs + fat);
    let vessel = 2.0e7 * cut.area.vessels;
    (
        [
            Vein {
                rate: skin,
                clots: 45.,
            },
            Vein {
                rate: deep.min(4000.),
                clots: 90.,
            },
        ],
        Vein {
            rate: if vessel > 900. { vessel.min(5200.) } else { 0. },
            clots: 260.,
        },
    )
}

impl Wound {
    pub fn open(cut: Cut, field: &Field, seed: f32) -> Self {
        let across = cut.along.cross(cut.inward).normalize_or(Vec3::X);
        let coat = 4 * cut.actor;
        let count = ((cut.length / 0.009).ceil() as usize).clamp(3, OUTLETS);
        let gap = cut.length / count as f32;
        // The skin met by the plane of the cut at this place, or a garment
        // that lies outside it.
        let find = |coat: usize, s: f32, near: Vec3, reach: f32| {
            let p = near + cut.along * s;
            let sheet = &field.coats[coat].sheet;
            let mut best = (f32::INFINITY, None);
            sheet.near(p, reach, |_, _, c| {
                let d = c.point - p;
                let line = Vec3::new(d.dot(across), d.dot(cut.along), 0.35 * d.dot(cut.inward));
                let score = line.length_squared();
                if c.normal.dot(cut.inward) < 0.35 && score < best.0 {
                    best = (score, Some((c.point, c.normal)));
                }
            });
            best.1.filter(|_| best.0 < 1.6e-4)
        };
        let mut outlets = [Outlet::default(); OUTLETS];
        let mut covered = 0;
        for (i, o) in outlets[..count].iter_mut().enumerate() {
            // It wells up at a few places, and never at equal distances.
            let m = |per: f32| drift(cut.entry * 91. + Vec3::X * (i as f32 * per + seed));
            o.s = (i as f32 + 0.25 + 0.5 * m(1.7)) * gap - 0.5 * cut.length;
            o.ease = 0.02 + 2. * m(0.63).powi(4);
            o.skin = find(coat, o.s, cut.entry, 0.022);
            let from = o.skin.map_or(cut.entry, |p| p.0 - cut.along * o.s);
            for k in 0..2 {
                o.cloth[k] = find(coat + 1 + k, o.s, from, 0.04).map(|(p, _)| {
                    let gap = p.distance(from + cut.along * o.s);
                    (p, (1.12 - gap / 0.030).clamp(0.35, 1.))
                });
            }
            covered += usize::from(o.cloth.iter().any(Option::is_some));
        }
        let (veins, vessel) = rates(&cut);
        Self {
            first: [3400. * cut.length * (0.35 + 26. * cut.depth.min(0.025)); 2],
            covered: 2 * covered > count,
            cut,
            age: 0.,
            seed,
            thrown: 0,
            across,
            outlets,
            count,
            veins,
            vessel,
            beat: 0.,
            stump: None,
            dry: false,
            spent: 0.,
        }
    }

    /// The same stroke went on or came again. What bled so far still counts.
    /// Nothing is left to deepen once it has taken the limb off.
    pub fn deepen(&mut self, cut: Cut, field: &Field) {
        let new = Self::open(cut, field, self.seed);
        if self.stump.is_none() && new.severity() > self.severity() {
            self.become_one(new);
        }
    }

    fn become_one(&mut self, mut new: Self) {
        let [left, all] = self.first;
        new.first[0] = left + (new.first[1] - all).max(0.);
        new.first[1] = new.first[1].max(all);
        new.thrown = self.thrown;
        new.spent = self.spent;
        new.age = self.age;
        new.beat = self.beat;
        new.put(self.held());
        *self = new;
    }

    /// It has taken a limb off. From now on it bleeds along the rim of the
    /// stump, and what spurts comes out of its face.
    pub fn sever(&mut self, lost: &Lost, field: &Field) {
        let mut cut = self.cut;
        cut.entry = lost.rim(cut.entry);
        cut.inward = cut
            .inward
            .reject_from_normalized(lost.normal)
            .normalize_or(cut.inward);
        let along = lost.normal.cross(cut.inward).normalize_or(cut.along);
        cut.along = if along.dot(cut.along) < 0. {
            -along
        } else {
            along
        };
        let new = Self::open(cut, field, self.seed);
        if new.outlets[..new.count].iter().any(|o| o.skin.is_some()) {
            self.become_one(new);
        }
        let middle = cut.entry + cut.inward * (0.5 * cut.depth);
        self.stump = Some((middle - lost.normal * lost.past(middle), lost.normal));
        self.covered = false;
        if lost.moves(joint::NECK) {
            self.vessel = NECK;
        }
    }

    /// It bleeds only where the body still has skin. `off` says where that
    /// has come off with a limb.
    pub fn trim(&mut self, off: impl Fn(Vec3) -> bool) {
        let mut left = false;
        let mut gone = false;
        for o in &mut self.outlets[..self.count] {
            let Some((p, _)) = o.skin else { continue };
            if off(p) {
                (o.skin, o.cloth) = (None, [None; 2]);
                gone = true;
            } else {
                left = true;
            }
        }
        self.dry |= gone && !left;
    }

    /// Rate if nothing had clotted, to tell which of two is worse.
    fn severity(&self) -> f32 {
        self.veins.iter().map(|v| v.rate).sum::<f32>() + self.vessel.rate
    }

    pub fn spurts(&self) -> bool {
        self.vessel.rate > 600. && !self.covered
    }

    fn left(&self, v: &Vein) -> f32 {
        v.rate * (-self.age / v.clots).exp()
    }

    /// Out of a large vessel, which follows the heart.
    fn pulse(&self) -> f32 {
        self.left(&self.vessel) * (0.35 + 1.3 * (1. - self.beat).powi(3))
    }

    /// Microlitres per second now.
    pub fn flow(&self, pressure: f32) -> f32 {
        if self.dry {
            return 0.;
        }
        // A clean cut is white for an instant before it fills.
        let fill = ((self.age - 0.08) / 0.9).clamp(0., 1.);
        let steady: f32 = self.veins.iter().map(|v| self.left(v)).sum();
        let rate = (steady * fill * fill * (3. - 2. * fill) + self.pulse()) * pressure;
        if rate < 1.5 { 0. } else { rate }
    }

    /// Bleed for one turn. `place` is where the wounded part is now. What
    /// shoots out of a cut neck meanwhile is for the caller to throw.
    #[allow(clippy::too_many_arguments)]
    pub fn turn(
        &mut self,
        dt: f32,
        pressure: f32,
        place: Rigid,
        field: &mut Field,
        seep: &mut Seep,
        runs: &mut Runs,
        hang: Hang,
    ) -> f32 {
        let coat = 4 * self.cut.actor;
        self.age += dt;
        if self.dry {
            return 0.;
        }
        self.beat = (self.beat + dt * 1.75).fract();
        let first = self.first[0] * (dt / 0.35).min(1.);
        self.first[0] -= first;
        let more = self.flow(pressure) * dt;
        self.spent += f64::from(first + more);
        let neck = self.vessel.rate == NECK.rate && self.beat < 0.55;
        let jet = if neck {
            0.7 * self.pulse() * pressure * dt
        } else {
            0.
        };
        let jet = jet.min(more);
        let more = more - jet;
        let down = down(place);
        let slope = self.cut.along.dot(down);
        let outlets = &mut self.outlets[..self.count];
        // It drains from the lower end, a little more in some places.
        let end = 0.5 * self.cut.length * slope.abs();
        // A place where no skin was found, as where the edge ran on in the air,
        // gives nothing. Blood would have no way out of it.
        let bare = !outlets.iter().any(|o| o.skin.is_some());
        let open = |o: &Outlet| f32::from(bare || o.skin.is_some());
        let share =
            |o: &Outlet| open(o) * o.ease * (((o.s * slope - end) / 0.011).exp() + 0.012) + 1e-9;
        let total: f32 = outlets.iter().map(share).sum();
        let count: f32 = outlets.iter().map(open).sum();
        // The stroke itself wets the whole line, but it too wells up more
        // here than there.
        for o in outlets {
            o.held += (more + 0.7 * first) * share(o) / total + 0.3 * first * open(o) / count;
        }
        let side = self.across.dot(down);
        let low = self.across * if side < 0. { -1. } else { 1. };
        let (along, across, entry) = (self.cut.along, self.across, self.cut.entry);
        let mut wetted = Vec::new();
        for i in 0..self.count {
            let o = self.outlets[i];
            let mut held = o.held;
            // Less than this gathers first. The upper end of a cut that
            // drains downward then needs only a look now and then.
            if held < 0.35 {
                continue;
            }
            let gap = self.cut.length / self.count as f32;
            let half = 0.5 * self.cut.length;
            // An opening is widest in the middle and runs out at both ends.
            // Garments touch it here more than there.
            let seed = self.seed;
            let band = |wide: f32, loose: f32| {
                move |c: &Cell| -> f32 {
                    let r: Vec3 = c.point - entry;
                    let s: f32 = r.dot(along);
                    let open = (1. - (s / half) * (s / half)).max(0.).sqrt();
                    let near = drift(Vec3::new(s * 62., seed, loose * 9.));
                    let near = 1. + loose * (1.1 * near - 0.6);
                    let w: f32 = r.dot(across) / (wide * (0.25 + 0.75 * open) * near);
                    (1. - w * w).max(0.) * (1.5 - (s - o.s).abs() / gap).clamp(0., 1.)
                }
            };
            // The slit in an outer garment is wetted by the lips themselves,
            // and what its yarns cannot take at once runs down its front.
            for (k, share, wide, most) in [(1, 0.50, 0.0090f32, 1.10), (0, 1., 0.0095, 0.62)] {
                if let Some((p, firm)) = o.cloth[k] {
                    // The blade has just pressed the garments into the cut.
                    let give = held * share * firm.max(1. - self.age / 0.6);
                    if give > 0.01 {
                        let r = gap.max(1.5 * wide);
                        let shape = band(wide, 1.);
                        let rest = seep.pour(field, coat + 1 + k, p, r, give, most, hang, shape);
                        held -= give - rest;
                    }
                }
            }
            if let Some((p, n)) = o.skin {
                // The lips stay wet and slowly fill with clot.
                let deep = (0.16 + 0.018 * self.age).min(0.85);
                let film = held * if self.covered { 0.3 } else { 0.75 };
                let wide = 0.0012 + 0.0011 * drift(entry * 300. + Vec3::X * (o.s * 420.));
                let shape = band(wide, 0.);
                let rest = field.fill(coat, p, gap, film, deep, &mut wetted, shape);
                held -= film - rest;
                // What the opening cannot hold leaves over the lower lip.
                if held > 2.2 || held > 0.4 && self.age > 20. {
                    let edge = p + low * (0.0016 * side.abs().min(1.)) + along * (0.0016 * slope);
                    let (p, n) = field.coats[coat].sheet.settle(edge, n).unwrap_or((p, n));
                    runs.place(coat, p, n, held);
                    held = 0.;
                }
            }
            self.outlets[i].held = held;
        }
        jet
    }

    /// Blood that is still inside the opening.
    pub fn held(&self) -> f32 {
        self.outlets[..self.count].iter().map(|o| o.held).sum()
    }

    pub fn put(&mut self, volume: f32) {
        let share = volume / self.count as f32;
        for o in &mut self.outlets[..self.count] {
            o.held += share;
        }
    }

    /// Take up to `volume` out of the opening, for a spurt.
    pub fn draw(&mut self, volume: f32) -> f32 {
        let share = (volume / self.held().max(1e-6)).min(1.);
        self.outlets[..self.count]
            .iter_mut()
            .map(|o| {
                let v = o.held * share;
                o.held -= v;
                v
            })
            .sum()
    }

    /// Row for shaders that draw the inside of the opening.
    pub fn row(&self, pressure: f32) -> [Vec4; 4] {
        // It fills to the lips while it bleeds and stays clotted afterwards.
        let fill = (0.12 + 0.05 * self.age + 0.0006 * self.flow(pressure)).min(1.);
        [
            self.cut.entry.extend(1. + self.cut.actor as f32),
            self.cut.along.extend(self.cut.length),
            self.cut.inward.extend(self.cut.depth),
            Vec4::new(fill, self.age, self.flow(pressure), 0.),
        ]
    }

    /// Where a spurt leaves, and its direction, in the bind pose.
    pub fn mouth(&self) -> Option<(Vec3, Vec3)> {
        self.stump.or(self.outlets[self.count / 2].skin)
    }

    pub fn beats(&self) -> bool {
        self.beat < 1.75 * TURN
    }

    /// How hard the heart presses at this moment, from 1 down to nothing.
    pub fn push(&self) -> f32 {
        (1. - self.beat).powi(2)
    }
}
