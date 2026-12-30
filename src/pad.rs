//! Read the pad between pictures. A slow search for a plug must never hold up a draw.
use crossbeam_queue::ArrayQueue;
use glam::Vec2;
#[cfg(test)]
mod tests;
use std::{
    cell::Cell,
    sync::{Mutex, OnceLock},
    time::{Duration, Instant},
};

pub const UP: u16 = 1;
pub const DOWN: u16 = 2;
pub const LEFT: u16 = 4;
pub const RIGHT: u16 = 8;
pub const START: u16 = 16;
pub const BACK: u16 = 32;
pub const LS: u16 = 64;
pub const RS: u16 = 128;
pub const LB: u16 = 256;
pub const RB: u16 = 512;
// Keep the two triggers in the spare bits.
pub const LT: u16 = 1024;
pub const RT: u16 = 2048;
pub const A: u16 = 4096;
pub const B: u16 = 8192;
pub const X: u16 = 16384;
pub const Y: u16 = 32768;

#[derive(Default)]
#[repr(C)]
struct Raw {
    packet: u32,
    buttons: u16,
    triggers: [u8; 2],
    left: [i16; 2],
    right: [i16; 2],
}

trait Device: Send + Sync {
    fn read(&self, slot: u32) -> Option<Raw>;
    fn motors(&self, slot: u32, speeds: [u16; 2]);
}

#[cfg(windows)]
mod windows {
    use super::*;
    use std::ffi::{c_char, c_void};

    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn LoadLibraryW(name: *const u16) -> *mut c_void;
        fn GetProcAddress(module: *mut c_void, name: *const c_char) -> *mut c_void;
    }

    type Get = unsafe extern "system" fn(u32, *mut Raw) -> u32;
    type Set = unsafe extern "system" fn(u32, *const [u16; 2]) -> u32;
    pub(super) struct Api(Get, Set);

    pub(super) fn load() -> Option<Api> {
        let name: Vec<_> = "xinput1_4.dll\0".encode_utf16().collect();
        // The library stays loaded for the lifetime of the two functions.
        unsafe {
            let dll = LoadLibraryW(name.as_ptr());
            if dll.is_null() {
                return None;
            }
            let get = GetProcAddress(dll, c"XInputGetState".as_ptr());
            let set = GetProcAddress(dll, c"XInputSetState".as_ptr());
            if get.is_null() || set.is_null() {
                return None;
            }
            Some(Api(
                std::mem::transmute::<*mut c_void, Get>(get),
                std::mem::transmute::<*mut c_void, Set>(set),
            ))
        }
    }

    impl Device for Api {
        fn read(&self, slot: u32) -> Option<Raw> {
            let mut raw = Raw::default();
            (unsafe { (self.0)(slot, &mut raw) } == 0).then_some(raw)
        }
        fn motors(&self, slot: u32, speeds: [u16; 2]) {
            unsafe { (self.1)(slot, &speeds) };
        }
    }
}

fn stick(raw: [i16; 2], dead: f32) -> Vec2 {
    let v = Vec2::from(raw.map(f32::from)) / 32767.;
    let length = v.length();
    if length <= dead {
        Vec2::ZERO
    } else {
        v / length * ((length.min(1.) - dead) / (1. - dead))
    }
}

#[derive(Clone, Copy, Default, PartialEq, Debug)]
pub struct State {
    pub buttons: u16,
    pub left: Vec2,
    pub right: Vec2,
}

impl State {
    fn read(raw: Raw, held: u16) -> Self {
        let mut buttons = raw.buttons & !(LT | RT);
        for (value, bit) in raw.triggers.into_iter().zip([LT, RT]) {
            let limit = if held & bit == 0 { 0.35 } else { 0.20 };
            if f32::from(value) / 255. >= limit {
                buttons |= bit;
            }
        }
        Self {
            buttons,
            left: stick(raw.left, 0.24),
            right: stick(raw.right, 0.20),
        }
    }

