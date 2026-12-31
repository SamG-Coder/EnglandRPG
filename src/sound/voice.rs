//! Somebody speaks and can be heard. The line lies in the bank as somebody else
//! has said it (voice/bank.rs). A thread of its own makes his voice of it before
//! it is needed (voice/turn.rs), and the mixer plays it from where he stands.
//! Without a recording there is nothing to hear, and all goes on as before.
use super::{
    Ear,
    mix::{SCALE, pan, pcm, smoothing},
};
use glam::{Vec2, Vec3};
use std::{
    collections::{BTreeMap, HashMap},
    path::PathBuf,
    sync::{
        Arc, Mutex,
        atomic::{AtomicU32, Ordering},
        mpsc::{self, Sender},
    },
    thread,
};

mod bank;
pub mod turn;
mod who;
use bank::Bank;
pub use who::{Soul, Throat, casts, grown};

/// The file beside the game, and where else it may be.
const FILE: &str = "voices.bank";
const ELSEWHERE: &str = "ENGLANDRPG_VOICES";
/// So many lines are kept. A talk has two of them ahead, and all the answers.
const KEPT: usize = 32;

/// How loud somebody is who speaks right before him, and up to how near.
const LEVEL: f32 = 0.62;
const NEAR: f32 = 1.4;
/// Nobody is heard with one ear alone. The picture of a talk leaps from one side
/// to the other, and his voice does it only a little.
const WIDE: f32 = 0.6;
const FILMED: f32 = 0.25;
/// If a voice and its mouth are so many seconds apart, it leaps after him.
const OFF: f64 = 0.15;
/// Seconds in which a voice comes and goes.
const FADES: f32 = 0.025;

/// A line in his voice, ready to be heard.
pub struct Said {
    /// No other line has this number.
    id: u32,
    line: turn::Turned,
}

impl Said {
    fn new(line: turn::Turned) -> Self {
        static LAST: AtomicU32 = AtomicU32::new(0);
        Self {
            id: LAST.fetch_add(1, Ordering::Relaxed),
            line,
        }
    }

    pub fn seconds(&self) -> f32 {
        self.line.seconds()
    }

    /// How far his mouth is open, up to one.
    pub fn open(&self, seconds: f32) -> f32 {
        turn::at(&self.line.open, seconds)
    }

    /// When he stresses a word.
    pub fn beats(&self) -> &[f32] {
        &self.line.beats
    }
}

type Key = (String, String);

/// Every line that has been asked for, whether or not there is one.
#[derive(Default)]
struct Shelf {
    lines: HashMap<Key, Option<Option<Arc<Said>>>>,
    order: Vec<Key>,
}

struct Order {
    key: Key,
    throat: Throat,
}

/// Where voices are made. Every line is asked for before it is needed.
pub struct Voices {
    maker: Option<Sender<Order>>,
    shelf: Arc<Mutex<Shelf>>,
    throats: BTreeMap<String, Throat>,
}

