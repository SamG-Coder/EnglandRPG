use super::*;
use crate::people::tests::level;

mod three;

struct Stage {
    living: Living,
    floor: Footing,
    frames: Vec<Frame>,
    view: scene::Camera,
}

/// The player and Richard stand before each other in the open.
fn stage(who: &str) -> Stage {
    let floor = Footing::level([Vec2::splat(-20.), Vec2::splat(20.)], Vec2::ZERO).unwrap();
    let cast = vec!["william".to_owned(), who.to_owned()];
    let mut living = Living::new(cast, &["linen-shirt".into()], None).unwrap();
    let walks = vec![Arc::new(level(0.)), Arc::new(level(0.05))];
    living.systems = Systems::default();
    living.systems.speech.settle(walks.clone());
    let person = parish::Person {
        at: [0., 1.4],
        faces: [0., -1.],
        place: "green".into(),
        does: Some(parish::Act::Rest),
        called: None,
    };
    living.parish.folk.insert(who.into(), person);
    let view = chase::control(floor.step(Vec3::ZERO, Vec3::ZERO), Vec3::Y);
    let mut frames: Vec<Frame> = walks.iter().map(|walk| walk.sample(0.)).collect();
    // Bodies face south in their own measures.
    frames[0].facing = Some(glam::Quat::from_rotation_z(std::f32::consts::PI));
    frames[1].root = Vec3::Y * 1.4;
    Stage {
        living,
        floor,
        frames,
        view,
    }
}

impl Stage {
    /// Only the talk goes on, for nobody else is on this stage.
    fn step(&mut self, dt: f32) -> (scene::Camera, Vec<Frame>) {
        let Self {
            living: it,
            floor,
            frames,
            view,
        } = self;
        let mut now = Now {
            parish: &mut it.parish,
            kinds: &it.kinds,
            cast: &it.cast,
            floor,
            objects: &it.objects,
            bout: None,
            errand: None,
            gate: None,
            view: *view,
            lens: *view,
            dt,
            passed: 0.,
            weather: Default::default(),
            cue: &mut it.cue,
            passage: &mut it.passage,
            moved: &mut it.moved,
            led: &mut it.led,
            stands: &mut it.stands,
            opens: &mut it.opens,
        };
        let mut all = frames.clone();
        it.systems.speech.advance(&mut now, &mut all).unwrap();
        (now.lens, all)
    }

    fn press(&mut self, key: K) {
        let around = Around {
            floor: &mut self.floor,
            bout: None,
            errand: None,
            gate: None,
            view: self.view,
            lens: self.view,
            weather: Default::default(),
        };
        self.living.press(key, around);
    }

    fn opens(&mut self, talk: Talk, small: bool) {
        self.living.opens = Some(Opens {
            talk: Arc::new(talk),
            small,
            seated: false,
        });
    }

    fn reads(&self) -> &'static str {
        self.living.spoken().map_or("", |(page, _)| page)
    }
}

fn chat() -> Talk {
    let asks = [
        ["How is the work?", "It never ends."],
        ["Where is Alan?", "With the carts."],
    ];
    let asks = asks.map(|it| it.map(str::to_owned)).to_vec();
    Talk::small("richard", "You are up early.".into(), asks, "God keep you.")
}

#[test]
fn a_few_words_go_to_and_fro_and_end() {
    for hz in [30., 60., 144.] {
        let mut it = stage("richard");
        it.opens(chat(), true);
        let (mut said, mut cuts, mut chosen) = (vec![], 0, 0);
        for i in 0..(90. * hz) as usize {
            let (lens, _) = it.step(1. / hz);
            let on = it.living.speaks();
            assert!(on || i > 0);
            if !on {
                break;
            }
            if it.living.cuts() {
                cuts += 1;
            }
            assert!(lens != it.view, "the lens stays behind him");
            let page = it.reads();
            if !page.is_empty() && said.last() != Some(&page) {
                said.push(page);
            }
            if page.starts_with("\n\n") {
                chosen += 1;
                it.press(K::KeyX);
            }
        }
        assert!(!it.living.speaks(), "they never end");
        // Once he has asked everything they are done.
        assert_eq!(chosen, 2, "{said:?}");
        assert!(said[0].contains("You are up early."), "{said:?}");
        let has = |line: &str| said.iter().any(|it| it.contains(line));
        assert!(has("It never ends.") && has("With the carts."));
        assert!((5..=12).contains(&cuts), "{cuts} pictures");
        // Nothing of it stays.
        assert!(it.living.parish.story == Default::default());
    }
}

