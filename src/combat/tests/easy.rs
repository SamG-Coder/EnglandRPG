//! What a fight is like for somebody who has never held a sword: he looks more
//! or less at the other man and clicks.
use super::*;
use crate::people::joint;

struct Novice {
    /// How far beside the other man he looks at most, in radians.
    beside: f32,
    /// Counts that he pulls the mouse while the button is down, and for how
    /// many steps it is down.
    pull: Vec2,
    hold: usize,
    /// Steps from one click to the next.
    every: usize,
    /// He walks at him.
    walks: bool,
}

#[derive(Default, Debug)]
struct Score {
    clicks: u32,
    swings: u32,
    hits: u32,
    parried: u32,
    /// How many of these he met with a guard that he held up on purpose, and
    /// how many with a stroke of his own.
    meant: [u32; 2],
    /// Seconds from the click to the first blood of each stroke.
    late: Vec<f32>,
    /// Seconds until the other man lay there or gave up.
    won: Vec<f32>,
    fell: Vec<f32>,
    hurt: u32,
    /// How far apart they stood at each hit, and what it took from him.
    apart: Vec<f32>,
    took: Vec<f32>,
    left: Vec<f32>,
    /// How many swords each of them has lost out of a hand that was sound.
    lost: [u32; 2],
    /// Steps in all, and those in which their trunks were nearer to each
    /// other than 0.95 and 0.75 metres.
    steps: [u32; 3],
}

const FIGHTS: usize = 6;

fn fights(novice: &Novice, skill: f32, seconds: f32, make: &'static sword::Make) -> Score {
    let (mut duel, floor) = mannequins();
    duel.fighters[0].sword.make = make;
    duel.skill(skill);
    let mut score = Score::default();
    for seed in 0..FIGHTS {
        let mut eye = Vec3::Z * EYE;
        // As in the village, where a man may give up.
        duel.agree(Some(Truce {
            eye: Vec3::new(0., -2., EYE),
            look: Vec2::Y,
            armed: [true; 2],
            free: true,
        }));
        duel.reset(eye, Vec3::NEG_Y, &floor).unwrap();
        duel.begin(true);
        duel.rival.rouse(true);
        let mut gait = Locomotion::new(Vec3::ZERO, 0.);
        let (mut clicked, mut wounds, mut swings) = (0, 0, 0);
        let mut strong = 1.;
        let mut parries = 0;
        let mut over = false;
        let mut held = [true; 2];
        let first = 40 + 13 * seed;
        for i in 0..(seconds / STEP) as usize {
            let dt = if i == 0 { 0. } else { STEP };
            let t = i as f32 * STEP;
            let to = (duel.rival.eye - eye).truncate().normalize_or(Vec2::NEG_Y);
            let off = novice.beside * (1.1 * t + seed as f32).sin();
            let look = Vec2::from_angle(off).rotate(to).extend(-0.2).normalize();
            duel.look(look);
            let since = (i >= first).then(|| (i - first) % novice.every);
            if since == Some(0) {
                duel.press(true);
                clicked = i;
                score.clicks += 1;
            }
            if since.is_some_and(|since| since < 8) {
                duel.drag(novice.pull / 8.);
            }
            if since == Some(novice.hold) {
                duel.press(false);
            }
            let v = if novice.walks { 1.4 * to } else { Vec2::ZERO };
            eye = duel.constrain(&floor, eye, eye + (v * dt).extend(0.), dt);
            gait.face(duel.front(eye, look).truncate());
            gait.lunge(duel.lunges());
            let walk = duel.fighters[0].walk.clone();
            let feet = eye - Vec3::Z * EYE;
            let frame = gait.step(&walk, feet, dt, |_| 0.).frame;
            duel.step(&floor, frame, eye, dt);
            let [man, other] = &duel.fighters;
            let trunk = |man: &Fighter| {
                let frame = man.last.as_ref().unwrap();
                frame.joint(joint::CHEST).point(Vec3::Z * 1.3).truncate()
            };
            if other.parries > parries {
                parries = other.parries;
                score.meant[0] += u32::from(other.stroke.covers());
                score.meant[1] += u32::from(other.stroke.attacking());
            }
            let near = trunk(man).distance(trunk(other));
            for (count, most) in score.steps.iter_mut().zip([f32::MAX, 0.95, 0.75]) {
                *count += u32::from(near < most);
            }
            if other.response.wounds > wounds && man.swings > swings {
                (wounds, swings) = (other.response.wounds, man.swings);
                score.hits += 1;
                score.late.push((i - clicked) as f32 * STEP);
                score.apart.push((duel.rival.eye - eye).truncate().length());
            }
            for (k, man) in duel.fighters.iter().enumerate() {
                let slips = !man.sword.held() && man.plea.is_none() && !man.response.down();
                if slips && held[k] && man.response.grip() > 0.5 {
                    score.lost[k] += 1;
                }
                held[k] = man.sword.held();
            }
            let now = other.response.capacity();
            if now < strong - 0.002 {
                score.took.push(strong - now);
            }
            strong = now;
            if man.response.down() {
                score.fell.push(t);
                over = true;
                break;
            }
            if other.response.down() || other.plea.is_some() {
                score.won.push(t);
                over = true;
                break;
            }
        }
        let [man, other] = &duel.fighters;
        if !over {
            let far = (duel.rival.eye - eye).truncate().length();
            let arms = [man, other].map(|man| (man.sword.held(), man.response.capacity()));
            let on = (duel.alert.on, duel.rival.ready);
            println!(
                "goes on: {seed} {arms:.2?} on guard {on:?} {far:.2} m, {} swings",
                man.swings
            );
        }
        score.swings += man.swings;
        score.parried += other.parries;
        score.hurt += man.response.wounds;
        score.left.push(other.response.capacity());
    }
    score
}

