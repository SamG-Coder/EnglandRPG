//! Several at once. One man has the place against the player. Everybody else
//! who goes at him stands round him in a loose ring at arm's length, with his
//! fists up and his face to him, and nobody in anybody's way. Not more than
//! two or three of them come in at the same time, so that he can read it and
//! get away.
//! Whoever has a sword has the place before all others, because blades meet
//! only there. Each goes on by the same steps as the two of the duel, so his
//! feet, his fists and what they meet do not depend on the pictures.
use super::{
    Did, Duel, Fighter, Footing, Frame, Intent, Rigid, Stand, State,
    alert::{LOSE, PUSH},
    captive,
    mercy::Plea,
    opponent::Opponent,
};
use crate::{
    people::joint::{CHEST, HEAD, PELVIS, THIGH, limb},
    ways::{Body, Course},
};
use glam::{Vec2, Vec3};
use std::iter;

/// So many at the most stand round him beside the one in the place. C
pub(crate) const MOST: usize = 7;
/// So many come in at him at the same time, and one more if there are at least
/// so many of them. Never more than two begin a blow within half a second. C
const COME: usize = 2;
const MANY: usize = 4;
const WITHIN: f32 = 0.5;
/// Metres that they leave between each other, and how fast they make that
/// room. Nobody comes nearer to anybody than `BODY`. C
const SPACE: f32 = 1.0;
const MAKES: f32 = 1.4;
const BODY: f32 = 0.58;
/// The same for somebody who lies there, and for one who only stands by. C
const SHUNS: f32 = 0.46;
/// Whoever stands so near to the straight way to him is in the way of a fist.
const BARS: f32 = 0.34;
/// Metres within which somebody can have the place.
const FIT: f32 = 3.6;
/// The player means whoever he faces within so many radians. One radian to
/// the side counts as much as so many metres, and he stays with the one whom
/// he means until another one is so much better.
const BESIDE: f32 = 1.05;
const TURN: f32 = 2.;
const KEEPS: f32 = 0.75;
/// Seconds in which his view goes over to the next one when he pushes it off
/// the man he is locked on to, and how far round it goes at the most.
const OVER: f32 = 0.7;
const ROUND: f32 = 2.4;

/// Somebody who stands round him.
pub(super) struct Stander {
    pub who: usize,
    pub mind: Opponent,
}

pub(super) struct Ring {
    pub men: Vec<Stander>,
    /// Seconds since the last two blows at the player began, the latest first.
    begun: [f32; 2],
    /// Whom the player means, if somebody stands round him, and for how long
    /// he keeps to that one wherever he looks.
    means: Option<usize>,
    turns: f32,
    /// He has asked for a stroke, and who it is meant for is not settled yet.
    pub asks: bool,
    /// Others are after him because he has killed somebody.
    pub hunted: bool,
    /// Who of them are, and who is to stand round him from the next picture on.
    foes: Vec<usize>,
    calls: Vec<usize>,
    /// Where others stand who have no part in it.
    by: Vec<Vec2>,
}

impl Default for Ring {
    fn default() -> Self {
        Self {
            men: vec![],
            begun: [WITHIN; 2],
            means: None,
            turns: 0.,
            asks: false,
            hunted: false,
            foes: vec![],
            calls: vec![],
            by: vec![],
        }
    }
}

/// How somebody round him goes through a step: his state before it, his pose
/// and what he does.
pub(super) struct Beside {
    state: State,
    pub frame: Frame,
    intent: Intent,
}

/// Whether somebody at `other` is in the way from `from` to `to`.
fn bars(other: Vec2, from: Vec2, to: Vec2) -> bool {
    let way = to - from;
    let t = (other - from).dot(way) / way.length_squared().max(1e-4);
    (0.1..0.95).contains(&t) && other.distance(from + way * t) < BARS
}