#[test]
fn he_goes_on_faster_goes_through_the_answers_and_breaks_off() {
    let mut it = stage("richard");
    it.opens(chat(), true);
    let mut steps = 0;
    while !it.reads().starts_with("\n\n") {
        it.step(1. / 60.);
        if steps > 40 {
            it.press(K::KeyX);
        }
        steps += 1;
        assert!(steps < 120, "X does not go on");
    }
    let chosen = |it: &Stage| it.living.spoken().unwrap().1;
    assert_eq!(chosen(&it), 0);
    it.press(K::ArrowDown);
    assert_eq!(chosen(&it), 1);
    it.press(K::KeyS);
    it.press(K::KeyS);
    assert_eq!(chosen(&it), 0);
    it.press(K::KeyW);
    assert_eq!(chosen(&it), 2);
    it.press(K::Digit2);
    it.step(1. / 60.);
    assert!(!it.reads().starts_with("\n\n"));
    it.press(K::KeyN);
    it.step(1. / 60.);
    assert!(!it.living.speaks());
}

#[test]
fn what_he_decides_is_kept_and_a_talk_goes_on_where_it_was_left() {
    let talk = parish::story::talks()
        .iter()
        .find(|it| it.id == "home-table");
    let talk = talk.unwrap().clone();
    let who = talk.with.clone();
    let mut it = stage(&who);
    it.living
        .parish
        .story
        .had
        .insert("home-margaret".into(), it.living.parish.now);
    it.opens(talk.clone(), false);
    let mut steps = 0;
    // He goes on to the question and then away.
    while !it.reads().starts_with("\n\n") {
        it.step(0.05);
        steps += 1;
        assert!(steps < 2000);
    }
    it.press(K::KeyN);
    it.step(0.05);
    let story = &it.living.parish.story;
    assert!(story.left.contains_key("home-table") && !story.had.contains_key("home-table"));
    it.opens(talk, false);
    while it.living.speaks() || steps == 0 || !it.living.parish.story.had.contains_key("home-table")
    {
        it.step(0.05);
        if it.reads().starts_with("\n\n") {
            it.press(K::Digit2);
        }
        steps += 1;
        assert!(steps < 4000, "it never ends");
    }
    let story = &it.living.parish.story;
    assert_eq!(story.flags.get("home").map(String::as_str), Some("sick"));
    assert!(story.left.is_empty());
}

#[test]
fn he_steps_back_when_the_other_one_comes_on() {
    let mut it = stage("richard");
    it.opens(chat(), true);
    for i in 0..90 {
        it.step(1. / 30.);
        // Richard goes on for a while after his first word.
        let on = 1.4 - 0.9 * (i as f32 / 30.).min(1.);
        it.frames[1].root = Vec3::Y * on;
        let way = it.living.systems.speech.way().unwrap();
        let far = way.to.distance(Vec2::new(0., on));
        assert!(i < 40 || far > FITS[0] - 0.06, "{i}: {far} m");
        assert!(way.front.unwrap().y > 0.9);
    }
}

#[test]
fn it_is_over_when_he_is_needed_elsewhere_or_the_other_one_has_gone() {
    let begin = || {
        let mut it = stage("richard");
        it.opens(chat(), true);
        it.step(1. / 60.);
        assert!(it.living.speaks());
        it
    };
    let mut gone = begin();
    gone.living.parish.folk.get_mut("richard").unwrap().at = [0., 6.];
    gone.step(1. / 60.);
    assert!(!gone.living.speaks());
    let mut asked = begin();
    asked.living.parish.asked = Some(parish::Asked {
        who: "henry-rogerson".into(),
        wants: parish::Wants::Yield,
        deed: 0,
    });
    asked.step(1. / 60.);
    assert!(!asked.living.speaks());
}

