//! What somebody does when something is in his way. Two who meet in a door
//! make room for each other. Whoever finds somebody in it waits, looks for
//! another way and steps aside if there is none. Whoever comes to the gate
//! and finds it shut opens it, goes through and shuts it behind him.
use super::*;

/// Seconds without getting on after which one of two makes room, after which
/// somebody looks for another way, and after which he gives up.
const STANDS: f32 = 1.2;
const LONG: f32 = 4.;
const NEVER: f32 = 12.;
/// Seconds that he waits until somebody has passed whom he has made room for,
/// and until he tries again where there was no way through.
const PASSES: f32 = 3.;
const LATER: f32 = 7.;
/// Metres within which somebody before him is in his way, that he keeps from
/// the way of somebody for whom he makes room, and that he needs to himself
/// where he takes hold of the gate.
const CLOSE: f32 = 1.5;
const OFF: f32 = 1.;
const ALONE: f32 = 0.85;
/// How much longer another way can be, in metres.
const DETOUR: f32 = 60.;
/// A leaf is before him when his way comes so near to it. Round one that is
/// shut beside an open one the way keeps so far from the line of its hinge,
/// which is more than that and the thickness of the leaf.
const MEETS: f32 = 0.3;
const BARS: f32 = 0.56;
/// He sees from so many metres away that the gate is shut, opens one leaf
/// until so much of its turn is left, and goes at this pace with it.
const GATE: f32 = 2.4;
const AJAR: f32 = 0.36;
const PACE: f32 = 0.75;
/// Who has no time to lose does not shut a gate behind him. So fast he goes to
/// it and round a leaf, and with that in his hand.
const HASTE: [f32; 2] = [2., 1.4];
/// The most that a leaf turns in a second, as a share of its whole turn.
const TURNS: f32 = 0.8;
/// Seconds until he has hold of a leaf, or has let go of it. The middle of his
/// palm lies so far above the rail and so far beyond the middle of it.
const TAKES: f32 = 0.8;
const ABOVE: f32 = 0.008;
const BEYOND: f32 = 0.016;
/// The hand goes over the rail and not through the bars. It comes from here
/// beside him, with the fingers down by so many radians, and goes up until it is
/// so far above the rail and so far on his side of it. Then it goes over, and at
/// last down.
const BESIDE: Vec3 = Vec3::new(0.25, -0.10, 0.85);
const DOWN: f32 = 1.45;
const OVER: [f32; 2] = [0.07, 0.27];
/// His fingers lie across the rail and point so far inwards, in radians, and
/// his elbow is beside him and a little behind, and farther behind at first.
const INWARDS: f32 = 0.25;
const ELBOW: Vec3 = Vec3::new(-0.70, 0.12, -1.);
const BEHIND: f32 = 0.5;
/// On a rail of this height, in metres, his hand lies level. On a lower one it
/// tilts forwards and on a higher one backwards, so far for each metre and so
/// far at the most, so that his wrist stays easy. The palm rises with it.
const LEVEL: f32 = 1.13;
const TILT: f32 = 2.2;
const TILTS: [f32; 2] = [-0.25, 0.3];
const RISES: f32 = 0.04;
/// He reaches for it once it is before him: the cosine of how far to the side
/// it can be.
const BEFORE: f32 = 0.93;
/// The farthest that he leans to it, as `Trunk` has it.
const LEANS: f32 = 0.35;

/// He has a leaf of the gate to himself. The side is 1 if he comes out of the
/// yard and -1 if he comes from the lane.
#[derive(Clone, Copy)]
pub(super) struct Swing {
    leaf: usize,
    side: f32,
    step: Step,
}

#[derive(Clone, Copy, PartialEq)]
enum Step {
    /// He goes to its free end, opens it, goes round that end and shuts it.
    Comes,
    Opens,
    Rounds,
    Shuts,
}

impl Villager {
    /// The leaf that he turns now, and the side on which he stands.
    pub(super) fn turns(&self) -> Option<(usize, f32)> {
        match self.goes {
            Goes::Through(Swing { leaf, side, step }) => match step {
                Step::Opens => Some((leaf, side)),
                Step::Shuts => Some((leaf, -side)),
                Step::Comes | Step::Rounds => None,
            },
            _ => None,
        }
    }

    fn hurries(&self) -> bool {
        (self.errand).is_some_and(|errand| errand.pace > crate::ways::HURRIES)
    }
}

