//! A readable sparring partner. He sees a stroke a moment late, answers with
//! the same gestures and limits as the player, and keeps out of reach once
//! he is hurt or has lost his sword. Nothing here awards a hit or a parry.
mod brawl;
use super::{Fighter, Stand};
use crate::{
    footing::{EYE, Footing},
    people::{Frame, Locomotion, Walk},
    ways::{Body, Course},
};
use anyhow::{Context, Result};
use glam::{Vec2, Vec3};

/// How likely he is to read a stroke when he is fresh. A husbandman has a
/// sword at home, not a master of fence.
const SKILL: f32 = 0.22;
/// Seconds from one stroke of his to the next at least, and so much more by
/// chance and by what he has suffered. After a parry he answers sooner, but
/// not before the other man can see it coming. C
const RESTS: [f32; 3] = [1.15, 1.35, 1.3];
const ANSWERS: f32 = 0.35;
/// So much longer he rests, answers and draws back who does not come hard at
/// all, in seconds. C
const EASY: [f32; 3] = [2.2, 1.6, 0.5];
/// How near he comes to strike.
const STRIKES: f32 = 1.30;
/// Seconds before he answers something he has seen.
const LAG: f32 = 0.20;
/// Seconds that a drawn arm keeps him behind his guard.
const PATIENCE: f32 = 1.2;
/// Metres within which a raised sword concerns him, and seconds that he
/// stays on guard after that. Then he lets a man go who has turned away.
const MENACE: f32 = 4.;
const WATCH: f32 = 4.;
/// Whoever is after him goes straight at him from so near on, as long as
/// nothing is between them, at a run of so many metres a second until he is
/// this close. C
const CHASES: f32 = 6.;
const RUNS: f32 = 3.4;
const SLOWS: f32 = 2.6;
/// Without a sword he goes in at a drawn one only from the side or from
/// behind, more than so many radians beside the other man's front. C
const DARES: f32 = 1.1;
/// Once one of them has given up he is sure of it sooner.
const SURE: f32 = 2.5;
/// He gives up when the player stands before him with a raised sword, not
/// farther away than so many metres, and he himself has none, or so little
/// strength left, or has lost so much of his blood, or has been wounded so
/// often. He knows it after so many seconds. C
const PRESSED: f32 = 2.8;
const WEAK: f32 = 0.62;
const PALE: f32 = 0.2;
const OFTEN: u32 = 4;
const KNOWS: f32 = 0.45;
/// Then he steps back until he is so far away.
const CLEAR: f32 = 2.5;

/// Where he knows to draw his sword to, on his own screen.
const STROKES: [Vec2; 7] = [
    Vec2::new(104., 53.),
    Vec2::new(-37., 128.),
    Vec2::new(-109., -15.),
    Vec2::new(61., -83.),
    Vec2::new(-88., 84.),
    Vec2::new(121., -6.),
    Vec2::new(72., 101.),
];

pub(super) struct Opponent {
    pub eye: Vec3,
    /// How likely he is to read a stroke when he is fresh.
    pub skill: f32,
    /// How hard he comes at the other one, up to one. With less he waits
    /// longer, draws back so that everybody can see it, and leaves openings.
    pub hard: f32,
    gait: Locomotion,
    engaged: bool,
    /// He is on guard. At peace he only keeps an eye on the other man.
    pub ready: bool,
    /// The way that he goes at peace, and the side that he turns to where he
    /// stands.
    pub course: Option<Course>,
    pub side: Option<Vec2>,
    /// Whom he has to pass there beside the player.
    pub others: Vec<Body>,
    /// He does not strike at a man without a sword in his hand. When the
    /// other one's blade sinks before him he waits to see what is meant.
    pub spares: bool,
    pub waits: bool,
    /// Somebody has called him against the player. Bare hands alone are no
    /// reason for him to reach for his sword.
    pub draws: bool,
    /// The player has killed somebody, and he is after him with others.
    pub hunts: bool,
    /// Where the others are who go at the player with him, whether it is his
    /// turn to come in, and whether he may strike at this moment (`ring`).
    pub crowd: Vec<Vec2>,
    /// Nobody steps on these: whoever lies there, and whoever only stands by.
    pub shuns: Vec<Vec2>,
    pub may: bool,
    pub now: bool,
    /// He has begun a blow in this step.
    pub begins: bool,
    /// Seconds since he last had a reason to be on guard, and for how long he
    /// has seen that he cannot win.
    quiet: f32,
    despair: f32,
    wounds: u32,
    /// How many fists had met him when he last looked.
    met: u32,
    /// Seconds until he may strike, or until he lets a drawn stroke go.
    wait: f32,
    winding: bool,
    last: usize,
    /// How long the present stroke against him has been in sight, whether
    /// he means to meet it, and how long he keeps his guard up.
    seen: f32,
    heed: bool,
    hold: f32,
    parries: u32,
    /// Sideways pace, and seconds until he changes his mind about it.
    aside: f32,
    turn: f32,
    pub dice: u32,
}

