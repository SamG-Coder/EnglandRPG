//! The blood has a thread of its own. The fight only writes down what
//! happens, and every picture collects what the one before asked for. The
//! order of the events alone decides the result, so neither the rate of the
//! pictures nor the speed of the machine changes it.
use super::{
    atlas::{Mail, Marks},
    bleed::Cut,
    carry::Bodies,
    droplet::Drop,
    floor::Floor,
    stage::{Around, Balance, Blow, DROPS, Stage},
};
use crate::{
    combat::{Make, flesh::Lost},
    footing::lofts::Aloft,
    people::Weights,
    scene::ROOMS,
};
use anyhow::Result;
use glam::{Mat4, Vec3};
use std::{
    sync::mpsc::{Receiver, RecvError, Sender, TryRecvError, channel},
    thread,
    time::Instant,
};

/// Ticks that a picture waits for. More than this means that the thread is
/// catching up, and then the fight goes on without waiting.
const PATIENCE: usize = 24;
/// Events kept while no picture asks for them, about ten seconds.
const MOST: usize = 1200;

/// One step of the fight, copied so that the fight can go on. Everything goes
/// by rooms.
pub(super) struct Tick {
    pub bodies: Bodies,
    pub swords: [Mat4; ROOMS],
    pub makes: [&'static Make; ROOMS],
    /// Share of the first blood pressure that is left in each body.
    pub pressure: [f32; ROOMS],
    /// The stairs or the room above that he has under his feet.
    pub aloft: Option<Aloft>,
    pub dt: f32,
}

pub(super) enum Event {
    /// The ground of this encounter.
    Floor(Box<Floor>),
    Blow(Box<(Cut, Blow, Bodies)>),
    /// Where the cords of a whip lay on the man in this room.
    Lash(usize, Vec<Vec<Vec3>>),
    /// So many seconds have gone by without anybody to see it.
    Dry(f32),
    /// The last blow has cut through a limb of the man in this room.
    Lose(usize, Lost),
    /// The room belongs to this man from now on.
    Enter(usize, usize),
    /// Nothing is left on this man or his sword.
    Wash(usize),
    Tick(Box<Tick>),
    Clear,
}

/// The work of one picture, with an empty box for what it changes.
struct Order {
    events: Vec<Event>,
    mail: Mail,
    count: bool,
}

/// What a picture needs. The changed pages come beside it.
pub(super) struct Shown {
    pub drops: [Option<Drop>; DROPS],
    /// Seconds of the fight up to here.
    pub clock: f64,
    pub gauge: [usize; 6],
    pub balance: Option<Balance>,
}

struct Answer {
    shown: Box<Shown>,
    mail: Mail,
    ms: f64,
}

/// The fight's end of the connection.
pub(super) struct Line {
    orders: Sender<Order>,
    answers: Receiver<Answer>,
    events: Vec<Event>,
    /// Ticks in the order that is out. The first one is to read the surfaces.
    out: Option<usize>,
    spare: Mail,
    pub shown: Box<Shown>,
    pub marks: Marks,
    /// Pictures, milliseconds of work for them, the longest, and the same
    /// for the time that they had to wait.
    pub work: [f64; 5],
    gone: bool,
}

impl Line {
    /// Read the surfaces beside the fight, which needs none before the first
    /// cut, and then stay to move the blood on them.
    pub fn open(
        read: impl FnOnce() -> Result<Stage> + Send + 'static,
        skin: impl Fn(usize, Vec3) -> Weights + Send + 'static,
    ) -> std::io::Result<Self> {
        let (orders, inbox) = channel();
        let (outbox, answers) = channel();
        thread::Builder::new()
            .name("blood".into())
            .spawn(move || match read() {
                Ok(stage) => work(stage, &skin, &inbox, &outbox),
                Err(reason) => eprintln!("Continuing without blood: {reason:#}"),
            })?;
        Ok(Self {
            orders,
            answers,
            events: Vec::new(),
            out: Some(usize::MAX),
            spare: Mail::default(),
            shown: Box::new(Shown {
                drops: [None; DROPS],
                clock: 0.,
                gauge: [0; 6],
                balance: None,
            }),
            marks: Marks::default(),
            work: [0.; 5],
            gone: false,
        })
    }

    pub fn tell(&mut self, event: Event) {
        if self.gone {
            return;
        }
        if self.events.len() >= MOST {
            self.turn(true, false);
        }
        self.events.push(event);
    }

