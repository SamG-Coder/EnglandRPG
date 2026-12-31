//! Where the lens stands while people speak with each other, by the habits of
//! film. docs/engineering/speech.md has the rules and where they come from.
//!
//! The line between the one who speaks and the one who listens is never
//! crossed. Heights and distances come from the two faces. A face has more
//! room before it than behind it. Two pictures of the same man differ enough
//! that nobody takes the cut for a leap. Every place is tried before it is
//! taken, and one with a wall, a post or somebody else in the way is not.
use super::{Footing, scene::Camera};
use crate::parish::story::Shot;
use glam::{Quat, Vec2, Vec3, Vec4};

/// Somebody in the talk, as the lens sees him.
#[derive(Clone, Copy, Debug)]
pub(super) struct Face {
    /// Between his eyes, and the side to which his face is turned.
    pub eyes: Vec3,
    pub looks: Vec3,
    /// What he has in his hands, or his hands.
    pub hands: Vec3,
    /// He has the light form of somebody in a crowd.
    pub light: bool,
}

/// A picture that is wanted: of whom, with whom, and how.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) struct Want {
    pub shot: Shot,
    /// The numbers of the one whom it shows and of the other one.
    pub of: usize,
    pub with: usize,
}

mod ring;
pub(super) use ring::stands;

/// One place for the lens. It is kept by its measures between the two, so
/// that it goes along with people on a cart or on horses.
#[derive(Clone, Copy, Debug)]
pub(super) struct Take {
    pub want: Want,
    /// The lens is to the left of the way from the one to the other, 1, or to
    /// the right of it, -1.
    side: f32,
    /// Metres before the face, along the line to the other one, to that side,
    /// and up.
    from: Vec3,
    /// Where the face lies in the picture: from the middle to the right and up,
    /// as a share of half its width and height.
    at: Vec2,
    pub fov: f32,
    /// What is sharp: his eyes, or what he holds.
    pub hands: bool,
    /// Metres from the middle of the opening to its edge.
    pub opening: f32,
}

/// The lens as it is in one picture.
#[derive(Clone, Copy, Debug)]
pub(super) struct Seen {
    pub camera: Camera,
    pub focus: f32,
    pub opening: f32,
    /// The way from the lens to the face.
    pub at: Vec3,
}

/// The picture is so many times as wide as it is high.
const WIDE: f32 = 16. / 9.;
/// Nothing solid comes nearer to the lens than this, in metres, and nobody
/// but the one over whose shoulder it looks.
const CLEAR: f32 = 0.13;
const APART: f32 = 0.42;
/// So near to the line of sight somebody else hides a face.
const HIDES: f32 = 0.24;
/// Seconds in which the lens follows a head, so that it does not shake along.
const FOLLOWS: f32 = 0.55;
/// Two pictures of the same one after each other: at least so many radians
/// between them, or one so many times as large as the other.
const TURNS: f32 = 0.52;
const GROWS: f32 = 1.45;
/// Whoever has the light form of a crowd is not seen from nearer, in metres. C
const FEW: f32 = 1.6;
/// The lens never looks up or down at a face more steeply than this, unless
/// there is no other way. In radians.
const STEEP: f32 = 0.42;

/// Several places for each kind of picture, the best one first: before the
/// face, to the side and up in metres, the angle of view, and the opening.
/// Lenses of about 50, 75 and 35 mm on film of 25 mm.
fn places(shot: Shot, apart: f32) -> Vec<(Vec3, f32, f32)> {
    let v = Vec3::new;
    match shot {
        // Behind the other one, who shows from behind at the edge.
        Shot::Over | Shot::Heard => {
            let back = apart + 0.62;
            vec![
                (v(back, 0.40, 0.05), 33., 0.011),
                (v(back + 0.25, 0.46, 0.08), 30., 0.012),
                (v(back - 0.18, 0.44, 0.04), 37., 0.010),
                (v(back + 0.05, 0.56, 0.12), 33., 0.011),
                // Far from each other he would look into the lens.
                (v(apart - 0.10, (0.28 * apart).max(0.52), 0.03), 38., 0.010),
            ]
        }
        // Before the other one, who is not in the picture.
        Shot::Close => {
            let near = apart.clamp(0.95, 1.5);
            vec![
                (v(near, 0.46, 0.00), 24., 0.010),
                (v(near - 0.10, 0.58, 0.02), 26., 0.010),
                (v(0.95, 0.40, 0.00), 28., 0.009),
                (v(0.80, 0.55, 0.03), 32., 0.008),
            ]
        }
        // From the side, half way between them.
        Shot::Both => {
            let far = 1.35 * apart + 1.25;
            vec![
                (v(0.5 * apart, far, -0.06), 40., 0.006),
                (v(0.62 * apart, 0.85 * far, 0.02), 46., 0.005),
                (v(0.72 * apart, 1.15 * far, 0.25), 38., 0.006),
                (v(0.5 * apart, 0.7 * far, 0.10), 56., 0.004),
            ]
        }
        Shot::Wide => {
            let far = 1.5 * apart + 3.4;
            vec![
                (v(0.8 * apart, far, 0.55), 44., 0.003),
                (v(1.4 * apart, 0.9 * far, 0.35), 46., 0.003),
                (v(0.3 * apart, 0.8 * far, 0.8), 50., 0.003),
                (v(apart, 0.6 * far, 0.45), 56., 0.002),
            ]
        }
        Shot::Hands => vec![
            (v(0.75, 0.35, -0.05), 30., 0.009),
            (v(0.60, 0.50, 0.05), 34., 0.008),
        ],
    }
}

