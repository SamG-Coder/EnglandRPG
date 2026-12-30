//! A boat with one pair of oars. The man at them looks back, as everybody does
//! who rows, and whoever he takes along sits before him in the stern. With each
//! stroke the boat runs on a little, and lifts its stem.
//! tools/highlands/carrier.py makes the models.
use super::*;
use crate::people::work::Grip;
use glam::{EulerRot, Mat4, Quat};

/// The models. The boat looks along X, and its zero lies on the water below its
/// middle. An oar turns about its zero, with the blade out along X.
pub(super) const BODY: &str = "ferry";
pub(super) const OAR: &str = "ferry-oar";
/// Where the oars turn on the rim, and how far in from there he holds them.
const PINS: Vec3 = Vec3::new(-0.36, 0.86, 0.56);
const INBOARD: f32 = 0.72;
/// The boards on which they sit, the one of the man at the oars first, and how
/// deep below them their feet are.
const SEATS: [Vec3; 2] = [Vec3::new(0.146, 0., 0.345), Vec3::new(-1.341, 0., 0.375)];
const FEET: f32 = -0.082;
const AHEAD: f32 = 0.41;
/// Seconds of one stroke, and the share of it in which the blades are in the
/// water.
const STROKE: f32 = 2.5;
const PULLS: f32 = 0.38;
/// How far an oar swings to each side, how deep a blade goes and how high it
/// comes back, in radians, and how far he goes with it.
const SWINGS: f32 = 0.36;
const DIPS: [f32; 2] = [-0.255, -0.085];
const LEANS: [f32; 2] = [0.40, -0.10];
/// How much a stroke gives, how the boat pitches with it, and how it rolls on
/// the small waves.
const SURGES: f32 = 0.22;
const NODS: f32 = 0.011;
const ROLLS: f32 = 0.016;
/// Seconds in which it turns into a new way.
const TURNS: f32 = 1.6;

pub(super) struct Boat {
    at: Vec2,
    way: Vec2,
    /// Where in a stroke he is, how much of a stroke is in him, and the clock of
    /// the waves.
    beat: f32,
    works: f32,
    clock: f32,
    /// On which side the shore is where they land: the left one is one.
    pub land: f32,
}

/// From nothing to one and back within one stroke: how far the blades have gone
/// to the stern, and how deep they are.
fn stroke(beat: f32) -> [f32; 2] {
    let ease = |t: f32| 0.5 - 0.5 * (std::f32::consts::PI * t.clamp(0., 1.)).cos();
    let goes = if beat < PULLS {
        ease(beat / PULLS)
    } else {
        1. - ease((beat - PULLS) / (1. - PULLS))
    };
    let edge = 0.05;
    let into = ease((beat + edge) / (2. * edge)) - ease((beat - PULLS + edge) / (2. * edge));
    let again = ease((beat - 1. + edge) / (2. * edge));
    [goes, (into + again).clamp(0., 1.)]
}

impl Boat {
    pub fn on(at: Vec2, way: Vec2, land: f32) -> Self {
        Self {
            at,
            way,
            beat: PULLS + 0.2,
            works: 0.,
            clock: 0.,
            land,
        }
    }

    pub fn way(&self) -> Vec2 {
        self.way
    }

    pub fn at(&self) -> Vec2 {
        self.at
    }

    /// How fast it goes for each metre a second that he means to do.
    pub fn runs(&self) -> f32 {
        let since = (self.beat - 0.5 * PULLS).rem_euclid(1.);
        1. + SURGES * self.works * (std::f32::consts::TAU * since).sin()
    }

