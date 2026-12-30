//! What lies under other clothes. Every garment keeps its distance from the
//! body by itself and knows nothing of the others, so where an armpit folds or
//! an arm goes up one can come through the one above it. Nobody ever sees what
//! lies deep under another one. That stays out of the picture for as long as
//! it is covered (scene/resident/layers.rs). Between there and the edge, where
//! one can look in, his trunk and his arms draw in a little. All of one place
//! goes the same way, so that nothing tears. Near his wrists they stay as they
//! are, for a sleeve slides back from there.
use super::{Region, Walk, binding::Weights, joint, weights, work::part};
use glam::{IVec3, Vec3};

/// Cells of the bind pose, in metres.
const STEP: f32 = 0.008;
const SIZE: IVec3 = IVec3::new(128, 80, 96);
const ORIGIN: IVec3 = IVec3::new(-64, -40, 104);
/// How far one looks for the next layer, from his skin straight out and from a
/// garment to either side. A shirt hangs loose round the body.
const LOOKS: [f32; 2] = [0.160, 0.060];
/// Where the directions of all that goes through a cell cancel out to less than
/// this, two walls of a fold lie against each other in it.
const FOLD: f32 = 0.5;
/// Cells from the edge of the upper one to where the lower one begins to draw
/// in, and to where it does so as far as it can.
const EDGE: [f32; 2] = [2., 9.];
/// The neck, the sleeves and the hem of anything are larger than so many
/// cells. A few that face nothing lie in a fold.
const OPENING: usize = 60;
/// That is so many metres, for his skin and for a garment.
const GIVES: [f32; 2] = [0.020, 0.025];
/// The same from his wrist and from his waist upwards, in metres.
const ARMS: [f32; 2] = [0.06, 0.15];
const WAIST: [f32; 2] = [0.03, 0.13];
/// So many cells from the edge nobody sees the lower one any more. Through the
/// neck of a shirt one sees more of his skin.
const DEEP: [u8; 2] = [14, 7];
/// Skirts are open below, and sleeves at the hand. From here on upwards nobody
/// looks in: for his skin and for his clothes this height at his hips, and so
/// far above his wrist, for a fist goes ahead of its sleeve when he strikes.
/// Nor does anybody unless he is as close to the middle of his neck, which lies
/// that far above his shoulders.
const HIPS: [f32; 2] = [0.935, 0.84];
const HAND: [f32; 2] = [0.20, 0.10];
const NECK: [f32; 2] = [0.13, 0.09];
/// The hem of a skirt that hides everything lies lower than this, and it does
/// so up to this height.
const ANKLES: f32 = 0.30;
const BREAST: f32 = 1.15;
/// The neck of a woman's kirtle is so wide that her smock shows all round it.
/// This near to its edge the smock stays, and from there on it draws in more
/// and more, in metres.
const BRIM: [f32; 2] = [0.03, 0.10];
/// Directions in which the edge of a neck is looked up.
const SIDES: usize = 48;
/// So far to either side one can look in through the slit.
const SLIT: f32 = 0.035;
/// How much of the way to the bones is free for it.
const ROOM: f32 = 0.6;
/// How often neighbours level out what they do.
const LEVELS: usize = 8;
/// A step in the word that holds a way, in metres. shaders/articulate.comp has
/// the same one.
const FINE: f32 = 1e-4;

/// The cells that a surface goes through, in the order in which it does.
struct Cells {
    number: Vec<u32>,
    all: Vec<IVec3>,
}

fn cell(p: Vec3) -> IVec3 {
    (p / STEP).floor().as_ivec3() - ORIGIN
}

impl Cells {
    fn of(points: impl Iterator<Item = Vec3>) -> Self {
        let mut it = Self {
            number: vec![0; SIZE.element_product() as usize],
            all: vec![],
        };
        for at in points.map(cell) {
            if let Some(place) = Self::place(at)
                && it.number[place] == 0
            {
                it.all.push(at);
                it.number[place] = it.all.len() as u32;
            }
        }
        it
    }

