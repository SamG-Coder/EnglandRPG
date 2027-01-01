//! What he wears and has on him, what the day brings, what lies in his chest
//! at home, and what somebody sells and buys. The page shows the state as it
//! is, and each choice changes it at once, so there is nothing to apply. A
//! thing keeps its place in the list whether he wears it or not. All measures
//! are those of the leaf (`book`).
use super::{
    Action, Button, Kind, Page, Rect,
    book::{Heading, PLAN, Picture},
};
use crate::parish::{
    goals::Seal,
    quests::{STAGES, State},
};

/// As many things as a page shows at the most.
pub const ROWS: usize = 8;
/// Rows that the two arrows below the list go up or down.
const LEAP: i8 = 4;
/// The tabs stand above the first band, and none is wider than this.
const TAB: [i32; 2] = [28, 150];
const WIDEST: i32 = 236;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Shelf {
    Clothes,
    Arms,
    Rest,
    /// The day by its hours.
    Today,
    /// What he has to do, one stage after the other, and what is done. Both are
    /// on one page, below the same tab.
    Quests,
    Done,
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
        Self::Today,
        Self::Quests,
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

    /// Whether one can only look at what it says.
    pub fn is_told(self) -> bool {
        matches!(self, Self::Today | Self::Done | Self::Debts | Self::Skills)
    }

    /// Whether the days of the next two weeks stand below the list.
    pub fn has_days(self) -> bool {
        matches!(self, Self::Today | Self::Debts)
    }

    /// The ruled line on which its list begins, and how many rows there are.
    pub fn lines(self) -> [usize; 2] {
        match self {
            // The way of the sun stands above it.
            Self::Today => [2, 5],
            Self::Debts => [0, 7],
            // The two parts stand above it.
            Self::Quests | Self::Done => [1, 7],
            _ => [0, ROWS],
        }
    }

    /// What has to be done, or what is done.
    pub fn has_quests(self) -> bool {
        matches!(self, Self::Quests | Self::Done)
    }

    /// The one whose tab is open.
    pub(super) fn tab(self) -> Self {
        if self.has_quests() {
            Self::Quests
        } else {
            self
        }
    }

    /// All shelves of the same page, one tab for each.
    pub(super) fn beside(self) -> &'static [Self] {
        match self {
            _ if self.trades() => Self::TRADE,
            _ if self.stores() => Self::CHEST,
            _ => Self::PACK,
        }
    }

    /// What stands in red behind the name of whoever the page is about.
    pub(super) fn title(self) -> &'static str {
        match self {
            Self::Clothes => "his clothes",
            Self::Arms => "his arms",
            Self::Rest => "his things",
            Self::Today => "this day",
            Self::Quests | Self::Done => "his quests",
            Self::Service => "his work",
            Self::Debts => "what he owes",
            Self::Skills => "what he can do",
            Self::Buy => "sells",
            Self::Sell => "buys",
            Self::Work => "can do for you",
            Self::Owed => "is owed",
            Self::Inside => "his chest",
            Self::Outside => "to put in",
        }
    }

    pub(super) fn name(self) -> &'static str {
        match self {
            Self::Clothes => "Clothes",
            Self::Arms => "Arms",
            Self::Rest => "Things",
            Self::Today => "Today",
            Self::Quests | Self::Done => "Quests",
            Self::Buy => "Buy",
            Self::Sell => "Sell",
            Self::Work | Self::Service => "Work",
            Self::Debts | Self::Owed => "Debts",
            Self::Skills => "Skills",
            Self::Inside => "In the chest",
            Self::Outside => "On you",
        }
    }

    /// The sign by which one finds it.
    pub(super) fn sign(self) -> &'static str {
        match self {
            Self::Clothes => "russet-cote",
            Self::Arms => "arms",
            Self::Rest | Self::Outside => "scrip",
            Self::Today => "noon",
            Self::Quests | Self::Done => "promise",
            Self::Service | Self::Work => "anvil",
            Self::Debts | Self::Owed => "tally",
            Self::Skills => "hand",
            Self::Buy => "purse",
            Self::Sell => "balance",
            Self::Inside => "chest",
        }
    }

    pub(super) fn empty(self) -> &'static str {
        match self {
            Self::Clothes => "No clothes",
            Self::Arms => "No weapons and no armour",
            Self::Rest => "Nothing else",
            Self::Today => "Nothing waits for you today",
            Self::Quests => "Nobody wants anything from you",
            Self::Done => "Nothing is done yet",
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

    /// What he can do here, while he looks at nothing yet.
    pub(super) fn hints(self) -> [&'static str; 2] {
        match self {
            Self::Clothes | Self::Arms | Self::Rest => [
                "Choose something to put it on or to take it off.",
                if crate::pad::hints() {
                    "Mouse   Turn round"
                } else {
                    "A and D or the mouse on the picture turn you round."
                },
            ],
            Self::Today => [
                "The sun shows how far the day has gone.",
                "A red day is a feast, and nobody works.",
            ],
            Self::Quests | Self::Done => [
                "Letter and number are those on the compass and on the map.",
                "",
            ],
            Self::Service => [
                "Look at a trade to see who teaches it.",
                "Whoever serves a master comes on every day of work.",
            ],
            Self::Buy => ["Choose something to buy it.", ""],
            Self::Sell => ["Choose something to sell it.", ""],
            Self::Work => ["Choose what is to be done.", ""],
            Self::Debts => ["Look at a debt to see until when you have time.", ""],
            Self::Skills => [
                "You get better at whatever you do yourself.",
                "Each red cut is a level, and the next one grows.",
            ],
            Self::Owed => ["Choose a debt to pay it.", ""],
            Self::Inside => ["Choose something to take it out.", ""],
            Self::Outside => ["Choose something to put it in.", ""],
        }
    }
}

