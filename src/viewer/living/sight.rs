//! Whoever is far away behind a house or a hill is not in the picture. He goes
//! on with his day, but until somebody could see him again the card has no
//! structures for him (`accel/moving.rs`). That is room for the next place on
//! the road (`viewer/locks.rs`).
use super::{Footing, Pose, Scene, people, scene::Camera};
use crate::footing::EYE;
use glam::{Vec2, Vec3};

/// Nearer than this everybody is there, as `Camera::away` counts metres. His
/// shadow or a mirror could show him before he does so himself.
const NEAR: f32 = 60.;
/// He goes after so many seconds in which nobody could have seen him.
const UNSEEN: f32 = 3.;
/// He is looked for so far to either side of him, at his knees and as high as
/// a rider's head, in metres. So he is there before he comes round the corner.
const ASIDE: f32 = 1.5;
const HEIGHTS: [f32; 3] = [0.5, EYE, 2.6];
/// So many are looked for in one picture, one after the other.
const AT_ONCE: usize = 4;
/// If the lens moves so far between two pictures, it is somewhere else.
const LEAP: f32 = 10.;

#[derive(Default)]
pub(super) struct Sight {
    /// For how many seconds nobody could have seen each of them. The light
    /// forms of a crowd take hardly any room, so they are always there.
    unseen: Vec<Option<f32>>,
    /// Whose turn it is.
    next: usize,
    eye: Option<Vec3>,
}

/// Something of him could show in a picture from there.
fn shows(at: Vec3, eye: Vec3, floor: &Footing) -> bool {
    let aside = ASIDE * (at - eye).truncate().normalize_or(Vec2::X).perp();
    [Vec2::ZERO, aside, -aside].into_iter().any(|by| {
        let foot = at.truncate() + by;
        let ground = floor.ground_height(foot);
        (HEIGHTS.iter()).any(|up| floor.in_sight(eye, foot.extend(ground + up)))
    })
}

impl Sight {
    pub fn settle(&mut self, scene: &Scene) {
        let mut unseen = vec![None; scene.actors.len()];
        scene.heavy().into_iter().for_each(|i| unseen[i] = Some(0.));
        *self = Self::of(unseen);
    }

    fn of(unseen: Vec<Option<f32>>) -> Self {
        Self {
            unseen,
            ..Self::default()
        }
    }

    /// `men` are the places of everybody, the player first and the horses last.
    pub fn advance(&mut self, dt: f32, lens: &Camera, floor: &Footing, men: &[Vec3]) {
        let before = self.eye.replace(lens.eye);
        let leap = before.is_none_or(|it| it.distance(lens.eye) > LEAP);
        let mut all = self.unseen.iter_mut().zip(men).collect::<Vec<_>>();
        for (unseen, at) in &mut all {
            let near = lens.away(**at) < NEAR;
            **unseen = unseen.map(|it| if near { 0. } else { it + dt });
        }
        let first = self.next;
        let count = all.len();
        let mut turns = if leap { count } else { AT_ONCE };
        for k in (0..count).map(|k| (first + k) % count) {
            let (unseen, at) = &mut all[k];
            let Some(seconds) = unseen.as_mut().filter(|it| **it > 0. || leap) else {
                continue;
            };
            if turns == 0 {
                break;
            }
            turns -= 1;
            self.next = k + 1;
            if lens.away(**at) < NEAR || shows(**at, lens.eye, floor) {
                *seconds = 0.;
            } else if leap {
                // There is no last picture in which he was.
                *seconds = f32::INFINITY;
            }
        }
    }

    /// After everybody has been dressed.
    pub fn show(&self, pose: &mut Pose) {
        for (k, dress) in pose.dress.iter_mut().enumerate() {
            if self.is_gone(k) {
                *dress = people::GONE;
            }
        }
    }

    fn is_gone(&self, who: usize) -> bool {
        let unseen = self.unseen.get(who).copied().flatten();
        unseen.is_some_and(|it| it > UNSEEN)
    }
}

#[test]
fn whoever_goes_was_out_of_sight_and_comes_back_before_he_shows() {
    const HZ: f32 = 60.;
    let edge = Vec2::splat(200.);
    let floor = Footing::level([-edge, edge], Vec2::ZERO).unwrap();
    let floor = floor.with_solids(&[[50., -40., 51., 40.]]);
    let eye = Vec3::Z * EYE;
    let lens = Camera::new(eye, eye + Vec3::X, 60.).unwrap();
    let mut sight = Sight::of(vec![None, Some(0.), Some(0.), Some(0.), None]);
    // One goes along behind the wall, one stands beside it, one stands behind
    // it but near by, and the last one has a light form.
    let men = |y: f32| {
        let at = [[0., 0.], [90., y], [100., 90.], [55., 0.], [90., 0.]];
        at.map(|at| Vec2::from(at).extend(0.))
    };
    let (mut went, mut came, mut gone) = (0, 0, false);
    for k in 0..(75. * HZ) as u32 {
        // Out of the open, behind the wall and out again, at a run.
        let y = -120. + 4. * k as f32 / HZ;
        let men = men(y.min(120.));
        sight.advance(1. / HZ, &lens, &floor, &men);
        let plain = floor.in_sight(eye, men[1] + Vec3::Z * EYE);
        assert!(!(plain && sight.is_gone(1)), "he is missing at {y} m");
        assert!([0, 2, 3, 4].iter().all(|&k| !sight.is_gone(k)));
        let was = std::mem::replace(&mut gone, sight.is_gone(1));
        went += u32::from(gone && !was);
        came += u32::from(was && !gone);
    }
    assert_eq!((went, came), (1, 1));
    // In a place that he has just come to nobody waits for that.
    let mut sight = Sight::of(vec![None, Some(0.), Some(0.)]);
    sight.advance(0., &lens, &floor, &men(0.)[..3]);
    assert!(sight.is_gone(1) && !sight.is_gone(2));
}
