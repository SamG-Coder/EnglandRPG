//! Eyes that get used to what they see. The card says how bright the last
//! picture was, and in houses they open until it looks as it should. In the
//! open they do so for the shade, and by night for what a fire lights as well.
//! The night itself keeps the look it has without a fire, and is a little
//! darker to eyes that live by one.
use super::light::Light;
use crate::renderer::Seen;
use glam::{Mat3, Vec3, Vec4};

/// How bright a picture looks on average, as a share of white. C
const BRIGHT: f32 = 0.28;
/// The eyes open by no more stops than this, and shortly before it they begin
/// to leave the picture darker. So a dark place looks darker than a light one,
/// and a room stays as it is while he walks about in it. C
const WIDEST: f32 = 11.2;
const STEEP: i32 = 30;
/// In a house they also go by the man himself, who often stands between them
/// and the light. He looks so bright, unless they would have to open or close
/// by more stops than this for him, or the place around him would become
/// brighter than the last share. A small part of the picture is enough. C
const HIMSELF: f32 = 0.25;
const FOR_HIM: f32 = 0.8;
const AROUND: f32 = 0.3;
const SMALL: f32 = 0.01;
/// No place counts for more than this, or flames and the sky in a door would
/// leave the room around them dark.
const MOST: f32 = 0.5;
/// So much of a night always counts as black. A torch that is far away does
/// not dazzle then.
const BLACK: f32 = 0.02;
/// They live by a fire that lights this share of the picture. Where its light
/// looks darker than so much, it counts for less. C
const LIVES: f32 = 0.25;
const FAINT: f32 = 0.1;
/// By day they do so in houses only, where nearly all that they see comes
/// from a fire: more than the first share of it, and wholly from the second.
const NEARLY: [f32; 2] = [0.4, 0.8];
/// The night is darker by so many stops to eyes that live by a fire. C
const DIM: f32 = 1.5;
/// At dawn and dusk they open by up to so many stops further under a roof, or
/// when he looks to the ground, until it is as bright as the land usually is
/// at that hour: so much of white in the light of the old day. C
const SHADE: f32 = 1.8;
const LAND: f32 = 0.15;
/// By day they open by up to so many stops in the shade, as in a narrow
/// street or a wood, until it looks as bright as a room does. Land under the
/// open sky is brighter than that and keeps its light. C
const NARROW: f32 = 1.5;
/// By night they do so by up to so many stops, until it looks as bright as open
/// land under the same sky. A street between high houses sees little of that
/// sky, and he still has to find his way there. C
const NIGHT: f32 = 1.6;
/// Whoever is on a page looks at least so bright. They open further for him
/// than for the place around him, though by no more stops than this. C
const CLEAR: f32 = 0.27;
const FURTHER: f32 = 12.;
/// Where more than the second share of him is brighter than the first number a
/// torch stands too near to him, and they close by so many stops at the most. They
/// also close where all of him looks brighter than the third number, for by a fire
/// it is evening. C
const GLARES: [f32; 3] = [0.82, 0.14, 0.36];
const CLOSES: f32 = 1.6;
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
/// What the three kinds of cones, those for red first, take from light in the
/// colours of the screen, and how far each of them gets used to it. The light
/// of the hearth, of about 1400 K, then looks like one of 3200 K does by day,
/// or one of 1900 K to eyes that are used to 2700 K. The same matrix is in
/// shaders/display.glsl. C
const CONES: Mat3 = Mat3::from_cols(
    Vec3::new(0.3140, 0.1554, 0.0178),
    Vec3::new(0.6395, 0.7579, 0.1094),
    Vec3::new(0.0465, 0.0867, 0.8726),
);
const USED: Vec3 = Vec3::new(0.68, 0.68, 0.62);

