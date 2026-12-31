//! What he has learnt by doing it, for the page of his things
//! (`parish::skill`).
use super::*;
use crate::{
    menu::{PACK_ROWS, PackRow, PackView, Picture, Shelf},
    parish::{About, Skill, wood},
};
use legend::kept;

/// Small numbers in words, as he would say them.
const WORDS: [&str; 5] = ["no", "one", "two", "three", "four"];

/// "A rod takes you three or four strokes."
fn strokes(parish: &Parish) -> String {
    let all = || wood::rods().iter().map(|rod| parish.strokes(rod.thick));
    let word = |n: u32| WORDS.get(n as usize).copied().unwrap_or("many");
    match [all().min(), all().max()].map(Option::unwrap_or_default) {
        [1, 1] => "One stroke is enough for a rod.".into(),
        [low, high] if low == high => format!("A rod takes you {} strokes.", word(low)),
        [low, high] => format!("A rod takes you {} or {} strokes.", word(low), word(high)),
    }
}

/// Those that he can learn.
fn known() -> impl Iterator<Item = &'static About> {
    Skill::all().iter()
}

impl Living {
    /// Each skill, how far he has come in it, what it is good for and how it
    /// grows.
    pub(super) fn skills(&self) -> Vec<PackRow> {
        let level = |id| self.parish.man.skills.level(id);
        known()
            .map(|it| PackRow {
                name: &it.name,
                place: "",
                amount: kept(format!("Level {}", level(it.id))),
                notes: match it.id {
                    Skill::Wood => [&it.does, kept(strokes(&self.parish)), &it.grows],
                    _ => [&it.does, &it.grows, ""],
                },
                level: level(it.id) as u8,
                picture: Picture::named(&format!("{:?}", it.id).to_lowercase()),
                ..PackRow::default()
            })
            .collect()
    }

    /// How much of a hundred he has gone on the way to the next level, for
    /// each row in view.
    pub(super) fn ways(&self, view: PackView) -> [Option<u8>; PACK_ROWS] {
        let mut ways = [None; PACK_ROWS];
        if view.shelf == Shelf::Skills {
            let own = &self.parish.man.skills;
            let all = known().skip(view.first.into());
            for (way, it) in ways.iter_mut().zip(all) {
                *way = Some((100. * own.way(it.id)) as u8);
            }
        }
        ways
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::menu::{Stock, width};

    fn page(it: &Living, first: u8) -> Stock {
        let shelf = Shelf::Skills;
        it.stock(PackView { shelf, first }, None)
    }

    fn living() -> Living {
        let mut it = Living::new(vec!["william".into()], &[], None).unwrap();
        (it.parish.man.body.hunger, it.parish.man.body.tired) = (0., 0.);
        it
    }

    #[test]
    fn the_page_shows_every_skill_and_the_way_to_the_next_level() {
        let mut it = living();
        let new = page(&it, 0);
        assert_eq!(usize::from(new.count), known().count());
        let row = |stock: Stock| {
            let mut all = stock.rows.iter();
            let at = all.position(|row| row.unwrap().name == "Woodcutting");
            (stock.rows[at.unwrap()].unwrap(), stock.ways[at.unwrap()])
        };
        let at = |stock| {
            let (row, way) = row(stock);
            (row.amount, way.unwrap())
        };
        assert_eq!(at(new), ("Level 2", 0));
        it.parish.works_wood(1.8 * 3600.);
        let (level, way) = at(page(&it, 0));
        assert!(level == "Level 2" && (40..60).contains(&way), "{way}");
        it.parish.works_wood(2. * 3600.);
        assert_eq!(at(page(&it, 0)).0, "Level 3");
        // The lines go with their rows.
        let [all, below] = [0, 1].map(|first| page(&it, first).ways);
        assert_eq!(all[1..], below[..PACK_ROWS - 1]);
        // It says what he can do now.
        let does = row(new).0.notes[1];
        assert_eq!(does, "A rod takes you three or four strokes.");
        it.parish.practise(Skill::Wood, 2000.);
        assert_ne!(row(page(&it, 0)).0.notes[1], does);
        // There is a cut on the stick for every level that he can reach.
        it.parish.practise(Skill::Wood, 1e6);
        let most = crate::menu::book::LEVELS;
        assert_eq!(usize::from(row(page(&it, 0)).0.level), most);
        // No other shelf has such lines.
        let clothes = it.stock(PackView::START, None);
        assert!(clothes.ways.iter().all(Option::is_none));
    }

    #[test]
    fn no_line_about_a_skill_is_too_long_for_the_page() {
        let mut it = living();
        for _ in 0..40 {
            for row in page(&it, 0).rows.into_iter().flatten() {
                for note in row.notes {
                    let wide = width(note, 17.).unwrap_or(0.);
                    assert!(wide < 484., "{wide}: {note}");
                    assert!(!note.contains("many"));
                }
            }
            it.parish.practise(Skill::Wood, 20.);
        }
    }
}
