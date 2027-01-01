//! Only small, copyable updates cross from the presentation thread.
//! No locks, files, decoding or GPU handles in the mix callback.
use super::{
    Field, Gait, Levels, Mood, Place, Travel, Update,
    mix::Mixer,
    music::{Order, Score},
    place::Voice,
    voice::{Said, Speaker},
};
use anyhow::{Context, Result, bail};
use cpal::{
    Device, DeviceId, FromSample, SampleFormat, SizedSample, Stream, StreamConfig, StreamError,
    traits::{DeviceTrait, HostTrait, StreamTrait},
};
use crossbeam_queue::ArrayQueue;
use std::{
    path::Path,
    sync::{
        Arc, Mutex,
        atomic::{AtomicBool, AtomicU32, Ordering},
        mpsc::{self, Receiver, RecvTimeoutError, Sender},
    },
    thread,
    time::Duration,
};

/// So often it looks where Windows sends the sound now.
const LOOK: Duration = Duration::from_secs(1);

struct Controls {
    queue: ArrayQueue<Update>,
    muted: AtomicBool,
    /// The place where he is, for a device that comes later.
    place: Mutex<Option<Arc<Place>>>,
    /// How many places he has come to. Only the last one is heard, however
    /// long the others take to read.
    turn: AtomicU32,
    rate: AtomicU32,
    /// How many devices have begun to play so far.
    devices: AtomicU32,
    /// The sounds of a place that he comes to, and those of one that he has
    /// left. The callback neither makes nor frees any.
    comes: ArrayQueue<Option<Voice>>,
    gone: ArrayQueue<Voice>,
    /// The same for pieces of music.
    orders: ArrayQueue<Order>,
    played: ArrayQueue<Arc<[i16]>>,
    /// And for what people say.
    says: ArrayQueue<Arc<Said>>,
    said: ArrayQueue<Arc<Said>>,
    #[cfg(test)]
    callbacks: std::sync::atomic::AtomicUsize,
}

impl Controls {
    fn latest(&self) -> Option<Update> {
        // A stalled device should resume with the newest field without
        // firing all the steps from the stall in the same instant.
        let mut newest = None;
        let (mut foot, mut blow) = (None, None);
        for _ in 0..self.queue.capacity() {
            let Some(packet) = self.queue.pop() else {
                break;
            };
            (foot, blow) = (packet.step.or(foot), packet.blow.or(blow));
            newest = Some(packet);
        }

        let mut update = newest?;
        (update.step, update.blow) = (foot, blow);
        Some(update)
    }

    /// The sounds of a place have been read, unless he has gone on since.
    fn settles(&self, turn: u32, place: Option<Arc<Place>>, voice: Option<Voice>) {
        let mut here = self.place.lock().unwrap();
        if self.turn.load(Ordering::Acquire) == turn {
            *here = place;
            self.comes.force_push(voice);
        }
    }

    /// Whatever he comes to begins, and what has faded is handed back.
    fn crosses(&self, mixer: &mut Mixer) {
        let old = self.comes.pop().and_then(|place| mixer.enters(place));
        for old in [old, mixer.faded()].into_iter().flatten() {
            self.gone.force_push(old);
        }
        let order = self.orders.pop().and_then(|order| mixer.music.hears(order));
        for pcm in [order, mixer.music.ended()].into_iter().flatten() {
            self.played.force_push(pcm);
        }
        self.speaks(mixer);
    }

    /// Whoever begins to speak is heard, and what has been said is handed back.
    fn speaks(&self, mixer: &mut Mixer) {
        let old = (self.says.pop()).and_then(|said| mixer.speech.begins(said));
        for said in [old, mixer.speech.ended()].into_iter().flatten() {
            self.said.force_push(said);
        }
    }
}

/// The sound on one device, until that is pulled out or set up anew.
struct Playing {
    _stream: Stream,
    lost: Arc<AtomicBool>,
}

/// Goes on where Windows sends the sound now, if that is another device or
/// the old one is lost. Where that fails, all stays as it was.
fn follow<D: PartialEq, S>(
    on: &mut Option<(D, S)>,
    lost: bool,
    now: Option<D>,
    play: impl FnOnce() -> Result<S>,
) -> Result<()> {
    let other = |now: &D| lost || on.as_ref().is_none_or(|(old, _)| old != now);
    if let Some(now) = now.filter(other) {
        *on = Some((now, play()?));
    }
    Ok(())
}