    /// It is here now, on its way there. `pace` is how much of his strength he
    /// puts into it.
    pub fn goes(&mut self, at: Vec2, way: Vec2, pace: f32, dt: f32) {
        self.at = at;
        let share = 1. - (-dt / TURNS).exp();
        let off = self.way.angle_to(way);
        self.way = Vec2::from_angle(off * share).rotate(self.way).normalize();
        self.clock += dt;
        self.works += (pace - self.works).clamp(-0.8 * dt, 0.8 * dt);
        if self.works > 0.02 {
            self.beat = (self.beat + dt / STROKE * (0.6 + 0.4 * self.works)).fract();
        }
    }

    /// It lies there already, and he is in the middle of his work.
    pub fn is_under_way(&mut self) {
        self.works = 1.;
    }

    pub fn pose(&self) -> Mat4 {
        let [a, b] = [0.61, 0.83].map(|by| (self.clock * by * std::f32::consts::TAU / 1.9).sin());
        let nod = NODS * (self.works * (std::f32::consts::TAU * self.beat).sin() + 0.6 * b);
        let turn = Quat::from_euler(EulerRot::ZYX, self.way.to_angle(), -nod, ROLLS * a);
        Mat4::from_rotation_translation(turn, self.at.extend(0.012 * b))
    }

    /// How far each oar has swung, and how deep its blade is.
    fn swings(&self) -> [f32; 2] {
        let [goes, deep] = stroke(self.beat);
        let rest = 0.35;
        let swing = SWINGS * (1. - 2. * goes);
        let dip = DIPS[1] + (DIPS[0] - DIPS[1]) * deep;
        let works = self.works.clamp(0., 1.);
        // He lets the blades hang over the water when he does not row.
        [
            rest + (swing - rest) * works,
            DIPS[1] + (dip - DIPS[1]) * works,
        ]
    }

    /// The oars, that on the left side of the boat first.
    pub fn oars(&self) -> [Mat4; 2] {
        let [swing, dip] = self.swings();
        let boat = self.pose();
        [1., -1.].map(|side| {
            let pin = PINS * Vec3::new(1., side, 1.);
            // Out over the side, and forward as far as it has swung.
            let out = std::f32::consts::FRAC_PI_2 * side;
            boat * Mat4::from_translation(pin)
                * Mat4::from_rotation_z(out - side * swing)
                * Mat4::from_rotation_y(-dip)
        })
    }

    /// Where his fists are on them, the right one first, and which way the oar
    /// runs out through each. He looks to the stern, so his right hand has the
    /// oar on the left side of the boat.
    pub fn fists(&self) -> [[Vec3; 2]; 2] {
        self.oars().map(|oar| {
            [
                oar.transform_point3(Vec3::NEG_X * (INBOARD - 0.055)),
                oar.transform_vector3(Vec3::NEG_X).normalize(),
            ]
        })
    }

    /// How he goes forward and back over his oars, and how the others sit.
    pub fn lean(&self, rows: bool) -> Lean {
        if !rows {
            let since = std::f32::consts::TAU * self.beat;
            return Lean {
                ahead: 0.025 * self.works * since.cos(),
                left: 0.,
            };
        }
        let [goes, _] = stroke(self.beat);
        let bent = LEANS[0] + (LEANS[1] - LEANS[0]) * goes;
        let still = 0.12;
        Lean {
            ahead: still + (bent - still) * self.works.clamp(0., 1.),
            left: 0.,
        }
    }

    /// The place of the man at the oars, or that in the stern, and the way there
    /// from the shore.
    pub fn perch(&self, rows: bool, ground: impl Fn(Vec2) -> f32) -> Perch {
        let pose = self.pose();
        let seat = SEATS[usize::from(!rows)];
        let looks = if rows { -1. } else { 1. };
        let point = |p: Vec3| pose.transform_point3(p);
        let along = |x: f32| pose.transform_vector3(Vec3::X * x).normalize();
        let out = self.land * self.way.perp();
        let board = seat.with_z(FEET) + Vec3::X * (looks * AHEAD);
        let foot = self.at + seat.x * self.way + 1.36 * out;
        // He steps on the board beside his seat first, over the side.
        let step = Vec3::new(seat.x + 0.5 * looks * AHEAD, self.land * 0.48, FEET);
        let rim = |x: f32| point(Vec3::new(seat.x + x, self.land * 0.83, 0.55));
        // Whoever looks over the side has the way of the boat to his right or to
        // his left.
        let right = -out.perp().dot(self.way);
        let holds = [right, -right].map(|side| [rim(0.17 * side), along(-side)]);
        Perch {
            from: foot.extend(ground(foot)),
            faces: -out,
            step: point(step),
            board: point(board),
            seat: point(seat),
            ahead: looks * self.way,
            edge: 0.12,
            holds,
            grip: Grip::Rail(0.),
        }
    }

