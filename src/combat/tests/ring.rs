//! Several men at once against one of them, all with bare hands.
use super::*;
use crate::people::joint;

/// How they are to begin: so many come from all sides.
const TALL: [f32; 8] = [0.015, -0.035, 0.03, -0.01, 0.05, 0.0, -0.05, 0.02];

/// The player in the middle, and what he does.
struct Yard {
    duel: Duel,
    floor: Footing,
    eye: Vec3,
    gait: Locomotion,
    look: Vec2,
    /// Steps so far, and when each of the others began a blow.
    steps: usize,
    begun: Vec<(f32, usize)>,
    strikes: Vec<bool>,
}

fn stand(duel: &Duel, man: usize, at: Vec2, look: Vec2) -> Stand {
    let feet = at.extend(0.);
    let walk = duel.walk(man);
    let mut gait = Locomotion::new(feet, look.x.atan2(-look.y));
    let frame = gait.step(&walk, feet, 0., |_| 0.).frame;
    Stand {
        walk,
        gait,
        eye: feet + Vec3::Z * EYE,
        side: look,
        course: None,
        velocity: Vec2::ZERO,
        frame,
        down: false,
    }
}

impl Yard {
    /// So many are after him and stand so far away.
    fn new(count: usize, far: f32) -> Self {
        let (mut duel, floor) = shells(&TALL[..=count]);
        let eye = Vec3::Z * EYE;
        let place = |i: usize| {
            let turn = std::f32::consts::TAU * i as f32 / count as f32;
            far * Vec2::from_angle(turn).rotate(Vec2::NEG_Y)
        };
        duel.agree(Some(Truce {
            eye: place(0).extend(EYE),
            look: Vec2::Y,
            armed: [false; 2],
            free: true,
        }));
        duel.reset(eye, Vec3::NEG_Y, &floor).unwrap();
        let all: Vec<usize> = (1..=count).collect();
        duel.calls(all.clone(), all.clone());
        for man in duel.missing() {
            let at = place(man - 1);
            let stand = stand(&duel, man, at, -at.normalize());
            duel.joins(man, stand);
        }
        for man in all {
            duel.rouses(man);
        }
        Self {
            duel,
            floor,
            eye,
            gait: Locomotion::new(Vec3::ZERO, 0.),
            look: Vec2::NEG_Y,
            steps: 0,
            begun: vec![],
            strikes: vec![false; count + 1],
        }
    }

    /// One step in which he goes this way.
    fn step(&mut self, goes: Vec2) {
        let dt = if self.steps == 0 { 0. } else { STEP };
        self.steps += 1;
        let look = self.look.extend(0.);
        self.duel.look(look);
        if self.duel.on_guard() {
            self.gait.lead(self.duel.bare());
            let front = self.duel.front(self.eye, look);
            self.gait.face(front.truncate());
        } else {
            self.gait.regard(None);
        }
        let next = self.eye + (goes * dt).extend(0.);
        self.eye = self.duel.constrain(&self.floor, self.eye, next, dt);
        let feet = self.eye - Vec3::Z * EYE;
        let walk = self.duel.walk(0);
        let frame = self.gait.step(&walk, feet, dt, |_| 0.).frame;
        self.duel.step(&self.floor, frame, self.eye, dt);
        for man in 1..self.strikes.len() {
            let strikes = self.duel.man(man).unwrap().fists.strikes();
            if strikes && !self.strikes[man] {
                self.begun.push((self.time(), man));
            }
            self.strikes[man] = strikes;
        }
    }

    fn time(&self) -> f32 {
        self.steps as f32 * STEP
    }

    fn at(&self, man: usize) -> Vec2 {
        self.duel.stands(man).unwrap().0.truncate() - self.eye.truncate()
    }

    fn up(&self) -> impl Iterator<Item = usize> {
        (1..self.strikes.len()).filter(|man| !self.duel.lies(*man) && !self.duel.gives_up(*man))
    }