/// One thing, or a heap of them. Whatever a list has nothing to say about
/// stays as it is by default.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct Row {
    pub name: &'static str,
    /// Where he has it, such as "worn". Nothing if it lies in the pack.
    pub place: &'static str,
    /// Its weight or its price.
    pub amount: &'static str,
    /// Its state and whose it is, what else there is to know, and what
    /// happens if he chooses it. Some of them can be empty.
    pub notes: [&'static str; 3],
    /// How it looks. Without a picture of its own it is a tied sack.
    pub picture: Picture,
    /// Whose it is or where it happens, below its name.
    pub with: &'static str,
    /// The amount in farthings if it is money, for the coins beside it.
    pub coins: Option<u32>,
    /// Who gives what for it here, or mends it, one line each.
    pub worth: [&'static str; 2],
    /// It is over, and a small cross stands beside it.
    pub done: bool,
    /// How far he has come in it. Only a skill has a level.
    pub level: u8,
    /// Only a quest has a seal, and is on the map or not.
    pub seal: Option<Seal>,
    pub shown: bool,
    /// Only a quest has stages. Without them there is nothing.
    pub stages: [Option<Stage>; STAGES],
}

/// One stage of a quest: what there is to do, and how it stands with that.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Stage {
    pub todo: &'static str,
    pub state: State,
}

/// One shelf, as the page sees it, with his purse.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Stock {
    /// Whose page it is.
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
    /// How many he has of each coin, from the farthing to the noble.
    pub counts: [u16; COINS],
    /// What the page knows of the day, if it shows it.
    pub day: Option<Heading>,
}

