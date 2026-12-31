//! The whole path of the blood on two short clothed columns, which stand in
//! for bodies so that no fitted resident is needed.
use super::{
    Bleeds, Effects,
    atlas::Mail,
    bleed::Cut,
    carry::Bodies,
    droplet::Drop,
    floor::Floor,
    run::DT,
    sheet::{Mesh, Sheet},
    stage::{Around, Balance, Blow, Man, Stage},
    worker::{Event, Line, Tick},
};
use crate::{
    combat::{DROPS, Make, flesh::Lost, wound::Depths},
    footing::Footing,
    people::{Rigid, Weights, joint},
    scene::ROOMS,
};
use glam::{Mat4, Quat, Vec2, Vec3};
use std::{
    collections::HashMap,
    sync::{Arc, LazyLock},
};

const TOP: f32 = 1.30;

/// A column of this radius from 0.86 m to the top.
fn column(radius: f32, step: f32, woven: bool) -> Arc<Sheet> {
    const SIDES: u32 = 48;
    const ROWS: u32 = 24;
    let mut mesh = Mesh::default();
    for j in 0..=ROWS {
        for i in 0..=SIDES {
            let turn = i as f32 / SIDES as f32 * std::f32::consts::TAU;
            let z = 0.86 + (TOP - 0.86) * j as f32 / ROWS as f32;
            mesh.points
                .push(Vec3::new(radius * turn.sin(), -radius * turn.cos(), z));
            if woven {
                mesh.threads.push(Vec2::new(turn * radius, z) / 0.08);
            }
            if i < SIDES && j < ROWS {
                let a = j * (SIDES + 1) + i;
                mesh.faces.push([a, a + 1, a + SIDES + 1]);
                mesh.faces.push([a + 1, a + SIDES + 2, a + SIDES + 1]);
            }
        }
    }
    Arc::new(Sheet::build(step, &[mesh]))
}

fn blade() -> Arc<Sheet> {
    let p = [[-0.02, 0.], [0.02, 0.], [0.006, 0.74], [-0.006, 0.74]];
    let mesh = Mesh {
        points: [-0.002, 0.002]
            .into_iter()
            .flat_map(|y| p.map(|[x, z]| Vec3::new(x, y, z)))
            .collect(),
        threads: vec![],
        faces: vec![[0, 1, 2], [0, 2, 3], [4, 6, 5], [4, 7, 6]],
    };
    Arc::new(Sheet::build(0.00125, &[mesh]))
}

fn stage(clothed: bool) -> Stage {
    crowd(3, clothed)
}

fn crowd(count: usize, clothed: bool) -> Stage {
    static SKIN: LazyLock<Arc<Sheet>> = LazyLock::new(|| column(0.07, 0.00125, false));
    static LINEN: LazyLock<Arc<Sheet>> = LazyLock::new(|| column(0.073, 0.003, true));
    static WOOL: LazyLock<Arc<Sheet>> = LazyLock::new(|| column(0.079, 0.0035, true));
    let none = || Arc::new(Sheet::build(0.003, &[]));
    let man = || Man {
        sheets: if clothed {
            [SKIN.clone(), LINEN.clone(), WOOL.clone(), none()]
        } else {
            [SKIN.clone(), none(), none(), none()]
        },
        reach: vec![(Vec3::new(0., 0., 1.08), 0.32)],
    };
    // One for every sword there is.
    let men = (0..count).map(|_| Some(man())).collect();
    Stage::new(men, Make::one_handed().iter().map(|_| blade()).collect())
}

fn deep(actor: usize, angle: f32, z: f32, vessels: f32) -> Cut {
    let turn = Quat::from_rotation_z(angle);
    Cut {
        actor,
        joint: 0,
        entry: turn * Vec3::new(0., -0.07, z),
        along: turn * Vec3::new(0.8, 0., 0.6),
        inward: turn * Vec3::Y,
        length: 0.07,
        depth: 0.02,
        area: Depths {
            skin: 0.07 * 0.006,
            muscle: 0.07 * 0.014,
            vessels: 0.015 * vessels,
            ..Default::default()
        },
    }
}