/// What a kind of picture falls back to when there is no room for it.
fn instead(shot: Shot) -> &'static [Shot] {
    match shot {
        Shot::Over | Shot::Heard => &[Shot::Close, Shot::Both, Shot::Wide],
        Shot::Close => &[Shot::Over, Shot::Both, Shot::Wide],
        Shot::Both => &[Shot::Wide, Shot::Over, Shot::Close],
        Shot::Wide => &[Shot::Both, Shot::Over, Shot::Close],
        Shot::Hands => &[Shot::Close, Shot::Over, Shot::Both, Shot::Wide],
    }
}

fn flat(v: Vec3) -> Vec2 {
    v.truncate().normalize_or(Vec2::Y)
}

/// A frame round the face of one of them: to the other one, to the side of the
/// lens, and up.
fn axes(all: &[Face], want: Want, side: f32) -> [Vec3; 3] {
    let way = flat(all[want.with].eyes - all[want.of].eyes);
    [way.extend(0.), (way.perp() * side).extend(0.), Vec3::Z]
}

/// Turn the lens so that a point lies there in the picture.
fn aim(eye: Vec3, to: Vec3, at: Vec2, fov: f32) -> Option<Camera> {
    let half = (0.5 * fov.to_radians()).tan();
    let way = (to - eye).normalize_or_zero();
    if way.truncate().length() < 0.2 {
        return None;
    }
    let level = flat(way);
    let up = way.z.asin();
    let yaw = (at.x * half).atan();
    let pitch = up - (at.y * half / WIDE).atan();
    let level = Vec2::from_angle(yaw).rotate(level);
    let forward = level.extend(0.) * pitch.cos() + Vec3::Z * pitch.sin();
    Camera::new(eye, eye + forward, fov).ok()
}

impl Take {
    /// The lens in this picture. `all` are the faces as it follows them.
    pub fn seen(&self, all: &[Face]) -> Option<Seen> {
        let face = all[self.want.of];
        let [way, aside, up] = axes(all, self.want, self.side);
        let both = matches!(self.want.shot, Shot::Both | Shot::Wide);
        let eye = face.eyes + way * self.from.x + aside * self.from.y + up * self.from.z;
        let about = match () {
            () if self.hands => face.hands,
            () if ring::wants(self.want, all) => ring::middle(all, eye),
            // Half way between the two, so that neither is cut off.
            () if both => 0.5 * (face.eyes + all[self.want.with].eyes),
            () => face.eyes,
        };
        // He looks to one side of the lens, and has his room there.
        let right = (about - eye).cross(Vec3::Z).normalize_or(Vec3::X);
        let goes = way.dot(right).signum();
        let at = Vec2::new(-goes * self.at.x, self.at.y);
        Some(Seen {
            camera: aim(eye, about, at, self.fov)?,
            focus: if both { face.eyes } else { about }.distance(eye),
            opening: self.opening,
            at: (face.eyes - eye).normalize_or_zero(),
        })
    }

    /// How large the face is in it, against that in another one.
    fn size(&self) -> f32 {
        let far = self.from.length().max(0.3);
        1. / (far * (0.5 * self.fov.to_radians()).tan())
    }
}

/// What stands round about, for the places of the lens.
pub(super) struct Set<'a> {
    pub floor: &'a Footing,
    /// Head and hips of everybody else who is near.
    pub others: &'a [[Vec3; 2]],
    /// The eyes of all who take part, so that nobody stands in the picture of
    /// another one.
    pub all: &'a [Face],
    /// The lens stays on the same side of everybody as this place, in metres
    /// along the line from the first to the second of them and to its left. So
    /// it goes along and turns with them.
    pub room: Vec2,
}

