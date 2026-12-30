//! Who could notice something: who sees a man who stands somewhere, and who
//! hears a noise. Nobody knows of a thing without one of the two or somebody
//! who tells him.
use super::{Heavens, Parish, Person, Thing};
use crate::footing::{EYE, Footing};
use glam::{Vec2, Vec3};

/// Metres at which nobody knows a face any more in full daylight. E, 150 feet
/// in Loftus and Harley 2005, "Why is it easier to identify someone close than
/// far away?"
const FACE: f32 = 45.;
/// How much further it can be seen that somebody is there. C
const SHAPE: f32 = 10.;
/// What is left of the sharpness of the eyes under the stars. It doubles with
/// ten times as much light until they see as well as they can. R, after the
/// eyes without a night glass in Aviation, Space, and Environmental Medicine
/// 81, 9 (2010): about 20/386 in a thousandth of a lux, 20/74 in a tenth.
const STARS: f32 = 0.05;
/// Lux from the night sky without a moon, and from a full moon high up. R, the
/// first one is twice what Circular 171 (see `sun`) reckons for the stars.
const NIGHT: f32 = 1e-3;
const MOON: f32 = 0.25;
/// The share of the daylight that comes into a house. C
const INDOORS: f32 = 0.01;
/// How bright a torch burns and the candle in a lantern, in candela, and how
/// much of it falls on whoever has it in his hand, in lux. C, see
/// `docs/history/light.md`.
const TORCH: [f32; 2] = [425., 200.];
const CANDLE: [f32; 2] = [1., 3.];
/// Radians from where he looks at which he still sees as well as before him,
/// and beyond which he sees nothing. Between them he has it in the corner of
/// his eye.
const AHEAD: f32 = 0.7;
const ASIDE: f32 = 1.75;
const CORNER: f32 = 0.25;
/// Metres before a thing up to which nothing may hide it.
const BESIDE: f32 = 0.35;

/// How loud somebody is a metre away, in decibels, when he talks, calls and
/// shouts. E, ANSI S3.5
pub const TALK: f32 = 59.;
pub const CALL: f32 = 74.;
pub const SHOUT: f32 = 82.;
/// The same of his steps, walking and running, and by how much less can be
/// heard at night, when everything else is still. C
const STEPS: [f32; 2] = [42., 57.];
const STILL: f32 = 10.;
/// Metres in a second at which he runs.
const RUNS: f32 = 2.6;
/// What can be heard in the quiet of a village, and what wakes somebody where
/// he lies. The first one is C. The second one is E for aircraft, table 5.1 in
/// World Health Organization, "Night Noise Guidelines for Europe" (2009).
const QUIET: f32 = 35.;
const WAKES: f32 = 42.;
/// What is lost on the way into a house, or out of one. C
const HOUSE: f32 = 20.;

/// Somebody who could notice it.
#[derive(Clone, Debug, PartialEq)]
pub struct Witness {
    pub who: String,
    /// Metres between them.
    pub far: f32,
    /// From nothing at the edge of what he can notice up to one.
    pub well: f32,
    /// He is near enough to know who it is, if he knows him at all.
    pub knows: bool,
}

/// Lux on level ground from the sun, or from its twilight, when it stands so
/// many degrees above the horizon. E, the routine in P. M. Janiczek and J. A.
/// DeYoung, "Computer Programs for Sun and Moon Illuminance", U.S. Naval
/// Observatory Circular 171 (1987).
fn sun(high: f32) -> f32 {
    /// The radius of the earth, where the height of its air is one.
    const EARTH: f32 = 753.66156;
    let (up, level) = high.to_radians().sin_cos();
    let there = (EARTH * level / (EARTH + 1.)).asin().cos();
    let air = EARTH * (there - up) + there;
    let sky = 0.0289 * (-0.042 * air).exp() * (1. + (high + 90.) * up / 57.29578);
    133_775. * ((-0.21 * air).exp() * up + sky)
}

/// Lux on level ground in the open under a clear sky.
pub fn daylight(heavens: &Heavens) -> f32 {
    let high = heavens.sun.z.clamp(-1., 1.).asin().to_degrees();
    let moon = MOON * heavens.lit.powi(3) * heavens.moon.z.max(0.);
    NIGHT + moon + sun(high)
}

/// Metres at which a face is known in this light.
fn known(lux: f32) -> f32 {
    let sharp = STARS * (lux.max(NIGHT).log10() + 3.).exp2();
    FACE * sharp.min(1.)
}

impl Person {
    /// How well he sees what is this far to the side of where he looks.
    fn turned(&self, way: Vec2) -> f32 {
        let off = Vec2::from(self.faces).angle_to(way).abs();
        match off {
            _ if self.faces == [0.; 2] || way.length() < 0.5 || off <= AHEAD => 1.,
            _ if off >= ASIDE => 0.,
            _ => 1. - (1. - CORNER) * (off - AHEAD) / (ASIDE - AHEAD),
        }
    }

    /// Whether he sees somebody there whose face is known from so many metres
    /// away.
    fn sees(&self, who: &str, floor: &Footing, at: Vec2, known: f32) -> Option<Witness> {
        let ground = |p: Vec2, up: f32| p.extend(floor.ground_height(p) + up);
        let eyes = Vec2::from(self.at);
        let way = at - eyes;
        let far = way.length();
        let reach = SHAPE * known * self.turned(way);
        let open = |up| floor.in_sight(ground(eyes, EYE), ground(at, up));
        (self.awake() && far < reach && (open(EYE) || open(0.7 * EYE))).then(|| Witness {
            who: who.into(),
            far,
            well: 1. - far / reach,
            knows: far * SHAPE < reach,
        })
    }
}