impl Opponent {
    pub fn new(eye: Vec3, forward: Vec3, floor: &Footing) -> Result<Self> {
        let axis = forward.truncate().normalize_or(Vec2::Y);
        let position = [0., 0.26, -0.26, 0.58, -0.58, 1., -1.]
            .into_iter()
            .find_map(|angle| {
                let dir = Vec2::from_angle(angle).rotate(axis);
                let dest = floor.step(eye, (dir * 2.02).extend(0.));
                (dest.truncate().distance(eye.truncate()) > 1.48
                    && floor.solid_distance(eye, dest, 0.12) + 0.01 >= dest.distance(eye))
                .then_some(dest)
            })
            .context("a duel needs a clear stretch of ground")?;
        Ok(Self::standing(position, (eye - position).truncate()))
    }

    /// He stands here and looks that way.
    pub fn standing(eye: Vec3, look: Vec2) -> Self {
        Self {
            eye,
            skill: SKILL,
            hard: 1.,
            gait: Locomotion::new(eye - Vec3::Z * EYE, look.x.atan2(-look.y)),
            engaged: false,
            ready: true,
            course: None,
            side: None,
            others: vec![],
            spares: false,
            waits: false,
            draws: false,
            hunts: false,
            crowd: vec![],
            shuns: vec![],
            may: true,
            now: true,
            begins: false,
            quiet: 0.,
            despair: 0.,
            wounds: 0,
            met: 0,
            wait: 1.65,
            winding: false,
            last: STROKES.len(),
            seen: 0.,
            heed: false,
            hold: 0.,
            parries: 0,
            aside: 0.,
            turn: 0.,
            dice: 97,
        }
    }

    /// He is somewhere else at once and takes up his stance there.
    pub fn set_down(&mut self, rig: &Walk, eye: Vec3, look: Vec2, floor: &Footing) -> Frame {
        (self.eye, self.course, self.side) = (eye, None, Some(look));
        let feet = eye - Vec3::Z * EYE;
        self.gait.reset(feet, look.x.atan2(-look.y));
        let ground = |p: Vec2| floor.ground_height(p);
        self.gait.step(rig, feet, 0., ground).frame
    }

    /// He has got up here and is turned that way.
    pub fn stands_up(&mut self, rig: &Walk, feet: Vec3, yaw: f32, floor: &Footing) {
        self.eye = feet + Vec3::Z * EYE;
        self.gait.rises(rig, feet, yaw, |p| floor.ground_height(p));
        (self.winding, self.seen, self.hold) = (false, 0., 0.);
        self.wait = self.wait.max(0.8);
    }

    /// This man goes on here just as he stood.
    pub fn taking(stand: Stand, man: &Fighter) -> Self {
        Self {
            gait: stand.gait,
            course: stand.course,
            side: Some(stand.side),
            ready: false,
            wounds: man.response.wounds,
            met: man.fists.taken,
            parries: man.parries,
            ..Self::standing(stand.eye, stand.side)
        }
    }

    /// He goes on elsewhere from this pose.
    pub fn leaving(self, man: &Fighter, frame: Frame) -> Stand {
        Stand {
            walk: man.walk.clone(),
            gait: self.gait,
            eye: self.eye,
            side: self.side.unwrap_or(Vec2::NEG_Y),
            course: self.course,
            velocity: man.support.velocity(),
            frame,
            down: man.response.down(),
        }
    }

    /// The `next` man is in his place and goes on as he stood. The one before
    /// goes on elsewhere from this pose.
    pub fn change(&mut self, stand: Stand, [next, last]: [&Fighter; 2], frame: Frame) -> Stand {
        let after = Self {
            skill: self.skill,
            hard: self.hard,
            dice: self.dice,
            ..Self::taking(stand, next)
        };
        std::mem::replace(self, after).leaving(last, frame)
    }

