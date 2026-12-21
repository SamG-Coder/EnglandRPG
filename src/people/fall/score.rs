//! Deliberate movement on the ground: sinking to the knees and getting up.
//! Each key is a set of joint angles over a planted point. The pelvis
//! height follows from the lowest part of the posed body, so the same keys
//! suit any ground and both statures. The solver then follows the keys
//! with limited strength and keeps every contact.
use super::super::{Rigid, ramp, skeleton::*};
use super::body::{Body, PARTS, State};
use super::contact::Ground;
use super::tone::{ball, mix};
use glam::{Quat, Vec2, Vec3};

#[derive(Clone, Debug)]
pub(super) struct Key {
    pub time: f32,
    pub pose: State,
    /// Attitude of the pelvis.
    pub turn: Quat,
    /// Bind points that stay put from here to the next key.
    pub plant: Vec<(usize, Vec3)>,
    /// Exact place of the pelvis at this key, if it is known.
    pub at: Option<Vec3>,
}

#[derive(Clone, Debug)]
pub(super) struct Score {
    keys: Vec<Key>,
    /// Key whose planted points are in force, and where they stand.
    stage: usize,
    plant: Vec<Vec2>,
    root: Vec3,
}

/// Short names for the joints of one side, bent from ease.
pub(super) struct Shape(pub State);

impl Shape {
    pub fn spine(mut self, waist: f32, chest: f32, neck: f32, head: f32) -> Self {
        for (i, a) in [(WAIST, waist), (CHEST, chest), (NECK, neck), (HEAD, head)] {
            self.0.turn[i] = ball(i, a, 0., 0.);
        }
        self
    }

    /// Hip forward, out and twist, knee, sole and toes.
    pub fn leg(mut self, n: usize, hip: [f32; 3], knee: f32, foot: f32, toe: f32) -> Self {
        let k = limb(n);
        self.0.turn[k + THIGH] = ball(k + THIGH, hip[0], hip[1], hip[2]);
        self.0.angle[k + SHIN] = [knee, 0.];
        self.0.angle[k + FOOT] = [foot, 0.04];
        self.0.angle[k + TOE] = [toe, 0.];
        self
    }

    /// Shoulder forward, out and twist, elbow, palm turn and wrist.
    pub fn arm(mut self, n: usize, arm: [f32; 3], elbow: f32, palm: f32, wrist: f32) -> Self {
        let k = limb(n);
        self.0.turn[k + ARM] = ball(k + ARM, arm[0], arm[1], arm[2]);
        self.0.angle[k + FOREARM] = [elbow, palm];
        self.0.angle[k + HAND] = [wrist, 0.];
        self
    }
}

/// Heading, then forward lean and roll of the pelvis.
pub(super) fn attitude(yaw: f32, lean: f32, roll: f32) -> Quat {
    Quat::from_rotation_z(yaw) * Quat::from_rotation_x(lean) * Quat::from_rotation_y(roll)
}

impl Score {
    pub fn new(keys: Vec<Key>, from: Vec3) -> Self {
        Self {
            keys,
            stage: usize::MAX,
            plant: Vec::new(),
            root: from,
        }
    }

    pub fn end(&self) -> f32 {
        self.keys.last().map_or(0., |k| k.time)
    }

    /// Start of the way to the last key.
    pub fn last(&self) -> f32 {
        self.keys[self.keys.len() - 2].time
    }

    /// Name the pose, attitude and place in which the movement ends.
    pub fn close(&mut self, end: State) {
        let key = self.keys.last_mut().expect("a score has keys");
        key.at = Some(end.at[0]);
        key.turn = end.turn[0];
        key.pose = end;
    }

    /// Joint and pelvis targets at this time. `place` is the body as it is
    /// now, used when a new point is planted.
    pub fn at(
        &mut self,
        t: f32,
        body: &Body,
        place: &[Rigid; PARTS],
        ground: &impl Ground,
    ) -> State {
        let n = self.keys.len();
        let k = self
            .keys
            .iter()
            .rposition(|k| k.time <= t)
            .unwrap_or(0)
            .min(n - 2);
        let (a, b) = (&self.keys[k], &self.keys[k + 1]);
        if self.stage != k {
            self.stage = k;
            self.plant = a
                .plant
                .iter()
                .map(|(i, p)| place[*i].point(*p).truncate())
                .collect();
        }
        let f = ((t - a.time) / (b.time - a.time)).clamp(0., 1.);
        let mut s = mix(&a.pose, &b.pose, f);
        s.turn[0] = a.turn.slerp(b.turn, f);
        s.at[0] = self.root;
        let made = s.place(body, None);
        if !a.plant.is_empty() {
            let mut gap = Vec2::ZERO;
            for ((i, p), at) in a.plant.iter().zip(&self.plant) {
                gap += *at - made[*i].point(*p).truncate();
            }
            gap /= a.plant.len() as f32;
            s.at[0] += gap.extend(0.);
        }
        // Over to the exact place at the end, still on top of the ground.
        let (planted, end) = (s.at[0], b.at);
        if let Some(end) = end {
            let way = (end - planted).with_z(0.);
            s.at[0] += way * ramp(0., 1., f);
        }
        let shift = s.at[0] - self.root;
        let mut low = f32::INFINITY;
        for b in &body.balls {
            let p = made[b.part].point(b.centre) + shift;
            low = low.min(p.z - b.radius - ground.height(p.truncate()));
        }
        s.at[0].z -= low;
        self.root = planted.with_z(s.at[0].z);
        if let Some(end) = end {
            s.at[0].z += (end.z - s.at[0].z) * ramp(0.92, 1., f);
        }
        s
    }
}
