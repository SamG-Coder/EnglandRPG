//! He speaks with somebody. The picture leaves his back and shows whoever
//! speaks, as a film does (speech/shots.rs). Mouths, heads and hands go with
//! the words, the line stands below, and he chooses what he says in the same
//! picture. It is over at once when somebody fights, is called away or goes.
use super::*;
use crate::{
    parish::{
        Errand, Stand,
        story::{Asks, Choice, Goes, Looks, PLAYER, START, Says, Shot, Talk, Turn, Waits, meets},
    },
    people::{
        Walk,
        joint::{HAND, HEAD, PELVIS, limb},
        speech::{Gesture, Line, Speaking},
    },
    sound::voice::{NotYet, Said, Soul, Speaker, Voices},
};
use glam::Mat4;
use shots::{Face, Follows, Seen, Set, Take, Want};
use std::sync::{Arc, LazyLock};

mod shots;
#[cfg(test)]
mod tests;

/// Seconds between two lines, from the cut to the first word, and after the
/// last line.
const BREATH: f32 = 0.34;
const LEADS: f32 = 0.22;
const LAST: f32 = 0.55;
/// A line that is over can still be read for so long, in seconds, and every
/// line stays for as many letters in a second as people read.
const STAYS: f32 = 0.45;
const READS: f32 = 17.;
const LEAST: f32 = 1.1;
/// In a line that is longer than this the picture shows the other one for a
/// while, in seconds, from this share of it on.
const LONG: f32 = 4.6;
const REACTS: [f32; 2] = [0.52, 1.5];
/// No picture stays for less time than this, and none is taken for the next
/// speaker as well after this.
const HOLDS: f32 = 1.1;
const STARES: f32 = 7.;
/// So many metres apart they speak, and he steps back or up if it is less or
/// more than this.
const APART: f32 = 1.3;
const FITS: [f32; 2] = [0.95, 1.85];
/// Whoever wants to speak to him stops there, and begins when he is so near.
const COMES: f32 = 1.3;
const BEGINS: f32 = 2.2;
/// The same for somebody who has others with him.
const AMONG: f32 = 3.6;
/// Seconds after which somebody speaks from elsewhere too.
const WAITS: f32 = 6.;
const PACE: f32 = 1.25;
/// With more than two of them nobody says anything until he is so near to his
/// place, or for so many seconds.
const ARRIVED: f32 = 0.15;
const STEPS: f32 = 2.5;
/// So near to the one with whom he speaks all others have to be.
pub(super) const NEAR: f32 = 3.2;
/// Farther apart than this they do not go on.
const PARTS: f32 = 4.5;
/// Seconds for which a key that is new to him shows after a talk.
const HINTS: f32 = 7.;
/// Seconds until somebody else begins by himself.
const RESTS: f32 = 6.;
/// Seconds in which a head and a hand go over to what they do next, and in
/// which the lens focuses on somebody else.
const HEAD_GOES: f32 = 0.45;
const HAND_GOES: f32 = 0.5;
const FOCUS_GOES: f32 = 0.42;
/// The middle of what he holds out is so far below his fist, in metres.
const BELOW: f32 = 0.055;
/// For so many seconds of the village they mind him at a time.
const MINDS: f64 = 90.;

/// For so many seconds somebody waits for his voice. Then he goes on without.
const VOICELESS: f32 = 0.6;
/// Metres from the eyes down to the mouth.
const MOUTH: f32 = 0.07;
/// So many lines are made before they are needed.
const AHEAD: usize = 2;

/// Everybody's voice, if there are recordings beside the game.
static VOICES: LazyLock<Voices> = LazyLock::new(|| {
    Voices::of(parish::PEOPLE.values().map(|it| Soul {
        id: &it.id,
        man: it.is_man(),
        age: it.age,
        house: it.house.as_deref(),
    }))
});

/// What he is to talk about, and with whom.
pub(super) struct Opens {
    pub talk: Arc<Talk>,
    /// It is nothing that the story remembers.
    pub small: bool,
    /// They sit beside each other, on a cart or in a boat, and stay there.
    pub seated: bool,
}

/// What somebody has to say in the story now, if all the others who belong to
/// it stand near him. Until then he sells nothing.
pub(super) fn waits(parish: &Parish, who: &str) -> Option<&'static Talk> {
    let at = |who: &String| Some(Vec2::from(parish.folk.get(who)?.at));
    let near = |talk: &&Talk| {
        let all = talk
            .cast()
            .map(|it| Some(at(it)?.distance(at(&talk.with)?)));
        let most = talk.near.unwrap_or(NEAR);
        talk.with == who && all.into_iter().all(|far| far.is_some_and(|far| far < most))
    };
    parish.who_is_due().find(near)
}

/// What somebody who sits beside him has to say in the story now. Whoever moves
/// the two puts it into `Now::opens` when it suits him.
#[allow(dead_code)]
pub(super) fn beside(parish: &Parish, who: &str) -> Option<Opens> {
    let talk = Arc::new(parish.talk_with(who)?.clone());
    Some(Opens {
        talk,
        small: false,
        seated: true,
    })
}

struct Speaks {
    who: usize,
    to: usize,
    /// Of whom he speaks, if that one is there.
    about: Option<usize>,
    line: Line,
    /// His voice, once it is there, and for how long he has waited for it.
    said: Result<Option<Arc<Said>>, NotYet>,
    waited: f32,
    text: &'static str,
    shot: Option<Shot>,
    hand: Option<Gesture>,
    /// Seconds since his first word, less than nothing before it.
    at: f32,
    /// The picture has been changed for this line, and for the other one who
    /// hears it, and back.
    cut: bool,
    heard: u8,
}

enum Doing {
    Next,
    Says(Speaks),
    Asks {
        open: Vec<Choice>,
        chosen: usize,
    },
    Waits {
        left: f32,
        looks: Option<(usize, Looks)>,
    },
    Ends(f32),
}

