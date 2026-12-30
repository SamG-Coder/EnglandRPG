//! The page that shows what he has on him, and the one of somebody who
//! trades with him.
use super::*;

fn row(name: &'static str, place: &'static str) -> PackRow {
    PackRow {
        name,
        place,
        amount: "0.42 kg",
        notes: ["In good repair.", "X   Put it on", "Q   Put it down"],
    }
}

/// The page with so many things on the shelf, every second of them worn.
fn pack(count: u8, view: PackView) -> Panel {
    const NAMES: [&str; 2] = ["Linen shirt", "Brown wool hose"];
    let mut p = fight(true, Page::Pack(view));
    let mut rows = [None; PACK_ROWS];
    for (i, slot) in (view.first..count).zip(&mut rows) {
        let worn = usize::from(i % 2);
        *slot = Some(row(NAMES[worn], ["", "worn"][worn]));
    }
    p.scene.stock = Some(Stock {
        who: "NICHOLAS SMYTH",
        rows,
        count,
        ways: [None; PACK_ROWS],
        load: "5.1 kg",
        purse: "9d",
        coins: "two groats and a penny",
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
fn every_thing_in_the_pack_can_be_reached_with_the_mouse_and_with_keys() {
    for (count, view) in views() {
        let p = pack(count, view);
        check_hits(p);
        let shown = usize::from(count).min(PACK_ROWS);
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
        assert_eq!(
            first.travel(Some(from), [0, -1]),
            Some(Open(Page::Pack(view)))
        );
    }
}

#[test]
fn the_names_of_the_shelves_leave_room_for_the_mark() {
    for shelf in [Shelf::PACK, Shelf::TRADE, Shelf::CHEST].concat() {
        let p = pack(3, PackView { shelf, first: 0 });
        let tabs: Vec<_> = (p.buttons().into_iter())
            .filter(|b| matches!(b.kind, Kind::Tab))
            .collect();
        for b in &tabs {
            let name = width(b.label, super::super::art::TAB).unwrap_or(0.);
            let ends = super::super::art::tab(b.label, b.bounds.2);
            let [left, right] = ends.map(|x| x as f32);
            assert!(
                left + name + 10. + right < b.bounds.2 as f32,
                "{:?}",
                b.label
            );
        }
        for (a, b) in tabs.iter().zip(&tabs[1..]) {
            assert_eq!(a.bounds.0 + a.bounds.2, b.bounds.0);
        }
        let last = tabs.last().unwrap().bounds;
        assert_eq!((tabs[0].bounds.0, last.0 + last.2), (10, 510));
    }
}

#[test]
fn the_shelves_follow_each_other_in_a_circle() {
    let start = PackView::START.scroll(3, 20);
    let mut view = start;
    for shelf in [
        Shelf::Arms,
        Shelf::Rest,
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
fn the_pack_shows_a_cap_for_each_action() -> anyhow::Result<()> {
    let mut p = pack(1, PackView::START);
    p.hover = Some(Action::Use(0));
    for output in [[2560, 1440], [3840, 2160]] {
        let (pixels, rect) = raster(p, output)?;
        let scale = Geometry::new(output).scale;
        for y in [514., 535.] {
            // The top and bottom rules lie beyond the letters.
            for edge in [y - 9., y + 9.] {
                let row = (edge * scale).round() as usize;
                let x = (34. * scale).round() as usize;
                assert!((row - 1..=row + 1).any(|j| pixels[j * rect.x as usize + x][0] > 100));
            }
        }
    }
    Ok(())
}

#[test]
fn a_heavy_purse_and_a_long_list_stay_inside_the_page() -> anyhow::Result<()> {
    let coins = "seven nobles, seven half nobles, seven quarter nobles, seven groats, \
                 seven halfgroats, seven pennies, seven halfpennies and seven farthings";
    for (count, view) in views() {
        let mut p = pack(count, view);
        let stock = p.scene.stock.as_mut().unwrap();
        (stock.purse, stock.coins) = ("£17 13s 11¾d", coins);
        for size in WINDOWS {
            let (pixels, _) = match raster(p, size) {
                Ok(data) => data,
                Err(e) if e.to_string() == "menu requires a system typeface" => return Ok(()),
                Err(e) => return Err(e),
            };
            let g = Geometry::new(size);
            let edge = (512. * g.scale).ceil() as usize;
            let rows: Vec<_> = pixels.chunks(g.size[0] as usize).collect();
            assert!(rows.iter().all(|row| row[edge..].iter().all(|p| p[3] == 0)));
            assert!(rows.last().unwrap().iter().all(|p| p[3] == 0));
            // Between the purse and the button.
            let gap = [342., 348.].map(|x| (x * g.scale) as usize);
            let foot = (560. * g.scale) as usize;
            assert!(
                rows[foot..]
                    .iter()
                    .all(|row| row[gap[0]..gap[1]].iter().all(|p| p[3] == 0))
            );
        }
    }
    Ok(())
}

#[test]
#[ignore = "draws the page of his skills into out/checks, to look at it"]
fn draw_the_skills() -> anyhow::Result<()> {
    let shelf = Shelf::Skills;
    let mut p = pack(0, PackView { shelf, first: 0 });
    let stock = p.scene.stock.as_mut().unwrap();
    for (i, it) in crate::parish::Skill::all().iter().enumerate() {
        stock.rows[i] = Some(PackRow {
            name: &it.name,
            place: "",
            amount: "Level 2",
            notes: [&it.does, &it.grows, ""],
        });
        stock.ways[i] = Some(17 * i as u8);
        stock.count += 1;
    }
    p.hover = Some(Use(3));
    let (pixels, at) = raster(p, [1920, 1080])?;
    let mut file = format!("P6 {} {} 255\n", at.x, at.y).into_bytes();
    file.extend(pixels.iter().flat_map(|[r, g, b, _]| [r, g, b]));
    Ok(std::fs::write("out/checks/skills.ppm", file)?)
}