/// One half of the gate is shut and the other is not. A way leads through that.
pub(super) fn half_shut(now: &Now) -> Vec<Closed> {
    let Some(gate) = now.gate.as_deref() else {
        return vec![];
    };
    let shut = gate.shut().map(|shut| shut > AJAR + 0.01);
    let one = (shut[0] != shut[1]).then(|| gate.along(usize::from(shut[1])));
    let bars = one.into_iter().flatten();
    bars.map(|at| Closed { at, wide: BARS }).collect()
}

/// Whoever has a leaf in his hand lets go of it. It stays as it is, or turns
/// at once.
pub(super) fn let_go(now: &mut Now, shut: Option<f32>) {
    if let Some(gate) = &mut now.gate
        && let Some(leaf) = gate.held.take()
        && let Some(shut) = shut
    {
        gate.turn(now.floor, leaf, shut);
        if let Some(bout) = &mut now.bout {
            bout.turned(gate.shut());
        }
    }
}

impl Village {
    /// He is on his way, and somebody or the gate may be in it.
    pub(super) fn mind_the_way(&mut self, i: usize, now: &mut Now) -> Result<()> {
        let Some((at, _, Some(course))) = self.stand(i, now).filter(|_| i < self.bodies) else {
            return Ok(());
        };
        let (stuck, left) = (course.stuck(), course.left());
        if self.all[i].way.is_none() && now.gate.is_none() && stuck < STANDS {
            return Ok(());
        }
        let ahead: Vec<Vec2> = (0..=12).map(|k| course.ahead(0.25 * k as f32)).collect();
        // Another way has been found.
        let place = self.by_way_of(i, self.all[i].aim(), at);
        if let Some((_, way)) = self.all[i].way.take_if(|(to, _)| *to == place) {
            if way.length() < left + DETOUR && way.at(0.).distance(at) < START {
                let round = self.all[i].round.context("he has a place")?;
                let pace = self.rounds.rounds[round].pace;
                let side = self.all[i].side;
                self.send(i, Course::new(way, 0., pace), side, now);
            } else {
                self.step_aside(i, &ahead[..9], at, LATER, now);
            }
            return Ok(());
        }
        if self.come_to_the_gate(i, at, &ahead, now)? || stuck < STANDS {
            return Ok(());
        }
        let on = (ahead[4] - at).normalize_or_zero();
        let near = |(_, there): &(Option<usize>, Vec2)| {
            let way = *there - at;
            way.length() < CLOSE && way.dot(on) > 0.2 * way.length()
        };
        let people = self.people(now).into_iter();
        let before = (people.filter(|(who, _)| *who != Some(i)))
            .filter(near)
            .min_by(|a, b| a.1.distance(at).total_cmp(&b.1.distance(at)));
        if self.all[i].wait > 0. {
            // There is no other way.
            let player = matches!(before, Some((None, _)));
            if !player || !self.asks_for_room(i, now) {
                self.step_aside(i, &ahead[..9], at, LATER, now);
            }
            return Ok(());
        }
        let other = before.and_then(|(who, _)| who);
        if let Some(k) = other
            && self.makes_room(i, k, &ahead, now)
        {
            return Ok(());
        }
        if stuck > LONG && self.all[i].asked.is_none() {
            // He looks at whoever it is.
            if before.is_some() {
                self.all[i].eyes.turn_to(other.map_or(0, |k| k + 1));
            }
            let there = before.map_or(at + on * OFF, |(_, there)| there);
            self.ask(i, place, Some(there), now)?;
        }
        Ok(())
    }

    /// One of the two steps aside: whoever only stands there, or else the one
    /// who has less far to go.
    fn makes_room(&mut self, i: usize, k: usize, his: &[Vec2], now: &mut Now) -> bool {
        let man = &self.all[k];
        let sleeps = man.round.is_none()
            || matches!(man.goes, Goes::Nowhere)
                && man.errand.is_none()
                && self.rounds.places[man.place].does == Act::Sleep;
        if sleeps
            || man.called.is_some()
            || matches!(man.goes, Goes::Through(_) | Goes::Aside)
            || self.fights(k, now)
        {
            return false;
        }
        let Some((there, _, course)) = self.stand(k, now) else {
            return false;
        };
        let at = his[0];
        let other: Option<Vec<Vec2>> =
            course.map(|c| (0..=12).map(|n| c.ahead(0.25 * n as f32)).collect());
        let theirs = self.spot_aside(k, his, now);
        let own = other.and_then(|other| self.spot_aside(i, &other, now));
        let far = |spot: &Option<Vec2>, from: Vec2| spot.map_or(f32::MAX, |p| p.distance(from));
        if far(&own, at) < far(&theirs, there) {
            self.give_way(i, own, there, PASSES, now)
        } else {
            self.give_way(k, theirs, at, PASSES, now)
        }
    }