/// What somebody does with head and hands, and how far that has come.
#[derive(Clone, Copy, Default)]
struct Manner {
    looks: Vec3,
    share: f32,
    hand: Option<Gesture>,
    raised: f32,
    nod: f32,
    /// Seconds since he last nodded.
    nodded: f32,
    /// The side that his body has before him, among more than two.
    front: Option<Vec2>,
}

/// As far to one side, in radians, somebody looks without turning round, and so
/// far he still looks to that side when he has turned.
const BESIDE: f32 = 0.70;
const ASLANT: f32 = 0.35;

/// Which way his body goes, who has had `front` before him until now: to the
/// middle between all of them as long as he can look from there at the one he
/// minds, or else on to that one, so that his neck does not have to do it alone.
fn front(front: Option<Vec2>, middle: Vec2, whom: Vec2) -> Vec2 {
    if middle.angle_to(whom).abs() < BESIDE {
        return middle;
    }
    let before = front.unwrap_or(middle);
    let aside = before.angle_to(whom);
    if aside.abs() < BESIDE {
        before
    } else {
        Vec2::from_angle(-ASLANT * aside.signum()).rotate(whom)
    }
}

/// What somebody holds out to the others.
struct Held {
    who: usize,
    name: String,
    /// He has not begun to take it away again.
    up: bool,
    at: Option<Mat4>,
}

struct Scene {
    talk: Arc<Talk>,
    small: bool,
    /// Who takes part and which actor each of them is. The player comes first
    /// and then the one with whom he speaks.
    cast: Vec<(String, usize)>,
    /// By how many metres each of them is taller than others, and where his
    /// mouth is.
    tall: Vec<f32>,
    mouths: Vec<Vec3>,
    part: String,
    turn: usize,
    doing: Doing,
    /// Where he stands for it, and the side that he has before him.
    stands: Vec2,
    faces_to: Vec2,
    /// He sits on a horse, which stands still meanwhile, or beside the other one
    /// on something that goes on.
    rides: bool,
    seated: bool,
    room: Option<Vec2>,
    /// The picture that is wanted next, and the one that is shown.
    want: Option<Want>,
    take: Option<(Take, Seen)>,
    /// Metres to what is sharp, and seconds since the last cut and since the
    /// beginning.
    focus: f32,
    since: f32,
    clock: f32,
    /// How many pictures there have been.
    count: usize,
    follows: Follows,
    manners: Vec<Manner>,
    held: Option<Held>,
    /// Who has spoken last.
    last: usize,
}

#[derive(Default)]
pub(super) struct Speech {
    walks: Vec<Arc<Walk>>,
    on: Option<Scene>,
    /// Whom the story sends to a place or to him, by their names.
    sent: Vec<String>,
    /// Seconds until somebody may begin by himself.
    rests: f32,
    /// For how long he has been near somebody who is still on the way to the
    /// place from which that one speaks, in seconds.
    waited: f32,
    /// The lens has just gone to another place.
    cut: bool,
    /// Those who stand before the lens and have nothing to do with it.
    unseen: Vec<usize>,
    /// Only a review changes it.
    pub soft: Soft,
}

/// How what is not to be looked at becomes soft.
#[derive(Clone, Copy, Debug, Default, PartialEq, serde::Deserialize)]
#[serde(rename_all = "kebab-case")]
pub(super) enum Soft {
    /// The finished picture is drawn out.
    #[default]
    Drawn,
    /// The rays start from all over the opening, for comparisons.
    Rays,
    /// Not at all.
    Sharp,
}

fn line_of(says: &Says, cast: &[(String, usize)], last: usize) -> Option<Speaks> {
    let number = |who: &str| cast.iter().position(|(it, _)| it == who);
    let who = number(&says.who)?;
    let to = says.to.as_deref().and_then(number);
    // Without a name he answers the one who has spoken last.
    let to = to.unwrap_or(if last != who {
        last
    } else if who == 0 {
        1
    } else {
        0
    });
    Some(Speaks {
        who,
        to,
        about: says.about.as_deref().and_then(number),
        line: Line::of(&says.say),
        said: Err(NotYet),
        waited: 0.,
        text: legend::kept(says.say.clone()),
        shot: says.shot,
        hand: says.hand,
        at: -BREATH - LEADS,
        cut: false,
        heard: 0,
    })
}

impl Speaks {
    /// Time goes by. He does not begin before his voice is there, unless that
    /// takes too long.
    fn goes_on(&mut self, dt: f32, name: &str) {
        if self.said.is_err() {
            self.said = VOICES.line(name, self.text);
            if let Ok(Some(said)) = &self.said {
                self.line = Line::heard(said.seconds(), |at| said.open(at), said.beats());
            }
        }
        if self.said.is_err() && self.at + dt >= 0. {
            self.waited += dt;
            if self.waited < VOICELESS {
                return;
            }
            self.said = Ok(None);
        }
        self.at += dt;
    }

    /// Seconds until the next one speaks.
    fn lasts(&self) -> f32 {
        let read = self.text.len() as f32 / READS;
        (self.line.seconds.max(read) + STAYS).max(LEAST)
    }
}

impl Scene {
    fn name(&self, k: usize) -> &str {
        &self.cast[k].0
    }

    /// Goes on to whatever comes next, and to the end of the talk.
    fn next(&mut self, now: &mut Now) {
        self.goes_to_next(now);
        self.prepares();
    }

