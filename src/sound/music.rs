//! Music of the time, played by few hands. A piece begins when it suits what he
//! does, is heard to its end, and then it is quiet for minutes, or for less
//! where the story wants it. Only a fight takes over at once. The pieces are read beside the game, one at a time.
use super::mix::{SCALE, smoothing};
use anyhow::{Context, Result, ensure};
use glam::Vec2;
use lewton::inside_ogg::OggStreamReader;
use std::{io::Cursor, sync::Arc, thread};

/// What a piece may suit.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Mood {
    /// Nobody plays here.
    #[default]
    Quiet,
    Village,
    Road,
    Town,
    Highlands,
    Night,
    Fight,
}

struct Piece {
    moods: &'static [Mood],
    ogg: &'static [u8],
}

macro_rules! piece {
    ($name:literal, $($mood:ident),+) => {
        Piece {
            moods: &[$(Mood::$mood),+],
            ogg: include_bytes!(concat!("../../assets/audio/music/", $name, ".ogg")),
        }
    };
}

static PIECES: [Piece; 6] = [
    piece!("theme", Town, Village, Road),
    piece!("village", Village, Town),
    piece!("road", Road, Town),
    piece!("highlands", Highlands),
    piece!("night-danger", Night),
    piece!("fight", Fight),
];

/// Seconds of quiet between two pieces, and before the first one.
const RESTS: [f32; 2] = [170., 390.];
const FIRST: f32 = 3.;
/// Seconds that a fight is over before its music goes.
const AFTER: f32 = 5.;
/// Seconds in which music comes and goes, and in a fight.
const FADES: [f32; 2] = [5., 0.8];

/// Two channels of one piece at 48 kHz.
type Pcm = Arc<[i16]>;

fn read(ogg: &[u8]) -> Result<Pcm> {
    let mut file = OggStreamReader::new(Cursor::new(ogg))?;
    ensure!(
        file.ident_hdr.audio_sample_rate == super::bank::RATE && file.ident_hdr.audio_channels == 2,
        "expected 48 kHz stereo music"
    );
    let mut pcm = vec![];
    while let Some(packet) = file.read_dec_packet_itl()? {
        pcm.extend_from_slice(&packet);
    }
    Ok(pcm.into())
}

/// What the mixer is told.
pub(super) enum Order {
    /// A piece begins, over so many seconds, and goes round if it is for a fight.
    Play(Pcm, f32, bool),
    Fade(f32),
}

/// Chooses the pieces. It runs with the game and not with the sound.
pub(super) struct Score {
    mood: Mood,
    /// Which piece plays, how long it still does and whether it goes round.
    plays: Option<(usize, f32, bool)>,
    last: usize,
    wait: f32,
    calm: f32,
    noise: super::Noise,
    reads: Option<(usize, thread::JoinHandle<Result<Pcm>>)>,
}

impl Default for Score {
    fn default() -> Self {
        Self {
            mood: Mood::Quiet,
            plays: None,
            last: usize::MAX,
            wait: FIRST,
            calm: 0.,
            noise: super::Noise(0x2545_f491),
            reads: None,
        }
    }
}

impl Score {
    /// Another place or hour. What plays goes on to its end. It is never quiet
    /// for longer than so many seconds.
    pub fn update(&mut self, mood: Mood, most: f32, dt: f32) -> Option<Order> {
        let fights = mood == Mood::Fight;
        self.calm = if fights { 0. } else { self.calm + dt };
        self.mood = mood;
        if let Some((_, left, round)) = &mut self.plays {
            *left -= dt;
            if *round && self.calm > AFTER {
                self.plays = None;
                self.wait = 0.5 * RESTS[0];
                return Some(Order::Fade(FADES[0]));
            }
            if !*round && *left <= 0. {
                self.plays = None;
                let [soon, late] = RESTS;
                self.wait = soon + (late - soon) * self.noise.next().abs();
            }
        }
        let battle = matches!(self.plays, Some((.., true)));
        if fights && !battle && self.reads.as_ref().is_none_or(|it| !self.is_battle(it.0)) {
            self.asks(Mood::Fight);
        } else if self.plays.is_none() && self.reads.is_none() {
            self.wait = self.wait.min(most) - dt;
            if self.wait <= 0. {
                self.asks(mood);
            }
        }
        self.begins()
    }

    /// Another device has begun, and what played on the old one is over.
    pub fn is_lost(&mut self) {
        if self.plays.take().is_some() {
            self.wait = AFTER;
        }
    }

    fn is_battle(&self, piece: usize) -> bool {
        PIECES[piece].moods == [Mood::Fight]
    }