    /// He frees this way and waits there for a while.
    fn step_aside(&mut self, i: usize, way: &[Vec2], from: Vec2, wait: f32, now: &mut Now) {
        let spot = self.spot_aside(i, way, now);
        if !self.give_way(i, spot, from, wait, now) {
            // There is no room for it either. He stays and tries again.
            (self.all[i].goes, self.all[i].wait) = (Goes::Soon, wait);
        }
    }

    fn give_way(
        &mut self,
        i: usize,
        spot: Option<Vec2>,
        to: Vec2,
        wait: f32,
        now: &mut Now,
    ) -> bool {
        let Some((spot, (at, ..))) = spot.zip(self.stand(i, now)) else {
            return false;
        };
        let way = Arc::new(Way::through(vec![at, spot]));
        let side = (to - spot).normalize_or(self.all[i].side);
        self.send(i, Course::new(way, 0., 1.), side, now);
        let man = &mut self.all[i];
        (man.goes, man.wait) = (Goes::Aside, wait + at.distance(spot));
        (man.way, man.asked) = (None, None);
        true
    }

    /// The nearest point where he is not in anybody's way.
    fn spot_aside(&self, i: usize, way: &[Vec2], now: &mut Now) -> Option<Vec2> {
        let (at, ..) = self.stand(i, now)?;
        let others = self.people(now).into_iter();
        let others: Vec<Vec2> = (others.filter(|(who, _)| *who != Some(i)))
            .map(|(_, at)| at)
            .collect();
        // Nobody is in his own way.
        self.others.take_room(now.floor, false);
        let floor = &*now.floor;
        let round = |n: usize| Vec2::from_angle(n as f32 * std::f32::consts::FRAC_PI_8);
        let open = |p: Vec2| {
            floor.clear(p)
                && way.iter().all(|q| q.distance(p) > OFF)
                && others.iter().all(|q| q.distance(p) > APART)
                && (0..16)
                    .filter(|n| floor.clear(p + round(*n) * 0.45))
                    .count()
                    > 11
        };
        let reached = |p: Vec2| {
            let steps = (at.distance(p) / 0.2).ceil().max(1.);
            (1..steps as usize).all(|n| {
                let q = at.lerp(p, n as f32 / steps);
                floor.clear(q)
                    && others.iter().all(|o| {
                        let far = o.distance(q);
                        far > 0.6 || far > o.distance(at)
                    })
            })
        };
        let spot = [0.7, 1., 1.4, 1.9, 2.5, 3.2]
            .into_iter()
            .flat_map(|far| (0..16).map(move |n| at + round(n) * far))
            .find(|p| open(*p) && reached(*p));
        self.others.take_room(now.floor, true);
        spot
    }

    /// Whether the gate is before him and shut, and what he does then.
    fn come_to_the_gate(
        &mut self,
        i: usize,
        at: Vec2,
        ahead: &[Vec2],
        now: &mut Now,
    ) -> Result<bool> {
        let Some(gate) = now.gate.as_deref().filter(|gate| gate.shut() != [0.; 2]) else {
            return Ok(false);
        };
        let leaves = gate.obstacles();
        let shut = gate.shut().map(|shut| shut > AJAR + 0.01);
        let meets = |p: &Vec2| (0..2).any(|n| shut[n] && leaves[n].distance(*p) < MEETS);
        let Some(there) = ahead.iter().position(meets) else {
            return Ok(false);
        };
        if 0.25 * there as f32 > GATE {
            return Ok(false);
        }
        if gate.busy() || gate.held.is_some() {
            // Somebody has it in his hand.
            self.all[i].halts = Some(ahead[there] - at);
            return Ok(true);
        }
        let near = |n: &usize| gate.end(*n, 1.)[0].distance(at);
        let leaf = (0..2)
            .filter(|n| shut[*n])
            .min_by(|a, b| near(a).total_cmp(&near(b)))
            .context("a leaf is shut")?;
        if shut != [true; 2] && self.all[i].wait <= 0. {
            // The other half is open.
            if self.all[i].asked.is_none() {
                self.ask(i, self.all[i].aim(), None, now)?;
            }
            return Ok(true);
        }
        let [end, yard] = gate.end(leaf, 1.);
        let side = if (at - end).dot(yard) > 0. { 1. } else { -1. };
        let stance = gate.stance(leaf, gate.shut()[leaf], side);
        let people = self.people(now).into_iter();
        let other = (people.filter(|(who, _)| *who != Some(i)))
            .find(|(_, there)| there.distance(stance) < ALONE);
        if let Some((who, there)) = other {
            // Somebody stands in his way there. He looks at him and waits.
            self.all[i].eyes.turn_to(who.map_or(0, |k| k + 1));
            if who.is_some() || !self.asks_for_room(i, now) {
                self.step_aside(i, &ahead[..9], there, LATER, now);
            }
            return Ok(true);
        }
        if let Some(gate) = &mut now.gate {
            gate.held = Some(leaf);
        }
        let way = Arc::new(Way::through(vec![at, stance]));
        let pace = if self.all[i].hurries() { HASTE[0] } else { 1.1 };
        self.send(i, Course::new(way, 0., pace), -side * yard, now);
        self.all[i].goes = Goes::Through(Swing {
            leaf,
            side,
            step: Step::Comes,
        });
        Ok(true)
    }