    /// He turns to the nearest who still stands.
    fn turns(&mut self) {
        let near = |a: &usize, b: &usize| self.at(*a).length().total_cmp(&self.at(*b).length());
        if let Some(man) = self.up().min_by(near) {
            self.look = self.at(man).normalize();
        }
    }

    fn hits(&self, by: usize) -> usize {
        let his = |it: &&serde_json::Value| it["kind"] == "fist" && it["by"] == by;
        self.duel.history.iter().filter(his).count()
    }
}

/// So many blows at the most begin within half a second.
fn most_at_once(begun: &[(f32, usize)]) -> usize {
    let within = |t: f32| {
        begun
            .iter()
            .filter(|it| (t..t + 0.499).contains(&it.0))
            .count()
    };
    begun.iter().map(|it| within(it.0)).max().unwrap_or(0)
}

#[test]
fn a_ring_of_them_leaves_room_and_strikes_in_turn() {
    for count in [2, 3, 5, 7] {
        let mut it = Yard::new(count, 3.4);
        let (mut apart, mut near, mut wide) = (f32::MAX, f32::MAX, 0f32);
        for i in 0..(6. / STEP) as usize {
            it.step(Vec2::ZERO);
            let all: Vec<Vec2> = it.up().map(|man| it.at(man)).collect();
            for (k, a) in all.iter().enumerate() {
                for b in &all[k + 1..] {
                    apart = apart.min(a.distance(*b));
                }
                near = near.min(a.length());
                if i as f32 * STEP > 2. && !it.duel.down() {
                    wide = wide.max(a.length());
                }
            }
        }
        let most = most_at_once(&it.begun);
        let who: std::collections::BTreeSet<_> = it.begun.iter().map(|it| it.1).collect();
        let hits: usize = (1..=count).map(|man| it.hits(man)).sum();
        println!(
            "{count}: {apart:.2} m apart, {near:.2} to {wide:.2} m from him, {} blows by {} of \
             them, {hits} hit, {most} at once, he lies {}",
            it.begun.len(),
            who.len(),
            it.duel.down()
        );
        assert!(apart > 0.5 && near > 0.5, "somebody stands in somebody");
        assert!(wide < 2.2, "somebody stays away");
        assert!(most <= 2, "{most} at once");
        assert!(who.len() >= count.min(3) && hits > 3);
    }
}

/// He strikes at whoever is nearest, as fast as this, until they or he have
/// had enough. Who won, after what time, and how many blows each side landed.
fn fights(count: usize, every: usize) -> (bool, f32, [usize; 2]) {
    let mut it = Yard::new(count, 2.6);
    let mut own = 0;
    while it.time() < 40. {
        if it.duel.down() || it.up().next().is_none() {
            break;
        }
        it.turns();
        if it.steps.is_multiple_of(every) && it.steps > 40 {
            it.duel.press(true);
            it.duel.press(false);
        }
        let way = it.look;
        let far = it
            .up()
            .map(|man| it.at(man).length())
            .fold(f32::MAX, f32::min);
        it.step(if far > 1. { 1.4 * way } else { Vec2::ZERO });
        own = own.max(it.hits(0));
    }
    let theirs = (1..=count).map(|man| it.hits(man)).sum();
    let won = !it.duel.down() && it.up().next().is_none();
    println!(
        "against {count}, a blow every {:.2} s: won {won} after {:.1} s, {own} against {theirs}",
        every as f32 * STEP,
        it.time()
    );
    (won, it.time(), [own, theirs])
}

#[test]
fn he_wins_against_one_and_hardly_against_five() {
    let paces = [45, 54, 66, 80];
    let won = [1, 2, 3, 5].map(|count| paces.iter().filter(|it| fights(count, **it).0).count());
    println!("won {won:?} out of {}", paces.len());
    assert!(won[0] == paces.len() && won[1] > 0 && won[3] <= 1);
    // They do not let go of somebody who only holds his fists before him.
    let (won, _, [_, theirs]) = fights(5, 0);
    assert!(!won && theirs > 10);
}

