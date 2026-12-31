//! Looks for movements that arms like his can do without pain: no wrist is bent
//! far, no elbow is straight or shut, no bone and no haft goes through him. It
//! stays as near as it can to the keys that somebody wished for. Whoever wants
//! new keys writes an ignored test that calls `find` and prints what it says.
use super::*;
use crate::people::{joint, tests::level};

/// The shortest and the tallest man of the village, and one between them.
pub(crate) const TALL: [f32; 3] = [-0.0654, -0.0114, 0.0146];

/// How far a wrist is bent, how far the arm is rolled with it, and how far
/// the elbow is bent, in degrees.
pub(crate) fn bends(walk: &Walk, frame: &Frame, i: usize) -> [f32; 3] {
    let j = &frame.joints[joint::limb(i)..];
    let [shoulder, elbow, wrist] = walk.right_arm();
    let s = Vec3::new(if i == 1 { -1. } else { 1. }, 1., 1.);
    let bone = ((wrist - elbow) * s).normalize();
    let rest = j[joint::FOREARM].rotation.conjugate() * j[joint::HAND].rotation;
    let roll = 2. * rest.xyz().dot(bone).atan2(rest.w);
    let bend = rest * Quat::from_axis_angle(bone, -roll);
    let hold = |n: usize, a: Vec3, b: Vec3| j[n].rotation * ((b - a) * s).normalize();
    let along = [
        hold(joint::ARM, shoulder, elbow),
        hold(joint::FOREARM, elbow, wrist),
    ];
    let half = |angle: f32| (angle + 540.).rem_euclid(360.) - 180.;
    [
        2. * bend.w.abs().min(1.).acos().to_degrees(),
        half(roll.to_degrees()) / 0.28,
        along[0].angle_between(along[1]).to_degrees(),
    ]
}

/// How an upper arm is turned, in degrees. The first number is about its own
/// length, from how it is when he bends a hanging arm before him: above zero
/// the forearm goes out to his side, below it before his belly. The second is
/// how far the elbow goes across before him.
pub(crate) fn turns(walk: &Walk, frame: &Frame, i: usize) -> [f32; 2] {
    let chest = frame.joints[joint::CHEST].rotation.conjugate();
    let s = Vec3::new(if i == 1 { -1. } else { 1. }, 1., 1.);
    let [a, b, c] = walk.right_arm().map(|p| p * s);
    let j = &frame.joints[joint::limb(i)..];
    let [shoulder, elbow, wrist] = [
        j[joint::ARM].point(a),
        j[joint::ARM].point(b),
        j[joint::FOREARM].point(c),
    ];
    // Both arms as a right one.
    let see = |v: Vec3| (chest * v * s).normalize();
    let (upper, fore) = (see(elbow - shoulder), see(wrist - elbow));
    let ahead = Quat::from_rotation_arc(Vec3::NEG_Z, upper) * Vec3::NEG_Y;
    let bent = fore.reject_from_normalized(upper);
    let out = ahead.cross(bent).dot(upper).atan2(ahead.dot(bent));
    // In a straight arm nobody sees it.
    let sure = (bent.length() / 0.35).min(1.);
    [sure * out.to_degrees(), upper.x.asin().to_degrees()]
}

/// The man at a moment of the movement: where the thing is then and how far
/// each hand misses its place on it.
pub(crate) type Pose<'a> =
    &'a (dyn Fn(&[Key], [f32; 2], &Walk, &mut Frame, f32) -> (Mat4, [f32; 2]) + Sync);

/// What is being looked for.
pub(crate) struct Wish<'a> {
    pub keys: &'a [Key],
    /// How far each hand is turned round the thing.
    pub round: [f32; 2],
    /// Keys that have to be alike.
    pub alike: &'a [(usize, usize)],
    /// How strictly each key stays as it is wished for. Nothing for those that
    /// are not to be changed at all.
    pub strict: &'a (dyn Fn(usize) -> Option<f32> + Sync),
    /// Upper and lower end of the thing, as it sees itself.
    pub ends: [Vec3; 2],
    /// The hands that are in it, and the pose of a moment.
    pub hands: &'a [usize],
    pub pose: Pose<'a>,
    /// What else is wrong with a moment, for instance a face that does not
    /// come down flat.
    pub also: &'a (dyn Fn(f32, Mat4) -> f32 + Sync),
}

