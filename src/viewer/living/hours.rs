//! The light of the hour, eyes that get used to it, and waiting for another
//! hour.
use super::*;
use crate::{
    parish::{Kind, Moment},
    site::Interior,
};
use glam::{Vec2, Vec4};
use light::Light;

mod light;

/// Seconds of the village in one second: an hour takes four minutes.
pub(super) const PACE: f64 = 15.;
/// In a dark room they open by no more than this. C
const INDOORS: f32 = 9.5;
/// With a torch in his hand he sees by that at night, and they open so far. C
const LIT: f32 = 6.5;
/// Seconds in which they get used to its light, and the stops of a room that
/// is dark by day. C
const USED: f32 = 1.5;
const GLOOM: f32 = 3.;
/// How far he can be dazzled, and how blind he can be, in stops. C
const GLARE: f32 = 2.;
const BLIND: f32 = 6.;
/// Whoever is on a page is seen at every hour. Of what the ground at his
/// place lacks to so much light, in stops, this part is made up for. Beside a
/// torch so many stops are enough. C
const FAIR: f32 = 0.4;
/// A page never shows less than the village does, nor more than so many stops
/// above it. The picture is made for the village and has no more to give. C
const SHOWN: f32 = 3.;
const MADE_UP: f32 = 0.8;
const TORCH: f32 = 5.7;
/// He may shift his feet so far while he thinks about waiting, in metres.
const STAYS: f32 = 0.6;

/// What he can wait for.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Mark {
    Hour,
    Sunrise,
    Noon,
    Sunset,
    Midnight,
}

impl Mark {
    const ALL: [Self; 5] = [
        Self::Hour,
        Self::Sunrise,
        Self::Noon,
        Self::Sunset,
        Self::Midnight,
    ];

    fn line(self, now: Moment) -> &'static str {
        let time = match self {
            Self::Hour => "an hour",
            Self::Sunrise => "until sunrise",
            Self::Noon => "until noon",
            Self::Sunset => "until sunset",
            Self::Midnight => "until midnight",
        };
        let next = self.after(now).map_or("Do not wait", |_| "Longer");
        legend::kept(format!("Wait {time}       T   {next}"))
    }

    /// Seconds until then. What is almost here comes again tomorrow.
    fn ahead(self, now: Moment) -> f64 {
        let next = |hour: f64| {
            let soon = now.next(hour);
            if soon.since(now) > 600. {
                return soon.since(now);
            }
            soon.next(hour).since(now)
        };
        match self {
            Self::Hour => 3600.,
            Self::Sunrise => next(now.daylight()[0]),
            Self::Noon => next(12.),
            Self::Sunset => next(now.daylight()[1]),
            Self::Midnight => next(0.),
        }
    }

    /// The one that comes after this one. None after the last of them.
    fn after(self, now: Moment) -> Option<Self> {
        let later = |m: &Self| self == Self::Hour || m.ahead(now) > self.ahead(now);
        (Self::ALL[1..].iter().copied().filter(later))
            .min_by(|a, b| a.ahead(now).total_cmp(&b.ahead(now)))
    }
}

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
/// with the square of the distance, and the eyes make up for most of that. C
fn by_the_fire(light: f32) -> f32 {
    (1.2 - 0.85 * light.log2()).max(0.)
}

#[derive(Default)]
pub(super) struct Hours {
    /// All rooms, and whether a fire burns in them.
    rooms: Vec<Interior>,
    warm: Vec<bool>,
    /// Where the fires are and how strong they burn.
    fires: Vec<Vec4>,
    eyes: Eyes,
    /// How far they live by the torch in his hand, up to one.
    torch: f32,
    /// The hour and the place of the last picture.
    last: Option<(Moment, Vec3)>,
    /// What he thinks of waiting for, and where he stood when he began.
    waits: Option<(Mark, Vec2)>,
}

impl Hours {
    pub fn pace(&self, _parish: &Parish) -> f64 {
        PACE
    }