/// Whoever comes at him goes round a man who lies between them.
#[test]
fn nobody_steps_on_a_man_who_lies_there() {
    let mut it = Yard::new(3, 1.5);
    it.duel.fells(2, 0, Did::Killed);
    for _ in 0..240 {
        it.step(Vec2::ZERO);
    }
    let lies = it.duel.man(2).unwrap().stretched().unwrap();
    let mut near = f32::MAX;
    // He goes to the other side of him.
    for i in 0..600 {
        let from = it.at(2).normalize_or(Vec2::Y);
        it.step(if i < 200 { 1.2 * from } else { Vec2::ZERO });
        for man in [1, 3].into_iter().filter(|_| i > 60) {
            let at = it.duel.stands(man).unwrap().0.truncate();
            near = lies.iter().map(|it| it.distance(at)).fold(near, f32::min);
        }
    }
    println!("{near:.2} m from him");
    assert!(near > 0.35);
}

#[test]
fn whoever_he_faces_is_struck_and_the_others_run_after_him() {
    let mut it = Yard::new(3, 1.6);
    for _ in 0..60 {
        it.step(Vec2::ZERO);
    }
    // Not the one in the place.
    let man = it.duel.led().last().unwrap();
    it.look = it.at(man).normalize();
    for i in 0..240 {
        it.look = it.at(man).normalize();
        if i % 60 == 20 {
            it.duel.press(true);
            it.duel.press(false);
        }
        it.step(Vec2::ZERO);
    }
    let taken = it.duel.man(man).unwrap().fists.taken;
    println!("{man} took {taken}");
    assert!(taken >= 2);
    let news = it.duel.news();
    assert!(news.contains(&([0, man], Did::Struck)));
}

/// Metres from him, as the village would give them.
fn rooms(it: &mut Yard, next: usize) {
    let all: Vec<Whereabouts> = (0..it.strikes.len())
        .map(|man| Whereabouts {
            far: if man == 0 { 0. } else { it.at(man).length() },
            hidden: false,
        })
        .collect();
    it.duel.house(Some(next), &all);
}

#[test]
fn the_constable_has_the_place_until_a_cut_is_meant_for_somebody_else() {
    let makes = Make::one_handed();
    let mut it = Yard::new(3, 2.4);
    it.duel.gird(Some(&makes[0]), false);
    let constable = 3;
    it.duel.arm(constable, Some(&makes[1]));
    while it.time() < 2.5 {
        it.look = it.at(constable).normalize();
        it.step(Vec2::ZERO);
    }
    assert_eq!(it.duel.second(), constable);
    assert!(it.duel.sword(constable).1, "he has not drawn it");
    // Now the player draws his own and turns to somebody else.
    it.duel.gird(Some(&makes[0]), true);
    let man = 1;
    while it.time() < 4.5 {
        it.look = it.at(man).normalize();
        it.step(Vec2::ZERO);
    }
    assert!(it.duel.armed());
    rooms(&mut it, man);
    assert_eq!(it.duel.second(), constable);
    // What they have done to him so far does not matter here.
    it.duel.fighters[0].response = Default::default();
    let mut took = false;
    for i in 0..240 {
        it.look = it.at(man).normalize();
        if i % 80 == 10 {
            // Nobody loses the place while his blade is on its way.
            while it.duel.fighters[1].stroke.attacking() {
                it.step(Vec2::ZERO);
            }
            it.duel.press(true);
            assert_eq!(
                it.duel.second(),
                man,
                "whoever he strikes at takes the place"
            );
        }
        if i % 80 == 40 {
            it.duel.press(false);
        }
        it.step(Vec2::ZERO);
        took |= it.duel.man(man).unwrap().response.wounds > 0;
        if took {
            break;
        }
    }
    assert!(took, "the cut went past him");
    // A quick cut has arrived before the button is up again.
    it.duel.press(false);
    for _ in 0..240 {
        it.step(Vec2::ZERO);
    }
    assert!(it.duel.down() || it.duel.second() == constable);
}