    fn direction(self) -> Option<[i32; 2]> {
        let button = |bit| i32::from(self.buttons & bit != 0);
        let x = button(RIGHT) - button(LEFT);
        let y = button(DOWN) - button(UP);
        if y != 0 {
            Some([0, y])
        } else if x != 0 {
            Some([x, 0])
        } else if self.left.length() < 0.5 {
            None
        } else if self.left.x.abs() > self.left.y.abs() {
            Some([self.left.x.signum() as i32, 0])
        } else {
            Some([0, -self.left.y.signum() as i32])
        }
    }
}

const SEARCH: Duration = Duration::from_secs(2);
const SAMPLE: Duration = Duration::from_millis(4);

#[derive(Default)]
struct Reader {
    next: u32,
    slot: Option<u32>,
    search: Option<Instant>,
    last: State,
}

struct Feed {
    device: Box<dyn Device>,
    changes: ArrayQueue<(Instant, Option<State>)>,
    motor: Mutex<(Option<u32>, Option<Instant>)>,
}

impl Reader {
    fn poll(&mut self, feed: &Feed, now: Instant) {
        if self.slot.is_none() && self.search.is_some_and(|at| now < at) {
            return;
        }
        let slot = self.slot.unwrap_or(self.next);
        let Some(raw) = feed.device.read(slot) else {
            if self.slot.take().is_some() {
                feed.connect(None);
                feed.changes.force_push((now, None));
                self.last = State::default();
            }
            self.next = (slot + 1) % 4;
            self.search = Some(now + SEARCH);
            return;
        };
        let state = State::read(raw, self.last.buttons);
        if self.slot.is_none() || state != self.last {
            if self.slot.is_none() {
                feed.connect(Some(slot));
                self.slot = Some(slot);
            }
            feed.changes.force_push((now, Some(state)));
            self.last = state;
        }
        feed.expire(now);
    }
}

impl Feed {
    fn new(device: impl Device + 'static) -> Self {
        Self {
            device: Box::new(device),
            changes: ArrayQueue::new(256),
            motor: Mutex::default(),
        }
    }

    fn connect(&self, slot: Option<u32>) {
        let mut motor = self.motor.lock().unwrap_or_else(|e| e.into_inner());
        if let (Some(old), Some(_)) = (motor.0, motor.1.take()) {
            self.device.motors(old, [0; 2]);
        }
        motor.0 = slot;
    }

    fn expire(&self, now: Instant) {
        let mut motor = self.motor.lock().unwrap_or_else(|e| e.into_inner());
        if let (Some(slot), Some(until)) = *motor
            && now >= until
        {
            self.device.motors(slot, [0; 2]);
            motor.1 = None;
        }
    }

    fn shake(&self, low: f32, high: f32, seconds: f32) {
        let mut motor = self.motor.lock().unwrap_or_else(|e| e.into_inner());
        if let Some(slot) = motor.0 {
            let speeds = [low, high].map(|s| (s * 65535.) as u16);
            let until = Duration::try_from_secs_f32(seconds)
                .ok()
                .filter(|d| !d.is_zero() && speeds != [0; 2])
                .and_then(|d| Instant::now().checked_add(d));
            if until.is_some() {
                self.device.motors(slot, speeds);
            } else if motor.1.is_some() {
                self.device.motors(slot, [0; 2]);
            }
            motor.1 = until;
        }
    }
}

static FEED: OnceLock<Feed> = OnceLock::new();

fn feed() -> Option<&'static Feed> {
    #[cfg(windows)]
    {
        static STARTED: std::sync::Once = std::sync::Once::new();
        STARTED.call_once(|| {
            let _ = std::thread::Builder::new().name("pad".into()).spawn(|| {
                let Some(device) = windows::load() else {
                    return;
                };
                let feed = FEED.get_or_init(|| Feed::new(device));
                let mut reader = Reader::default();
                loop {
                    reader.poll(feed, Instant::now());
                    std::thread::sleep(if reader.slot.is_some() {
                        SAMPLE
                    } else {
                        SEARCH
                    });
                }
            });
        });
    }
    FEED.get()
}

pub fn stop() {
    shake(0., 0., 0.);
}

