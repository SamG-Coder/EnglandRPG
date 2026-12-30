//! What the sun, the moon and the night sky give at every hour, and how far
//! the eyes open for it. One always stands for what the village had from the
//! sun that it was built under, so everything made for that light still
//! holds. docs/engineering/holding/sky.md has the sources.
use super::eyes::Eyes;
use crate::{
    motion::{Hour, Pose},
    parish::Heavens,
};
use glam::{Quat, Vec3, Vec4};
use std::f32::consts::FRAC_PI_2;

/// How high that sun stands, as a sine and in degrees.
const OLD: f32 = 0.6247;
const OLD_HIGH: f32 = 38.66;
/// Kilometres to the middle of the earth.
const EARTH: f32 = 6360.;
/// What red, green and blue lose from straight above down to the sea: in the
/// air, in its haze and in ozone. The same as in shaders/air.comp.
const AIR: Vec3 = Vec3::new(0.0464, 0.10848, 0.2648);
const HAZE: f32 = 0.00768;
const OZONE: Vec3 = Vec3::new(0.026, 0.029, 0.0015);
/// How much each colour of the old sun counts for the eye.
const SEEN: Vec3 = Vec3::new(0.2446, 0.6993, 0.0561);
/// Kilometres up to the low clouds and to the high veil.
const LOW: f32 = 1.3;
const HIGH: f32 = 6.4;
/// Lux from a clear sky without sun and moon, and the share of it that comes
/// through a closed deck. E, and C for the share.
const STARS: f32 = 5e-4;
const THROUGH: f32 = 0.25;
/// Lux of the sun above the air, and what the full moon has of it.
const SUN: f32 = 133_775.;
const MOON: f32 = 0.418;
/// So much of the colours is lost in the darkest night. C
pub(super) const GREY: f32 = 0.7;
/// Below this height, in degrees, no light of the sun reaches even the veil.
/// Then the moon is the lamp that casts the shadows.
const GONE: f32 = -3.2;
/// Eyes open by so many stops at the most. C
const WIDE: f32 = 6.;
/// The night itself is seen as a loss of fewer stops than this, however little
/// light there is. He has to find his way without a torch. C
const DEEP: f32 = 3.5;

/// What the clear sky of shaders/air.comp gives to level ground under a lamp
/// this many degrees high: powers of two, against the lamp at `OLD_HIGH`.
const DOME: [[f32; 2]; 27] = [
    [90., 0.109],
    [60., 0.075],
    [45., 0.029],
    [38.66, 0.],
    [30., -0.055],
    [20., -0.175],
    [15., -0.291],
    [10., -0.497],
    [7., -0.713],
    [5., -0.938],
    [3., -1.297],
    [2., -1.577],
    [1., -1.986],
    [0., -2.674],
    [-1., -3.42],
    [-2., -4.267],
    [-3., -5.353],
    [-4., -6.664],
    [-5., -8.106],
    [-6., -9.562],
    [-7., -10.835],
    [-8., -11.79],
    [-10., -13.242],
    [-12., -14.552],
    [-14., -15.83],
    [-16., -17.095],
    [-18., -18.347],
];

fn dome(degrees: f32) -> f32 {
    let after = DOME.partition_point(|at| at[0] > degrees);
    let [a, b] = [after.saturating_sub(1), after.min(DOME.len() - 1)].map(|i| DOME[i]);
    let part = (a[0] - degrees) / (a[0] - b[0]).max(1e-3);
    (a[1] + (b[1] - a[1]) * part.min(1.)).exp2()
}

/// How much air lies between a place this high and a lamp, against all that
/// lies straight above the sea. The air thins by e in every `depth`. A way
/// that begins downwards passes its lowest point first, and there the ground
/// closes it.
fn way(depth: f32, height: f32, up: f32) -> f32 {
    let side = |from: f32| (FRAC_PI_2 * from / depth).sqrt();
    let from = EARTH + height;
    let most = side(from);
    let open = most / ((most - 1.) * up.abs() + 1.) * (-height / depth).exp();
    if up >= 0. {
        return open;
    }
    let low = from * (1. - up * up).sqrt();
    2. * side(low) * ((EARTH - low) / depth).min(40.).exp() - open
}