impl Opponent {
    /// He leaves room for the others beside him, and nobody walks into
    /// anybody. `him` is the player, round whom they stand.
    pub(super) fn makes_room(&self, mut velocity: Vec2, him: Vec2, dt: f32) -> Vec2 {
        let at = self.eye.truncate();
        let out = (at - him).normalize_or(Vec2::Y);
        for (i, other) in self.crowd.iter().enumerate() {
            let way = at - *other;
            let far = way.length();
            if far < SPACE && self.ready {
                // Round him, wherever they stand behind each other.
                let aside = way.dot(out.perp());
                let side = match aside.abs() < 0.02 {
                    true => [1., -1.][i % 2],
                    false => aside.signum(),
                };
                velocity += out.perp() * side * MAKES * (1. - far / SPACE);
            }
        }
        let all = self.crowd.iter().map(|at| (at, BODY));
        for (other, room) in all.chain(self.shuns.iter().map(|at| (at, SHUNS))) {
            let way = at - *other;
            let far = way.length();
            if far < room + 0.1 && dt > 0. {
                let way = way.normalize_or(Vec2::X);
                let least = ((room - far) / dt).min(0.6);
                velocity += way * (least - velocity.dot(way)).max(0.);
            }
        }
        velocity
    }
}

impl Fighter {
    /// Where he lies, from his head to his knees.
    pub(super) fn stretched(&self) -> Option<[Vec2; 4]> {
        let frame = self.last.as_ref().filter(|_| self.response.down())?;
        let h = self.walk.stature;
        let at = |joint: usize, z: f32| frame.joint(joint).point(Vec3::Z * z).truncate();
        let knees = [0, 1].map(|i| at(limb(i) + THIGH, 0.48 + 0.41 * h));
        Some([
            at(HEAD, 1.60 + h),
            at(CHEST, 1.25 + 0.85 * h),
            at(PELVIS, 0.95 + 0.7 * h),
            knees[0].midpoint(knees[1]),
        ])
    }

    /// He lies there for good, or until his legs carry him again.
    pub(super) fn lies_still(&self) -> bool {
        let still = self.fall.as_ref().is_some_and(|fall| fall.resting());
        still && !self.can_rise()
    }
}

impl Duel {
    /// Everybody whom the duel moves beside the player: the man in the place,
    /// and then the others in the order in which their poses come.
    pub(crate) fn led(&self) -> impl Iterator<Item = usize> {
        iter::once(self.who[1]).chain(self.ring.men.iter().map(|it| it.who))
    }

    /// How somebody means to go on whom the duel moves.
    pub(super) fn mind(&self, man: usize) -> Option<&Opponent> {
        if man == self.who[1] {
            return Some(&self.rival);
        }
        let his = self.ring.men.iter().find(|it| it.who == man);
        his.map(|it| &it.mind)
    }

    pub(super) fn mind_mut(&mut self, man: usize) -> Option<&mut Opponent> {
        if man == self.who[1] {
            return Some(&mut self.rival);
        }
        let his = self.ring.men.iter_mut().find(|it| it.who == man);
        his.map(|it| &mut it.mind)
    }

    /// The man whom the player means, and where his eyes are.
    pub(super) fn meant(&self) -> (&Fighter, Vec3) {
        let his = |man: usize| Some((self.man(man)?, self.mind(man)?.eye));
        (self.ring.means.and_then(his)).unwrap_or((&self.fighters[1], self.rival.eye))
    }

    pub(super) fn is_meant(&self, man: usize) -> bool {
        self.ring.means.unwrap_or(self.who[1]) == man
    }

    /// Somebody means to fight him.
    pub(super) fn hostile(&self) -> bool {
        self.rival.hostile() || self.ring.men.iter().any(|it| it.mind.hostile())
    }

    /// Who is to stand round him, and who goes at him because he has killed
    /// somebody.
    pub(crate) fn calls(&mut self, round: Vec<usize>, foes: Vec<usize>) {
        for man in self.led().collect::<Vec<_>>() {
            if let Some(mind) = self.mind_mut(man) {
                mind.hunts = foes.contains(&man);
            }
        }
        (self.ring.calls, self.ring.foes) = (round, foes);
    }

    /// Whoever is called and does not stand there yet.
    pub(crate) fn missing(&self) -> Vec<usize> {
        let new = |man: &usize| self.mind(*man).is_none();
        self.ring.calls.iter().copied().filter(new).collect()
    }

    /// Whoever stands round him and has nothing more to do there.
    pub(crate) fn spare(&self) -> Vec<usize> {
        let done = |man: &usize| {
            let (Some(it), Some(mind)) = (self.man(*man), self.mind(*man)) else {
                return false;
            };
            let rests = if it.response.down() {
                it.lies_still()
            } else {
                let calm = mind.lets_go(&self.fighters[0]) && it.plea.is_none();
                calm && it.sheathed() && it.fists.up() <= 0.
            };
            rests && !it.sword.moving() && !self.ring.calls.contains(man)
        };
        self.led().skip(1).filter(done).collect()
    }