pub fn shake(low: f32, high: f32, seconds: f32) {
    if let Some(feed) = FEED.get() {
        feed.shake(low, high, seconds);
    }
}

thread_local! {
    static HINTS: Cell<bool> = const { Cell::new(false) };
    static LAST_KEY: Cell<Option<Instant>> = const { Cell::new(None) };
}

pub fn hints() -> bool {
    HINTS.get()
}

pub fn keyboard() {
    LAST_KEY.set(Some(Instant::now()));
    HINTS.set(false);
}

fn used(at: Instant) {
    // A window event may be newer than an edge waiting for the next draw.
    if LAST_KEY.get().is_none_or(|key| key <= at) {
        HINTS.set(true);
    }
}

pub fn mouse((x, y): (f64, f64)) {
    if x * x + y * y > 9. {
        keyboard();
    }
}

#[derive(Clone, Copy)]
pub struct Change {
    pub at: Instant,
    pub was: State,
    pub now: State,
    pub lost: bool,
}

impl Change {
    pub fn pressed(self, mask: u16) -> bool {
        self.now.buttons & !self.was.buttons & mask != 0
    }
    pub fn released(self, mask: u16) -> bool {
        self.was.buttons & !self.now.buttons & mask != 0
    }
}

#[derive(Default)]
pub struct Pad {
    pub state: State,
    pub connected: bool,
    run: bool,
    since: Option<Instant>,
    blocked: State,
    repeat: Option<([i32; 2], Instant)>,
}

impl Pad {
    pub fn new() -> Self {
        Self {
            since: Some(Instant::now()),
            ..Self::default()
        }
    }

    pub fn runs(&self) -> bool {
        self.run || self.state.buttons & LB != 0
    }

    pub fn silence(&mut self, mask: u16) {
        self.blocked.buttons |= self.state.buttons & mask;
        self.state.buttons &= !mask;
    }

    /// Nothing held in the other window or on the last page is a fresh press.
    pub fn reset(&mut self) {
        stop();
        self.since = Some(Instant::now());
        self.run = false;
        self.repeat = None;
        self.blocked.buttons |= self.state.buttons;
        if self.state.left != Vec2::ZERO {
            self.blocked.left = self.state.left;
        }
        if self.state.right != Vec2::ZERO {
            self.blocked.right = self.state.right;
        }
        self.state = State::default();
    }

    pub fn next(&mut self) -> Option<Change> {
        self.take(feed()?)
    }

    fn take(&mut self, feed: &Feed) -> Option<Change> {
        while let Some((at, sample)) = feed.changes.pop() {
            self.connected = sample.is_some();
            let mut now = sample.unwrap_or_default();
            if self.since.is_some_and(|start| at < start) {
                self.blocked = now;
                continue;
            }
            self.blocked.buttons &= now.buttons;
            now.buttons &= !self.blocked.buttons;
            for (held, stick) in [
                (&mut self.blocked.left, &mut now.left),
                (&mut self.blocked.right, &mut now.right),
            ] {
                if *held != Vec2::ZERO {
                    *held = std::mem::take(stick);
                }
            }
            let was = std::mem::replace(&mut self.state, now);
            let change = Change {
                at,
                was,
                now,
                lost: sample.is_none(),
            };
            self.run = now.left != Vec2::ZERO && (self.run || change.pressed(LS));
            if change.lost {
                self.repeat = None;
                HINTS.set(false);
            } else if change.pressed(u16::MAX)
                || now.left != was.left && now.left != Vec2::ZERO
                || now.right != was.right && now.right != Vec2::ZERO
            {
                used(at);
            }
            return Some(change);
        }
        None
    }

    pub fn direction(&mut self, now: Instant) -> Option<[i32; 2]> {
        let Some(way) = self.state.direction() else {
            self.repeat = None;
            return None;
        };
        let delay = match self.repeat {
            Some((last, due)) if last == way => {
                if now < due {
                    return None;
                }
                110
            }
            _ => 350,
        };
        self.repeat = Some((way, now + Duration::from_millis(delay)));
        used(now);
        Some(way)
    }
}