struct Arm {
    harm: f32,
    roll: f32,
    upper: Quat,
}

fn over(x: f32, most: f32, unit: f32) -> f32 {
    ((x - most).max(0.) / unit).powi(2)
}

/// How deep a point is in his head and in his chest, as a sum of squares.
fn inside(walk: &Walk, frame: &Frame, p: Vec3, head: f32) -> f32 {
    let chest = frame.joints[joint::CHEST];
    let middle = frame.joints[joint::HEAD].point(Vec3::new(0., -0.02, 1.62 + walk.stature));
    let own = chest.rotation.conjugate() * (p - chest.offset);
    let side = Vec2::new(own.x / 0.205, (own.y - 0.01) / 0.155).length();
    let trunk = if own.z < 1.42 {
        over(1., side, 0.05)
    } else {
        0.
    };
    trunk + over(head, p.distance(middle), 0.02)
}

fn arm(walk: &Walk, frame: &Frame, i: usize, missed: f32) -> Arm {
    let chest = frame.joints[joint::CHEST];
    let [bend, roll, elbow] = bends(walk, frame, i);
    let mut harm = over(missed, 0.001, 0.01);
    harm += over(bend, 26., 8.) + over(roll.abs(), 65., 10.);
    harm += over(elbow, 122., 10.) + over(14., elbow, 5.);
    let [out, across] = turns(walk, frame, i);
    harm += over(out, 32., 8.) + over(-out, 65., 10.) + over(across, 18., 6.);
    let s = Vec3::new(if i == 1 { -1. } else { 1. }, 1., 1.);
    let [a, b, c] = walk.right_arm().map(|p| p * s);
    let j = &frame.joints[joint::limb(i)..];
    let (shoulder, elbow) = (j[joint::ARM].point(a), j[joint::ARM].point(b));
    let wrist = j[joint::FOREARM].point(c);
    for k in 0..=8 {
        let t = k as f32 / 8.;
        for p in [shoulder.lerp(elbow, 0.4 + 0.6 * t), elbow.lerp(wrist, t)] {
            harm += inside(walk, frame, p, 0.165);
        }
    }
    // The elbow does not go far behind the shoulders.
    let up = chest.rotation.conjugate() * (elbow - shoulder);
    harm += over(up.y, 0.17, 0.03);
    Arm {
        harm,
        roll,
        upper: j[joint::ARM].rotation,
    }
}

/// The easiest way to have the right hand in the place of this key: how it
/// lies there and where the elbow is. The more `strict`, the nearer the hand
/// stays to how the key has it. Prints the key and how the arms are bent.
pub(crate) fn ease(
    name: &str,
    wish: Key,
    strict: f32,
    pose: impl Fn(Key, &Walk, &mut Frame) -> f32,
) {
    let men = TALL.map(|h| (level(h), level(h).sample(0.4)));
    let v = Vec3::from_array;
    let off = |a: [f32; 3], b: [f32; 3], unit: f32| {
        (strict * v(a).angle_between(v(b)).to_degrees() / unit).powi(2)
    };
    let sum = |key: Key| {
        let harm = men.iter().map(|(walk, stands)| {
            let mut frame = stands.clone();
            let missed = pose(key, walk, &mut frame);
            let [bend, roll, elbow] = bends(walk, &frame, 0);
            let arm = &frame.joints[joint::limb(0) + joint::ARM];
            let [shoulder, joint, _] = walk.right_arm();
            let upper = (arm.point(joint) - arm.point(shoulder)).normalize();
            // An arm that hangs is at rest.
            let lifted = upper.angle_between(Vec3::NEG_Z).to_degrees();
            self::arm(walk, &frame, 0, missed).harm
                + (bend / 22.).powi(2)
                + (roll / 60.).powi(2)
                + ((elbow - 75.) / 70.).powi(2)
                + (lifted / 80.).powi(2)
        });
        harm.sum::<f32>() / men.len() as f32
            + off(key.along, wish.along, 22.)
            + off(key.palm, wish.palm, 45.)
    };
    let mut seed = 5u32;
    let mut random = || {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        (seed >> 8) as f32 / (1 << 23) as f32 - 1.
    };
    let mut best = (f32::MAX, wish);
    for step in 0..14_000 {
        let size = if step < 6_000 {
            1.4
        } else {
            1.2 * (1. - (step - 6_000) as f32 / 8_000.).powi(2) + 0.01
        };
        let from = if step < 6_000 { wish } else { best.1 };
        let mut near = |v: [f32; 3]| -> [f32; 3] {
            let v = v.map(|x| x + size * random());
            Vec3::from_array(v).normalize_or(Vec3::Z).into()
        };
        let key = Key {
            along: near(from.along),
            palm: near(from.palm),
            elbow: near(from.elbow),
            ..from
        };
        let now = sum(key);
        if now < best.0 {
            best = (now, key);
        }
    }
    let (worth, key) = best;
    // The palm as it is, square to the thing.
    let palm = key.held().thing.rotation * Vec3::Y;
    print!(
        "{name:>8} {worth:.2}: along {:.3?}, palm {:.3?}",
        key.along,
        palm.to_array()
    );
    println!(", elbow {:.3?}", key.elbow);
    for (walk, stands) in &men {
        let mut frame = stands.clone();
        let missed = pose(key, walk, &mut frame);
        let bends = bends(walk, &frame, 0);
        println!("          {bends:.0?} misses {:.0} mm", 1e3 * missed);
    }
}

