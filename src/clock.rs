//! Named CPU sections for the speed figures. A lap closes the section that
//! began at the previous one, so a frame's laps add up to the whole frame.
//! Ordinary play never starts the clock and a lap is one thread-local check.
use std::{cell::RefCell, time::Instant};

/// Milliseconds by name, in the order the names first occurred.
pub(crate) type Row = Vec<(&'static str, f64)>;

struct Clock {
    last: Instant,
    row: Row,
}

thread_local! {
    static CLOCK: RefCell<Option<Clock>> = const { RefCell::new(None) };
}

/// A section can recur within a frame, once per actor or fixed step.
pub(crate) fn add(row: &mut Row, name: &'static str, ms: f64) {
    match row.iter_mut().find(|(known, _)| *known == name) {
        Some((_, total)) => *total += ms,
        None => row.push((name, ms)),
    }
}

pub(crate) fn start() {
    CLOCK.set(Some(Clock {
        last: Instant::now(),
        row: Row::new(),
    }));
}

pub(crate) fn lap(name: &'static str) {
    CLOCK.with_borrow_mut(|clock| {
        if let Some(c) = clock {
            let now = Instant::now();
            add(&mut c.row, name, (now - c.last).as_secs_f64() * 1e3);
            c.last = now;
        }
    });
}

/// Hand over the finished frame. Empty unless the clock was started.
pub(crate) fn take() -> Row {
    CLOCK.with_borrow_mut(|clock| {
        clock
            .as_mut()
            .map(|c| std::mem::take(&mut c.row))
            .unwrap_or_default()
    })
}

#[test]
fn laps_cover_the_frame_and_repeat_by_name() {
    lap("ignored");
    assert!(take().is_empty());
    let begin = Instant::now();
    start();
    for name in ["cloth", "encode", "cloth"] {
        std::thread::sleep(std::time::Duration::from_millis(2));
        lap(name);
    }
    let whole = begin.elapsed().as_secs_f64() * 1e3;
    let row = take();
    assert_eq!(
        row.iter().map(|r| r.0).collect::<Vec<_>>(),
        ["cloth", "encode"]
    );
    let sum = row.iter().map(|r| r.1).sum::<f64>();
    assert!(row[0].1 >= 4. && row[1].1 >= 2. && sum <= whole);
    assert!(take().is_empty());
}