    /// He stands round the player from now on.
    pub(crate) fn joins(&mut self, man: usize, stand: Stand) {
        let Some(it) = self.bench.get_mut(man).and_then(Option::as_mut) else {
            return;
        };
        it.takes_part(&stand);
        let mut mind = Opponent::taking(stand, it);
        mind.dice = mind.dice.wrapping_add(7919 * man as u32);
        mind.hunts = self.ring.foes.contains(&man);
        self.ring.men.push(Stander { who: man, mind });
    }

    /// He goes on elsewhere.
    pub(crate) fn leaves(&mut self, man: usize) -> Option<Stand> {
        let k = self.ring.men.iter().position(|it| it.who == man)?;
        let his = self.bench[man].as_ref()?;
        let frame = his.last.clone()?;
        self.ring.means.take_if(|it| *it == man);
        Some(self.ring.men.remove(k).mind.leaving(his, frame))
    }

    /// Somebody has a reason to go at the player, and does so from now on.
    pub(crate) fn rouses(&mut self, man: usize) {
        if let Some(mind) = self.mind_mut(man)
            && !(mind.hostile() && mind.draws)
        {
            mind.rouse(true);
        }
    }

    /// Somebody who keeps the peace comes between him and the player. He does
    /// not go on, and the player lowers his fists too unless he means to strike
    /// again.
    pub(crate) fn calms(&mut self, man: usize) {
        let taken = self.man(man).map_or(0, |it| it.fists.taken);
        let meant = man == self.who[1];
        let Some(mind) = self.mind_mut(man).filter(|mind| mind.hostile()) else {
            return;
        };
        mind.relents(taken);
        if meant && self.boxes() && !self.fighters[0].fists.busy() {
            self.alert.sink();
        }
    }

    /// Where somebody stands whom the duel moves, and which way he looks.
    pub(crate) fn stands(&self, man: usize) -> Option<(Vec3, Vec2)> {
        let front = (self.man(man)?.last.as_ref())
            .and_then(|frame| frame.facing)
            .map_or(Vec3::NEG_Y, |q| q * Vec3::NEG_Y);
        Some((self.mind(man)?.eye, front.truncate()))
    }

    /// Where they stand whom the duel moves beside the player.
    pub(crate) fn men(&self) -> Vec<Vec2> {
        let all = self.led().filter(|man| !self.lies(*man));
        let all = all.filter_map(|man| self.stands(man));
        all.map(|(eye, _)| eye.truncate()).collect()
    }

    /// He has no fight on his hands and stands on his own feet.
    pub(crate) fn is_calm(&self, man: usize) -> bool {
        self.mind(man).is_none_or(|mind| !mind.ready) && !self.lies(man)
    }

    /// At peace he goes this way, or stays where he is, and has this side
    /// before him where he stands.
    pub(crate) fn leads(&mut self, man: usize, course: Option<Course>, side: Vec2) {
        if let Some(mind) = self.mind_mut(man) {
            (mind.course, mind.side) = (course, Some(side));
        }
    }

    /// The way that he goes.
    pub(crate) fn way_of(&self, man: usize) -> Option<&Course> {
        self.mind(man)?.course.as_ref()
    }

    pub(crate) fn way_of_mut(&mut self, man: usize) -> Option<&mut Course> {
        self.mind_mut(man)?.course.as_mut()
    }

    /// What he has before him where he stands, and whose eyes he looks into
    /// while he does not fight.
    pub(crate) fn turns(&mut self, man: usize, side: Vec2, eyes: Option<Vec3>) {
        if let Some(mind) = self.mind_mut(man) {
            mind.side = Some(side);
            mind.look(eyes);
        }
    }

    /// Where he is and how fast he goes.
    pub(crate) fn body(&self, man: usize) -> Option<Body> {
        Some(Body {
            at: self.mind(man)?.eye.truncate(),
            velocity: self.man(man)?.support.velocity(),
        })
    }

