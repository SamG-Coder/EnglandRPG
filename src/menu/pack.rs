//! What he wears and has on him, what lies in his chest at home, and what
//! somebody sells and buys. The page shows the state as it is, and each choice
//! changes it at once, so there is nothing to apply. A thing keeps its place in
//! the list whether he wears it or not.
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
    /// The trade that he follows, and those that he could.
    Service,
    Debts,
    /// What he has learnt by doing it.
    Skills,
    /// What somebody sells, what he would take, what they do for each other,
    /// and what he owes him.
    Buy,
    Sell,
    Work,
    Owed,
    /// What lies in his chest, and what he could put into it.
    Inside,
    Outside,
}

impl Shelf {
    /// What he has on him.
    pub const THINGS: &[Self] = &[Self::Clothes, Self::Arms, Self::Rest];
    pub const PACK: &[Self] = &[
        Self::Clothes,
        Self::Arms,
        Self::Rest,
        Self::Service,
        Self::Debts,
        Self::Skills,
    ];
    pub const TRADE: &[Self] = &[Self::Buy, Self::Sell, Self::Work, Self::Owed];
    pub const CHEST: &[Self] = &[Self::Inside, Self::Outside];

    /// Whether it belongs to the page of somebody who trades.
    pub fn trades(self) -> bool {
        Self::TRADE.contains(&self)
    }

    /// Whether it belongs to the page of the chest.
    pub fn stores(self) -> bool {
        Self::CHEST.contains(&self)
    }

    /// All shelves of the same page, and what is written above them.
    fn beside(self) -> &'static [Self] {
        match self {
            _ if self.trades() => Self::TRADE,
            _ if self.stores() => Self::CHEST,
            _ => Self::PACK,
        }
    }

    pub(super) fn title(self) -> &'static str {
        match self {
            _ if self.trades() => "Trade",
            _ if self.stores() => "The chest",
            Self::Service => "Work",
            Self::Skills => "Skills",
            _ => "Clothes and pack",
        }
    }

    fn name(self) -> &'static str {
        match self {
            Self::Clothes => "Clothes",
            Self::Arms => "Arms",
            Self::Rest => "Things",
            Self::Buy => "Buy",
            Self::Sell => "Sell",
            Self::Work | Self::Service => "Work",
            Self::Debts | Self::Owed => "Debts",
            Self::Skills => "Skills",
            Self::Inside => "In the chest",
            Self::Outside => "On you",
        }
    }

    pub(super) fn empty(self) -> &'static str {
        match self {
            Self::Clothes => "No clothes",
            Self::Arms => "No weapons and no armour",
            Self::Rest => "Nothing else",
            Self::Buy => "Nothing for sale",
            Self::Sell => "You have nothing to sell",
            Self::Work => "No work today",
            Self::Service => "Nobody needs you",
            Self::Debts => "You owe nobody anything",
            Self::Skills => "You have learnt nothing yet",
            Self::Owed => "You owe nothing here",
            Self::Inside => "The chest is empty",
            Self::Outside => "You have nothing to put in",
        }
    }
}

/// One thing, or a heap of them.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Row {
    pub name: &'static str,
    /// Where he has it, such as "worn". Nothing if it lies in the pack.
    pub place: &'static str,
    /// Its weight or its price.
    pub amount: &'static str,
    /// Its state and whose it is, what else there is to know, and what
    /// happens if he chooses it. Some of them can be empty.
    pub notes: [&'static str; 3],
}

/// One shelf, as the page sees it, with his purse.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Stock {
    /// Who stands beside the page, in capitals.
    pub who: &'static str,
    /// Those that are in view, from the first on.
    pub rows: [Option<Row>; ROWS],
    /// Everything on this shelf, in view or not.
    pub count: u8,
    /// How much of a hundred each row in view has gone on its way to the next
    /// level. Only a skill has one.
    pub ways: [Option<u8>; ROWS],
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
    pub const TRADE: Self = Self {
        shelf: Shelf::Buy,
        first: 0,
    };
    pub const CHEST: Self = Self {
        shelf: Shelf::Inside,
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
        let all = self.shelf.beside();
        let at = all.iter().position(|shelf| *shelf == self.shelf);
        let to = at.unwrap_or(0) + if next { 1 } else { all.len() - 1 };
        Self {
            shelf: all[to % all.len()],
            first: 0,
        }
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
        let beside = self.shelf.beside();
        // A long name gets more room, with some for the mark after it.
        let one = |it: &Shelf| 30. + super::art::width(it.name(), super::art::TAB).unwrap_or(0.);
        let room = |all: &[Shelf]| -> f32 { all.iter().map(one).sum() };
        let left = |i: usize| 10 + (500. * room(&beside[..i]) / room(beside)).round() as i32;
        for (i, &shelf) in beside.iter().enumerate() {
            let own = shelf == self.shelf;
            let view = if own { self } else { Self { shelf, first: 0 } };
            out.push(
                Button::new(
                    Action::Open(Page::Pack(view)),
                    Rect(left(i), 132, left(i + 1) - left(i), 36),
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
                .detail(row.amount)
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

    /// The thin line below a row that says how far something has gone, and how
    /// much of it is full.
    pub(super) fn ways(stock: Stock) -> impl Iterator<Item = (Rect, i32)> {
        const LEFT: i32 = 24;
        const LONG: i32 = 474;
        (stock.ways.into_iter().enumerate()).filter_map(|(i, way)| {
            let line = Rect(LEFT, TOP + STEP * (i as i32 + 1) - 6, LONG, 2);
            Some((line, LONG * i32::from(way?.min(100)) / 100))
        })
    }

    /// Upper and lower end of the mark beside a list that is longer than the
    /// page.
    pub(super) fn bar(self, count: u8) -> Option<[i32; 2]> {
        let (rows, count) = (ROWS as i32, i32::from(count));
        let at = |row: i32| TOP + row * STEP * rows / count;
        let first = i32::from(self.first);
        (count > rows).then(|| [at(first), at(first + rows)])
    }

    /// Three plain lines for the thing that he looks at.
    pub(super) fn notes(self, stock: Stock, hover: Option<Action>) -> [&'static str; 3] {
        let row = match hover {
            Some(Action::Use(at)) => at.checked_sub(self.first),
            _ => None,
        };
        let row = row.and_then(|row| *stock.rows.get(usize::from(row))?);
        row.map_or(
            match self.shelf {
                Shelf::Clothes | Shelf::Arms | Shelf::Rest => [
                    "Choose something to put it on or to take it off.",
                    if crate::pad::hints() {
                        "Mouse   Turn round"
                    } else {
                        "A and D or the mouse on the picture turn you round."
                    },
                    "",
                ],
                Shelf::Service => [
                    "Look at a trade to see who teaches it.",
                    "Whoever serves a master comes on every day of work.",
                    "",
                ],
                Shelf::Buy => ["Choose something to buy it.", "", ""],
                Shelf::Sell => ["Choose something to sell it.", "", ""],
                Shelf::Work => ["Choose what is to be done.", "", ""],
                Shelf::Debts if stock.count == 0 => [""; 3],
                Shelf::Debts => ["Look at a debt to see until when you have time.", "", ""],
                Shelf::Skills => [
                    "You get better at whatever you do yourself.",
                    "The line shows how near the next level is.",
                    "",
                ],
                Shelf::Owed if stock.count == 0 => [""; 3],
                Shelf::Owed => ["Choose a debt to pay it.", "", ""],
                Shelf::Inside => ["Choose something to take it out.", "", ""],
                Shelf::Outside => ["Choose something to put it in.", "", ""],
            },
            |row| row.notes,
        )
    }
}