    /// The voices for this line and for those that may come after it.
    fn prepares(&self) {
        let ask = |who: &str, say: &str| {
            let k = self.cast.iter().position(|(it, _)| it == who);
            if let Some(k) = k.filter(|_| !say.starts_with('(')) {
                VOICES.ask(who, self.tall[k], say);
            }
        };
        match &self.doing {
            Doing::Says(it) => ask(self.name(it.who), it.text),
            Doing::Asks { open, .. } => {
                for choice in open {
                    ask(self.name(0), &choice.say);
                    let then = choice.then.as_deref().into_iter();
                    then.flat_map(|part| self.lines(part, 0))
                        .take(1)
                        .for_each(|it| ask(&it.who, &it.say));
                }
            }
            _ => {}
        }
        // A part may go over into another one.
        let rest = self.talk.parts.get(&self.part).into_iter().flatten();
        let goes = rest.skip(self.turn).filter_map(|it| match it {
            Turn::Goes(it) => Some(it.go.as_str()),
            _ => None,
        });
        let later = goes.flat_map(|part| self.lines(part, 0));
        for it in self.lines(&self.part, self.turn).chain(later).take(AHEAD) {
            ask(&it.who, &it.say);
        }
    }

    /// The lines of a part, from one of its turns on.
    fn lines(&self, part: &str, from: usize) -> impl Iterator<Item = &Says> {
        let turns = self.talk.parts.get(part).into_iter().flatten();
        turns.skip(from).filter_map(|it| match it {
            Turn::Says(says) => Some(says),
            _ => None,
        })
    }

    fn goes_to_next(&mut self, now: &mut Now) {
        loop {
            let turn = self.talk.parts[&self.part].get(self.turn).cloned();
            self.turn += 1;
            let flags = &now.parish.story.flags;
            self.doing = match turn {
                None => Doing::Ends(LAST),
                Some(Turn::Goes(Goes { go, needs })) => {
                    if meets(&needs, flags) {
                        (self.part, self.turn) = (go, 0);
                    }
                    continue;
                }
                Some(Turn::Says(says)) => {
                    if !meets(&says.needs, flags) {
                        continue;
                    }
                    let Some(line) = line_of(&says, &self.cast, self.last) else {
                        continue;
                    };
                    self.holds(says.holds, &line);
                    Doing::Says(line)
                }
                Some(Turn::Asks(Asks { ask })) => {
                    let open = |it: &Choice| now.parish.can_choose(it);
                    let open: Vec<_> = ask.into_iter().filter(|it| open(it)).collect();
                    Doing::Asks { open, chosen: 0 }
                }
                Some(Turn::Waits(Waits {
                    wait,
                    shot,
                    who,
                    looks,
                })) => {
                    let of = who.and_then(|who| self.cast.iter().position(|(it, _)| *it == who));
                    let of = of.unwrap_or(1);
                    let with = if of == 0 { 1 } else { 0 };
                    if let Some(shot) = shot {
                        self.want = Some(Want { shot, of, with });
                    }
                    Doing::Waits {
                        left: wait,
                        looks: looks.map(|it| (of, it)),
                    }
                }
            };
            return;
        }
    }

    /// With this line he holds something out, or takes it away again as soon as
    /// they no longer speak with him.
    fn holds(&mut self, name: Option<String>, line: &Speaks) {
        if let Some(name) = name {
            self.held = Some(Held {
                who: line.who,
                name,
                up: true,
                at: None,
            });
        } else if let Some(it) = &mut self.held {
            it.up &= line.to == it.who;
        }
    }

    /// He says or does the one that he has chosen.
    fn chooses(&mut self, choice: Choice, now: &mut Now) {
        now.parish.decides(&choice);
        self.turn = 0;
        let part = choice.then.clone();
        match part {
            Some(part) => self.part = part,
            // What he says is the last word.
            None => self.turn = usize::MAX,
        }
        if choice.leaves {
            self.turn = usize::MAX;
        }
        let says = Says {
            who: self.name(0).to_owned(),
            say: choice.say,
            to: None,
            about: choice.about,
            shot: None,
            hand: None,
            holds: None,
            needs: vec![],
        };
        if says.say.starts_with('(') {
            self.after(now);
        } else if let Some(line) = line_of(&says, &self.cast, 1) {
            self.doing = Doing::Says(line);
        }
    }

    fn after(&mut self, now: &mut Now) {
        if self.turn == usize::MAX {
            self.doing = Doing::Ends(LAST);
        } else {
            self.next(now);
        }
    }

    /// The faces of all who take part, and where each of them stands.
    fn faces(&self, walks: &[Arc<Walk>], frames: &[Frame]) -> (Vec<Vec3>, Vec<Face>) {
        let of = |&(_, k): &(String, usize)| {
            let (walk, frame) = (&walks[k], &frames[k]);
            let hand = |i: usize| frame.joint(limb(i) + HAND).point(walk.right_arm()[2]);
            let face = Face {
                eyes: walk.gaze_of(frame),
                looks: walk.faces(frame),
                hands: hand(0),
                light: walk.light,
            };
            (frame.root, face)
        };
        self.cast.iter().map(of).unzip()
    }

    /// The picture for whoever begins to speak now, if it is another one. It
    /// comes nearer as they go on, and between them now and then shows both.
    fn cuts_to(&self, it: &Speaks) -> Option<Want> {
        let shown = self.take.as_ref().map(|(take, _)| take.want);
        let want = |shot| Want {
            shot,
            of: it.who,
            with: it.to,
        };
        if it.about.is_some() && it.shot != Some(Shot::Wide) {
            // Of whom he speaks is in the same picture.
            return Some(want(Shot::Both));
        }
        if let Some(shot) = it.shot {
            return Some(want(shot));
        }
        if self.count == 0 {
            // First one sees who is there.
            let long = it.line.seconds > 1.2 && !self.small;
            return Some(want(if long { Shot::Both } else { Shot::Over }));
        }
        let same = shown.is_some_and(|it2| {
            let both = matches!(it2.shot, Shot::Both | Shot::Wide);
            it2.of == it.who && !both || both && self.since < 2.6 && self.cast.len() == 2
        });
        if same && self.since < STARES {
            return None;
        }
        Some(want(match self.count % 7 {
            _ if self.small => Shot::Over,
            4 | 5 => Shot::Close,
            6 if self.cast.len() > 2 => Shot::Wide,
            _ => Shot::Over,
        }))
    }