    /// He has a leaf in his hand, or is about to.
    pub(super) fn go_through(&mut self, i: usize, swing: Swing, now: &mut Now) {
        let Swing { leaf, side, step } = swing;
        let Some((at, front, course)) = self.stand(i, now) else {
            return;
        };
        let (walks, stuck) = (course.is_some(), course.map_or(0., Course::stuck));
        let others = self.people(now).into_iter();
        let others: Vec<Vec2> = (others.filter(|(who, _)| *who != Some(i)))
            .map(|(_, at)| at)
            .collect();
        let (dt, wait) = (now.dt, self.all[i].wait);
        let Some(gate) = &mut now.gate else {
            return;
        };
        let shut = gate.shut()[leaf];
        // The leaf comes along with him, unless somebody stands there.
        let holds = match step {
            Step::Opens => Some((side, -1., AJAR)),
            Step::Shuts => Some((-side, 1., 1.)),
            Step::Comes | Step::Rounds => None,
        };
        if let Some((face, ..)) = holds
            && self.all[i].grip < 1.
        {
            // First he takes hold of it.
            let [_, yard] = gate.end(leaf, shut);
            (self.all[i].halts, self.all[i].wait) = (Some(-face * yard), LATER);
            return;
        }
        if let Some((face, way, goal)) = holds {
            let there = if walks {
                gate.turned(leaf, face, at)
            } else {
                goal
            };
            let next = shut + (there - shut).clamp(-TURNS * dt, TURNS * dt);
            if gate.admitted(leaf, (next + 0.08 * way).clamp(0., 1.), &others) {
                gate.turn(now.floor, leaf, next);
                if let Some(bout) = &mut now.bout {
                    bout.turned(gate.shut());
                }
                self.all[i].wait = LATER;
            } else {
                self.all[i].halts = Some(front);
                if wait <= 0. {
                    // He leaves it as it is.
                    let_go(now, None);
                    (self.all[i].goes, self.all[i].halts) = (Goes::Soon, None);
                    return;
                }
            }
            if walks || (next - there).abs() > 1e-3 {
                return;
            }
        } else if walks && stuck < NEVER {
            return;
        }
        // He is there, and goes on with the next step.
        let hurries = self.all[i].hurries();
        let [goes, turns] = if hurries { HASTE } else { [1., PACE] };
        let arc = |face: f32, from: f32, to: f32| {
            let points = (0..=12).map(|n| {
                let shut = from + (to - from) * n as f32 / 12.;
                gate.stance(leaf, shut, face)
            });
            Course::new(Arc::new(Way::through(points.collect())), 0., turns).holding(side > 0.)
        };
        // The way round the end of the leaf. He goes on to where he takes hold
        // of it again, unless he is in a hurry and leaves it open.
        let [end, yard] = gate.end(leaf, shut);
        let out = (end - gate.stance(leaf, shut, side)).reject_from(yard);
        let out = out.normalize_or_zero();
        let beside = |face: f32| end + yard * (0.5 * face) + out * 0.25;
        let last = if hurries {
            beside(-side)
        } else {
            gate.stance(leaf, shut, -side)
        };
        let (starts, next) = match step {
            Step::Comes => (
                gate.stance(leaf, shut, side),
                (shut > AJAR).then(|| (Step::Opens, arc(side, shut, AJAR))),
            ),
            Step::Opens => {
                let mut points = vec![at, beside(side), end + out * 0.62, beside(-side)];
                if !hurries {
                    points.push(last);
                }
                let way = Arc::new(Way::through(points));
                (at, Some((Step::Rounds, Course::new(way, 0., goes))))
            }
            Step::Rounds => (
                last,
                (!hurries).then(|| (Step::Shuts, arc(-side, shut, 1.))),
            ),
            Step::Shuts => (at, None),
        };
        let there = at.distance(starts) < 0.12;
        match next.filter(|_| there) {
            Some((step, course)) => {
                // At the end of it he has the leaf before him.
                let (turned, face) = match step {
                    Step::Opens => (AJAR, side),
                    Step::Shuts => (1., -side),
                    Step::Comes | Step::Rounds => (shut, -side),
                };
                let [_, yard] = gate.end(leaf, turned);
                self.send(i, course, -face * yard, now);
                self.all[i].goes = Goes::Through(Swing { step, ..swing });
                self.all[i].wait = LATER;
            }
            None => {
                // Either it is done, or somebody has come in his way.
                let done = step == Step::Shuts;
                let_go(now, done.then_some(1.));
                let through = done || hurries && there && step == Step::Rounds;
                let wait = if through { 0. } else { LATER };
                (self.all[i].goes, self.all[i].wait) = (Goes::Soon, wait);
            }
        }
    }