impl Voices {
    /// Those of the game, for all of these people.
    pub fn of<'a>(people: impl Iterator<Item = Soul<'a>>) -> Self {
        let elsewhere = std::env::var_os(ELSEWHERE).map(PathBuf::from);
        let beside = || Some(std::env::current_exe().ok()?.with_file_name(FILE));
        let bank = elsewhere.or_else(beside).and_then(|path| {
            Bank::open(&path).unwrap_or_else(|reason| {
                eprintln!("Nobody has a voice: {reason:#}");
                None
            })
        });
        Self::with(bank, people)
    }

    fn with<'a>(bank: Option<Bank>, people: impl Iterator<Item = Soul<'a>>) -> Self {
        let shelf = Arc::new(Mutex::new(Shelf::default()));
        let maker = bank.and_then(|bank| {
            println!("Voices  {} recorded lines", bank.count());
            let (maker, orders) = mpsc::channel::<Order>();
            let shelf = shelf.clone();
            let makes = move || {
                for order in orders {
                    let said = makes(&bank, &order).unwrap_or_else(|reason| {
                        eprintln!("A line without a voice: {reason:#}");
                        None
                    });
                    (shelf.lock().unwrap().lines).insert(order.key, Some(said.map(Arc::new)));
                }
            };
            let thread = thread::Builder::new().name("voices".into());
            thread.spawn(makes).ok().map(|_| maker)
        });
        Self {
            throats: if maker.is_some() {
                casts(people)
            } else {
                BTreeMap::new()
            },
            maker,
            shelf,
        }
    }

    /// He is going to say this. `stature` is by how many metres he is taller
    /// than others.
    pub fn ask(&self, who: &str, stature: f32, text: &str) {
        let (Some(maker), Some(throat)) = (&self.maker, self.throats.get(who)) else {
            return;
        };
        let key = (who.to_owned(), text.to_owned());
        let mut shelf = self.shelf.lock().unwrap();
        if shelf.lines.contains_key(&key) {
            return;
        }
        shelf.lines.insert(key.clone(), None);
        shelf.order.push(key.clone());
        if shelf.order.len() > KEPT {
            let old = shelf.order.remove(0);
            shelf.lines.remove(&old);
        }
        let throat = grown(*throat, stature);
        let _ = maker.send(Order { key, throat });
    }

    /// The line in his voice. An error means that it is still being made, and
    /// nothing that nobody has recorded it.
    pub fn line(&self, who: &str, text: &str) -> Result<Option<Arc<Said>>, NotYet> {
        if self.maker.is_none() || !self.throats.contains_key(who) {
            return Ok(None);
        }
        let shelf = self.shelf.lock().unwrap();
        match shelf.lines.get(&(who.to_owned(), text.to_owned())) {
            Some(Some(done)) => Ok(done.clone()),
            Some(None) => Err(NotYet),
            None => Ok(None),
        }
    }
}

/// A line is still being made.
#[derive(Clone, Copy, Debug)]
pub struct NotYet;

fn makes(bank: &Bank, order: &Order) -> anyhow::Result<Option<Said>> {
    let line = bank.line(&order.key.1, &order.throat.from)?;
    Ok(line.map(|(x, hz)| Said::new(turn::turn(&x, hz, &order.throat.how))))
}

/// Somebody speaks now.
#[derive(Clone)]
pub struct Speaker {
    pub said: Arc<Said>,
    /// Seconds since his first word.
    pub at: f32,
    pub mouth: Vec3,
    /// Where the picture is taken from while they speak, and what lies to the
    /// right there. Otherwise he is heard from where the player stands.
    pub lens: Option<(Vec3, Vec2)>,
}

/// What of it goes to the mixer with each picture.
#[derive(Clone, Copy)]
pub(super) struct Mouth {
    line: u32,
    at: f64,
    gain: Vec2,
}

impl Speaker {
    pub(super) fn mouth(&self, ear: Ear) -> Mouth {
        let gain = match self.lens {
            // A film has everybody as loud as he is large, but only by half.
            Some((eye, right)) => {
                let (near, side) = from(self.mouth - eye, right);
                pan(side * FILMED) * near.sqrt()
            }
            None => {
                let (near, side) = from(self.mouth - ear.at, ear.right);
                pan(side * WIDE) * near
            }
        };
        Mouth {
            line: self.said.id,
            at: f64::from(self.at),
            gain: gain * LEVEL * SCALE,
        }
    }
}

/// How much of him is left so far away, and on which side he is.
fn from(way: Vec3, right: Vec2) -> (f32, f32) {
    let side = way.truncate().dot(right) / way.truncate().length().max(0.4);
    (NEAR / way.length().max(NEAR), side)
}

struct Playing {
    said: Arc<Said>,
    at: f64,
    /// How far it has come up, and what it goes to.
    up: f32,
    goal: f32,
    gain: Vec2,
    aim: Vec2,
    /// A line that has got away from its mouth goes on from here.
    leaps: Option<f64>,
}

/// The mixer's part of it: one line, and the end of the one before.
pub(super) struct Voice {
    now: Option<Playing>,
    old: Option<Playing>,
    stride: f64,
    fades: f32,
    response: f32,
    /// The game stands still.
    held: bool,
}

impl Voice {
    pub fn new(rate: u32) -> Self {
        Self {
            now: None,
            old: None,
            stride: turn::TO as f64 / f64::from(rate),
            fades: 1. / (FADES * rate as f32),
            response: smoothing(rate, 0.05),
            held: false,
        }
    }

