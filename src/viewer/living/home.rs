//! What is his at home: the chest for all that he does not want to carry, and
//! the table on which he finds bread and ale every morning.
use super::*;
use crate::{
    menu::{PackRow, Shelf},
    parish::{Thing, chest, table},
};
use legend::kept;
use pack::{heap, kilograms, note, picture, place, them};

/// How near to the chest he has to be, in metres.
const REACH: f32 = 1.3;

#[derive(Default)]
pub(super) struct Home {
    /// He wants to see what is in the chest.
    pub asked: bool,
}

impl System for Home {
    fn offers(&self, now: &Now) -> Vec<Offer> {
        if !now.at_peace() {
            return vec![];
        }
        vec![Offer {
            at: chest(),
            reach: REACH,
            line: "Open the chest",
            id: 0,
        }]
    }

    fn take(&mut self, _id: usize, _now: &mut Now) -> Result<()> {
        self.asked = true;
        Ok(())
    }

    fn advance(&mut self, now: &mut Now, _frames: &mut Vec<Frame>) -> Result<()> {
        // Women have no bodies yet, so nobody would be seen doing it.
        if now.parish.table_waits() && table().all(|at| now.unseen(at)) {
            now.parish.lay_table();
        }
        Ok(())
    }
}

impl Living {
    /// What lies in the chest, or what he could put into it.
    pub(super) fn chest(&self, shelf: Shelf, wait: Option<&'static str>) -> Vec<PackRow> {
        let man = &self.parish.man;
        let row = |thing: &Thing, place: &'static str| {
            let kind = self.kinds.of(thing)?;
            let does = match shelf {
                Shelf::Inside => format!("X   Take {} out", them(kind)),
                _ => format!("X   Put {} in", them(kind)),
            };
            Some(PackRow {
                name: kept(heap(thing, kind)),
                place,
                amount: kilograms(thing, kind),
                notes: [
                    kept(note(thing, kind)),
                    wait.unwrap_or_else(|| kept(does)),
                    "",
                ],
                picture: picture(thing, kind),
                ..PackRow::default()
            })
        };
        if shelf == Shelf::Inside {
            let all = self.parish.stored().iter();
            all.filter_map(|thing| row(thing, "")).collect()
        } else {
            let all = man.loose();
            all.filter_map(|(at, thing)| row(thing, place(at, man)))
                .collect()
        }
    }

    /// One thing goes in or comes out. The page stays open.
    pub(super) fn store(&mut self, shelf: Shelf, row: usize) -> bool {
        if shelf == Shelf::Inside {
            self.parish.fetch(row);
        } else {
            let at = self.parish.man.loose().nth(row).map(|(at, _)| at);
            at.map(|at| self.parish.store(at));
        }
        false
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        footing::EYE,
        menu::{PackView, width},
        parish::DAY,
    };
    use glam::Vec2;

    /// He stands so far south of this point and looks at it.
    fn before(at: Vec3, metres: f32) -> (Footing, scene::Camera) {
        let feet = at.truncate() - metres * Vec2::Y;
        let floor = Footing::level([feet - 40., feet + 40.], feet).unwrap();
        let view = scene::Camera::new(feet.extend(EYE), at, 60.).unwrap();
        (floor, view)
    }

    fn around((floor, view): &mut (Footing, scene::Camera)) -> Around<'_> {
        Around {
            floor,
            bout: None,
            errand: None,
            gate: None,
            view: *view,
            lens: *view,
            weather: Default::default(),
            marvel: None,
        }
    }

    fn home() -> Living {
        Living::new(vec!["william".into()], &[], None).unwrap()
    }

    #[test]
    fn he_opens_the_chest_and_puts_his_sword_in_and_takes_it_out() {
        let mut living = home();
        let mut far = before(chest(), 2.);
        (living.advance(0.1, around(&mut far), &mut vec![])).unwrap();
        assert_eq!(living.hint(), "");
        let mut near = before(chest(), 0.9);
        (living.advance(0.1, around(&mut near), &mut vec![])).unwrap();
        assert_eq!(living.hint(), "X   Open the chest");
        assert!(living.press(K::KeyX, around(&mut near)));
        assert_eq!(living.wants_page(), Some(PackView::CHEST));
        assert_eq!(living.wants_page(), None);

        let page = |it: &Living, shelf, wait| it.stock(PackView { shelf, first: 0 }, wait);
        let inside = page(&living, Shelf::Inside, None);
        let hers = usize::from(inside.count);
        let row = inside.rows[0].unwrap();
        assert_eq!(
            row.notes,
            [
                "In poor repair. It belongs to Margaret Wedow.",
                "X   Take it out",
                ""
            ]
        );
        let sword = page(&living, Shelf::Outside, None).rows[0].unwrap();
        assert_eq!(
            (sword.name, sword.place, sword.notes[1]),
            ("The sword from Castile", "at your side", "X   Put it in")
        );
        let why = "Pick up your sword first.";
        let sword = page(&living, Shelf::Outside, Some(why)).rows[0].unwrap();
        assert_eq!(sword.notes[1], why);
        assert!(!living.store(Shelf::Outside, 0) && living.parish.man.sword.is_none());
        let last = page(&living, Shelf::Inside, None).rows[hers].unwrap();
        assert_eq!(last.name, "The sword from Castile");
        assert!(!living.store(Shelf::Inside, hers));
        assert_eq!(living.parish.man.pack.last().unwrap().kind, "castile");
        assert_eq!(page(&living, Shelf::Inside, None), inside);
    }

    #[test]
    fn nobody_sees_the_bread_come_onto_the_table() {
        let mut living = home();
        living.parish.lying.clear();
        living.parish.pass(DAY, false);
        let on = |it: &Living| it.parish.lying.len();
        let at = table().next().unwrap();
        let mut beside = before(at, 1.);
        (living.advance(0.1, around(&mut beside), &mut vec![])).unwrap();
        assert_eq!(on(&living), 0);
        let mut away = living.parish.clone();
        // He has gone down to the lane.
        let mut lane = before(at, 30.);
        (living.advance(0.1, around(&mut lane), &mut vec![])).unwrap();
        assert_eq!(on(&living), 2);
        // Or he sleeps in the same room.
        std::mem::swap(&mut living.parish, &mut away);
        living.passage = Some(Passage {
            seconds: 3600.,
            asleep: true,
            days: false,
            reads: 0.,
            age: 0.,
            line: "",
        });
        let mut seen = vec![];
        while living.passage.is_some() {
            let left = living.pass(0.05);
            (living.advance(left, around(&mut beside), &mut vec![])).unwrap();
            seen.push((on(&living), living.dark() >= 1.));
        }
        let first = seen.iter().find(|(things, _)| *things > 0);
        assert_eq!(first, Some(&(2, true)));
    }

    #[test]
    fn every_line_about_the_chest_fits() {
        let mut living = home();
        let all: Vec<_> = living.kinds.iter().map(|kind| kind.id.clone()).collect();
        for id in all {
            living.parish.man.carry(Thing::new(&id));
        }
        for &shelf in Shelf::CHEST {
            for row in living.chest(shelf, None) {
                for note in row.notes {
                    let wide = width(note, 17.).unwrap_or(0.);
                    assert!(wide < 482., "{note:?} is {wide} wide");
                }
            }
        }
    }
}
