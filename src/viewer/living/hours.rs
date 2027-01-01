//! The light of the hour, eyes that get used to it, and waiting for another
//! hour.
use super::*;
use crate::{parish::Moment, site::Interior};
use eyes::{Eyes, Place};
use glam::Vec2;
use light::Light;

pub(super) use eyes::Look;

mod eyes;
mod light;

/// Seconds of the village in one second: an hour takes four minutes.
pub(in crate::viewer) const PACE: f64 = 15.;
/// By so many stops at the most a face is helped out of the shade. C
const FAVOUR: f32 = 2.8;
/// So much of the loss of colour in the dark is left while they speak, and so
/// much of the blue that lies over a night. At dusk the light is blue by itself.
/// The lens is set half way to that light and takes some of its blue away. C
const COLOURS: f32 = 0.3;
const BLUE: [f32; 2] = [-0.28, 0.3];
/// Half the width of a man on a page, in metres.
const HALF: f32 = 0.3;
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

    fn line(self, now: Moment, place: parish::Place) -> &'static str {
        let time = match self {
            Self::Hour => "an hour",
            Self::Sunrise => "until sunrise",
            Self::Noon => "until noon",
            Self::Sunset => "until sunset",
            Self::Midnight => "until midnight",
        };
        let next = self.after(now, place).map_or("Do not wait", |_| "Longer");
        legend::kept(format!("Wait {time}       T   {next}"))
    }

    /// Seconds until then. What is almost here comes again tomorrow.
    fn ahead(self, now: Moment, place: parish::Place) -> f64 {
        let next = |hour: f64| {
            let soon = now.next(hour);
            if soon.since(now) > 600. {
                return soon.since(now);
            }
            soon.next(hour).since(now)
        };
        match self {
            Self::Hour => 3600.,
            Self::Sunrise => next(place.daylight(now)[0]),
            Self::Noon => next(12.),
            Self::Sunset => next(place.daylight(now)[1]),
            Self::Midnight => next(0.),
        }
    }

    /// The one that comes after this one. None after the last of them.
    fn after(self, now: Moment, place: parish::Place) -> Option<Self> {
        let later = |m: &Self| self == Self::Hour || m.ahead(now, place) > self.ahead(now, place);
        (Self::ALL[1..].iter().copied().filter(later))
            .min_by(|a, b| a.ahead(now, place).total_cmp(&b.ahead(now, place)))
    }
}

#[derive(Default)]
pub(super) struct Hours {
    rooms: Vec<Interior>,
    /// The last picture, and the eyes that get used to it.
    pub look: Look,
    eyes: Eyes,
    /// The hour and the place of it.
    last: Option<(Moment, Vec3)>,
    /// What he thinks of waiting for, and where he stood when he began.
    waits: Option<(Mark, Vec2)>,
}

impl Hours {
    /// He goes on in the place of this one, whose measures lie so far from those
    /// of the other one. His eyes are used to its light by now.
    pub fn takes_over(&mut self, from: &mut Self, by: Vec3) {
        std::mem::swap(&mut self.look, &mut from.look);
        std::mem::swap(&mut self.eyes, &mut from.eyes);
        self.last = from.last.map(|(then, at)| (then, at + by));
        (self.waits, from.waits) = (None, None);
    }

    /// The question how long he waits stands before his eyes.
    pub fn asks(&self) -> bool {
        self.waits.is_some()
    }

    pub fn settle(&mut self, scene: &Scene) {
        self.rooms = (scene.site.as_ref()).map_or(vec![], |site| site.interiors.clone());
    }