    /// Forget what was not begun yet, and clean everything.
    pub fn clear(&mut self) {
        self.events.clear();
        // Nothing reaches the thread before it has read the surfaces.
        if self.out != Some(usize::MAX) {
            self.events.push(Event::Clear);
            self.turn(true, false);
        }
        self.shown.drops = [None; DROPS];
    }

    /// Take the answer to the last order and hand over the next one. Without
    /// `wait` a thread that is far behind is left to catch up.
    pub fn turn(&mut self, wait: bool, count: bool) {
        if self.gone || !self.take(wait) {
            return;
        }
        let events = std::mem::take(&mut self.events);
        let ticks = events.iter().filter(|e| matches!(e, Event::Tick(_)));
        // One of a crowd may have to be read first, and no picture waits for
        // that.
        let reads = events.iter().any(|e| matches!(e, Event::Enter(..)));
        self.out = Some(ticks.count() + if reads { PATIENCE + 1 } else { 0 });
        let mail = std::mem::take(&mut self.spare);
        self.gone = self
            .orders
            .send(Order {
                events,
                mail,
                count,
            })
            .is_err();
    }

    /// Everything up to now, with the volumes counted.
    pub fn settle(&mut self) {
        self.turn(true, true);
        self.take(true);
    }

    /// False while the last order is still being worked on.
    fn take(&mut self, wait: bool) -> bool {
        let Some(ticks) = self.out else {
            return true;
        };
        let start = Instant::now();
        let answer = if wait || ticks <= PATIENCE {
            let gone = |_: RecvError| TryRecvError::Disconnected;
            self.answers.recv().map_err(gone)
        } else {
            self.answers.try_recv()
        };
        match answer {
            Ok(Answer {
                shown,
                mut mail,
                ms,
            }) => {
                let waited = start.elapsed().as_secs_f64() * 1000.;
                if ticks <= PATIENCE {
                    let [pictures, sum, worst, wait, longest] = &mut self.work;
                    *pictures += 1.;
                    *sum += ms;
                    *worst = worst.max(ms);
                    *wait += waited;
                    *longest = longest.max(waited);
                }
                self.marks.post(&mut mail);
                (self.shown, self.spare, self.out) = (shown, mail, None);
                true
            }
            Err(TryRecvError::Empty) => false,
            Err(TryRecvError::Disconnected) => {
                self.gone = true;
                false
            }
        }
    }
}

fn work(
    mut stage: Stage,
    skin: &dyn Fn(usize, Vec3) -> Weights,
    orders: &Receiver<Order>,
    answers: &Sender<Answer>,
) {
    let mut floor = None;
    let mut clock = 0.;
    let mut mail = Mail::default();
    let mut count = false;
    let mut start = Instant::now();
    // The first answer only says that the surfaces are there.
    loop {
        let answer = Answer {
            shown: Box::new(Shown {
                drops: stage.drops,
                clock,
                // It goes through all pages, and only a report asks for it.
                gauge: if count { stage.gauge() } else { [0; 6] },
                balance: count.then(|| stage.balance()),
            }),
            mail,
            ms: start.elapsed().as_secs_f64() * 1000.,
        };
        if answers.send(answer).is_err() {
            return;
        }
        let Ok(order) = orders.recv() else {
            return;
        };
        start = Instant::now();
        (mail, count) = (order.mail, order.count);
        for event in order.events {
            let rooms = stage.rooms;
            let skin = |room: usize, p| skin(rooms[room].unwrap_or(room), p);
            match event {
                Event::Floor(it) => floor = Some(it),
                Event::Blow(b) => stage.strike(b.0, &b.1, &b.2, &skin),
                Event::Lash(room, lines) => stage.lash(room, &lines),
                Event::Dry(seconds) => stage.dry(seconds),
                Event::Lose(room, lost) => stage.lose(room, lost, &skin),
                Event::Enter(room, man) => stage.enter(room, Some(man)),
                Event::Wash(man) => stage.wash(man),
                Event::Tick(t) => {
                    clock += f64::from(t.dt);
                    let Some(floor) = &mut floor else {
                        continue;
                    };
                    floor.ground.aloft = t.aloft;
                    let floor = &*floor;
                    let around = Around {
                        bodies: &t.bodies,
                        skin: &skin,
                        floor,
                        below: &|p| (floor.ground_height(p), floor.earthen(p)),
                        pressure: t.pressure,
                    };
                    stage.advance(t.dt, (t.swords, t.makes), &around);
                }
                Event::Clear => stage.clear(),
            }
        }
        stage.show(&mut mail);
    }
}
