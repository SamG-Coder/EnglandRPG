//! The way of the sun over the day and the days of the next two weeks, as the
//! page has them above and below its list.
use super::{
    canvas::{Canvas, Picture},
    page::{OCHRE, ROSE, frame},
    store::{Hand, Ink, PLAN},
    today::Heading,
};

const WEEK: [&str; 7] = ["M", "T", "W", "T", "F", "S", "S"];

/// Two weeks in squares on the last ruled line. Feasts and Sundays are red.
pub fn days(canvas: &mut Canvas, day: Heading) {
    let left = PLAN.left + 2.;
    let wide = (PLAN.split - 10. - left) / day.days.len() as f32;
    let top = PLAN.rows + PLAN.row * (PLAN.count - 1) as f32;
    for (i, it) in day.days.into_iter().enumerate() {
        let Some(it) = it else {
            continue;
        };
        let x = left + wide * i as f32;
        let ring = [x + 2., top + 5., x + wide - 2., top + PLAN.row - 5.];
        if it.red {
            canvas.wash(ring, ROSE, 0.34);
        }
        if i == 0 {
            canvas.wash(ring, OCHRE, 0.4);
            frame(canvas, ring, 1.8);
        } else {
            let foot = [x, top + PLAN.row - 6.];
            canvas.line([x, top + 8.], foot, 1.3, Ink::Brown, 0.4);
        }
        let ink = if it.red { Ink::Red } else { Ink::Brown };
        let middle = x + 0.5 * wide;
        let name = WEEK[usize::from(it.weekday) % 7];
        canvas.write_at(Hand::Book, name, [middle, top + 28.], 14., ink);
        let date = it.date.to_string();
        canvas.write_at(Hand::Book, &date, [middle, top + 62.], 22., ink);
        // One mark is enough for a square. What he owes comes first.
        let mark = [
            (it.due, "tally", 34.),
            (it.promise, "promise", 34.),
            (it.work, "anvil", 30.),
            (it.red, "feast", 20.),
        ];
        if let Some((_, sign, high)) = mark.into_iter().find(|(there, ..)| *there) {
            canvas.picture(Picture::named(sign), [middle, top + 79.], high);
        }
    }
}

/// The way of the sun with the place where it stands, and what waits at its
/// hour. The hours behind him are red.
pub fn sun(canvas: &mut Canvas, day: Heading) {
    let [left, right] = [PLAN.left + 40., PLAN.split - 44.];
    let ground = PLAN.rows + 150.;
    let light = day.light.map(f32::from);
    // A little of the night on both sides.
    let from = (light[0] - 100.).max(0.);
    let to = (light[1] + 160.).min(1439.);
    let x = |minute: f32| left + (right - left) * ((minute - from) / (to - from)).clamp(0., 1.);
    let up = |minute: f32| {
        let t = (minute - light[0]) / (light[1] - light[0]).max(1.);
        ground - 108. * (std::f32::consts::PI * t).sin().max(0.)
    };
    canvas.line(
        [left - 34., ground],
        [right + 34., ground],
        2.,
        Ink::Brown,
        0.9,
    );
    for (minute, word) in [(light[0], "sunrise"), (720., "noon"), (light[1], "sunset")] {
        let x = x(minute);
        canvas.line([x, ground - 9.], [x, ground + 9.], 2.2, Ink::Brown, 0.9);
        canvas.write_at(Hand::Book, word, [x, ground + 36.], 19., Ink::Brown);
    }
    // The dots of the way leave room for whatever lies on it.
    let mut taken = vec![];
    let mut last = f32::MIN;
    for (minute, picture) in day.hours.into_iter().flatten() {
        let at = x(f32::from(minute)).max(last + 56.);
        if at < right + 30. {
            let at = [at, ground - 30.];
            canvas.picture(picture, at, 44.);
            taken.push((at, 24.));
            last = at[0];
        }
    }
    let now = f32::from(day.now);
    let shines = (light[0]..=light[1]).contains(&now);
    let at = [x(now), if shines { up(now) } else { ground - 62. }];
    let sign = if shines { "noon" } else { "night" };
    canvas.picture(Picture::named(sign), at, 78.);
    taken.push((at, 41.));
    for minute in (0..=1440).step_by(20).map(|n| n as f32) {
        let at = [x(minute), up(minute)];
        let free =
            |(there, room): &([f32; 2], f32)| (at[0] - there[0]).hypot(at[1] - there[1]) > *room;
        if (light[0]..=light[1]).contains(&minute) && taken.iter().all(free) {
            let ink = if minute < now { Ink::Red } else { Ink::Brown };
            let radius = if minute % 60. < 1. { 4.6 } else { 2.2 };
            canvas.dot(at, radius, ink, 0.9);
        }
    }
}