/// Ozone lies in a shell about 25 km up.
fn ozone(up: f32) -> f32 {
    let p = EARTH * (1. - up * up).max(0.).sqrt() / (EARTH + 25.);
    (1. - p * p + 0.003).sqrt().recip()
}

/// What is left of each colour at this height, against the old sun there.
fn clear(height: f32, up: f32) -> Vec3 {
    let lost = |up: f32| {
        AIR * way(8., height, up) + Vec3::splat(HAZE * way(1.2, height, up)) + OZONE * ozone(up)
    };
    (lost(OLD) - lost(up)).exp()
}

/// Lux on level ground from a clear sky and a sun this many degrees high.
/// U.S. Naval Observatory Circular 171 (Janiczek and DeYoung, 1987). E
fn lux(degrees: f32) -> f32 {
    const X: f32 = 753.661_56;
    let (up, level) = degrees.to_radians().sin_cos();
    let far = X * level / (X + 1.);
    let far = (1. - far * far).sqrt();
    let air = X * (far - up) + far;
    let bent = 1. + (degrees + 90.) * up / 57.29578;
    SUN * ((-0.21 * air).exp() * up + 0.0289 * (-0.042 * air).exp() * bent)
}

/// How much of that comes from the sky alone. The old picture has a little
/// less than a third, and below the horizon there is nothing else. R
fn from_sky(degrees: f32) -> f32 {
    0.315 + 0.685 * (-degrees.max(0.) / 7.).exp()
}

/// The moon's light against the sun's. A half moon gives far less than half
/// of a full one. The same circular. E
fn moonlight(lit: f32) -> f32 {
    // Just short of opposite the sun, where the tangent has no value.
    let apart = (1. - 2. * lit).clamp(-0.999_999, 1.).acos();
    let face = 0.892 * (-3.343 / (0.5 * apart).tan().max(1e-4).powf(0.632)).exp()
        + 0.0344 * (apart.sin() - apart * apart.cos());
    MOON * face / SUN
}

/// The air bends light, so that a low sun is seen higher than it stands, at
/// the horizon by its own width. The same circular. E
fn raised(to: Vec3) -> Vec3 {
    let high = to.z.clamp(-1., 1.).asin().to_degrees();
    if !(-3.9..89.).contains(&high) {
        return to;
    }
    let by = (high + 8.6 / (high + 4.42)).to_radians().tan().recip() / 60.;
    let high = (high + by * (high + 3.9).min(1.)).to_radians();
    let level = to.truncate().normalize_or_zero() * high.cos();
    level.extend(high.sin())
}

/// How many stops the eyes open where there is so much less light than by
/// day, in stops too, and by how many the night is brought nearer to them.
///
/// A real night is 25 stops below the day, and what a picture can show ends
/// long before that. So a part of every loss is seen as a loss. The eyes do
/// not open for all the rest, or one hearth would outshine the whole village
/// at night. Sun, moon and sky get what is missing. C
fn opened(less: f32) -> [f32; 2] {
    if less <= 0. {
        return [less, 0.];
    }
    let night = DEEP * (1. - (-(less / 12.17).powf(1.81) / DEEP).exp());
    let seen = 1.3 * less / (less + 1.3) + night;
    let all = less - seen;
    let eyes = WIDE * (1. - (-all / WIDE).exp());
    [eyes, (all - eyes).max(0.)]
}

/// The small clouds of a fine day break up in the late afternoon, when the
/// sun no longer warms the ground, and form again by mid-morning.
fn calm(degrees: f32) -> f32 {
    let day = ((degrees - 6.) / 22.).clamp(0., 1.);
    1. - day * day * (3. - 2. * day)
}

/// How bright a wide view is in this light. Half of it is sky, so the light
/// of the sky counts for more than on the ground.
fn seen(sky: f32, disc: Vec3) -> f32 {
    (sky + 0.8 * SEEN.dot(disc)) / 1.8
}

/// How much of the sky a deck of rain clouds has closed. The same as in
/// shaders/clouds.comp.
fn closed(deck: f32) -> f32 {
    let part = (deck / 0.83).clamp(0., 1.);
    part * part * (3. - 2. * part)
}

