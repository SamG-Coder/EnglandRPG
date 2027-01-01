//! Every page of the book. The list stands on the left with a picture for each
//! entry, the chosen one on the right (`aside`), and at the foot lies what he
//! has in his purse.
use super::{
    aside,
    canvas::{Canvas, Picture},
    hours, money,
    store::{self, Hand, Ink, PLAN, Ready},
};
use crate::{
    legend::compass,
    menu::{Action, PackRow, PackView, Page, Rect, Shelf, Stock},
    parish::goals::Kind,
};
use std::cmp::Ordering;

/// Heights of a small letter: the names of the list, the lines about a thing,
/// whatever stands beside something else, and headings.
const NAME: f32 = 31.;
pub const NOTE: f32 = 29.;
pub const LESS: f32 = 22.;
pub const HEAD: f32 = 38.;
/// A name with something below it, and one that needs two lines.
pub const SMALLER: [f32; 2] = [27., 26.];
/// Where names begin, and where the amounts end.
const NAMES: f32 = 236.;
const AMOUNTS: f32 = 22.;
/// How long a name over the list can be.
pub const NAMED: f32 = 560.;
/// Coins beside a price, and how far they can reach.
const COIN: f32 = 41.;
const COINS: f32 = 178.;
/// Pictures in the list and on the tabs.
/// Cuts on the stick of a skill, one for each level that there is.
pub const LEVELS: usize = 20;
const SMALL: f32 = 82.;
const SIGN: f32 = 76.;
/// How strong the wash is behind whatever he points at, and how much larger its
/// picture.
const LIT: f32 = 0.55;
const LARGER: f32 = 1.13;
/// Paint over the skin: ochre for what he looks at, and red.
pub const OCHRE: [f32; 3] = [0.05, 0.17, 0.60];
pub const ROSE: [f32; 3] = [0.04, 0.36, 0.42];

/// How long a name in the list can be beside the widest amount.
#[cfg(test)]
pub fn least_room() -> f32 {
    let wide = Canvas::length(Hand::Book, "£3 19s 11¾d", NOTE).max(COINS);
    PLAN.split - AMOUNTS - wide - 18. - NAMES
}

/// What the pages need at once.
pub fn warm(ready: &mut Ready) {
    let unit = ready.size[1] as f32 / PLAN.size[1];
    for sign in (0..).map_while(store::sign) {
        for high in [SMALL, COIN] {
            ready.picture(sign, high * unit);
        }
    }
    for shelf in [Shelf::PACK, Shelf::TRADE, Shelf::CHEST].concat() {
        let sign = Picture::named(shelf.sign()).sign;
        for high in [SIGN, aside::LARGE] {
            ready.picture(sign, high * unit);
        }
    }
    for (hand, high) in [
        (Hand::Book, NAME),
        (Hand::Book, NOTE),
        (Hand::Book, LESS),
        (Hand::Book, SMALLER[0]),
        (Hand::Book, SMALLER[1]),
        (Hand::Text, HEAD),
    ] {
        for (sign, turn) in (' '..='~').flat_map(|sign| [0, 1, 2].map(|turn| (sign, turn))) {
            ready.letter(hand, sign, turn, high * unit);
        }
    }
}

pub fn draw(canvas: &mut Canvas, view: PackView, stock: Option<Stock>, hover: Option<Action>) {
    tabs(canvas, view, hover);
    if let Some(stock) = stock {
        title(canvas, stock.who, view.shelf.title());
        if let Some(day) = stock.day {
            if view.shelf == Shelf::Today {
                hours::sun(canvas, day);
            }
            hours::days(canvas, day);
        }
        list(canvas, view, stock, hover);
        match view.chosen(stock, hover) {
            Some((_, row)) => aside::about(canvas, row),
            None => aside::hints(canvas, view.shelf),
        }
        foot(canvas, view, stock, hover);
    }
    close(canvas, hover);
}

/// A thin wash behind whatever he points at.
fn light(canvas: &mut Canvas, Rect(x, y, w, h): Rect) {
    let [x, y, w, h] = [x, y, w, h].map(|v| v as f32);
    canvas.wash([x + 3., y + 4., x + w - 3., y + h - 3.], OCHRE, LIT);
}