    fn place(at: IVec3) -> Option<usize> {
        let within = at.cmpge(IVec3::ZERO).all() && at.cmplt(SIZE).all();
        within.then(|| ((at.z * SIZE.y + at.y) * SIZE.x + at.x) as usize)
    }

    /// The number of this cell, if the surface goes through it.
    fn get(&self, at: IVec3) -> Option<usize> {
        let number = self.number[Self::place(at)?] as usize;
        number.checked_sub(1)
    }

    /// Whether it goes through this cell or one that shares a face with it. A
    /// straight line can slip through between two cells that share an edge.
    fn is_at(&self, at: IVec3) -> bool {
        let sides = [IVec3::ZERO, IVec3::X, IVec3::Y, IVec3::Z];
        (sides.iter()).any(|way| self.get(at + way).or(self.get(at - way)).is_some())
    }

    /// The cells round this one, and itself.
    fn round(&self, i: usize) -> impl Iterator<Item = usize> {
        let at = self.all[i];
        let ways = (0..27).map(|k| IVec3::new(k % 3, k / 3 % 3, k / 9) - 1);
        ways.filter_map(move |way| self.get(at + way))
    }

    /// Those of the marked cells that lie together with enough others.
    fn openings(&self, mut open: Vec<bool>) -> Vec<usize> {
        let mut all = vec![];
        for from in 0..open.len() {
            let start = all.len();
            if std::mem::take(&mut open[from]) {
                all.push(from);
            }
            let mut k = start;
            while let Some(&i) = all.get(k) {
                all.extend(self.round(i).filter(|to| std::mem::take(&mut open[*to])));
                k += 1;
            }
            if all.len() - start < OPENING {
                all.truncate(start);
            }
        }
        all
    }

    /// Steps along the surface from the nearest of these cells, up to `most`.
    fn away(&self, from: Vec<usize>, most: u8) -> Vec<u8> {
        let mut far = vec![most; self.all.len()];
        from.iter().for_each(|&i| far[i] = 0);
        let mut now = from;
        for n in 1..most {
            let mut next = vec![];
            for i in now {
                for to in self.round(i) {
                    if far[to] > n {
                        far[to] = n;
                        next.push(to);
                    }
                }
            }
            now = next;
        }
        far
    }
}

/// Where a place can go.
struct Inwards {
    /// To the bones inside of it, a metre long at the most, and shorter where
    /// his arm goes over into his trunk.
    way: Vec3,
    /// How far away they are.
    room: f32,
    /// How much of its depth it may go there.
    share: f32,
}

fn inwards(p: Vec3, walk: &Walk) -> Inwards {
    let h = walk.stature;
    let arm @ [shoulder, _, wrist] = walk.right_arm();
    let side = Vec3::new(if p.x > 0. { -1. } else { 1. }, 1., 1.);
    let own = p * side;
    let bone = |ends: &[Vec3]| {
        let along = ends[1] - ends[0];
        let t = (own - ends[0]).dot(along) / along.length_squared();
        ends[0] + along * t.clamp(0., 1.) - own
    };
    let [upper, lower] = [bone(&arm[..2]), bone(&arm[1..])];
    let to_arm = if upper.length() < lower.length() {
        upper
    } else {
        lower
    } * side;
    let to_spine = Vec3::new(0., 0.015, p.z.min(shoulder.z - 0.03)) - p;

    let limb = joint::limb(usize::from(p.x > 0.));
    let (mut arm, mut trunk) = (0., 0.);
    let own = weights(p, walk, Region::Body, None);
    let [a, b] = own.weight.map(|w| f32::from(w) / 65535.);
    for (k, w) in own.joint.into_iter().zip([a, b, 1. - a - b]) {
        match usize::from(k) {
            k if k == limb + joint::ARM || k == limb + joint::FOREARM => arm += w,
            // The collarbone is a part of the trunk here.
            k if k == limb || k == joint::WAIST || k == joint::CHEST => trunk += w,
            _ => {}
        }
    }
    let arm = arm * part(ARMS[0], ARMS[1], p.z - wrist.z);
    let trunk = trunk * part(WAIST[0], WAIST[1], p.z - (0.965 + 0.69 * h));
    let all = (arm + trunk).max(1e-6);
    let [a, b] = [to_arm, to_spine].map(Vec3::normalize_or_zero);
    Inwards {
        way: (a * arm + b * trunk) / all,
        room: (to_arm.length() * arm + to_spine.length() * trunk) / all,
        share: all.min(1.),
    }
}