    /// The middle between them, if there are more than two.
    fn middle(&self, frames: &[Frame]) -> Option<Vec2> {
        let rest = self
            .cast
            .iter()
            .skip(1)
            .map(|(_, k)| frames[*k].root.truncate());
        let sum = rest.sum::<Vec2>() + self.stands;
        (self.cast.len() > 2).then(|| sum / self.cast.len() as f32)
    }

    /// The other one has come on after the first word and stands right before
    /// him. No lens has room there, and nobody speaks like that.
    fn steps_back(&mut self, frames: &[Frame], floor: &Footing) {
        let other = frames[self.cast[1].1].root.truncate();
        if self.rides || self.cast.len() > 2 || self.stands.distance(other) > FITS[0] - 0.05 {
            return;
        }
        let away = (self.stands - other).normalize_or(-self.faces_to);
        let there = other + away * APART;
        if floor.clear(there) {
            (self.stands, self.faces_to) = (there, -away);
        }
    }

    /// He goes to his place in the ring of three first, and the picture stays
    /// behind him until then.
    fn steps_up(&mut self, him: Vec2, dt: f32) -> bool {
        let waits = self.count == 0
            && self.cast.len() > 2
            && !self.rides
            && self.clock < STEPS
            && him.distance(self.stands) > ARRIVED;
        self.clock += if waits { dt } else { 0. };
        waits
    }

    /// Time goes by in what they do. The picture that is wanted then is taken
    /// once everybody has his pose.
    fn goes_on(&mut self, dt: f32, now: &mut Now) {
        self.clock += dt;
        self.since += dt;
        let mut over = false;
        let mut doing = std::mem::replace(&mut self.doing, Doing::Next);
        match &mut doing {
            Doing::Next => over = true,
            Doing::Says(it) => {
                it.goes_on(dt, self.name(it.who));
                if !it.cut && it.at >= -LEADS {
                    it.cut = true;
                    self.want = self.cuts_to(it).or(self.want);
                }
                // While he goes on, one sees for a moment how the other takes
                // it.
                let seconds = it.line.seconds;
                let from = REACTS[0] * seconds;
                let alone = it.shot.is_none() && it.about.is_none();
                if seconds > LONG && alone && self.since > HOLDS {
                    let look = |shot, of, with| Some(Want { shot, of, with });
                    if it.heard == 0 && (from..from + 1.).contains(&it.at) {
                        it.heard = 1;
                        self.want = look(Shot::Heard, it.to, it.who);
                    } else if it.heard == 1 && it.at > from + REACTS[1] {
                        it.heard = 2;
                        self.want = look(Shot::Close, it.who, it.to);
                    }
                }
                over = it.at >= it.lasts();
                if over {
                    self.last = it.who;
                }
            }
            Doing::Asks { open, .. } => {
                // The other one waits for his answer.
                let shown = self.take.as_ref().map(|(take, _)| take.want);
                if shown.is_none_or(|it| it.of == 0) && self.since > 0.35 {
                    self.want = Some(Want {
                        shot: Shot::Over,
                        of: 1,
                        with: 0,
                    });
                }
                over = open.is_empty();
            }
            Doing::Waits { left, .. } => {
                *left -= dt;
                over = *left <= 0.;
            }
            Doing::Ends(left) => *left -= dt,
        }
        self.doing = doing;
        if over {
            self.after(now);
        }
    }

    fn is_over(&self) -> bool {
        matches!(self.doing, Doing::Ends(left) if left <= 0.)
    }

    /// X goes on to the next line or takes a choice, and the arrows and the
    /// walking keys go through the choices.
    fn press(&mut self, key: K, now: &mut Now) {
        match &mut self.doing {
            Doing::Asks { open, chosen } => {
                let count = open.len();
                let number = [K::Digit1, K::Digit2, K::Digit3, K::Digit4, K::Digit5];
                let direct = number
                    .iter()
                    .position(|it| *it == key)
                    .filter(|k| *k < count);
                match key {
                    K::ArrowUp | K::KeyW => *chosen = (*chosen + count - 1) % count.max(1),
                    K::ArrowDown | K::KeyS => *chosen = (*chosen + 1) % count.max(1),
                    _ if key == K::KeyX || key == K::Enter || direct.is_some() => {
                        let k = direct.unwrap_or(*chosen);
                        if let Some(choice) = open.get(k).cloned() {
                            self.chooses(choice, now);
                        }
                    }
                    _ => {}
                }
            }
            Doing::Says(it) if matches!(key, K::KeyX | K::Enter | K::Space) => {
                if it.at < 0. && it.cut {
                    return;
                }
                self.last = it.who;
                // The next one begins without another breath.
                self.after(now);
                if let Doing::Says(it) = &mut self.doing {
                    it.at = -LEADS;
                }
            }
            Doing::Waits { left, .. } if matches!(key, K::KeyX | K::Enter) => *left = 0.,
            _ => {}
        }
    }

    /// To whom somebody speaks or listens.
    fn minds(&self, k: usize) -> usize {
        match &self.doing {
            Doing::Says(says) if says.who == k => says.to,
            Doing::Says(says) => says.who,
            _ if self.last == k => usize::from(k == 0),
            _ => self.last,
        }
    }

    /// The side that each of them has before him.
    fn fronts(&mut self, frames: &[Frame], middle: Vec2) -> Vec<Vec2> {
        let at = |k: usize| match k {
            0 => self.stands,
            _ => frames[self.cast[k].1].root.truncate(),
        };
        let fronts: Vec<_> = (0..self.cast.len())
            .map(|k| {
                let to = |p: Vec2| (p - at(k)).normalize_or(self.faces_to);
                front(self.manners[k].front, to(middle), to(at(self.minds(k))))
            })
            .collect();
        for (it, front) in self.manners.iter_mut().zip(&fronts) {
            it.front = Some(*front);
        }
        fronts
    }