    /// He does not strike before so many seconds have gone.
    pub fn waits_for(&mut self, seconds: f32) {
        self.wait = self.wait.max(seconds);
        (self.winding, self.hold, self.quiet) = (false, 0., 0.);
    }

    /// He holds back what he was about to do with his sword.
    pub fn halts(&mut self) {
        (self.winding, self.hold) = (false, 0.);
    }

    /// Have him fight now, or wait until he is challenged.
    pub fn rouse(&mut self, engaged: bool) {
        (self.engaged, self.draws) = (engaged, engaged);
        if engaged {
            self.quiet = 0.;
        }
    }

    /// He lets it be, whatever blows he has taken so far.
    pub(super) fn relents(&mut self, taken: u32) {
        self.rouse(false);
        self.met = taken;
    }

    /// So many wounds he had before some of them healed, or before he had them
    /// again after a restart. That is no reason to fight.
    pub fn heals(&mut self, [before, after]: [u32; 2]) {
        self.wounds = (self.wounds + after).saturating_sub(before);
    }

    /// He means to fight on.
    pub fn hostile(&self) -> bool {
        self.engaged
    }

    /// Does he see a reason to stay on guard, or to take it up? Whoever is
    /// after the player runs again as soon as he gets away.
    fn wary(&mut self, [player, rival]: [&Fighter; 2], menace: bool, distance: f32, dt: f32) {
        let wounds = rival.response.wounds;
        let drawn = player.stroke.line().is_some() && distance < 2.6;
        self.engaged |= drawn || wounds > self.wounds || rival.fists.taken > self.met;
        self.wounds = wounds;
        let over = player.plea.is_some() || rival.plea.is_some();
        self.engaged &= !over;
        if over {
            self.met = rival.fists.taken;
        }
        let near = if self.hunts { CHASES } else { MENACE };
        let reason = !player.response.down() && distance < near && (menace || self.engaged);
        self.quiet = if reason { 0. } else { self.quiet + dt };
        if self.hunts && !over && !player.response.down() && !reason {
            self.ready = false;
        } else if self.quiet > if over { SURE } else { WATCH } {
            (self.engaged, self.draws) = (false, false);
            self.ready = false;
        } else if reason {
            self.ready = true;
        }
    }

    /// He has had enough of it.
    pub fn loses_heart(
        &mut self,
        player: &Fighter,
        rival: &Fighter,
        menace: bool,
        eye: Vec3,
        dt: f32,
    ) -> bool {
        let near = (eye - self.eye).truncate().length() < PRESSED;
        let pressed = self.ready && menace && near && player.sword.held();
        let his = &rival.response;
        let hurt = his.capacity() < WEAK || his.lost > PALE || his.wounds >= OFTEN;
        // A bout with wood goes on until he has had enough of the knocks.
        let hurt = hurt && rival.waster.is_none();
        // Whoever comes with others to take him does not stop before a sword.
        let beaten = !rival.has_sword() && !self.hunts || hurt;
        let able = rival.plea.is_none() && his.stagger <= 0. && !his.down();
        let sore = self.ready && near && brawl::has_enough(rival);
        self.despair = match (able, sore) {
            (true, _) if sore || pressed && beaten => self.despair + dt,
            // Whoever is struck again and again does not begin anew each time.
            (false, true) => self.despair,
            _ => 0.,
        };
        self.despair > KNOWS
    }

    /// Even odds between nothing and one, the same in every run.
    fn chance(&mut self) -> f32 {
        self.dice = self.dice.wrapping_mul(1664525).wrapping_add(1013904223);
        (self.dice >> 8) as f32 / 16777216.
    }

