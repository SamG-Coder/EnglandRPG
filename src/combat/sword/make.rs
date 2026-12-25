//! What one sword has that another has not. tools/combat/inertia.py weighs the
//! closed mesh of each and writes its row of the list. A long and heavy one is
//! slow because of these figures, and not because a rule says so.
use glam::Vec3;
use std::{path::PathBuf, sync::LazyLock};

/// One kind of sword, in kilograms and in metres from the middle of its grip.
#[derive(Debug, serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Make {
    pub id: String,
    /// The file of its model, beside the list.
    pub model: String,
    pub mass: f32,
    /// Where it balances, on the way to the point.
    pub centre: f32,
    /// Moments about that place, across the blade and round it. The two across
    /// differ by less than a hundredth, so this is their mean.
    pub transverse: f32,
    pub axial: f32,
    /// Where the blade leaves the cross, and its point.
    pub steel: [f32; 2],
    /// Where the middle of the left hand lies, if the sword is for two hands.
    /// Zero is the middle of the right one, and the pommel lies below both.
    #[serde(default)]
    pub left: Option<f32>,
    /// Half the width of the blade, first down to where the point begins and
    /// then along that. From where and over what share of the blade, how wide
    /// it is there and how much of that it loses.
    taper: [[f32; 4]; 2],
    /// Half the width and the thickness that another blade meets, each at the
    /// cross and what it loses.
    girth: [f32; 4],
    /// How late the width falls off to the point, as a power of the share.
    blunt: i32,
    /// Balls that touch the ground: place and radius.
    knobs: Vec<[f32; 4]>,
    /// What stands out farthest.
    ends: Vec<[f32; 3]>,
}

/// The moment of the forfeited sword about his hand, against that of the
/// first. Strokes were found for these two, and with any other sword he does
/// something between them.
const HEAVY: f32 = 2.08;

static MAKES: LazyLock<Vec<Make>> = LazyLock::new(|| {
    let list = include_str!("../../../fixtures/arms/swords.json");
    serde_json::from_str(list).expect("fixtures/arms/swords.json lists the swords")
});

/// The one that every fight had before there were others.
impl Default for &'static Make {
    fn default() -> Self {
        &MAKES[0]
    }
}

/// How many times as hard as one hand both of them turn a sword. Both arms
/// of this body found that.
const HANDS: f32 = 2.3;
/// How much longer he takes to wind up with both for a full swing. Drawn back
/// any faster, a long blade falls behind his hands at the end of the way and
/// folds the first wrist as far as it goes.
pub const BOTH: f32 = 1.7;