/// Whatever he points at is written in red.
fn ink(over: bool) -> Ink {
    if over { Ink::Red } else { Ink::Brown }
}

/// Red lines round something, that cross at the corners as on the maps.
pub fn frame(canvas: &mut Canvas, [x0, y0, x1, y1]: [f32; 4], wide: f32) {
    let o = 5.;
    for (a, b) in [
        ([x0 - o, y0], [x1 + o, y0]),
        ([x0 - o, y1], [x1 + o, y1]),
        ([x0, y0 - o], [x0, y1 + o]),
        ([x1, y0 - o], [x1, y1 + o]),
    ] {
        canvas.line(a, b, wide, Ink::Red, 0.85);
    }
}

fn tabs(canvas: &mut Canvas, view: PackView, hover: Option<Action>) {
    for (i, &shelf) in view.shelf.beside().iter().enumerate() {
        let Rect(x, y, w, h) = view.tab(i);
        let [x, y, w, h] = [x, y, w, h].map(|v| v as f32);
        let own = shelf == view.shelf.tab();
        let to = Action::Open(Page::Pack(PackView { shelf, first: 0 }));
        let ring = [x + 8., y + 6., x + w - 8., y + h - 2.];
        if own {
            canvas.wash(ring, OCHRE, 0.42);
            frame(canvas, ring, 2.1);
        }
        let here = |it| matches!(it, Action::Open(Page::Pack(it)) if it == view);
        let over = hover == Some(to) || own && hover.is_some_and(here);
        if over {
            canvas.wash(ring, OCHRE, if own { 0.3 } else { LIT });
        }
        let middle = x + 0.5 * w;
        let sign = Picture::named(shelf.sign());
        let size = if over { LARGER * SIGN } else { SIGN };
        canvas.picture(sign, [middle, y + 52.], size);
        let ink = ink(own || over);
        canvas.write_at(Hand::Book, shelf.name(), [middle, y + 135.], LESS + 2., ink);
    }
}

/// The name in the old hand with a large first letter, and what the page is
/// about in red.
fn title(canvas: &mut Canvas, who: &str, what: &str) {
    let (left, line) = (PLAN.left + 8., PLAN.rows - 24.);
    let mut letters = who.chars();
    let first = letters.next();
    // A long name is written smaller.
    let share = (NAMED / Canvas::length(Hand::Text, who, HEAD).max(1.)).min(1.);
    let begun = first.and_then(|first| canvas.first(first, [left, line + 1.], 62. * share));
    let (at, rest) = match begun {
        Some(at) => (at, letters.as_str()),
        None => (left, who),
    };
    let at = canvas.write(Hand::Text, rest, [at, line], HEAD * share, Ink::Brown);
    let room = PLAN.split - 16. - at - 20.;
    let high = NOTE * (room / Canvas::length(Hand::Book, what, NOTE)).clamp(0.6, 1.);
    canvas.write(Hand::Book, what, [at + 20., line], high, Ink::Red);
}

fn list(canvas: &mut Canvas, view: PackView, stock: Stock, hover: Option<Action>) {
    if stock.count == 0 {
        let Rect(_, y, _, h) = view.line(0);
        let at = [PLAN.left + 14., (y + h) as f32 - 36.];
        canvas.write(Hand::Book, view.shelf.empty(), at, NAME, Ink::Brown);
    }
    if view.shelf.has_quests() {
        parts(canvas, view, hover);
    }
    for (i, row) in stock.rows.into_iter().flatten().enumerate() {
        let place = view.line(i);
        let at = view.first + i as u8;
        if let Some(seal) = row.seal {
            let over = matches!(hover, Some(Action::Use(it) | Action::Mark(it, _)) if it == at);
            if over {
                let Rect(x, y, w, h) = place;
                light(canvas, Rect(x + 54, y, w - 54, h));
            }
            quest(canvas, place, row, over);
            let Rect(_, y, _, h) = place;
            let middle = [PLAN.left + 56., y as f32 + 0.5 * h as f32];
            let large = if over { 2.15 * LARGER } else { 2.15 };
            let sheet = compass::seal(large * canvas.unit, seal, false);
            canvas.seal(&sheet, middle);
            for n in (0..2).filter(|_| view.shelf == Shelf::Quests) {
                let on = [row.shown, seal.focus][n];
                let over = hover == Some(Action::Mark(at, n == 1));
                tick(canvas, view.mark(i, n), ["Map", "Focus"][n], on, over);
            }
            continue;
        }
        if hover == Some(Action::Use(at)) {
            let Rect(x, y, w, h) = place;
            light(canvas, Rect(x + 54, y, w - 54, h));
            let hand = [x as f32 + 22., (y + h / 2) as f32];
            canvas.picture(Picture::named("pointer"), hand, 66.);
        }
        let over = hover == Some(Action::Use(at));
        entry(canvas, place, row, stock.ways[i], over);
    }
}