    /// Others whom everybody here has to pass on his way.
    pub(crate) fn pass_by(&mut self, others: &[Body]) {
        self.ring.by = others.iter().map(|it| it.at).collect();
        let led: Vec<usize> = self.led().collect();
        let bodies: Vec<Option<Body>> = led.iter().map(|man| self.body(*man)).collect();
        for (k, man) in led.into_iter().enumerate() {
            let beside = bodies.iter().enumerate().filter(|(i, _)| *i != k);
            let beside = beside.filter_map(|(_, body)| *body);
            let all = others.iter().copied().chain(beside).collect();
            if let Some(mind) = self.mind_mut(man) {
                mind.others = all;
            }
        }
    }

    /// He is here at once and looks that way. Returns his pose, and which of
    /// those whom the duel moves he is.
    pub(crate) fn puts(
        &mut self,
        man: usize,
        eye: Vec3,
        look: Vec2,
        floor: &Footing,
    ) -> Option<(usize, Frame)> {
        let k = self.led().position(|it| it == man)?;
        let walk = self.man(man)?.walk.clone();
        let frame = self.mind_mut(man)?.set_down(&walk, eye, look, floor);
        let it = self.man_mut(man)?;
        it.support = Default::default();
        (it.last, it.earlier) = (Some(frame.clone()), None);
        Some((k, frame))
    }

    /// The fight begins anew. Whoever stands round him has nothing against him
    /// any more, and goes on from where he is.
    pub(super) fn disperses(&mut self) {
        for it in &mut self.ring.men {
            let look = it.mind.side.unwrap_or(Vec2::NEG_Y);
            it.mind = Opponent::standing(it.mind.eye, look);
            it.mind.ready = false;
        }
        self.ring = Ring {
            men: std::mem::take(&mut self.ring.men),
            ..Ring::default()
        };
    }

    /// Whoever he faces within so many metres and is on his feet, out of all
    /// whom the duel moves.
    fn faced(&self, near: f32) -> Option<usize> {
        let look = self.target.look?.truncate().normalize_or(Vec2::Y);
        let from = self.fighters[0].last.as_ref()?.root.truncate();
        let cost = |man: usize| {
            let it = self.man(man)?;
            let way = self.mind(man)?.eye.truncate() - from;
            let (far, off) = (way.length(), look.angle_to(way).abs());
            let up = !it.response.down() && it.plea.is_none();
            let share = if self.is_meant(man) { KEEPS } else { 1. };
            (up && far < near && off < BESIDE).then_some((share * (far + TURN * off), man))
        };
        (self.led().filter_map(cost))
            .min_by(|a, b| a.0.total_cmp(&b.0))
            .map(|(_, man)| man)
    }

    /// He pushes the view so far off the man he is locked on to that he lets
    /// go of him. If another one goes at him on that side he takes that one.
    pub(super) fn goes_over(&mut self, push: f32) -> bool {
        let Some(from) = self.fighters[0].last.as_ref().map(|it| it.root) else {
            return false;
        };
        // One at a time, however fast the mouse is.
        if self.ring.turns > 0. {
            return true;
        }
        if push.abs() <= PUSH || self.ring.men.is_empty() {
            return false;
        }
        let now = (self.meant().1 - from).truncate();
        let off = |man: usize| {
            let (it, mind) = (self.man(man)?, self.mind(man)?);
            let way = (mind.eye - from).truncate();
            let off = -now.angle_to(way) * push.signum();
            let up = !it.response.down() && it.plea.is_none() && mind.hostile();
            let fits = up && way.length() < LOSE && (0.1..ROUND).contains(&off);
            fits.then_some((off, man))
        };
        let others = self.led().filter(|man| !self.is_meant(*man));
        let next = (others.filter_map(off)).min_by(|a, b| a.0.total_cmp(&b.0));
        let Some((_, man)) = next else {
            return false;
        };
        (self.ring.means, self.ring.turns) = (Some(man), OVER);
        self.alert.push = 0.;
        true
    }

    /// Whom he means from here on. While he strikes that does not change.
    fn picks_out(&mut self, dt: f32) {
        self.ring.turns = (self.ring.turns - dt).max(0.);
        if self.ring.men.is_empty() {
            self.ring.means = None;
            return;
        }
        let man = &self.fighters[0];
        let strikes = man.fists.busy() || man.stroke.aiming() || man.stroke.attacking();
        let same = self.ring.means.filter(|man| self.mind(*man).is_some());
        let stays = same.is_some_and(|man| !self.lies(man)) && (strikes || self.ring.turns > 0.);
        self.ring.means = if stays {
            same
        } else {
            self.faced(LOSE).or(same)
        };
    }

