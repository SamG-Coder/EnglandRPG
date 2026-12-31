//! Who keeps watch, and where nobody else has any business: the lane at night,
//! where the neighbours go round by turns, and the lord's barn as long as two
//! of his men guard the corn in it.
use super::Parish;
use glam::Vec2;

/// The lord's men at his barn, and the one for whom they keep what is in it.
/// C, see `assets/life/outsiders.json`.
pub const GUARDS: [&str; 2] = ["philip-spynk", "edmund-tuke"];
pub const LORD: &str = "gilbert";

/// The barn of the North Manor as it stands: its middle, the way that it
/// points, half of its length and of its width, and the middle of each door,
/// in metres. From `tools/blender/holding_manor.py`.
const MIDDLE: Vec2 = Vec2::new(-47.95, 129.32);
const POINTS: f32 = 1.680752;
const HALF: Vec2 = Vec2::new(14.36, 4.11);
const DOORS: [Vec2; 5] = [
    Vec2::new(-51.27, 123.57),
    Vec2::new(-52.30, 132.86),
    Vec2::new(-49.51, 143.41),
    Vec2::new(-43.46, 124.43),
    Vec2::new(-44.48, 133.73),
];
/// The leaves of its two south doors and the axes of their hinges, where they
/// stand open. A scene of the story can shut them. (`tools/blender/barn_leaves.py`)
pub const LEAVES: [(&str, Vec2); 4] = [
    ("barn-leaf-1", Vec2::new(-51.662, 125.096)),
    ("barn-leaf-2", Vec2::new(-51.319, 121.989)),
    ("barn-leaf-3", Vec2::new(-43.079, 123.020)),
    ("barn-leaf-4", Vec2::new(-43.397, 125.904)),
];
/// So near to the middle of a door he wants to go in, and so near to the walls
/// he has no business after dark. C
const DOORWAY: f32 = 2.2;
const GROUNDS: f32 = 15.;
/// The sine of the sun's height at which it is night, seven degrees below the
/// horizon, and the heights between which somebody who stands outside takes up
/// his lantern or puts it down, one and six degrees below it.
const DUSK: f32 = -0.1219;
const TWILIGHT: [f32; 2] = [-0.0175, -0.1045];
/// How the places of the watch in the village begin.
const LANE: &str = "watch-";

/// What somebody keeps watch over.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Post {
    Lane,
    Barn,
}

/// Metres from the walls of the barn, and none within them.
pub fn from_barn(at: Vec2) -> f32 {
    let at = Vec2::from_angle(-POINTS).rotate(at - MIDDLE).abs() - HALF;
    at.max(Vec2::ZERO).length()
}

impl Parish {
    /// It is so dark that people carry a light when they go out.
    pub fn is_dark(&self) -> bool {
        self.place.heavens(self.now).sun.z < DUSK
    }

    /// Whether somebody who keeps watch outside wants a lantern, and whether he
    /// cannot wait with that any longer. Between the two he takes it up in the
    /// evening and puts it down in the morning when it suits him.
    pub fn needs_light(&self) -> [bool; 2] {
        let high = self.place.heavens(self.now).sun.z;
        let [day, night] = TWILIGHT;
        let least = if self.now.hour() > 12. { day } else { night };
        [high < least, high > day || high < night]
    }

    /// What he keeps watch over now, if he does. The lord's men do so as long
    /// as they are awake.
    pub fn keeps(&self, who: &str) -> Option<Post> {
        let it = self.folk.get(who).filter(|it| it.awake())?;
        if self.is_dead(who) {
            None
        } else if GUARDS.contains(&who) {
            Some(Post::Barn)
        } else {
            it.place.starts_with(LANE).then_some(Post::Lane)
        }
    }

    /// Whether the lord's men let nobody go there: into the barn, and after
    /// dark not even near it.
    pub fn is_shut(&self, at: Vec2) -> bool {
        if self.may_enter_the_barn() {
            return false;
        }
        let far = from_barn(at);
        far <= 0.
            || DOORS.iter().any(|door| door.distance(at) < DOORWAY)
            || far < GROUNDS && self.is_dark()
    }
}

#[cfg(test)]
mod tests {
    use super::super::{Act, Rounds, folk::tests::parish};
    use super::*;

    #[test]
    fn by_day_the_barn_is_shut_and_after_dark_the_ground_around_it() {
        let [day, night] = [14., 23.].map(|hour| parish(hour, &[]));
        assert!(!day.is_dark() && night.is_dark());
        // The first morning is light enough to go out without a lantern.
        assert!(!parish(5., &[]).is_dark());
        let needs = [&day, &night].map(Parish::needs_light);
        assert_eq!(needs, [[false, true], [true, true]]);
        let needs = [18.7, 5.2].map(|hour| parish(hour, &[]).needs_light());
        assert_eq!(needs, [[true, false], [false, false]]);
        // On its floor and in each of its doors.
        assert!(from_barn(Vec2::new(-47.4, 124.)) == 0.);
        for at in DOORS.into_iter().chain([MIDDLE]) {
            assert!(day.is_shut(at) && night.is_shut(at));
        }
        // Whoever speaks with one of its men at the door may stand there by
        // day.
        let rounds = Rounds::all();
        let door = rounds.place("manor-door").unwrap();
        for who in GUARDS {
            let [at, side] = rounds.spot(rounds.number(who).unwrap(), door);
            assert!(!day.is_shut(at) && !day.is_shut(at + 1.5 * side));
            assert!(night.is_shut(at + 1.5 * side));
        }
        // The lanes that lead past it are free at every hour.
        let far = |lane: &Vec<Vec2>| {
            let near = lane.iter().map(|at| from_barn(*at));
            near.fold(f32::MAX, f32::min)
        };
        let least = rounds.lanes.iter().map(far).fold(f32::MAX, f32::min);
        assert!(least > GROUNDS, "{least}");
    }

    #[test]
    fn whoever_is_on_watch_keeps_the_lane_and_the_lords_men_the_barn() {
        let south = [0., -1.];
        let watch = Some(Act::Watch);
        let it = parish(
            23.,
            &[
                ("alan", [0., 0.], south, "watch-round-3", None),
                ("walter", [0., 9.], south, "watch-south", watch),
                ("nicholas", [9., 0.], south, "west-6-bed", Some(Act::Sleep)),
                (GUARDS[0], [0., 30.], south, "manor-door", watch),
                (GUARDS[1], [0., 33.], south, "bed", Some(Act::Sleep)),
            ],
        );
        let keeps = |who| it.keeps(who);
        assert_eq!([keeps("alan"), keeps("walter")], [Some(Post::Lane); 2]);
        assert_eq!([keeps("nicholas"), keeps(GUARDS[1])], [None; 2]);
        assert_eq!(keeps(GUARDS[0]), Some(Post::Barn));
    }
}