/// A point of a surface, and its normal.
pub(crate) type Place = [Vec3; 2];

/// How a surface lies under others.
struct Covered {
    own: Cells,
    /// The middle of what goes through each cell.
    middle: Vec<Vec3>,
    /// Steps from there to where one can see it.
    far: Vec<u8>,
}

impl Covered {
    fn new(points: &[Place], upper: &[Vec<Place>], cloth: bool, most: u8) -> Self {
        let upper: Vec<_> = (upper.iter())
            .map(|it| Cells::of(it.iter().map(|[p, _]| *p)))
            .collect();
        let own = Cells::of(points.iter().map(|[p, _]| *p));
        // The line across the surface, for his skin the way out. Both sides of
        // a cloth have the same one.
        let mut middle = vec![(Vec3::ZERO, 0., Vec3::ZERO); own.all.len()];
        for [p, n] in points {
            if let Some(i) = own.get(cell(*p)) {
                let (sum, count, across) = &mut middle[i];
                *sum += *p;
                *count += 1.;
                *across += if cloth && across.dot(*n) < 0. {
                    -*n
                } else {
                    *n
                };
            }
        }
        let steps = (LOOKS[usize::from(cloth)] / (0.6 * STEP)) as i32;
        let covered = |p: Vec3, across: Vec3| {
            upper.iter().all(|it| {
                (0..=steps).any(|k| {
                    let far = across * (0.6 * STEP * k as f32);
                    // In his armpit his skin faces himself.
                    let own = || k > 3 && own.is_at(cell(p + far));
                    let below = || it.is_at(cell(p - far));
                    it.is_at(cell(p + far)) || if cloth { below() } else { own() }
                })
            })
        };
        let all: Vec<_> = (middle.into_iter())
            .map(|(sum, count, across)| {
                let p = sum / count;
                // Skin on skin covers itself, and no line leads out of there.
                let fold = !cloth && across.length() < FOLD * count;
                (p, fold || covered(p, across.normalize_or_zero()))
            })
            .collect();
        let open = own.openings(all.iter().map(|(_, covered)| !covered).collect());
        let far = own.away(open, most);
        let middle = all.into_iter().map(|(p, _)| p).collect();
        Self { own, middle, far }
    }
}

/// The middle of his neck, where one looks in from above.
pub(super) fn neck(walk: &Walk) -> Vec3 {
    let [shoulder, ..] = walk.right_arm();
    Vec3::new(0., shoulder.y, shoulder.z + NECK[1])
}

/// Whether one of these garments hides the legs down to the ankles.
fn long(upper: &[Vec<Place>]) -> bool {
    upper.iter().flatten().any(|[p, _]| p.z < ANKLES)
}

/// The direction of a place seen from the middle of the neck.
fn side(p: Vec3, neck: Vec3) -> usize {
    let turn = (p.y - neck.y).atan2(p.x - neck.x) / std::f32::consts::TAU;
    (turn.rem_euclid(1.) * SIDES as f32) as usize % SIDES
}

/// The edge of the neck of a garment, its highest place in each direction.
fn brim(garment: &[Place], neck: Vec3) -> [Vec3; SIDES] {
    let mut all = [Vec3::NEG_INFINITY; SIDES];
    for [p, _] in garment {
        let top = &mut all[side(*p, neck)];
        if p.z > top.z {
            *top = *p;
        }
    }
    all
}