    /// One of those round him takes the place at once. The one who had it goes
    /// on beside him.
    fn trades(&mut self, man: usize) {
        let Some(k) = self.ring.men.iter().position(|it| it.who == man) else {
            return;
        };
        let Some(next) = self.bench[man].take() else {
            return;
        };
        self.rival.halts();
        self.fighters[1].stroke.cancel_input();
        let mut last = std::mem::replace(&mut self.fighters[1], next);
        self.parts(&mut last);
        std::mem::swap(&mut self.rival, &mut self.ring.men[k].mind);
        self.bench[self.who[1]] = Some(last);
        self.ring.men[k].who = std::mem::replace(&mut self.who[1], man);
    }

    /// Before he strikes with his sword whoever he faces has the place, if a
    /// wound could be shown on him and no blade is on its way.
    pub(super) fn picks(&mut self) {
        // His own blade has to come out of the last one first.
        let [man, other] = &self.fighters;
        if man.touch[1].engaged() || other.touch[0].engaged() {
            return;
        }
        self.ring.asks = false;
        let free = !self.ring.men.is_empty() && !self.fighters[1].stroke.attacking();
        if let Some(man) = self.faced(FIT).filter(|man| free && self.housed(*man)) {
            self.trades(man);
            self.ring.means = Some(man);
        }
    }

    /// Who has the place while nothing is on its way. A man with a sword comes
    /// first, and nobody keeps it who lies there while others go at him.
    fn give_place(&mut self, eye: Vec3) {
        let [player, second] = &self.fighters;
        let idle = !player.stroke.in_use() && !player.fists.busy();
        let still = !second.stroke.attacking() && !second.stroke.aiming();
        if self.ring.men.is_empty() || !idle || !still {
            return;
        }
        let fit = |man: usize| {
            let (it, mind) = (self.man(man)?, self.mind(man)?);
            let far = (mind.eye - eye).truncate().length();
            let up = !it.response.down() && it.plea.is_none() && mind.hostile();
            (up && far < FIT).then_some((!it.has_sword(), far, man))
        };
        let best = (self.led().skip(1).filter_map(fit))
            .min_by(|a, b| a.0.cmp(&b.0).then(a.1.total_cmp(&b.1)));
        let Some((bare, _, man)) = best else {
            return;
        };
        if fit(self.who[1]).is_none_or(|second| second.0 && !bare) {
            self.trades(man);
        }
    }

    /// Whose turn it is to come in and strike. Whoever has begun goes on.
    fn take_turns(&mut self, eye: Vec3, dt: f32) {
        self.ring.begun = self.ring.begun.map(|it| it + dt);
        self.rival.now = self.ring.begun[1] >= WITHIN;
        if self.ring.men.is_empty() {
            self.rival.crowd.clear();
            (self.rival.may, self.rival.now) = (true, true);
            return;
        }
        let him = eye.truncate();
        let state = |man: usize| {
            let (it, mind) = (self.man(man)?, self.mind(man)?);
            let at = (!it.response.down()).then(|| mind.eye.truncate());
            // Blades meet only in the place.
            let may = man == self.who[1] || !it.sword.held();
            Some((at, at.is_some() && mind.comes(it), may))
        };
        let men: Vec<_> = self.led().filter_map(state).collect();
        let all = self.bench.iter().flatten().chain([&self.fighters[1]]);
        let lying = all.filter_map(Fighter::stretched).flatten();
        let shuns: Vec<Vec2> = self.ring.by.iter().copied().chain(lying).collect();
        let mut come = men.iter().filter(|it| it.1).count();
        let most = COME + usize::from(men.len() >= MANY);
        let minds =
            iter::once(&mut self.rival).chain(self.ring.men.iter_mut().map(|it| &mut it.mind));
        for (k, (mind, (_, comes, able))) in minds.zip(&men).enumerate() {
            let own = mind.eye.truncate();
            mind.crowd.clear();
            let others = men.iter().enumerate().filter(|(i, _)| *i != k);
            mind.crowd.extend(others.filter_map(|(_, it)| it.0));
            mind.shuns.clone_from(&shuns);
            let free = !mind.crowd.iter().any(|other| bars(*other, own, him));
            mind.may = *able && (*comes || free && come < most);
            if mind.may && !comes && mind.wants_in() {
                come += 1;
            }
        }
    }

