//! What the player means to hit. Locked on, he keeps his front to the other
//! man and the mouse picks a part of him. Otherwise he aims along his own
//! line of sight. This turns his cut and does nothing else. The blade still
//! meets whatever comes in its way.
use super::{
    Duel, Fighter, Moment,
    alert::{AWAY, KEEPS, LOSE},
};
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

/// Whoever stands this near the middle of his view, in radians, and not
/// farther away, in metres, is the man he means. He turns his body to him
/// without a lock, and a stroke that points a little beside him still goes at
/// him.
const MEANS: f32 = 0.62;
const NEAR: f32 = 3.5;
/// He aims at most so far from the middle of him, and at this part of his
/// height. Whoever looks him in the face means his neck: a cut at the height of
/// his eyes would pass beside the head as often as not.
const WIDE: f32 = 0.12;
const TALL: [f32; 2] = [0.45, 1.46];
/// With a stroke he comes this near from as far as that, and so fast. The
/// blade needs so much room. He lets go once he stands nearer than `LETS_GO`.
const COMES: [f32; 2] = [1.30, 3.4];
const STEPS: f32 = 3.6;
const LETS_GO: f32 = 1.76;
/// So near he comes on foot, and no nearer.
const MEASURE: f32 = 1.26;
/// How far the choice moves for each radian that the view would have turned,
/// and how far the view goes along with each metre of it, in radians.
const PICK: f32 = 1.15;
const LEANS: f32 = 0.6;
/// The share of the way each second in which his aim goes over to a man who
/// comes into his view, or back to the line of his sight.
const TAKES: f32 = 7.;
/// Arm and blade, with the shoulder that goes along, in metres.
const REACH: f32 = 1.32;

#[derive(Default)]
pub(super) struct Target {
    /// He locks on to whoever he fights.
    pub locked: bool,
    /// The one whom he has. That stays the same until he lets go himself or
    /// has nobody there any more.
    man: Option<usize>,
    /// He has asked for it himself, and keeps his front to a man at peace too.
    asked: bool,
    /// He has a man now. A fight that begins with a stroke turns his view only
    /// after it.
    holds: bool,
    pick: Vec2,
    pub zone: Zone,
    /// Which way he looks, where the player steers him.
    pub look: Option<Vec3>,
    spot: Option<Vec3>,
    /// How far his aim has gone over from the line of his sight to the man.
    taken: Option<f32>,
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

    /// Move the choice over the other man, up to the edge of him.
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
    /// Whether he locks on to a man he fights.
    pub(crate) fn lock(&mut self, on: bool) {
        self.target.locked = on;
        self.target.asked &= on;
        self.target.man = None;
    }

    /// Whether he locks on to whoever he fights.
    pub(crate) fn locks(&self) -> bool {
        self.target.locked
    }

    /// Lock on to the man before him, or let go of the one he has. Nothing else
    /// does that. At peace he also goes on guard.
    pub(crate) fn switch(&mut self) {
        // In the village his sword may be at his side.
        if self.truce.is_some() && !self.armed() && !self.boxes() {
            return;
        }
        if self.foe().is_some() {
            self.lock(false);
        } else if let (Some(look), Some(man)) = (self.target.look, &self.fighters[0].last) {
            let [far, off] = self.bearing(man.root, look);
            if far < LOSE && off < 1.2 && !self.meant().0.response.down() {
                (self.target.locked, self.target.asked) = (true, true);
                self.target.holds = true;
                self.target.man = Some(self.means_whom());
                self.alert.rise();
            }
        }
    }

    /// Whether he has a man to lock on to in this step.
    pub(super) fn holds(&mut self) {
        let man = &self.fighters[0];
        let strikes = man.stroke.in_use() || man.fists.busy();
        self.target.asked &= self.alert.on;
        self.target.holds = self.may_lock() && (self.target.holds || !strikes);
        self.target.man = if self.target.holds {
            Some(self.locked_on().unwrap_or(self.means_whom()))
        } else {
            None
        };
    }