    /// Somebody begins to speak. Gives back what is no longer heard, for nothing
    /// is freed here.
    pub fn begins(&mut self, said: Arc<Said>) -> Option<Arc<Said>> {
        let next = Playing {
            said,
            at: 0.,
            up: 0.,
            goal: 0.,
            gain: Vec2::ZERO,
            aim: Vec2::ZERO,
            leaps: None,
        };
        let mut before = self.now.replace(next);
        if let Some(before) = &mut before {
            before.goal = 0.;
        }
        std::mem::replace(&mut self.old, before).map(|it| it.said)
    }

    pub fn update(&mut self, mouth: Option<Mouth>) {
        self.held = false;
        let Some(it) = &mut self.now else {
            return;
        };
        let own = mouth.filter(|mouth| mouth.line == it.said.id);
        let Some(mouth) = own else {
            it.goal = 0.;
            return;
        };
        if it.goal == 0. {
            // He has only just begun, and his voice begins where he is.
            (it.at, it.gain) = (mouth.at * turn::TO as f64, mouth.gain);
        } else if (mouth.at - it.at / turn::TO as f64).abs() > OFF {
            it.leaps = Some(mouth.at * turn::TO as f64);
        }
        (it.goal, it.aim) = (1., mouth.gain);
    }

    /// Until the next update nothing goes on.
    pub fn holds(&mut self) {
        self.held = true;
    }

    /// Whether anybody speaks.
    pub fn is_heard(&self) -> bool {
        self.now.as_ref().is_some_and(|it| it.goal > 0.)
    }

    pub fn ended(&mut self) -> Option<Arc<Said>> {
        let over = |it: &mut Playing| it.goal == 0. && it.up <= 0. && it.at > 0.;
        let it = self.old.take_if(|it| it.up <= 0.);
        it.or_else(|| self.now.take_if(over)).map(|it| it.said)
    }

    #[inline]
    pub fn sample(&mut self) -> Vec2 {
        let mut sum = Vec2::ZERO;
        for it in [&mut self.now, &mut self.old].into_iter().flatten() {
            let goes = if self.held || it.leaps.is_some() {
                0.
            } else {
                it.goal
            };
            it.up += (goes - it.up).clamp(-self.fades, self.fades);
            if it.up <= 0. {
                if let Some(at) = it.leaps.take_if(|_| !self.held) {
                    it.at = at;
                }
                continue;
            }
            // It goes over to where he is now.
            it.gain += (it.aim - it.gain) * self.response;
            let line = &it.said.line.pcm;
            if it.at + 1. < line.len() as f64 - 1. {
                sum += it.gain * (it.up * read(line, it.at));
                it.at += self.stride;
            }
        }
        sum
    }
}

/// One sample between two, far into a long line.
#[inline]
fn read(line: &[i16], at: f64) -> f32 {
    let k = at as usize;
    pcm(&line[k..], (at - k as f64) as f32)
}

#[cfg(test)]
mod tests {
    use super::*;

    const RATE: u32 = 48_000;

    fn said(seconds: f32) -> Arc<Said> {
        let pcm = vec![8000; (seconds * turn::TO as f32) as usize];
        Arc::new(Said::new(turn::Turned {
            pcm,
            ..turn::Turned::default()
        }))
    }

    fn speaks(voice: &mut Voice, it: &Speaker, seconds: f32) -> Vec2 {
        let mut last = Vec2::ZERO;
        let count = (seconds * 100.) as usize;
        for i in 0..count {
            let at = it.at + i as f32 * 0.01;
            let now = Speaker { at, ..it.clone() };
            voice.update(Some(now.mouth(Ear {
                at: Vec3::ZERO,
                right: Vec2::X,
            })));
            for _ in 0..RATE / 100 {
                last = voice.sample();
            }
        }
        last
    }

    #[test]
    fn whoever_speaks_is_heard_from_where_he_stands() {
        let at = |mouth: Vec3| {
            let mut voice = Voice::new(RATE);
            let it = Speaker {
                said: said(1.),
                at: 0.,
                mouth,
                lens: None,
            };
            assert!(voice.begins(it.said.clone()).is_none());
            speaks(&mut voice, &it, 0.5)
        };
        let near = at(Vec3::new(0., 1.2, 0.));
        assert!(near.x > 0.1 && (near.x - near.y).abs() < 1e-3);
        let far = at(Vec3::new(0., 7., 0.));
        assert!((far.x / near.x - 0.2).abs() < 0.02, "{far}");
        let right = at(Vec3::new(1.2, 0.3, 0.));
        assert!(right.y > 1.4 * right.x && right.x > 0.05, "{right}");
    }

