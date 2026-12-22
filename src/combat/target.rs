//! What the player means to hit. Locked on, he keeps his front to the other
//! man and the mouse picks a part of him. Otherwise he aims along his own
//! line of sight. This turns his cut and does nothing else. The blade still
//! meets whatever comes in its way.
use super::{Duel, Fighter, Moment};
use crate::people::joint;
use glam::{Quat, Vec2, Vec3};

/// Parts of the other man, by the hand that holds his sword.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub(super) enum Zone {
    Head,
    #[default]
    Breast,
    Belly,
    SwordArm,
    FreeArm,
    SwordLeg,
    FreeLeg,
}

impl Zone {
    pub const ALL: [Self; 7] = [
        Self::Head,
        Self::Breast,
        Self::Belly,
        Self::SwordArm,
        Self::FreeArm,
        Self::SwordLeg,
        Self::FreeLeg,
    ];

    /// Where it lies from the breast of a man who faces the player, in
    /// metres right and up. His own movement does not change the choice.
    fn chart(self) -> Vec2 {
        match self {
            Self::Head => Vec2::new(0., 0.33),
            Self::Breast => Vec2::ZERO,
            Self::Belly => Vec2::new(0., -0.28),
            Self::SwordArm => Vec2::new(-0.33, -0.06),
            Self::FreeArm => Vec2::new(0.33, -0.06),
            Self::SwordLeg => Vec2::new(-0.17, -0.62),
            Self::FreeLeg => Vec2::new(0.17, -0.62),
        }
    }

    /// The middle of this part in the world.
    pub fn place(self, man: &Fighter) -> Option<Vec3> {
        use joint::{FOREARM, HEAD, THIGH, limb};
        let frame = man.last.as_ref()?;
        let h = man.walk.stature;
        let (joint, at) = match self {
            Self::Head => (HEAD, Vec3::new(0., -0.03, 1.585 + h)),
            Self::Breast => (joint::CHEST, Vec3::new(0., -0.06, 1.27 + 0.84 * h)),
            Self::Belly => (joint::WAIST, Vec3::new(0., -0.05, 1.03 + 0.75 * h)),
            // Just below the elbow.
            Self::SwordArm => (
                limb(0) + FOREARM,
                Vec3::new(-0.230, -0.007, 1.01 + 0.60 * h),
            ),
            Self::FreeArm => (limb(1) + FOREARM, Vec3::new(0.230, -0.007, 1.01 + 0.60 * h)),
            // A hand above the knee.
            Self::SwordLeg => (limb(0) + THIGH, Vec3::new(-0.087, -0.02, 0.60 + 0.50 * h)),
            Self::FreeLeg => (limb(1) + THIGH, Vec3::new(0.087, -0.02, 0.60 + 0.50 * h)),
        };
        Some(man.walk.spot(frame, joint, at))
    }
}

/// How far the choice moves for each radian that the view would have turned.
const PICK: f32 = 1.15;
/// He lets go of a man who is further away than this.
const LOSE: f32 = 6.5;
/// Arm and blade, with the shoulder that goes along, in metres.
const REACH: f32 = 1.32;

#[derive(Default)]
pub(super) struct Target {
    pub locked: bool,
    pick: Vec2,
    pub zone: Zone,
    /// Which way he looks, where the player steers him.
    pub look: Option<Vec3>,
    spot: Option<Vec3>,
    near: f32,
}

/// The target as a display shows it.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Mark {
    pub at: Vec3,
    pub locked: bool,
    /// One when his sword can reach it.
    pub near: f32,
    /// The way the drawn blade will go, on his own screen, and how far he
    /// has wound up.
    pub line: Vec2,
    pub wind: f32,
}

impl Mark {
    pub fn between(self, end: Self, t: f32) -> Self {
        Self {
            at: self.at.lerp(end.at, t),
            near: self.near + (end.near - self.near) * t,
            ..end
        }
    }
}

