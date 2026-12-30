use super::*;
use std::sync::Arc;

#[derive(Default)]
struct Fake {
    reads: Mutex<Vec<u32>>,
    sample: Mutex<Option<Raw>>,
    speeds: Mutex<Vec<[u16; 2]>>,
}

impl Device for Arc<Fake> {
    fn read(&self, slot: u32) -> Option<Raw> {
        self.reads.lock().unwrap().push(slot);
        self.sample.lock().unwrap().take()
    }
    fn motors(&self, _: u32, speeds: [u16; 2]) {
        self.speeds.lock().unwrap().push(speeds);
    }
}

fn sample(buttons: u16) -> Raw {
    Raw {
        buttons,
        ..Raw::default()
    }
}

#[test]
fn round_dead_zones_start_at_zero_and_keep_the_angle() {
    for dead in [0.24, 0.20] {
        let edge = (dead * 32767.) as i16;
        assert_eq!(stick([edge, 0], dead), Vec2::ZERO);
        assert!(stick([edge + 1, 0], dead).length() < 0.0001);
        assert!(stick([edge, edge], dead).length() > 0.);
        let half = ((dead + 1.) * 0.5 * 32767.) as i16;
        assert!((stick([0, half], dead).y - 0.5).abs() < 0.0001);
        let corner = stick([i16::MIN; 2], dead);
        assert!(corner.abs_diff_eq(-Vec2::ONE.normalize(), 1e-6));
    }
}

#[test]
fn triggers_have_two_limits() {
    let mut held = 0;
    for (value, down) in [(89, false), (90, true), (51, true), (50, false)] {
        let mut raw = sample(A);
        raw.triggers = [value; 2];
        held = State::read(raw, held).buttons;
        assert_eq!(held, if down { A | LT | RT } else { A });
    }
}

#[test]
fn a_picture_never_waits_for_an_empty_slot() {
    let fake = Arc::new(Fake::default());
    let feed = Feed::new(fake.clone());
    let mut reader = Reader::default();
    let now = Instant::now();
    let start = Instant::now();
    reader.poll(&feed, now);
    assert!(start.elapsed() < SAMPLE);
    let mut pad = Pad::default();
    let start = Instant::now();
    reader.poll(&feed, now + SAMPLE);
    assert!(pad.take(&feed).is_none());
    assert!(start.elapsed() < SAMPLE);
    for i in 1..=4 {
        reader.poll(&feed, now + SEARCH * i - SAMPLE);
        reader.poll(&feed, now + SEARCH * i);
    }
    assert_eq!(*fake.reads.lock().unwrap(), [0, 1, 2, 3, 0]);
}

#[test]
fn both_edges_survive_between_pictures_and_unplugging_lets_go() {
    let fake = Arc::new(Fake::default());
    let feed = Feed::new(fake.clone());
    let mut reader = Reader::default();
    let mut pad = Pad::default();
    let now = Instant::now();
    let mut poll = |i, raw| {
        *fake.sample.lock().unwrap() = raw;
        reader.poll(&feed, now + SAMPLE * i);
    };
    poll(0, Some(sample(A)));
    poll(1, Some(sample(0)));
    let down = pad.take(&feed).unwrap();
    let up = pad.take(&feed).unwrap();
    assert!(down.pressed(A) && up.released(A) && up.at > down.at);
    assert!(pad.take(&feed).is_none());
    let mut raw = sample(LS | X);
    raw.left = [32767, 0];
    raw.right = [0, 32767];
    raw.triggers = [255; 2];
    poll(2, Some(raw));
    assert!(pad.take(&feed).unwrap().pressed(RT));
    assert!(pad.runs());
    feed.shake(1., 0.5, 1.);
    poll(3, None);
    let lost = pad.take(&feed).unwrap();
    assert!(lost.lost && lost.released(X) && lost.released(RT) && lost.released(LT));
    assert_eq!(lost.now, State::default());
    assert!(!pad.runs());
    assert_eq!(*fake.speeds.lock().unwrap(), [[65535, 32767], [0, 0]]);
}

