//! What he has to do and what is done, for the page of the quests
//! (`parish::quests`).
use super::*;
use crate::{
    menu::{PackRow, PackStage as Stage},
    parish::{
        goals::Seal,
        quests::{STAGES, State, Told},
    },
};

fn row(it: Told, parish: &Parish) -> PackRow {
    let all = it.stages.len();
    let over = it.is_over();
    let done = it.stages.iter().filter(|(_, it)| *it == State::Done);
    let done = done.count();
    let with = match it.at() {
        _ if over && done < all => format!("{done} of {all} stages, the rest went by"),
        None if all == 1 => "Done".into(),
        None => format!("All {all} stages done"),
        Some(n) if all == 1 && it.stages[n].1 == State::Now => it.stages[n].0.clone(),
        // What comes next is not known yet, or not open.
        Some(n) if it.stages[n].1 != State::Now => format!("Stage {} of {all}: not yet", n + 1),
        Some(n) => format!("Stage {} of {all}: {}", n + 1, it.stages[n].0),
    };
    let mut stages = [None; STAGES];
    let number = it.at().filter(|_| all > 1).map(|n| n as u8 + 1);
    for (slot, (todo, state)) in stages.iter_mut().zip(it.stages) {
        let todo = legend::kept(todo);
        *slot = Some(Stage { todo, state });
    }
    let story = &parish.story;
    PackRow {
        name: legend::kept(it.name),
        with: legend::kept(with),
        seal: Some(Seal {
            kind: it.kind,
            letter: it.letter,
            number,
            focus: story.focus.as_ref() == Some(&it.id),
        }),
        shown: !story.unseen.contains(&it.id),
        done: over,
        stages,
        ..PackRow::default()
    }
}

impl Living {
    /// What is open, or what is done.
    pub(super) fn quests(&self, over: bool) -> Vec<PackRow> {
        let all = self.parish.quests().into_iter();
        let all = all.filter(|it| it.is_over() == over);
        all.map(|it| row(it, &self.parish)).collect()
    }

    /// He ticks one of the two boxes of a quest.
    pub(super) fn marks_quest(&mut self, row: usize, follows: bool) {
        let mut open = self.parish.quests().into_iter().filter(|it| !it.is_over());
        if let Some(it) = open.nth(row) {
            if follows {
                self.parish.follows_quest(&it.id);
            } else {
                self.parish.shows_quest(&it.id);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::menu::{PackView, Shelf};

    #[test]
    fn the_page_has_what_is_to_do_apart_from_what_is_done() {
        let mut it = Living::new(vec!["william".into()], &[], None).unwrap();
        let rows = |it: &Living, shelf| -> Vec<PackRow> {
            let stock = it.stock(PackView { shelf, first: 0 }, None);
            stock.rows.into_iter().flatten().collect()
        };
        let first = rows(&it, Shelf::Quests)[0];
        assert_eq!(first.name, "Back home");
        assert_eq!(first.with, "Stage 1 of 5: Speak with Richard Dobson");
        let seal = first.seal.unwrap();
        assert!(seal.letter == 'B' && seal.number == Some(1) && first.shown && !seal.focus);
        it.marks_quest(0, true);
        assert!(rows(&it, Shelf::Quests)[0].seal.unwrap().focus);
        it.marks_quest(0, false);
        let first = rows(&it, Shelf::Quests)[0];
        assert!(!first.shown && !first.seal.unwrap().focus);
        assert!(rows(&it, Shelf::Done).is_empty());
        for id in [
            "home-richard",
            "home-margaret",
            "home-table",
            "first-night",
            "home-cecily",
        ] {
            it.parish.has_had(id);
        }
        let all = rows(&it, Shelf::Done);
        assert_eq!((all.len(), all[0].name), (1, "Back home"));
        assert!(all[0].done && all[0].stages[5].is_none());
        assert!(
            rows(&it, Shelf::Quests)
                .iter()
                .all(|it| it.name != "Back home")
        );
    }
}
