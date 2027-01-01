//! Somebody speaks. What his mouth does and when he stresses a word is read
//! from the letters of his line, or heard from the line itself if there is a
//! recording of it (sound/voice.rs).
use super::{
    Frame, Rigid, Walk, carry::seen, digits, gaze, life::Nature, mouth::Bite, ramp, skeleton::*,
};
use glam::{Mat3, Mat4, Quat, Vec3};

/// Seconds of a vowel, of any other letter, of the gap between two words, and
/// of the breath at a comma and at the end of a sentence. Together that makes
/// four to five syllables in a second, as in calm speech.
const VOWEL: f32 = 0.125;
const LETTER: f32 = 0.058;
const GAP: f32 = 0.035;
const COMMA: f32 = 0.24;
const STOP: f32 = 0.46;
/// Seconds from one look at a recorded line to the next.
const LOOKS: f32 = 0.03;
/// Radians that the jaw is open for the widest vowel.
const WIDE: f32 = 0.082;
/// A stressed word moves the head by this much, in radians, and the forearm.
const NOD: f32 = 0.05;
const BEAT: f32 = 0.16;
/// Seconds in which such a movement comes and goes.
const COMES: f32 = 0.16;
const GOES: f32 = 0.42;
/// How far his head turns to whom he speaks beyond what it does already.
const TURNS: f32 = 0.62;
/// Radians that his neck bears to either side, and up or down.
const NECK_SIDE: f32 = 0.95;
const NECK_UP: f32 = 0.55;

#[derive(Clone, Copy, Debug)]
struct Sound {
    /// The middle of it, in seconds.
    at: f32,
    open: f32,
    lips: f32,
}

/// A line as he says it.
#[derive(Clone, Debug, Default)]
pub(crate) struct Line {
    sounds: Vec<Sound>,
    /// When a word begins that he stresses.
    beats: Vec<f32>,
    pub seconds: f32,
}

fn vowel(c: char) -> Option<f32> {
    Some(match c {
        'a' => 1.,
        'o' => 0.74,
        'e' => 0.60,
        'i' | 'y' => 0.42,
        'u' => 0.36,
        _ => return None,
    })
}

impl Line {
    pub fn of(text: &str) -> Self {
        let mut it = Self::default();
        let mut now = 0.;
        let mut last_vowel = false;
        for word in text.split_whitespace() {
            // Long words carry the sentence, and so does one after a breath.
            let long = word.chars().filter(|c| c.is_alphabetic()).count() >= 5;
            let fresh = it.beats.is_empty() || it.beats.last().is_some_and(|at| now - at > 1.1);
            if long && fresh {
                it.beats.push(now);
            }
            for c in word.chars().flat_map(char::to_lowercase) {
                let (long, open, lips) = match c {
                    ',' | ';' | ':' => (COMMA, 0., 0.),
                    '.' | '?' | '!' => (STOP, 0., 0.),
                    // Two vowels together are one sound.
                    _ if vowel(c).is_some() && last_vowel => (0.4 * VOWEL, vowel(c).unwrap(), 1.),
                    _ if vowel(c).is_some() => (VOWEL, vowel(c).unwrap(), 1.),
                    'm' | 'b' | 'p' => (LETTER, 0.05, 0.),
                    'f' | 'v' => (LETTER, 0.10, 0.35),
                    'w' => (LETTER, 0.14, 0.5),
                    c if c.is_alphabetic() => (LETTER, 0.22, 0.75),
                    _ => continue,
                };
                last_vowel = vowel(c).is_some();
                it.sounds.push(Sound {
                    at: now + 0.5 * long,
                    open,
                    lips,
                });
                now += long;
            }
            last_vowel = false;
            now += GAP;
        }
        it.seconds = now;
        it
    }

    /// A line that can be heard: how long it is, how far his mouth is open at a
    /// moment of it, and when he stresses a word.
    pub fn heard(seconds: f32, open: impl Fn(f32) -> f32, beats: &[f32]) -> Self {
        let count = (seconds / LOOKS) as usize + 1;
        let sounds = (0..count).map(|i| {
            let at = i as f32 * LOOKS;
            let open = open(at).clamp(0., 1.);
            Sound {
                at,
                open,
                // Lips part with the first breath of it and meet between words.
                lips: ramp(0.02, 0.35, open),
            }
        });
        Self {
            sounds: sounds.collect(),
            beats: beats.to_vec(),
            seconds,
        }
    }