    pub fn advance(
        &mut self,
        player: &Fighter,
        rival: &mut Fighter,
        menace: bool,
        eye: Vec3,
        floor: &Footing,
        dt: f32,
    ) -> Frame {
        let relative = (eye - self.eye).truncate();
        let distance = relative.length();
        let dir = relative.normalize_or(Vec2::Y);
        // Round a corner he needs his way.
        let sees = || floor.solid_distance(self.eye, eye, 0.10) + 0.05 >= eye.distance(self.eye);
        let apart = if self.hunts && distance < CHASES && !sees() {
            CHASES
        } else {
            distance
        };
        self.wary([player, rival], menace, apart, dt);
        let yields = rival.plea.is_some();
        // Before empty hands nobody needs his guard.
        let guards = self.ready && !yields && !player.plea.is_some_and(|plea| plea.plain());
        let going = self.go(player, rival, eye, floor, dt);
        let hurries = self.course.as_ref().is_some_and(Course::hurries);
        let calm = !self.ready && self.side.is_some() && !hurries;
        self.gait.calm(calm);
        if guards {
            self.gait.lead(rival.bare);
            self.gait.careful();
            self.gait.face(dir);
        } else if self.ready {
            self.gait.regard(Some(dir));
        } else if let Some([_, ahead]) = going {
            self.gait.regard(Some(ahead));
        } else {
            // Where he lives he has something else before him.
            let near = (distance < MENACE).then_some(dir);
            self.gait.regard(self.side.or(near));
        }
        if yields {
            self.gait.heed(Some(eye));
        }
        rival.stroke.lower(!guards, dt);
        rival.watch(player, 1. - ((distance - 5.) / 2.).clamp(0., 1.));
        let up = !player.response.down() && !rival.response.down();
        let fighting = self.engaged && up && (self.ready || !self.hunts);
        if !self.may {
            self.wait = self.wait.max(brawl::COMES);
        }
        let front = player.last.as_ref().and_then(|frame| frame.facing);
        let front = front.map_or(-dir, |q| (q * Vec3::NEG_Y).truncate());
        let dares = self.hunts && front.angle_to(-dir).abs() > DARES;
        let boxes = rival.boxes() && (!player.sword.held() || dares);
        let velocity = if fighting && dt > 0. && boxes {
            self.brawl(player, rival, distance, dt).rotate(dir)
        } else if fighting && dt > 0. {
            self.fence(player, rival, distance, dt);
            self.pace(rival, distance, dt).rotate(dir)
        } else {
            self.winding = false;
            rival.stroke.cancel_input();
            let back = if yields && self.ready && !rival.sword.held() {
                dir * (2. * (distance - CLEAR)).clamp(-0.75, 0.)
            } else {
                Vec2::ZERO
            };
            going.map_or(back, |[wish, _]| wish)
        };
        let velocity = if self.crowd.is_empty() || rival.response.down() {
            velocity
        } else {
            self.makes_room(velocity, eye.truncate(), dt)
        };
        let velocity = floor.goes(self.eye.truncate(), velocity);
        // He does not go on walking against a wall.
        let admitted = floor.step(self.eye, (velocity * 0.1).extend(0.));
        let most = velocity.length();
        let velocity = ((admitted - self.eye).truncate() * 10.).clamp_length_max(most);
        self.eye = rival.travel(floor, self.eye, velocity, dt);
        self.gait.lunge(rival.stroke.lunges());
        self.gait
            .step(&rival.walk, self.eye - Vec3::Z * EYE, dt, |p| {
                floor.ground_height(p)
            })
            .frame
    }

    /// Whom he looks at when nobody fights.
    pub fn look(&mut self, eyes: Option<Vec3>) {
        self.gait.heed(eyes.filter(|_| !self.ready));
    }

    /// The speed that he wants on his way, and where he turns to. Nothing
    /// if he stays where he is or is on guard.
    fn go(
        &mut self,
        player: &Fighter,
        rival: &Fighter,
        eye: Vec3,
        floor: &Footing,
        dt: f32,
    ) -> Option<[Vec2; 2]> {
        let course = self.course.as_mut().filter(|_| !self.ready)?;
        let ahead = course.place()[1];
        let front = (rival.last.as_ref().and_then(|f| f.facing))
            .map_or(ahead, |q| (q * Vec3::NEG_Y).truncate());
        let him = Body {
            at: eye.truncate(),
            velocity: player.support.velocity(),
        };
        let others: Vec<Body> = self.others.iter().copied().chain([him]).collect();
        let free = |p: Vec2| floor.clear(p);
        let wish = course.go(self.eye.truncate(), front, &others, free, dt);
        if wish.is_none() {
            self.course = None;
        }
        // His body goes with his feet, and at the start ahead of them.
        let velocity = rival.support.velocity();
        let front = self.course.as_ref()?.front(velocity);
        wish.map(|wish| [wish, front])
    }