/// What the viewer knows of the last picture.
#[derive(Default)]
pub(in crate::viewer::living) struct Look {
    pub seen: Option<Seen>,
    /// The seconds since then. They go on while a page stops the world.
    pub seconds: f32,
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
    /// Stops by which they are open, once they have seen something, and by
    /// how many more for the man on a page, once they have seen him.
    pub open: Option<f32>,
    pub page: Option<f32>,
    /// By how many stops they close for him where a torch lights him too much,
    /// less than nothing then.
    pub glare: f32,
    /// How far they live by a fire, up to one, and by how many stops its
    /// light has more of red than of green.
    pub fire: f32,
    red: f32,
    /// Stops by which they open further in the open air for the shade, and
    /// by which the light of the night is held back.
    shade: f32,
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

/// How far they are open after so many seconds.
fn follow(from: f32, to: f32, seconds: f32) -> f32 {
    to + left(from - to, seconds / if from > to { CLOSE } else { OPEN })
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

/// The greatest number up to `most` that is not yet enough.
fn enough(least: f32, most: f32, too_little: impl Fn(f32) -> bool) -> f32 {
    let (mut low, mut high) = (least, most);
    for _ in 0..14 {
        let half = 0.5 * (low + high);
        if too_little(half) {
            low = half;
        } else {
            high = half;
        }
    }
    low
}

/// The share of the picture that is nearly white for eyes that are so far open.
fn glares(seen: &Seen, open: f32) -> f32 {
    let (mut all, mut white) = (0., 0.);
    for (i, [share, ..]) in seen.steps.iter().enumerate() {
        all += share;
        if shown((seen.from + 0.5 * i as f32 + open).exp2()) > GLARES[0] {
            white += share;
        }
    }
    if all > 0. { white / all } else { 0. }
}

impl Eyes {
    /// How bright the last picture looks to eyes that are so far open and hold
    /// back so much of the night. What no fire lights counts for a part only.
    fn looks(&self, seen: &Seen, open: f32, held: f32, part: f32) -> f32 {
        let (mut all, mut area) = (0., BLACK * (1. - part));
        for (i, [share, fire, ..]) in seen.steps.iter().enumerate() {
            if *share > 0. {
                let at = seen.from + 0.5 * i as f32 + open;
                let look = |stops: f32| shown(stops.exp2()).min(MOST);
                let other = part * (share - fire);
                all += fire * look(at) + other * look(at + self.held - held);
                area += fire + other;
            }
        }
        // Where there is nothing to see, nobody opens his eyes further.
        if area > 0. { all / area } else { 1. }
    }

    /// By how many stops they open or close for the man himself where they
    /// would be so far open without him.
    fn for_him(&self, seen: &Seen, open: f32) -> f32 {
        let his: f32 = seen.steps.iter().map(|step| step[3]).sum();
        let looks = |open: f32| -> f32 {
            let at = |i: usize| shown((seen.from + 0.5 * i as f32 + open).exp2()).min(MOST);
            let steps = seen.steps.iter().enumerate();
            steps.map(|(i, step)| step[3] * at(i)).sum()
        };
        let too_dark = |more| looks(open + more) < HIMSELF * his;
        enough(-FOR_HIM, FOR_HIM, too_dark) * (his / SMALL).min(1.)
    }

    /// A real night has far less light than a picture can show beside a fire,
    /// so it was brought nearer for eyes in the open air. To eyes that open
    /// further than those it does not get any brighter.
    fn holds(&self, open: f32, shade: f32, light: &Light) -> f32 {
        let further = open - light.open - shade;
        (further + DIM * self.fire * light.dark).clamp(0., light.lift)
    }

    /// By how many stops they would open for the shade at most, and how
    /// bright it has to look for them not to.
    fn in_shade(light: &Light) -> [f32; 2] {
        let day = (1. - light.dark - light.dusk).max(0.);
        let dusk = 1. - day / (light.dusk + light.dark + day).max(1e-6);
        let land = shown(LAND * light.seen);
        [
            SHADE * light.dusk + NARROW * day + NIGHT * light.dark,
            BRIGHT + (land - BRIGHT) * dusk,
        ]
    }

    /// What they would become here in time: how far open, by how much of that
    /// for the shade, how far used to a fire, and how red that is.
    fn goal(&self, seen: &Seen, at: &Place) -> [f32; 4] {
        let light = &at.light;
        let [most, usual] = Self::in_shade(light);
        let shade = enough(0., most, |more| {
            self.looks(seen, light.open + more, 0., 1.) < usual
        });
        let around = |open| self.looks(seen, open, self.holds(open, shade, light), 1. - light.dark);
        let low = enough(light.open.min(0.), WIDEST, |open| {
            around(open) < BRIGHT * (1. - (open.max(0.) / WIDEST).powi(STEEP))
        });
        let most = enough(0., FOR_HIM, |more| around(low + more) < AROUND);
        // By day they know the light of the open air, wherever he looks, and
        // the red of a low sun is not a fire.
        let inside = (2. * at.inside).min(1.);
        let more = low - light.open - shade;
        let outside = (light.dark * more).clamp(0., light.lift);
        let here = more + self.for_him(seen, low).min(most);
        let open = light.open + shade + outside + inside * (here - outside);
        let [mut lit, mut all, mut bright, mut red] = [0.; 4];
        for (i, [share, fire, more, _]) in seen.steps.iter().enumerate() {
            let look = shown((seen.from + 0.5 * i as f32 + open).exp2()).min(MOST);
            lit += fire * (look / FAINT).min(1.);
            all += share * look;
            bright += fire * look;
            red += more * look;
        }
        let nearly = (bright / all.max(1e-6) - NEARLY[0]) / (NEARLY[1] - NEARLY[0]);
        let by_day = (1. - light.dark) * inside * nearly.clamp(0., 1.);
        let fire = (lit / LIVES).min(1.) * (light.dark + by_day);
        let red = if bright > 1e-4 {
            red / bright
        } else {
            self.red
        };
        [open, shade, fire, red]
    }

    pub fn go(&mut self, look: &Look, at: &Place) {
        self.fresh = (self.fresh - look.seconds).max(0.);
        if at.new {
            self.fresh = FRESH;
        }
        let first = at.light.open + at.stops;
        let before = *self.open.get_or_insert(first);
        match &look.seen {
            // The world stands still behind a page, and so do they.
            Some(seen) if seen.him => {
                let goal = enough(0., FURTHER, |more| {
                    self.looks(seen, before + more, self.held, 1.) < CLEAR
                });
                let now = |then| follow(then, goal, look.seconds);
                self.page = Some(self.page.map_or(goal, now));
                let less = enough(-CLOSES, 0., |less| {
                    glares(seen, before + less) < GLARES[1]
                        && self.looks(seen, before + less, self.held, 1.) < GLARES[2]
                });
                let less = if less > -0.02 { 0. } else { less };
                self.glare = follow(self.glare, less, look.seconds);
                return;
            }
            // The last picture shows another place.
            Some(seen) if !at.new => {
                let [open, shade, fire, red] = self.goal(seen, at);
                if look.black || self.fresh > 0. {
                    self.open = Some(open);
                    (self.shade, self.fire, self.red) = (shade, fire, red);
                } else {
                    self.open = Some(follow(before, open, look.seconds));
                    self.shade = follow(self.shade, shade, look.seconds);
                    let part = 1. - (-look.seconds / WHITE).exp();
                    self.fire += (fire - self.fire) * part;
                    self.red += (red - self.red) * part;
                }
            }
            _ => {}
        }
        (self.page, self.glare) = (None, 0.);
        self.held = self.holds(self.open.unwrap_or(first), self.shade, &at.light);
    }

    /// What the cones make of the light, and how far they are used to a fire.
    pub fn cones(&self) -> Vec4 {
        // The less red a flame is, the more of blue it has too.
        let green = (-self.red).exp2();
        let light = Vec3::new(1., green, 0.4 * green.powf(2.2));
        let cones = CONES * light;
        let gain = Vec3::from_array(std::array::from_fn(|i| cones[i].powf(-USED[i] * self.fire)));
        // A fire looks as bright as before.
        let bright = |light: Vec3| light.dot(Vec3::new(0.2126, 0.7152, 0.0722));
        let same = bright(light) / bright(CONES.inverse() * (gain * cones));
        (gain * same).extend(self.fire)
    }
}

#[cfg(test)]
pub(super) mod tests {
    use super::*;
    use crate::parish::{Date, Moment};

    /// One of the days in September 1368: 5 has a moon that is not yet full,
    /// 14 none and 28 a full one.
    fn on(day: i64, hour: f64) -> Light {
        let (year, month) = (1368, 9);
        Light::of(&Moment::at(Date { year, month, day }, hour).heavens(), 0.)
    }

    /// A picture of a few places: their shares, how bright they are in stops
    /// to closed eyes, and whether a hearth lights them.
    pub fn picture(places: &[(f32, f32, bool)]) -> Seen {
        let mut seen = Seen {
            from: -20.,
            him: false,
            steps: [[0.; 4]; 64],
        };
        for &(share, stops, fire) in places {
            let at = 2. * (stops + 20.);
            let i = at as usize;
            for (i, part) in [(i, 1. - at.fract()), (i + 1, at.fract())] {
                let [all, warm, red, _] = &mut seen.steps[i];
                *all += share * part;
                *warm += if fire { share * part } else { 0. };
                *red = 3. * *warm;
            }
        }
        seen
    }

    fn look(places: &[(f32, f32, bool)], hz: f32) -> Look {
        Look {
            seen: Some(picture(places)),
            seconds: 1. / hz,
            black: false,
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

    /// Eyes that have looked at this for a while. The night in the next
    /// picture is as dark as they have made it.
    fn used(places: &[(f32, f32, bool)], at: &Place) -> Eyes {
        let mut eyes = Eyes::default();
        for _ in 0..600 {
            let now = |&(share, stops, fire): &(f32, f32, bool)| {
                (share, if fire { stops } else { stops - eyes.held }, fire)
            };
            let places: Vec<_> = places.iter().map(now).collect();
            eyes.go(&look(&places, 60.), at);
        }
        eyes
    }

    fn open(places: &[(f32, f32, bool)], at: &Place) -> f32 {
        used(places, at).open.unwrap()
    }

    #[test]
    fn the_curve_and_the_cones_are_those_of_the_display() {
        let shader = include_str!("../../../../shaders/display.glsl");
        let film = ".919*v*(v+.216)/(v*(v+.815)+.333)+.081*v/(v+8.)";
        assert!(shader.contains(film) && shader.contains("1.055*pow(c,vec3(1./2.4))-.055"));
        assert!(shown(0.) == 0. && (0.98..1.).contains(&shown(60.)));
        for (name, here) in [("CONES", CONES), ("FROM_CONES", CONES.inverse())] {
            let (_, text) = shader.split_once(&format!("mat3 {name}=mat3(")).unwrap();
            let (text, _) = text.split_once(')').unwrap();
            let numbers: Vec<f32> = text.split(',').map(|n| n.trim().parse().unwrap()).collect();
            let there = Mat3::from_cols_slice(&numbers);
            assert!(there.abs_diff_eq(here, 2e-3), "{there} {here}");
        }
    }

    #[test]
    fn linen_by_a_fire_looks_like_cream() {
        // Hearth, torch and lantern, by the stops of red over green, and what
        // is left of green and blue on white linen.
        for (red, green, blue) in [(3.06, 0.52, 0.19), (2.04, 0.65, 0.27), (1.32, 0.76, 0.38)] {
            let eyes = Eyes {
                fire: 1.,
                red,
                ..Eyes::default()
            };
            let light = Vec3::new(1., (-red).exp2(), 0.4 * (-red * 2.2).exp2());
            let seen = CONES.inverse() * (eyes.cones().truncate() * (CONES * light));
            let [g, b] = [seen.y, seen.z].map(|c| c / seen.x);
            assert!(
                (g - green).abs() < 0.03 && (b - blue).abs() < 0.03,
                "{seen}"
            );
            let bright = |c: Vec3| c.dot(Vec3::new(0.2126, 0.7152, 0.0722));
            assert!((bright(seen) / bright(light) - 1.).abs() < 1e-3);
        }
        let none = Eyes::default().cones();
        assert!(none.abs_diff_eq(Vec4::new(1., 1., 1., 0.), 1e-5));
    }

    #[test]
    fn a_dark_place_looks_darker_and_not_black() {
        for light in [on(14, 0.), on(28, 0.)] {
            let mut last = (0., 1.);
            // Beside a hearth, in the same room, and in bed.
            for stops in [-10., -11.5, -13.] {
                let eyes = used(&[(1., stops, true)], &inside(light));
                let open = eyes.open.unwrap();
                let bright = shown((stops + open).exp2());
                assert!(open >= last.0 && bright < last.1 && open < WIDEST);
                assert!((0.06..0.3).contains(&bright), "{stops} {bright}");
                last = (open, bright);
            }
        }
    }

    #[test]
    fn flames_and_an_open_door_leave_the_room_around_them_light() {
        let noon = inside(on(5, 12.));
        let room = open(&[(1., -8.5, false)], &noon);
        assert!((4. ..7.).contains(&room), "{room}");
        for (share, stops) in [(0.04, 6.), (0.1, 0.5)] {
            let now = open(&[(1. - share, -8.5, false), (share, stops, false)], &noon);
            assert!((room - 1.2..room).contains(&now), "{room} {now}");
        }
    }

    #[test]
    fn in_the_open_the_night_and_the_day_look_as_they_are_wherever_he_looks() {
        for (day, start) in [(5, 0), (14, 1), (28, 2)] {
            for hour in (start..48).step_by(3) {
                let light = on(day, 0.5 * f64::from(hour));
                for stops in [-13., -7., -2., 1.] {
                    let sees = [(0.6, stops, false), (0.4, stops - 3., false)];
                    let eyes = used(&sees, &outside(light));
                    let night = eyes.open.unwrap() - eyes.shade - eyes.held;
                    assert!((night - light.open).abs() < 1e-3, "{day} {hour} {eyes:?}");
                    assert!(
                        eyes.shade <= Eyes::in_shade(&light)[0] + 1e-3,
                        "{day} {hour} {eyes:?}"
                    );
                }
            }
        }
        // By day a torch changes nothing, and a low sun is not a fire.
        for hour in [8., 12., 17.6] {
            let light = on(5, hour);
            let now = used(&[(0.7, -3., true), (0.3, -1., false)], &outside(light));
            let more = now.open.unwrap() - now.shade - light.open;
            assert!(more.abs() < 0.3 && now.fire < 0.1, "{hour} {now:?}");
        }
    }

    #[test]
    fn in_a_house_they_go_by_the_man_himself_a_little() {
        // By how much it matters that he is the one who is so bright.
        let for_him = |his: f32, at: &Place| {
            let mut seen = picture(&[(0.9, -6., false), (0.1, his, false)]);
            let eyes = Eyes::default();
            let [without, ..] = eyes.goal(&seen, at);
            seen.steps[(2. * (his + 20.)) as usize][3] = 0.1;
            let [with, ..] = eyes.goal(&seen, at);
            with - without
        };
        // In the shade of the room and in the light of the door.
        let noon = on(5, 12.);
        let light = for_him(-3., &inside(noon));
        assert!((light + FOR_HIM).abs() < 1e-3, "{light}");
        // The room does not become too bright for him.
        let shade = for_him(-10., &inside(noon));
        assert!((0.1..0.5).contains(&shade), "{shade}");
        for his in [-10., -3.] {
            assert_eq!(for_him(his, &outside(noon)), 0.);
        }
    }

    #[test]
    fn they_open_for_the_shade_at_every_hour_and_not_for_the_open_land() {
        for (hour, most) in [(6.2, 1.5), (17.8, 1.5), (12., NARROW), (0., NIGHT)] {
            let light = on(14, hour);
            let [further, bright] = Eyes::in_shade(&light);
            assert!((most..=SHADE).contains(&further), "{hour} {light:?}");
            // Light that looks so bright on the screen.
            let usual = enough(-12., 2., |stops| shown(stops.exp2()) < bright) - light.open;
            let shade = |less: f32| used(&[(1., usual - less, false)], &outside(light)).shade;
            assert_eq!(shade(-0.1), 0.);
            assert!((shade(0.5) - 0.5).abs() < 0.05, "{hour} {}", shade(0.5));
            assert!((shade(4.) - further).abs() < 0.05, "{hour} {}", shade(4.));
        }
        // The village under the sun looks brighter than that, and the shade of
        // a street in York looks darker.
        let [_, bright] = Eyes::in_shade(&on(5, 12.));
        assert!((0.25..0.34).contains(&bright), "{bright}");
    }

    #[test]
    fn a_hearth_changes_the_colours_only_where_daylight_does_not_reach() {
        let noon = inside(on(5, 12.));
        let hearth = |share: f32| used(&[(1. - share, -7., false), (share, -6.5, true)], &noon);
        assert_eq!(hearth(0.2).fire, 0.);
        assert!(hearth(0.95).fire > 0.99);
    }

    #[test]
    fn by_a_torch_he_sees_less_of_the_night_beyond_its_light() {
        for day in [14, 28] {
            let light = on(day, 0.);
            let night = [(0.4, -8., false), (0.3, -11., false)];
            let lit = used(&[night[0], night[1], (0.3, -9.5, true)], &outside(light));
            let darker = lit.held + light.open - lit.open.unwrap();
            assert!((darker - DIM).abs() < 0.02 && lit.fire > 0.98, "{lit:?}");
            let ground = shown((lit.open.unwrap() - 9.5).exp2());
            assert!((0.2..0.32).contains(&ground), "{ground}");
            // One that is far away changes little.
            let far = used(
                &[(0.7, -8., false), (0.298, -11., false), (0.002, 2., true)],
                &outside(light),
            );
            assert!(far.held + light.open - far.open.unwrap() < 0.1, "{far:?}");
        }
    }

    #[test]
    fn they_close_in_half_a_second_and_open_in_two_at_any_rate() {
        let night = inside(on(14, 0.));
        let after = |from: f32, to: f32, seconds: f32, hz: f32| {
            let mut eyes = used(&[(1., from, true)], &night);
            for _ in 0..(seconds * hz).round() as usize {
                eyes.go(&look(&[(1., to, true)], hz), &night);
            }
            eyes.open.unwrap() - open(&[(1., to, true)], &night)
        };
        for (from, to, seconds) in [(-10., -4., 0.5), (-4., -10., 2.)] {
            for hz in [30., 60., 144.] {
                let [part, whole] = [seconds / 3., seconds].map(|s| after(from, to, s, hz));
                assert!(
                    part.abs() > 0.4 && whole.abs() < 0.25,
                    "{hz} {part} {whole}"
                );
                assert!((part - after(from, to, seconds / 3., 600.)).abs() < 0.02);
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
            eyes.go(&look(&[(1., -8. + flicker, true)], 60.), &night);
            all.push(eyes.open.unwrap());
        }
        let [low, high] = [f32::min, f32::max].map(|f| all[60..].iter().copied().reduce(f));
        assert!(high.unwrap() - low.unwrap() < 0.1, "{low:?} {high:?}");
    }

    #[test]
    fn after_a_jump_or_in_the_dark_they_are_used_to_it_at_once() {
        let night = |new| Place {
            new,
            ..inside(on(14, 0.))
        };
        let [near, far] = [-4., -10.].map(|stops| look(&[(1., stops, true)], 60.));
        let mut eyes = Eyes::default();
        let [goal, ..] = eyes.goal(far.seen.as_ref().unwrap(), &night(false));
        eyes.go(&near, &night(false));
        let before = eyes.open;
        // The card has not seen the new place yet.
        eyes.go(&near, &night(true));
        assert_eq!(eyes.open, before);
        eyes.go(&far, &night(false));
        assert_eq!(eyes.open, Some(goal));
        for _ in 0..60 {
            eyes.go(&near, &night(false));
        }
        assert!(eyes.open.unwrap() < goal - 3.);
        let dark = Look { black: true, ..far };
        eyes.go(&dark, &night(false));
        assert_eq!(eyes.open, Some(goal));
    }

    #[test]
    fn a_man_on_a_page_can_be_seen_at_every_hour() {
        let page = |places: &[(f32, f32, bool)]| Look {
            seen: Some(Seen {
                him: true,
                ..picture(places)
            }),
            ..look(places, 60.)
        };
        for (hour, stops, least) in [(12., -2.5, 0.), (12., -5., 1.), (0., -12., 2.)] {
            let place = outside(on(14, hour));
            let before = used(&[(1., stops, false)], &place);
            let mut eyes = before;
            let dark = stops - before.held;
            eyes.go(
                &page(&[(0.6, dark, false), (0.4, dark - 2., false)]),
                &place,
            );
            let more = eyes.page.unwrap();
            // His eyes may have opened for the shade already.
            let whole = more + before.shade;
            assert!(more < FURTHER && whole >= least, "{hour} {more} {whole}");
            let bright = shown((dark + eyes.open.unwrap() + more).exp2());
            assert!((0.2..0.7).contains(&bright), "{hour} {bright}");
            // The village keeps its light for when the page is closed again.
            assert_eq!(before, Eyes { page: None, ..eyes });
            eyes.go(&look(&[(1., dark, false)], 60.), &place);
            let changed = eyes.open.unwrap() - before.open.unwrap();
            assert!(eyes.page.is_none() && changed.abs() < 1e-3, "{changed}");
            // Nobody is there, or a torch lights him well enough.
            for him in [vec![], vec![(1., -1., true)]] {
                eyes.go(&page(&him), &place);
                assert_eq!(eyes.page.take(), Some(0.));
            }
        }
    }

    /// Linen by the hearth may be brighter than a face, but it stays evening, and
    /// a face right beside a torch may not be burnt out.
    #[test]
    fn they_close_for_glare_and_where_all_is_bright() {
        let place = outside(on(14, 0.));
        let before = used(&[(1., -8., true)], &place);
        let at = |bright: f32| {
            // The light that looks so bright to him now.
            let steps = (-200..200).map(|i| 0.1 * i as f32);
            let open = before.open.unwrap();
            let mut fits = steps.filter(|x| shown((x + open).exp2()) > bright);
            fits.next().unwrap()
        };
        let after = |places: &[(f32, f32, bool)]| {
            let mut eyes = before;
            let seen = Seen {
                him: true,
                ..picture(places)
            };
            let look = Look {
                seen: Some(seen),
                ..look(places, 60.)
            };
            for _ in 0..300 {
                eyes.go(&look, &place);
            }
            eyes.glare
        };
        let linen = after(&[(0.3, at(0.65), true), (0.7, at(0.22), true)]);
        assert_eq!(linen, 0.);
        let day = after(&[(1., at(0.6), true)]);
        assert!((-CLOSES..-0.3).contains(&day), "{day}");
        let torch = after(&[(0.4, at(0.93), true), (0.6, at(0.4), true)]);
        assert!((-CLOSES..-0.1).contains(&torch), "{torch}");
    }
}