    /// What his mouth does so many seconds after he has begun.
    pub fn mouth(&self, t: f32) -> Bite {
        let k = self.sounds.partition_point(|it| it.at < t);
        let rest = |at| Sound {
            at,
            open: 0.,
            lips: 0.,
        };
        let a = match k.checked_sub(1) {
            Some(k) => self.sounds[k],
            None => rest(-0.12),
        };
        let b = (self.sounds.get(k).copied()).unwrap_or(rest(self.seconds + 0.12));
        let share = ramp(a.at, b.at.max(a.at + 1e-3), t);
        let open = a.open + (b.open - a.open) * share;
        Bite {
            jaw: WIDE * open,
            aside: 0.,
            lips: 0.85 * (a.lips + (b.lips - a.lips) * share),
        }
    }

    /// How strongly he stresses what he says now, from nothing to one.
    pub fn beat(&self, t: f32) -> f32 {
        let k = self.beats.partition_point(|at| *at <= t);
        let Some(at) = k.checked_sub(1).map(|k| self.beats[k]) else {
            return 0.;
        };
        ramp(0., COMES, t - at) * (1. - ramp(COMES, COMES + GOES, t - at))
    }
}

/// What an empty hand does while he speaks.
#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Deserialize)]
#[serde(rename_all = "kebab-case")]
pub(crate) enum Gesture {
    /// It lies open before him, the palm half up.
    Open,
    /// It lifts a little, the palm down: wait, or not so loud.
    Calm,
    /// It goes to his own chest.
    Chest,
    /// He holds something upright before him in his fist, for the other one to
    /// see.
    Holds,
}

impl Gesture {
    /// The right arm by its joints, as the sword arm is given, and how far
    /// the fingers bend as a share of a hand at rest, the little one first.
    /// The wrist stays nearly straight in all of them.
    fn pose(self) -> ([f32; 7], [f32; 5]) {
        match self {
            Self::Open => (
                [0.16, 0.24, -0.02, 1.18, 0.42, -0.12, -0.08],
                [0.60, 0.48, 0.42, 0.40, 0.45],
            ),
            Self::Calm => (
                [0.22, 0.26, -0.06, 1.30, -0.55, -0.06, 0.02],
                [0.45, 0.35, 0.30, 0.30, 0.40],
            ),
            Self::Chest => (
                [0.24, 0.20, -0.55, 1.95, -0.10, -0.10, 0.04],
                [0.50, 0.40, 0.36, 0.36, 0.42],
            ),
            // As a torch is held, and a little further out.
            Self::Holds => ([0.42, 0.20, -0.16, 1.22, -0.08, -0.24, -0.14], [1.; 5]),
        }
    }
}

/// What somebody does with head, mouth and hands in one picture.
#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct Speaking {
    pub mouth: Bite,
    /// How strongly he stresses a word now, up to one.
    pub beat: f32,
    /// He nods, shakes his head and leans it, in radians.
    pub nod: f32,
    pub shake: f32,
    pub lean: f32,
    /// Whom or what he looks at, in the world, and how far head and eyes have
    /// gone there.
    pub looks: Option<(Vec3, f32)>,
    /// What each hand does, the right one first, and how far it has gone there.
    pub hands: [Option<(Gesture, f32)>; 2],
}

impl Walk {
    /// Between his eyes, in the world.
    pub(crate) fn gaze_of(&self, frame: &Frame) -> Vec3 {
        frame.joint(HEAD).point(self.bridge())
    }

    /// The side to which his face is turned, in the world.
    pub(crate) fn faces(&self, frame: &Frame) -> Vec3 {
        frame.joint(HEAD).rotation * Vec3::NEG_Y
    }