    /// The one whom he is locked on to, as long as that one stands there.
    /// Wherever the mouse goes, and whoever else comes, it is him.
    pub(crate) fn locked_on(&self) -> Option<usize> {
        let from = self.fighters[0].last.as_ref()?.root;
        let there = |man: &usize| {
            let Some((it, at)) = self.stands_there(*man) else {
                return false;
            };
            let up = !it.response.down() && it.plea.is_none();
            up && (at - from).truncate().length() < KEEPS
        };
        (self.target.man.filter(there)).filter(|_| self.target.holds && self.may_lock())
    }

    fn may_lock(&self) -> bool {
        self.alert.on && self.target.locked && (self.target.asked || !self.at_truce())
    }

    /// The man he keeps his front to.
    pub(crate) fn foe(&self) -> Option<Vec3> {
        let (man, (other, at)) = (&self.fighters[0], self.meant());
        let apart = man.last.as_ref()?.root.truncate().distance(at.truncate());
        let up = !man.response.down() && !other.response.down();
        let holds = self.target.holds && self.may_lock();
        let near = apart < LOSE || self.locked_on().is_some();
        (holds && up && near).then_some(at)
    }

    /// The man before him in a fight, whom his view goes along with when he has
    /// not locked on to him.
    pub(crate) fn minds(&self) -> Option<Vec3> {
        let (man, (other, at)) = (&self.fighters[0], self.meant());
        let apart = man.last.as_ref()?.root.truncate().distance(at.truncate());
        let up = !man.response.down() && !other.response.down() && other.plea.is_none();
        (self.alert.on && up && apart < LOSE).then_some(at)
    }

    /// The way to the man he means and how far it is, if there is one.
    fn means(&self, eye: Vec3) -> Option<(Vec2, f32)> {
        let (man, (other, at)) = (&self.fighters[0], self.meant());
        let up = !man.response.down() && !other.response.down() && other.plea.is_none();
        let [far, off] = self.bearing(eye, self.target.look?);
        let way = (at - eye).truncate().normalize_or(Vec2::Y);
        (self.alert.on && up && far < NEAR && off < MEANS).then_some((way, far))
    }

    /// Where he turns his front while the player looks `forward`.
    pub(crate) fn front(&self, eye: Vec3, forward: Vec3) -> Vec3 {
        let way = self.means(eye).map(|(way, _)| way.extend(0.));
        let way = way.or_else(|| self.goes_at());
        way.or_else(|| self.waits_for(eye)).unwrap_or(forward)
    }

    /// The way to a man who lies near him and gets up again, if he looks about
    /// that way.
    fn waits_for(&self, eye: Vec3) -> Option<Vec3> {
        let other = self.meant().0;
        let near = self.alert.on && self.gets_up(other);
        let way = (Zone::Breast.place(other)? - eye).with_z(0.);
        let off = self.target.look?.with_z(0.).angle_between(way);
        (near && way.length() < NEAR && off < AWAY).then_some(way)
    }

    /// How much farther ahead than on guard he sets his right foot now.
    pub(crate) fn lunges(&self) -> f32 {
        self.fighters[0].stroke.lunges()
    }

    /// He goes at the other man with his stroke when he stands a little too far
    /// away for it, unless the player leads him elsewhere. `step` is what he
    /// does otherwise.
    pub(super) fn follow_up(&mut self, eye: Vec3, step: Vec2, dt: f32) -> Vec2 {
        let means = self.means(eye);
        let flees = means.map_or(0., |(way, _)| self.flees(way));
        let man = &mut self.fighters[0];
        let farther = man.farther();
        let comes = |far: f32| far > LETS_GO + farther && far < COMES[1];
        man.stroke.too_far(means.is_some_and(|(_, far)| comes(far)));
        let Some((way, far)) = means.filter(|_| man.stroke.goes_in()) else {
            return step;
        };
        let along = step.dot(way);
        let pace = (7. * (far - COMES[0] - farther)).clamp(0., STEPS) + flees;
        let wish = pace.min(STEPS) * man.response.capacity() * dt;
        if far > COMES[1] || along < -0.2 * dt || along >= wish {
            return step;
        }
        step + way * (wish - along)
    }