fn look(on: &mut Option<(DeviceId, Playing)>, controls: &Arc<Controls>) -> Result<()> {
    let device = cpal::default_host().default_output_device();
    let lost = (on.as_ref()).is_some_and(|(_, it)| it.lost.load(Ordering::Relaxed));
    let now = device.as_ref().map(Device::id).transpose()?;
    follow(on, lost, now, || {
        play(device.as_ref().context("no device")?, controls)
    })
}

/// Holds the sound for as long as the game does. The first answer says
/// whether there is any.
fn keep_playing(controls: &Arc<Controls>, answer: &Sender<Result<()>>, game: &Receiver<()>) {
    let mut on = None;
    let began = look(&mut on, controls);
    let began = began.and_then(|()| on.is_some().then_some(()).context("no audio output device"));
    let silent = began.is_err();
    if answer.send(began).is_err() || silent {
        return;
    }
    let mut told = false;
    while game.recv_timeout(LOOK) == Err(RecvTimeoutError::Timeout) {
        let now = look(&mut on, controls);
        if let Err(reason) = &now
            && !told
        {
            eprintln!("No sound from the new device yet: {reason:#}");
        }
        told = now.is_err();
    }
}

fn play(device: &Device, controls: &Arc<Controls>) -> Result<Playing> {
    let supported = device.default_output_config()?;
    let config = supported.config();
    let lost = Arc::new(AtomicBool::new(false));
    let own = (controls.clone(), lost.clone());
    let stream = match supported.sample_format() {
        SampleFormat::F32 => build::<f32>(device, &config, own)?,
        SampleFormat::I16 => build::<i16>(device, &config, own)?,
        SampleFormat::U16 => build::<u16>(device, &config, own)?,
        SampleFormat::I32 => build::<i32>(device, &config, own)?,
        fmt => bail!("unsupported audio format {fmt:?}"),
    };
    stream.play()?;
    controls.devices.fetch_add(1, Ordering::AcqRel);
    println!(
        "Audio  {} Hz, {} channels, {:?}",
        config.sample_rate,
        config.channels,
        supported.sample_format()
    );
    Ok(Playing {
        _stream: stream,
        lost,
    })
}

pub struct Output {
    /// The sound ends with this.
    player: Option<Sender<()>>,
    controls: Arc<Controls>,
    gait: Gait,
    preview: bool,
    right: bool,
    pub motion: Travel,
    pub flame: super::Flame,
    pub swish: super::Swish,
    /// It is heard once, with the next update.
    pub blow: Option<super::Strike>,
    /// What time it is there.
    pub hour: f32,
    /// What music would suit it.
    pub mood: Mood,
    /// No longer than this is it quiet between two pieces, in seconds.
    pub rest: f32,
    score: Score,
    /// The device on which the music plays, as `Controls` counts them.
    device: u32,
    /// Who speaks in this picture, and whose line has been handed on.
    pub speaker: Option<Speaker>,
    speaks: Option<Arc<Said>>,
}

impl Output {
    pub fn open(place: Option<Arc<Place>>) -> Result<Self> {
        let mut output = Self::with(place);
        let controls = output.controls.clone();
        let (player, game) = mpsc::channel();
        let (answer, began) = mpsc::channel();
        // A look at the devices may wait for Windows. No picture does.
        let keep = move || keep_playing(&controls, &answer, &game);
        thread::Builder::new().name("sound".into()).spawn(keep)?;
        began.recv().context("the sound has stopped")??;
        output.player = Some(player);
        Ok(output)
    }

    // The hidden menu test drives the same listener and control queue
    // without ever opening the player's device.
    pub fn monitor() -> Self {
        Self::with(None)
    }