/// The second man stands two metres beside the first.
fn bodies() -> Bodies {
    let mut b = Bodies::default();
    b.reach(1);
    b.roots[1].offset = Vec3::X * 2.;
    b
}

struct Room {
    floor: Floor,
    bodies: Bodies,
    earth: f32,
}

impl Room {
    fn new(earth: f32) -> Self {
        let area = [Vec2::splat(-9.), Vec2::splat(9.)];
        Self {
            floor: Footing::level(area, Vec2::ZERO).unwrap().into(),
            bodies: bodies(),
            earth,
        }
    }

    fn blow(&self, cut: &Cut) -> Blow {
        let place = self.bodies.roots[cut.actor];
        let turn = Quat::from_rotation_arc(Vec3::Z, cut.along);
        Blow {
            owner: Some(1 - cut.actor),
            sword: Mat4::from_rotation_translation(turn, place.point(cut.entry - cut.along * 0.4)),
            make: Default::default(),
            along: 0.5,
            velocity: cut.inward * 7.,
            energy: 0.7,
        }
    }

    fn strike(&self, stage: &mut Stage, cut: Cut) {
        stage.strike(cut, &self.blow(&cut), &self.bodies, &Self::skin);
    }

    fn skin(_: usize, _: Vec3) -> Weights {
        Weights {
            joint: [0; 4],
            weight: [u16::MAX, 0],
        }
    }