impl Target {
    /// Begin again with the same choice of whether to lock on.
    pub fn reset(&mut self) {
        *self = Self {
            locked: self.locked,
            ..Self::default()
        };
    }

    fn choose(&mut self, by: Vec2) {
        let low = Vec2::new(-0.36, -0.68);
        let high = Vec2::new(0.36, 0.36);
        self.pick = (self.pick + PICK * by).clamp(low, high);
        // A little closer is not enough. Between two parts it would flicker.
        let far = |zone: Zone| zone.chart().distance(self.pick);
        let next = (Zone::ALL.into_iter())
            .min_by(|a, b| far(*a).total_cmp(&far(*b)))
            .unwrap();
        if far(next) + 0.03 < far(self.zone) {
            self.zone = next;
        }
    }
}

impl Duel {
    /// Lock on or let go.
    pub(crate) fn lock(&mut self, on: bool) {
        self.target.locked = on;
    }

    pub(crate) fn locked(&self) -> bool {
        self.target.locked
    }

    /// The man he keeps his front to.
    pub(crate) fn foe(&self) -> Option<Vec3> {
        let [man, other] = &self.fighters;
        let at = self.rival.eye;
        let apart = man.last.as_ref()?.root.truncate().distance(at.truncate());
        (self.target.locked && !man.response.down() && !other.response.down() && apart < LOSE)
            .then_some(at)
    }

    /// The mouse moves over him, in radians of view, right and up.
    pub(crate) fn pick(&mut self, by: Vec2) {
        self.target.choose(by);
    }

    /// Which way he looks. Without a lock he aims along it.
    pub(crate) fn look(&mut self, forward: Vec3) {
        self.target.look = Some(forward);
    }

    /// Where he aims at the start of this step, for the player's own cut.
    pub(super) fn take_aim(&mut self, player: &crate::people::Frame, eye: Vec3, dt: f32) {
        let [man, other] = &self.fighters;
        let goal = if man.response.down() || !man.sword.held() {
            None
        } else if self.foe().is_some() {
            self.target.zone.place(other)
        } else {
            self.target.look.map(|look| {
                // As far away as the other man, if he stands there.
                let flat = look.truncate();
                let far = (self.rival.eye - eye).truncate();
                let along = far.dot(flat) / flat.length_squared().max(1e-4);
                let aside = far.distance(flat * along);
                let there = !other.response.down() && aside < 0.75 && along > 0.4 && along < 3.4;
                eye + look
                    * if there {
                        along
                    } else {
                        1.3 / flat.length().max(0.3)
                    }
            })
        };
        let locked = self.foe().is_some();
        let spot = match (self.target.spot, goal) {
            // The choice glides from one part of him to the next.
            (Some(old), Some(goal)) if locked && old.distance(goal) < 1.2 => {
                Some(old.lerp(goal, -(-dt * 24.).exp_m1()))
            }
            (_, goal) => goal,
        };
        self.target.spot = spot;
        let facing = player.facing.unwrap_or(Quat::IDENTITY);
        let h = man.walk.stature;
        let own = spot.map(|at| facing.conjugate() * (at - player.root) - Vec3::Z * (0.75 * h));
        let near = own.is_some_and(|at| at.distance(super::stroke::SHOULDER) < REACH);
        let goal = f32::from(u8::from(near));
        self.target.near += (goal - self.target.near).clamp(-7. * dt, 7. * dt);
        self.fighters[0].stroke.aim_at(own);
    }

    pub(super) fn mark(&self) -> Option<Mark> {
        let stroke = &self.fighters[0].stroke;
        let (line, wind) = stroke.drawn_for();
        Some(Mark {
            at: self.target.spot?,
            locked: self.foe().is_some(),
            near: self.target.near,
            line,
            wind,
        })
    }
}

impl Moment {
    /// What the player aims at, if anything.
    pub(crate) fn mark(&self) -> Option<Mark> {
        self.mark
    }
}