#[test]
fn they_run_after_him_and_leave_him_alone_when_he_is_down_or_gives_up() {
    // He goes away at a walk, and nobody stays behind.
    let mut it = Yard::new(3, 1.6);
    for _ in 0..90 {
        it.step(Vec2::ZERO);
    }
    let way = Vec2::new(0.6, 0.8);
    while it.time() < 3.6 {
        it.look = way;
        it.step(1.5 * way);
    }
    let far = it.up().map(|man| it.at(man).length()).fold(0., f32::max);
    println!("{far:.2} m behind him, he lies {}", it.duel.down());
    assert!(far < 2.6);
    // At a run he gets away from them.
    let mut it = Yard::new(3, 1.6);
    for _ in 0..90 {
        it.step(Vec2::ZERO);
    }
    while it.time() < 2.4 {
        it.look = way;
        let share = ((it.time() - 0.7) / 0.7).clamp(0., 1.);
        it.step(5. * share * way);
    }
    let near = it
        .up()
        .map(|man| it.at(man).length())
        .fold(f32::MAX, f32::min);
    println!("{near:.2} m ahead of them, he lies {}", it.duel.down());
    assert!(near > 1.6 && !it.duel.down());
    // He gives up, or lies there.
    for gives_up in [true, false] {
        let mut it = Yard::new(3, 1.6);
        it.duel.hunt(true);
        for _ in 0..360 {
            it.step(Vec2::ZERO);
        }
        if gives_up {
            it.duel.give_up();
        } else {
            it.duel.fighters[0].response.fells(Vec3::Y, 9.);
        }
        for _ in 0..60 {
            it.step(Vec2::ZERO);
        }
        let (begun, hits) = (it.begun.len(), it.hits(1) + it.hits(2) + it.hits(3));
        for _ in 0..240 {
            it.step(Vec2::ZERO);
        }
        let after = it.hits(1) + it.hits(2) + it.hits(3);
        println!("{gives_up}: {begun} blows, {hits} before, {after} after");
        assert!(begun > 2 && (it.begun.len(), after) == (begun, hits));
        let far = it.up().map(|man| it.at(man).length()).fold(0., f32::max);
        assert!(far < 2.6, "{far}");
    }
}

#[test]
fn his_forearms_stop_what_is_meant_for_his_face() {
    // Joules that his head and his trunk have had, and how many blows of all.
    let bears = |covers: bool| {
        let (mut sum, mut all, mut through) = (0., 0, 0);
        for luck in 0..5 {
            let mut it = Yard::new(1, 1.1);
            it.duel.rival.dice += 7919 * luck;
            for i in 0..1200 {
                if i == 30 {
                    it.duel.cover(covers);
                }
                it.turns();
                it.step(Vec2::ZERO);
            }
            for hit in it.duel.history.iter().filter(|it| it["kind"] == "fist") {
                all += 1;
                let joint = hit["joint"].as_u64().unwrap() as usize;
                if joint <= joint::HEAD {
                    through += 1;
                    sum += hit["felt"].as_f64().unwrap();
                }
            }
        }
        println!("{covers}: {through} of {all} blows come through, with {sum:.0} J");
        (all, through, sum)
    };
    let [open, covered] = [false, true].map(bears);
    assert!(open.0 > 10 && covered.0 > 10);
    assert!(covered.1 * 3 < covered.0 && covered.2 < 0.6 * open.2);
}