    /// Both swords hang still in the air.
    fn swords() -> ([Mat4; ROOMS], [&'static Make; ROOMS]) {
        let at = Mat4::from_translation(Vec3::new(0., 1., 1.));
        ([at; ROOMS], Default::default())
    }

    fn pass(&self, stage: &mut Stage, dt: f32) {
        self.wield(stage, Default::default(), dt);
    }

    /// They have these swords in the meantime.
    fn wield(&self, stage: &mut Stage, makes: [&'static Make; ROOMS], dt: f32) {
        stage.advance(
            dt,
            (Self::swords().0, makes),
            &Around {
                bodies: &self.bodies,
                skin: &Self::skin,
                floor: &self.floor,
                below: &|_| (0., self.earth),
                pressure: [1.; ROOMS],
            },
        );
    }
}

type Digest = (Vec<i64>, [usize; 6]);

/// Everything that a later step could depend on, rounded to a nanolitre.
fn digest(stage: &Stage) -> Digest {
    summary(&stage.balance(), &stage.drops, stage.gauge())
}

fn summary(b: &Balance, drops: &[Option<Drop>], gauge: [usize; 6]) -> Digest {
    let parts = [
        b.shed, b.inside, b.skin, b.linen, b.wool, b.steel, b.beads, b.hems, b.air, b.ground,
    ];
    let mut all: Vec<i64> = parts.iter().map(|v| (v * 1000.).round() as i64).collect();
    let drops = drops.iter().flatten();
    all.extend(drops.flat_map(|d| d.position.to_array().map(|v| (v * 1e6) as i64)));
    (all, gauge)
}

/// Whether the picture gets anything.
fn shown(stage: &Stage) -> bool {
    let mut mail = Mail::default();
    stage.show(&mut mail);
    !mail.pages.is_empty()
}

#[test]
fn every_microlitre_is_somewhere_from_the_wound_to_the_ground() {
    for (clothed, earth, vessels) in [(false, 0., 0.012), (true, 1., 0.)] {
        let room = Room::new(earth);
        let mut s = stage(clothed);
        room.strike(&mut s, deep(0, 0.3, 1.18, vessels));
        for second in 1..=20 {
            for _ in 0..60 {
                room.pass(&mut s, 1. / 60.);
            }
            let b = s.balance();
            assert!(b.error.abs() < 1e-5 * b.shed + 0.01, "{second} s {b:?}");
        }
        let b = s.balance();
        assert!(b.shed > 1500. && b.unplaced < 0.002 * b.shed, "{b:?}");
        if clothed {
            assert!(b.linen > 200. && b.wool > 60., "{b:?}");
        } else {
            // It runs down the skin, hangs from the edge and falls.
            assert!(b.linen + b.wool == 0. && b.ground > 0.3 * b.shed, "{b:?}");
        }
    }
}

#[test]
fn blood_on_a_man_on_his_back_spreads_and_runs_over_his_sides() {
    let mut room = Room::new(0.);
    // What was in front of him is now above.
    room.bodies.roots[0] = Rigid {
        rotation: Quat::from_rotation_x(-std::f32::consts::FRAC_PI_2),
        offset: Vec3::Z * 0.4,
    };
    for (clothed, vessels) in [(false, 0.012), (true, 0.)] {
        let mut s = stage(clothed);
        room.strike(&mut s, deep(0, 0., 1.1, vessels));
        for _ in 0..1200 {
            room.pass(&mut s, 1. / 60.);
        }
        let b = s.balance();
        assert!(b.error.abs() < 1e-5 * b.shed + 0.01, "{b:?}");
        assert!(b.shed > 1500. && b.beads < 0.4 * b.shed, "{b:?}");
        if clothed {
            assert!(b.linen + b.wool > 0.5 * b.shed, "{b:?}");
        } else {
            assert!(b.ground > 0.4 * b.shed, "{b:?}");
        }
    }
}

#[test]
fn the_table_tells_hair_which_skin_is_wet() {
    let room = Room::new(0.);
    let mut s = stage(false);
    room.strike(&mut s, deep(0, 0., 1.2, 0.));
    let (mut pages, mut rows) = (HashMap::new(), HashMap::new());
    let mut wet = 0;
    for picture in 1..=240 {
        room.pass(&mut s, 1. / 60.);
        let mut mail = Mail::default();
        s.show(&mut mail);
        let some = mail.pages.into_iter();
        pages.extend(some.map(|(page, note, words)| (page, (note, words))));
        rows.extend(mail.entries);
        // Skin of the first man is coat zero.
        for [_, value] in rows.values().filter(|r| r[0] != 0 && r[0] >> 28 == 0) {
            let (own, words): &(u32, [u32; 512]) = &pages[&(value & 0xffff)];
            let bits = |least: f32| {
                let mut cells = [0; 8];
                for (v, word) in words.iter().enumerate() {
                    let eighth = [v & 7, v >> 3 & 7, v >> 6].map(|x| x / 4);
                    let held = ((word & 2047) as f32 / 2047.).powi(2) * 4.;
                    cells[eighth[0] + 2 * eighth[1] + 4 * eighth[2]] += u32::from(held > least);
                }
                (0..8).fold(0, |all, i| all | u32::from(cells[i] >= 4) << i)
            };
            let note = own & 255;
            assert_eq!(note & bits(0.022), bits(0.022));
            assert_eq!(note & !bits(0.018), 0);
            if note != 0 {
                wet += 1;
                assert!((own >> 8) as f32 <= picture as f32 / 60.);
            }
        }
    }
    assert!(wet > 1000, "{wet}");
}

#[test]
fn the_picture_rate_does_not_change_the_blood() {
    let room = Room::new(0.);
    let run = |steps: &[f32]| {
        let mut s = stage(true);
        room.strike(&mut s, deep(0, 0., 1.2, 0.006));
        let (mut time, mut i, mut second) = (0f32, 0, false);
        while time < 3.99999 {
            if time > 1.99999 && !std::mem::replace(&mut second, true) {
                room.strike(&mut s, deep(1, 1.4, 1.1, 0.));
            }
            let dt = steps[i % steps.len()] / 120.;
            room.pass(&mut s, dt);
            // Drawing must not matter either.
            if i % 3 == 0 {
                shown(&s);
            }
            time += dt;
            i += 1;
        }
        digest(&s)
    };
    let one = run(&[1.]);
    assert_eq!(one, run(&[1.]));
    for steps in [&[2.][..], &[4.], &[0.5], &[1., 3., 2., 2.]] {
        assert_eq!(one, run(steps), "{steps:?}");
    }
}

#[test]
fn a_clean_encounter_does_nothing_and_a_new_one_starts_clean() {
    let room = Room::new(0.);
    let mut s = stage(true);
    room.pass(&mut s, 0.5);
    assert!(!shown(&s) && s.gauge() == [0; 6]);
    room.strike(&mut s, deep(0, 0., 1.2, 0.));
    room.pass(&mut s, 0.5);
    assert!(shown(&s) && s.gauge()[3] > 0);
    s.clear();
    assert!(!shown(&s) && s.gauge() == [0; 6] && s.balance().shed == 0.);
    // The second encounter is exactly like a first one.
    let mut fresh = stage(true);
    for s in [&mut s, &mut fresh] {
        room.strike(s, deep(1, 0.7, 1.2, 0.));
        for _ in 0..90 {
            room.pass(s, 1. / 60.);
        }
    }
    assert_eq!(digest(&s), digest(&fresh));
}

/// What lay on a sword goes out of sight with it, and he does not find it
/// again on the next one.
#[test]
fn another_sword_is_clean_and_the_books_still_agree() {
    let room = Room::new(0.);
    let mut s = stage(false);
    room.strike(&mut s, deep(0, 0.3, 1.18, 0.012));
    room.pass(&mut s, 0.1);
    let [first, other] = [0, 1].map(|i| &Make::one_handed()[i]);
    let stained = s.balance();
    assert!(stained.steel > 0.);
    for make in [other, first] {
        let mut makes = [first; ROOMS];
        makes[1] = make;
        room.wield(&mut s, makes, 1. / 60.);
        let b = s.balance();
        assert!(b.steel == 0. && b.unplaced >= stained.steel, "{b:?}");
        assert!(b.error.abs() < 1e-5 * b.shed + 0.01, "{b:?}");
    }
}

#[test]
fn the_thread_gives_the_same_blood_at_any_picture_rate() {
    let room = Room::new(0.);
    let cut = deep(0, 0.2, 1.2, 0.006);
    let mut alone = stage(true);
    room.strike(&mut alone, cut);
    for _ in 0..240 {
        room.pass(&mut alone, 1. / 120.);
    }
    for each in [1, 2, 7, 240] {
        let mut line = Line::open(|| Ok(stage(true)), Room::skin).unwrap();
        // The second encounter on one thread is like the first.
        for again in [false, true] {
            if again {
                line.clear();
                assert!(line.shown.drops.iter().all(Option::is_none));
            }
            line.tell(Event::Floor(Box::new(room.floor.clone())));
            line.turn(true, false);
            let sent = line.marks.with(|m| std::mem::take(&mut m.pages).len());
            assert!(again || sent == 0, "{sent} pages before the first cut");
            let blow = (cut, room.blow(&cut), room.bodies.clone());
            line.tell(Event::Blow(Box::new(blow)));
            for tick in 1..=240 {
                let (swords, makes) = Room::swords();
                line.tell(Event::Tick(Box::new(Tick {
                    aloft: None,
                    bodies: room.bodies.clone(),
                    swords,
                    makes,
                    pressure: [1.; ROOMS],
                    dt: 1. / 120.,
                })));
                if tick % each == 0 {
                    line.turn(false, false);
                }
            }
            line.settle();
            let balance = line.shown.balance.as_ref().unwrap();
            let seen = summary(balance, &line.shown.drops, line.shown.gauge);
            assert_eq!(seen, digest(&alone), "{each} ticks per picture");
            assert!(
                line.marks
                    .with(|m| !m.pages.is_empty() && !m.entries.is_empty())
            );
        }
    }
}

/// A light wound after a heavy one that has healed bleeds with its own strength.
#[test]
fn whoever_has_washed_begins_with_his_whole_blood_pressure() {
    let mut all = super::Effects::default();
    all.peak[3] = 0.2;
    all.wash(None, 7);
    assert_eq!(all.peak[3], 0.2);
    all.wash(Some(3), 7);
    assert_eq!(all.peak, [0.; ROOMS]);
}

#[test]
fn a_fight_goes_on_without_the_surfaces() {
    let mut line = Line::open(|| anyhow::bail!("not here"), Room::skin).unwrap();
    for _ in 0..3 {
        line.tell(Event::Clear);
        line.turn(false, false);
        line.settle();
        line.clear();
    }
    assert!(line.shown.balance.is_none() && line.shown.gauge == [0; 6]);
}

#[test]
fn a_second_report_of_one_stroke_only_deepens_it() {
    let room = Room::new(0.);
    let mut s = stage(false);
    let mut cut = deep(0, 0., 1.2, 0.);
    (cut.depth, cut.area.muscle) = (0.006, 0.07 * 0.001);
    room.strike(&mut s, cut);
    let once = s.balance().shed;
    room.strike(&mut s, cut);
    assert!((s.balance().shed - once).abs() < 1., "nothing new to throw");
    room.pass(&mut s, 0.1);
    room.strike(&mut s, deep(0, 0., 1.2, 0.));
    assert_eq!(s.wounds.len(), 1);
    assert_eq!(s.wounds[0].cut.depth, 0.02);
    room.pass(&mut s, 1.);
    assert!(s.balance().error.abs() < 0.01);
    room.strike(&mut s, deep(0, 0., 1.2, 0.));
    assert_eq!(s.wounds.len(), 2);
}

/// The lower half of the column has come off, like a forearm below the elbow.
#[test]
fn a_stump_is_where_the_way_of_the_blood_ends() {
    const PLANE: f32 = 1.1;
    let room = Room::new(0.);
    let skin = |_: usize, _: Vec3| Weights {
        joint: [7; 4],
        weight: [u16::MAX, 0],
    };
    let around = Around {
        bodies: &room.bodies,
        skin: &skin,
        floor: &room.floor,
        below: &|_| (0., 0.),
        pressure: [1.; ROOMS],
    };
    for (clothed, vessels) in [(false, 0.012), (true, 0.), (true, 0.012)] {
        let mut s = stage(clothed);
        let mut old = deep(0, 0.3, 1.02, 0.);
        old.joint = 7;
        s.strike(old, &room.blow(&old), &room.bodies, &skin);
        for _ in 0..240 {
            s.advance(DT, Room::swords(), &around);
        }
        assert!(s.lowest(0) < PLANE || clothed);
        let mut cut = deep(0, 0.3, PLANE + 0.004, vessels);
        (cut.joint, cut.depth) = (7, 0.14);
        s.strike(cut, &room.blow(&cut), &room.bodies, &skin);
        let below = |s: &Stage| -> f64 {
            let coats = s.field.coats[..4].iter();
            let wet = coats.flat_map(|c| {
                (0..c.sheet.len() as u32).map(|id| {
                    let (cell, i) = (c.sheet.cell(id), (c.base + id) as usize);
                    let held = (s.field.liquid[i] + s.field.solid[i]) * cell.area;
                    f64::from(if cell.point.z < PLANE - 0.004 {
                        held
                    } else {
                        0.
                    })
                })
            });
            wet.sum()
        };
        s.lose(0, Lost::new(7, Vec3::Z * PLANE, Vec3::NEG_Z), &skin);
        let then = below(&s);
        let mut lowest = f32::INFINITY;
        for _ in 0..2400 {
            s.advance(DT, Room::swords(), &around);
            lowest = lowest.min(s.lowest(0));
        }
        let b = s.balance();
        println!(
            "{clothed} {vessels} lowest {lowest:.4} {:?} {b:?}",
            s.gauge()
        );
        assert!(b.error.abs() < 1e-5 * b.shed + 0.01, "{b:?}");
        assert!(lowest > PLANE - 0.005, "{lowest}");
        assert!(
            (below(&s) - then).abs() < 0.02 * b.shed,
            "{then} {}",
            below(&s)
        );
        assert!(
            b.ground > 0.2 * b.shed && b.unplaced < 0.05 * b.shed,
            "{b:?}"
        );
        assert!(s.wounds[0].dry && s.wounds[0].flow(1.) == 0. && s.wounds[1].flow(1.) > 0.);
        let (face, out) = s.wounds[1].mouth().unwrap();
        assert!(out == Vec3::NEG_Z && face.truncate().length() < 0.02);
        assert!((face.z - PLANE).abs() < 1e-4);
    }
}

#[test]
fn a_cut_neck_pours_in_beats_and_soon_fails() {
    let room = Room::new(0.);
    let skin = |_: usize, _: Vec3| Weights {
        joint: [joint::NECK as u8; 4],
        weight: [u16::MAX, 0],
    };
    let around = Around {
        bodies: &room.bodies,
        skin: &skin,
        floor: &room.floor,
        below: &|_| (0., 0.),
        pressure: [1.; ROOMS],
    };
    let mut s = stage(false);
    let mut cut = deep(0, 0.3, 1.104, 0.012);
    (cut.joint, cut.depth) = (joint::NECK, 0.14);
    s.strike(cut, &room.blow(&cut), &room.bodies, &skin);
    s.lose(0, Lost::new(joint::NECK, Vec3::Z * 1.1, Vec3::NEG_Z), &skin);
    let mut shed = vec![];
    let mut most = 0;
    for _ in 0..12 {
        for _ in 0..120 {
            s.advance(DT, Room::swords(), &around);
            most = most.max(s.drops.iter().flatten().count());
        }
        shed.push(s.balance().shed);
    }
    let b = s.balance();
    println!("{shed:?} {most} {b:?}");
    assert!(b.error.abs() < 1e-5 * b.shed + 0.01, "{b:?}");
    assert!(b.unplaced < 0.05 * b.shed, "{b:?}");
    // Well over a cupful in three seconds, and hardly any more at the end.
    assert!(
        shed[2] > 20_000. && shed[11] - shed[10] < 0.4 * shed[0],
        "{shed:?}"
    );
    assert!((12..=DROPS).contains(&most));
}

/// Drops are drawn as far ahead as the fight is of the thread. Both must
/// count the same seconds after a restart, whatever was still under way.
#[test]
fn a_restart_keeps_both_clocks_together() {
    let room = Room::new(0.);
    let walk = crate::people::tests::level(0.);
    let man = crate::people::Locomotion::new(Vec3::ZERO, 0.)
        .step(&walk, Vec3::ZERO, 0., |_| 0.)
        .frame;
    let frames = [man.clone(), man];
    let line = Line::open(|| Ok(stage(false)), Room::skin).unwrap();
    let mut blood = Effects {
        line: Some(line.into()),
        ..Default::default()
    };
    let cut = deep(0, 0.2, 1.2, 0.006);
    for turns in [0, 1, 3] {
        blood.stained = true;
        let blow = (cut, room.blow(&cut), room.bodies.clone());
        let line = blood.line.as_mut().unwrap().get_mut();
        line.tell(Event::Blow(Box::new(blow)));
        let (swords, makes) = Room::swords();
        let man = |i: usize| {
            Some(Bleeds {
                frame: frames.get(i)?,
                sword: swords[i],
                make: makes[i],
                flow: 0.1,
            })
        };
        for tick in 0..40 {
            blood.advance(std::array::from_fn(man), DT, &room.floor.ground);
            if tick % 15 == 14 && tick / 15 < turns {
                blood.line.as_mut().unwrap().get_mut().turn(true, false);
            }
        }
        blood.reset();
        let line = blood.line.as_mut().unwrap().get_mut();
        line.turn(true, false);
        line.turn(true, false);
        assert_eq!(blood.clock, line.shown.clock, "{turns} pictures");
    }
}

#[test]
fn a_long_fight_stays_inside_its_fixed_storage() {
    let room = Room::new(0.);
    let mut s = stage(true);
    let mut worst = std::time::Duration::ZERO;
    for i in 0..40 {
        let turn = i as f32 * 2.4;
        let z = 0.95 + 0.3 * (i as f32 * 0.618).fract();
        room.strike(&mut s, deep(i % 2, turn, z, 0.02 * (i % 3) as f32));
        for _ in 0..120 {
            let start = std::time::Instant::now();
            room.pass(&mut s, 1. / 60.);
            shown(&s);
            worst = worst.max(start.elapsed());
        }
        let [wounds, beads, _, pages, tiles, _] = s.gauge();
        assert!(wounds <= 2 * super::atlas::CUTS && beads <= super::run::BEADS);
        assert!(pages <= super::atlas::PAGES && tiles <= super::atlas::GROUND);
    }
    let b = s.balance();
    assert!(b.error.abs() < 1e-4 * b.shed, "{b:?}");
    assert!(b.unplaced < 0.05 * b.shed, "{b:?}");
    println!("{:?} worst {worst:?} {b:?}", s.gauge());
}

/// Every drop asks for room again as it runs. After a killing each picture used
/// to wait longer than the last one for the same answer.
#[test]
fn blood_that_finds_no_room_takes_no_more_time() {
    let room = Room::new(0.);
    let [free, full] = [false, true].map(|full| {
        let mut s = stage(true);
        if full {
            s.fill_up();
        }
        let start = std::time::Instant::now();
        for i in 0..12 {
            let z = 0.95 + 0.3 * (i as f32 * 0.618).fract();
            room.strike(&mut s, deep(i % 2, i as f32 * 2.4, z, 0.03));
            for _ in 0..30 {
                room.pass(&mut s, 1. / 60.);
            }
        }
        let b = s.balance();
        println!("full {full}: {:?}, {:?} {b:?}", start.elapsed(), s.gauge());
        start.elapsed()
    });
    assert!(full < 4 * free, "{full:?} instead of {free:?}");
}

#[test]
fn the_shader_reads_the_same_storage() {
    use super::atlas::{CUTS, PAGES, RECEIVERS, SLOTS, WORDS};
    let code = include_str!("../../../shaders/contact.glsl");
    for line in [
        format!("vec4 bounds[{}];", 2 * RECEIVERS),
        format!("vec4 cuts[{}];", 4 * CUTS * ROOMS),
        format!("uvec2 table[{SLOTS}];"),
        format!("uint notes[{PAGES}];"),
        format!("&{}u];", SLOTS - 1),
        format!("uint first={CUTS}u*stainRoom(flags);"),
        format!("STAIN_BLADES={}u;", 4 * ROOMS),
        format!("STAIN_GROUND={}u;", RECEIVERS - 1),
        format!("words[id*{WORDS}u+"),
    ] {
        assert!(code.contains(&line), "{line}");
    }
    assert!(PAGES < 0xffff && SLOTS.is_power_of_two() && ROOMS == 32);
}

/// Everybody who has a room bleeds from three wounds at the same time. Nobody's
/// blood is lost for want of room, every wound can be seen, and none of them
/// costs more than the one before.
#[test]
fn as_many_bleed_as_he_cuts() {
    let mut last = std::time::Duration::ZERO;
    for count in [1, 4, 10, ROOMS - 1] {
        let mut room = Room::new(0.);
        let mut s = crowd(ROOMS, true);
        for man in 1..=count {
            room.bodies.reach(man);
            room.bodies.roots[man].offset = Vec3::new(1.2 * (man % 6) as f32, 0.2 * man as f32, 0.);
            s.enter(man, Some(man));
        }
        let (mut worst, mut all) = (std::time::Duration::ZERO, std::time::Duration::ZERO);
        for turn in 0..3 {
            for man in 1..=count {
                let mut cut = deep(
                    1,
                    turn as f32 * 2.1 + man as f32,
                    1.1,
                    0.012 * (turn % 2) as f32,
                );
                let blow = room.blow(&cut);
                cut.actor = man;
                s.strike(cut, &blow, &room.bodies, &Room::skin);
            }
            for _ in 0..90 {
                let start = std::time::Instant::now();
                room.pass(&mut s, 1. / 60.);
                shown(&s);
                worst = worst.max(start.elapsed());
                all += start.elapsed();
            }
        }
        let b = s.balance();
        let (wounds, left) = (s.gauge()[0], s.field.atlas.left());
        println!(
            "{count} bleed: {:?} a picture, {worst:?} at the most, room for {left} bricks, {b:?}",
            all / 270
        );
        assert_eq!(wounds, 3 * count);
        assert!(
            b.error.abs() < 1e-4 * b.shed + 0.01 && b.unplaced < 0.05 * b.shed,
            "{b:?}"
        );
        // A whole crowd fills it, and nothing that is there already goes away.
        assert!(left > 0 || count > 10);
        for man in 1..=count {
            let coats = 4 * man..4 * man + 4;
            let head = s.field.head([glam::Vec4::ZERO; 2]);
            let stained = |coat: usize| head.receivers[coat][0].x <= head.receivers[coat][1].x;
            assert!(coats.into_iter().any(stained), "{man} is clean");
        }
        // The limit is loose, for other work goes on beside the tests.
        assert!(last.is_zero() || all < last * 40, "{all:?} after {last:?}");
        if last.is_zero() {
            last = all;
        }
    }
}