    /// The question how long he waits stands before his eyes.
    pub fn asks(&self) -> bool {
        self.waits.is_some()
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

    /// How many stops the eyes open for the light at this place, if they open
    /// by `open` under the sky, and altogether by `most`.
    fn goal(&self, at: Vec3, open: f32, most: f32) -> f32 {
        let (stops, fire) = self.room(at);
        let goal = (stops + open).min(most);
        let light = |f: &Vec4| f.w / f.truncate().distance_squared(at).max(0.25);
        let by_fire = stops + by_the_fire(self.fires.iter().map(light).sum());
        goal + fire * (goal.min(by_fire) - goal)
    }

    /// The same for a man on a page.
    fn goal_for(&self, him: Vec3, light: &Light, torch: bool) -> f32 {
        let indoors = self.room(him).0.min(1.);
        let dark = (FAIR / light.ground(indoors)).log2() - light.open;
        let open = light.open + MADE_UP * dark.max(0.);
        self.goal(him, open, if torch { TORCH } else { f32::MAX })
    }

    /// A page shows him in the light that falls on him, wherever the lens
    /// stands. The village around him keeps its own.
    pub fn show_him(&self, him: Vec3, parish: &Parish, pose: &mut Pose) {
        let light = Light::of(&parish.now.heavens(), pose.weather.deck);
        let near = |at: Vec4| at.truncate().distance(him) < 2.;
        let torch = (pose.flames.iter()).any(|flame| flame.power > 0.3 && near(flame.line[0]));
        let goal = self.goal_for(him, &light, torch);
        let (stops, _) = self.room(pose.camera.eye);
        if let Some(hour) = &mut pose.hour {
            hour.shown = (goal - stops - hour.eyes.log2()).clamp(0., SHOWN);
        }
    }
}

impl System for Hours {
    fn offers(&self, now: &Now) -> Vec<Offer> {
        // It is right before his eyes, so nothing else is nearer.
        let offer = |(mark, _): (Mark, Vec2)| Offer {
            at: now.view.eye + 0.01 * now.view.forward,
            reach: 1.,
            line: mark.line(now.parish.now),
            id: 0,
        };
        self.waits.map(offer).into_iter().collect()
    }

    fn take(&mut self, _id: usize, now: &mut Now) -> Result<()> {
        if let Some((mark, _)) = self.waits.take() {
            now.let_pass(mark.ahead(now.parish.now), false);
        }
        Ok(())
    }

    fn press(&mut self, key: K, now: &mut Now) -> Result<bool> {
        if key != K::KeyT {
            return Ok(false);
        }
        if now.fights() {
            now.say("You cannot wait during a fight");
            return Ok(true);
        }
        if now.is_held_up() {
            return Ok(true);
        }
        let next = match self.waits {
            Some((mark, _)) => mark.after(now.parish.now),
            None => Some(Mark::Hour),
        };
        self.waits = next.map(|mark| (mark, now.view.eye.truncate()));
        Ok(true)
    }

    fn advance(&mut self, now: &mut Now, _frames: &mut Vec<Frame>) -> Result<()> {
        let stays = |at: Vec2| at.distance(now.view.eye.truncate()) < STAYS;
        let busy = now.fights() || now.parish.sought();
        self.waits = self.waits.filter(|(_, at)| !busy && stays(*at));
        let (moment, eye) = (now.parish.now, now.lens.eye);
        let Light { open, dark, .. } = Light::of(&moment.heavens(), now.weather.deck);
        let torch = now.parish.man.torch.as_ref().filter(|it| it.lit);
        let torch = torch.and_then(|it| now.kinds.of(it));
        let lives = f32::from(u8::from(torch.is_some_and(Kind::is_torch)));
        // After an hour in the dark, or at another place, they are used to it.
        let same =
            |(then, at): (Moment, Vec3)| moment.since(then).abs() < 120. && at.distance(eye) < 2.;
        if !self.last.is_some_and(same) {
            (self.eyes, self.torch) = (Eyes::default(), lives);
        }
        self.torch += (lives - self.torch) * (1. - (-now.dt / USED).exp());
        self.last = Some((moment, eye));
        let goal = self.goal(eye, open, INDOORS.max(open));
        // Beside a hearth it only keeps them from opening further.
        let fire = self.room(eye).1;
        let by_torch = LIT + fire * (goal.min(LIT) - LIT);
        let goal = goal + self.torch * dark * (by_torch - goal);
        self.eyes.follow(goal, now.dt);
        Ok(())
    }