/// What has to be done, and what is done.
fn parts(canvas: &mut Canvas, view: PackView, hover: Option<Action>) {
    for (i, (shelf, name)) in PackView::PARTS.into_iter().enumerate() {
        let Rect(x, y, w, h) = view.part(i);
        let [x, y, w, h] = [x, y, w, h].map(|v| v as f32);
        let own = shelf == view.shelf;
        let to = Action::Open(Page::Pack(PackView { shelf, first: 0 }));
        let ring = [x + 10., y + 14., x + w - 10., y + h - 14.];
        if own {
            canvas.wash(ring, OCHRE, 0.42);
            frame(canvas, ring, 1.9);
        }
        let over = hover == Some(to);
        if over {
            canvas.wash(ring, OCHRE, if own { 0.3 } else { LIT });
        }
        let ink = ink(own || over);
        canvas.write_at(
            Hand::Book,
            name,
            [x + 0.5 * w, y + 0.5 * h + 11.],
            NOTE,
            ink,
        );
    }
}

/// A quest in the list: its name, and where he is with it.
fn quest(canvas: &mut Canvas, Rect(_, y, _, h): Rect, row: PackRow, over: bool) {
    let (y, h) = (y as f32, h as f32);
    let room = PLAN.split - 12. - 152. - 12. - NAMES;
    for (text, line, high, ink) in [
        (row.name, y + 45., SMALLER[0], ink(over)),
        (row.with, y + h - 19., LESS, Ink::Brown),
    ] {
        let long = Canvas::length(Hand::Book, text, high);
        let high = high * (room / long.max(1.)).min(1.);
        canvas.write(Hand::Book, text, [NAMES, line], high, ink);
    }
}

/// A box that he can tick, and what it is for.
fn tick(canvas: &mut Canvas, Rect(x, y, w, h): Rect, name: &str, on: bool, over: bool) {
    let [x, y, w, h] = [x, y, w, h].map(|v| v as f32);
    if over {
        canvas.wash([x, y, x + w - 4., y + h], OCHRE, 0.45);
    }
    let (left, side) = (x + 10., 26.);
    let top = y + 0.5 * (h - side);
    let [right, foot] = [left + side, top + side];
    for (a, b) in [
        ([left, top], [right, top]),
        ([left, foot], [right, foot]),
        ([left, top], [left, foot]),
        ([right, top], [right, foot]),
    ] {
        canvas.line(a, b, if over { 2.8 } else { 1.9 }, ink(over), 0.9);
    }
    if on {
        let low = [left + 11., foot - 5.];
        canvas.line([left + 4., top + 12.], low, 3.6, Ink::Red, 0.95);
        canvas.line(low, [right + 4., top - 4.], 3.2, Ink::Red, 0.95);
    }
    let ink = ink(on || over);
    canvas.write(Hand::Book, name, [right + 12., y + 0.5 * h + 8.], LESS, ink);
}

/// What the colours of the seals mean.
fn colours(canvas: &mut Canvas) {
    let (left, top) = (PLAN.left + 30., PLAN.band[1] + 58.);
    for (n, kind) in Kind::ALL.into_iter().enumerate() {
        let at = [left + 330. * (n % 3) as f32, top + 70. * (n / 3) as f32];
        let sheet = compass::colour(1.15 * canvas.unit, kind);
        canvas.seal(&sheet, at);
        let words = [at[0] + 34., at[1] + 10.];
        canvas.write(Hand::Book, kind.name(), words, NOTE, Ink::Brown);
    }
}