/// All of these at once, a few side by side.
fn compare(
    novices: &[(String, Novice, f32)],
    seconds: f32,
    make: &'static sword::Make,
) -> Vec<Score> {
    let mut scores = vec![];
    for some in novices.chunks(8) {
        std::thread::scope(|s| {
            let runs = some
                .iter()
                .map(|(_, novice, skill)| s.spawn(|| fights(novice, *skill, seconds, make)));
            let runs: Vec<_> = runs.collect();
            scores.extend(runs.into_iter().map(|run| run.join().unwrap()));
        });
    }
    scores
}

#[test]
#[ignore = "how often somebody hits who only clicks, for changes to the fight"]
fn easy_score() {
    let ways = [
        ("plain clicks", Vec2::ZERO, 10, 100, false),
        ("clicks, walks", Vec2::ZERO, 10, 100, true),
        ("fast clicks", Vec2::ZERO, 8, 45, false),
        ("pulls right", Vec2::new(150., 0.), 20, 100, false),
        ("pulls up", Vec2::new(0., 150.), 20, 100, false),
        ("holds", Vec2::ZERO, 90, 170, false),
    ];
    let mut novices = vec![];
    let skills = env::var("SKILL").unwrap_or("0.22".into());
    for skill in skills.split(',').map(|skill| skill.parse().unwrap()) {
        for beside in [0., 0.35] {
            for (name, pull, hold, every, walks) in ways {
                let novice = Novice {
                    beside,
                    pull,
                    hold,
                    every,
                    walks,
                };
                novices.push((
                    format!("skill {skill} beside {beside:.2} {name:13}"),
                    novice,
                    skill,
                ));
            }
        }
    }
    let scores = compare(&novices, 14., Default::default());
    for ((name, ..), s) in novices.iter().zip(&scores) {
        let mean = |v: &[f32]| v.iter().sum::<f32>() / v.len().max(1) as f32;
        println!(
            "{name} clicks {:3} swings {:3} hits {:3} parried {:3} {:?} late {:.2} won {} in {:4.1} s, \
             lost {} in {:4.1} s, hurt {}, at {:.2} m, took {:.2}, left {:.2}, \
             nearer than 0.95 m {:.0} %, 0.75 m {:.0} %",
            s.clicks,
            s.swings,
            s.hits,
            s.parried,
            s.meant,
            mean(&s.late),
            s.won.len(),
            mean(&s.won),
            s.fell.len(),
            mean(&s.fell),
            s.hurt,
            mean(&s.apart),
            s.took.iter().sum::<f32>() / s.hits.max(1) as f32,
            mean(&s.left),
            100. * s.steps[1] as f32 / s.steps[0] as f32,
            100. * s.steps[2] as f32 / s.steps[0] as f32
        );
    }
}

#[test]
#[ignore = "how often a sword is struck out of a sound hand, for changes to the grip"]
fn who_loses_his_sword() {
    for id in ["castile", "long"] {
        let ways = [
            (Vec2::ZERO, 10, 100, true),
            (Vec2::new(150., 0.), 20, 100, true),
            (Vec2::new(-150., 40.), 20, 110, true),
            (Vec2::new(0., 150.), 20, 100, true),
            (Vec2::ZERO, 80, 170, true),
            (Vec2::new(-170., 10.), 75, 230, true),
            (Vec2::new(0., 190.), 75, 230, true),
            (Vec2::new(170., 30.), 75, 230, false),
        ];
        let novices: Vec<_> = [0.22, 0.6]
            .into_iter()
            .flat_map(|skill| ways.map(|way| (skill, way)))
            .map(|(skill, (pull, hold, every, walks))| {
                let novice = Novice {
                    beside: 0.1,
                    pull,
                    hold,
                    every,
                    walks,
                };
                (format!("{skill} {pull} {hold}"), novice, skill)
            })
            .collect();
        let make = sword::Make::of(id).unwrap();
        let scores = compare(&novices, 14., make);
        let mut all = [0; 2];
        for ((name, ..), s) in novices.iter().zip(&scores) {
            println!(
                "{id} {name}: {} swings, lost his own {} times, the other man {}, won {}, fell {}",
                s.swings,
                s.lost[0],
                s.lost[1],
                s.won.len(),
                s.fell.len()
            );
            all = [0, 1].map(|k| all[k] + s.lost[k]);
        }
        println!("{id}: {all:?} lost in {} fights", novices.len() * FIGHTS);
    }
}