/// Kinds of coins (`parish::money`).
pub const COINS: usize = crate::parish::money::COINS.len();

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
    pub const QUESTS: Self = Self {
        shelf: Shelf::Quests,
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

    /// How many rows it shows at a time.
    pub fn rows(self) -> usize {
        self.shelf.lines()[1]
    }

    /// So many rows further down, as far as there are any.
    pub fn scroll(self, by: i8, count: u8) -> Self {
        let last = usize::from(count).saturating_sub(self.rows()) as i32;
        let first = i32::from(self.first) + i32::from(by);
        Self {
            first: first.clamp(0, last) as u8,
            ..self
        }
    }

    /// The next shelf, or the one before.
    pub fn beside(self, next: bool) -> Self {
        let all = self.shelf.beside();
        let own = self.shelf.tab();
        let at = all.iter().position(|shelf| *shelf == own);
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
        let first = (self.first).clamp((to + 1).saturating_sub(self.rows() as u8), to);
        (to < stock.count).then_some((Self { first, ..self }, Action::Use(to)))
    }

    /// Where the tab of this shelf stands.
    pub(super) fn tab(self, i: usize) -> Rect {
        let n = self.shelf.beside().len() as i32;
        let [left, right] = [PLAN.left, PLAN.right].map(|v| v as i32);
        let wide = ((right - left) / n).min(WIDEST);
        Rect(left + wide * i as i32, TAB[0], wide, TAB[1])
    }

    /// Where a row of the list lies.
    pub(super) fn line(self, i: usize) -> Rect {
        let [top, _] = self.shelf.lines();
        let (y, high) = (PLAN.rows + PLAN.row * (top + i) as f32, PLAN.row);
        let left = PLAN.left as i32 - 54;
        Rect(left, y as i32, PLAN.split as i32 - 12 - left, high as i32)
    }

    pub(super) fn controls(self, stock: Stock, out: &mut Vec<Button>) {
        for (i, &shelf) in self.shelf.beside().iter().enumerate() {
            let own = shelf == self.shelf.tab();
            let view = if own { self } else { Self { shelf, first: 0 } };
            let open = Action::Open(Page::Pack(view));
            out.push(Button::new(open, self.tab(i), shelf.name(), Kind::Tab).checked(own));
        }
        if self.shelf.has_quests() {
            for (i, (shelf, name)) in Self::PARTS.into_iter().enumerate() {
                let open = Action::Open(Page::Pack(Self { shelf, first: 0 }));
                // The tab above does the same as the part that is open.
                if shelf != self.shelf {
                    out.push(Button::new(open, self.part(i), name, Kind::Choice));
                }
            }
        }
        for (i, row) in stock.rows.into_iter().flatten().enumerate() {
            let at = self.first + i as u8;
            if self.shelf == Shelf::Quests {
                for (n, name) in ["Map", "Focus"].into_iter().enumerate() {
                    let on = [row.shown, row.seal.is_some_and(|it| it.focus)][n];
                    let mark = Action::Mark(at, n == 1);
                    out.push(Button::new(mark, self.mark(i, n), name, Kind::Choice).checked(on));
                }
            }
            // The two boxes are beside it.
            let Rect(x, y, w, h) = self.line(i);
            let aside = if self.shelf == Shelf::Quests { 156 } else { 0 };
            let bounds = Rect(x, y, w - aside, h);
            let choose = Action::Use(at);
            out.push(
                Button::new(choose, bounds, row.name, Kind::Thing).checked(!row.place.is_empty()),
            );
        }
        if usize::from(stock.count) > self.rows() {
            for (at, by, label) in [(0, -LEAP, "↑"), (1, LEAP, "↓")] {
                out.push(
                    Button::new(Action::Scroll(by), Self::arrow(at), label, Kind::Step)
                        .enabled(self.scroll(by, stock.count) != self),
                );
            }
        }
    }

    /// What is open and what is done, above the list of the quests.
    pub(super) const PARTS: [(Shelf, &str); 2] =
        [(Shelf::Quests, "Pending"), (Shelf::Done, "Completed")];

    pub(super) fn part(self, i: usize) -> Rect {
        let (left, y) = (PLAN.left as i32, PLAN.rows as i32);
        let wide = (PLAN.split as i32 - 12 - left) / 2;
        Rect(left + wide * i as i32, y, wide, PLAN.row as i32)
    }

    /// The two boxes of a quest: whether it is on the map, and whether he
    /// follows it.
    pub(super) fn mark(self, i: usize, n: usize) -> Rect {
        let Rect(x, y, w, h) = self.line(i);
        Rect(x + w - 152, y + 3 + (h / 2 - 2) * n as i32, 152, h / 2 - 3)
    }

    /// The two arrows for a list that is longer than the page.
    pub(super) fn arrow(at: i32) -> Rect {
        let y = PLAN.band[1] as i32 + 16;
        Rect(PLAN.split as i32 - 132 + 62 * at, y, 58, 58)
    }

    /// The way out.
    pub(super) fn close() -> Rect {
        Rect(PLAN.right as i32 - 236, PLAN.band[1] as i32 + 158, 236, 74)
    }

    /// The row of the page that he looks at. The first quest is open anyway.
    pub(super) fn chosen(self, stock: Stock, hover: Option<Action>) -> Option<(usize, Row)> {
        let at = match hover {
            Some(Action::Use(at) | Action::Mark(at, _)) => at,
            _ if self.shelf.has_quests() => self.first,
            _ => return None,
        };
        let i = usize::from(at.checked_sub(self.first)?);
        Some((i, (*stock.rows.get(i)?)?))
    }
}