/// The part of these three weights that such joints have.
fn share(moves: &Weights, own: impl Fn(usize) -> bool) -> f32 {
    let [a, b] = moves.weight.map(|w| f32::from(w) / 65535.);
    (moves.joint.into_iter().zip([a, b, 1. - a - b]))
        .filter(|(k, _)| own(usize::from(*k)))
        .map(|(_, w)| w)
        .sum()
}

fn arm(p: Vec3, moves: &Weights) -> f32 {
    let limb = joint::limb(usize::from(p.x > 0.));
    share(moves, |k| {
        (limb + joint::ARM..=limb + joint::HAND).contains(&k)
    })
}

/// Nobody looks up below a skirt that reaches the ankles, however long her
/// steps are. Of what she wears under it only the sleeves show, and what lies
/// above the breast. Behind the slit at her neck it has to stay, and of the
/// others nothing is said here.
pub(crate) fn skirted(points: &[Place], upper: &[Vec<Place>], walk: &Walk) -> Vec<Option<bool>> {
    let long = long(upper);
    let breast = BREAST + 0.75 * walk.stature;
    let below = |[p, _]: &Place| {
        let slit = p.x.abs() < SLIT && p.y < 0. && p.z >= breast;
        let under = p.z < breast && arm(*p, &weights(*p, walk, Region::Body, None)) <= 0.5;
        (long && (slit || under)).then_some(under)
    };
    points.iter().map(below).collect()
}

/// Which of these points of his skin or of a garment lie so deep under all the
/// `upper` ones that nobody sees them there.
pub(crate) fn deep(points: &[Place], upper: &[Vec<Place>], cloth: bool, walk: &Walk) -> Vec<bool> {
    let most = DEEP[usize::from(cloth)];
    let [hips, hand] = [HIPS, HAND].map(|it| it[usize::from(cloth)]);
    let Covered { own, far, .. } = Covered::new(points, upper, cloth, most);
    let ([.., wrist], neck) = (walk.right_arm(), neck(walk));
    let hidden = |[p, _]: &Place| {
        let moves = weights(*p, walk, Region::Body, None);
        let head = share(&moves, |k| k == joint::NECK || joint::FACE.contains(&k));
        let above = if arm(*p, &moves) > 0.5 {
            wrist.z + hand
        } else {
            hips + 0.69 * walk.stature
        };
        head == 0.
            && p.z > above
            && p.distance(neck) > NECK[0]
            && own.get(cell(*p)).is_some_and(|i| far[i] >= most)
    };
    points.iter().map(hidden).collect()
}

/// How far each of these points draws in where all the `upper` surfaces cover
/// it.
pub(crate) fn ways(points: &[Place], upper: &[Vec<Place>], cloth: bool, walk: &Walk) -> Vec<Vec3> {
    let (most, neck) = (GIVES[usize::from(cloth)], neck(walk));
    let Covered { own, middle, far } = Covered::new(points, upper, cloth, EDGE[1] as u8 + 1);
    let brims: Vec<_> = if cloth && long(upper) {
        upper.iter().map(|it| brim(it, neck)).collect()
    } else {
        vec![]
    };
    let shows = |p: Vec3| {
        (brims.iter())
            .map(|it| part(BRIM[0], BRIM[1], p.distance(it[side(p, neck)])))
            .fold(1., f32::min)
    };
    let mut ways: Vec<Vec3> = (middle.into_iter().zip(far))
        .map(|(p, far)| {
            // In an armpit the bones pull it both ways, and it stays.
            let Inwards { way, room, share } = inwards(p, walk);
            let share = share * part(NECK[0] - 0.03, NECK[0] + 0.05, p.distance(neck)) * shows(p);
            way * share * most.min(ROOM * room) * part(EDGE[0], EDGE[1], far.into())
        })
        .collect();
    for _ in 0..LEVELS {
        let level = |i: usize| {
            let (sum, n) =
                (own.round(i)).fold((Vec3::ZERO, 0.), |(sum, n), k| (sum + ways[k], n + 1.));
            sum / n
        };
        ways = (0..ways.len()).map(level).collect();
    }
    let between = |[p, _]: &Place| {
        // From the middles of the eight cells round it, as far as there are any.
        let at = p / STEP - 0.5;
        let (low, t) = (at.floor(), at.fract_gl());
        let (mut sum, mut all) = (Vec3::ZERO, 0.);
        for k in 0..8 {
            let corner = IVec3::new(k & 1, k >> 1 & 1, k >> 2);
            let near = Vec3::select(corner.cmpeq(IVec3::ONE), t, 1. - t).element_product();
            if let Some(i) = own.get(low.as_ivec3() - ORIGIN + corner) {
                (sum, all) = (sum + ways[i] * near, all + near);
            }
        }
        if all > 0. { sum / all } else { Vec3::ZERO }
    };
    points.iter().map(between).collect()
}

