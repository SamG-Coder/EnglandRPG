//! Eyes that get used to what they see. The card says how bright the last
//! picture was, and they open until it is as bright as a place with so
//! little light should look. They make up for only a part of what is missing,
//! so the dark end of a room stays darker than the hearth.
use super::light::Light;
use crate::renderer::Seen;
use glam::{Vec3, Vec4};

/// How bright a picture should be to closed eyes, as a share of white, and
/// by how much less for each stop that they have opened. C
const BRIGHT: f32 = 0.36;
const LESS: f32 = 0.032;
/// They open by no more than this. C
const WIDEST: f32 = 10.;
/// No place counts for more than this, or flames and the sky in a door would
/// leave the room around them dark.
const MOST: f32 = 0.5;
/// Seconds in which most of a change is over, when they close and when they
/// open. The last bit goes slower still, so that they do not follow every
/// flicker.
const CLOSE: f32 = 0.12;
const OPEN: f32 = 0.45;
const LAST: f32 = 0.7;
/// Seconds in which they get used to firelight and to daylight.
const WHITE: f32 = 1.;
/// After a jump to another place or hour they are used to it at once, for as
/// long as the first pictures need to become clear.
const FRESH: f32 = 0.25;
/// What the three kinds of cones make of light when they are used to a fire,
/// the red ones first. Then its light, of about 1400 K, looks as one of 1900 K
/// does to eyes that are used to 2700 K. C
const FIRELIGHT: Vec3 = Vec3::new(0.83, 1.15, 3.4);

/// What the viewer knows of the last picture.
#[derive(Default)]
pub(in crate::viewer::living) struct Look {
    pub seen: Option<Seen>,
    /// The seconds since then. They go on while a page stops the world.
    pub seconds: f32,
    /// He looks at himself or at somebody he trades with.
    pub page: bool,
    /// Nothing is shown now.
    pub black: bool,
}

/// Where the eyes are.
pub(super) struct Place {
    /// The light outside at this hour.
    pub light: Light,
    /// The stops that the room is given, and how far he is inside it.
    pub stops: f32,
    pub inside: f32,
    /// It is another place or another hour than in the last picture.
    pub new: bool,
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(super) struct Eyes {
    /// Stops by which they are open, once they have seen something.
    pub open: Option<f32>,
    /// How much of what they see is lit by fires.
    pub fire: f32,
    /// Stops by which the light of the night is held back.
    pub held: f32,
    fresh: f32,
}

/// What is left of a distance after some time, in which most of it goes.
fn left(from: f32, mut time: f32) -> f32 {
    let mut far = from.abs();
    if far > LAST {
        let fast = time.min((far / LAST).ln());
        far *= (-fast).exp();
        time -= fast;
    }
    (far / (1. + time * far / LAST)).copysign(from)
}

/// How bright so much light is on the screen, from black to white. The same
/// curve as in shaders/display.glsl.
fn shown(light: f32) -> f32 {
    let v = light;
    let film = 0.919 * v * (v + 0.216) / (v * (v + 0.815) + 0.333) + 0.081 * v / (v + 8.);
    if film < 0.003_130_8 {
        12.92 * film
    } else {
        1.055 * film.powf(1. / 2.4) - 0.055
    }
}

/// A real night has far less light than a picture can show beside a fire, so
/// it was brought nearer for eyes that are used to it. To eyes that open
/// further than that it does not get any brighter.
fn held(open: f32, light: &Light) -> f32 {
    (open - light.open).clamp(0., light.lift)
}

impl Eyes {
    /// How bright the last picture would look to eyes that are so far open,
    /// and how much of that is firelight.
    fn picture(&self, seen: &Seen, open: f32, held: f32) -> [f32; 2] {
        let (mut all, mut fires) = (0., 0.);
        for (i, [share, fire]) in seen.steps.iter().enumerate() {
            if *share > 0. {
                let at = seen.from + 0.5 * i as f32 + open;
                let show = |stops: f32| shown(stops.exp2()).min(MOST);
                let lit = fire * show(at);
                fires += lit;
                all += lit + (share - fire) * show(at + self.held - held);
            }
        }
        [all, fires / f32::max(all, 1e-6)]
    }

    /// How far they want to open here, and how much of what they see then is
    /// firelight.
    fn goal(&self, look: &Look, at: &Place) -> [f32; 2] {
        let outside = at.light.open;
        let Some(seen) = &look.seen else {
            return [outside + at.stops, self.fire];
        };
        let picture = |open| {
            let held = if look.page { 0. } else { held(open, &at.light) };
            self.picture(seen, open, held)
        };
        let (mut low, mut high) = (outside.min(0.), WIDEST);
        for _ in 0..14 {
            let open = 0.5 * (low + high);
            if picture(open)[0] < BRIGHT - LESS * open {
                low = open;
            } else {
                high = open;
            }
        }
        // The red of a low sun is not a fire.
        let night = at.inside + (1. - at.inside) * at.light.dark;
        let fire = picture(low)[1] * night;
        // In the open air they know the light of the hour, wherever he looks.
        let free = 1. - (1. - at.inside) * (1. - fire);
        let open = outside + free * (low - outside);
        [if look.page { open.max(low) } else { open }, fire]
    }

