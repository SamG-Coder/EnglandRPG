//! What he wears and has on him. The page shows the state as it is, and each
//! choice changes it at once, so there is nothing to apply. A thing keeps its
//! place in the list whether he wears it or not.
use super::{Action, Button, Kind, Page, Rect};

/// As many things as the page shows at a time.
pub const ROWS: usize = 8;
const TOP: i32 = 176;
const STEP: i32 = 34;
/// Rows that the two arrows below the list go up or down.
const LEAP: i8 = 4;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Shelf {
    Clothes,
    Arms,
    Rest,
}

impl Shelf {
    pub const ALL: [Self; 3] = [Self::Clothes, Self::Arms, Self::Rest];

    fn name(self) -> &'static str {
        match self {
            Self::Clothes => "Clothes",
            Self::Arms => "Arms",
            Self::Rest => "Other things",
        }
    }

    pub(super) fn empty(self) -> &'static str {
        match self {
            Self::Clothes => "No clothes",
            Self::Arms => "No weapons and no armour",
            Self::Rest => "Nothing else",
        }
    }
}

/// One thing, or a heap of them.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Row {
    pub name: &'static str,
    /// Where he has it, such as "worn". Nothing if it lies in the pack.
    pub place: &'static str,
    pub weight: &'static str,
    /// Its state and whose it is, then what happens if he chooses it.
    pub notes: [&'static str; 2],
}

/// One shelf, as the page sees it, with his purse.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Stock {
    /// Those that are in view, from the first on.
    pub rows: [Option<Row>; ROWS],
    /// Everything on this shelf, in view or not.
    pub count: u8,
    pub load: &'static str,
    pub purse: &'static str,
    pub coins: &'static str,
}

/// The shelf that the page shows, and from which row on.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct View {
    pub shelf: Shelf,
    pub first: u8,
}

impl View {
    pub const START: Self = Self {
        shelf: Shelf::Clothes,
        first: 0,
    };

    /// So many rows further down, as far as there are any.
    pub fn scroll(self, by: i8, count: u8) -> Self {
        let last = usize::from(count).saturating_sub(ROWS) as i32;
        let first = i32::from(self.first) + i32::from(by);
        Self {
            first: first.clamp(0, last) as u8,
            ..self
        }
    }

    /// The next shelf, or the one before.
    pub fn beside(self, next: bool) -> Self {
        let n = Shelf::ALL.len();
        let shelf = Shelf::ALL[(self.shelf as usize + if next { 1 } else { n - 1 }) % n];
        Self { shelf, first: 0 }
    }

    /// One row up or down from this one. The list follows. Nothing where it
    /// ends.
    pub fn step(self, stock: Stock, from: Action, down: bool) -> Option<(Self, Action)> {
        let Action::Use(at) = from else {
            return None;
        };
        let to = if down { at + 1 } else { at.checked_sub(1)? };
        let first = self.first.clamp((to + 1).saturating_sub(ROWS as u8), to);
        (to < stock.count).then_some((Self { first, ..self }, Action::Use(to)))
    }

    pub(super) fn controls(self, stock: Stock, out: &mut Vec<Button>) {
        for (i, shelf) in Shelf::ALL.into_iter().enumerate() {
            let own = shelf == self.shelf;
            let view = if own { self } else { Self { shelf, first: 0 } };
            out.push(
                Button::new(
                    Action::Open(Page::Pack(view)),
                    Rect(10 + 170 * i as i32, 132, 160, 36),
                    shelf.name(),
                    Kind::Tab,
                )
                .checked(own),
            );
        }
        for (i, row) in stock.rows.into_iter().flatten().enumerate() {
            out.push(
                Button::new(
                    Action::Use(self.first + i as u8),
                    Rect(10, TOP + STEP * i as i32, 500, STEP - 1),
                    row.name,
                    Kind::Thing(row.place),
                )
                .detail(row.weight)
                .checked(!row.place.is_empty()),
            );
        }
        if usize::from(stock.count) > ROWS {
            for (x, by, label) in [(318, -LEAP, "↑"), (366, LEAP, "↓")] {
                out.push(
                    Button::new(Action::Scroll(by), Rect(x, 451, 42, 30), label, Kind::Step)
                        .enabled(self.scroll(by, stock.count) != self),
                );
            }
        }
    }

    /// Upper and lower end of the mark beside a list that is longer than the
    /// page.
    pub(super) fn bar(self, count: u8) -> Option<[i32; 2]> {
        let (rows, count) = (ROWS as i32, i32::from(count));
        let at = |row: i32| TOP + row * STEP * rows / count;
        let first = i32::from(self.first);
        (count > rows).then(|| [at(first), at(first + rows)])
    }

    /// Two plain lines for the thing that he looks at.
    pub(super) fn notes(self, stock: Stock, hover: Option<Action>) -> [&'static str; 2] {
        let row = match hover {
            Some(Action::Use(at)) => at.checked_sub(self.first),
            _ => None,
        };
        row.and_then(|row| *stock.rows.get(usize::from(row))?)
            .map_or(
                [
                    "Choose something to put it on or to take it off.",
                    "A and D or the mouse on the picture turn you round.",
                ],
                |row| row.notes,
            )
    }
}