/// Parts of a turn round his waist in which what goes round it is drawn tight by
/// itself.
const TURNS: usize = 72;
/// How high a belt is, and how far below the upper edge of his linen that
/// begins to close in.
const BELT: f32 = 0.032;
const HEM: f32 = 0.11;
/// How far from his skin the linen and the belt over it lie then.
const TOUCH: [f32; 2] = [0.002, 0.006];

/// What closes in on his waist where he wears no shirt.
#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum Round {
    /// The upper edge of the linen. Further down it stays as it is.
    Linen,
    /// The belt with all that hangs on it.
    Belt,
}

/// How far each of these points goes towards the middle of his waist when the
/// `ring` lies on his `skin` and not on the shirt for which it was made.
pub(crate) fn tight(points: &[Place], ring: &[Place], skin: &[Place], what: Round) -> Vec<Vec3> {
    if ring.is_empty() {
        return vec![Vec3::ZERO; points.len()];
    }
    let highest = ring.iter().map(|it| it[0].z).fold(f32::MIN, f32::max);
    let upper = || ring.iter().map(|it| it[0]).filter(|p| p.z > highest - HEM);
    let middle = upper().sum::<Vec3>().truncate() / upper().count() as f32;
    let polar = |p: Vec3| {
        let from = p.truncate() - middle;
        let turn = from.y.atan2(from.x) / std::f32::consts::TAU + 1.;
        ((turn * TURNS as f32) as usize % TURNS, from)
    };
    let mut top = [f32::MIN; TURNS];
    for p in upper() {
        let (k, _) = polar(p);
        top[k] = top[k].max(p.z);
    }
    let mut inner = [f32::MAX; TURNS];
    for p in upper() {
        let (k, from) = polar(p);
        if p.z > top[k] - BELT {
            inner[k] = inner[k].min(from.length());
        }
    }
    let mut body = [0f32; TURNS];
    for [p, n] in skin {
        let (k, from) = polar(*p);
        // His arm hangs beside it and looks at it.
        let own = n.truncate().dot(from.normalize_or_zero()) > 0.3;
        if own && (top[k] - BELT..top[k]).contains(&p.z) && from.length() < inner[k] {
            body[k] = body[k].max(from.length());
        }
    }
    let touch = TOUCH[usize::from(what == Round::Belt)];
    let gaps: [f32; TURNS] = std::array::from_fn(|k| {
        if inner[k] < f32::MAX && body[k] > 0. {
            (inner[k] - body[k] - touch).max(0.)
        } else {
            0.
        }
    });
    // Leather and linen bend softly, and nowhere they go into him.
    let near = |k: usize, by: usize| (k + TURNS + by - 2) % TURNS;
    let least: [f32; TURNS] =
        std::array::from_fn(|k| (1..4).map(|by| gaps[near(k, by)]).fold(f32::MAX, f32::min));
    let soft: [f32; TURNS] =
        std::array::from_fn(|k| (0..5).map(|by| least[near(k, by)]).sum::<f32>() / 5.);
    let way = |p: Vec3| {
        let (_, from) = polar(p);
        let turn = from.y.atan2(from.x) / std::f32::consts::TAU + 1.;
        let x = turn * TURNS as f32 - 0.5;
        let (k, t) = (x.floor() as usize, x.fract());
        let (a, b) = (k % TURNS, (k + 1) % TURNS);
        let gap = soft[a] * (1. - t) + soft[b] * t;
        let share = match what {
            Round::Belt => 1.,
            Round::Linen => part(HEM, 0.4 * BELT, top[a].max(top[b]) - p.z),
        };
        (-from.normalize_or_zero() * gap * share).extend(0.)
    };
    points.iter().map(|it| way(it[0])).collect()
}