fn entry(canvas: &mut Canvas, Rect(_, y, _, h): Rect, row: PackRow, way: Option<u8>, over: bool) {
    let named = ink(over);
    let (y, h) = (y as f32, h as f32);
    let used = matches!(
        row.place,
        "worn" | "at your side" | "in your hand" | "on your shoulder" | "beside you"
    );
    let middle = [PLAN.left + 56., y + 0.5 * h];
    if used {
        // What he has on him is marked round its picture.
        let ring = [middle[0] - 50., y + 5., middle[0] + 50., y + h - 4.];
        canvas.wash(ring, ROSE, 0.30);
        frame(canvas, ring, 1.7);
    }
    let size = if over { LARGER * SMALL } else { SMALL };
    canvas.picture(row.picture, middle, size);
    if row.done {
        let corner = [middle[0] + 34., y + h - 26.];
        canvas.picture(Picture::named("done"), corner, 50.);
    }
    let room = AMOUNTS + amount(canvas, y, h, &row);
    let room = PLAN.split - room - 18. - NAMES;
    // Something stands below the name, unless the name itself needs the line.
    let paid = row.coins.is_some_and(|sum| sum > 0);
    let more = row.amount.split_once(" and ").filter(|_| paid);
    let with = match (row.with, more) {
        (with, None) => with.to_owned(),
        ("", Some((_, more))) => format!("with {more}"),
        (with, Some((_, more))) => format!("{with}, with {more}"),
    };
    let (below, ink) = if with.is_empty() && paid {
        (row.place, Ink::Red)
    } else {
        (with.as_str(), Ink::Brown)
    };
    let fits = |high: &f32| Canvas::lines(Hand::Book, row.name, *high, room).len() == 1;
    let alone = below.is_empty() && way.is_none();
    if let Some(high) = [NAME, SMALLER[0]].into_iter().find(fits).filter(|_| alone) {
        let at = [NAMES, y + 0.5 * h + 13.];
        canvas.write(Hand::Book, row.name, at, high, named);
    } else if fits(&SMALLER[0]) {
        canvas.write(Hand::Book, row.name, [NAMES, y + 45.], SMALLER[0], named);
        let long = Canvas::length(Hand::Book, below, LESS);
        let high = LESS * (room / long.max(1.)).min(1.);
        canvas.write(Hand::Book, below, [NAMES, y + h - 19.], high, ink);
    } else {
        let rows = Canvas::lines(Hand::Book, row.name, SMALLER[1], room);
        for (k, text) in rows.iter().take(2).enumerate() {
            let line = y + 43. + 42. * k as f32;
            canvas.write(Hand::Book, text, [NAMES, line], SMALLER[1], named);
        }
    }
    if let Some(way) = way {
        cuts(canvas, [NAMES, y + h - 12.], 372., row.level, way);
    }
}

/// On the right the price with its coins above it, or the weight with the
/// place where he has it. Returns how much room that takes.
fn amount(canvas: &mut Canvas, y: f32, h: f32, row: &PackRow) -> f32 {
    let right = PLAN.split - AMOUNTS;
    let paid = row.coins.filter(|sum| *sum > 0);
    let sum = match row.amount.split_once(" and ") {
        Some((sum, _)) if paid.is_some() => sum,
        _ => row.amount,
    };
    let above = paid.is_some() || !row.place.is_empty();
    let line = y + if above { h - 17. } else { 0.5 * h + 12. };
    let mut left = canvas.write_to(Hand::Book, sum, [right, line], NOTE, Ink::Brown);
    if let Some(sum) = paid {
        let all = money::fewest(sum);
        let from = right - money::reach(all, COIN, COINS);
        money::lay(canvas, all, [from, y + 25.], COIN, COINS);
        left = left.min(from);
    } else if above {
        let at = [right, y + 34.];
        left = left.min(canvas.write_to(Hand::Book, row.place, at, LESS, Ink::Red));
    }
    right - left
}