#[test]
fn nobody_freezes_while_they_speak() {
    let mut it = stage("richard");
    it.opens(chat(), true);
    let mut mouths = 0;
    let mut last: Option<Vec<Frame>> = None;
    for _ in 0..240 {
        let (_, frames) = it.step(1. / 60.);
        if let Some(last) = &last {
            let moved = |k: usize| {
                let pairs = last[k].joints.iter().zip(&frames[k].joints);
                pairs
                    .map(|(a, b)| a.rotation.angle_between(b.rotation))
                    .fold(0f32, f32::max)
            };
            assert!(moved(0).max(moved(1)) < 0.25, "somebody leaps");
            mouths += usize::from(moved(1) > 1e-4);
        }
        last = Some(frames);
    }
    assert!(mouths > 60, "he speaks without moving");
}

/// Two on the seat of a cart, close beside each other, both with their faces to
/// the road. The cart goes on, and nobody's place is asked for.
#[test]
fn two_on_the_seat_of_a_cart_speak_while_it_goes_on() {
    let who = "simon-tait";
    let mut it = stage(who);
    let story = &mut it.living.parish.story;
    story.had.insert("carrier".into(), it.living.parish.now);
    let day = parish::Date {
        year: 1369,
        month: 11,
        day: 20,
    };
    it.living.parish.now = parish::Moment::at(day, 11.);
    it.living.parish.place = parish::Place::Border;
    // His own place is wherever he was last on his feet.
    it.living.parish.folk.get_mut(who).unwrap().at = [80., 0.];
    let ahead = glam::Quat::from_rotation_z(std::f32::consts::PI);
    let seats = [Vec3::new(-0.38, 0., 0.9), Vec3::new(0.38, 0., 0.9)];
    it.living.opens = beside(&it.living.parish, who);
    assert!(it.living.opens.is_some(), "he has nothing to say");
    let (mut last, mut cuts) = (None::<Vec3>, 0);
    for i in 0..(14 * 60) {
        let goes = Vec3::Y * 1.3 * i as f32 / 60.;
        for (frame, seat) in it.frames.iter_mut().zip(seats) {
            (frame.root, frame.facing) = (seat + goes, Some(ahead));
        }
        let (lens, frames) = it.step(1. / 60.);
        assert!(it.living.speaks(), "they stop after {i} pictures");
        let cut = it.living.cuts();
        cuts += u32::from(cut);
        // Between two cuts the lens goes along and does not shake.
        let own = lens.eye - goes;
        if let Some(last) = last.filter(|_| !cut) {
            assert!(
                last.distance(own) < 0.01,
                "it leaps by {}",
                last.distance(own)
            );
        }
        last = Some(own);
        // They turn to each other as far as a neck does.
        if i > 120 {
            let head = |k: usize| frames[k].joint(HEAD).rotation * Vec3::NEG_Y;
            assert!(
                head(1).x < -0.3 || head(0).x > 0.3,
                "nobody looks at the other"
            );
        }
        if it.reads().starts_with("\n\n") {
            it.press(K::KeyX);
        }
    }
    assert!((2..=12).contains(&cuts), "{cuts} pictures");
}

/// Margaret does not walk round the hearth to him. She speaks over it, once she
/// stands there.
#[test]
fn she_calls_from_where_she_stands() {
    let mut talks = parish::story::talks().iter();
    let table = talks.find(|it| it.id == "home-table").unwrap();
    let place = Vec2::from(table.stands["margaret"][0]);
    // At her place, too far away from it, and still on her way there.
    for (aside, far, begins) in [(0., 2.8, true), (0., 3.6, false), (1., 2., false)] {
        let mut it = stage("margaret");
        let parish = &mut it.living.parish;
        for talk in ["home-richard", "home-margaret"] {
            parish.story.had.insert(talk.into(), parish.now);
        }
        let her = place + Vec2::Y * aside;
        parish.folk.get_mut("margaret").unwrap().at = her.into();
        it.frames[1].root = her.extend(0.);
        let him = (her + Vec2::X * far).extend(0.);
        it.frames[0].root = him;
        it.view = chase::control(it.floor.step(him, Vec3::ZERO), Vec3::NEG_X);
        for _ in 0..90 {
            it.step(1. / 30.);
        }
        assert_eq!(it.living.speaks(), begins, "{aside} {far}");
        if aside > 0. {
            // He stands in her way, so she does not wait for ever.
            for _ in 0..120 {
                it.step(1. / 30.);
            }
            assert!(it.living.speaks());
        }
        let errand = it.living.parish.errands.get("margaret");
        assert!(errand.is_none_or(|it| it.post.is_some()), "{errand:?}");
    }
}