    /// Head, mouth and hands of somebody who speaks or listens, over whatever
    /// the rest of him does.
    pub(crate) fn speaks(&self, frame: &mut Frame, how: &Speaking, time: f64) {
        for (i, hand) in how.hands.into_iter().enumerate() {
            if let Some((gesture, share)) = hand {
                self.gestures(frame, i, gesture, share, how.beat);
            }
        }
        let home = frame.facing.unwrap_or(Quat::IDENTITY).conjugate();
        let root = frame.root;
        let j = &mut frame.joints;
        let pivot = j[NECK].point(Vec3::Z * (1.524 + self.stature));
        // His head goes on from where it is to the one he has before him, as
        // far as his neck bears it. The nod comes on top of that.
        let mut turn = Quat::from_rotation_z(how.shake)
            * Quat::from_rotation_y(how.lean)
            * Quat::from_rotation_x(how.nod + NOD * how.beat);
        let mut focus = None;
        if let Some((whom, share)) = how.looks {
            let to = home * (whom - root);
            let from = j[HEAD].point(self.bridge());
            let way = to - from;
            let now = j[HEAD].rotation * Vec3::NEG_Y;
            let yaw = |v: Vec3| v.x.atan2(-v.y);
            let pitch = |v: Vec3| (-v.z).atan2(v.truncate().length());
            let trunk = yaw(j[CHEST].rotation * Vec3::NEG_Y);
            let wrap = |a: f32| {
                (a + std::f32::consts::PI).rem_euclid(std::f32::consts::TAU) - std::f32::consts::PI
            };
            let side = trunk + wrap(yaw(way) - trunk).clamp(-NECK_SIDE, NECK_SIDE);
            let up = (0.85 * pitch(way) + 0.02).clamp(-NECK_UP, NECK_UP);
            let share = share * TURNS.max(share);
            let by = [wrap(side - yaw(now)), up - pitch(now)].map(|a| a * share);
            let across = Quat::from_rotation_z(yaw(now)) * Vec3::X;
            turn = Quat::from_rotation_z(by[0]) * Quat::from_axis_angle(across, by[1]) * turn;
            focus = Some(to);
        }
        let by = Rigid::about(pivot, turn);
        // The neck goes half of the way with it.
        let neck = Rigid::about(
            j[CHEST].point(Vec3::new(0., 0.01, 1.44 + self.stature)),
            Quat::IDENTITY.slerp(turn, 0.35),
        );
        let moved = neck.point(pivot) - pivot;
        j[NECK] = neck.then(j[NECK]);
        for k in FACE {
            j[k] = Rigid::moved(moved).then(by.then(j[k]));
        }
        if let Some(focus) = focus {
            let shut = gaze::blinks(Nature::of(self), time, 0.25);
            gaze::fix(self, j, focus, shut);
        }
        // Whoever has no line between his lips keeps them closed all the same.
        self.bite(j, how.mouth);
    }

    /// One of his hands leaves whatever pose it has and goes along with what
    /// he says.
    fn gestures(&self, frame: &mut Frame, i: usize, gesture: Gesture, share: f32, beat: f32) {
        if share <= 0. {
            return;
        }
        let before = frame.joints;
        let j = &mut frame.joints;
        let k = limb(i);
        let chain = self.chain(seen(i, j[k + CLAVICLE]), [0.; 2]);
        let (mut angles, fingers) = gesture.pose();
        angles[3] += BEAT * beat;
        angles[0] += 0.4 * BEAT * beat;
        let reach = chain.pose(angles);
        for (n, bone) in (k + ARM..).zip([reach.upper, reach.fore, reach.hand]) {
            j[n] = seen(i, bone);
        }
        if gesture == Gesture::Holds {
            let round = digits::round(reach.hand, self.stature);
            for (n, bone) in (finger(i, 0)..).zip(round) {
                j[n] = seen(i, bone);
            }
        } else {
            digits::close(j, i, self.stature, fingers);
        }
        let bind = self.arm_bind(i);
        for n in (k + ARM..=k + HAND).chain(finger(i, 0)..finger(i, 0) + 15) {
            j[n] = j[n].then(bind);
        }
        frame.leave(&before, ramp(0., 1., share));
    }