    /// What everybody does with head, mouth and hands.
    fn moves(&mut self, walks: &[Arc<Walk>], frames: &mut [Frame], now: &Now) {
        let (_, faces) = self.faces(walks, frames);
        let says = match &self.doing {
            Doing::Says(it) => Some(it),
            _ => None,
        };
        let averts = match self.doing {
            Doing::Waits { looks, .. } => looks,
            _ => None,
        };
        // Whoever goes with a load or a torch keeps his hands to himself.
        let free = [now.at_peace() && now.parish.man.shoulder.is_none(), true];
        for (k, (_, body)) in self.cast.iter().enumerate() {
            let whom = self.minds(k);
            let it = &mut self.manners[k];
            let speaks = says.filter(|says| says.who == k && says.at > 0.);
            let mut looks = faces[whom].eyes;
            let own = faces[k].eyes;
            let way = (looks - own).normalize_or(Vec3::Y);
            let aside = way.cross(Vec3::Z).normalize_or(Vec3::X);
            // Nobody looks into the eyes of the other one all the time. When
            // he thinks of a long answer he looks down for a moment, and now
            // and then a little past him, each time to another side.
            let beats = (self.clock + 3.1 * k as f32) / 7.3 + 0.37 * k as f32;
            let to = |n: u32| {
                if (n + k as u32).is_multiple_of(2) {
                    1.
                } else {
                    -1.
                }
            };
            if speaks.is_some_and(|it| it.line.seconds > 3.6 && it.at < 0.6) {
                looks += aside * 0.05 * to(self.count as u32) - Vec3::Z * 0.20;
            } else if beats.fract() > 0.93 {
                looks += aside * 0.09 * to(beats as u32) - Vec3::Z * 0.07;
            }
            match averts {
                Some((of, Looks::Away)) if of == k => {
                    let side = 3. * to(self.count as u32);
                    looks = own + way * 8. + aside * side - Vec3::Z * 0.6;
                }
                Some((of, Looks::Down)) if of == k => looks = own + way * 0.7 - Vec3::Z * 0.8,
                _ => {}
            }
            if it.share <= 0. {
                it.looks = looks;
            }
            let goes = |tau: f32| -(-now.dt / tau).exp_m1();
            it.looks = it.looks.lerp(looks, goes(0.16));
            it.share = (it.share + now.dt / HEAD_GOES).min(1.);
            // His hand comes up with the first word and goes down with the
            // last one.
            let wants = speaks.filter(|says| says.at < says.line.seconds - 0.3);
            let holds = self.held.as_ref().is_some_and(|it| it.who == k && it.up);
            let wants = if holds {
                Some(Gesture::Holds)
            } else {
                wants.and_then(|says| says.hand)
            };
            let wants = wants.filter(|_| free[k.min(1)]);
            match (it.hand, wants) {
                (_, Some(hand)) if it.hand.is_none() || it.raised <= 0. => it.hand = Some(hand),
                (None, _) => {}
                _ => {}
            }
            let up = wants.is_some() && it.hand == wants;
            let step = now.dt / HAND_GOES;
            it.raised = (it.raised + if up { step } else { -step }).clamp(0., 1.);
            if it.raised <= 0. && wants.is_none() {
                it.hand = None;
            }
            // Whoever listens nods at the end of what he has heard.
            it.nodded += now.dt;
            let hears = says.filter(|says| says.who != k && says.to == k);
            let end = hears.is_some_and(|says| {
                let left = says.line.seconds - says.at;
                (0.0..0.2).contains(&left) && says.line.seconds > 1.6
            });
            if end && it.nodded > 3.5 {
                it.nodded = 0.;
            }
            let t = it.nodded / 0.7;
            it.nod = if t < 1. {
                0.055 * (std::f32::consts::PI * t).sin().powi(2)
            } else {
                0.
            };
            let how = Speaking {
                mouth: speaks.map_or(Default::default(), |says| says.line.mouth(says.at)),
                beat: speaks.map_or(0., |says| says.line.beat(says.at)),
                nod: it.nod,
                shake: 0.,
                lean: 0.,
                looks: Some((it.looks, it.share)),
                hands: [it.hand.map(|hand| (hand, it.raised)), None],
            };
            let time = f64::from(frames[*body].time);
            walks[*body].speaks(&mut frames[*body], &how, time);
            let has = it.hand == Some(Gesture::Holds);
            if let Some(held) = self.held.as_mut().filter(|held| held.who == k) {
                held.at = has.then(|| {
                    let down = Mat4::from_translation(-BELOW * Vec3::Z);
                    walks[*body].in_his_fist(&frames[*body]) * down
                });
            }
        }
    }