    /// Guard, wind up and strike.
    fn fence(&mut self, player: &Fighter, rival: &mut Fighter, distance: f32, dt: f32) {
        self.wait -= dt;
        self.hold -= dt;
        let armed = rival.sword.held() && (player.sword.held() || !self.spares);
        let barred = rival.response.stagger > 0. || !armed;
        if barred {
            if self.winding {
                rival.stroke.cancel_input();
            }
            self.winding = false;
            self.wait = self.wait.max(0.45);
        }
        // One decision for each stroke he sees coming. Pain dulls it.
        let coming = player.sword.held() && distance < 1.95 && player.stroke.line().is_some();
        if !coming {
            self.seen = 0.;
        } else {
            // An arm that only stays drawn is old news. He looks again when
            // it moves.
            let old = self.seen > PATIENCE;
            if self.seen == 0. || old && player.stroke.attacking() {
                self.seen = 0.;
                let reads = self.skill * self.hard;
                self.heed = self.chance() < reads * (0.35 + 0.65 * rival.response.capacity());
            }
            self.seen += dt;
            let sees = self.heed && (LAG..PATIENCE).contains(&self.seen);
            let late = self.winding && self.wait < 0.10;
            if sees && !late && !rival.stroke.attacking() {
                if self.winding {
                    rival.stroke.cancel_input();
                }
                self.winding = false;
                self.hold = 0.17;
            }
        }
        // A parry leaves the other man open.
        if rival.parries != self.parries {
            self.parries = rival.parries;
            self.hold = 0.;
            self.seen = 0.;
            self.heed = false;
            self.wait = self.wait.min(ANSWERS + self.spares_him(EASY[1]));
        }
        if self.waits && self.winding {
            rival.stroke.cancel_input();
            self.winding = false;
        }
        if self.winding {
            if self.wait <= 0. {
                rival.stroke.release();
                self.winding = false;
                let hurt = 1. - rival.response.capacity();
                self.wait = RESTS[0] + RESTS[1] * self.chance() + RESTS[2] * hurt;
                self.wait += self.spares_him(EASY[0]);
            }
            return;
        }
        rival.stroke.cover(self.hold > 0. && rival.sword.held());
        let free = self.hold <= 0. && !barred && !self.waits && self.now;
        if self.wait <= 0. && free && distance < 1.85 && rival.stroke.begin() {
            let mut choice = (self.chance() * STROKES.len() as f32) as usize;
            if choice == self.last {
                choice = (choice + 1) % STROKES.len();
            }
            self.last = choice;
            rival.stroke.drag(STROKES[choice % STROKES.len()]);
            (self.winding, self.begins) = (true, true);
            self.wait = 0.38 + 0.24 * self.chance() + self.spares_him(EASY[2]);
        }
    }

    /// So many of these seconds more he takes if he does not come hard.
    fn spares_him(&self, seconds: f32) -> f32 {
        seconds * (1. - self.hard)
    }

    /// Where he goes, with the other man along X. In to strike, out of
    /// reach when he cannot.
    fn pace(&mut self, rival: &Fighter, distance: f32, dt: f32) -> Vec2 {
        if rival.response.stagger > 0. {
            return Vec2::new(-0.38, 0.);
        }
        self.turn -= dt;
        if self.turn <= 0. {
            self.turn = 0.9 + 1.7 * self.chance();
            self.aside = [-0.30, 0., 0.26][(self.chance() * 3.) as usize % 3];
        }
        let strength = rival.response.capacity();
        // He waits a step out of reach, comes in while he draws and cuts,
        // and goes out again. Without a sword, or badly hurt, he only keeps
        // away.
        let striking = self.winding || self.wait < 0.15 || rival.stroke.attacking();
        let (apart, forward) = if !rival.sword.held() {
            (2.7, 0.)
        } else if strength < 0.5 {
            (1.95, 0.)
        } else if striking {
            (STRIKES, 1.45)
        } else if self.seen > 0. && self.seen < PATIENCE {
            // A cut finds him where he stands, or half a step further back.
            (1.45, 0.)
        } else {
            (2.05, 1.21)
        };
        if distance > 6. {
            return Vec2::ZERO;
        }
        let forward = if self.hunts && distance > SLOWS {
            RUNS
        } else {
            forward
        };
        // The nearer the other man, the quicker he gives ground.
        let back = if distance < 1.10 { -1.5 } else { -0.95 };
        let gap = distance - apart;
        let along = (gap * if gap < 0. { 4. } else { 2.8 }).clamp(back, forward);
        Vec2::new(along, self.aside) * strength.max(0.35)
    }
}