    pub fn go(&mut self, look: &Look, at: &Place) {
        let [goal, fire] = self.goal(look, at);
        self.fresh = (self.fresh - look.seconds).max(0.);
        if at.new {
            self.fresh = FRESH;
        }
        let at_once = look.black || self.fresh > 0.;
        let open = match self.open {
            // The last picture shows another place.
            Some(open) if at.new => open,
            Some(open) if !at_once => {
                let time = if open > goal { CLOSE } else { OPEN };
                self.fire += (fire - self.fire) * (1. - (-look.seconds / WHITE).exp());
                goal + left(open - goal, look.seconds / time)
            }
            _ => {
                self.fire = fire;
                goal
            }
        };
        self.open = Some(open);
        self.held = if look.page { 0. } else { held(open, &at.light) };
    }

    /// What the cones make of the light, and how far they are used to a fire.
    pub fn cones(&self) -> Vec4 {
        FIRELIGHT.powf(self.fire).extend(self.fire)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Date, Moment};

    /// Some of the days in September 1368: 5 has a moon that is not yet
    /// full, 14 none and 28 a full one.
    fn on(day: i64, hour: f64) -> Light {
        let (year, month) = (1368, 9);
        Light::of(&Moment::at(Date { year, month, day }, hour).heavens(), 0.)
    }

    /// A picture of a few places: their shares, how bright they are in stops
    /// to closed eyes, and whether a fire lights them.
    fn picture(places: &[(f32, f32, bool)]) -> Seen {
        let mut seen = Seen {
            from: -20.,
            steps: [[0.; 2]; 64],
        };
        for &(share, stops, fire) in places {
            let at = 2. * (stops + 20.);
            let i = at as usize;
            for (i, part) in [(i, 1. - at.fract()), (i + 1, at.fract())] {
                seen.steps[i][0] += share * part;
                seen.steps[i][1] += if fire { share * part } else { 0. };
            }
        }
        seen
    }

    fn look(places: &[(f32, f32, bool)], hz: f32) -> Look {
        Look {
            seen: Some(picture(places)),
            seconds: 1. / hz,
            ..Look::default()
        }
    }

    fn inside(light: Light) -> Place {
        Place {
            light,
            stops: 3.4,
            inside: 1.,
            new: false,
        }
    }

    fn outside(light: Light) -> Place {
        Place {
            stops: 0.,
            inside: 0.,
            ..inside(light)
        }
    }

    /// How far they open, how bright that looks, and the share of firelight.
    fn used(look: &Look, at: &Place) -> [f32; 3] {
        let mut eyes = Eyes::default();
        eyes.go(look, at);
        let open = eyes.open.unwrap();
        let [bright, fire] = eyes.picture(look.seen.as_ref().unwrap(), open, eyes.held);
        [open, bright, fire]
    }

    #[test]
    fn the_curve_is_the_one_of_the_display() {
        let shader = include_str!("../../../../shaders/display.glsl");
        let film = ".919*v*(v+.216)/(v*(v+.815)+.333)+.081*v/(v+8.)";
        assert!(shader.contains(film) && shader.contains("1.055*pow(c,vec3(1./2.4))-.055"));
        assert!(shown(0.) == 0. && (0.98..1.).contains(&shown(60.)));
    }

    #[test]
    fn they_make_up_for_a_part_of_what_is_missing() {
        for at in [inside(on(14, 0.)), inside(on(28, 0.)), inside(on(5, 18.5))] {
            let mut last = [0., 1., 0.];
            for stops in [-2., -4., -6., -8.] {
                let now = used(&look(&[(1., stops, true)], 60.), &at);
                // Each two stops less look darker, but not by two stops.
                assert!(now[0] > last[0] + 0.5 && now[1] < last[1], "{now:?}");
                assert!(now[1] > 0.1 && now[2] > 0.99, "{now:?}");
                last = now;
            }
        }
    }

    #[test]
    fn flames_and_an_open_door_leave_the_room_around_them_light() {
        let noon = inside(on(5, 12.));
        let room = used(&look(&[(1., -5., false)], 60.), &noon)[0];
        for (share, stops) in [(0.04, 6.), (0.1, 0.5)] {
            let places = [(1. - share, -5., false), (share, stops, false)];
            let open = used(&look(&places, 60.), &noon)[0];
            assert!((room - 1.2..room).contains(&open), "{room} {open}");
        }
    }

