use super::*;
use crate::{
    accel::stands,
    footing::EYE,
    motion::{Kind, Pose, Time},
    parish::Thing,
    people::{JOINTS, joint, tests::level},
};
use glam::{Mat4, Vec2};

/// One man on an empty floor, and what he does with his food.
struct Alone {
    living: Living,
    floor: Footing,
    walk: Arc<Walk>,
    /// What the last picture had.
    frame: Option<Frame>,
    /// Bites until now.
    bites: usize,
}

impl Alone {
    fn new(held: &str) -> Self {
        let mut living = Living::new(vec!["william".into()], &[], None).unwrap();
        let walk = Arc::new(level(0.0146));
        living.systems.eat.walk = Some(walk.clone());
        let man = &mut living.parish.man;
        man.pack.clear();
        man.torch = None;
        man.held = Some(Thing::new(held));
        Self {
            living,
            floor: Footing::level([Vec2::splat(-9.), Vec2::splat(9.)], Vec2::ZERO).unwrap(),
            walk,
            frame: None,
            bites: 0,
        }
    }

    fn around(&mut self) -> (Around<'_>, &mut Living) {
        let view = scene::Camera::new(Vec3::Z * EYE, Vec3::new(0., -5., EYE), 60.).unwrap();
        let around = Around {
            floor: &mut self.floor,
            bout: None,
            errand: None,
            gate: None,
            view,
            lens: view,
            weather: Default::default(),
            marvel: None,
        };
        (around, &mut self.living)
    }

    fn man(&mut self) -> &mut crate::parish::Man {
        &mut self.living.parish.man
    }

    /// How many bites of what he holds are gone.
    fn gone(&mut self) -> Option<usize> {
        let held = self.living.parish.man.held.as_ref()?;
        Some(bites(Food::of(&held.kind)?, held.worn))
    }

    /// X, if it does anything now.
    fn press(&mut self) -> bool {
        let (around, living) = self.around();
        living.press(K::KeyX, around)
    }

    /// One picture. Returns where the food is.
    fn go_on(&mut self, dt: f32) -> Option<Mat4> {
        let before = self.living.parish.man.held.clone();
        let mut frames = vec![self.walk.sample(0.)];
        let (around, living) = self.around();
        living.advance(dt, around, &mut frames).unwrap();
        self.bites += usize::from(before != self.living.parish.man.held);
        self.frame = frames.pop();
        let (how, served) = self.living.systems.eat.meal.served?;
        // The card shows nothing that is inside out.
        assert!(stands(Kind::Equipment, served.food));
        let ale = ale(served.food, how.left()).unwrap_or(AWAY);
        assert!([ale, served.piece].map(|at| stands(Kind::Object, at)) == [true; 2]);
        Some(served.food)
    }

    /// Go on until it is so. Returns the seconds that took.
    fn until(&mut self, hz: f32, so: impl Fn(&mut Self) -> bool) -> f32 {
        for k in 0..(30. * hz) as usize {
            if so(self) {
                return k as f32 / hz;
            }
            self.go_on(1. / hz);
        }
        panic!("it never came to that");
    }

    fn hand(&self) -> &Hand {
        &self.living.systems.eat.meal.hand
    }
}

fn ready(it: &mut Alone) -> bool {
    it.hand().lift.at >= 1.
}

#[test]
fn x_takes_a_bite_and_after_the_last_one_his_hand_is_empty() {
    for (food, line, most) in [
        (Food::Loaf, "X   Take a bite of the loaf of whole wheat", 9.),
        (Food::Cheese, "X   Take a bite of the cheese", 9.),
        (Food::Cup, "X   Drink from the cup of ale", 5.),
    ] {
        let mut it = Alone::new(food.model());
        it.man().body.hunger = 0.99;
        let rises = it.until(60., ready);
        assert!(rises < 1.5, "his hand takes {rises} seconds");
        for bite in 1..=food.bites() {
            it.go_on(0.02);
            assert_eq!(it.living.hint(), line);
            assert!(it.press());
            // X once more does nothing else until his mouth has closed.
            it.go_on(0.02);
            assert_eq!(it.living.hint(), line);
            assert!(it.press());
            let seconds = it.until(60., |it| it.bites == bite);
            assert!((0.5..most).contains(&seconds), "{food:?} {bite}: {seconds}");
            assert_eq!(it.gone(), (bite < food.bites()).then_some(bite));
        }
        // It has done him good, his hand goes down, and nothing is left.
        assert!(it.man().body.hunger < 0.9);
        it.until(60., |it| it.living.systems.eat.meal.food.is_none());
        assert!(it.living.hint().is_empty() && it.man().pack.is_empty());
        let (frame, stood) = (it.frame.unwrap(), it.walk.sample(0.));
        assert_eq!(frame.joints, stood.joints);
    }
}