/// Cuts as on a tally, one for each level there is. Those that he has are red,
/// and the next one grows with `way`, in hundredths.
fn cuts(canvas: &mut Canvas, [x, y]: [f32; 2], wide: f32, level: u8, way: u8) {
    canvas.line([x, y], [x + wide, y], 1.6, Ink::Brown, 0.8);
    for i in 0..LEVELS {
        let at = x + 8. + (wide - 16.) * i as f32 / (LEVELS - 1) as f32;
        let high = if i % 5 == 4 { 26. } else { 19. };
        let had = match i.cmp(&usize::from(level)) {
            Ordering::Less => 1.,
            Ordering::Equal => f32::from(way) / 100.,
            Ordering::Greater => 0.,
        };
        if had < 1. {
            canvas.line([at, y - high], [at, y], 1.8, Ink::Brown, 0.4);
        }
        if had * high > 2. {
            canvas.line([at, y - had * high], [at, y], 4.6, Ink::Red, 1.);
        }
    }
}

fn foot(canvas: &mut Canvas, view: PackView, stock: Stock, hover: Option<Action>) {
    if view.shelf.has_quests() {
        colours(canvas);
        if usize::from(stock.count) > view.rows() {
            pages(canvas, view, stock.count, hover);
        }
        return;
    }
    let top = PLAN.band[1];
    let left = PLAN.left + 6.;
    money::lay(canvas, stock.counts, [left, top + 58.], 84., 540.);
    let line = top + 154.;
    let at = canvas.write(Hand::Book, stock.purse, [left, line], HEAD, Ink::Brown);
    let at = [at + 16., line];
    canvas.write(Hand::Book, "in your purse", at, LESS, Ink::Brown);
    let told = Canvas::lines(Hand::Book, stock.coins, LESS, PLAN.split - left - 10.);
    for (k, row) in told.into_iter().take(2).enumerate() {
        let at = [left, line + 41. + 36. * k as f32];
        canvas.write(Hand::Book, row, at, LESS, Ink::Brown);
    }
    let x = PLAN.split + 84.;
    canvas.picture(Picture::named("balance"), [x, top + 76.], 104.);
    let at = [x + 82., top + 58.];
    canvas.write(Hand::Book, "All you carry", at, LESS, Ink::Brown);
    canvas.write(
        Hand::Book,
        stock.load,
        [at[0], top + 118.],
        HEAD,
        Ink::Brown,
    );
    if usize::from(stock.count) > view.rows() {
        pages(canvas, view, stock.count, hover);
    }
}

/// The way through a list that is longer than the page.
fn pages(canvas: &mut Canvas, view: PackView, count: u8, hover: Option<Action>) {
    for (i, (name, by)) in [("up", -1), ("down", 1)].into_iter().enumerate() {
        let place = PackView::arrow(i as i32);
        if view.scroll(by, count) == view {
            continue;
        }
        let over = matches!(hover, Some(Action::Scroll(to)) if to.signum() == by);
        if over {
            light(canvas, place);
        }
        let Rect(x, y, w, h) = place;
        let middle = [x + w / 2, y + h / 2].map(|v| v as f32);
        canvas.picture(
            Picture::named(name),
            middle,
            if over { 1.25 * 48. } else { 48. },
        );
    }
    let first = usize::from(view.first) + 1;
    let last = (first + view.rows() - 1).min(count.into());
    let text = format!("{first} to {last} of {count}");
    let Rect(_, y, _, h) = PackView::arrow(0);
    let at = [PLAN.split - 10., (y + h) as f32 + 30.];
    canvas.write_to(Hand::Book, &text, at, LESS, Ink::Brown);
}

fn close(canvas: &mut Canvas, hover: Option<Action>) {
    let place = PackView::close();
    let over = hover == Some(Action::Back);
    if over {
        light(canvas, place);
    }
    let [x, y, w, h] = [place.0, place.1, place.2, place.3].map(|v| v as f32);
    let wide = if over { 3.4 } else { 1.8 };
    frame(canvas, [x + 6., y + 6., x + w - 6., y + h - 6.], wide);
    let name = if crate::pad::hints() { "N" } else { "I" };
    let line = y + 0.5 * h + 13.;
    let wide = canvas.key(name, [x + 34., line], NOTE).unwrap_or(0.);
    let at = [x + 34. + wide + 16., line];
    canvas.write(Hand::Book, "Close", at, NAME, Ink::Red);
}
