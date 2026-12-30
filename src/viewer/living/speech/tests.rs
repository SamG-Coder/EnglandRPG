use super::*;
use crate::people::tests::level;

struct Stage {
    living: Living,
    floor: Footing,
    frames: Vec<Frame>,
    view: scene::Camera,
}

/// The player and Richard stand before each other in the open.
fn stage(who: &str) -> Stage {
    let floor = Footing::level([Vec2::splat(-9.), Vec2::splat(9.)], Vec2::ZERO).unwrap();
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
