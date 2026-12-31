//! Money as it lies on the table: every coin has its picture, and those that
//! are worth the most come first.
use super::{
    canvas::{Canvas, Picture},
    page::LESS,
    store::{Hand, Ink},
};
use crate::parish::money::COINS;

type Counts = [u16; COINS.len()];

/// How wide each coin is in its picture (tools/book/signs.py), and how much of
/// one is seen that lies below another of its kind.
const WIDE: [f32; COINS.len()] = [0.39, 0.52, 0.62, 0.78, 0.92, 0.68, 0.85, 0.99];
const SEEN: f32 = 0.42;
const GAP: f32 = 0.05;
/// More of one kind are told and not drawn.
const MOST: u16 = 6;
const TOLD: f32 = 0.62;

/// The fewest coins for a sum.
pub fn fewest(sum: u32) -> Counts {
    let mut left = sum;
    let mut counts = Counts::default();
    for (n, (worth, ..)) in counts.iter_mut().zip(COINS).rev() {
        *n = (left / worth).min(u32::from(u16::MAX)) as u16;
        left %= worth;
    }
    counts
}

/// Where each coin lies, from the first one on, for coins of the height one:
/// its kind, its middle, and whether it is the last of its kind. Then how far
/// all of them reach.
fn laid(counts: Counts) -> (Vec<(usize, f32, bool)>, f32) {
    let (mut x, mut all) = (0., vec![]);
    for (kind, &n) in counts.iter().enumerate().rev().filter(|(_, n)| **n > 0) {
        let shown = n.min(MOST);
        for k in 0..shown {
            let last = k + 1 == shown;
            all.push((kind, x + 0.5 * WIDE[kind], last));
            x += WIDE[kind] * if last { 1. } else { SEEN };
        }
        x += if n > MOST { TOLD } else { GAP };
    }
    (all, x)
}

/// How far they reach if they are so high, and no farther than `most`.
pub fn reach(counts: Counts, high: f32, most: f32) -> f32 {
    (laid(counts).1 * high).min(most)
}

/// Lays them out from this place to the right.
pub fn lay(canvas: &mut Canvas, counts: Counts, at: [f32; 2], high: f32, most: f32) {
    let (all, long) = laid(counts);
    let high = high.min(most / long.max(0.1));
    for (kind, x, last) in all {
        let name = COINS[kind].1.replace(' ', "-");
        canvas.cover(Picture::named(&name), [at[0] + x * high, at[1]], high);
        if last && counts[kind] > MOST {
            let x = at[0] + (x + 0.5 * WIDE[kind]) * high + 4.;
            let text = format!("×{}", counts[kind]);
            canvas.write(Hand::Book, &text, [x, at[1] + 8.], LESS, Ink::Brown);
        }
    }
}

#[test]
fn a_price_is_shown_in_the_fewest_coins_and_they_never_leave_their_room() {
    use crate::parish::money::Purse;
    for sum in 0..1300 {
        let counts = fewest(sum);
        let worth: u32 = (counts.iter().zip(COINS))
            .map(|(n, c)| u32::from(*n) * c.0)
            .sum();
        assert_eq!(worth, sum);
        assert_eq!(Purse::of(sum).sum(), sum);
        assert!(reach(counts, 40., 170.) <= 170.);
    }
    assert_eq!(fewest(20), [0, 0, 1, 0, 1, 0, 0, 0]);
}