    fn show(&self, parish: &Parish, _objects: &mut Objects, pose: &mut Pose) {
        let light = Light::of(&parish.now.heavens(), pose.weather.deck);
        let (stops, fire) = self.room(pose.camera.eye);
        let eyes = self.eyes.0.unwrap_or(stops) - stops;
        // In a dark room they get used to its colour by day too.
        let near = self.torch * (stops / GLOOM).min(1.);
        light.show(pose, eyes, fire.max(self.torch), near);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Date, Thing};

    fn on(day: i64, hour: f64) -> Moment {
        let (year, month) = (1368, 9);
        Moment::at(Date { year, month, day }, hour)
    }

    #[test]
    fn he_waits_for_the_marks_in_the_order_in_which_they_come() {
        let marks = |now: Moment| {
            let mut all = vec![Mark::Hour];
            while let Some(next) = all[all.len() - 1].after(now) {
                assert!(all.len() < 6);
                all.push(next);
            }
            all
        };
        use Mark::*;
        assert_eq!(marks(on(5, 9.)), [Hour, Noon, Sunset, Midnight, Sunrise]);
        assert_eq!(marks(on(5, 14.)), [Hour, Sunset, Midnight, Sunrise, Noon]);
        assert_eq!(marks(on(5, 2.)), [Hour, Sunrise, Noon, Sunset, Midnight]);
        // Five minutes before noon he can wait for the next noon.
        let late = on(5, 11.92);
        assert_eq!(marks(late), [Hour, Sunset, Midnight, Sunrise, Noon]);
        assert!((Noon.ahead(late) - 24.08 * 3600.).abs() < 1.);
        assert_eq!(Sunset.line(late), "Wait until sunset       T   Longer");
        assert_eq!(Noon.line(late), "Wait until noon       T   Do not wait");
        for mark in Mark::ALL {
            let now = on(5, 9.);
            let then = now.after(mark.ahead(now));
            let [rise, set] = then.daylight();
            let hour = [10., rise, 12., set, 0.][mark as usize];
            assert!((then.hour() - hour).abs() < 0.05, "{mark:?}");
        }
    }

    #[test]
    fn he_can_wait_beside_a_gate_that_wants_the_same_key() {
        let leaf = serde_json::json!({
            "part": "Leaf", "pivot": [1., 1., 0.], "horn": [0., 1., 0.9], "turn": 1.5
        });
        let gate = serde_json::json!({ "leaves": [leaf, leaf] });
        let mut gate: gate::Gate = serde_json::from_value(gate).unwrap();
        let view = scene::Camera::new(1.6 * Vec3::Z, Vec3::new(0., 1., 0.9), 60.).unwrap();
        assert!(gate.hint(view, false).starts_with('X'));
        let mut floor = Footing::level([Vec2::splat(-9.), Vec2::splat(9.)], Vec2::ZERO).unwrap();
        let mut living = Living::new(vec!["william".into()], &[], None).unwrap();
        let walk = crate::people::tests::level(0.);
        for (key, hint) in [(K::KeyT, "X   Wait an hour"), (K::KeyX, "")] {
            for pressed in [true, false] {
                let around = Around {
                    floor: &mut floor,
                    bout: None,
                    errand: None,
                    gate: Some(&mut gate),
                    view,
                    lens: view,
                    weather: Default::default(),
                };
                if pressed {
                    assert!(living.press(key, around));
                } else {
                    let mut frames = vec![walk.sample(0.)];
                    living.advance(0.02, around, &mut frames).unwrap();
                }
            }
            assert!(living.hint().starts_with(hint));
        }
        assert_eq!(living.passage.unwrap().seconds, 3600.);
    }