    /// How fast the man he means goes back before him.
    fn flees(&self, way: Vec2) -> f32 {
        self.meant().0.support.velocity().dot(way).max(0.)
    }

    /// With a sword in his hand he does not walk into a man who can still
    /// fight. He comes on to where his blade reaches him and stays there,
    /// or no stroke would have room. Only at a run, and without a stroke,
    /// does he throw himself against him.
    pub(super) fn keep_measure(&self, eye: Vec3, step: Vec2, dt: f32) -> Vec2 {
        let (man, (other, at)) = (&self.fighters[0], self.meant());
        let strikes = man.stroke.aiming() || man.stroke.attacking();
        let runs = !strikes && step.length() > 2.6 * dt;
        let over = other.response.down() || other.plea.is_some() || other.captive.is_some();
        if man.bare || !man.sword.held() || runs || over {
            return step;
        }
        let apart = (at - eye).truncate();
        let way = apart.normalize_or_zero();
        let far = apart.length() - MEASURE - man.farther();
        let most = (5. * far.max(0.) + self.flees(way)) * dt;
        step - way * (step.dot(way) - most).max(0.)
    }

    /// The mouse moves over him, in radians of view, right and up. It only
    /// picks a part of him. However far it goes, the view stays with him.
    pub(crate) fn pick(&mut self, by: Vec2) {
        self.target.choose(by);
    }

    /// How far the view is held off him, to the right and up, in radians. It
    /// goes along with the choice, so that it answers the mouse at once.
    pub(crate) fn aside(&self) -> Vec2 {
        LEANS * self.target.pick
    }

    /// Which way he looks. Without a lock he aims along it.
    pub(crate) fn look(&mut self, forward: Vec3) {
        self.target.look = Some(forward);
    }

    /// Where he aims at the start of this step, for the player's own cut.
    pub(super) fn take_aim(&mut self, player: &crate::people::Frame, eye: Vec3, dt: f32) {
        let (man, (other, him)) = (&self.fighters[0], self.meant());
        let mut taken = None;
        let goal = if man.response.down() || !man.sword.held() || !self.alert.on {
            None
        } else if self.foe().is_some() {
            self.target.zone.place(other)
        } else {
            self.target.look.map(|look| {
                // As far away as the other man, if he stands there.
                let flat = look.truncate();
                let far = (him - eye).truncate();
                let along = far.dot(flat) / flat.length_squared().max(1e-4);
                let aside = far.distance(flat * along);
                let there = !other.response.down() && aside < 0.75 && along > 0.4 && along < 3.4;
                let goal = f32::from(u8::from(there || self.means(eye).is_some()));
                let now = self.target.taken.unwrap_or(goal);
                let now = now + (goal - now).clamp(-TAKES * dt, TAKES * dt);
                taken = Some(now);
                let ahead = eye + look * ((1.3 + man.farther()) / flat.length().max(0.3));
                let spot = eye + look * along.max(0.4);
                let beside = (spot - him).truncate().clamp_length_max(WIDE);
                let [low, high] = TALL.map(|z| him.z - crate::footing::EYE + z);
                let on_him = (him.truncate() + beside).extend(spot.z.clamp(low, high));
                ahead.lerp(on_him, now * now * (3. - 2. * now))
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
        self.target.taken = taken;
        self.target.spot = spot;
        let facing = player.facing.unwrap_or(Quat::IDENTITY);
        let h = man.walk.stature;
        let own = spot.map(|at| facing.conjugate() * (at - player.root) - Vec3::Z * (0.75 * h));
        let reach = REACH + man.farther();
        let near = own.is_some_and(|at| at.distance(super::stroke::SHOULDER) < reach);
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
