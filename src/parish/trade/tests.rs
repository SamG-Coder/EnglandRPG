use super::*;
use crate::parish::{Act, DOUGH, Days, Job, PEOPLE, REAPERS, Slot, What, words};
use std::collections::{BTreeMap, BTreeSet};

fn parish(day: i64, hour: f64) -> (Parish, Kinds) {
    let kinds = Kinds::read().unwrap();
    let mut it = Parish::begin(&kinds, &[]);
    it.man.pack.clear();
    it.man.sword = None;
    let (year, month) = (1368, 9);
    it.now = Moment::at(Date { year, month, day }, hour);
    (it, kinds)
}

fn visit(who: &str) -> Visit {
    Visit::new(traders().find(|house| house.who == who).unwrap())
}

fn smith() -> Visit {
    visit("nicholas")
}

/// The row of this kind.
fn row<T: Copy>(all: &[Line<T>], kind: &str) -> usize {
    let row = all.iter().position(|line| line.kind.id == kind);
    row.unwrap_or_else(|| panic!("no {kind}"))
}

#[test]
fn the_prices_are_those_of_the_story() {
    let price = |low, high, worn| worth([low, high], worn);
    // The sword from Castile, the blade from Durham.
    assert_eq!([price(40, 56, 0.), price(40, 56, POOR)], [56, 40]);
    assert_eq!([price(20, 36, 0.), price(20, 36, POOR)], [36, 20]);
    for kind in Kinds::read().unwrap().iter() {
        let mut last = u32::MAX;
        for i in 0..=100 {
            let now = worth(kind.price, i as f32 / 100.);
            assert!(now <= last && now <= kind.price[1], "{} {i}", kind.id);
            assert!(i > 60 || now >= kind.price[0], "{} {i}", kind.id);
            last = now;
        }
        assert!(last <= kind.price[0].div_ceil(2), "{}", kind.id);
    }
}

#[test]
fn everybody_in_the_stock_exists_and_deals_in_what_there_is() {
    let kinds = Kinds::read().unwrap();
    let sellers = traders().map(House::seller);
    // Whoever stands there trades for one house.
    let sellers = sellers.collect::<std::collections::BTreeSet<_>>();
    assert_eq!(sellers.len(), traders().count());
    // Nobody sees what is his own and what is for sale in the same chest.
    assert!(traders().all(|house| house.keeps.is_empty()));
    #[derive(Deserialize)]
    struct Sword {
        id: String,
        when: Vec<[String; 2]>,
    }
    #[derive(Deserialize)]
    struct Story {
        swords: Vec<Sword>,
    }
    let story: Story = serde_json::from_str(super::super::WORK).unwrap();
    for house in &MARKET.houses {
        for who in [&house.who, house.seller()] {
            assert!(PEOPLE.contains_key(who), "{who}");
        }
        if let Some(it) = &house.trusts {
            assert!(it.up_to > 0 && it.why.ends_with('.'));
        }
        for ware in house.has.iter().chain(&house.keeps) {
            assert!(kinds.get(&ware.kind).is_some() && (0.0..=1.).contains(&ware.worn));
            if let Some(id) = &ware.whose {
                assert!(PEOPLE.contains_key(id), "{id}");
            }
            // The day is the one in the story.
            let told = story.swords.iter().find(|it| it.id == ware.kind);
            let told = told.map(|it| Date::read(&it.when[0][0]));
            let from = ware.from.as_deref().map(Date::read);
            let begins = Parish::begin(&kinds, &[]).now.date();
            assert_eq!(told.filter(|day| *day != begins), from, "{}", ware.kind);
        }
        assert!(house.mends.iter().all(|kind| kinds.get(kind).is_some()));
        for it in &house.comes {
            let price = kinds.get(&it.kind).unwrap().price;
            assert!(it.up_to > 0 && it.costs <= price[0] * it.up_to);
        }
        assert!(
            house
                .work
                .iter()
                .all(|id| Job::of(id).unwrap().who == house.who)
        );
    }
    for it in &MARKET.lying {
        assert!(kinds.get(&it.kind).is_some());
    }
    // Whoever buys wood burns it and has room for more than one fire.
    for house in &MARKET.houses {
        let wood = house.buys.contains(&Sort::Wood);
        assert!(
            !wood
                && house
                    .fuel
                    .iter()
                    .all(|it| it.room >= it.burns && it.burns > 0)
        );
    }
    assert_eq!(table().count(), 2);
    for it in &MARKET.seasons {
        for kind in &it.kinds {
            let [low, high] = kinds.get(kind).unwrap().price;
            assert!(low <= it.price[0] && it.price[0] <= it.price[1] && it.price[1] <= high);
        }
        assert!(it.why.ends_with('.'));
    }
}

#[test]
fn whoever_has_worked_for_the_smith_can_pay_him_later() {
    let (mut it, kinds) = parish(6, 9.);
    it.man.purse = Purse::of(3);
    let blade = |it: &Parish, visit: &Visit| {
        let wares = visit.wares(it, &kinds);
        let line = wares[row(&wares, "durham")];
        (line.no, line.due.is_some(), line.why)
    };
    let mut visit = smith();
    let no = Some(No::Money(3));
    assert_eq!(blade(&it, &visit), (no, false, Some(Why::Work)));
    it.earn(Job::of("smith").unwrap()).unwrap();
    assert_eq!(it.man.purse.sum(), 11);
    let Some(Why::Trust(why)) = blade(&it, &visit).2 else {
        panic!("no credit")
    };
    assert!(why.contains("worked for him"));
    // He takes it and gives it back. Nothing else has changed.
    let before = it.clone();
    let get = |it: &mut Parish, visit: &mut Visit, kind: &str| {
        let i = row(&visit.wares(it, &kinds), kind);
        visit.buy(it, &kinds, i)
    };
    assert!(get(&mut it, &mut visit, "durham"));
    assert_eq!((it.owes("nicholas"), it.man.purse.sum()), (20, 11));
    assert_eq!(
        it.owed()[0].1.due.after(-1.).term_name(),
        Some("Michaelmas")
    );
    let offers = visit.offers(&it, &kinds);
    assert_eq!((offers[0].price, offers[0].why), (Some(20), Some(Why::Off)));
    assert!(visit.sell(&mut it, &kinds, 0));
    assert_eq!((&it.debts, &it.man), (&before.debts, &before.man));
    // He waits for no more than the price of a good sword.
    for kind in ["durham", "scabbard", "hatchet"] {
        assert!(get(&mut it, &mut visit, kind), "{kind}");
    }
    assert_eq!((it.owes("nicholas"), it.owed().len()), (66, 4));
    let wares = visit.wares(&it, &kinds);
    let sickle = wares[row(&wares, "sickle")];
    assert_eq!(
        (sickle.no, sickle.why),
        (Some(No::Money(11)), Some(Why::Limit(72)))
    );
    // What he has the money for he pays at once.
    assert!(get(&mut it, &mut visit, "whetstone") && it.man.purse.sum() == 6);
    assert_eq!(it.owes("nicholas"), 66);
    // A week later the day at the bellows goes off the debt.
    it.now = it.now.after(7. * super::super::DAY);
    let wage = it.earn(Job::of("smith").unwrap()).unwrap();
    assert_eq!((wage.sum, wage.off, it.owes("nicholas")), (8, 8, 58));
    assert_eq!(it.man.purse.sum(), 6);
    // Nobody trusts him after the day has passed, until he has paid.
    it.now = it.now.after(17. * super::super::DAY);
    assert_eq!(it.overdue().count(), 3);
    assert!(blade(&before, &visit).1);
    for who in ["nicholas", "joan"] {
        it.man.purse = Purse::of(0);
        for line in self::visit(who).wares(&it, &kinds) {
            assert_eq!((line.due, line.why), (None, Some(Why::Late)), "{who}");
        }
    }
    it.man.purse = Purse::of(60);
    while let Some(i) = it.owed().iter().find_map(|(i, it)| it.own().then_some(*i)) {
        assert!(it.repay(i) > 0);
    }
    assert_eq!((it.man.purse.sum(), it.overdue().count()), (2, 0));
    assert!(self::visit("joan").wares(&it, &kinds)[0].no.is_none());
}