#[test]
fn he_stays_on_guard_while_the_man_before_him_gets_up() {
    let mut it = Yard::new(1, 1.1);
    for _ in 0..60 {
        it.step(Vec2::ZERO);
    }
    it.duel.press(true);
    it.duel.press(false);
    for _ in 0..30 {
        it.step(Vec2::ZERO);
    }
    assert!(it.duel.on_guard());
    it.duel.fighters[1].response.fells(Vec3::NEG_Y, 0.8);
    let (mut lay, mut least) = (0, 1f32);
    for _ in 0..1200 {
        it.step(Vec2::ZERO);
        if it.duel.other_down() {
            lay += 1;
            assert!(it.duel.on_guard(), "his hands go down");
        }
        least = least.min(it.duel.fighters[0].fists.up());
        if lay > 0 && !it.duel.other_down() {
            break;
        }
    }
    println!("he lay for {:.1} s, fists up {least:.2}", lay as f32 * STEP);
    assert!(lay > 60 && !it.duel.other_down() && least > 0.99);
    // Before a dead man they sink.
    it.duel.fighters[1].response.fells(Vec3::NEG_Y, 0.8);
    it.duel.fighters[1].response.state = State::Catastrophic;
    for _ in 0..360 {
        it.step(Vec2::ZERO);
    }
    assert!(!it.duel.on_guard());
}

/// Whatever the mouse does and wherever he goes, he stays with the man he has
/// locked on to, until he lets go himself. Then he can take another one.
#[test]
fn he_stays_locked_on_until_he_lets_go() {
    let mut it = Yard::new(4, 1.6);
    for _ in 0..90 {
        it.look = it.at(2).normalize();
        it.step(Vec2::ZERO);
    }
    assert!(it.duel.foe().is_none(), "nobody asked for a lock");
    it.duel.switch();
    assert_eq!(it.duel.locked_on(), Some(2));
    let mut far = 0f32;
    for i in 0..960 {
        // The view goes along with him, as it does in the picture.
        it.look = it.at(2).normalize();
        it.duel
            .pick(Vec2::new(if i % 240 < 120 { 0.12 } else { -0.12 }, 0.));
        if i % 200 == 50 {
            it.duel.press(true);
            it.duel.press(false);
        }
        // He runs away from all of them for a while.
        it.step(if i > 480 { -4.5 * it.look } else { Vec2::ZERO });
        it.duel.fighters[0].response = Default::default();
        far = far.max(it.at(2).length());
        assert_eq!(it.duel.locked_on(), Some(2), "after {i} steps");
        assert!(it.duel.on_guard() && it.duel.foe().is_some());
    }
    println!("{far:.1} m away from him at the most");
    // The same key lets go of him, and takes hold of whoever he looks at then.
    it.duel.switch();
    assert!(it.duel.foe().is_none() && it.duel.locked_on().is_none());
    for _ in 0..60 {
        it.look = it.at(4).normalize();
        it.step(Vec2::ZERO);
    }
    it.duel.switch();
    assert_eq!(it.duel.locked_on(), Some(4));
    // Once that one lies there he goes on to the next.
    it.duel.fells(4, 0, Did::Killed);
    for _ in 0..30 {
        it.step(Vec2::ZERO);
    }
    let next = it.duel.locked_on();
    assert!(next.is_some() && next != Some(4), "{next:?}");
}