#[test]
fn the_motors_stop_on_time_or_early() {
    let fake = Arc::new(Fake::default());
    let feed = Feed::new(fake.clone());
    feed.connect(Some(2));
    let now = Instant::now();
    feed.shake(1., 0., 1.);
    feed.expire(now);
    assert_eq!(fake.speeds.lock().unwrap().len(), 1);
    feed.expire(now + SEARCH);
    feed.shake(0., 1., 1.);
    feed.shake(0., 0., 0.);
    assert_eq!(
        *fake.speeds.lock().unwrap(),
        [[65535, 0], [0, 0], [0, 65535], [0, 0]]
    );
}

#[test]
fn the_stick_click_lasts_until_centre_and_focus_requires_a_fresh_press() {
    let feed = Feed::new(Arc::new(Fake::default()));
    let mut pad = Pad::default();
    let give = |buttons, left| {
        let state = State {
            buttons,
            left,
            right: Vec2::ZERO,
        };
        feed.changes.force_push((Instant::now(), Some(state)));
    };
    give(LS, Vec2::Y);
    give(0, Vec2::Y);
    give(0, Vec2::ZERO);
    for run in [true, true, false] {
        pad.take(&feed).unwrap();
        assert_eq!(pad.runs(), run);
    }
    give(LB | Y, Vec2::X);
    pad.take(&feed).unwrap();
    assert!(pad.runs());
    pad.reset();
    assert_eq!(pad.state, State::default());
    assert!(!pad.runs());
    give(Y, Vec2::X);
    assert_eq!(pad.take(&feed).unwrap().now, State::default());
    give(0, Vec2::ZERO);
    give(Y, Vec2::X);
    pad.take(&feed).unwrap();
    assert!(pad.take(&feed).unwrap().pressed(Y));
}

#[test]
fn the_trigger_that_takes_the_mouse_is_quiet_until_released() {
    let feed = Feed::new(Arc::new(Fake::default()));
    let mut pad = Pad::default();
    for buttons in [RT, RT | X, 0, RT] {
        let state = State {
            buttons,
            ..State::default()
        };
        feed.changes.force_push((Instant::now(), Some(state)));
    }
    pad.take(&feed).unwrap();
    pad.silence(RT);
    assert_eq!(pad.state.buttons, 0);
    assert_eq!(pad.take(&feed).unwrap().now.buttons, X);
    assert!(!pad.take(&feed).unwrap().released(RT));
    assert!(pad.take(&feed).unwrap().pressed(RT));
}

#[test]
fn directions_repeat_after_a_pause() {
    let mut pad = Pad::default();
    pad.state.buttons = RIGHT;
    let start = Instant::now();
    for ms in [0, 349, 350, 459, 460] {
        let way = pad.direction(start + Duration::from_millis(ms));
        assert_eq!(way, matches!(ms, 0 | 350 | 460).then_some([1, 0]));
    }
    pad.state.buttons = 0;
    pad.state.left = Vec2::Y;
    assert_eq!(pad.direction(start + SEARCH), Some([0, -1]));
}

#[test]
fn hints_follow_the_last_hand_and_ignore_a_mouse_tremor() {
    let earlier = Instant::now() - SAMPLE;
    keyboard();
    used(earlier);
    assert!(!hints());
    let feed = Feed::new(Arc::new(Fake::default()));
    let mut pad = Pad::default();
    for key in [A, X] {
        assert!(!hints());
        let state = State {
            buttons: key,
            ..State::default()
        };
        feed.changes.force_push((Instant::now(), Some(state)));
        pad.take(&feed).unwrap();
        mouse((1., -2.));
        assert!(hints());
        if key == A {
            mouse((4., 0.));
        } else {
            keyboard();
        }
        assert!(!hints());
    }
}