#[test]
fn the_carter_takes_dry_herbs_to_the_market_and_never_too_many() {
    // On a Wednesday evening.
    let (mut it, kinds) = parish(6, 19.);
    it.man.purse = Purse::of(0);
    let heap = |kind: &str, count, worn| Thing {
        count,
        worn,
        ..Thing::new(kind)
    };
    it.man.pack = vec![
        heap("yarrow-dry", 5, 0.2),
        heap("strange-mugwort-dry", 1, 0.8),
        heap("yarrow", 1, 0.2),
        heap("sloes", 1, 0.),
    ];
    let mut visit = visit("john-carter");
    let offers = |it: &Parish, visit: &Visit| {
        let offers = visit.offers(it, &kinds);
        let all = offers.iter().map(|line| (line.price, line.no));
        all.collect::<Vec<_>>()
    };
    // A poor bunch brings less, and a fresh one nothing.
    let first = [
        (Some(2), None),
        (Some(1), None),
        (None, Some(No::Fresh)),
        (Some(1), None),
    ];
    assert_eq!(offers(&it, &visit), first);
    for _ in 0..4 {
        assert!(visit.sell(&mut it, &kinds, 0));
    }
    // He knows that the one without a name is the same.
    let enough = (None, Some(No::Later(5)));
    it.man.pack.push(heap("strange-yarrow-dry", 1, 0.2));
    let left = offers(&it, &visit);
    assert_eq!([left[0], left[4]], [enough; 2]);
    assert!(!visit.sell(&mut it, &kinds, 0) && visit.sell(&mut it, &kinds, 1));
    assert_eq!(it.man.purse.sum(), 9);
    let has = |it: &Parish| {
        let chest = &it.chests["john-carter"];
        let herbs = chest.things.iter().filter(|it| Plant::of(it).is_some());
        (herbs.map(|it| it.count).sum::<u32>(), chest.purse.sum())
    };
    assert_eq!(has(&it), (5, 87));
    // They are still there on Friday, and gone after Saturday morning.
    it.pass(2. * super::super::DAY, false);
    assert_eq!(has(&it), (5, 87));
    it.pass(super::super::DAY, false);
    assert_eq!(has(&it), (0, 102));
    assert_eq!(offers(&it, &visit)[0], (Some(2), None));
}

#[test]
fn what_he_eats_on_credit_is_one_debt() {
    let (mut it, kinds) = parish(5, 10.);
    it.man.purse = Purse::of(0);
    let mut visit = visit("joan");
    for kind in ["loaf", "ale-cup", "ale-cup"] {
        let i = row(&visit.wares(&it, &kinds), kind);
        assert!(visit.buy(&mut it, &kinds, i));
    }
    let (_, debt) = it.owed()[0];
    assert_eq!(
        (debt.sum, debt.to.as_str(), debt.of.as_str()),
        (3, "joan", TABLE)
    );
    // He sells his hose. What he owes is taken off first.
    it.man.pack = vec![Thing::new("wool-hose")];
    assert!(visit.sell(&mut it, &kinds, 0));
    assert_eq!((it.man.purse.sum(), it.owes("joan")), (29, 0));
    assert_eq!(it.chests["joan"].purse.sum(), 96 - 29);
}

#[test]
fn a_sword_goes_to_the_smith_and_comes_back_dearer() {
    let (mut it, kinds) = parish(5, 10.);
    let ware = Thing {
        worn: 0.6,
        ..Thing::new("castile")
    };
    it.man.sword = Some(ware.clone());
    let had = it.man.purse.sum();
    let mut visit = smith();
    let i = row(&visit.offers(&it, &kinds), "castile");
    assert!(visit.sell(&mut it, &kinds, i));
    assert_eq!((it.man.purse.sum(), &it.man.sword), (had + 40, &None));
    // While he still stands there it can go back for the same money.
    let wares = visit.wares(&it, &kinds);
    let i = row(&wares, "castile");
    assert_eq!((wares[i].price, wares[i].no), (Some(40), None));
    assert!(visit.buy(&mut it, &kinds, i));
    assert_eq!((it.man.purse.sum(), &it.man.pack), (had, &vec![ware]));
    let i = row(&visit.offers(&it, &kinds), "castile");
    assert!(visit.sell(&mut it, &kinds, i));

    // The next day it has a tight hilt and an edge.
    it.pass(super::super::DAY, false);
    let mut visit = smith();
    let wares = visit.wares(&it, &kinds);
    let i = row(&wares, "castile");
    assert_eq!((wares[i].thing.worn, wares[i].price), (0., Some(56)));
    assert_eq!(wares[row(&wares, "durham")].thing.worn, 0.6);
    assert!(wares[i].no.is_none() && visit.buy(&mut it, &kinds, i));
    assert_eq!(it.man.purse.sum(), had - 16);
}

