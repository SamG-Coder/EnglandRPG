//! The page that shows what he has on him, and the one of somebody who
//! trades with him.
use super::*;

fn row(name: &'static str, place: &'static str) -> PackRow {
    PackRow {
        name,
        place,
        amount: "0.42 kg",
        notes: ["In good repair.", "X   Put it on", "Q   Put it down"],
        picture: Picture::named("linen-shirt"),
        ..PackRow::default()
    }
}

/// The page with so many things on the shelf, every second of them worn.
fn pack(count: u8, view: PackView) -> Panel {
    const NAMES: [&str; 2] = ["Linen shirt", "Brown wool hose"];
    let mut p = fight(true, Page::Pack(view));
    let mut rows = [None; PACK_ROWS];
    let shown = rows.iter_mut().take(view.rows());
    for (i, slot) in (view.first..count).zip(shown) {
        let worn = usize::from(i % 2);
        let mut own = row(NAMES[worn], ["", "worn"][worn]);
        if view.shelf.has_quests() {
            own.seal = Some(crate::parish::goals::Seal::of(
                crate::parish::goals::Kind::Story,
            ));
        }
        *slot = Some(own);
    }
    p.scene.stock = Some(Stock {
        who: "Nicholas Smyth",
        rows,
        count,
        ways: [None; PACK_ROWS],
        load: "5.1 kg",
        purse: "9d",
        coins: "two groats and a penny",
        counts: [0, 0, 1, 0, 2, 0, 0, 0],
        day: None,
    });
    p
}

fn views() -> impl Iterator<Item = (u8, PackView)> {
    let counts = [0, 1, PACK_ROWS as u8, PACK_ROWS as u8 + 1, 21];
    let shelves = [Shelf::PACK, Shelf::TRADE, Shelf::CHEST].concat();
    shelves.into_iter().flat_map(move |shelf| {
        counts.into_iter().flat_map(move |count| {
            let top = PackView { shelf, first: 0 };
            [0, 3, 127].map(|down| (count, top.scroll(down, count)))
        })
    })
}

#[test]
fn the_book_answers_the_pointer() -> anyhow::Result<()> {
    for shelf in [Shelf::PACK, Shelf::TRADE, Shelf::CHEST].concat() {
        let top = PackView { shelf, first: 0 };
        for view in [top, top.scroll(3, 21)] {
            let least = answers(pack(21, view))?;
            assert!(least.0 > 0.35, "{view:?}: {least:?}");
        }
    }
    Ok(())
}

#[test]
fn every_thing_in_the_pack_can_be_reached_with_the_mouse_and_with_keys() {
    for (count, view) in views() {
        let p = pack(count, view);
        check_hits(p);
        let shown = usize::from(count).min(view.rows());
        let things = |p: Panel| {
            let actions = p.buttons().into_iter().map(|b| b.action);
            actions.filter(|a| matches!(a, Use(_))).count()
        };
        assert_eq!(things(p), shown);
        // Down from the first thing to the last one, and the list follows.
        let mut at = Use(0);
        let mut view = PackView { first: 0, ..view };
        for next in 1..count {
            let stock = pack(count, view).scene.stock.unwrap();
            (view, at) = view.step(stock, at, true).unwrap();
            assert_eq!(at, Use(next));
            assert_eq!(pack(count, view).focus(at), Some(at));
        }
        let last = pack(count, view);
        assert!(view.step(last.scene.stock.unwrap(), at, true).is_none());
        if count > 0 {
            assert_eq!(last.travel(Some(at), [0, 1]), Some(Back));
            assert_eq!(last.travel(None, [0, 1]), Some(Use(view.first)));
        }
        for _ in 1..count {
            let stock = pack(count, view).scene.stock.unwrap();
            (view, at) = view.step(stock, at, false).unwrap();
        }
        let first = pack(count, view);
        assert!(view.first == 0 && view.step(first.scene.stock.unwrap(), at, false).is_none());
        let from = if count > 0 { at } else { Back };
        // Above the quests that are open stand those that are done.
        let shelf = if view.shelf == Shelf::Quests {
            Shelf::Done
        } else {
            view.shelf
        };
        let above = PackView { shelf, ..view };
        assert_eq!(
            first.travel(Some(from), [0, -1]),
            Some(Open(Page::Pack(above)))
        );
    }
}