    /// A page shows him to eyes that get used to him alone, wherever the lens
    /// stands. Returns whether they have seen him yet.
    pub fn show_him(&self, him: Vec3, pose: &mut Pose) -> bool {
        let lens = pose.camera;
        let right = lens.forward.cross(Vec3::Z).normalize_or_zero();
        let to = him - lens.eye;
        let wide = 2. * (0.5 * lens.fov.to_radians()).tan() * to.dot(lens.forward);
        let Some(hour) = pose.hour.as_mut().filter(|_| wide > 0.1) else {
            return true;
        };
        hour.him = Some([0.5 + to.dot(right) / wide, HALF / wide]);
        let more = self.eyes.page.unwrap_or(0.).exp2();
        hour.eyes *= more;
        hour.words[5].y *= more;
        self.eyes.page.is_some()
    }
}

impl Hours {
    /// After sunset everything loses its colours and turns blue. On a face that
    /// fills the picture that looks like an illness, so of a talk one sees more
    /// of the colours, in all of its pictures alike.
    pub fn keeps_colours(pose: &mut Pose) {
        if let Some(hour) = &mut pose.hour {
            let night = &mut hour.words[5];
            let deep = (2. * night.z / light::GREY - 1.).clamp(0., 1.);
            night.z *= COLOURS;
            night.w *= BLUE[0] + (BLUE[1] - BLUE[0]) * deep;
        }
    }

    /// While they speak with each other the eyes help whoever is in the picture
    /// out of the shade a little, as a man with a lamp would beside a lens, and
    /// close a little for a face right beside a torch.
    pub fn favours(&self, him: Vec3, pose: &mut Pose) {
        let before = pose.hour.map(|hour| (hour.eyes, hour.words[5].y));
        self.show_him(him, pose);
        let more = (0.8 * self.eyes.page.unwrap_or(0.)).min(FAVOUR) + 0.8 * self.eyes.glare;
        let more = more.exp2();
        if let (Some(hour), Some((eyes, word))) = (pose.hour.as_mut(), before) {
            (hour.eyes, hour.words[5].y) = (eyes * more, word * more);
        }
    }
}

impl System for Hours {
    fn offers(&self, now: &Now) -> Vec<Offer> {
        // It is right before his eyes, so nothing else is nearer.
        let offer = |(mark, _): (Mark, Vec2)| Offer {
            at: now.view.eye + 0.01 * now.view.forward,
            reach: 1.,
            line: mark.line(now.parish.now, now.parish.place),
            id: 0,
        };
        self.waits.map(offer).into_iter().collect()
    }