    fn asks(&mut self, mood: Mood) {
        let fit = |k: &usize| PIECES[*k].moods.contains(&mood);
        let all: Vec<usize> = (0..PIECES.len()).filter(fit).collect();
        let other: Vec<usize> = all.iter().copied().filter(|k| *k != self.last).collect();
        let from = if other.is_empty() { &all } else { &other };
        let Some(&first) = from.first() else {
            self.wait = FIRST;
            return;
        };
        // What was written for the place comes more often than the rest.
        let own = self.noise.next().abs() < 0.6;
        let k = (self.noise.next().abs() * from.len() as f32) as usize;
        let of = |k: &usize| PIECES[*k].moods[0] == mood;
        let picked = from.iter().copied().find(|k| own && of(k));
        let piece = picked.unwrap_or(*from.get(k).unwrap_or(&first));
        let reads = move || {
            let name = PIECES[piece].moods[0];
            read(PIECES[piece].ogg).with_context(|| format!("music for {name:?}"))
        };
        match thread::Builder::new().name("music".into()).spawn(reads) {
            Ok(thread) => self.reads = Some((piece, thread)),
            Err(_) => self.wait = RESTS[1],
        }
    }

    /// A piece is there that was asked for.
    fn begins(&mut self) -> Option<Order> {
        let (piece, thread) = self.reads.take_if(|it| it.1.is_finished())?;
        let pcm = match thread.join() {
            Ok(Ok(pcm)) => pcm,
            other => {
                eprintln!("No music: {other:?}");
                self.wait = RESTS[1];
                return None;
            }
        };
        let battle = self.is_battle(piece);
        if battle && self.calm > AFTER {
            return None;
        }
        self.last = piece;
        let long = pcm.len() as f32 / (2. * super::bank::RATE as f32);
        self.plays = Some((piece, long, battle));
        Some(Order::Play(pcm, FADES[usize::from(battle)], battle))
    }

    #[cfg(test)]
    fn hurry(&mut self) {
        self.wait = 0.;
    }
}

struct Tune {
    pcm: Pcm,
    at: f64,
    gain: f32,
    goal: f32,
    /// Share of the way to go in one sample.
    pace: f32,
    round: bool,
}

/// One piece and the one that it takes over from.
pub(super) struct Voice {
    now: Option<Tune>,
    old: Option<Tune>,
    stride: f64,
    rate: u32,
}

impl Voice {
    pub fn new(rate: u32) -> Self {
        Self {
            now: None,
            old: None,
            stride: f64::from(super::bank::RATE) / f64::from(rate),
            rate,
        }
    }

    /// Gives back what is no longer needed, for nothing is freed here.
    pub fn hears(&mut self, order: Order) -> Option<Pcm> {
        let fade = |tune: &mut Tune, seconds: f32| {
            tune.goal = 0.;
            tune.pace = 1. / (seconds * self.rate as f32);
        };
        match order {
            Order::Fade(seconds) => {
                self.now.iter_mut().for_each(|it| fade(it, seconds));
                None
            }
            Order::Play(pcm, seconds, round) => {
                self.now.iter_mut().for_each(|it| fade(it, seconds));
                let tune = Tune {
                    pcm,
                    at: 0.,
                    gain: 0.,
                    goal: 1.,
                    pace: 1. / (seconds * self.rate as f32),
                    round,
                };
                let left = std::mem::replace(&mut self.old, self.now.replace(tune));
                left.map(|it| it.pcm)
            }
        }
    }

    pub fn ended(&mut self) -> Option<Pcm> {
        // One that goes round is at its last frame now and then.
        let over = |it: &mut Tune| it.goal == 0. && it.gain <= 0. || !it.round && it.is_over();
        let tune = self.old.take_if(over).or_else(|| self.now.take_if(over));
        tune.map(|it| it.pcm)
    }

    #[inline]
    pub fn sample(&mut self) -> Vec2 {
        let mut sum = Vec2::ZERO;
        for tune in [&mut self.now, &mut self.old].into_iter().flatten() {
            sum += tune.sample(self.stride);
        }
        sum * SCALE
    }
}

impl Tune {
    fn frames(&self) -> usize {
        self.pcm.len() / 2
    }

    fn is_over(&self) -> bool {
        self.at + 1. >= self.frames() as f64
    }

    #[inline]
    fn sample(&mut self, stride: f64) -> Vec2 {
        if self.is_over() {
            if !self.round {
                return Vec2::ZERO;
            }
            self.at -= (self.frames() - 1) as f64;
            self.at = self.at.max(0.);
        }
        let (i, t) = (self.at as usize, self.at.fract() as f32);
        let frame = |i: usize| {
            let i = 2 * i.min(self.frames() - 1);
            Vec2::new(f32::from(self.pcm[i]), f32::from(self.pcm[i + 1]))
        };
        let x = frame(i).lerp(frame(i + 1), t);
        self.at += stride;
        let step = self.goal - self.gain;
        self.gain += step.clamp(-self.pace, self.pace);
        x * (self.gain * self.gain)
    }
}