    fn with(place: Option<Arc<Place>>) -> Self {
        Self {
            player: None,
            controls: Arc::new(Controls {
                queue: ArrayQueue::new(16),
                muted: AtomicBool::new(true),
                place: Mutex::new(place),
                turn: AtomicU32::new(0),
                rate: AtomicU32::new(0),
                devices: AtomicU32::new(0),
                comes: ArrayQueue::new(2),
                gone: ArrayQueue::new(4),
                orders: ArrayQueue::new(4),
                played: ArrayQueue::new(8),
                says: ArrayQueue::new(4),
                said: ArrayQueue::new(8),
                #[cfg(test)]
                callbacks: Default::default(),
            }),
            gait: Gait::default(),
            preview: false,
            right: false,
            motion: Travel::default(),
            flame: Default::default(),
            swish: Default::default(),
            blow: None,
            hour: 12.,
            mood: Mood::Quiet,
            rest: f32::INFINITY,
            score: Score::default(),
            device: 0,
            speaker: None,
            speaks: None,
        }
    }

    /// He has gone over into the place of this scene. Its sounds are read beside
    /// the game and fade in when they are there.
    pub fn enters(&self, scene: &Path) {
        if self.player.is_none() {
            return;
        }
        let (controls, scene) = (self.controls.clone(), scene.to_path_buf());
        let turn = controls.turn.fetch_add(1, Ordering::AcqRel) + 1;
        let reads = move || {
            let place = Place::beside(&scene).unwrap_or_else(|reason| {
                eprintln!("No sounds of this place: {reason:#}");
                None
            });
            let rate = controls.rate.load(Ordering::Acquire);
            let voice = place.clone().map(|place| Voice::new(rate, place));
            controls.settles(turn, place, voice);
        };
        // Without it he goes on in silence.
        let _ = thread::Builder::new().name("place".into()).spawn(reads);
    }

    pub fn heard_preview(&self, levels: Levels) -> bool {
        self.player.is_none()
            && !self.controls.muted.load(Ordering::Acquire)
            && self
                .controls
                .latest()
                .is_some_and(|u| u.levels == levels && u.step.is_some())
    }

    /// Puts the sound of one picture onto a tape, as a device would play it.
    pub fn onto(&self, tape: &mut super::Tape) {
        self.controls.speaks(&mut tape.mixer);
        if let Some(update) = self.controls.latest() {
            tape.mixer.update(update);
        }
        if self.controls.muted.load(Ordering::Acquire) {
            tape.mixer.quiet();
        }
        for _ in 0..tape.each {
            let pair = tape.mixer.sample().to_array();
            (tape.sound).extend(pair.map(|x| (x.clamp(-1., 1.) * 32767.).round() as i16));
        }
    }

    pub fn suspend(&mut self) {
        if !self.controls.muted.swap(true, Ordering::AcqRel) {
            while self.controls.queue.pop().is_some() {}
        }
        self.gait = Gait::default();
        self.preview = false;
    }

    pub fn test_step(&mut self) {
        self.preview = true;
    }

    /// He looks at a page for so many seconds. Only the music goes on.
    pub fn behind_a_page(&mut self, field: Field, levels: Levels, seconds: f32) {
        self.gait = Gait::default();
        self.preview = false;
        self.controls.queue.force_push(Update {
            field,
            ear: self.motion.ear(),
            step: None,
            levels,
            flame: self.flame,
            swish: Default::default(),
            blow: None,
            hour: self.hour,
            mouth: None,
            page: true,
        });
        self.goes_on(seconds);
    }

    pub fn update(&mut self, field: Field, levels: Levels) {
        let step = if std::mem::take(&mut self.preview) {
            let right = self.right;
            self.right = !right;
            let surface = field.feet[right as usize];
            (!matches!(surface.material, super::Layer::Other | super::Layer::Sky)).then_some(
                super::Footfall {
                    surface,
                    right,
                    speed: 1.85,
                    loaded: self.motion.loaded,
                },
            )
        } else {
            self.gait.advance(self.motion, field)
        };
        let ear = self.motion.ear();
        let says = self.speaker.as_ref().map(|it| it.said.clone());
        let same =
            |said: &Arc<Said>| (self.speaks.as_ref()).is_some_and(|it| Arc::ptr_eq(it, said));
        if let Some(said) = says.as_ref().filter(|said| !same(said)) {
            self.controls.says.force_push(said.clone());
        }
        self.speaks = says;
        self.controls.queue.force_push(Update {
            field,
            ear,
            step,
            levels,
            flame: self.flame,
            swish: self.swish,
            blow: self.blow.take(),
            hour: self.hour,
            mouth: self.speaker.as_ref().map(|it| it.mouth(ear)),
            page: false,
        });
        self.goes_on(self.motion.seconds);
    }