    fn take(&mut self, _id: usize, now: &mut Now) -> Result<()> {
        if let Some((mark, _)) = self.waits.take() {
            let seconds = mark.ahead(now.parish.now, now.parish.place);
            if !now.is_needed(seconds) {
                now.let_pass(seconds, false);
            }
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
            Some((mark, _)) => mark.after(now.parish.now, now.parish.place),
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
        let same =
            |(then, at): (Moment, Vec3)| moment.since(then).abs() < 120. && at.distance(eye) < 2.;
        let new = !self.last.is_some_and(same);
        self.last = Some((moment, eye));
        let (stops, room) = Interior::at_eye(&self.rooms, eye);
        let place = Place {
            light: Light::of(&now.parish.place.heavens(moment), now.weather.deck),
            stops,
            inside: room.map_or(0., |room| (stops / room.stops).min(1.)),
            new,
        };
        self.eyes.go(&self.look, &place);
        Ok(())
    }

    fn show(&self, parish: &Parish, _objects: &mut Objects, pose: &mut Pose) {
        let light = Light::of(&parish.place.heavens(parish.now), pose.weather.deck);
        let (stops, _) = Interior::at_eye(&self.rooms, pose.camera.eye);
        light.show(pose, self.eyes, stops);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::Date;

    const HERE: parish::Place = parish::Place::Wharram;

    fn on(day: i64, hour: f64) -> Moment {
        let (year, month) = (1368, 9);
        Moment::at(Date { year, month, day }, hour)
    }

    #[test]
    fn he_waits_for_the_marks_in_the_order_in_which_they_come() {
        let marks = |now: Moment| {
            let mut all = vec![Mark::Hour];
            while let Some(next) = all[all.len() - 1].after(now, HERE) {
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
        assert!((Noon.ahead(late, HERE) - 24.08 * 3600.).abs() < 1.);
        assert_eq!(
            Sunset.line(late, HERE),
            "Wait until sunset       T   Longer"
        );
        assert_eq!(
            Noon.line(late, HERE),
            "Wait until noon       T   Do not wait"
        );
        for mark in Mark::ALL {
            let now = on(5, 9.);
            let then = now.after(mark.ahead(now, HERE));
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
    fn a_talk_is_less_blue_after_sunset_and_the_same_by_day() {
        let room = Scene::load(std::path::Path::new("fixtures/room/room.json")).unwrap();
        let room = room.pose(motion::Time::at(0.)).unwrap();
        let mut living = Living::new(vec!["william".into()], &[], None).unwrap();
        let mut shows = |hour: f64| {
            living.parish.now = on(5, hour);
            let mut pose = room.clone();
            (living.systems.hours).show(&living.parish, &mut living.objects, &mut pose);
            let before = pose.hour.unwrap().words;
            Hours::keeps_colours(&mut pose);
            let after = pose.hour.unwrap().words;
            assert_eq!(before[..5], after[..5]);
            [before[5], after[5]].map(|night| [night.z, night.w])
        };
        assert_eq!(shows(12.), [[0.; 2]; 2]);
        let ([_, dusk], [before, night]) = (shows(19.), shows(23.));
        assert!((-0.15..-0.05).contains(&dusk[1]), "{dusk:?}");
        assert!(night[0] < 0.4 * before[0] && (0.05..0.15).contains(&night[1]));
        // It goes from the one to the other in small steps.
        let steps: Vec<_> = (0..=240).map(|k| shows(17. + k as f64 / 40.)[1]).collect();
        for pair in steps.windows(2) {
            let [a, b] = [pair[0], pair[1]].map(Vec2::from);
            assert!(a.distance(b) < 0.03, "{a} {b}");
        }
    }

    #[test]
    fn by_his_own_torch_he_sees_less_of_the_night_and_the_same_of_the_day() {
        let room = Scene::load(std::path::Path::new("fixtures/room/room.json")).unwrap();
        let room = room.pose(motion::Time::at(0.)).unwrap();
        let walk = crate::people::tests::level(0.);
        let shows = |hour: f64, lit: bool, hz: f32| {
            let mut floor =
                Footing::level([Vec2::splat(-9.), Vec2::splat(9.)], Vec2::ZERO).unwrap();
            let mut living = Living::new(vec!["william".into()], &[], None).unwrap();
            living.parish.now = on(5, hour);
            let view = scene::Camera::new(1.6 * Vec3::Z, Vec3::new(0., 1., 1.6), 60.).unwrap();
            // By day only the flame itself is brighter than what is there.
            let torch = if hour == 12. { 0.01 } else { 0.4 };
            let sees = [(1. - torch, -9., false), (torch, -9., lit)];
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
                living.sees(Some(eyes::tests::picture(&sees)), 1. / hz);
                let mut frames = vec![walk.sample(0.)];
                living.advance(1. / hz, around, &mut frames).unwrap();
            }
            let mut pose = room.clone();
            (living.systems.hours).show(&living.parish, &mut living.objects, &mut pose);
            pose.hour.unwrap()
        };
        for hz in [30., 60., 144.] {
            let [dark, lit] = [false, true].map(|lit| shows(23., lit, hz));
            let [night, less] = [dark, lit].map(|it| it.eyes * it.sky);
            assert!(
                (0.25..0.45).contains(&(less / night)),
                "{hz} {night} {less}"
            );
            // His torch turns from orange to cream.
            assert!(lit.words[6].w > 0.95 && dark.words[6].w == 0.);
            let [without, with] = [false, true].map(|lit| {
                let it = shows(12., lit, hz);
                [it.eyes, it.sky, it.words[6].w]
            });
            assert_eq!(without, with);
        }
    }
}