/// He cuts one after the other, all of whom stand round him, and nobody is
/// spared because others bleed already. `swords` of them have one too.
fn cuts_them_all(count: usize, swords: usize) -> [usize; 3] {
    let makes = Make::one_handed();
    let mut it = Yard::new(count, 1.7);
    it.duel.gird(Some(&makes[0]), true);
    for man in 1..=swords {
        it.duel.arm(man, Some(&makes[1]));
    }
    while it.time() < 2.5 {
        it.look = it.at(1).normalize();
        it.step(Vec2::ZERO);
        it.duel.fighters[0].response.heals();
    }
    assert!(it.duel.armed());
    let (mut found, mut tried) = (0, 0);
    for turn in 0..3 {
        for man in 1..=count {
            if it.duel.lies(man) || it.duel.gives_up(man) {
                continue;
            }
            let before = it.duel.man(man).unwrap().response.wounds;
            // He goes up to him, and then he strikes.
            for _ in 0..240 {
                it.look = it.at(man).normalize();
                let far = it.at(man).length();
                it.step(if far > 1.35 {
                    1.6 * it.look
                } else {
                    Vec2::ZERO
                });
                it.duel.fighters[0].response.heals();
                if far < 1.4 {
                    break;
                }
            }
            tried += 1;
            for i in 0..110 {
                it.look = it.at(man).normalize();
                if i == 6 {
                    it.duel.press(true);
                } else if i == 9 {
                    it.duel.press(false);
                }
                it.step(Vec2::ZERO);
                // What they do to him does not matter here.
                it.duel.fighters[0].response.heals();
                it.duel.fighters[0].stroke.fatigue = 0.;
            }
            let him = it.duel.man(man).unwrap();
            let met = him.response.wounds > before;
            found += usize::from(met);
            println!(
                "  {turn}: {man} bleeds from {} wounds, met {met}",
                him.response.wounds
            );
            assert!(!met || it.duel.housed(man), "his blood has no room");
        }
    }
    let wounded = (1..=count).filter(|man| it.duel.man(*man).unwrap().response.wounds > 0);
    let wounded = wounded.count();
    let down = (1..=count).filter(|man| it.duel.lies(*man)).count();
    println!(
        "{count}, {swords} with swords: {found} of {tried} strokes met whom they were meant for, \
         {wounded} bleed, {down} lie"
    );
    [found, tried, wounded]
}

#[test]
fn he_can_cut_as_many_as_there_are() {
    for (count, swords) in [(4, 0), (7, 0), (4, 4)] {
        let [found, tried, wounded] = cuts_them_all(count, swords);
        assert_eq!(wounded, count, "somebody was spared");
        // Whoever has a sword himself wards off some of them.
        let least = if swords == 0 { 7 } else { 5 };
        assert!(10 * found > least * tried, "{found} of {tried}");
    }
}

/// Microseconds for one step with so many of them. For the queue, when nobody
/// else is at work.
#[test]
#[ignore]
fn what_they_cost() {
    for count in [1, 2, 3, 5, 7] {
        let mut it = Yard::new(count, 1.5);
        let mut longest = 0f64;
        let begun = std::time::Instant::now();
        for _ in 0..600 {
            let now = std::time::Instant::now();
            it.step(Vec2::ZERO);
            longest = longest.max(now.elapsed().as_secs_f64());
        }
        let mean = begun.elapsed().as_secs_f64() / 600.;
        println!(
            "{count}: {:.0} µs a step, {:.0} at the most",
            1e6 * mean,
            1e6 * longest
        );
    }
}

/// They are at him while he draws. The blade must not stay caught between his
/// free arm and his side, whichever way he turns and whoever hits him.
#[test]
fn a_sword_drawn_among_them_comes_up_into_his_guard() {
    let makes = Make::one_handed();
    for (count, turns, wait) in [(1, 1, 2.5), (2, 1, 2.3), (3, 1, 2.5), (4, 2, 2.7)] {
        let mut it = Yard::new(count, 2.4);
        it.duel.gird(Some(&makes[0]), false);
        it.duel.arm(count, Some(&makes[1]));
        while it.time() < wait {
            it.look = it.at(count).normalize();
            it.step(Vec2::ZERO);
        }
        it.duel.gird(Some(&makes[0]), true);
        let (mut free, mut up) = (None, None);
        while up.is_none() && it.time() < wait + 4.5 && !it.duel.down() {
            it.look = it.at(turns).normalize();
            it.step(Vec2::ZERO);
            let him = &it.duel.fighters[0];
            let blade = him.sword.blade();
            if him.sword.held() {
                let since = it.time() - *free.get_or_insert(it.time());
                up = ((blade.tip - blade.base).z > 0.35).then_some(since);
            }
        }
        println!("{count} round him, he turns to {turns}: up after {up:.2?} s");
        assert!(it.duel.down() || up.is_some_and(|up| up < 1.5));
    }
}