#[test]
fn he_can_be_refused_and_is_told_why() {
    let (mut it, kinds) = parish(5, 10.);
    let theirs = Thing {
        whose: Some("walter".into()),
        ..Thing::new("sickle")
    };
    for thing in [Thing::new("loaf"), theirs, Thing::new("hatchet")] {
        it.man.carry(thing);
    }
    it.man.worn.insert(Slot::Shirt, Thing::new("linen-shirt"));
    it.man.purse = Purse::of(3);
    let mut visit = smith();
    let no = |all: &[Line<At>], kind| {
        let line = &all[row(all, kind)];
        (line.price, line.no)
    };
    let offers = visit.offers(&it, &kinds);
    assert_eq!(offers.len(), 3);
    assert_eq!(no(&offers, "loaf"), (None, Some(No::Strange)));
    assert_eq!(no(&offers, "sickle"), (None, Some(No::Theirs)));
    assert_eq!(no(&offers, "hatchet"), (Some(24), None));
    assert!(!visit.sell(&mut it, &kinds, 0) && !visit.sell(&mut it, &kinds, 9));
    // Nobody can spend what he has not got.
    it.chests.get_mut("nicholas").unwrap().purse = Purse::of(23);
    let poor = (Some(24), Some(No::Money(23)));
    assert_eq!(no(&visit.offers(&it, &kinds), "hatchet"), poor);
    assert!(!visit.sell(&mut it, &kinds, 2));
    let before = it.clone();
    for (i, line) in visit.wares(&it, &kinds).iter().enumerate() {
        assert_eq!(line.no, Some(No::Money(3)));
        assert!(!smith().buy(&mut it.clone(), &kinds, i));
    }
    assert!(it == before);
}

#[test]
fn work_and_the_season_change_a_price_and_say_so() {
    let (mut it, kinds) = parish(6, 7.);
    let price = |it: &Parish, kind| {
        let visit = smith();
        let wares = visit.wares(it, &kinds);
        let line = &wares[row(&wares, kind)];
        (line.price.unwrap(), line.why.is_some())
    };
    assert_eq!(
        [price(&it, "scabbard"), price(&it, "sickle")],
        [(24, false); 2]
    );
    it.earn(Job::of("smith").unwrap()).unwrap();
    assert_eq!(
        [price(&it, "scabbard"), price(&it, "sickle")],
        [(22, true); 2]
    );
    // It is not less than for a poor one.
    assert_eq!(
        [price(&it, "hatchet"), price(&it, "durham")],
        [(24, false), (20, false)]
    );
    for _ in 0..30 {
        it.pass(super::super::DAY, false);
    }
    assert_eq!(
        [price(&it, "scabbard"), price(&it, "sickle")],
        [(24, false), (20, true)]
    );
}

#[test]
fn he_gives_no_more_than_for_a_poor_one_and_says_why() {
    let (mut it, kinds) = parish(6, 7.);
    for (worn, gives, why) in [(0., 16, Some(Why::Again)), (0.6, 16, None), (1., 4, None)] {
        it.man.pack = vec![Thing {
            worn,
            ..Thing::new("scabbard")
        }];
        let visit = smith();
        let line = visit.offers(&it, &kinds)[0];
        assert_eq!((line.price, line.why), (Some(gives), why));
    }
}

#[test]
fn nobody_gets_rich_by_buying_and_selling_the_same_thing() {
    for friend in [false, true] {
        let (mut it, kinds) = parish(6, 7.);
        if friend {
            it.earn(Job::of("smith").unwrap()).unwrap();
        }
        let poor = |kind: &Kind| kind.meal.is_none() && kind.sort == Sort::Tool;
        let all: Vec<_> = kinds.iter().filter(|kind| poor(kind)).collect();
        for worn in [0., 0.2, 0.5, 0.8, 1.] {
            let thing = |kind: &&Kind| Thing {
                worn,
                ..Thing::new(&kind.id)
            };
            it.man.pack = all.iter().map(thing).collect();
            let chest = it.chests.get_mut("nicholas").unwrap();
            chest.things = it.man.pack.clone();
            chest.purse = Purse::of(960);
            for day in [0., 60.] {
                let mut it = it.clone();
                it.now = it.now.after(day * super::super::DAY);
                let visit = smith();
                let wares = visit.wares(&it, &kinds);
                for offer in visit.offers(&it, &kinds) {
                    let ware = &wares[row(&wares, &offer.kind.id)];
                    assert!(offer.price <= ware.price, "{} {worn}", offer.kind.id);
                }
            }
        }
    }
}

#[test]
fn he_sells_at_his_work_and_at_home_while_he_is_awake() {
    let (mut it, _) = parish(6, 9.);
    let house = |who: &str| traders().find(|house| house.who == who).unwrap();
    let places = [
        ("nicholas", "smith-stand", Act::Work, true),
        ("nicholas", "west-6-table", Act::Eat, true),
        ("nicholas", "west-6-bed", Act::Sleep, false),
        ("nicholas", "alehouse", Act::Rest, false),
        // What the grave sells lies in his house.
        ("richard", "strips", Act::Work, false),
        ("richard", "east-3-hall", Act::Work, true),
        ("richard", "east-3-table", Act::Eat, true),
    ];
    for (who, place, does, trades) in places {
        assert!(!it.trades(house(who)));
        let man = crate::parish::Person {
            at: [0.; 2],
            faces: [1., 0.],
            place: place.into(),
            does: Some(does),
            called: None,
        };
        it.folk.insert(who.into(), man);
        assert_eq!(it.trades(house(who)), trades, "{who} {place}");
        it.folk.clear();
    }
}

#[test]
fn the_grave_opens_the_chest_of_the_court_from_its_day_on() {
    let (mut it, kinds) = parish(17, 12.);
    it.man.purse = Purse::of(60);
    let mut visit = visit("richard");
    assert!(visit.wares(&it, &kinds).is_empty() && !visit.buy(&mut it, &kinds, 0));
    it.pass(super::super::DAY, false);
    let sword = visit.wares(&it, &kinds)[0];
    assert_eq!((sword.kind.id.as_str(), sword.price), ("forfeit", Some(60)));
    // Between the twelve pence of the jurors and eighteen.
    assert!((48..=72).contains(&sword.price.unwrap()) && sword.due.is_none());
    assert!(visit.buy(&mut it, &kinds, 0) && visit.wares(&it, &kinds).is_empty());
    assert_eq!(
        (it.man.purse.sum(), it.man.pack[0].kind.as_str()),
        (0, "forfeit")
    );
    assert_eq!(it.chests["richard"].purse.sum(), 300);
    // He buys nothing, but takes it back as long as he stands there.
    assert_eq!(visit.offers(&it, &kinds)[0].price, Some(60));
    let other = self::visit("richard");
    assert_eq!(other.offers(&it, &kinds)[0].no, Some(No::Strange));
}