    /// The music goes on, and what has been heard is freed.
    fn goes_on(&mut self, seconds: f32) {
        while self.controls.gone.pop().is_some() || self.controls.played.pop().is_some() {}
        let device = self.controls.devices.load(Ordering::Acquire);
        if std::mem::replace(&mut self.device, device) != device {
            self.score.is_lost();
        }
        while self.controls.said.pop().is_some() {}
        if self.player.is_some()
            && let Some(order) = self.score.update(self.mood, self.rest, seconds)
        {
            self.controls.orders.force_push(order);
        }
        self.controls.muted.store(false, Ordering::Release);
    }
}

fn build<T: SizedSample + FromSample<f32>>(
    device: &Device,
    config: &StreamConfig,
    (controls, lost): (Arc<Controls>, Arc<AtomicBool>),
) -> Result<Stream> {
    let place = controls.place.lock().unwrap().clone();
    let mut mixer = Mixer::new(config.sample_rate, place)?;
    controls.rate.store(config.sample_rate, Ordering::Release);
    let channels = config.channels as usize;
    let stream = device.build_output_stream(
        config,
        move |samples: &mut [T], _| {
            #[cfg(test)]
            controls.callbacks.fetch_add(1, Ordering::Relaxed);
            controls.crosses(&mut mixer);
            if let Some(update) = controls.latest() {
                mixer.update(update);
            }
            if controls.muted.load(Ordering::Acquire) {
                mixer.quiet();
            }
            for frame in samples.chunks_exact_mut(channels) {
                let v = mixer.sample();
                if channels == 1 {
                    frame[0] = T::from_sample((v.x + v.y) * 0.5);
                } else {
                    frame[0] = T::from_sample(v.x);
                    frame[1] = T::from_sample(v.y);
                    frame[2..].fill(T::from_sample(0.));
                }
            }
        },
        move |error| {
            eprintln!("Audio stream interrupted: {error}");
            // Everything but a gap is the end of this stream.
            if !matches!(error, StreamError::BufferUnderrun) {
                lost.store(true, Ordering::Relaxed);
            }
        },
        None,
    )?;
    Ok(stream)
}

#[test]
fn the_sound_goes_on_where_windows_sends_it() -> Result<()> {
    let mut on = None;
    follow(&mut on, false, Some("speakers"), || Ok(1))?;
    assert_eq!(on, Some(("speakers", 1)));
    // Nothing has changed, or Windows does not know where to for a moment.
    follow(&mut on, false, Some("speakers"), || Ok(2))?;
    follow(&mut on, false, None, || Ok(2))?;
    assert_eq!(on, Some(("speakers", 1)));
    // He puts his headphones on, and pulls them out again.
    follow(&mut on, false, Some("headphones"), || Ok(3))?;
    assert_eq!(on, Some(("headphones", 3)));
    follow(&mut on, true, None, || Ok(4))?;
    assert!(follow(&mut on, true, Some("speakers"), || bail!("not yet")).is_err());
    assert_eq!(on, Some(("headphones", 3)));
    follow(&mut on, true, Some("speakers"), || Ok(5))?;
    assert_eq!(on, Some(("speakers", 5)));
    // The same device, set up anew.
    follow(&mut on, true, Some("speakers"), || Ok(6))?;
    assert_eq!(on, Some(("speakers", 6)));
    Ok(())
}

#[test]
fn only_the_place_that_he_came_to_last_is_heard() {
    let output = Output::with(None);
    let controls = &output.controls;
    controls.turn.store(2, Ordering::Release);
    // The second one is there first, and it is a silent one.
    controls.settles(2, None, None);
    assert!(controls.comes.pop().is_some());
    controls.settles(1, None, None);
    assert!(controls.comes.pop().is_none());
}

#[test]
#[ignore = "opens the default output device with silence"]
fn audio_device_stream_runs() {
    let output = Output::open(None).unwrap();
    std::thread::sleep(std::time::Duration::from_millis(400));
    assert!(output.controls.callbacks.load(Ordering::Relaxed) >= 2);
}