const FEW: usize = 6;

impl Wish<'_> {
    /// What is wrong between these two keys.
    fn between(&self, keys: &[Key], round: [f32; 2], k: usize, men: &[(Walk, Frame)]) -> f32 {
        let mut sum = 0.;
        let (from, to) = (keys[k].at, keys[k + 1].at);
        for (walk, stands) in men {
            let mut last: [Option<(f32, Quat)>; 2] = [None; 2];
            for s in 0..=FEW {
                let at = from + (to - from) * s as f32 / FEW as f32;
                let mut frame = stands.clone();
                let (thing, missed) = (self.pose)(keys, round, walk, &mut frame, at);
                sum += (self.also)(at, thing);
                let [a, b] = self.ends.map(|p| thing.transform_point3(p) - frame.root);
                for t in 0..=6 {
                    let p = a.lerp(b, t as f32 / 6.);
                    sum += inside(walk, &frame, p, 0.17) + over(0.01, p.z, 0.01);
                }
                for &i in self.hands {
                    let it = arm(walk, &frame, i, missed[i]);
                    sum += it.harm;
                    if let Some((before, was)) = last[i] {
                        let dt = (to - from) / FEW as f32;
                        sum += ((it.roll - before) / dt / 700.).powi(2);
                        let turn = it.upper.angle_between(was).to_degrees();
                        sum += (turn / dt / 900.).powi(2);
                    }
                    last[i] = Some((it.roll, it.upper));
                }
            }
        }
        sum / men.len() as f32
    }

    /// How far a key is from what was wished for.
    fn away(&self, k: usize, key: &Key) -> f32 {
        let (wish, strict) = (&self.keys[k], (self.strict)(k).unwrap_or(1.));
        let v = Vec3::from_array;
        let along = v(key.along).angle_between(v(wish.along)).to_degrees();
        (v(key.hand).distance(v(wish.hand)) / 0.07).powi(2)
            + (strict * along / 14.).powi(2)
            + ((key.trunk[1] - wish.trunk[1]) / 0.12).powi(2)
            + ((key.trunk[0] - wish.trunk[0]) / 0.15).powi(2)
            + (-key.trunk[1]).max(0.) * 100.
    }

    fn whole(&self, keys: &[Key], round: [f32; 2], men: &[(Walk, Frame)]) -> f32 {
        let parts: f32 = (0..keys.len() - 1)
            .map(|k| self.between(keys, round, k, men))
            .sum();
        let far = (keys.iter().enumerate()).map(|(k, key)| self.away(k, key));
        let hold = round.iter().map(|r| (r / 0.35).powi(4)).sum::<f32>();
        parts + far.sum::<f32>() + 4. * hold
    }

    fn run(&self, mut seed: u32, rounds: usize) -> (f32, Vec<Key>, [f32; 2]) {
        let men = [TALL[0], TALL[2]].map(|h| (level(h), level(h).sample(0.4)));
        let mut random = || {
            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
            (seed >> 8) as f32 / (1 << 23) as f32 - 1.
        };
        let (mut keys, mut round) = (self.keys.to_vec(), self.round);
        let mut best = self.whole(&keys, round, &men);
        for step in 0..rounds {
            let size = 0.5 * (1. - step as f32 / rounds as f32).powi(2) + 0.004;
            let k = ((random() + 1.) * 0.5 * (keys.len() + 1) as f32) as usize;
            let (mut new, mut turned) = (keys.clone(), round);
            if k >= keys.len() {
                turned = round.map(|r| r + 0.3 * size * random());
            } else {
                if (self.strict)(k).is_none() {
                    continue;
                }
                let key = &mut new[k];
                let few = random() > 0.;
                let mut nudge = |x: &mut f32, unit: f32| {
                    if !few || random() > 0.5 {
                        *x += size * unit * random();
                    }
                };
                key.hand.iter_mut().for_each(|x| nudge(x, 0.2));
                key.along.iter_mut().for_each(|x| nudge(x, 0.6));
                key.palm.iter_mut().for_each(|x| nudge(x, 1.));
                key.elbow.iter_mut().for_each(|x| nudge(x, 1.));
                key.trunk.iter_mut().for_each(|x| nudge(x, 0.3));
                let unit = |v: &mut [f32; 3]| *v = Vec3::from_array(*v).normalize().into();
                unit(&mut key.along);
                unit(&mut key.palm);
                unit(&mut key.elbow);
                for &(a, b) in self.alike {
                    let twin = if a == k {
                        b
                    } else if b == k {
                        a
                    } else {
                        continue;
                    };
                    new[twin] = Key {
                        at: new[twin].at,
                        ..new[k]
                    };
                }
            }
            let sum = self.whole(&new, turned, &men);
            if sum < best {
                (keys, round, best) = (new, turned, sum);
            }
        }
        (best, keys, round)
    }

    /// The best of some runs, side by side: how good it is, its keys, and how
    /// the hands are turned.
    pub fn best(&self, rounds: usize) -> (f32, Vec<Key>, [f32; 2]) {
        std::thread::scope(|scope| {
            let runs: Vec<_> = (0..4)
                .map(|t| scope.spawn(move || self.run(11 + 97 * t, rounds)))
                .collect();
            let all = runs.into_iter().map(|run| run.join().unwrap());
            all.min_by(|a, b| a.0.total_cmp(&b.0)).unwrap()
        })
    }

    /// Prints the best of some runs, side by side, and how the arms of three
    /// men are bent in it.
    pub fn find(&self, name: &str, rounds: usize) {
        let runs: Vec<_> = std::thread::scope(|scope| {
            let runs: Vec<_> = (0..4)
                .map(|t| scope.spawn(move || self.run(11 + 97 * t, rounds)))
                .collect();
            runs.into_iter().map(|run| run.join().unwrap()).collect()
        });
        println!(
            "{name}: {:?}",
            runs.iter().map(|it| it.0).collect::<Vec<_>>()
        );
        let (_, keys, round) = runs.iter().min_by(|a, b| a.0.total_cmp(&b.0)).unwrap();
        println!("round {round:.3?}");
        for k in keys {
            let v = |v: [f32; 3]| format!("[{:.3}, {:.3}, {:.3}]", v[0], v[1], v[2]);
            println!(
                "    Key {{ at: {:.2}, hand: {}, along: {}, palm: {}, elbow: {}, trunk: [{:.3}, {:.3}], grip: {:.2} }},",
                k.at,
                v(k.hand),
                v(k.along),
                v(k.palm),
                v(k.elbow),
                k.trunk[0],
                k.trunk[1],
                k.grip,
            );
        }
        for h in TALL {
            let (walk, mut line) = (level(h), String::new());
            let end = keys[keys.len() - 1].at;
            let mut turned = [f32::MIN; 3];
            for k in 0..=(end * 10.) as usize {
                let at = k as f32 / 10.;
                let mut frame = walk.sample(0.4);
                let (_, missed) = (self.pose)(keys, *round, &walk, &mut frame, at);
                for &i in self.hands {
                    let [bend, roll, elbow] = bends(&walk, &frame, i);
                    let missed = 1e3 * missed[i];
                    let [out, across] = turns(&walk, &frame, i);
                    turned = Vec3::from(turned).max(Vec3::new(out, -out, across)).into();
                    line += &format!("  {at:.1}/{i}: {bend:.0} {roll:.0} {elbow:.0} {missed:.0}");
                }
            }
            println!("{h}: turned {turned:.0?} {line}");
        }
    }
}
