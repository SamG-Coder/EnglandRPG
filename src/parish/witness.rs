//! Who could notice something: who sees a man who stands somewhere, and who
//! hears a noise. Nobody knows of a thing without one of the two or somebody
//! who tells him.
use super::{Heavens, Parish, Person};
use crate::footing::{EYE, Footing};
use glam::Vec2;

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
/// Radians from where he looks at which he still sees as well as before him,
/// and beyond which he sees nothing. Between them he has it in the corner of
/// his eye.
const AHEAD: f32 = 0.7;
const ASIDE: f32 = 1.75;
const CORNER: f32 = 0.25;

/// How loud somebody is a metre away, in decibels. E, ANSI S3.5
pub const TALK: f32 = 59.;
pub const SHOUT: f32 = 82.;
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
}

impl Parish {
    /// Who could see a man at this point now, the one who sees him best first.
    /// `flame` is the light of a fire on him in lux: some hundred with a torch
    /// in his hand, nothing without one.
    pub fn who_sees(&self, floor: &Footing, at: Vec2, flame: f32) -> Vec<Witness> {
        let roof = if floor.covered(at) { INDOORS } else { 1. };
        let known = known(flame + roof * daylight(&self.now.heavens()));
        let ground = |p: Vec2, up: f32| p.extend(floor.ground_height(p) + up);
        let sees = |(who, it): (&String, &Person)| {
            let eyes = Vec2::from(it.at);
            let way = at - eyes;
            let far = way.length();
            let reach = SHAPE * known * it.turned(way);
            let open = |up| floor.in_sight(ground(eyes, EYE), ground(at, up));
            (it.awake() && far < reach && (open(EYE) || open(0.7 * EYE))).then(|| Witness {
                who: who.clone(),
                far,
                well: 1. - far / reach,
                knows: far * SHAPE < reach,
            })
        };
        let mut all: Vec<_> = self.folk.iter().filter_map(sees).collect();
        all.sort_by(|a, b| b.well.total_cmp(&a.well));
        all
    }

    /// Who could hear something at this point that is so loud a metre away, in
    /// decibels, the one who hears it best first. Nobody knows by a noise alone
    /// who it was.
    pub fn who_hears(&self, floor: &Footing, at: Vec2, loud: f32) -> Vec<Witness> {
        let source = floor.covered(at);
        let hears = |(who, it): (&String, &Person)| {
            let ears = Vec2::from(it.at);
            let far = ears.distance(at);
            let least = if it.awake() { QUIET } else { WAKES };
            let over = loud - 20. * far.max(1.).log10() - least;
            if !it.here() || over < 0. {
                return None;
            }
            let ground = |p: Vec2| p.extend(floor.ground_height(p) + EYE);
            let walls = match (source, floor.covered(ears)) {
                (false, false) => 0.,
                (true, true) if floor.in_sight(ground(at), ground(ears)) => 0.,
                (true, true) => 2. * HOUSE,
                _ => HOUSE,
            };
            (over > walls).then(|| Witness {
                who: who.clone(),
                far,
                well: ((over - walls) / (loud - least)).min(1.),
                knows: false,
            })
        };
        let mut all: Vec<_> = self.folk.iter().filter_map(hears).collect();
        all.sort_by(|a, b| b.well.total_cmp(&a.well));
        all
    }
}

#[cfg(test)]
mod tests;