#[test]
fn the_food_from_the_york_shops_fits_every_bite_of_its_model() {
    for id in ["bacon", "salt-beef", "white-loaf"] {
        let mut it = Alone::new(id);
        let food = Food::of(id).unwrap();
        let kind = it.living.kinds.get(id).unwrap();
        assert_eq!(kind.lies.as_deref(), Some(food.model()));
        assert_eq!(kind.meal.unwrap().bites as usize, food.bites());
        it.until(60., ready);
        for bite in 1..=food.bites() {
            it.go_on(0.02);
            assert!(it.press());
            assert!(it.until(60., |it| it.bites == bite) < 9.);
        }
        assert!(it.man().held.is_none());
    }
}

#[test]
fn he_chews_with_closed_lips_before_he_takes_the_next_bite() {
    let mut it = Alone::new("loaf");
    it.until(120., ready);
    assert!(it.press());
    it.until(120., |it| it.bites == 1);
    let (mut turns, mut down) = (0, false);
    for _ in 0..(4.2 * 120.) as usize {
        it.press();
        it.go_on(1. / 120.);
        let mouth = it.hand().mouth;
        assert!(
            mouth.lips < 0.2 && it.hand().near.at < 1.,
            "he eats with an open mouth"
        );
        turns += usize::from(!down && mouth.jaw > 0.03);
        down = mouth.jaw > 0.03 || down && mouth.jaw > 0.01;
    }
    assert!((4..=7).contains(&turns), "he chews {turns} times");
    // He has asked for the next one long ago, and now it comes.
    let more = it.until(120., |it| it.bites == 2);
    assert!(more < 2., "{more}");
}

#[test]
fn a_bite_is_the_same_at_any_rate() {
    let seen = |food: Food, hz: usize| {
        let mut it = Alone::new(food.model());
        let mut all = vec![];
        for i in 1..=5 * hz {
            // The first picture after two seconds.
            if i == 2 * hz + 1 {
                assert!(it.press());
            }
            let at = it.go_on(1. / hz as f32);
            if i % (hz / 6) == 0 {
                all.push((
                    at.map(|at| at.w_axis.truncate()),
                    it.gone(),
                    it.hand().mouth,
                ));
            }
        }
        all
    };
    for food in [Food::Loaf, Food::Cup] {
        let best = seen(food, 720);
        for hz in [30, 60, 144] {
            for (i, (a, b)) in seen(food, hz).into_iter().zip(&best).enumerate() {
                let (Some(at), Some(there)) = (a.0, b.0) else {
                    assert_eq!(a.0.is_some(), b.0.is_some(), "{food:?} {hz} at {i}");
                    continue;
                };
                let off = at.distance(there);
                assert!(off < 0.002, "{food:?} {hz} at {i}: {off}");
                assert_eq!(a.1, b.1, "{food:?} {hz} at {i}");
                assert!((a.2.jaw - b.2.jaw).abs() < 0.02, "{food:?} {hz} at {i}");
            }
        }
    }
}

/// How far a joint turns at most from one picture to the next. His fingers
/// are three times as quick as the others.
fn jump(before: &Frame, after: &Frame) -> f32 {
    let fingers = joint::finger(0, 0)..joint::finger(0, 0) + 15;
    let turn = |k: usize| {
        let [a, b] = [before, after].map(|frame| frame.joints[k].rotation);
        let turned = a.angle_between(b);
        if fingers.contains(&k) {
            turned / 3.
        } else {
            turned
        }
    };
    (0..JOINTS).map(turn).fold(0., f32::max)
}