/// The light of one moment.
#[derive(Clone, Copy, Debug)]
pub(super) struct Light {
    /// Where the lamp stands that casts the shadows, and its light.
    lamp: Vec3,
    tint: Vec3,
    sky: f32,
    words: [Vec4; 6],
    /// Stops by which the eyes open in the open air, and by which the night
    /// was brought nearer to them.
    pub open: f32,
    pub lift: f32,
    /// How bright the land looks to them, against the old day, and how far it
    /// is dawn or dusk and not day or night.
    pub seen: f32,
    pub dusk: f32,
    /// How much of the colours is lost out there, and how far the day is over.
    grey: f32,
    pub dark: f32,
}

impl Light {
    pub fn of(heavens: &Heavens, deck: f32) -> Self {
        let [sun, moon] = [heavens.sun, heavens.moon].map(raised);
        let high = |to: Vec3| to.z.clamp(-1., 1.).asin().to_degrees();
        let (day, night) = (high(sun), high(moon));
        let shine = moonlight(heavens.lit);
        // On level ground: everything, and what of it comes from the sky.
        let whole = |degrees: f32| lux(degrees) / lux(OLD_HIGH);
        let share = |degrees: f32| from_sky(degrees) / from_sky(OLD_HIGH);
        // Far below the horizon a lamp gives nothing at all.
        let near = |degrees: f32| ((degrees + 20.) / 2.).clamp(0., 1.);
        let sky = [
            whole(day) * share(day) * near(day),
            whole(night) * share(night) * near(night) * shine,
            STARS / lux(OLD_HIGH) / from_sky(OLD_HIGH),
        ];
        let all: f32 = sky.iter().sum();
        // The disc itself, while it is above the horizon.
        let disc = |to: Vec3| {
            let shown = ((high(to) + 0.27) / 0.54).clamp(0., 1.);
            clear(0., to.z) * shown
        };
        let (from_sun, from_moon) = (disc(sun), shine * disc(moon));
        // A closed deck lets through a share of everything, the same at every
        // hour. Then the eyes get used to that and not to the clear sky.
        let deep = whole(day) + shine * whole(night) + THROUGH * STARS / lux(OLD_HIGH);
        let [fair, rain] = [seen(all, from_sun + from_moon), deep].map(|l| -l.log2());
        let less = fair + (rain - fair) * closed(deck);
        let [open, lift] = opened(less);
        let dark = ((less - 4.) / 8.).clamp(0., 1.);
        let by_sun = day > GONE;
        let (lamp, power) = if by_sun { (sun, 1.) } else { (moon, shine) };
        // A low light reaches a cloud past many others, and it is not quite
        // as red as this air makes it. C
        let above = |height: f32| {
            let past = 0.45 + 0.55 * (lamp.z / 0.35).clamp(0., 1.);
            let light = clear(height, lamp.z);
            light.lerp(Vec3::splat(SEEN.dot(light)), 0.2 * (1. - past) / 0.55) * past * power / all
        };
        Self {
            lamp,
            tint: if by_sun { from_sun } else { from_moon } * lift.exp2(),
            sky: all * lift.exp2(),
            words: [
                sun.extend(sky[0] / all / dome(day)),
                moon.extend(sky[1] / all / dome(night)),
                above(LOW).extend(deep / all),
                above(HIGH).extend(calm(day)),
                (from_moon / all).extend(heavens.lit),
                Vec4::X * sky[2] / all,
            ],
            open,
            lift,
            seen: (open + lift - less).exp2(),
            dusk: ((less - 0.5) / 2.5).clamp(0., 1.) * (1. - dark),
            grey: ((less - 9.) / 8.).clamp(0., 1.),
            dark,
        }
    }

