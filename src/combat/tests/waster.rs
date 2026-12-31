//! Two who practise with blades of wood in the village.
use super::*;
use crate::people::joint;

/// Both have their own swords at their sides, and those of wood in their hands.
struct Lesson {
    duel: Duel,
    floor: Footing,
    gait: Locomotion,
    eye: Vec3,
    steps: usize,
}

impl Lesson {
    fn new(hard: f32) -> Self {
        let (mut duel, floor) = shells(&[0.015, -0.035]);
        duel.agree(Some(Truce {
            eye: Vec3::new(0., -1.3, EYE),
            look: Vec2::Y,
            armed: [false; 2],
            free: true,
        }));
        let eye = Vec3::Z * EYE;
        duel.reset(eye, Vec3::NEG_Y, &floor).unwrap();
        let mut it = Self {
            duel,
            floor,
            gait: Locomotion::new(Vec3::ZERO, 0.),
            eye,
            steps: 0,
        };
        it.wears();
        it.run(0.5, |_, _| {});
        assert!(it.duel.practises(true) && !it.duel.practises(true));
        it.duel.comes_so_hard(hard);
        it.duel.rouse();
        it
    }

    /// Whose swords they are is told again in every picture.
    fn wears(&mut self) {
        let [own, his] = ["castile", "durham"].map(Make::of);
        self.duel.gird(own, false);
        self.duel.arm(1, his);
    }

    /// He looks at the other one, stays near him and does with the button what
    /// `hand` does.
    fn run(&mut self, seconds: f32, mut hand: impl FnMut(&mut Duel, usize)) {
        for _ in 0..(seconds / STEP) as usize {
            let dt = if self.steps == 0 { 0. } else { STEP };
            self.wears();
            hand(&mut self.duel, self.steps);
            self.steps += 1;
            let duel = &mut self.duel;
            let way = (duel.other().0 - self.eye).with_z(0.);
            let look = way.normalize();
            duel.look(look);
            if duel.on_guard() {
                self.gait.lead(duel.bare());
                self.gait.face(duel.front(self.eye, look).truncate());
            } else {
                self.gait.regard(None);
            }
            self.gait.lunge(duel.lunges());
            let pace = if way.length() > 1.5 { 1.2 } else { 0. };
            let goal = self.eye + look * pace * dt;
            self.eye = duel.constrain(&self.floor, self.eye, goal, dt);
            if let Some((eye, yaw)) = duel.risen() {
                self.eye = eye;
                self.gait = Locomotion::new(eye - Vec3::Z * EYE, yaw);
            }
            let walk = duel.walk(0);
            let feet = self.eye - Vec3::Z * EYE;
            let frame = self.gait.step(&walk, feet, dt, |_| 0.).frame;
            duel.step(&self.floor, frame, self.eye, dt);
        }
    }

    fn knocks(&self, by: usize) -> Vec<f64> {
        let his = |it: &&serde_json::Value| it["kind"] == "contact" && it["by"] == by;
        let all = self.duel.history.iter().filter(his);
        all.map(|it| it["joules"].as_f64().unwrap()).collect()
    }

    fn whole(&self) -> bool {
        self.duel.fighters.iter().all(|man| {
            let it = &man.response;
            let limbs = it.limbs.iter().any(|limb| limb.off || limb.broken);
            it.wounds == 0 && it.flow == 0. && it.lost == 0. && !limbs && man.wounds.is_empty()
        })
    }
}

/// So long he holds the button, and so often he begins, in steps.
fn strikes(every: usize, holds: usize) -> impl FnMut(&mut Duel, usize) {
    move |duel, i| match i % every {
        0 => duel.press(true),
        k if k == holds => duel.press(false),
        _ => {}
    }
}