    #[test]
    fn a_line_ends_waits_while_the_game_stands_still_and_goes_back() {
        let mut voice = Voice::new(RATE);
        let it = Speaker {
            said: said(2.),
            at: 0.,
            mouth: Vec3::Y,
            lens: None,
        };
        voice.begins(it.said.clone());
        speaks(&mut voice, &it, 0.5);
        let place = |voice: &Voice| voice.now.as_ref().unwrap().at / turn::TO as f64;
        assert!((place(&voice) - 0.5).abs() < 0.02);
        voice.holds();
        (0..RATE).for_each(|_| {
            voice.sample();
        });
        assert!(place(&voice) < 0.56 && voice.sample() == Vec2::ZERO);
        // He goes on far later in the line than it is.
        let later = Speaker { at: 1.2, ..it };
        speaks(&mut voice, &later, 0.2);
        assert!((place(&voice) - 1.4).abs() < 0.06, "{}", place(&voice));
        assert!(voice.is_heard() && voice.ended().is_none());
        voice.update(None);
        (0..RATE / 10).for_each(|_| {
            voice.sample();
        });
        assert!(voice.ended().is_some() && voice.now.is_none());
    }

    #[test]
    fn without_recordings_nobody_waits_for_a_voice() {
        let soul = Soul {
            id: "alan",
            man: true,
            age: 20,
            house: None,
        };
        let voices = Voices::with(None, [soul].into_iter());
        voices.ask("alan", 0., "Fourpence will do.");
        assert!(voices.line("alan", "Fourpence will do.").unwrap().is_none());
    }

    fn everybody() -> impl Iterator<Item = Soul<'static>> {
        crate::parish::PEOPLE.values().map(|it| Soul {
            id: &it.id,
            man: it.is_man(),
            age: it.age,
            house: it.house.as_deref(),
        })
    }

    #[test]
    fn nobody_in_the_village_sounds_like_his_neighbour() {
        let throats = casts(everybody());
        assert_eq!(throats.len(), crate::parish::PEOPLE.len());
        let place = |house: &str| {
            let (row, n) = house.rsplit_once('-')?;
            Some((row.to_owned(), n.parse::<i32>().ok()?))
        };
        let homes = everybody().filter_map(|it| Some((it.id, it.age, place(it.house?)?)));
        let homes: Vec<_> = homes.collect();
        for (i, (a, old, (row, n))) in homes.iter().enumerate() {
            for (b, age, (other, k)) in &homes[..i] {
                if row == other && (n - k).abs() < 2 {
                    let far = who::apart(&throats[*a], &throats[*b]);
                    // There are many children, and their voices have little room.
                    let least = if old.min(age) < &15 { 0.4 } else { 1. };
                    assert!(far > least, "{a} and {b}: {far}");
                }
            }
        }
    }

    /// Lines as the game makes them, for whoever wants to hear them alone:
    /// ENGLANDRPG_SAY is a list of [who, metres taller, what, the file for it].
    #[test]
    #[ignore = "writes the lines of ENGLANDRPG_SAY out of the bank of ENGLANDRPG_VOICES"]
    fn says_what_is_asked_for() {
        let list = std::fs::read_to_string(std::env::var("ENGLANDRPG_SAY").unwrap()).unwrap();
        let list: Vec<(String, f32, String, String)> = serde_json::from_str(&list).unwrap();
        let voices = Voices::of(everybody());
        for (who, stature, say, file) in list {
            voices.ask(&who, stature, &say);
            let began = std::time::Instant::now();
            let said = loop {
                match voices.line(&who, &say) {
                    Ok(said) => break said,
                    Err(NotYet) => thread::sleep(std::time::Duration::from_millis(1)),
                }
            };
            let ms = began.elapsed().as_millis();
            let how = &voices.throats[&who];
            let Some(said) = said else {
                println!("{who} has no voice for: {say}");
                continue;
            };
            println!("{who} {:.2} s in {ms} ms, {how:?}", said.seconds());
            let spec = hound::WavSpec {
                channels: 1,
                sample_rate: turn::TO as u32,
                bits_per_sample: 16,
                sample_format: hound::SampleFormat::Int,
            };
            let mut to = hound::WavWriter::create(file, spec).unwrap();
            said.line
                .pcm
                .iter()
                .for_each(|v| to.write_sample(*v).unwrap());
            to.finalize().unwrap();
        }
    }
}