    /// The pose stands in this light, and these eyes look at it. The place
    /// they look from has opened them by `stops` already.
    pub fn show(&self, pose: &mut Pose, eyes: Eyes, stops: f32) {
        let old = pose.light[0].truncate().normalize_or_zero();
        let turn = Quat::from_rotation_arc(old, self.lamp);
        for edge in &mut pose.light[..3] {
            *edge = (turn * edge.truncate()).extend(edge.w);
        }
        let far = (-eyes.held).exp2();
        pose.light[3] *= (self.tint * far).extend(1.);
        let open = (eyes.open.unwrap_or(stops) - stops).exp2();
        let [sun, moon, low, high, disc, mut night] = self.words;
        night.y = open * eyes.fire;
        night.z = GREY * self.grey;
        night.w = 0.35 * self.dark;
        pose.hour = Some(Hour {
            eyes: open,
            him: None,
            sky: self.sky * far,
            words: [sun, moon, low, high, disc, night, eyes.cones()],
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Date, Moment};

    fn heavens(sun: f32, moon: f32, lit: f32) -> Heavens {
        let at = |degrees: f32| {
            Vec3::Y * degrees.to_radians().cos() + Vec3::Z * degrees.to_radians().sin()
        };
        Heavens {
            sun: at(sun),
            moon: at(moon),
            lit,
        }
    }

    /// How bright a wide view looks and how bright level ground does, in
    /// stops against the old day.
    fn looks(light: &Light) -> [f32; 2] {
        let direct = SEEN.dot(light.tint) * light.lamp.z.max(0.) / OLD;
        let ground = 0.685 * direct + 0.315 * light.sky;
        [seen(light.sky, light.tint), ground].map(|l| l.log2() + light.open)
    }

    #[test]
    fn under_the_old_sun_everything_is_as_it_was() {
        let light = Light::of(&heavens(OLD_HIGH - 0.02, -30., 0.4), 0.);
        assert!(
            (light.tint - Vec3::ONE).abs().max_element() < 0.002,
            "{light:?}"
        );
        assert!((light.sky - 1.).abs() < 0.002 && light.open.abs() < 0.002);
        let near = |a: Vec4, b: Vec4| (a - b).abs().max_element() < 0.005;
        let [sun, moon, low, high, disc, night] = light.words;
        assert!((sun.w - 1.).abs() < 0.005 && moon.w == 0.);
        assert!(near(low, Vec4::ONE) && near(high, Vec3::ONE.extend(0.)));
        assert_eq!(disc.truncate(), Vec3::ZERO);
        // The shaders know by this that there is an hour.
        assert!(night.x > 0. && night.x < 1e-6);
        assert_eq!((light.grey, light.dark), (0., 0.));
        let rain = Light::of(&heavens(OLD_HIGH, -30., 0.4), 1.);
        assert!((rain.sky - 1.).abs() < 0.002 && rain.open.abs() < 0.002);
    }

    #[test]
    fn the_way_through_curved_air_is_nearly_the_true_one() {
        let sum = |depth: f64, height: f64, up: f64| {
            let from = f64::from(EARTH) + height;
            let steps = 40_000;
            let ends = |i: i32| 1500. * (f64::from(i) / f64::from(steps)).powi(2);
            (0..steps)
                .map(|i| {
                    let (a, b) = (ends(i), ends(i + 1));
                    let t = 0.5 * (a + b);
                    let high = (from * from + 2. * from * up * t + t * t).sqrt();
                    ((f64::from(EARTH) - high) / depth).exp() * (b - a) / depth
                })
                .sum::<f64>()
        };
        for (depth, height) in [(8., 0.), (8., HIGH), (1.2, 0.), (1.2, LOW)] {
            for degrees in [90., 38.66, 10., 3., 1., 0.] {
                let up = f32::to_radians(degrees).sin();
                let ours =
                    way(depth, height, up) / sum(depth.into(), height.into(), up.into()) as f32;
                assert!(
                    (0.84..1.01).contains(&ours),
                    "{depth} {height} {degrees}: {ours}"
                );
            }
        }
        // From the height of the veil the sun is still seen below level.
        let up = (-2f32).to_radians().sin();
        let ours = way(8., HIGH, up) / sum(8., HIGH.into(), up.into()) as f32;
        assert!((0.95..1.05).contains(&ours), "{ours}");
    }

    #[test]
    fn a_low_sun_is_weak_and_red_and_gone_below_the_horizon() {
        let at = |degrees: f32| Light::of(&heavens(degrees, -30., 0.), 0.);
        let mut last = Vec3::ZERO;
        for degrees in [0.2, 1., 3., 8., 20., 38., 58.] {
            let tint = at(degrees).tint;
            assert!(tint.cmpgt(last).all() && tint.x < 1.1, "{degrees}: {tint}");
            last = tint;
        }
        let evening = at(3.).tint;
        assert!(evening.x > 1.7 * evening.y && evening.y > 2. * evening.z);
        assert_eq!(at(-1.5).tint, Vec3::ZERO);
        // Clouds still have the sun when the ground has lost it.
        let after = at(-1.4);
        assert_eq!(after.tint, Vec3::ZERO);
        assert!(after.words[3].x > 0.3 && after.words[3].x > 3. * after.words[3].y);
    }

    #[test]
    fn it_gets_darker_from_noon_to_a_night_without_a_moon() {
        let hours = [
            heavens(38., -30., 0.),
            heavens(8., -30., 0.),
            heavens(1., -30., 0.),
            heavens(-3., -30., 0.),
            heavens(-7., -30., 0.),
            heavens(-20., 45., 1.),
            heavens(-20., 45., 0.5),
            heavens(-20., 45., 0.2),
            heavens(-20., -30., 0.),
        ];
        let seen = hours.map(|h| looks(&Light::of(&h, 0.)));
        assert!(seen.is_sorted_by(|a, b| a[0] > b[0]), "{seen:?}");
        // The same in the rain, where all light comes through the clouds.
        let rain = hours.map(|h| {
            let light = Light::of(&h, 1.);
            (light.words[2].w * light.sky).log2() + light.open
        });
        assert!(rain.is_sorted_by(|a, b| a > b), "{rain:?}");
        let wet = [rain[5], rain[8]];
        assert!(
            (-4. ..-2.5).contains(&wet[0]) && (-5. ..-3.5).contains(&wet[1]),
            "{wet:?}"
        );
        // The full moon is enough to walk by. Without it he still sees the way,
        // a stop and a half better than such a night is in truth.
        let ground = [seen[5][1], seen[8][1]];
        assert!(
            (-3.6..-2.4).contains(&ground[0]) && (-4.5..-3.2).contains(&ground[1]),
            "{ground:?}"
        );
        // Real light falls by far more than that.
        assert!(lux(38.) / (STARS + lux(-20.)) > 1e8);
    }

    #[test]
    fn the_published_tables_hold() {
        // The circular prints 123786 lux for the zenith and 697 for a sun
        // whose height it rounds to nothing.
        assert!((lux(90.) - 123_786.).abs() < 20., "{}", lux(90.));
        assert!((600. ..800.).contains(&lux(0.)), "{}", lux(0.));
        assert!((2.5..3.6).contains(&lux(-6.)) && lux(-18.) < 1e-4);
        let moon = |lit: f32| moonlight(lit) * lux(60.);
        assert!((0.2..0.4).contains(&moon(1.)) && (0.01..0.04).contains(&moon(0.5)));
        assert!(moon(0.) < 1e-4);
        // The sun is seen on the horizon when it stands half a degree below.
        let low = heavens(-0.55, 0., 0.).sun;
        assert!(raised(low).z.abs() < 0.001 && (raised(low).length() - 1.).abs() < 1e-5);
    }

    #[test]
    fn nothing_jumps_in_a_whole_month() {
        let start = Moment::at(
            Date {
                year: 1368,
                month: 9,
                day: 5,
            },
            0.,
        );
        // Three seconds of the village are more than a slow picture.
        let mut last: Option<Light> = None;
        for i in 0..29 * 1440 {
            for step in 0..2 {
                let now = start.after(f64::from(i) * 60. + f64::from(step) * 3.);
                let light = Light::of(&now.heavens(), 0.3 * (i % 4) as f32);
                let good = light.sky > 0. && light.sky.is_finite() && light.open < WIDE;
                assert!(
                    good && light.words.iter().all(|w| w.is_finite()),
                    "{light:?}"
                );
                if let Some(last) = last.filter(|_| step == 1) {
                    let by = light.open - last.open + (light.sky / last.sky).log2();
                    assert!(by.abs() < 0.03, "{by} at {}", now.hour());
                    // The lamp may change places only while it hardly counts.
                    if light.lamp.distance(last.lamp) > 0.01 {
                        let most = light.tint.max(last.tint).max_element();
                        assert!(most < 0.02 * light.sky, "{most} {}", light.sky);
                    }
                }
                last = Some(light);
            }
        }
    }
}
