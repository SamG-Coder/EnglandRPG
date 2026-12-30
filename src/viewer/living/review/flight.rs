//! How fast the places come. `{"fly": {"line": […], "speed": 30}}` takes him
//! along a road at so many metres a second of real time, much faster than any
//! horse, and flight.json tells when each place was fetched and had come, and
//! how long he had to wait for it at a lock.
use super::*;
use std::time::Instant;

#[derive(Clone, Debug, serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Fly {
    pub line: Course,
    /// The place in whose measures it is, the way to York if none is named.
    #[serde(default = "way")]
    pub of: Place,
    pub speed: f32,
}

/// A picture that takes longer is a jolt that one sees, in seconds.
const JOLT: f32 = 0.05;

#[derive(Default)]
pub(super) struct Flight {
    begun: Option<Instant>,
    last: f32,
    along: f32,
    waited: f32,
    pictures: u32,
    jolts: Vec<[f32; 2]>,
    seen: Option<(Place, Option<(Place, bool)>)>,
    notes: Vec<Value>,
}

impl Flight {
    /// Another picture. Returns how far along the line he is now, if he goes no
    /// faster than `limit`.
    fn goes_on(&mut self, speed: f32, limit: Option<f32>) -> f32 {
        let now = Instant::now();
        let time = now.duration_since(*self.begun.get_or_insert(now));
        let took = time.as_secs_f32() - self.last;
        self.last += took;
        self.pictures += 1;
        if took > JOLT {
            self.jolts.push([self.last, took]);
        }
        let pace = limit.map_or(speed, |it| it.min(speed));
        self.waited += took * (1. - pace / speed);
        self.along += took * pace;
        self.along
    }

    fn sees(&mut self, here: Place, next: Option<(Place, bool)>) {
        if self.seen == Some((here, next)) {
            return;
        }
        self.seen = Some((here, next));
        self.notes.push(json!({
            "second": self.last, "metre": self.along, "in": here.name(),
            "next": next.map(|it| it.0.name()), "there": next.is_some_and(|it| it.1),
            "waited": self.waited,
        }));
    }

    pub fn report(&self) -> Option<Value> {
        self.begun.map(|_| {
            json!({
                "seconds": self.last, "metres": self.along, "waited": self.waited,
                "pictures": self.pictures, "jolts": self.jolts, "notes": self.notes,
            })
        })
    }
}

impl Live {
    /// He is taken on along the line. Returns whether he is at its end.
    pub(super) fn flies(&mut self, fly: &Fly, flight: &mut Flight) -> Result<bool> {
        let living = self.living.as_ref().context("no living village")?;
        let here = living.parish.place;
        let by = Lock::through(here, fly.of).context("no locks lead there")?;
        let by = by.truncate();
        flight.sees(here, self.locks.next());
        let along = flight.goes_on(fly.speed, self.locks.limit());
        let [at, to] = [along, along + SEES].map(|far| fly.line.at(far) - by);
        let floor = self.footing.as_ref().context("no ground")?;
        if floor.clear(at) {
            let eye = floor.step(at.extend(0.), Vec3::ZERO);
            self.visit(chase::control(eye, (to - at).extend(0.)));
        }
        Ok(along >= fly.line.long() - SEES)
    }
}

#[test]
fn whoever_flies_waits_only_where_he_is_held_back() {
    let mut flight = Flight::default();
    assert!(flight.report().is_none());
    flight.goes_on(100., None);
    let pause = || std::thread::sleep(std::time::Duration::from_millis(20));
    pause();
    let far = flight.goes_on(100., None);
    assert!(far >= 1.9 && flight.waited == 0.);
    flight.sees(Place::Way, None);
    flight.sees(Place::Way, None);
    pause();
    let on = flight.goes_on(100., Some(50.)) - far;
    assert!(on > 0.9 && (flight.waited - on / 50. / 2. * 1.).abs() < 1e-3);
    assert_eq!(flight.notes.len(), 1);
}