    /// Before the man in the place goes on.
    pub(super) fn gather(&mut self, eye: Vec3, dt: f32) {
        if dt > 0. {
            self.picks_out(dt);
            self.give_place(eye);
        }
        self.take_turns(eye, dt);
        // He keeps his eyes on the man he means.
        let means = self.ring.means.filter(|man| *man != self.who[1]);
        let [player, second] = &mut self.fighters;
        let other = means.and_then(|man| self.bench[man].as_ref());
        player.watch(other.unwrap_or(second), 0.);
    }

    /// One step of everybody who stands round him, up to where his arms go.
    pub(super) fn surround(
        &mut self,
        eye: Vec3,
        place: &captive::Place,
        rises: bool,
        dt: f32,
    ) -> Vec<Beside> {
        let count = |begun: &mut [f32; 2], mind: &mut Opponent| {
            if std::mem::take(&mut mind.begins) {
                *begun = [0., begun[0]];
            }
        };
        count(&mut self.ring.begun, &mut self.rival);
        let (merciful, waits) = (self.merciful(), self.held > 0.);
        let mut all = Vec::with_capacity(self.ring.men.len());
        let mut gone = vec![];
        for k in 0..self.ring.men.len() {
            let who = self.ring.men[k].who;
            let (menace, means) = (self.threatens(who), self.is_meant(who));
            let (player, ring) = (&self.fighters[0], &mut self.ring);
            let mind = &mut ring.men[k].mind;
            let man = self.bench[who]
                .as_mut()
                .expect("he left his place to nobody");
            if let Some((feet, yaw)) = man.stands_up() {
                mind.stands_up(&man.walk, feet, yaw, place.floor);
            }
            if merciful && dt > 0. {
                mind.spares = !mind.hunts && man.fists.taken == 0;
                mind.waits = waits;
                if mind.loses_heart(player, man, menace && means, eye, dt) {
                    man.plea = Some(Plea::default());
                    man.stroke.cancel_input();
                    gone.push(who);
                }
                man.goes_on(mind, player, dt);
            }
            mind.now = ring.begun[1] >= WITHIN;
            let mut frame = mind.advance(player, man, menace, eye, place.floor, dt);
            count(&mut ring.begun, mind);
            man.stroke.measure(f32::INFINITY, dt);
            man.stroke.watch(None, dt);
            man.aims(mind, player, eye, merciful);
            man.stroke.climb(man.rise(&frame, place.floor), dt);
            let state = man.response.state;
            let intent = man.intend(&mut frame, dt, place, rises);
            all.push(Beside {
                state,
                frame,
                intent,
            });
        }
        for who in gone {
            self.tell(who, self.who[0], Did::GaveUp);
        }
        all
    }

    /// The end of that step, once everybody's fists have met what they met.
    pub(super) fn close_ring(&mut self, all: Vec<Beside>, floor: &Footing, dt: f32) {
        let mut news = vec![];
        for (it, beside) in self.ring.men.iter().zip(all) {
            let Beside {
                state,
                mut frame,
                intent,
            } = beside;
            let man = self.bench[it.who].as_mut().expect("he stands there");
            if dt > 0. {
                man.swings_alone(&intent, floor, dt);
            }
            if let Some(command) = &intent.command {
                man.walk
                    .finish_weapon(&mut frame, command, man.muscles.angle);
                man.show(&mut frame, 0..1);
            }
            man.keep(&mut frame, &intent, floor, dt);
            man.earlier = man.last.replace(frame);
            if man.response.state != state
                && let Some(by) = man.struck_by
            {
                let did = match man.response.state {
                    State::Fallen => Some(Did::Felled),
                    State::Standing => None,
                    _ => Some(Did::Killed),
                };
                news.extend(did.map(|did| (by, it.who, did)));
            }
        }
        for (by, who, did) in news {
            self.tell(by, who, did);
        }
    }

    /// How everybody stands round him after the last step, and his sword.
    pub(super) fn round(&self) -> Vec<(usize, Frame, Rigid)> {
        let now = |man: usize| {
            let it = self.man(man)?;
            Some((man, it.last.clone()?, it.shown()))
        };
        self.led().skip(1).filter_map(now).collect()
    }
}