/// It goes on until one of them has had enough of it. Nobody bleeds, and
/// afterwards each has his own sword at his side and nothing in his hand.
#[test]
fn combat_a_bout_with_wood_is_won_without_a_wound() {
    for (every, holds) in [(110, 4), (170, 70)] {
        let mut it = Lesson::new(1.);
        assert!(it.duel.has_wood() && it.duel.armed() && !it.duel.bare());
        let made = |it: &Lesson, i: usize| it.duel.fighters[i].sword.make.id.clone();
        assert_eq!([0, 1].map(|i| made(&it, i)), ["practice-blade"; 2]);
        let mut news = vec![];
        let mut seconds = 0.;
        let over =
            |it: &([usize; 2], Did)| matches!(it.1, Did::Felled | Did::GaveUp | Did::Disarmed);
        while seconds < 40. && !news.iter().any(over) {
            it.run(0.25, strikes(every, holds));
            news.extend(it.duel.news());
            seconds += 0.25;
        }
        println!(
            "{every} {holds}: {seconds} s, his {:.1?}, the other's {:.1?}, {news:?}",
            it.knocks(0),
            it.knocks(1)
        );
        assert!(news.iter().any(over), "nobody has had enough");
        assert!(news.contains(&([0, 1], Did::Struck)) && it.whole());
        assert!(
            !news
                .iter()
                .any(|it| matches!(it.1, Did::Wounded | Did::Killed))
        );
        assert!((2..=12).contains(&it.knocks(0).len()));
        it.duel.practises(false);
        it.duel.news();
        it.run(9., |_, _| {});
        assert!(!it.duel.has_wood() && it.duel.bare() && !it.duel.on_guard());
        let own = |kind| (Some(kind), false);
        assert_eq!(
            [0, 1].map(|i| it.duel.sword(i)),
            [own("castile"), own("durham")]
        );
        assert!(it.duel.lost().is_none() && it.duel.lost_by(1).is_none() && it.whole());
        assert!(it.duel.news().is_empty());
        // The two of wood lie there until nobody sees them.
        let lie = it.duel.wood_now();
        assert!(lie.len() == 2 && lie.iter().all(|(_, at)| (0. ..0.12).contains(&at.offset.z)));
        it.duel.clears();
        assert!(it.duel.wood_now().is_empty());
        // He can draw his own sword again.
        let own = Make::of("castile");
        for _ in 0..240 {
            it.duel.gird(own, true);
            let still = it
                .gait
                .step(&it.duel.walk(0), it.eye - Vec3::Z * EYE, STEP, |_| 0.);
            it.duel.step(&it.floor, still.frame, it.eye, STEP);
        }
        assert_eq!(it.duel.sword(0), (Some("castile"), true));
    }
}

/// Nothing leaps from one step to the next as they put the blades down, and
/// his own sword does not move from his side.
#[test]
fn combat_the_blades_of_wood_are_put_down_without_a_jump() {
    let mut it = Lesson::new(1.);
    it.run(1.2, |_, _| {});
    it.duel.practises(false);
    let mut last: Option<([Vec3; 2], [Vec3; 4], [Vec3; 4])> = None;
    let (mut leap, mut empty, mut side) = (0f32, 0f32, 0f32);
    for i in 0..(6. / STEP) as usize {
        it.run(1.01 * STEP, |_, _| {});
        let men = &it.duel.fighters;
        let own = men.each_ref().map(|man| man.shown().offset);
        let hands: [Vec3; 4] = std::array::from_fn(|k| {
            let frame = men[k / 2].last.as_ref().unwrap();
            frame.joint(joint::limb(k % 2) + joint::HAND).offset
        });
        let Some((swords, before, speeds)) = &last else {
            last = Some((own, hands, [Vec3::ZERO; 4]));
            continue;
        };
        let now = std::array::from_fn(|k| (hands[k] - before[k]) / STEP);
        for k in 0..4 {
            if i > 1 {
                leap = leap.max((now[k] - speeds[k]).length());
            }
            if !men[k / 2].sword.held() {
                empty = empty.max(now[k].length());
            }
        }
        for (a, b) in swords.iter().zip(&own) {
            side = side.max(a.distance(*b) / STEP);
        }
        last = Some((own, hands, now));
    }
    println!(
        "a hand gets {leap:.2} m/s faster in a step at most and goes {empty:.2} m/s when it is empty, the swords at their sides {side:.2}"
    );
    // A sword that he puts away at his side does no better than that.
    assert!(leap < 1.8 && empty < 3.8 && side < 1.5);
    assert!(!it.duel.has_wood() && it.duel.wood_now().len() == 2);
}

/// Whoever does not come hard strikes less often, and what he does is softer.
#[test]
fn combat_the_other_one_can_hold_back() {
    let [hard, soft] = [1., 0.3].map(|hard| {
        let mut it = Lesson::new(hard);
        let mut seconds = 0.;
        while seconds < 30. && !it.duel.down() {
            it.run(0.5, |_, _| {});
            seconds += 0.5;
        }
        let (hits, strokes) = (it.knocks(1), it.duel.fighters[1].swings);
        println!("{hard}: {strokes} strokes in {seconds} s, {hits:.1?}");
        assert!(it.whole() && strokes > 2);
        let joules = hits.iter().sum::<f64>() / hits.len() as f64;
        (strokes as f32 / seconds, joules)
    });
    assert!(soft.0 < 0.7 * hard.0 && soft.1 < 0.6 * hard.1);
}