#[test]
fn whatever_comes_between_nothing_jumps_and_nothing_is_lost() {
    for food in [Food::Loaf, Food::Cheese, Food::Cup] {
        // He draws his sword so many hundredths of a second after X.
        for when in (0..330).step_by(15) {
            let mut it = Alone::new(food.model());
            it.until(120., ready);
            assert!(it.press());
            let mut last = it.frame.clone().unwrap();
            let mut place: Option<Mat4> = None;
            for k in 0..4 * 120 {
                it.man().drawn = k as f32 / 120. >= when as f32 / 100.;
                let food_at = it.go_on(1. / 120.);
                let now = it.frame.clone().unwrap();
                let most = jump(&last, &now);
                assert!(most < 0.13, "{food:?} {when} {k}: a joint jumps by {most}");
                if let (Some(a), Some(b)) = (place, food_at) {
                    let far = a.w_axis.distance(b.w_axis);
                    assert!(far < 0.035, "{food:?} {when} {k}: it jumps by {far}");
                }
                (last, place) = (now, food_at);
            }
            // It is in his pack, less by the one bite that he may have had.
            let (bites_had, man) = (it.bites, it.man());
            assert!(man.held.is_none() && man.pack.len() == 1, "{when}");
            let worn = man.pack[0].worn;
            assert!(
                bites(food, worn) <= 1 && bites_had >= 1,
                "{food:?} {when} {worn}"
            );
        }
    }
}

#[test]
fn he_is_told_once_that_he_is_hungry() {
    let mut it = Alone::new("loaf");
    let mut told = vec![];
    let day = [
        (0.6, 0.1),
        (0.8, 0.1),
        (0.9, 0.2),
        (0.9, 0.8),
        (0.9, 0.9),
        (0.1, 0.9),
    ];
    for (hunger, tired) in day {
        let body = &mut it.man().body;
        (body.hunger, body.tired) = (hunger, tired);
        it.living.cue = None;
        it.go_on(0.02);
        told.push(it.living.cue.map(|(line, _)| line));
    }
    let [hungry, both] = ["You are hungry", "You are hungry and tired"].map(Some);
    assert_eq!(told, [None, hungry, None, both, None, None]);
}

#[test]
fn on_a_page_his_hand_is_at_once_where_it_belongs() {
    let mut it = Alone::new("loaf");
    assert!(it.go_on(0.).is_some());
    let time = it.frame.as_ref().unwrap().time;
    assert!(ready(&mut it) && time == 1.);
    // He has put it down, and it is out of his hand.
    it.man().held = None;
    it.living.systems.eat.meal.let_go();
    assert!(it.go_on(0.).is_none());
    assert_eq!(it.frame.as_ref().unwrap().time, 2.);
    assert_eq!(it.frame.as_ref().unwrap().joints, it.walk.sample(0.).joints);
    it.man().held = Some(Thing::new("ale-cup"));
    assert!(it.go_on(0.).is_some());
    // In the open the same takes its time.
    it.man().held = None;
    assert!(it.go_on(0.02).is_some() && it.frame.as_ref().unwrap().time == 0.);
}

#[test]
fn what_he_has_eaten_is_gone_from_the_thing_wherever_it_is() {
    let models = crate::scene::objects::list().unwrap();
    let room = "fixtures/room/room.json".as_ref();
    let scene = Scene::load_for_view(room, None, &[], &[], &models).unwrap();
    let kinds = Kinds::read().unwrap();
    let mut objects = Objects::new(&scene);
    let mut seen = |food: Food, worn: f32| -> Vec<Mat4> {
        let mut pose: Pose = scene.pose(Time::default()).unwrap();
        let holder = ("lying", 3);
        let at = Mat4::from_translation(Vec3::new(1., 2., 0.5));
        assert!(objects.put(food.model(), holder, at));
        left_over(&mut objects, food.model(), holder, worn);
        objects.show(&mut pose);
        let copy = (scene.objects.iter()).find(|it| it.name == food.model());
        pose.transforms[copy.unwrap().parts.clone()].to_vec()
    };
    for food in [Food::Loaf, Food::Cheese] {
        // Every bite of the list is a part of its own, and the first is first.
        let all = food.bites();
        assert_eq!(
            kinds.get(food.model()).unwrap().meal.unwrap().bites as usize,
            all
        );
        for gone in [0, 1, all / 2, all - 1] {
            let parts = seen(food, gone as f32 / all as f32);
            assert_eq!(parts.len(), all);
            for (k, at) in parts.iter().enumerate() {
                assert_eq!(*at == AWAY, k < gone, "{food:?} {gone}: {k}");
            }
        }
    }
    assert_eq!(
        kinds.get("ale-cup").unwrap().meal.unwrap().bites as usize,
        Food::Cup.bites()
    );
    let levels = [0., 0.25, 0.5, 0.75, 1.].map(|worn| {
        let parts = seen(Food::Cup, worn);
        assert_eq!(parts.len(), 2);
        (parts[1] != AWAY).then(|| parts[1].transform_point3(Vec3::Z * 0.046).z)
    });
    assert!(
        levels.is_sorted_by(|a, b| a > b) && levels[4].is_none(),
        "{levels:?}"
    );
}