    #[test]
    fn a_man_on_a_page_can_be_seen_at_every_hour() {
        let room: Interior = serde_json::from_value(serde_json::json!({
            "center": [0., 0., 1.5], "half": [5., 2.2, 2.], "angle": 0., "stops": 5., "openings": []
        }))
        .unwrap();
        let hours = |fires: Vec<Vec4>| Hours {
            rooms: vec![room.clone()],
            warm: vec![!fires.is_empty()],
            fires,
            ..Hours::default()
        };
        let (dark, warm) = (hours(vec![]), hours(vec![Vec4::new(2., 0., 0.1, 0.86)]));
        let [lane, house] = [20., 0.].map(|x| Vec3::new(x, 0., 1.3));
        for half in 0..48 {
            let hour = f64::from(half) / 2.;
            let light = Light::of(&on(5, hour).heavens(), 0.);
            for (him, stops, indoors) in [(lane, 0., 0.), (house, 5., 1.)] {
                let goal = dark.goal_for(him, &light, false);
                let looks = (goal - stops + light.ground(indoors).log2()).exp2();
                assert!((0.1..1.05).contains(&looks), "{hour} {him} {looks}");
                // By day a page looks like everything else.
                let more = goal - dark.goal(him, light.open, f32::MAX);
                assert!(
                    more >= 0. && (!(7. ..17.).contains(&hour) || more < 0.3),
                    "{hour} {more}"
                );
                assert!(dark.goal_for(him, &light, true) <= TORCH.min(goal));
            }
            // The light of a fire is enough at night, and by day it is nothing.
            let by_fire = warm.goal_for(house, &light, false);
            assert!((4.9..8.5).contains(&by_fire), "{hour} {by_fire}");
        }
    }

    #[test]
    fn a_fire_keeps_the_eyes_from_opening_and_less_so_from_afar() {
        let at = |metres: f32| by_the_fire(0.86 / (metres * metres));
        assert!((at(1.) - 1.4).abs() < 0.1 && (at(4.) - at(2.) - 1.7).abs() < 1e-4);
        // By day a fire changes nothing, however near he is.
        assert!(at(0.5) >= 0.);
        assert_eq!(3f32.min(by_the_fire(0.)), 3.);
    }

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

    #[test]
    fn by_his_own_torch_he_sees_less_of_the_night_and_the_same_of_the_day() {
        let room = Scene::load(std::path::Path::new("fixtures/room/room.json")).unwrap();
        let room = room.pose(motion::Time::at(0.)).unwrap();
        let walk = crate::people::tests::level(0.);
        let seen = |hour: f64, lit: bool, hz: f32| {
            let mut floor =
                Footing::level([Vec2::splat(-9.), Vec2::splat(9.)], Vec2::ZERO).unwrap();
            let mut living = Living::new(vec!["william".into()], &[], None).unwrap();
            living.parish.now = on(5, hour);
            living.parish.man.torch = Some(Thing {
                lit,
                ..Thing::new("torch")
            });
            let view = scene::Camera::new(1.6 * Vec3::Z, Vec3::new(0., 1., 1.6), 60.).unwrap();
            for _ in 0..(8. * hz) as usize {
                let around = Around {
                    floor: &mut floor,
                    bout: None,
                    errand: None,
                    gate: None,
                    view,
                    lens: view,
                    weather: Default::default(),
                };
                let mut frames = vec![walk.sample(0.)];
                living.advance(1. / hz, around, &mut frames).unwrap();
            }
            let mut pose = room.clone();
            (living.systems.hours).show(&living.parish, &mut living.objects, &mut pose);
            pose.hour.unwrap()
        };
        for hz in [30., 60., 144.] {
            let [dark, lit] = [false, true].map(|lit| seen(23., lit, hz));
            println!(
                "{hz}: eyes {} and {}, sky {} and {}",
                dark.eyes, lit.eyes, dark.sky, lit.sky
            );
            assert!((lit.eyes.log2() - LIT).abs() < 0.05 && lit.eyes > dark.eyes);
            assert!(lit.sky < 0.2 * dark.sky && lit.words[5].w > 0.95 && dark.words[5].w < 0.4);
            let [dark, lit] = [false, true].map(|lit| seen(12., lit, hz));
            assert!((lit.eyes - dark.eyes).abs() < 1e-3 && (lit.sky - dark.sky).abs() < 1e-3);
            assert_eq!(lit.words[5].w, dark.words[5].w);
        }
    }
}