    /// The hand at the free end of the leaf that he turns goes to its top rail
    /// and stays there until he has done with it.
    pub(super) fn hold(&mut self, i: usize, now: &Now, frame: &mut Frame) {
        let (Some(gate), man) = (now.gate.as_deref(), &mut self.all[i]) else {
            return;
        };
        let facing = frame.facing.unwrap_or_default();
        let front = facing * Vec3::NEG_Y;
        // He has to have the leaf before him.
        let turns = man.turns().filter(|(leaf, side)| {
            let [_, yard] = gate.end(*leaf, gate.shut()[*leaf]);
            man.grip > 0. || front.truncate().dot(yard) * side < -BEFORE
        });
        let on = if turns.is_some() { now.dt } else { -now.dt };
        man.grip = (man.grip + on / TAKES).clamp(0., 1.);
        if man.grip <= 0. {
            man.rail = None;
            return;
        }
        if let Some((leaf, _)) = turns {
            let [at, free] = gate.rail(leaf);
            let [at, free] = [at - frame.root, free].map(|v| facing.conjugate() * v);
            let side = (man.rail).map_or(usize::from(free.x > 0.), |(side, _)| side);
            man.rail = Some((side, [at, free]));
        }
        // Once he has let go he takes the hand along with him.
        let Some((side, own)) = man.rail else {
            return;
        };
        let tilt = ((LEVEL - own[0].z) * TILT).clamp(TILTS[0], TILTS[1]);
        let [rail, free] = own;
        let ahead = free.cross([Vec3::NEG_Z, Vec3::Z][side]);
        let inwards = glam::Quat::from_rotation_z([INWARDS, -INWARDS][side]);
        let [rises, over, falls] =
            [[0., 0.7], [0.45, 0.9], [0.7, 1.]].map(|[a, b]| part(a, b, man.grip));
        let on = rail + ahead * BEYOND + Vec3::Z * (ABOVE + RISES * tilt.abs());
        let above = rail - ahead * OVER[1] + Vec3::Z * OVER[0];
        let beside = BESIDE * Vec3::new([-1., 1.][side], 1., 1.);
        let way = on - above;
        let mut at = beside.lerp(above, rises) + way * Vec3::new(over, over, falls);
        at.x = beside.x + (on.x - beside.x) * part(0.15, 0.9, man.grip);
        let down = tilt * rises + DOWN * (1. - rises);
        let elbow = ELBOW + Vec3::Y * (BEHIND - ELBOW.y) * (1. - over);
        let mut hands = [None; 2];
        hands[side] = Some(Hand {
            at: frame.root + facing * at,
            along: facing * (inwards * -free),
            palm: facing * (Vec3::NEG_Z * down.cos() - inwards * ahead * down.sin()),
            elbow,
            grip: Grip::Rail(tilt),
            share: part(0., 0.4, man.grip),
        });
        // He leans to it where his arm is too short.
        let trunk = Trunk {
            most: LEANS,
            ..Trunk::default()
        };
        self.walks[i].work(frame, trunk, hands);
    }
}