    /// The lens for this picture, and whether it has gone somewhere else.
    fn films(&mut self, walks: &[Arc<Walk>], frames: &[Frame], now: &Now) -> Option<(Seen, bool)> {
        let (roots, faces) = self.faces(walks, frames);
        self.mouths = faces.iter().map(|it| it.eyes - MOUTH * Vec3::Z).collect();
        let all = self.follows.step(&roots, &faces, now.dt);
        let near = |frame: &Frame| {
            let at = |joint, up| frame.joint(joint).point(Vec3::Z * up);
            [at(HEAD, 1.62), at(PELVIS, 0.95)]
        };
        let part = |k: usize| self.cast.iter().any(|(_, it)| *it == k);
        let others: Vec<_> = (frames.iter().enumerate())
            .filter(|(k, it)| !part(*k) && it.root.distance(roots[0]) < 9.)
            .map(|(_, it)| near(it))
            .collect();
        let room = *(self.room)
            .get_or_insert_with(|| shots::side(now.floor, &others, &faces, now.lens.eye));
        let mut cut = false;
        if let Some(want) = self.want.take() {
            let set = |all| Set {
                floor: now.floor,
                others: &others,
                all,
                room,
            };
            let last = self.take.as_ref().map(|(take, seen)| (take, seen));
            let stays = last.filter(|_| self.since < STARES);
            if let Some(same) = stays.and_then(|last| set(&all[..]).keeps(want, last)) {
                self.take = Some(same);
            } else if let Some((take, seen)) = set(&faces[..]).find(want, last) {
                if faces.len() > 2 && matches!(take.want.shot, Shot::Both | Shot::Wide) {
                    // Everybody has a place in the picture now, and keeps it.
                    self.room = Some(shots::room(&faces, seen.camera.eye));
                }
                self.follows.cut();
                (self.since, self.focus) = (0., seen.focus);
                self.count += 1;
                self.take = Some((take, seen));
                cut = true;
            }
        }
        let (take, _) = self.take?;
        let all = if cut { &faces } else { &all };
        let mut seen = take.seen(all)?;
        // Somebody has gone out of a picture that is to show both of them, or
        // the lens has gone behind a wall with them.
        let both = matches!(take.want.shot, Shot::Both | Shot::Wide);
        if self.since > 0.4
            && (both && !shots::shows(&seen, all)
                || !shots::free(now.floor, &seen, all[take.want.of].eyes))
        {
            self.want = Some(take.want);
        }
        // With both of them in the picture the focus goes over to whoever
        // speaks.
        let speaker = match &self.doing {
            Doing::Says(it) if it.at > -LEADS => Some(it.who),
            _ => None,
        };
        let sharp = match take.want.shot {
            Shot::Both | Shot::Wide => speaker.map(|k| all[k].eyes.distance(seen.camera.eye)),
            _ => None,
        };
        let goal = sharp.unwrap_or(seen.focus);
        self.focus += (goal - self.focus) * -(-3. * now.dt / FOCUS_GOES).exp_m1();
        seen.focus = self.focus;
        let seen = shots::breathes(seen, self.clock);
        self.take = Some((take, seen));
        Some((seen, cut))
    }
}

impl Speech {
    pub fn settle(&mut self, walks: Vec<Arc<Walk>>) {
        // Now, and not in the first picture of a talk.
        LazyLock::force(&VOICES);
        *self = Self {
            walks,
            ..Self::default()
        };
    }

    /// Whether they speak with each other now.
    pub fn is_on(&self) -> bool {
        self.on.is_some()
    }

    /// Where he stands while he speaks, and whom he faces.
    pub fn way(&self) -> Option<Way> {
        // Whoever sits on a horse stays there.
        let it = self.on.as_ref().filter(|it| !it.rides)?;
        Some(Way {
            to: it.stands,
            front: Some(it.faces_to),
        })
    }

    /// The lens is before them and no longer behind him.
    pub fn is_filmed(&self) -> bool {
        self.on.as_ref().is_some_and(|it| it.take.is_some())
    }

    /// The face that the picture shows, if it shows only one.
    pub fn face(&self) -> Option<Vec3> {
        let it = self.on.as_ref()?;
        let (take, seen) = it.take.as_ref()?;
        let one = !matches!(take.want.shot, Shot::Both | Shot::Wide);
        one.then(|| seen.camera.eye + seen.focus * seen.at)
    }

    /// The lens has just gone to another place. Once.
    pub fn cut(&mut self) -> bool {
        std::mem::take(&mut self.cut)
    }

    /// What is to be read now: who speaks, his line or the choices, and which
    /// of them he has before him.
    pub fn page(&self) -> Option<(&'static str, u8)> {
        let it = self.on.as_ref()?;
        match &it.doing {
            Doing::Says(says) if says.at > -0.06 => {
                let name = known(it.name(says.who));
                Some((legend::kept(format!("{name}\n{}", says.text)), 0))
            }
            Doing::Asks { open, chosen } => {
                let all: Vec<_> = open.iter().map(|it| it.say.as_str()).collect();
                Some((
                    legend::kept(format!("\n\n{}", all.join("\n"))),
                    *chosen as u8,
                ))
            }
            _ => None,
        }
    }

    /// Who is to be heard now.
    pub fn says(&self) -> Option<Speaker> {
        let it = self.on.as_ref()?;
        let Doing::Says(says) = &it.doing else {
            return None;
        };
        let said = says.said.as_ref().ok()?.clone()?;
        let speaks = (0.0..said.seconds()).contains(&says.at);
        let mouth = *it.mouths.get(says.who).filter(|_| speaks)?;
        let lens = it.take.as_ref().map(|(_, seen)| {
            let ahead = seen.camera.forward;
            let right = Vec2::new(ahead.y, -ahead.x).normalize_or_zero();
            (seen.camera.eye, right)
        });
        let at = says.at;
        Some(Speaker {
            said,
            at,
            mouth,
            lens,
        })
    }

    /// Whether this key means something while they speak.
    pub fn answers(key: K) -> bool {
        matches!(
            key,
            K::KeyX
                | K::Enter
                | K::Space
                | K::ArrowUp
                | K::ArrowDown
                | K::KeyW
                | K::KeyS
                | K::KeyN
                | K::Digit1
                | K::Digit2
                | K::Digit3
                | K::Digit4
                | K::Digit5
        )
    }