/// How near a line passes by the body of somebody, in metres.
fn passes(from: Vec3, to: Vec3, [head, hips]: [Vec3; 2]) -> f32 {
    let mut least = f32::INFINITY;
    for k in 0..=6 {
        let at = head.lerp(hips, k as f32 / 6.);
        let way = to - from;
        let along = ((at - from).dot(way) / way.length_squared().max(1e-6)).clamp(0., 1.);
        least = least.min(at.distance(from + way * along));
    }
    least
}

/// Whether every head lies well inside of the picture.
pub(super) fn shows(seen: &Seen, all: &[Face]) -> bool {
    let [eye, forward, right, up] = seen.camera.vectors(1600, 900);
    all.iter().all(|it| {
        let way = it.eyes.extend(1.) - eye;
        let far = way.dot(forward);
        let x = way.dot(right) / right.length_squared();
        let y = way.dot(up) / up.length_squared();
        far > 0.3 && x.abs() < 0.86 * far && y.abs() < 0.86 * far
    })
}

/// Whether nothing solid has come between the lens and these eyes since it went
/// there. It goes along when they step to their places or sit on a cart.
pub(super) fn free(floor: &Footing, seen: &Seen, eyes: Vec3) -> bool {
    let eye = seen.camera.eye;
    let far = eyes.distance(eye);
    floor.camera_distance(eyes, eye, 0.5 * CLEAR) > far - 0.05
        && floor.in_sight(eye, eyes)
        && !floor.shut_in(eye.truncate())
}

