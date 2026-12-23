//! Clothes and armour that somebody puts on and takes off. The state says
//! what everybody wears, and he is shown in it.
use super::*;
use crate::parish::{Kind, Slot};

/// Somebody with everything that was fitted to him.
struct Fitted {
    who: String,
    items: Vec<Item>,
}

struct Item {
    /// The things that it shows, with the place where each is worn. No thing
    /// stands for his body, or for what was fitted before it had a name.
    kinds: Vec<(Slot, String)>,
    /// Whether he wears it at the start.
    worn: bool,
    /// The same thing was fitted to him twice. One shows where a girdle goes
    /// round the shirt alone and gathers it, the other everywhere else.
    gathered: Option<bool>,
}

impl Fitted {
    fn new(who: &str, items: &[String], dress: u32, kinds: &Kinds) -> Self {
        let items = items.iter().enumerate().map(|(bit, name)| {
            let shows = |kind: &&Kind| kind.shown.contains(name) || kind.belted.contains(name);
            let kinds: Vec<_> = kinds.iter().filter(shows).collect();
            let twice = kinds.iter().find(|kind| !kind.belted.is_empty());
            Item {
                gathered: twice.map(|kind| kind.belted.contains(name)),
                kinds: (kinds.iter())
                    .filter_map(|k| Some((k.slot?, k.id.clone())))
                    .collect(),
                worn: dress >> bit & 1 != 0,
            }
        });
        Self {
            who: who.into(),
            items: items.collect(),
        }
    }

    /// Whether his girdle goes round the shirt alone, of what he has on.
    fn gathers(&self, on: impl Fn(&Item) -> bool) -> bool {
        let over = |slot: Slot| {
            use Slot::*;
            matches!(slot, Aketon | Mail | Plates | Cote)
        };
        let any = |so: &dyn Fn(Slot) -> bool| {
            let mut worn = self.items.iter().filter(|item| on(item));
            worn.any(|item| item.kinds.iter().any(|(slot, _)| so(*slot)))
        };
        let fitted = self.items.iter().any(|item| item.gathered == Some(true));
        fitted && any(&|slot| slot == Slot::Girdle) && !any(&over)
    }

    /// One bit for each item that he has on.
    fn dress(&self, on: impl Fn(&Item) -> bool) -> u32 {
        (self.items.iter().enumerate())
            .map(|(bit, item)| u32::from(on(item)) << bit)
            .sum()
    }
}

#[derive(Default)]
pub(super) struct Dress {
    /// The player first.
    men: Vec<Fitted>,
}

impl Dress {
    pub fn settle(&mut self, scene: &Scene, cast: &[String], kinds: &Kinds) {
        self.men = (cast.iter().zip(&scene.actors))
            .map(|(who, a)| Fitted::new(who, &a.items, a.dress, kinds))
            .collect();
    }

    /// What everybody wears now.
    fn now(&self, parish: &Parish) -> Vec<u32> {
        let worn = &parish.man.worn;
        let has = |item: &Item| match &item.kinds[..] {
            [] => item.worn,
            kinds => (kinds.iter()).any(|(slot, id)| worn.get(slot).is_some_and(|t| t.kind == *id)),
        };
        let players = |man: &Fitted| {
            let gathers = man.gathers(has);
            man.dress(|item| has(item) && item.gathered.is_none_or(|it| it == gathers))
        };
        let others = |man: &Fitted| {
            let off = parish.taken_off.get(&man.who);
            let off = |slot: &Slot| off.is_some_and(|off| off.contains(slot));
            man.dress(|item| item.worn && !item.kinds.iter().any(|(slot, _)| off(slot)))
        };
        let player = self.men.iter().take(1).map(players);
        player.chain(self.men.iter().skip(1).map(others)).collect()
    }
}

impl System for Dress {
    fn advance(&mut self, now: &mut Now, _frames: &mut Vec<Frame>) -> Result<()> {
        if let Some(bout) = &mut now.bout {
            bout.duel.dress(&self.now(now.parish));
        }
        Ok(())
    }