    /// He begins to speak with somebody.
    fn begins(&mut self, opens: Opens, now: &mut Now) {
        let number = |who: &String| now.cast.iter().position(|it| it == who);
        let mut cast = vec![(now.parish.story.who.clone(), 0)];
        for who in opens.talk.cast() {
            // Without everybody who belongs to it, it has to wait.
            let Some(k) = number(who).filter(|k| *k < self.walks.len()) else {
                return;
            };
            cast.push((who.clone(), k));
        }
        let him = now.view.eye.truncate();
        let Some(other) = now.parish.folk.get(&opens.talk.with) else {
            return;
        };
        let at = Vec2::from(other.at);
        let around = opens.talk.near.unwrap_or(NEAR);
        for who in &opens.talk.may {
            let there = now.parish.folk.get(who).filter(|it| it.awake());
            let there = there.is_some_and(|it| Vec2::from(it.at).distance(at) < around);
            let there = there && !now.parish.is_dead(who);
            let k = number(who).filter(|k| there && *k < self.walks.len());
            cast.extend(k.map(|k| (who.clone(), k)));
        }
        let away = (him - at).normalize_or(-now.view.forward.truncate());
        let far = him.distance(at);
        let most = calls(&opens.talk).map_or(FITS[1], |far| far + 0.3);
        let there = if (FITS[0]..most).contains(&far) {
            him
        } else {
            at + away * APART
        };
        let there = if now.floor.clear(there) { there } else { him };
        let rest = cast.iter().skip(2);
        let rest = rest.filter_map(|(who, _)| Some(Vec2::from(now.parish.folk.get(who)?.at)));
        let rest: Vec<_> = rest.collect();
        let there = if opens.seated || now.parish.mounted.is_some() {
            there
        } else {
            shots::stands(there, at, &rest, |p| now.floor.clear(p))
        };
        // The others have to be there already.
        let near = |(who, _): &(String, usize)| {
            let it = now.parish.folk.get(who);
            it.is_some_and(|it| Vec2::from(it.at).distance(at) < around)
        };
        if !opens.seated && !cast.iter().skip(1).all(near) {
            return;
        }
        let part = if opens.small {
            START.to_owned()
        } else {
            opens.talk.begins_in(&now.parish.story).to_owned()
        };
        let manners = vec![
            Manner {
                nodded: 9.,
                ..Manner::default()
            };
            cast.len()
        ];
        for who in &self.sent {
            now.parish.errands.remove(who);
        }
        self.sent.clear();
        let mut scene = Scene {
            talk: opens.talk,
            small: opens.small,
            tall: (cast.iter()).map(|(_, k)| self.walks[*k].stature).collect(),
            mouths: vec![],
            cast,
            part,
            turn: 0,
            doing: Doing::Next,
            stands: there,
            faces_to: (at - there).normalize_or(-away),
            rides: opens.seated || now.parish.mounted.is_some(),
            seated: opens.seated,
            room: None,
            want: None,
            take: None,
            focus: 1.5,
            since: 9.,
            clock: 0.,
            count: 0,
            follows: Follows::default(),
            manners,
            held: None,
            last: 0,
        };
        scene.next(now);
        if let Doing::Says(it) = &mut scene.doing {
            it.at = -LEADS;
        }
        self.on = Some(scene);
    }

    /// It is over, to its end or before.
    fn ends(&mut self, whole: bool, now: &mut Now) {
        let Some(it) = self.on.take() else {
            return;
        };
        if !it.small {
            if whole {
                now.parish.has_had(&it.talk.id);
                if let Some(hint) = &it.talk.hint {
                    *now.cue = Some((legend::kept(hint.clone()), HINTS));
                }
            } else {
                now.parish.story.left.insert(it.talk.id.clone(), it.part);
            }
        }
        (self.rests, self.cut) = (RESTS, true);
        self.unseen.clear();
    }

    /// Something else is more important than what they have to say.
    fn breaks_off(&self, now: &Now) -> bool {
        let Some(it) = &self.on else {
            return false;
        };
        let him = now.view.eye.truncate();
        let gone = |(who, _): &(String, usize)| {
            let other = now.parish.folk.get(who);
            let most = PARTS + it.talk.near.map_or(0., |near| near - NEAR);
            let far = other.is_none_or(|it| Vec2::from(it.at).distance(him) > most);
            // Whoever only listens may stand where he likes.
            let far = far && !it.seated && !it.talk.may.contains(who);
            far || now.parish.is_dead(who) || now.parish.hidden.contains(who)
        };
        now.fights()
            || now.parish.asked.is_some()
            || now.parish.is_held()
            || now.parish.led.is_some()
            || now.passage.is_some()
            || it.cast.iter().skip(1).any(gone)
    }