impl Set<'_> {
    /// On which side of these two the lens stays.
    fn hand(&self, want: Want) -> f32 {
        let all = self.all;
        let line = flat(all[1].eyes - all[0].eyes);
        let place = all[0].eyes.truncate() + line * self.room.x + line.perp() * self.room.y;
        let of = all[want.of].eyes;
        let way = flat(all[want.with].eyes - of);
        if way.perp_dot(place - of.truncate()) < 0. {
            -1.
        } else {
            1.
        }
    }

    /// Somebody who is neither shown nor spoken to stands before the others.
    fn in_front(&self, want: Want, seen: &Seen) -> bool {
        let [eye, forward, right, _] = seen.camera.vectors(1600, 900);
        let far = |it: &Face| (it.eyes.extend(1.) - eye).dot(forward);
        let least = far(&self.all[want.of]);
        (self.all.iter().enumerate()).any(|(k, it)| {
            let x = (it.eyes.extend(1.) - eye).dot(right) / right.length_squared();
            let near = far(it);
            let edge = near + 0.26 / right.length();
            k != want.of && k != want.with && (0.0..least).contains(&near) && x.abs() < edge
        })
    }

    /// No post, wall or leaf close to the lens takes up a good part of the
    /// picture.
    fn is_open(&self, take: &Take, seen: &Seen) -> bool {
        let far = self.all[take.want.of].eyes.distance(seen.camera.eye);
        // So much of the way to the face, and how much of the picture.
        const NEARLY: f32 = 0.6;
        const MOST: usize = 5;
        let [eye, forward, right, up] = seen.camera.vectors(1600, 900).map(Vec4::truncate);
        let shut = |i: i32, k: i32| {
            let [x, y] = [i as f32 / 3.5, k as f32 / 2.];
            let ahead = forward + x * right + y * up;
            let to = eye + NEARLY * far * ahead;
            let long = to.distance(eye);
            self.floor.view_distance(eye, to) < long - 0.05
                || !self.floor.in_sight(eye, to)
                || !self.floor.past_the_cloths(eye, to)
        };
        let all = (-3..=3).flat_map(|i| (0..=2).map(move |k| (i, k - 1)));
        all.filter(|(i, k)| shut(*i, *k)).count() < MOST
    }

    /// Whether the lens can stand there and sees whom it is to show.
    fn admits(&self, take: &Take, seen: &Seen, strict: bool) -> bool {
        let want = take.want;
        let (eye, face) = (seen.camera.eye, self.all[want.of]);
        let floor = self.floor;
        if eye.z < floor.ground_height(eye.truncate()) + 0.25 || floor.shut_in(eye.truncate()) {
            return false;
        }
        // From the face to the lens nothing is in the way, with some room
        // round the glass, and no leaf hides him.
        let far = face.eyes.distance(eye);
        if floor.camera_distance(face.eyes, eye, CLEAR) < far - 0.02
            || floor.view_distance(face.eyes, eye) < far - 0.05
            || !floor.past_the_cloths(face.eyes, eye)
        {
            return false;
        }
        let across = seen.camera.forward.cross(Vec3::Z).normalize_or(Vec3::X);
        let spots = [
            face.eyes + 0.10 * across,
            face.eyes - 0.10 * across,
            face.eyes - Vec3::Z * 0.16,
        ];
        if !spots.iter().all(|p| floor.in_sight(eye, *p)) {
            return false;
        }
        if want.shot == Shot::Both || want.shot == Shot::Wide {
            let ok = |it: &Face| {
                let hidden = |other: &[Vec3; 2]| passes(eye, it.eyes, *other) < HIDES;
                floor.camera_distance(it.eyes, eye, 0.05) > it.eyes.distance(eye) - 0.05
                    && floor.past_the_cloths(it.eyes, eye)
                    && !self.others.iter().any(hidden)
            };
            if !self.all.iter().all(ok) || !shows(seen, self.all) {
                return false;
            }
        } else if strict && self.in_front(want, seen) {
            return false;
        }
        // Nobody else stands before him or touches the lens.
        if self.others.iter().any(|it| {
            passes(eye, eye + Vec3::Z * 0.01, *it) < APART || passes(eye, face.eyes, *it) < HIDES
        }) {
            return false;
        }
        // Whoever listens may show at the edge, but not hide the face.
        for (k, it) in self.all.iter().enumerate().filter(|(k, _)| *k != want.of) {
            let body = [it.eyes, it.eyes - Vec3::Z * 0.7];
            let near = if k == want.with { 0.20 } else { 0.30 };
            if passes(eye, face.eyes, body) < near || it.eyes.distance(eye) < 0.3 {
                return false;
            }
        }
        // The face is turned to the lens, at least from the side. With more
        // than two he may still look at somebody else and turns his head then.
        let looks = match self.all.len() {
            2 => face.looks,
            _ => ring::looks(self.all, want, want.of).extend(0.),
        };
        let least = if ring::wants(want, self.all) {
            0.8 * ring::SPEAKS
        } else {
            0.15
        };
        let front = looks.dot((eye - face.eyes).normalize_or_zero());
        let steep = (seen.camera.forward.z.asin()).abs();
        !strict || front > least && steep < STEEP
    }

    /// The first place that is as wanted and free, and that differs enough
    /// from the last picture if that one showed the same man.
    pub fn find(&self, want: Want, last: Option<(&Take, &Seen)>) -> Option<(Take, Seen)> {
        let apart = {
            let [a, b] = [want.of, want.with].map(|k| self.all[k].eyes);
            (b - a).truncate().length().clamp(0.7, 3.2)
        };
        // With both of them in the picture the lens stands as high as
        // whoever is smaller. Beside a shoulder it is as high as the listener,
        // or a little lower than the one it looks at.
        let rise = self.all[want.with].eyes.z - self.all[want.of].eyes.z;
        let mut found = None;
        for strict in [true, false] {
            for shot in std::iter::once(&want.shot).chain(instead(want.shot)) {
                let own = Want {
                    shot: *shot,
                    ..want
                };
                if ring::wants(own, self.all) {
                    // One that hides nobody, or another kind of picture.
                    match self.ring(own, last).filter(|_| strict) {
                        Some(it) => return Some(it),
                        None => continue,
                    }
                }
                for (mut from, mut fov, opening) in places(*shot, apart) {
                    if self.all[want.of].light && *shot == Shot::Close {
                        // A face with few corners keeps some distance.
                        from *= (FEW / from.length()).max(1.);
                        fov = fov.max(32.);
                    }
                    if matches!(shot, Shot::Both | Shot::Wide) {
                        // Somebody on a horse and somebody beside it both have
                        // their heads in the picture from further away.
                        let half = from.length() * (0.5 * fov.to_radians()).tan() / WIDE;
                        from *= (rise.abs() / (0.85 * half)).max(1.);
                    }
                    from.z += match shot {
                        Shot::Over | Shot::Heard => (0.75 * rise).clamp(-0.7, 0.9),
                        Shot::Close => (0.45 * rise).clamp(-0.35, 0.45),
                        Shot::Both | Shot::Wide => (0.5 * rise).clamp(-0.5, 0.5),
                        Shot::Hands => 0.,
                    };
                    let at = match shot {
                        Shot::Over | Shot::Heard => Vec2::new(0.24, 0.26),
                        Shot::Close => Vec2::new(0.13, 0.16),
                        Shot::Both | Shot::Wide => Vec2::new(0., 0.24),
                        Shot::Hands => Vec2::new(0.05, 0.),
                    };
                    let take = Take {
                        want: own,
                        side: self.hand(own),
                        from,
                        at,
                        fov,
                        hands: *shot == Shot::Hands,
                        opening,
                    };
                    let Some(seen) = take.seen(self.all) else {
                        continue;
                    };
                    if !self.admits(&take, &seen, strict) {
                        continue;
                    }
                    let leaps = last.is_some_and(|last| leaps(last, (&take, &seen), self.all));
                    if leaps || !self.is_open(&take, &seen) {
                        // Better than nothing, but another one comes first.
                        found = found.or(Some((take, seen)));
                        continue;
                    }
                    return Some((take, seen));
                }
            }
        }
        found
    }
}