#[test]
fn the_carter_sells_a_soldiers_sword_after_his_second_market_day() {
    // Tuesday follows Saturday, and he was at Malton on it.
    let (mut it, kinds) = parish(12, 12.);
    let (all, days) = (Rounds::all(), Days::around(it.now));
    let john = all.number("john-carter").unwrap();
    let due = all.due_in(&days, john, it.now, false);
    assert_eq!(
        (it.now.weekday(), all.places[due.place].id.as_str()),
        (1, "malton")
    );
    it.man.purse = Purse::of(167);
    let mut visit = visit("john-carter");
    let sees = |it: &Parish| {
        visit
            .wares(it, &kinds)
            .iter()
            .any(|it| it.kind.id == "long")
    };
    assert!(!sees(&it) && it.new_wares().count() == 0);
    it.pass(super::super::DAY, false);
    assert!(sees(&it) && it.new_wares().eq(["long"]));
    let wares = visit.wares(&it, &kinds);
    let i = row(&wares, "long");
    // Three shillings and sixpence. He lent three on it.
    let sword = wares[i];
    assert_eq!((sword.price, sword.no), (Some(168), Some(No::Money(167))));
    assert!(matches!(sword.why, Some(Why::Told(line)) if line.contains("three shillings")));
    // For a horse he waits, but not for this, whoever works for him.
    let mut his = it.clone();
    his.worked.insert("carter".into(), his.now);
    assert!(his.worked_for("john-carter"));
    his.man.purse = Purse::of(147);
    let wares = visit.wares(&his, &kinds);
    assert!(wares[row(&wares, "brown")].due.is_some());
    let sword = wares[row(&wares, "long")];
    assert_eq!((sword.price, sword.due), (Some(148), None));
    assert_eq!(
        (sword.no, sword.why),
        (Some(No::Money(147)), Some(Why::Friend))
    );

    assert!(!visit.buy(&mut it, &kinds, i));
    it.man.purse.add(Purse::of(1));
    assert!(visit.buy(&mut it, &kinds, i));
    assert_eq!(
        (it.man.purse.sum(), it.chests["john-carter"].purse.sum()),
        (0, 264)
    );
    assert!(it.new_wares().count() == 0 && it.man.pack[0].kind == "long");
    // The smith gives three shillings for it, as he says.
    let smith = smith();
    let offers = smith.offers(&it, &kinds);
    assert_eq!((offers[0].price, offers[0].no), (Some(144), None));
    assert!(words::all("long for sale", "nicholas")[0].contains("three shillings"));
}

/// York on this day of September.
fn york(day: i64, hour: f64) -> Parish {
    let (mut it, _) = parish(day, hour);
    it.arrives(Place::York);
    it
}

fn shop(kind: &str) -> &'static House {
    traders()
        .find(|h| h.shop.is_some() && h.has.iter().any(|w| w.kind == kind))
        .unwrap()
}

fn behind(it: &mut Parish, house: &House) {
    let place = house.shop.clone().unwrap();
    let all = Rounds::at(Place::York);
    let at = all.places[all.place(&place).unwrap()].at.into();
    it.folk.insert(
        house.who.clone(),
        crate::parish::Person {
            at,
            faces: [1., 0.],
            place,
            does: Some(Act::Work),
            called: None,
        },
    );
}

#[test]
fn every_open_shop_trades_at_its_own_board_and_can_buy_its_goods_back() {
    let all = Rounds::at(Place::York);
    let kinds = Kinds::read().unwrap();
    let mut it = york(13, 10.);
    it.man.purse = Purse::of(1000);
    let days = Days::around(it.now);
    let mut crafts = BTreeSet::new();
    for place in all.places.iter().filter(|p| p.sells.is_some()) {
        let craft = place.sells.as_ref().unwrap();
        crafts.insert(craft);
        let mut sellers = traders().filter(|h| h.shop.as_ref() == Some(&place.id));
        let house = sellers.next().unwrap();
        assert!(sellers.next().is_none());
        let who = &house.who;
        assert_eq!(PEOPLE[who].called, format!("the {craft}"));
        let n = all.number(who).unwrap();
        let due = all.due_in(&days, n, it.now, false);
        assert_eq!(all.places[due.place].id, place.id);
        assert!(all.works(&days, n, it.now));
        behind(&mut it, house);
        let mut visit = Visit::new(house);
        let number = visit.wares(&it, &kinds).len();
        assert!((2..=5).contains(&number));
        for ware in &house.has {
            let before = (coins(&it), count(it.things()), it.man.purse.sum());
            let wares = visit.wares(&it, &kinds);
            let i = row(&wares, &ware.kind);
            let line = wares[i];
            let [low, high] = line.kind.price;
            assert!((low..=high).contains(&line.price.unwrap()));
            assert!(
                house
                    .comes
                    .iter()
                    .any(|s| s.kind == ware.kind && s.up_to == ware.count && s.costs > 0)
            );
            assert!(visit.buy(&mut it, &kinds, i), "{who}");
            let offers = Visit::new(house).offers(&it, &kinds);
            let i = row(&offers, &ware.kind);
            assert!(
                offers[i].no.is_none() && offers[i].price.unwrap() <= before.2 - it.man.purse.sum()
            );
            assert!(visit.sell(&mut it, &kinds, i));
            assert_eq!((coins(&it), count(it.things()), it.man.purse.sum()), before);
        }
        it.folk.clear();
    }
    assert_eq!(crafts.len(), 11);
    it.check(&kinds).unwrap();
}

#[test]
fn york_mending_and_buying_stay_with_the_craft() {
    let (mut it, kinds) = parish(13, 10.);
    it.arrives(Place::York);
    it.man.purse = Purse::of(500);
    it.man.worn.clear();
    for (sells, own, other) in [
        ("shoes", "waxed-boots", "grey-hood"),
        ("russet-cote", "blue-cote", "shoes"),
        ("leather-girdle", "scabbard", "linen-shirt"),
        ("castile", "long", "leather-girdle"),
        ("bit", "stirrups", "clay-jar"),
    ] {
        let house = shop(sells);
        let mut visit = Visit::new(house);
        it.man.pack = [own, other]
            .map(|id| Thing {
                worn: 0.2,
                ..Thing::new(id)
            })
            .into();
        let offers = visit.offers(&it, &kinds);
        assert_eq!((offers[0].no, offers[1].no), (None, Some(No::Strange)));
        assert_eq!(visit.repairs(&it, &kinds).len(), 1);
        let sum = coins(&it);
        assert!(!visit.buy(&mut it, &kinds, 0));
        assert!(!visit.sell(&mut it, &kinds, 0));
        assert_eq!(visit.repair(&mut it, &kinds, 0), None);
        behind(&mut it, house);
        it.folk.get_mut(&house.who).unwrap().does = Some(Act::Sleep);
        assert!(!it.trades(house));
        behind(&mut it, house);
        assert!(it.finishes(&house.who, 3600.).is_some());
        assert!(visit.repair(&mut it, &kinds, 0).unwrap() > 0);
        assert_eq!(it.man.pack.iter().find(|t| t.kind == own).unwrap().worn, 0.);
        assert_eq!(coins(&it), sum);
        it.folk.clear();
    }
}