    /// Whom the story needs stands where it wants him, and comes to him with
    /// what he has to say.
    fn sends(&mut self, now: &mut Now) -> Option<Arc<Talk>> {
        self.rests -= now.dt;
        let him = now.view.eye.truncate();
        // Whom the law needs has no time for this, nor whoever is led away or
        // has to answer somebody.
        let parish = &now.parish;
        let bound = parish.asked.is_some() || parish.is_held() || parish.led.is_some();
        // What comes of a bout that they have agreed on comes after it.
        let bound = bound || parish.story.bout.is_some();
        let calm = now.at_peace() && !parish.is_accused() && !bound && now.passage.is_none();
        let free = calm && now.parish.mounted.is_none();
        let mut sent = vec![];
        let mut begins = None;
        let due: Vec<_> = now.parish.who_is_due().collect();
        for talk in due {
            let gone = |who: &String| {
                // Whoever drives today has no time for it until he is back.
                let parish = &now.parish;
                let drives = parish.is_on_the_road(who) && !parish.waits_with_his_cart(who);
                !now.cast.contains(who) || drives
            };
            if talk.cast().any(gone) {
                continue;
            }
            for (who, [at, to]) in talk.stands.iter().filter(|_| calm) {
                let at = Vec2::from(*at);
                let looks = Vec2::from(*to);
                let post = Stand {
                    faces: (looks - at).into(),
                    looks: looks.extend(now.floor.ground_height(looks) + FACE).into(),
                    busy: false,
                    touches: false,
                    sits: false,
                };
                let errand = Errand {
                    to: at.into(),
                    near: 0.,
                    pace: PACE,
                    post: Some(post),
                };
                now.parish.errands.insert(who.clone(), errand);
                sent.push(who.clone());
            }
            let reach = talk.calls.or(talk.comes);
            let Some(reach) = reach.filter(|_| free && self.rests <= 0.) else {
                continue;
            };
            let Some(other) = now.parish.folk.get(&talk.with).filter(|it| it.awake()) else {
                continue;
            };
            let at = Vec2::from(other.at);
            let far = at.distance(him);
            let high = |p: Vec2| p.extend(now.floor.ground_height(p) + FACE);
            if far > reach || !now.floor.in_sight(high(at), now.view.eye) {
                continue;
            }
            let all = |who: &String| {
                let it = now.parish.folk.get(who);
                let most = talk.near.unwrap_or(NEAR);
                it.is_some_and(|it| Vec2::from(it.at).distance(at) < most)
            };
            // Whoever speaks from a place has to be there first.
            let place = talk.stands.get(&talk.with).filter(|_| talk.calls.is_some());
            let there = place.is_none_or(|[it, _]| at.distance(Vec2::from(*it)) < 0.4);
            // In a small house he can be in the way himself.
            let near = far < calls(talk).unwrap_or(BEGINS);
            self.waited = if near && !there {
                self.waited + now.dt
            } else {
                0.
            };
            if near && (there || self.waited > WAITS) && talk.cast().all(all) {
                begins = Some(Arc::new(talk.clone()));
                break;
            }
            // He does not leave behind those who belong to it.
            let leaves = |who: &String| {
                let it = now.parish.folk.get(who);
                let most = talk.near.unwrap_or(NEAR);
                it.is_none_or(|it| Vec2::from(it.at).distance(him) > most)
            };
            if talk.calls.is_some() || talk.others.iter().any(leaves) {
                continue;
            }
            let errand = Errand {
                to: him.into(),
                near: COMES,
                pace: PACE,
                post: None,
            };
            now.parish.errands.insert(talk.with.clone(), errand);
            sent.push(talk.with.clone());
        }
        for who in std::mem::take(&mut self.sent) {
            if !sent.contains(&who) {
                now.parish.errands.remove(&who);
            }
        }
        self.sent = sent;
        begins
    }
}

/// So far away he already speaks to him, if he does not have to come up first.
fn calls(talk: &Talk) -> Option<f32> {
    let among = (!talk.others.is_empty()).then_some(AMONG);
    talk.calls.or(among)
}

/// How high above the ground a face is, roughly.
const FACE: f32 = 1.5;

/// Under which name his lines stand.
fn known(who: &str) -> &'static str {
    if who == PLAYER {
        // He has the name of others too, but he is the one whom one plays.
        return "William";
    }
    parish::PEOPLE.get(who).map_or("Somebody", |it| it.known())
}

impl System for Speech {
    fn waits(&self, _: Bound) -> bool {
        true
    }

    fn press(&mut self, key: K, now: &mut Now) -> Result<bool> {
        let Some(scene) = &mut self.on else {
            return Ok(false);
        };
        if key == K::KeyN {
            self.ends(false, now);
            return Ok(true);
        }
        scene.press(key, now);
        Ok(true)
    }

    fn keeps_him(&self) -> bool {
        self.on.is_some()
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        if self.on.is_none() {
            let begins = self.sends(now).map(|talk| Opens {
                talk,
                small: false,
                seated: false,
            });
            if let Some(opens) = now.opens.take().or(begins) {
                self.begins(opens, now);
            }
        }
        now.opens.take();
        if self.breaks_off(now) {
            self.ends(false, now);
        }
        // What they have agreed to fight with is in their hands before the lens
        // leaves them.
        if self.on.as_ref().is_some_and(Scene::is_over) && !fight::Fight::hands_out(now) {
            self.ends(true, now);
        }
        now.parish.speaks = self.on.is_some();
        let Some(scene) = &mut self.on else {
            return Ok(());
        };
        let him = now.view.eye.truncate();
        // Two people turn to each other, and three to the middle between them or
        // to whoever speaks with them beside them.
        if let Some(middle) = scene.middle(frames) {
            let fronts = scene.fronts(frames, middle);
            for ((who, k), front) in scene.cast.iter().zip(&fronts).skip(1) {
                let at = frames[*k].root.truncate();
                now.parish.call(who, at + 2. * *front, MINDS);
            }
            if !scene.rides {
                scene.faces_to = fronts[0];
            }
        } else {
            for (who, _) in scene.cast.iter().skip(1) {
                now.parish.call(who, him, MINDS);
            }
        }
        scene.steps_back(frames, now.floor);
        if scene.steps_up(him, now.dt) {
            return Ok(());
        }
        scene.goes_on(now.dt, now);
        scene.moves(&self.walks, frames, now);
        if let Some((seen, cut)) = scene.films(&self.walks, frames, now) {
            now.lens = seen.camera;
            self.cut |= cut;
            self.unseen = (1..frames.len())
                .filter(|k| !scene.cast.iter().any(|(_, it)| it == k))
                .filter(|k| {
                    let root = frames[*k].root + Vec3::Z * 1.3;
                    root.distance(seen.camera.eye) < 0.85
                })
                .collect();
        }
        Ok(())
    }

    fn show(&self, _: &Parish, objects: &mut Objects, pose: &mut Pose) {
        if let Some(Held { name, at, .. }) = self.on.as_ref().and_then(|it| it.held.as_ref())
            && let Some(at) = at
        {
            objects.put(name, ("speech", 0), *at);
        }
        let taken = self.on.as_ref().and_then(|it| it.take.as_ref());
        let Some((_, seen)) = taken else {
            return;
        };
        pose.unseen.extend(&self.unseen);
        let through = match self.soft {
            Soft::Drawn => 0.,
            Soft::Rays => 1.,
            Soft::Sharp => return,
        };
        pose.focus = Some([seen.opening, seen.focus, through]);
    }
}