    fn show(&self, parish: &Parish, _objects: &mut Objects, pose: &mut Pose) {
        pose.dress = self.now(parish);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::Thing;

    /// A body, seven items as they are fitted and one that he does not wear.
    fn men(kinds: &Kinds) -> Dress {
        let items = [
            "resident",
            "short-linen",
            "wool-hose-right",
            "wool-hose-left",
            "linen-shirt",
            "blue-wool-cote",
            "leather-girdle",
            "iron-buckle",
            "grey-wool-cote",
        ]
        .map(str::to_owned);
        let men = ["william", "nicholas", "alan"];
        Dress {
            men: men
                .map(|who| Fitted::new(who, &items, 0b0_1111_1111, kinds))
                .into(),
        }
    }

    fn worn(kinds: &Kinds) -> Parish {
        let items = ["short-linen", "wool-hose-right", "wool-hose-left"];
        let more = [
            "linen-shirt",
            "blue-wool-cote",
            "leather-girdle",
            "iron-buckle",
        ];
        let items: Vec<_> = items.iter().chain(&more).map(|s| s.to_string()).collect();
        Parish::begin(kinds, &items)
    }

    #[test]
    fn he_is_shown_in_what_he_wears() {
        let kinds = Kinds::read().unwrap();
        let (dress, mut parish) = (men(&kinds), worn(&kinds));
        let all = 0b0_1111_1111;
        assert_eq!(dress.now(&parish), [all; 3]);
        // Both legs of the hose go together, and so do girdle and buckle.
        assert!(parish.man.take_off(Slot::Hose));
        assert_eq!(dress.now(&parish), [0b0_1111_0011, all, all]);
        assert!(parish.man.take_off(Slot::Girdle));
        assert_eq!(dress.now(&parish)[0], 0b0_0011_0011);
        // Another cote takes the place of the first.
        parish.man.carry(Thing::new("grey-cote"));
        let at = parish.man.pack.len() - 1;
        assert!(parish.man.use_from_pack(at, &kinds));
        assert_eq!(dress.now(&parish)[0], 0b1_0001_0011);
        // One that nobody has fitted to him does not show.
        (parish.man.worn).insert(Slot::Cote, Thing::new("russet-cote"));
        assert_eq!(dress.now(&parish)[0], 0b0_0001_0011);
        assert_eq!(dress.now(&parish)[1..], [all; 2]);
    }

    #[test]
    fn a_girdle_gathers_the_shirt_where_nothing_lies_over_it() {
        let kinds = Kinds::read().unwrap();
        let items = [
            "resident",
            "linen-shirt",
            "blue-wool-cote",
            "leather-girdle",
            "iron-buckle",
            "belted-shirt",
            "sword-belt",
            "sword-buckle",
        ]
        .map(str::to_owned);
        let his = |count: usize| Dress {
            men: vec![Fitted::new("william", &items[..count], 0b11, &kinds)],
        };
        let (dress, older) = (his(8), his(3));
        let mut parish = Parish::begin(&kinds, &items[..2]);
        // He begins with a sword at his side, so he has a girdle on.
        assert_eq!(dress.now(&parish), [0b1110_0001]);
        // Whoever has no shirt of this kind wears the loose one.
        assert_eq!(older.now(&parish), [0b0011]);
        (parish.man.worn).insert(Slot::Cote, Thing::new("blue-cote"));
        assert_eq!(dress.now(&parish), [0b0001_1111]);
        // A cote that nobody has fitted to him does not show either.
        (parish.man.worn).insert(Slot::Cote, Thing::new("grey-cote"));
        assert_eq!(dress.now(&parish), [0b1110_0001]);
        assert!(parish.man.take_off(Slot::Girdle));
        assert_eq!(dress.now(&parish), [0b0011]);
    }

    #[test]
    fn the_others_wear_what_they_have_not_taken_off() {
        let kinds = Kinds::read().unwrap();
        let (dress, mut parish) = (men(&kinds), worn(&kinds));
        let off = [Slot::Cote, Slot::Girdle, Slot::Boots].into();
        parish.taken_off.insert("alan".into(), off);
        parish.check(&kinds).unwrap();
        let all = 0b0_1111_1111;
        assert_eq!(dress.now(&parish), [all, all, 0b0_0001_1111]);
        parish.taken_off.clear();
        assert_eq!(dress.now(&parish), [all; 3]);
        parish
            .taken_off
            .insert("alan".into(), [Slot::Braies].into());
        assert!(parish.check(&kinds).is_err());
    }
}