/// How much of it is left while somebody speaks or it pours.
pub(super) fn loudness(level: u8) -> f32 {
    f32::from(level) * 0.01 * 0.62
}

pub(super) fn slews(rate: u32) -> f32 {
    smoothing(rate, 0.12)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Nothing but its own rests.
    const LONG: f32 = f32::INFINITY;

    fn waits(score: &mut Score, mood: Mood) -> Option<Order> {
        for _ in 0..4000 {
            if let Some(order) = score.update(mood, LONG, 0.) {
                return Some(order);
            }
            thread::sleep(std::time::Duration::from_millis(5));
        }
        None
    }

    #[test]
    fn every_piece_can_be_read_and_some_suit_every_mood() {
        for piece in &PIECES {
            let pcm = read(piece.ogg).unwrap();
            let seconds = pcm.len() / 96_000;
            assert!((60..200).contains(&seconds), "{:?} {seconds}", piece.moods);
            assert!(pcm.iter().any(|x| x.unsigned_abs() > 3000));
        }
        use Mood::*;
        for mood in [Village, Road, Town, Highlands, Night, Fight] {
            assert!(PIECES.iter().any(|it| it.moods.contains(&mood)));
        }
    }

    #[test]
    fn it_is_quiet_between_pieces_and_a_fight_takes_over_at_once() {
        let mut score = Score::default();
        assert!(
            score.update(Mood::Town, LONG, 1.).is_none(),
            "not in the first moment"
        );
        score.hurry();
        assert!(matches!(
            waits(&mut score, Mood::Town),
            Some(Order::Play(.., false))
        ));
        // It goes on to its end wherever he goes.
        assert!(score.update(Mood::Road, LONG, 30.).is_none() && score.plays.is_some());
        assert!(matches!(
            waits(&mut score, Mood::Fight),
            Some(Order::Play(.., true))
        ));
        assert!(
            score.update(Mood::Road, LONG, 2.).is_none(),
            "it may go on yet"
        );
        assert!(matches!(
            score.update(Mood::Road, LONG, 4.),
            Some(Order::Fade(_))
        ));
        assert!(score.wait > 60. && score.plays.is_none());
        assert!(score.update(Mood::Quiet, LONG, 500.).is_none() && score.reads.is_none());
    }

    #[test]
    fn while_people_speak_the_next_piece_comes_soon() {
        let mut score = Score {
            wait: RESTS[1],
            ..Score::default()
        };
        score.update(Mood::Village, LONG, 1.);
        assert!(score.reads.is_none() && score.wait > RESTS[0]);
        score.update(Mood::Village, 2., 1.);
        assert!(score.reads.is_none());
        score.update(Mood::Village, 2., 1.5);
        assert!(score.reads.is_some());
    }

    #[test]
    fn a_new_device_plays_again_soon_and_in_a_fight_at_once() {
        let mut score = Score::default();
        score.is_lost();
        assert_eq!(score.wait, FIRST, "nothing has played yet");
        score.plays = Some((0, 60., false));
        score.is_lost();
        assert!(score.plays.is_none() && score.wait == AFTER);
        score.plays = Some((0, 60., true));
        score.is_lost();
        score.update(Mood::Fight, LONG, 0.);
        assert!(score.reads.is_some());
    }

    #[test]
    fn pieces_rise_and_fade_without_a_leap() {
        let pcm: Pcm = vec![8000; 96_000 * 20].into();
        let mut voice = Voice::new(48_000);
        assert!(voice.hears(Order::Play(pcm.clone(), 1., false)).is_none());
        let mut last = 0.;
        let mut run = |voice: &mut Voice, n: usize| {
            for _ in 0..n {
                let x = voice.sample().x;
                assert!((x - last).abs() < 0.001);
                last = x;
            }
            last
        };
        assert!((run(&mut voice, 60_000) - 8000. * SCALE).abs() < 1e-3);
        // Another one takes over, and the first is handed back.
        assert!(voice.hears(Order::Play(pcm, 2., true)).is_none());
        run(&mut voice, 100_000);
        assert!(voice.ended().is_some() && voice.ended().is_none());
        voice.hears(Order::Fade(1.));
        assert!(run(&mut voice, 60_000) == 0. && voice.ended().is_some());
        // One that goes round is never over, wherever it is just then.
        voice.hears(Order::Play(vec![100; 9600].into(), 0.1, true));
        for _ in 0..48_000 {
            run(&mut voice, 1);
            assert!(voice.ended().is_none());
        }
        assert!(run(&mut voice, 1) > 0.);
    }
}