/// How well somebody there hears what is so many decibels louder here than the
/// least that he notices, from nothing up to one.
fn heard(floor: &Footing, [at, ears]: [Vec2; 2], over: f32) -> Option<f32> {
    let left = over - 20. * ears.distance(at).max(1.).log10();
    if left < 0. {
        return None;
    }
    let ground = |p: Vec2| p.extend(floor.ground_height(p) + EYE);
    let walls = match (floor.covered(at), floor.covered(ears)) {
        (false, false) => 0.,
        (true, true) if floor.in_sight(ground(at), ground(ears)) => 0.,
        (true, true) => 2. * HOUSE,
        _ => HOUSE,
    };
    (left > walls).then(|| ((left - walls) / over).min(1.))
}

/// How bright it burns: a metre away, and on whoever has it in his hand.
fn bright(it: &Thing) -> [f32; 2] {
    if it.kind == "lantern" { CANDLE } else { TORCH }
}

impl Parish {
    /// Lux on the player at this point from everything that burns: what he has
    /// in his hand, what others carry, and what lies on the ground.
    pub fn firelight(&self, at: Vec2) -> f32 {
        let own = self.man.torch.iter().filter(|it| it.lit);
        self.glow(at, own.map(|it| bright(it)[1]).sum())
    }

    /// The same on something that lies there while the player is so far away.
    pub fn firelight_from(&self, at: Vec2, far: f32) -> f32 {
        let own = self.man.torch.iter().filter(|it| it.lit);
        let own = own.map(|it| bright(it)[0] / far.powi(2).max(1.));
        self.glow(at, own.sum())
    }

    fn glow(&self, at: Vec2, own: f32) -> f32 {
        let carried = (self.lights.iter())
            .filter_map(|(who, it)| Some((Vec2::from(self.folk.get(who)?.at), it)));
        let lying = (self.lying.iter()).map(|it| (Vec3::from(it.at).truncate(), &it.thing));
        let others = (carried.chain(lying))
            .filter(|(_, it)| it.lit)
            .map(|(from, it)| bright(it)[0] / from.distance_squared(at).max(1.));
        own + others.sum::<f32>()
    }

    /// Metres at which somebody at this point is known by his face now.
    fn known(&self, floor: &Footing, at: Vec2, flame: f32) -> f32 {
        let roof = if floor.covered(at) { INDOORS } else { 1. };
        known(flame + roof * daylight(&self.place.heavens(self.now)))
    }

    /// Who could see a man at this point now, the one who sees him best first.
    /// `flame` is the light of a fire on him in lux: some hundred with a torch
    /// in his hand, nothing without one.
    #[cfg(test)]
    pub fn who_sees(&self, floor: &Footing, at: Vec2, flame: f32) -> Vec<Witness> {
        let known = self.known(floor, at, flame);
        let sees = |(who, it): (&String, &Person)| it.sees(who, floor, at, known);
        let mut all: Vec<_> = self.folk.iter().filter_map(sees).collect();
        all.sort_by(|a, b| b.well.total_cmp(&a.well));
        all
    }

    /// Whether one of them sees him there now.
    pub fn sees(&self, who: &str, floor: &Footing, at: Vec2, flame: f32) -> Option<Witness> {
        let known = self.known(floor, at, flame);
        (self.folk.get(who)?).sees(who, floor, at, known)
    }

    /// Whether he sees what lies at this point, if only in the corner of his
    /// eye. The wall or the table on which it lies does not hide it.
    pub fn sees_place(&self, who: &str, floor: &Footing, place: Vec3) -> bool {
        let Some(it) = self.folk.get(who).filter(|it| it.awake()) else {
            return false;
        };
        let at = Vec2::from(it.at);
        let eyes = at.extend(floor.ground_height(at) + EYE);
        let way = place + 0.1 * Vec3::Z - eyes;
        let end = eyes + way - BESIDE * way.normalize_or_zero();
        it.turned(way.truncate()) > 0. && floor.in_sight(eyes, end)
    }

    /// Who could hear something at this point that is so loud a metre away, in
    /// decibels, the one who hears it best first. Nobody knows by a noise alone
    /// who it was.
    pub fn who_hears(&self, floor: &Footing, at: Vec2, loud: f32) -> Vec<Witness> {
        let hears = |(who, it): (&String, &Person)| {
            let ears = Vec2::from(it.at);
            let least = if it.awake() { QUIET } else { WAKES };
            let well = heard(floor, [at, ears], loud - least).filter(|_| it.here())?;
            Some(Witness {
                who: who.clone(),
                far: ears.distance(at),
                well,
                knows: false,
            })
        };
        let mut all: Vec<_> = self.folk.iter().filter_map(hears).collect();
        all.sort_by(|a, b| b.well.total_cmp(&a.well));
        all
    }

    /// Who hears the steps of somebody who goes so fast there, in metres in a
    /// second.
    pub fn who_hears_steps(&self, floor: &Footing, at: Vec2, pace: f32) -> Vec<Witness> {
        let still = if self.is_dark() { STILL } else { 0. };
        let loud = STEPS[usize::from(pace > RUNS)] + still;
        self.who_hears(floor, at, loud)
    }

    /// Whether the player hears it with his ears there.
    pub fn hears(&self, floor: &Footing, ears: Vec2, at: Vec2, loud: f32) -> bool {
        heard(floor, [at, ears], loud - QUIET).is_some()
    }
}

#[cfg(test)]
mod tests;
