//! The horses of the village. For now they stand on the green, each where he
//! has been left.
use super::*;
use crate::beasts::{Build, Pose as Bearing, stand};
use std::sync::Arc;

/// Where each of them stands, and where he looks from there.
const GREEN: [[f32; 4]; crate::scene::HERD] = [
    [13., 22., 9., 20.5],
    [15.8, 24.2, 13., 27.],
    [10.2, 25.6, 14., 28.],
];
/// Metres from which nobody sees that he breathes.
const FAR: f32 = 110.;
/// So near he can show at the edge of the picture, or throw a shadow into it.
const NEAR: f32 = 9.;

struct Horse {
    build: Arc<Build>,
    stands: stand::Spot,
    /// The pose that is on the card.
    last: Option<Frame>,
    /// A review holds him like this.
    held: Option<Bearing>,
}

#[derive(Default)]
pub(super) struct Horses {
    all: Vec<Horse>,
    /// Seconds since the first picture.
    clock: f64,
}

/// Whether somebody who looks through this lens sees anything move there.
fn seen(lens: &scene::Camera, at: Vec3) -> bool {
    let way = at + Vec3::Z * 0.8 - lens.eye;
    let far = way.length();
    // The corner of a wide picture lies half as far out again as its side.
    let wide = (0.75 * lens.fov.to_radians()).min(3.);
    far < NEAR || far < FAR && way.angle_between(lens.forward) < wide + (NEAR / far).atan()
}

impl Horses {
    pub fn settle(&mut self, scene: &Scene) {
        let builds = scene.actors.iter().filter_map(|a| a.beast.clone());
        let horse = |(build, [x, y, u, v]): (_, [f32; 4])| Horse {
            build,
            stands: stand::Spot {
                at: Vec2::new(x, y),
                to: Vec2::new(u, v),
            },
            last: None,
            held: None,
        };
        self.all = builds.zip(GREEN).map(horse).collect();
    }

    /// Let a review hold one of them in a pose, by degrees about X, Y and Z for
    /// each joint that it names.
    pub fn hold(&mut self, who: usize, bends: Option<&[(String, [f32; 3])]>) -> Result<()> {
        let horse = self.all.get_mut(who).context("no such horse")?;
        horse.last = None;
        let bearing = |bends: &[(String, [f32; 3])]| {
            let mut bearing = Bearing::default();
            for (name, degrees) in bends {
                let joint = horse.build.joint(name);
                bearing.bend(joint.with_context(|| format!("no joint {name}"))?, *degrees);
            }
            horse.build.hang(&mut bearing);
            anyhow::Ok(bearing)
        };
        horse.held = bends.map(bearing).transpose()?;
        Ok(())
    }
}

impl System for Horses {
    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        self.clock += f64::from(now.dt);
        for (horse, who) in self.all.iter_mut().zip(0..) {
            let at = horse
                .stands
                .at
                .extend(now.floor.ground_height(horse.stands.at));
            // The card does nothing for a pose that it has already.
            if horse.last.is_none() || seen(&now.lens, at) {
                let ground = |p| now.floor.ground_height(p);
                let mut frame = stand::stands(&horse.build, horse.stands, ground, self.clock, who);
                if let Some(held) = &horse.held {
                    let facing = frame.facing.unwrap_or_default();
                    frame = horse.build.frame(held, frame.root, facing, frame.time);
                }
                horse.last = Some(frame);
            }
            frames.extend(horse.last.clone());
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn nobody_moves_a_horse_that_nobody_sees() {
        let eye = Vec3::new(0., 0., 1.6);
        let lens = scene::Camera::new(eye, Vec3::new(0., 10., 1.6), 75.).unwrap();
        for (x, y, so) in [
            (0., 30., true),
            (25., 30., true),
            (0., -6., true),
            (0., -30., false),
            (60., 5., false),
            (0., 130., false),
        ] {
            assert_eq!(seen(&lens, Vec3::new(x, y, 0.)), so, "{x} {y}");
        }
    }
}