/// Such a way in one word.
pub(crate) fn word(way: Vec3) -> u32 {
    let [x, y, z] = (way / FINE)
        .round()
        .clamp(Vec3::splat(-511.), Vec3::splat(511.))
        .to_array();
    let bits = |v: f32| v as i32 as u32 & 1023;
    bits(x) | bits(y) << 10 | bits(z) << 20
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_belt_lies_on_the_skin_where_no_shirt_is_below_it() {
        // An oval waist, and a belt that was made 25 mm wider on one side and
        // 5 mm on the other, with its end hanging down.
        let ring = |z: f32, wide: &dyn Fn(f32) -> f32| -> Vec<Place> {
            let at = |i: usize| {
                let turn = i as f32 / 720. * std::f32::consts::TAU;
                let far = wide(turn);
                let p = Vec3::new(0.17 * turn.cos(), 0.12 * turn.sin(), z);
                let out = p.with_z(0.).normalize();
                [p + far * out, out]
            };
            (0..720).map(at).collect()
        };
        let body: Vec<Place> = (0..40)
            .flat_map(|k| ring(0.95 + 0.005 * k as f32, &|_| 0.))
            .collect();
        let wide = |turn: f32| 0.015 + 0.010 * turn.cos();
        let mut belt: Vec<Place> = (0..8)
            .flat_map(|k| ring(1.02 + 0.005 * k as f32, &wide))
            .collect();
        let end = [Vec3::new(0.21, 0., 0.80), Vec3::Z];
        belt.push(end);
        // His hand hangs beside it, and its inner side looks at it.
        let mut skin = body;
        skin.extend((0..40).map(|k| [Vec3::new(0.183, 0., 0.99 + 0.002 * k as f32), Vec3::NEG_X]));
        let ways = tight(&belt, &belt, &skin, Round::Belt);
        for ([p, _], way) in belt.iter().zip(&ways).take(720 * 8) {
            let now = (*p + *way).truncate();
            let off = (now / glam::Vec2::new(0.17, 0.12)).length() - 1.;
            assert!((0. ..0.10).contains(&off), "{p} {way} {off}");
        }
        assert!(ways.last().unwrap().x < -0.015, "its end goes along");
        let linen: Vec<Place> = (0..30)
            .flat_map(|k| ring(0.90 + 0.004 * k as f32, &wide))
            .collect();
        let ways = tight(&linen, &linen, &skin, Round::Linen);
        assert_eq!(ways[0], Vec3::ZERO, "far below its edge it stays");
        assert!(ways.last().unwrap().length() > 0.015);
        let none = tight(&belt, &[], &[], Round::Belt);
        assert_eq!(none, vec![Vec3::ZERO; belt.len()]);
    }

    /// A sleeve round his right arm, this far from its bones, between two
    /// heights.
    fn sleeve(walk: &Walk, far: f32, from: f32, to: f32) -> Vec<Place> {
        let [shoulder, elbow, _] = walk.right_arm();
        let rows = ((to - from) / 0.004) as usize;
        let at = |k: usize| {
            let (row, side) = (k / 90, (k % 90) as f32 / 90. * std::f32::consts::TAU);
            let z = from + 0.004 * row as f32;
            let bone = elbow.lerp(shoulder, (z - elbow.z) / (shoulder.z - elbow.z));
            let out = Vec3::new(side.cos(), side.sin(), 0.);
            [bone + out * far, out]
        };
        (0..90 * rows).map(at).collect()
    }

    #[test]
    fn a_smock_stays_at_the_wide_neck_of_a_long_kirtle_and_not_under_a_short_cote() {
        let walk = crate::people::tests::level(0.);
        let neck = neck(&walk);
        // A cone from the neck downwards, and the wool over it from a little
        // lower on.
        let cone = |out: f32, from: f32, to: f32| -> Vec<Place> {
            let rows = ((from - to) / 0.004) as usize;
            let at = |k: usize| {
                let (row, turn) = (k / 180, (k % 180) as f32 / 180. * std::f32::consts::TAU);
                let z = from - 0.004 * row as f32;
                let r = 0.10 + 0.5 * (from.max(1.30) - z).min(0.10) + out;
                let way = Vec3::new(turn.cos(), turn.sin(), 0.);
                [Vec3::new(0., neck.y, z) + way * r, way]
            };
            (0..180 * rows).map(at).collect()
        };
        let top = neck.z - 0.13;
        let own = cone(0., top, top - 0.30);
        let short = cone(0.006, top - 0.010, top - 0.40);
        let mut long = short.clone();
        long.push([Vec3::new(0.3, 0., 0.1), Vec3::X]);
        let most = |upper: Vec<Place>, low: f32, high: f32| {
            let ways = super::ways(&own, &[upper], true, &walk);
            (own.iter().zip(ways))
                .filter(|([p, _], _)| p.z > top - high && p.z <= top - low)
                .map(|(_, way)| way.length())
                .fold(0., f32::max)
        };
        assert!(most(long.clone(), 0., 0.02) < 1e-3);
        assert!(most(short, 0., 0.02) > 2e-3);
        assert!(most(long, 0.15, 0.20) > 5e-3);
    }

    #[test]
    fn a_layer_draws_in_only_under_the_one_above_it_and_nothing_tears() {
        let walk = crate::people::tests::level(0.);
        let [shoulder, elbow, wrist] = walk.right_arm();
        let [low, high] = [elbow.z - 0.10, elbow.z + 0.24];
        let own = sleeve(&walk, 0.036, low, high);
        let lining = sleeve(&walk, 0.035, low, high);
        let cuff = low + 0.16;
        let upper = sleeve(&walk, 0.048, cuff, high + 0.1);
        // Both sides of one cloth.
        let inner = lining.iter().map(|[p, n]| [*p, -*n]);
        let both: Vec<_> = own.iter().copied().chain(inner).collect();
        let deep = GIVES[1];
        let ways = super::ways(&both, std::slice::from_ref(&upper), true, &walk);
        let ways: Vec<_> = ways.chunks(own.len()).collect();
        let (mut most, mut steepest) = (0f32, 0f32);
        for (k, ([p, _], way)) in own.iter().zip(ways[0]).enumerate() {
            assert!(way.length() < 1.01 * deep);
            // Towards the bone, and not at all where one sees it. The inner side
            // goes over into the trunk.
            let bone = elbow.lerp(shoulder, (p.z - elbow.z) / (shoulder.z - elbow.z));
            let along = way.dot((bone - *p).normalize());
            assert!(p.x > bone.x || along < 0.9 * bone.distance(*p), "{p} {way}");
            assert!(
                p.x > bone.x || along >= 0.8 * way.length() - 1e-4,
                "{p} {way}"
            );
            assert!(p.z > cuff - 0.006 || way.length() < 1.5e-3, "{p} {way}");
            assert!(p.z > wrist.z + 0.05 || way.length() < 1e-4, "{p} {way}");
            // Its two sides go together, and so do neighbours.
            assert!(way.distance(ways[1][k]) < 2e-3, "{p}");
            for next in [k + 1, k + 90] {
                if let Some([other, _]) = own.get(next).filter(|[q, _]| q.distance(*p) < 0.006) {
                    let slope = way.distance(ways[0][next]) / p.distance(*other);
                    steepest = steepest.max(slope);
                }
            }
            most = most.max(way.length());
        }
        // Nothing is turned over on the way.
        assert!(most > 0.018 && steepest < 1., "{most} {steepest}");
        // Only one of the garments that he may wear covers it.
        let none = super::ways(&own, &[upper, vec![]], true, &walk);
        assert!(none.iter().all(|way| *way == Vec3::ZERO));
    }

    #[test]
    fn skin_that_lies_on_skin_is_no_opening_in_a_shirt() {
        let walk = crate::people::tests::level(0.);
        let [shoulder, elbow, _] = walk.right_arm();
        // His arm, and two walls half a cell apart that run out of it towards
        // his side. The skin of one has twice as many points.
        let mut own = sleeve(&walk, 0.036, elbow.z - 0.05, shoulder.z);
        let arm = own.len();
        let from = elbow.lerp(shoulder, 0.5) + 0.036 * Vec3::X;
        for k in 0..40 * 40 {
            let along = Vec3::new(0.002 * (k % 40) as f32, 0., 0.002 * (k / 40) as f32);
            let floor = (from.y / STEP).floor() * STEP;
            for (y, n) in [(0.002, Vec3::Y), (0.003, Vec3::Y), (0.006, Vec3::NEG_Y)] {
                own.push([(from + along).with_y(floor + y), n]);
            }
        }
        let shirt = sleeve(&walk, 0.048, elbow.z - 0.15, shoulder.z + 0.1);
        let deep = super::deep(&own, std::slice::from_ref(&shirt), false, &walk);
        let near = |p: Vec3| p.z > elbow.z && p.distance(neck(&walk)) > NECK[0];
        let all = own[..arm].iter().zip(&deep).filter(|([p, _], _)| near(*p));
        assert!(all.clone().count() > 1000);
        assert!(all.into_iter().all(|(_, deep)| *deep));
    }

    #[test]
    fn only_a_skirt_to_the_ankles_hides_what_is_below_it() {
        let walk = crate::people::tests::level(-0.09);
        let [shoulder, _, wrist] = walk.right_arm();
        let own = [
            Vec3::new(0.05, -0.12, 0.45),
            Vec3::new(0.08, 0.10, 0.95),
            // The neck and the cuff of a smock.
            Vec3::new(0.05, -0.05, shoulder.z),
            wrist,
            // Behind the slit.
            Vec3::new(0.01, -0.09, shoulder.z - 0.11),
        ]
        .map(|p| [p, Vec3::Y]);
        let skirt = |hem: f32| vec![vec![[Vec3::new(0.1, 0.1, hem), Vec3::Y]]];
        let hidden = |hem| skirted(&own, &skirt(hem), &walk);
        assert_eq!(
            hidden(0.09),
            [Some(true), Some(true), None, None, Some(false)]
        );
        assert_eq!(hidden(0.50), [None; 5]);
    }

    #[test]
    fn the_card_reads_the_same_way() {
        let shader = include_str!("../../shaders/articulate.comp");
        assert!(shader.contains("bitfieldExtract(w,20,10))*1.e-4"));
        for way in [
            Vec3::new(0.012, -0.004, 0.),
            Vec3::new(-0.045, 0.0021, 0.0133),
        ] {
            let w = word(way) as i32;
            let read = [w << 22 >> 22, w << 12 >> 22, w << 2 >> 22];
            let read = Vec3::from_array(read.map(|v| v as f32 * FINE));
            assert!(read.distance(way) < 1e-4, "{way} {read}");
        }
        assert_eq!(FINE, 1e-4);
        assert!(GIVES.iter().all(|most| *most < 511. * FINE));
    }
}
