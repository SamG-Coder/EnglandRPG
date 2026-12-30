//! The page that names the keys of the living village, in the order in which
//! somebody new to it needs them.
pub(super) struct Group {
    pub name: &'static str,
    /// A key, and what it does.
    pub keys: &'static [[&'static str; 2]],
}

pub(super) const GROUPS: [Group; 4] = [
    Group {
        name: "WALKING",
        keys: &[
            ["W  A  S  D", "Walk"],
            ["Shift", "Run"],
            ["Mouse", "Look round"],
            ["Wheel", "Nearer and farther"],
        ],
    },
    Group {
        name: "THINGS AND PEOPLE",
        keys: &[
            ["X", "Use what is in front of you, or say yes"],
            ["N", "Say no"],
            ["I", "Clothes, arms and other things"],
            ["M", "The map"],
            ["L", "Take or put away the torch"],
            ["T", "Wait"],
        ],
    },
    Group {
        name: "RIDING",
        keys: &[
            ["X", "Get on at the saddle, or get off"],
            ["Shift", "Faster: walk, trot, gallop. She keeps to it"],
            ["S", "One gait slower, hold it to stop"],
        ],
    },
    Group {
        name: "FIGHTING",
        keys: &[
            ["Z", "Draw or put away the sword"],
            ["Hold Z", "Lay down the sword and give up"],
            ["Left button", "Strike with sword or fist, hold to hit hard"],
            ["  and mouse", "Choose the side to strike from"],
            ["Right button", "Guard with sword or forearms"],
            ["Q", "Keep facing one man, or look freely"],
            ["R", "Get up at home after a fall"],
        ],
    },
];

/// Where the first group begins, from one line to the next, from the last line
/// of a group to the next group, and how large the letters are. The button
/// below begins at `END`.
pub(super) const TOP: i32 = 145;
pub(super) const LINE: i32 = 16;
pub(super) const NEXT: i32 = 25;
pub(super) const SIZE: f32 = 15.;
#[cfg(test)]
pub(super) const END: i32 = 555;

/// Whether the page has a line for this key.
#[cfg(test)]
pub fn named(key: &str) -> bool {
    let mut all = GROUPS.iter().flat_map(|group| group.keys);
    all.any(|[keys, _]| keys.split_whitespace().any(|k| k == key))
}