#[test]
fn the_names_of_the_shelves_stand_beside_each_other() {
    for shelf in [Shelf::PACK, Shelf::TRADE, Shelf::CHEST].concat() {
        let p = pack(3, PackView { shelf, first: 0 });
        let tabs: Vec<_> = (p.buttons().into_iter())
            .filter(|b| matches!(b.kind, Kind::Tab))
            .collect();
        assert_eq!(tabs.iter().filter(|b| b.checked).count(), 1);
        for (a, b) in tabs.iter().zip(&tabs[1..]) {
            assert_eq!(a.bounds.0 + a.bounds.2, b.bounds.0);
        }
        let last = tabs.last().unwrap().bounds;
        assert!((last.0 + last.2) as f32 <= book::PLAN.right);
    }
}

#[test]
fn the_shelves_follow_each_other_in_a_circle() {
    let start = PackView::START.scroll(3, 20);
    let mut view = start;
    for shelf in [
        Shelf::Arms,
        Shelf::Rest,
        Shelf::Today,
        Shelf::Quests,
        Shelf::Service,
        Shelf::Debts,
        Shelf::Skills,
        Shelf::Clothes,
    ] {
        view = view.beside(true);
        assert_eq!((view.shelf, view.first), (shelf, 0));
        assert_eq!(view.beside(false).beside(true), view);
    }
    let mut view = PackView::TRADE;
    for shelf in [Shelf::Sell, Shelf::Work, Shelf::Owed, Shelf::Buy] {
        view = view.beside(true);
        assert!(view.shelf == shelf && shelf.trades());
        assert_eq!(view.beside(false).beside(true), view);
    }
    let mut view = PackView::CHEST;
    for shelf in [Shelf::Outside, Shelf::Inside] {
        view = view.beside(true);
        assert!(view.shelf == shelf && shelf.stores() && !shelf.trades());
        assert_eq!(view.beside(false).beside(true), view);
    }
    assert_eq!((start.first, start.scroll(127, 20).first), (3, 12));
    assert_eq!(start.scroll(-128, 20), PackView::START);
    // A list that has become shorter.
    assert_eq!(start.scroll(0, 9).first, 1);
}

#[test]
fn a_menu_without_the_pack_has_no_sign_of_it() {
    for page in [Page::Pause, Page::Options, Page::Scene, Page::Quit] {
        for b in fight(true, page).buttons() {
            assert!(!matches!(
                b.action,
                Use(_) | Scroll(_) | Open(Page::Pack(_))
            ));
        }
    }
    // A page that has lost its village offers only the way out.
    reachable(fight(true, Page::Pack(PackView::START)), &[Back]);
}

#[test]
fn a_heavy_purse_and_a_long_list_leave_the_edge_of_the_leaf_free() -> anyhow::Result<()> {
    let coins = "seven nobles, seven half nobles, seven quarter nobles, seven groats, \
                 seven halfgroats, seven pennies, seven halfpennies and seven farthings";
    let size = [1280, 720];
    let bare = book::raster(PackView::START, None, None, size)?.0;
    let wide = Geometry::of(Page::Pack(PackView::START), size).size[0] as usize;
    for view in [PackView::START, PackView::TRADE] {
        let mut p = pack(21, view);
        let stock = p.scene.stock.as_mut().unwrap();
        (stock.purse, stock.coins, stock.counts) = ("£17 13s 11¾d", coins, [7; COINS]);
        for row in stock.rows.iter_mut().flatten() {
            row.name = "Fresh plant with flat white heads × 12";
            (row.coins, row.amount) = (Some(3839), "£3 19s 11¾d and food");
        }
        p.hover = Some(Use(2));
        let (pixels, rect) = raster(p, size)?;
        assert_eq!(rect.w, crate::legend::PAGE | crate::legend::BOOK);
        assert!(pixels != bare);
        assert!(pixels.iter().all(|&[r, g, b, a]| r.max(g).max(b) <= a));
        // Nothing is written on the last finger's width.
        let edge = wide * 485 / 500;
        let changed = pixels
            .iter()
            .zip(&bare)
            .enumerate()
            .find(|(i, (a, b))| i % wide > edge && a != b);
        assert!(changed.is_none(), "{changed:?}");
    }
    Ok(())
}
