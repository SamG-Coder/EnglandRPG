//! The coins of Edward III and sums in farthings. A sum is a whole number,
//! and what changes hands are coins.
use serde::{Deserialize, Serialize};

/// Farthings to a penny and to a shilling.
pub const PENNY: u32 = 4;
pub const SHILLING: u32 = 12 * PENNY;

/// What each coin is worth and what it is called, one and many. Every coin
/// is worth a whole number of the one before it.
pub const COINS: [(u32, &str, &str); 8] = [
    (1, "farthing", "farthings"),
    (2, "halfpenny", "halfpennies"),
    (4, "penny", "pennies"),
    (8, "halfgroat", "halfgroats"),
    (16, "groat", "groats"),
    (80, "quarter noble", "quarter nobles"),
    (160, "half noble", "half nobles"),
    (320, "noble", "nobles"),
];

/// How many of each coin.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(transparent)]
pub struct Purse([u32; COINS.len()]);

impl Purse {
    /// A sum in as few coins as it takes.
    pub fn of(sum: u32) -> Self {
        let mut it = Self::default();
        let mut left = sum;
        for (n, (worth, ..)) in it.0.iter_mut().zip(COINS).rev() {
            *n = left / worth;
            left %= worth;
        }
        it
    }

    pub fn coins(self) -> [u32; COINS.len()] {
        self.0
    }

    pub fn sum(self) -> u32 {
        (self.0.iter().zip(COINS)).fold(0, |sum, (n, c)| sum.saturating_add(n.saturating_mul(c.0)))
    }

    pub fn add(&mut self, other: Self) {
        for (n, more) in self.0.iter_mut().zip(other.0) {
            *n = n.saturating_add(more);
        }
    }

    /// Take a sum out of the purse. Without the right coins he gives more
    /// and gets change. Nothing happens if he does not have enough.
    #[must_use]
    pub fn pay(&mut self, sum: u32) -> bool {
        if self.sum() < sum {
            return false;
        }
        let mut left = sum;
        for (n, (worth, ..)) in self.0.iter_mut().zip(COINS).rev() {
            let used = (*n).min(left / worth);
            *n -= used;
            left -= used * worth;
        }
        if left > 0 {
            // Only coins worth more than the rest are left over.
            let (n, worth) = (self.0.iter_mut().zip(COINS))
                .filter(|(n, _)| **n > 0)
                .map(|(n, c)| (n, c.0))
                .find(|(_, worth)| *worth > left)
                .expect("the purse held enough");
            *n -= 1;
            self.add(Self::of(worth - left));
        }
        true
    }

    /// "a groat, two pennies and a farthing"
    pub fn told(self) -> String {
        const FEW: [&str; 11] = [
            "no", "a", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
        ];
        let mut parts: Vec<String> = (self.0.iter().zip(COINS).rev())
            .filter(|(n, _)| **n > 0)
            .map(|(&n, (_, one, many))| {
                let name = if n == 1 { one } else { many };
                match FEW.get(n as usize) {
                    Some(few) => format!("{few} {name}"),
                    None => format!("{n} {name}"),
                }
            })
            .collect();
        match parts.pop() {
            None => "nothing".into(),
            Some(last) if parts.is_empty() => last,
            Some(last) => format!("{} and {last}", parts.join(", ")),
        }
    }
}

/// "3s 4½d", as an account has it.
pub fn written(sum: u32) -> String {
    let (shillings, rest) = (sum / SHILLING, sum % SHILLING);
    let pence = match rest / PENNY {
        0 if rest > 0 => String::new(),
        n => n.to_string(),
    };
    let part = ["", "¼", "½", "¾"][(rest % PENNY) as usize];
    match (shillings, rest) {
        (0, _) => format!("{pence}{part}d"),
        (s, 0) => format!("{s}s"),
        (s, _) => format!("{s}s {pence}{part}d"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_sum_is_never_lost_or_made() {
        for held in (0..900).step_by(7) {
            for price in (0..900).step_by(11) {
                let mut purse = Purse::of(held);
                assert_eq!(purse.sum(), held);
                let paid = purse.pay(price);
                assert_eq!(paid, price <= held);
                assert_eq!(purse.sum(), if paid { held - price } else { held });
            }
        }
        // One noble buys a loaf, and he gets the rest back.
        let mut purse = Purse([0, 0, 0, 0, 0, 0, 0, 1]);
        assert!(purse.pay(1));
        assert_eq!(purse.sum(), 319);
        // Only small coins, for a large sum.
        let mut purse = Purse([3, 0, 5, 0, 0, 0, 0, 0]);
        assert!(purse.pay(22));
        assert_eq!(purse.coins(), [1, 0, 0, 0, 0, 0, 0, 0]);
    }

    #[test]
    fn every_coin_divides_the_next() {
        for pair in COINS.windows(2) {
            assert!(pair[1].0.is_multiple_of(pair[0].0));
        }
    }

    #[test]
    fn sums_are_written_and_told() {
        let shown = [0, 1, 4, 6, 56, 48, 162].map(written);
        assert_eq!(shown, ["0d", "¼d", "1d", "1½d", "1s 2d", "1s", "3s 4½d"]);
        assert_eq!(Purse::of(25).told(), "a groat, a halfgroat and a farthing");
        assert_eq!(Purse::default().told(), "nothing");
        assert_eq!(Purse([0, 0, 12, 0, 0, 0, 0, 0]).told(), "12 pennies");
    }
}