impl Make {
    /// Every sword there is. The scene holds as many of them as it was given,
    /// from the first on.
    pub fn all() -> &'static [Self] {
        &MAKES
    }

    /// Those for one hand, which come first in the list.
    #[cfg(test)]
    pub fn one_handed() -> &'static [Self] {
        let all = Self::all();
        let few = all.iter().take_while(|make| make.left.is_none()).count();
        &all[..few]
    }

    /// The sword that a thing in the village shows.
    pub fn of(id: &str) -> Option<&'static Self> {
        Self::all().iter().find(|make| make.id == id)
    }

    /// Its place in that list.
    pub fn index(&self) -> usize {
        let own = |make: &Self| std::ptr::eq(make, self);
        MAKES.iter().position(own).unwrap_or(0)
    }

    pub fn file(&self) -> PathBuf {
        format!("fixtures/arms/{}.bin", self.model).into()
    }

    /// Metres of blade.
    pub fn length(&self) -> f32 {
        self.steel[1] - self.steel[0]
    }

    /// How much harder it turns about his hand than the first sword, by the
    /// moment about the middle of the grip.
    pub fn swing(&self) -> f32 {
        let about = |make: &Self| make.transverse + make.mass * make.centre * make.centre;
        about(self) / about(Default::default())
    }

    /// How much longer a cut with it takes. In a trial with rods the speed of
    /// a swing with all one has fell with that moment to the power of 0.27,
    /// and more weight alone made no difference (Cross and Bower, Journal of
    /// Sports Sciences 24, 2006).
    #[cfg(test)]
    pub fn slower(&self) -> f32 {
        self.swing().powf(0.27)
    }

    /// How many times longer the same force takes to bring this blade back
    /// than that of the first sword, with one hand or with both.
    pub fn slow(&self, both: bool) -> f32 {
        let hard = self.swing();
        if both {
            (hard / HANDS).max(1.).sqrt()
        } else {
            hard.sqrt()
        }
    }

    /// How far it is from the first sword to a heavy one, by that moment.
    pub fn heft(&self) -> f32 {
        ((self.swing() - 1.) / (HEAVY - 1.)).clamp(0., 1.)
    }

    /// How far from the middle of the grip a share of the blade lies.
    pub fn reach(&self, along: f32) -> f32 {
        self.steel[0] + self.length() * along
    }

    /// Half the width of the blade at this share of its length.
    pub fn half_width(&self, along: f32) -> f32 {
        let [[from, run, half, loss], [end, rest, narrow, last]] = self.taper;
        let t = (along - from) / run;
        if t < 1. {
            half - loss * t.max(0.)
        } else {
            narrow - last * (along - end) / rest
        }
    }

    /// Half the width and the thickness that another blade meets there.
    pub fn girth(&self, along: f32) -> [f32; 2] {
        let [width, narrow, thick, thin] = self.girth;
        [
            width * (1. - along.powi(self.blunt)) * (1. - along * narrow),
            thick - thin * along,
        ]
    }

    pub fn knobs(&self) -> impl Iterator<Item = (Vec3, f32)> {
        (self.knobs.iter()).map(|&[x, y, z, radius]| (Vec3::new(x, y, z), radius))
    }

    pub fn ends(&self) -> impl Iterator<Item = Vec3> {
        self.ends.iter().copied().map(Vec3::from_array)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{nvidia::layers::Layer, scene::objects};
    use glam::{DMat3, DVec3};

    /// Nothing but the grip lies where the two fists close, side by side.
    #[test]
    fn a_sword_for_two_hands_has_room_for_both() {
        const FIST: f32 = 0.046;
        for make in &Make::all()[Make::one_handed().len()..] {
            let left = make.left.expect("those for one hand come first");
            assert!(left < -2. * FIST, "{}: {left}", make.id);
            for it in objects::open(&make.file()).unwrap() {
                for p in it.vertices.iter().map(|v| v.position) {
                    let held = (left - FIST..0.039).contains(&p.z);
                    let out = p.x.hypot(p.y);
                    assert!(!held || out < 0.017, "{}: {out} at {}", make.id, p.z);
                }
            }
        }
    }

    #[test]
    fn every_sword_has_the_figures_of_its_model() {
        for (i, make) in Make::all().iter().enumerate() {
            let (mut mass, mut moment, mut second) = (0., DVec3::ZERO, DVec3::ZERO);
            let mut wide = [0_f32; 20];
            let mut point = 0_f32;
            for it in objects::open(&make.file()).unwrap() {
                let steel = it.layer == Layer::Metal;
                let density = if steel { 7800. } else { 810. };
                for corner in it.indices.as_chunks::<3>().0 {
                    let p = corner.map(|i| it.vertices[i as usize].position.truncate().as_dvec3());
                    let part = density / 6. * DMat3::from_cols(p[0], p[1], p[2]).determinant();
                    let sum = p[0] + p[1] + p[2];
                    mass += part;
                    moment += part / 4. * sum;
                    second += part / 20. * p.iter().fold(sum * sum, |s, v| s + v * v);
                }
                for v in it.vertices.iter().filter(|_| steel) {
                    point = point.max(v.position.z);
                    let along = (v.position.z - make.steel[0]) / make.length();
                    let row = (along * 20.).round() as usize;
                    if (0.04..0.97).contains(&along) && v.position.x.abs() < 0.04 {
                        let over = v.position.x.abs() - make.half_width(along);
                        assert!(over < 0.002, "{} at {along:.2}: {over:.4} m wider", make.id);
                        wide[row] = wide[row].max(v.position.x.abs());
                    }
                }
            }
            let centre = moment / mass;
            // The fight takes it as lying on the line of the blade.
            assert!(
                centre.x.abs() + centre.y.abs() < 5e-5,
                "{}: {centre}",
                make.id
            );
            assert!(
                (centre.z as f32 - make.centre).abs() < 2e-5,
                "{}: {centre}",
                make.id
            );
            // The first is weighed after a real one that has lost iron in the
            // ground. Its model only says how that weight is spread.
            let share = f64::from(make.mass) / mass;
            let whole = if i == 0 { 0.884 } else { 1. };
            assert!((share - whole).abs() < 0.001, "{}: {mass} kg", make.id);
            let spread = second * share - f64::from(make.mass) * centre * centre;
            let across = (spread.x + spread.y) / 2. + spread.z;
            let across = across as f32 / make.transverse - 1.;
            let axial = (spread.x + spread.y) as f32 / make.axial - 1.;
            assert!(
                across.abs() < 1e-3 && axial.abs() < 1e-3,
                "{}: {across} {axial}",
                make.id
            );
            assert!((point - make.steel[1]).abs() < 5e-4, "{}: {point}", make.id);
            for (row, wide) in wide.iter().enumerate().skip(1) {
                let less = make.half_width(row as f32 / 20.) - wide;
                assert!(less < 0.002, "{} at {row}: {less:.4} m narrower", make.id);
            }
        }
    }
}