    pub fn solids(&self) -> [Obstacle; 2] {
        let body = |ahead: f32, long: f32, wide: f32| Obstacle {
            centre: self.at + ahead * self.way,
            along: self.way,
            half: Vec2::new(long, wide),
        };
        [body(0., 1.9, 0.84), body(0., 2.9, 0.5)]
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_stroke_goes_round_without_a_jolt_and_pulls_through_the_water() {
        let all: Vec<_> = (0..=400).map(|k| stroke(k as f32 / 400.)).collect();
        for two in all.windows(2) {
            assert!((two[0][0] - two[1][0]).abs() < 0.02 && (two[0][1] - two[1][1]).abs() < 0.08);
        }
        assert!((all[0][0] - all[400][0]).abs() < 1e-3 && (all[0][1] - all[400][1]).abs() < 0.02);
        // While the blades are deep they go to the stern.
        let deep = all.windows(2).filter(|two| two[0][1] > 0.97);
        assert!(deep.clone().count() > 60);
        assert!(deep.into_iter().all(|two| two[1][0] >= two[0][0]));
    }

    #[test]
    fn the_blades_are_in_the_water_only_while_he_pulls() {
        let mut boat = Boat::on(Vec2::ZERO, Vec2::Y, 1.);
        boat.is_under_way();
        let (mut low, mut high) = (0, 0);
        for k in 0..600 {
            boat.goes(Vec2::ZERO, Vec2::Y, 1., 1. / 60.);
            for (oar, side) in boat.oars().into_iter().zip([-1., 1.]) {
                let blade = oar.transform_point3(Vec3::X * 1.95);
                // The left side of a boat that looks north is in the west.
                assert!(blade.x * side > 1.8, "{blade}");
                let [_, deep] = stroke(boat.beat);
                if k > 120 && deep > 0.98 {
                    assert!(blade.z < 0.12, "{k}: {blade}");
                    low += 1;
                }
                if k > 120 && deep < 0.02 {
                    assert!(blade.z > 0.28, "{k}: {blade}");
                    high += 1;
                }
                let grip = oar.transform_point3(Vec3::NEG_X * INBOARD);
                assert!(grip.x * side > 0.05, "his fists meet: {grip}");
            }
        }
        assert!(low > 150 && high > 250);
    }

    #[test]
    fn they_sit_face_to_face_and_come_in_from_the_shore() {
        for land in [-1., 1.] {
            let boat = Boat::on(Vec2::new(5., 5.), Vec2::X, land);
            let [rows, sits] = [true, false].map(|rows| boat.perch(rows, |_| 0.1));
            assert!(rows.ahead.dot(sits.ahead) < -0.99);
            assert!((1.3..1.7).contains(&rows.seat.distance(sits.seat)));
            for perch in [rows, sits] {
                assert!((perch.from.y - 5.) * land > 1.2);
                assert!(
                    perch
                        .faces
                        .dot(perch.board.truncate() - perch.from.truncate())
                        > 0.
                );
                // The thumbs of both hands look to each other.
                let [right, left] = perch.holds;
                assert!((left[0] - right[0]).dot(right[1]) > 0.2);
                assert!((right[0] - left[0]).dot(left[1]) > 0.2);
            }
        }
    }
}