#[test]
fn a_regular_customer_pays_less_until_the_seller_sees_him_steal() {
    let kinds = Kinds::read().unwrap();
    let mut it = york(11, 10.);
    let house = shop("laced-boots");
    behind(&mut it, house);
    let mut visit = Visit::new(house);
    it.man.purse = Purse::of(500);
    let price = |p: &Parish| {
        let all = Visit::new(house).wares(p, &kinds);
        let line = all[row(&all, "laced-boots")];
        (line.price.unwrap(), line.why)
    };
    let mut stranger = it.clone();
    assert!(visit.buy(&mut it, &kinds, 0));
    assert_eq!(price(&it), price(&stranger));
    it.now = it.now.next(10.);
    stranger.now = it.now;
    let usual = price(&stranger).0;
    let (less, why) = price(&it);
    assert!(less < usual && why == Some(Why::Customer));
    let deed = it.did(What::Took, Some("alan"), Some("loaf"), Vec3::ZERO);
    assert!(it.misses(deed, &house.who));
    assert_eq!(price(&it).0, less);
    assert!(it.finds(deed, &house.who, glam::Vec2::ZERO));
    let (more, why) = price(&it);
    assert!(more > less && why == Some(Why::Saw));
    let mut prices = BTreeSet::new();
    for _ in 0..7 {
        prices.insert(price(&stranger).0);
        stranger.now = stranger.now.next(10.);
    }
    assert!(prices.len() > 1);
}