    /// Where something thin is that he holds in his right fist. It stands along
    /// Z, and X points before him.
    pub(crate) fn in_his_fist(&self, frame: &Frame) -> Mat4 {
        let shaft = self.arm_bind(0).undo().then(digits::shaft(self.stature));
        let held = frame.joints[limb(0) + HAND].then(shaft);
        let up = (held.rotation * Vec3::Z).normalize();
        let on = Vec3::NEG_Y.reject_from_normalized(up).normalize_or(Vec3::X);
        let turn = Mat3::from_cols(on, up.cross(on), up);
        frame.placement(false) * Mat4::from_mat3_translation(turn, held.offset)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::tests::level;

    const LINE: &str = "He was hot, and he could not get up. Is there a cart?";

    #[test]
    fn a_line_takes_as_long_as_somebody_needs_to_say_it() {
        let line = Line::of(LINE);
        // Twelve words at about 170 a minute, and two breaths.
        assert!((3.6..5.6).contains(&line.seconds), "{} s", line.seconds);
        assert!(line.sounds.is_sorted_by(|a, b| a.at < b.at));
        assert!(Line::of("").seconds == 0. && Line::of("").mouth(1.) == Bite::default());
    }

    #[test]
    fn the_mouth_opens_with_the_words_and_closes_after_them() {
        for hz in [30., 60., 144.] {
            let line = Line::of(LINE);
            let (mut most, mut last, mut opened) = (0f32, Bite::default(), 0);
            for i in 0..((line.seconds + 0.5) * hz) as usize {
                let now = line.mouth(i as f32 / hz);
                assert!((now.jaw - last.jaw).abs() * hz < 4.5, "his jaw leaps");
                opened += usize::from(last.jaw < 0.022 && now.jaw >= 0.022);
                most = most.max(now.jaw);
                last = now;
            }
            assert!(
                (0.05..=WIDE).contains(&most) && opened >= 8,
                "{opened} times"
            );
            assert_eq!(last, Bite::default());
        }
        // Lips meet for a B.
        let line = Line::of("aba");
        let b = line.sounds[1].at;
        assert!(line.mouth(b).lips < 0.05 && line.mouth(line.sounds[0].at).lips > 0.8);
    }

    #[test]
    fn the_mouth_goes_with_a_line_that_is_heard() {
        // Three syllables, and silence before the last one.
        let open = |t: f32| match t {
            t if t < 0.8 => (std::f32::consts::PI * t / 0.4).sin().abs(),
            t if t > 1.2 => (std::f32::consts::PI * (t - 1.2) / 0.4).sin().max(0.),
            _ => 0.,
        };
        let line = Line::heard(1.6, open, &[0.1]);
        assert_eq!(line.seconds, 1.6);
        assert!(line.mouth(0.2).jaw > 0.9 * WIDE && line.mouth(1.4).jaw > 0.9 * WIDE);
        let quiet = line.mouth(1.);
        assert!(quiet.jaw < 0.05 * WIDE && quiet.lips < 0.05);
        assert!(line.beat(0.3) > 0.5 && line.beat(1.2) == 0.);
        assert_eq!(line.mouth(1.8), Bite::default());
    }

    #[test]
    fn he_looks_at_the_other_one_and_his_neck_bears_it() {
        let walk = level(0.02);
        let start = walk.sample(0.);
        let eyes = walk.gaze_of(&start);
        for side in [-0.9f32, 0., 0.7] {
            let way = Vec3::new(1.4 * side.sin(), -1.4 * side.cos(), 0.1);
            let mut frame = start.clone();
            let how = Speaking {
                looks: Some((eyes + way, 1.)),
                ..Speaking::default()
            };
            walk.speaks(&mut frame, &how, 0.);
            let off = walk.faces(&frame).angle_between(way);
            assert!(off < 0.45, "{side}: {off}");
            if side == 0. {
                // Straight ahead is straight ahead.
                assert!(off < 0.06, "he looks past the other one by {off}");
            }
            let moved = walk.gaze_of(&frame).distance(eyes);
            assert!(moved < 0.13, "his head leaves his neck by {moved}");
            // Whatever is below his collar stays as it was.
            assert_eq!(frame.joints[CHEST], start.joints[CHEST]);
        }
    }

    #[test]
    fn a_hand_speaks_with_a_straight_wrist_and_comes_without_a_leap() {
        use crate::people::joint;
        for h in [-0.09, 0., 0.105] {
            let walk = level(h);
            for gesture in [Gesture::Open, Gesture::Calm, Gesture::Chest, Gesture::Holds] {
                for i in [0, 1] {
                    let start = walk.sample(0.);
                    let mut last = start.clone();
                    for k in 0..=60 {
                        let mut frame = start.clone();
                        walk.gestures(&mut frame, i, gesture, k as f32 / 60., 0.5);
                        for (a, b) in last.joints.iter().zip(&frame.joints) {
                            let turn = a.rotation.angle_between(b.rotation);
                            assert!(turn < 0.12, "{gesture:?} leaps by {turn}");
                        }
                        last = frame;
                    }
                    let j = &last.joints[limb(i)..];
                    let bind = walk.arm_bind(i).undo();
                    let [fore, hand] = [joint::FOREARM, joint::HAND].map(|n| j[n].then(bind));
                    let wrist = fore.rotation.angle_between(hand.rotation);
                    assert!(wrist < 0.6, "{gesture:?}: a bent wrist, {wrist}");
                    if gesture == Gesture::Holds && i == 0 {
                        let up = walk.in_his_fist(&last).z_axis.z;
                        assert!(up > 0.94, "it leans over, {up}");
                    }
                }
            }
        }
    }
}
