//! The light of the hour, eyes that get used to it, and waiting for another
//! one.
use super::*;
use crate::{parish::Moment, site::Interior};
use glam::Vec4;
use light::Light;

mod light;

/// Seconds of the village in one second: an hour takes four minutes.
const PACE: f64 = 15.;
/// In a dark room they open by no more than this. C
const INDOORS: f32 = 7.;
/// How far he can be dazzled, and how blind he can be, in stops. C
const GLARE: f32 = 2.;
const BLIND: f32 = 6.;

/// How far the eyes have opened, in stops, the room they are in included.
#[derive(Clone, Copy, Default)]
struct Eyes(Option<f32>);

impl Eyes {
    /// They close in a moment and open in a few seconds.
    fn follow(&mut self, goal: f32, dt: f32) {
        let from = (self.0.unwrap_or(goal)).clamp(goal - BLIND, goal + GLARE);
        let seconds = if from < goal { 1.5 } else { 0.35 };
        self.0 = Some(goal + (from - goal) * (-dt / seconds).exp());
    }
}

/// How many stops the eyes open in the light of a fire and no other. It falls
/// with the square of the distance, and the eyes make up for half of that. C
fn by_the_fire(light: f32) -> f32 {
    0.9 - 0.5 * light.log2()
}

#[derive(Default)]
pub(super) struct Hours {
    /// All rooms, and whether a fire burns in them.
    rooms: Vec<Interior>,
    warm: Vec<bool>,
    /// Where the fires are and how strong they burn.
    fires: Vec<Vec4>,
    eyes: Eyes,
    /// The hour and the place of the last picture.
    last: Option<(Moment, Vec3)>,
}

impl Hours {
    pub fn pace(&self, _parish: &Parish) -> f64 {
        PACE
    }

    pub fn settle(&mut self, scene: &Scene) {
        self.rooms = (scene.site.as_ref()).map_or(vec![], |site| site.interiors.clone());
        self.fires = (scene.hearths().iter()).map(|f| Vec4::from(*f)).collect();
        let burns =
            |room: &Interior| (self.fires.iter()).any(|fire| room.margin(fire.truncate()) > -0.3);
        // Bays of one hall have the same doors and windows.
        let one = |a: &Interior, b: &Interior| !a.openings.is_empty() && a.openings == b.openings;
        self.warm = (self.rooms.iter())
            .map(|room| burns(room) || self.rooms.iter().any(|b| one(room, b) && burns(b)))
            .collect();
    }

    /// The stops of the room around this place, and how much of its light
    /// comes from a fire.
    fn room(&self, eye: Vec3) -> (f32, f32) {
        let (stops, room) = Interior::at_eye(&self.rooms, eye);
        let warm = room.is_some_and(|room| {
            (self.rooms.iter().zip(&self.warm)).any(|(r, warm)| *warm && std::ptr::eq(r, room))
        });
        let inside = room.map_or(0., |room| (stops / room.stops).min(1.));
        (stops, if warm { inside } else { 0. })
    }
}

impl System for Hours {
    fn press(&mut self, key: K, now: &mut Now) -> Result<bool> {
        if key == K::KeyT {
            now.let_pass(3600., false);
        }
        Ok(key == K::KeyT)
    }

    fn advance(&mut self, now: &mut Now, _frames: &mut Vec<Frame>) -> Result<()> {
        let (moment, eye) = (now.parish.now, now.lens.eye);
        let (stops, fire) = self.room(eye);
        let open = Light::of(&moment.heavens(), now.weather.deck).open;
        // After an hour in the dark, or at another place, they are used to it.
        let same =
            |(then, at): (Moment, Vec3)| moment.since(then).abs() < 120. && at.distance(eye) < 2.;
        if !self.last.is_some_and(same) {
            self.eyes = Eyes::default();
        }
        self.last = Some((moment, eye));
        let goal = (stops + open).min(INDOORS.max(open));
        let light = |f: &Vec4| f.w / f.truncate().distance_squared(eye).max(0.25);
        let by_fire = stops + by_the_fire(self.fires.iter().map(light).sum());
        let goal = goal + fire * (goal.min(by_fire) - goal);
        self.eyes.follow(goal, now.dt);
        Ok(())
    }

    fn show(&self, parish: &Parish, _objects: &mut Objects, pose: &mut Pose) {
        let light = Light::of(&parish.now.heavens(), pose.weather.deck);
        let (stops, fire) = self.room(pose.camera.eye);
        let eyes = self.eyes.0.unwrap_or(stops) - stops;
        light.show(pose, eyes, fire);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn eyes_open_slowly_and_close_fast_at_any_rate() {
        let after = |goals: [f32; 2], seconds: f32, hz: f32| {
            let mut eyes = Eyes::default();
            eyes.follow(goals[0], 1. / hz);
            assert_eq!(eyes.0, Some(goals[0]));
            for _ in 0..(seconds * hz).round() as usize {
                eyes.follow(goals[1], 1. / hz);
            }
            eyes.0.unwrap()
        };
        for hz in [30., 60., 144.] {
            let same = |goals, seconds| {
                let now = after(goals, seconds, hz);
                assert!((now - after(goals, seconds, 60.)).abs() < 0.01);
                now
            };
            // Into a house, and out of it again.
            assert!(same([0., 3.4], 0.5) < 1.2 && same([0., 3.4], 6.) > 3.3);
            assert!(same([3.4, 0.], 0.5) < 0.6 && same([3.4, 0.], 2.) < 0.02);
            // However great the change, he is not blind or dazzled for long.
            assert!(same([0., 9.], 1. / 6.) > 3. && same([9., 0.], 1. / 6.) < 2.);
        }
    }
}