#[test]
fn old_york_gets_only_missing_chests_and_pays_for_later_deliveries() {
    let kinds = Kinds::read().unwrap();
    let mut it = york(11, 8.);
    let baker = shop("loaf");
    let butcher = shop("bacon");
    it.chests.remove(&butcher.who);
    let old: Chest = serde_json::from_str(r#"{"things":[{"kind":"loaf","count":1}]}"#).unwrap();
    it.chests.insert(baker.who.clone(), old.clone());
    it.furnish();
    assert_eq!(it.chests[&baker.who], old);
    assert_eq!(it.chests[&butcher.who].things.len(), 2);
    it.pass(3600., false);
    assert_eq!(it.chests[&baker.who], old);
    it.chests.get_mut(&baker.who).unwrap().purse = Purse::of(2);
    it.pass(super::super::DAY, false);
    let chest = &it.chests[&baker.who];
    assert_eq!((chest.purse.sum(), chest.things[0].count), (0, 3));
    it.furnish();
    assert_eq!(it.chests[&baker.who].things[0].count, 3);
    it.check(&kinds).unwrap();
}

#[test]
fn a_new_lot_costs_him_money_and_the_day_of_delivery_decides_its_wear() {
    let house = shop("shoes");
    let mut it = york(13, 8.);
    let chest = it.chests.get_mut(&house.who).unwrap();
    chest.things.retain(|t| t.kind != "shoes");
    let paid = chest.purse.sum();
    let before = it.now;
    it.now = it.now.after(3600.);
    let mut slow = it.clone();
    it.supply(before);
    let chest = &it.chests[&house.who];
    let shoes = chest.things.iter().find(|t| t.kind == "shoes").unwrap();
    assert_eq!((shoes.count, paid - chest.purse.sum()), (3, 54));
    assert!(shoes.worn <= 0.25);
    slow.now = slow.now.after(super::super::DAY);
    slow.supply(before);
    assert_eq!(&slow.chests[&house.who], chest);
}

#[test]
fn a_loaf_on_the_board_is_still_part_of_the_bakers_stock() {
    let mut it = york(13, 10.);
    it.sets_out(|_| true);
    let loaf = it.lying.iter().find(|on| on.thing.kind == "loaf").unwrap();
    let who = loaf.thing.whose.clone().unwrap();
    let before = it.chests[&who].clone();
    it.arrives(Place::Wharram);
    it.pass(super::super::DAY, false);
    assert_eq!(it.chests[&who], before);
}

#[test]
fn bread_and_meat_feed_him_and_a_lid_keeps_bread_dry() {
    let (mut it, kinds) = parish(13, 10.);
    let man = &mut it.man;
    for id in ["loaf", "white-loaf", "salt-beef", "bacon"] {
        let meal = kinds.get(id).unwrap().meal.unwrap();
        man.hold(Thing::new(id));
        man.body.hunger = 1.;
        for _ in 0..meal.bites {
            assert!(man.bite(&kinds));
        }
        assert!(man.held.is_none() && man.body.hunger < 0.31);
    }
    for (id, room) in [
        ("clay-pot", 1),
        ("clay-jar", 2),
        ("ash-bowl", 1),
        ("ash-box", 2),
    ] {
        man.pack = vec![
            Thing::new(id),
            Thing {
                count: 3,
                ..Thing::new("white-loaf")
            },
        ];
        man.hold(Thing::new("loaf"));
        assert_eq!(man.spoils(), 4 - room);
        assert_eq!(man.pack[1].count, room);
    }
}

#[test]
fn a_pouch_saves_the_herbs_he_carries_but_none_in_a_chest() {
    let (mut it, _) = parish(13, 10.);
    it.man.carry(Thing::new("yarrow"));
    it.man.carry(Thing::new("leather-pouch"));
    it.chests
        .get_mut("margaret")
        .unwrap()
        .things
        .push(Thing::new("yarrow"));
    it.pass(3600., false);
    let bare = it.chests["margaret"].things.last().unwrap().worn;
    assert!(bare > 0. && it.man.pack[0].worn == bare * 0.5);
}

#[test]
fn boots_help_on_foot_and_the_lorimers_gear_only_in_the_saddle() {
    use crate::parish::Road;
    let road = Road::between(Place::Wharram, Place::York).unwrap();
    let travel = |rides, boots: Option<&str>, gear: &[&str]| {
        let (mut it, _) = parish(13, 8.);
        if rides {
            it.mounted = Some("brown".into());
        }
        if let Some(id) = boots {
            it.man.worn.insert(Slot::Boots, Thing::new(id));
        }
        for id in gear {
            it.man.carry(Thing::new(id));
        }
        it.travels(road);
        it.man
    };
    let shod = travel(false, Some("shoes"), &[]);
    let boots = travel(false, Some("waxed-boots"), &[]);
    assert!(shod.body.tired < travel(false, None, &[]).body.tired);
    assert!(shod.worn[&Slot::Boots].worn > boots.worn[&Slot::Boots].worn);
    let gear = ["bit", "stirrups", "stirrups"];
    let foot = travel(false, None, &gear);
    assert!(foot.pack.iter().all(|t| t.worn == 0.));
    let rides = travel(true, None, &gear);
    assert_eq!(rides.pack.iter().filter(|t| t.worn > 0.).count(), 2);
    let one = travel(true, None, &["bit"]);
    assert!(
        rides.body.tired < one.body.tired && one.body.tired < travel(true, None, &[]).body.tired
    );
}

#[test]
fn one_candle_fills_one_lantern_and_a_stone_wears_as_he_whets() {
    let (mut it, kinds) = parish(13, 10.);
    let man = &mut it.man;
    man.carry(Thing::new("tallow-candle"));
    assert!(!man.tend(0));
    let mut lamp = Thing {
        lit: true,
        ..Thing::new("lantern")
    };
    assert!(lamp.burn(14400., &kinds));
    man.torch = Some(lamp);
    assert!(man.tend(0) && man.pack.is_empty());
    assert_eq!(man.torch, Some(Thing::new("lantern")));
    man.sword = Some(Thing {
        worn: 0.25,
        ..Thing::new("durham")
    });
    man.carry(Thing::new("whetstone"));
    assert!(man.tend(0));
    assert!(man.sword.as_ref().unwrap().worn < 0.2 && man.pack[0].worn > 0.);
}

#[test]
fn every_board_of_york_has_a_seller_who_stands_behind_it() {
    let all = Rounds::at(Place::York);
    let kinds = Kinds::read().unwrap();
    let day = Days::around(york(13, 10.).now);
    let mut sellers = BTreeSet::new();
    for it in BOARDS.iter() {
        let who = it.whose.as_ref().unwrap();
        assert!(sellers.insert(who), "{who} has two");
        assert!(kinds.of(&Thing::new(&it.kind)).is_some(), "{}", it.kind);
        let house = MARKET.houses.iter().find(|house| &house.who == who);
        let has = |ware: &&Ware| ware.kind == it.kind && ware.count > 1;
        assert!(house.unwrap().has.iter().any(|ware| has(&ware)), "{who}");
        let number = all.number(who).unwrap();
        let (at, does) = all.whereabouts(&day, number, york(13, 10.).now);
        let far = at.distance(Vec3::from(it.at).truncate());
        assert!(
            does == Some(Act::Work) && far < 2.,
            "{who}: {does:?} {far} m"
        );
    }
    assert!(sellers.len() > 50);
}

#[test]
fn the_sellers_of_york_set_out_a_ware_and_take_it_in_at_night() {
    let mut it = york(13, 10.);
    let (chests, all) = (it.chests.clone(), it.things().count());
    it.sets_out(|_| false);
    assert!(it.lying.is_empty() && !it.has_set_out());
    it.sets_out(|_| true);
    let out = it.lying.len();
    assert_eq!(out, BOARDS.len());
    assert!(it.has_set_out() && it.lying.iter().all(|on| it.is_set_out(on)));
    // Nothing has come out of nothing.
    assert_eq!(it.things().count(), all + out);
    for on in &it.lying {
        let who = on.thing.whose.as_ref().unwrap();
        let count = |all: &BTreeMap<String, Chest>| {
            let same = |thing: &&Thing| thing.kind == on.thing.kind;
            let things = all[who].things.iter().filter(same);
            things.map(|thing| thing.count).sum::<u32>()
        };
        assert_eq!(count(&it.chests) + 1, count(&chests), "{who}");
    }
    let before = it.lying.clone();
    it.sets_out(|_| true);
    assert_eq!(it.lying, before);

    // Nobody works any more, but he stands there and looks at one of them.
    it.now = Moment::at(it.now.date(), 23.);
    let seen = Vec3::from(before[0].at);
    it.sets_out(|at| at != seen);
    assert_eq!(it.lying, before[..1]);
    it.sets_out(|_| true);
    assert!(it.lying.is_empty());
    assert_eq!(it.chests, chests);
    // On the feast of the Cross and on Sunday the shops are shut.
    for day in [14, 17] {
        let mut it = york(day, 10.);
        it.sets_out(|_| true);
        assert!(it.lying.is_empty());
    }
}

#[test]
fn what_he_takes_from_a_board_is_stolen_and_there_is_one_less() {
    let mut it = york(13, 10.);
    it.sets_out(|_| true);
    let i = (it.lying.iter().position(|on| on.thing.kind == "loaf")).unwrap();
    let (on, out) = (it.lying[i].clone(), it.lying.len());
    let who = on.thing.whose.clone().unwrap();
    it.take(i).unwrap();
    assert_eq!(it.lying.len(), out - 1);
    let deed = it.deeds.last().unwrap();
    assert_eq!((deed.what, &deed.to), (What::Took, &Some(who.clone())));
    // Another one comes, but not before his eyes.
    let left = |it: &Parish| {
        let loaves = it.chests[&who].things.iter().filter(|t| t.kind == "loaf");
        loaves.map(|t| t.count).sum::<u32>()
    };
    let had = left(&it);
    it.sets_out(|at| at != Vec3::from(on.at));
    assert_eq!((it.lying.len(), left(&it)), (out - 1, had));
    it.sets_out(|_| true);
    assert_eq!((it.lying.len(), left(&it)), (out, had - 1));
    // A loaf that he has bought and puts down there stays his.
    let mut it = york(13, 23.);
    it.lay(Thing::new("loaf"), on.at, 0.);
    it.sets_out(|_| true);
    assert_eq!(it.lying.len(), 1);
    // In the village nobody has such a board.
    let (mut it, _) = parish(14, 10.);
    let before = it.lying.clone();
    it.sets_out(|_| true);
    assert!(it.lying == before && !it.has_set_out());
}

#[test]
fn a_sword_can_be_worn_laid_down_put_away_and_saved() {
    let folder = std::env::temp_dir().join(format!("englandrpg-swords-{}", std::process::id()));
    let path = folder.join("parish.json");
    for kind in Kinds::read()
        .unwrap()
        .iter()
        .filter(|kind| kind.sort == Sort::Sword)
    {
        let (mut it, kinds) = parish(14, 9.);
        // It is the only one there is, whoever has it.
        for chest in it.chests.values_mut() {
            chest.things.retain(|thing| thing.kind != kind.id);
        }
        let sword = Thing {
            worn: 0.3,
            ..Thing::new(&kind.id)
        };
        let saved = |it: &Parish| {
            it.save(&path).unwrap();
            let back = Parish::load(&path, &kinds).unwrap();
            assert_eq!(back.as_ref(), Some(it), "{}", kind.id);
        };
        it.man.receive(sword.clone(), &kinds);
        saved(&it);
        assert!(it.man.use_from_pack(0, &kinds) && it.man.pack.is_empty());
        assert_eq!(it.man.sword.as_ref(), Some(&sword));
        saved(&it);
        assert!(it.man.load(&kinds) > kind.kilograms);
        let down = it.man.give(At::Sword).unwrap();
        it.lay(down, [1., 2., 0.], 0.5);
        saved(&it);
        let lies = it.lying.iter().position(|it| it.thing == sword).unwrap();
        assert_eq!(it.take(lies).as_ref(), Some(&sword));
        assert!(it.store(At::Hand) && it.stored().contains(&sword));
        saved(&it);
    }
    std::fs::remove_dir_all(&folder).unwrap();
}

#[test]
fn there_is_bread_and_ale_on_the_table_every_morning() {
    let (mut it, kinds) = parish(5, 5.);
    let there = |it: &Parish, kind: &str| {
        let on = |lies: &&Lying| lies.thing.kind == kind;
        it.lying
            .iter()
            .filter(on)
            .map(|lies| lies.thing.count)
            .sum::<u32>()
    };
    assert_eq!(["loaf", "ale-cup"].map(|kind| there(&it, kind)), [1; 2]);
    assert_eq!(it.stock("loaf"), 3);
    assert!(!it.table_waits());
    // For more than a year, on feasts too, however much he eats.
    for day in 0..400 {
        let eats = day % 5 != 2;
        while let Some(i) = it.lying.iter().position(|_| eats) {
            it.take(i);
            it.man.held = None;
        }
        it.pass(22.9 * 3600., false);
        assert!(!it.table_waits(), "{}", it.now.hour());
        it.pass(1.1 * 3600., true);
        assert!(it.table_waits());
        let had = it.stock("loaf");
        it.lay_table();
        // A second time does nothing, nor does a loaf that lies there.
        assert_eq!(it.stock("loaf"), had - u32::from(eats));
        it.lay_table();
        for kind in ["loaf", "ale-cup"] {
            assert_eq!(there(&it, kind), 1, "{kind} after {day} days");
        }
    }
    // What he has dropped elsewhere is no bread on the table.
    it.lying.clear();
    it.lay(Thing::new("loaf"), [0.; 3], 0.);
    it.lay_table();
    assert_eq!(there(&it, "loaf"), 2);
    it.check(&kinds).unwrap();
    // It comes out of the house and out of nowhere else.
    it.lying.clear();
    it.chests.get_mut("margaret").unwrap().things.clear();
    it.lay_table();
    assert!(it.lying.is_empty());
}

#[test]
fn a_harness_that_fits_him_lies_in_his_chest_once() {
    let (mut it, kinds) = parish(5, 10.);
    let items = ["linen-shirt", "quilted-aketon", "mail-shirt"].map(str::to_owned);
    let before = it.stored().len();
    it.lend(&kinds, &items);
    // Without its strap the mail is not whole, and the shirt is no armour.
    assert_eq!(it.stored().len(), before + 1);
    let aketon = it.stored().last().unwrap();
    assert_eq!(aketon.kind, "aketon");
    assert_eq!(aketon.whose.as_deref(), Some(LORDS_MAN));
    // It never comes a second time, wherever he has left it.
    assert!(it.fetch(before));
    it.lend(&kinds, &items);
    assert_eq!(it.stored().len(), before);
    assert!(it.man.use_from_pack(0, &kinds));
    it.lend(&kinds, &items);
    assert_eq!(it.stored().len(), before);
    it.check(&kinds).unwrap();
}

#[test]
fn what_he_puts_into_the_chest_comes_out_again_and_hers_stays_hers() {
    let (mut it, kinds) = parish(5, 10.);
    let hers = it.stored().to_vec();
    assert!(
        hers.iter()
            .all(|it| it.whose.as_deref() == Some("margaret"))
    );
    it.man.sword = Some(Thing::new("castile"));
    it.man.worn.insert(Slot::Shirt, Thing::new("linen-shirt"));
    it.man.carry(Thing {
        count: 2,
        ..Thing::new("whetstone")
    });
    let start = it.clone();
    assert!(it.store(At::Pack(0)) && it.store(At::Pack(0)) && !it.store(At::Pack(0)));
    // His whetstones lie beside hers, not on the same heap.
    assert_eq!(it.stored().len(), hers.len() + 1);
    assert!(it.store(At::Sword) && it.man.sword.is_none());
    assert_eq!(it.man.loose().count(), 0);
    it.pass(40. * super::super::DAY, true);
    assert!(it.fetch(hers.len()) && it.fetch(hers.len()) && it.fetch(hers.len()));
    assert_eq!(
        (&it.man.pack[0], it.man.pack.len()),
        (&start.man.pack[0], 2)
    );
    assert_eq!(it.stored(), hers);
    assert!(!it.fetch(hers.len()));
    // He can take what is hers. It is still hers on him.
    assert!(it.fetch(0));
    assert_eq!(it.man.pack.last(), Some(&hers[0]));
    it.check(&kinds).unwrap();
}

#[test]
fn he_works_in_his_own_hours() {
    let (mut it, _) = parish(6, 9.);
    let hours = |it: &Parish, work: f64| it.finishes("nicholas", 3600. * work);
    assert_eq!(hours(&it, 2.), Some(2. * 3600.));
    // He eats at noon, for an hour or so.
    let long = hours(&it, 4.).unwrap() / 3600.;
    assert!((4.8..5.4).contains(&long), "{long}");
    assert_eq!(hours(&it, 9.), None);
    it.now = it.now.next(20.);
    assert_eq!(hours(&it, 1.), None);
    // On the day after that nobody works.
    it.now = it.now.next(9.).next(9.);
    assert_eq!((hours(&it, 1.), it.now.rest_day().is_some()), (None, true));
    // Somebody without a round works as long as it is light.
    let (it, _) = parish(6, 9.);
    assert_eq!(it.finishes("robert", 4. * 3600.), Some(4. * 3600.));
    assert_eq!(it.finishes("robert", 10. * 3600.), None);
}

impl Parish {
    /// How many of a kind his mother has in the house.
    fn stock(&self, kind: &str) -> u32 {
        let all = self.chests["margaret"].things.iter();
        all.filter(|it| it.kind == kind).map(|it| it.count).sum()
    }
}

#[test]
fn mending_costs_what_the_thing_is_worth_more_afterwards() {
    let (mut it, kinds) = parish(5, 10.);
    let blade = Thing {
        worn: 0.6,
        count: 2,
        ..Thing::new("durham")
    };
    it.man.pack = vec![Thing::new("durham"), blade];
    it.man.sword = Some(Thing::new("castile"));
    let mut visit = smith();
    let repairs = visit.repairs(&it, &kinds);
    let of = |i: usize| (repairs[i].price, repairs[i].no);
    assert_eq!([of(0), of(1)], [(None, Some(No::Whole)); 2]);
    assert_eq!(of(2), (Some(16), None));
    assert_eq!(visit.repair(&mut it, &kinds, 2), Some(16));
    assert_eq!((it.man.pack[0].count, it.man.pack[1].count), (2, 1));
    assert_eq!(it.man.purse.sum(), 20);
    assert_eq!(visit.repair(&mut it, &kinds, 0), None);
}

#[test]
fn what_a_house_has_sold_comes_back_on_its_day_and_is_paid_for() {
    let (mut it, kinds) = parish(5, 10.);
    let mut visit = smith();
    let stones = |it: &Parish| {
        let chest = &it.chests["nicholas"];
        let stones = chest.things.iter().find(|t| t.kind == "whetstone");
        (stones.map_or(0, |t| t.count), chest.purse.sum())
    };
    for _ in 0..2 {
        let i = row(&visit.wares(&it, &kinds), "whetstone");
        assert!(visit.buy(&mut it, &kinds, i));
    }
    let coins = stones(&it).1;
    assert_eq!(stones(&it).0, 0);
    // Until Monday, hour by hour and all at once.
    it.pass(5.9 * super::super::DAY, true);
    assert_eq!(
        (it.now.day_name().as_str(), stones(&it).0),
        ("Monday the 11th of September", 0)
    );
    let mut slow = it.clone();
    for _ in 0..240 {
        slow.pass(60., false);
    }
    it.pass(4. * 3600., false);
    assert_eq!(stones(&it), (2, coins - 8));
    assert_eq!(stones(&slow), stones(&it));
    // He never has more of them, and without money none come.
    it.pass(7. * super::super::DAY, false);
    assert_eq!(stones(&it), (2, coins - 8));
    let chest = it.chests.get_mut("nicholas").unwrap();
    (chest.purse, chest.things) = (Purse::of(7), vec![]);
    it.pass(70. * super::super::DAY, false);
    assert_eq!(stones(&it), (1, 3));
}

/// Small whole numbers that look like chance and are the same every time.
struct Dice(u64);

impl Dice {
    fn below(&mut self, n: usize) -> usize {
        self.0 = self
            .0
            .wrapping_mul(0x5851_f42d_4c95_7f2d)
            .wrapping_add(0x1405_7b7e_f767_814f);
        ((self.0 >> 33) % n.max(1) as u64) as usize
    }
}

fn coins(it: &Parish) -> u32 {
    let chests = it.chests.values().map(|chest| chest.purse.sum());
    it.man.purse.sum() + chests.sum::<u32>()
}

fn count<'a>(things: impl Iterator<Item = &'a Thing>) -> BTreeMap<String, u32> {
    let mut all = BTreeMap::new();
    for thing in things {
        *all.entry(thing.kind.clone()).or_default() += thing.count;
    }
    all
}