/// Both pictures show the same one, and nearly alike. The eye takes such a cut
/// for a fault.
fn leaps(last: (&Take, &Seen), next: (&Take, &Seen), all: &[Face]) -> bool {
    let of = next.0.want.of;
    if last.0.want.of != of {
        return false;
    }
    let way = |seen: &Seen| (seen.camera.eye - all[of].eyes).normalize_or(Vec3::X);
    let turn = way(last.1).angle_between(way(next.1));
    let [a, b] = [last.0.size(), next.0.size()];
    turn < TURNS && a.max(b) / a.min(b) < GROWS
}

/// Where the lens was, as `Set::room` has it.
pub(super) fn room(all: &[Face], eye: Vec3) -> Vec2 {
    let line = flat(all[1].eyes - all[0].eyes);
    let from = (eye - all[0].eyes).truncate();
    Vec2::new(line.dot(from), line.perp_dot(from))
}

/// On which side of the line the lens has the better places, and stays.
pub(super) fn side(floor: &Footing, others: &[[Vec3; 2]], all: &[Face], now: Vec3) -> Vec2 {
    let score = |room: Vec2| {
        let set = Set {
            floor,
            others,
            all,
            room,
        };
        let mut sum = 0.;
        for (of, with) in [(1, 0), (0, 1)] {
            for (shot, worth) in [
                (Shot::Over, 3.),
                (Shot::Close, 2.),
                (Shot::Both, 1.),
                (Shot::Wide, 0.5),
            ] {
                let want = Want { shot, of, with };
                let found = set.find(want, None).filter(|(take, _)| take.want == want);
                sum += found.map_or(0., |_| worth);
            }
        }
        // The side from which he has looked so far is a little better.
        let from = self::room(all, now).normalize_or_zero();
        sum + 0.4 * from.y * room.y.signum()
    };
    let [left, right] = [Vec2::Y, Vec2::NEG_Y];
    if score(left) >= score(right) {
        left
    } else {
        right
    }
}

/// The faces as the lens follows them: the bodies go along at once, the small
/// movements of a head only after a while.
#[derive(Default)]
pub(super) struct Follows(Vec<(Vec3, Face)>);

impl Follows {
    pub fn cut(&mut self) {
        self.0.clear();
    }

    /// `roots` are the places where they stand, sit or ride.
    pub fn step(&mut self, roots: &[Vec3], all: &[Face], dt: f32) -> Vec<Face> {
        if self.0.len() != all.len() {
            self.0 = roots.iter().copied().zip(all.iter().copied()).collect();
        }
        let share = -(-dt / FOLLOWS).exp_m1();
        for ((root, own), (now, face)) in self.0.iter_mut().zip(roots.iter().zip(all)) {
            let moved = *now - *root;
            *root = *now;
            for (own, now) in [(&mut own.eyes, face.eyes), (&mut own.hands, face.hands)] {
                *own += moved;
                *own = own.lerp(now, share);
            }
            own.looks = own.looks.lerp(face.looks, share).normalize_or(face.looks);
        }
        self.0.iter().map(|(_, face)| *face).collect()
    }
}

/// A lens that nobody holds quite still. It never moves as much as a head.
pub(super) fn breathes(seen: Seen, seconds: f32) -> Seen {
    let wave = |period: f32, late: f32| (std::f32::consts::TAU * seconds / period + late).sin();
    let turn = 0.0011 * (wave(7.3, 0.4) + 0.5 * wave(3.1, 2.));
    let lift = 0.0009 * (wave(5.9, 1.3) + 0.5 * wave(2.7, 0.2));
    let forward = seen.camera.forward;
    let across = forward.cross(Vec3::Z).normalize_or(Vec3::X);
    let forward = Quat::from_rotation_z(turn) * Quat::from_axis_angle(across, lift) * forward;
    Seen {
        camera: Camera {
            forward,
            ..seen.camera
        },
        ..seen
    }
}

#[cfg(test)]
mod tests;