    #[test]
    fn in_the_open_they_know_the_hour_wherever_he_looks() {
        for (day, hour) in [(5, 12.), (5, 18.), (28, 0.), (14, 0.)] {
            let light = on(day, hour);
            for stops in [-12., -7., -2., 1.] {
                let look = look(&[(0.6, stops, false), (0.4, stops - 3., false)], 60.);
                assert_eq!(used(&look, &outside(light))[0], light.open);
            }
        }
        // The red light of a sun that sets is not a fire.
        let light = on(5, 17.6);
        let open = used(&look(&[(1., -3., true)], 60.), &outside(light))[0];
        assert!((open - light.open).abs() < 0.3);
    }

    #[test]
    fn a_torch_in_a_dark_lane_leaves_the_night_as_dark_as_it_was() {
        let light = on(14, 0.);
        let night = [(0.4, -8., false), (0.3, -12., false)];
        let lit = look(&[night[0], night[1], (0.3, -9., true)], 60.);
        let mut eyes = Eyes::default();
        eyes.go(&lit, &outside(light));
        let open = eyes.open.unwrap();
        assert!(open > light.open + 1. && (open - eyes.held - light.open).abs() < 1e-4);
        assert!(eyes.fire > 0.4);
        // The next picture was made with the night held back. That changes
        // nothing for eyes that know of it.
        let after = |stops: f32| stops - eyes.held;
        let next = [
            (0.4, after(-8.), false),
            (0.3, after(-12.), false),
            (0.3, -9., true),
        ];
        let before = eyes;
        eyes.go(&look(&next, 60.), &outside(light));
        assert!((eyes.open.unwrap() - before.open.unwrap()).abs() < 0.02);
        // By day the same torch counts for nothing.
        let noon = on(5, 12.);
        assert_eq!(used(&lit, &outside(noon))[0], noon.open);
    }

    #[test]
    fn they_close_in_half_a_second_and_open_in_two_at_any_rate() {
        let night = inside(on(14, 0.));
        let after = |from: f32, to: f32, seconds: f32, hz: f32| {
            let mut eyes = Eyes::default();
            eyes.go(&look(&[(1., from, true)], hz), &night);
            for _ in 0..(seconds * hz).round() as usize {
                eyes.go(&look(&[(1., to, true)], hz), &night);
            }
            eyes.open.unwrap() - used(&look(&[(1., to, true)], hz), &night)[0]
        };
        for hz in [30., 60., 144.] {
            for (from, to, seconds) in [(-9., -3., 0.5), (-3., -9., 2.)] {
                let [half, whole] = [0.3, 1.].map(|part| after(from, to, part * seconds, hz));
                assert!(half.abs() > 0.4 && whole.abs() < 0.3, "{hz} {half} {whole}");
                assert!((half - after(from, to, 0.3 * seconds, 1000.)).abs() < 0.02);
            }
        }
    }

    #[test]
    fn they_do_not_follow_a_flicker() {
        let night = inside(on(14, 0.));
        let mut eyes = Eyes::default();
        let mut all = vec![];
        for i in 0..240 {
            // The light of a hearth changes by a fifth, five times a second.
            let flicker = 0.25 * (i as f32 * 5. / 60. * std::f32::consts::TAU).sin();
            eyes.go(&look(&[(1., -5. + flicker, true)], 60.), &night);
            all.push(eyes.open.unwrap());
        }
        let [low, high] = [f32::min, f32::max].map(|f| all[60..].iter().copied().reduce(f));
        assert!(high.unwrap() - low.unwrap() < 0.03, "{low:?} {high:?}");
    }

    #[test]
    fn after_a_jump_or_in_the_dark_they_are_used_to_it_at_once() {
        let night = |new| Place {
            new,
            ..inside(on(14, 0.))
        };
        let [near, far] = [-3., -9.].map(|stops| look(&[(1., stops, true)], 60.));
        let goal = used(&far, &night(false))[0];
        let mut eyes = Eyes::default();
        eyes.go(&near, &night(true));
        let before = eyes.open;
        // The card has not seen the new place yet.
        eyes.go(&near, &night(true));
        assert_eq!(eyes.open, before);
        eyes.go(&far, &night(false));
        assert_eq!(eyes.open, Some(goal));
        for _ in 0..60 {
            eyes.go(&near, &night(false));
        }
        let dark = Look { black: true, ..far };
        eyes.go(&dark, &night(false));
        assert_eq!(eyes.open, Some(goal));
    }

    #[test]
    fn he_can_look_at_himself_on_a_night_without_a_moon() {
        let light = on(14, 0.);
        let him = [(0.25, -9., false), (0.75, -11., false)];
        let page = Look {
            page: true,
            ..look(&him, 60.)
        };
        let mut eyes = Eyes::default();
        eyes.go(&page, &outside(light));
        assert!(eyes.held == 0. && eyes.open.unwrap() > light.open + 1.);
        // By day the page changes nothing.
        let noon = on(5, 12.);
        let page = Look {
            page: true,
            ..look(&[(1., -2., false)], 60.)
        };
        assert!((used(&page, &outside(noon))[0] - noon.open) < 1.5);
    }
}