#[test]
fn in_a_hundred_days_no_coin_and_no_thing_appears_or_is_lost() {
    let kinds = Kinds::read().unwrap();
    // What he has less what he owes changes by the price alone.
    let worth = |it: &Parish| {
        let owes = it.owed().into_iter().map(|(_, it)| it.sum).sum::<u32>();
        i64::from(it.man.purse.sum()) - i64::from(owes)
    };
    let mut done = [0; 12];
    for seed in 1..=16 {
        let mut dice = Dice(seed);
        let items = ["short-linen", "linen-shirt", "wool-hose"].map(str::to_owned);
        let mut it = Parish::begin(&kinds, &items);
        it.man.sword = Some(Thing::new("castile"));
        it.man.purse = Purse::of(300);
        for id in ["loaf", "cheese", "ale-cup", "grey-wool-hose", "hatchet"] {
            it.man.carry(Thing::new(id));
        }
        // York has most of the houses, and every second visit is in the village.
        let (york, village): (Vec<_>, Vec<_>) =
            traders().partition(|it| it.who.starts_with("york-"));
        let (mut sum, mut all) = (coins(&it), count(it.things()));
        let last = it.now.after(100. * super::super::DAY);
        while it.now < last {
            let houses = [&york, &village][dice.below(2)];
            let mut visit = Visit::new(houses[dice.below(houses.len())]);
            for n in 0..1 + dice.below(4) {
                // Whoever comes to the smith asks him to mend something.
                let mends = n == 0 && !visit.house.repairs.is_empty();
                let what = if mends { 2 } else { dice.below(done.len()) };
                let i = dice.below(it.man.pack.len().max(4));
                let held = it.man.held.clone();
                let had = worth(&it);
                let price = match what {
                    0 => visit.wares(&it, &kinds).get(i).and_then(|it| it.price),
                    1 => visit.offers(&it, &kinds).get(i).and_then(|it| it.price),
                    _ => None,
                };
                let price = price.map_or(0, i64::from) * [-1, 1][what.min(1)];
                let did = match what {
                    0 => visit.buy(&mut it, &kinds, i),
                    1 => visit.sell(&mut it, &kinds, i),
                    2 => {
                        let all = visit.repairs(&it, &kinds);
                        let i = all.iter().position(|it| it.no.is_none());
                        i.is_some_and(|i| visit.repair(&mut it, &kinds, i).is_some())
                    }
                    3 => {
                        let job = [DOUGH, REAPERS, "smith"][dice.below(3)];
                        let job = Job::of(job).unwrap();
                        it.hires(job).is_ok() && it.earn(job).is_some()
                    }
                    4 => {
                        let from: Vec<_> = it.man.things().map(|(at, _)| at).collect();
                        let from = from[dice.below(from.len())];
                        let thing = it.man.give(from);
                        let gone = thing.is_some();
                        if let Some(thing) = thing {
                            it.lay(thing, [i as f32, 0., 0.], 1.);
                        }
                        gone
                    }
                    5 => it.take(i).is_some(),
                    6 => it.man.use_from_pack(i, &kinds),
                    7 => it.man.unpack(i).map(|thing| it.man.hold(thing)).is_some(),
                    8 => it.man.bite(&kinds),
                    9 => it.repay(dice.below(it.debts.len())) > 0,
                    10 => {
                        let at = it.man.loose().nth(i).map(|(at, _)| at);
                        at.is_some_and(|at| it.store(at))
                    }
                    _ => it.fetch(i),
                };
                if ![2, 3].contains(&what) {
                    let change = if did { price } else { 0 };
                    assert_eq!(worth(&it), had + change, "{what}");
                }
                // Food goes with its last bite.
                if let (8, true, None, Some(eaten)) = (what, did, &it.man.held, held) {
                    *all.get_mut(&eaten.kind).unwrap() -= 1;
                }
                done[what] += u32::from(did);
                all.retain(|_, n| *n > 0);
                assert_eq!(
                    (coins(&it), count(it.things())),
                    (sum, all.clone()),
                    "{what}"
                );
                it.check(&kinds).unwrap();
            }
            // Everything he has wears, and food keeps.
            let has: Vec<_> = it.man.things().map(|(at, _)| at).collect();
            for at in has {
                if let Some(thing) = it.man.thing_mut(at)
                    && kinds.of(thing).is_some_and(|kind| kind.meal.is_none())
                {
                    thing.worn = 1_f32.min(thing.worn + 0.1);
                }
            }
            let before = it.now;
            let seconds = 600. + dice.below(20 * 3600) as f64;
            let mut twin = it.clone();
            twin.now = before.after(seconds);
            let (came, paid) = twin.supply(before);
            it.pass(seconds, dice.below(2) == 0);
            assert!(it.chests == twin.chests);
            sum -= paid;
            for thing in came {
                *all.entry(thing.kind).or_default() += thing.count;
            }
            if it.table_waits() {
                it.lay_table();
            }
            assert_eq!((coins(&it), count(it.things())), (sum, all.clone()));
        }
    }
    assert!(done.iter().all(|n| *n > 10), "{done:?}");
}
