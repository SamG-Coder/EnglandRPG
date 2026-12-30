//! Look at wounds without a graphics device. Run by hand:
//!
//!     FLESH_LAB=case.json cargo test --release flesh_lab -- --ignored
//!
//! The case names a resident, the events of `review.rs` and a folder, which
//! receives the surfaces near each wound as plain arrays.
use super::{review::Event, *};
use crate::{
    accel::Binding,
    people::{Spare, Wear, cloth::Budget},
    scene::spare,
};
use std::io::Write;

#[derive(serde::Deserialize)]
struct Case {
    resident: std::path::PathBuf,
    folder: std::path::PathBuf,
    events: Vec<Event>,
    /// Keep what lies this close to an event, in metres.
    reach: f32,
    /// The way up from the ground on which a loose arm has come to rest.
    up: Option<[f32; 3]>,
}

/// A loose sleeve that has sunk onto its arm.
struct Lying {
    piece: u8,
    arm: Arm,
    girth: Girth,
    shifts: [Vec3; crate::accel::AROUND],
}

impl Lying {
    fn new(piece: u8, arm: Arm, mut sleeve: loose::Sleeve, up: Vec3) -> Option<Self> {
        let turn = Quat::from_rotation_arc(up, Vec3::Z);
        let wide = sleeve.wide.iter().fold(0., |a, &b| b.max(a));
        let height = Vec3::Z * (wide.min(0.028) + 0.003);
        let place = Mat4::from_rotation_translation(turn, height - turn * sleeve.middle);
        sleeve.start(place, |_| Vec3::ZERO);
        let mut steps = 0;
        while sleeve.moving {
            sleeve.advance(1. / 120., place, |_| 0.);
            steps += 1;
        }
        println!(
            "  sleeve {:.1} mm off an arm of {:.1} mm at rest after {:.2} s",
            sleeve.loose * 1e3,
            wide * 1e3,
            steps as f32 / 120.
        );
        let points: Vec<Vec3> = arm.skin.iter().map(|s| s.0).collect();
        Some(Self {
            piece,
            girth: Girth::new(&points)?,
            shifts: sleeve.shifts(1.),
            arm,
        })
    }

    fn place(&self, p: Vec3, normal: Vec3) -> Vec3 {
        let w = Weights {
            joint: [0; 4],
            weight: [u16::MAX, 0],
        };
        let b = self.arm.loosen(&self.girth, Binding::skin(p, normal, w));
        b.drawn(
            |row| match usize::from(row).checked_sub(self.arm.rows.into()) {
                Some(k) if row != 0 => self.shifts[k],
                _ => Vec3::ZERO,
            },
        )
    }
}

/// He wears everything that he has.
const ALL: u32 = u32::MAX;

fn alone(manifest: &Path) -> Result<Source> {
    let text: serde_json::Value = serde_json::from_slice(&std::fs::read(manifest)?)?;
    let walk = Arc::new(serde_json::from_value(text["motion"].clone())?);
    let mut origins = vec![];
    let mut budget = Budget::default();
    for item in text["items"].as_array().context("items")? {
        let body = item["slot"] == "body";
        let fabric = item.get("fabric").filter(|f| !f.is_null());
        // Mail is never opened.
        if !body && fabric.is_none_or(|f| f == "mail") || item["worn"] == false {
            continue;
        }
        let count = |v: &serde_json::Value| v.as_u64().unwrap_or(0) as usize;
        let stored = count(&item["vertices"]);
        let name = item["asset"].as_str().context("asset")?;
        let path = manifest.with_file_name(format!("{name}.bin"));
        let faces = count(&item["sections"][0]["triangles"]);
        let mut file = std::fs::File::open(&path)?;
        let ids: Vec<u32> = shell::read(&mut file, 64 * stored, 3 * faces)?;
        let vertices = *ids.iter().max().unwrap() as usize + 1;
        let points: Vec<crate::scene::Vertex> = shell::read(&mut file, 0, vertices)?;
        let layer = match fabric.and_then(|f| f.as_str()) {
            None => Layer::Skin,
            Some("linen") => Layer::Linen,
            Some("wool") => Layer::Wool,
            _ => Layer::Leather,
        };
        let fabric = fabric
            .map(|f| serde_json::from_value(f.clone()))
            .transpose()?;
        let under = fabric
            .map(|f| Pattern::load(&path.with_extension("cloth"), f, vertices, &mut budget))
            .transpose()?
            .map(|p| p.alone())
            .unwrap_or_default();
        origins.push(Origin {
            path,
            stored,
            vertices,
            faces,
            deep: Default::default(),
            part: origins.len(),
            first: origins.iter().map(|o: &Origin| o.stored as u32).sum(),
            probe: [points[0].position, points[vertices - 1].position],
            bounds: Origin::bounds(&points),
            map: -1.,
            base: 0,
            wear: Wear {
                item: 1 << origins.len(),
                under: 0,
            },
            region: if body { Region::Body } else { Region::Lower },
            fabric,
            under,
            layer,
        });
    }
    let cloth = origins.split_off(1);
    Ok(Source {
        walk,
        field: manifest.with_file_name("flesh.hgf"),
        skin: origins.pop().context("skin")?,
        cloth,
        strands: crate::scene::resident::strands(manifest)?,
        hair: None,
        head: vec![],
    })
}

/// Room for each of so many, as a scene would have it.
fn empty(men: usize) -> impl Iterator<Item = Place> {
    let [corners, faces] = spare::store(men).map(|n| n as u32);
    let store = Store::new(corners, faces);
    (0..men).map(move |which| {
        let first = spare::LATER + (spare::VERTICES * which) as u32;
        let parts = 20 + 5 * which;
        Place {
            which,
            spare: Spare {
                vertices: first..first + spare::VERTICES as u32,
                parts: parts..parts + 5,
            },
            store: store.clone(),
        }
    })
}

/// All of them with all that their wounds need, for a fight without a picture.
pub(in crate::combat) fn unseen(manifests: &[&Path]) -> Flesh {
    let sources = manifests.iter().map(|m| Some(Arc::new(alone(m).unwrap())));
    let dress = vec![ALL; manifests.len()];
    let places = empty(manifests.len()).map(Some);
    Flesh::of(sources.collect(), places.collect(), dress)
}

/// So many men who cannot be opened.
pub(in crate::combat) fn closed(men: usize) -> Flesh {
    Flesh::of(blank(men), blank(men), vec![0; men])
}

impl Flesh {
    /// Parts that lie loose and bones that are bent, of all of them.
    pub(in crate::combat) fn undone(&self) -> usize {
        let loose: usize = self.fallen.iter().map(Vec::len).sum();
        loose + self.bends.iter().map(Vec::len).sum::<usize>()
    }

    pub(in crate::combat) fn waits(&self) -> bool {
        self.waiting != 0
    }

    /// Whether every step waits for the wounds of the one before.
    pub(in crate::combat) fn steady(&mut self, on: bool) {
        self.steady = on;
    }
}

type Palette = Vec<[[f32; 4]; 2]>;

/// The joints of a man at rest, broken where the case says so.
fn posed(bends: &[(Bend, u8)]) -> Palette {
    let mut joints = [Rigid::ID; JOINTS];
    let far = bent(bends.iter().map(|b| &b.0), &mut joints, 0.);
    let mut palette = joints.to_vec();
    palette.resize(JOINTS + crate::accel::EXTRA, Rigid::ID);
    for ((_, row), far) in bends.iter().zip(far) {
        palette[usize::from(*row)] = far;
    }
    palette.into_iter().map(Rigid::dual).collect()
}

fn dump(
    path: &Path,
    body: &Body,
    sheet: &Sheet,
    palette: &Palette,
    lying: &[Lying],
    near: &[Vec3],
    reach: f32,
) -> Result<()> {
    let mut out = std::io::BufWriter::new(std::fs::File::create(path)?);
    let mut data: Vec<f32> = vec![];
    for (i, c) in sheet.triangles() {
        if !near.iter().any(|p| p.distance(c[0]) < reach) {
            continue;
        }
        for id in sheet.faces[i as usize] {
            let n = sheet.point(id);
            let w = body.rig.bind(n.rest, sheet.region, n.piece, n.hold);
            let motion = if sheet.sleeve(id).is_some() {
                Rigid::ID
            } else {
                w.resolve(palette)
            };
            let sunk = lying.iter().find(|l| l.piece == n.piece && sheet.sewn());
            let drawn = sunk.map_or(motion.point(n.place()), |l| l.place(n.place(), n.normal));
            data.extend(drawn.to_array());
            data.extend((motion.rotation * n.normal).to_array());
            data.extend(n.colour.truncate().to_array());
            data.extend([
                n.rough,
                f32::from(n.piece),
                f32::from(n.old >= sheet.originals()),
            ]);
        }
    }
    out.write_all(bytemuck::cast_slice(&data))?;
    Ok(())
}

/// Faces that a break turns over or folds sharply against their bone.
fn folded(body: &Body, sheet: &Sheet, palette: &Palette) -> usize {
    let mut worst = vec![];
    for (i, _) in sheet.triangles() {
        let ids = sheet.faces[i as usize];
        if ids.iter().any(|&id| sheet.sleeve(id).is_some()) {
            continue;
        }
        let bind = |id: u32| {
            let n = sheet.point(id);
            body.rig.bind(n.rest, sheet.region, n.piece, n.hold)
        };
        let rest = ids.map(|id| sheet.point(id).rest + sheet.point(id).shift);
        let motion = ids.map(|id| bind(id).resolve(palette));
        let moved: [Vec3; 3] = std::array::from_fn(|k| motion[k].point(rest[k]));
        let across = |p: [Vec3; 3]| (p[1] - p[0]).cross(p[2] - p[0]).normalize_or_zero();
        let turn = (motion[0].rotation * across(rest)).dot(across(moved));
        if turn < 0.7 {
            worst.push((turn, i));
        }
    }
    worst.sort_by(|a, b| a.0.total_cmp(&b.0));
    for (turn, i) in worst.iter().take(4) {
        println!("    face {i} turned to {turn:.2}");
        for id in sheet.faces[*i as usize] {
            let n = sheet.point(id);
            let w = body.rig.bind(n.rest, sheet.region, n.piece, n.hold);
            println!(
                "      {id} at {:.5} moved to {:.5} then {:.5} rows {:?} {:?}",
                n.rest,
                n.rest + n.shift,
                w.resolve(palette).point(n.rest + n.shift),
                w.joint,
                w.weight
            );
        }
    }
    worst.len()
}

/// Faces that the opening itself has turned over, before any bone moves them.
fn flipped(sheet: &Sheet) -> usize {
    let mut worst = vec![];
    for (i, _) in sheet.triangles() {
        let ids = sheet.faces[i as usize];
        let nodes = ids.map(|id| sheet.point(id));
        if nodes.iter().all(|n| n.shift == Vec3::ZERO) {
            continue;
        }
        let across = |p: [Vec3; 3]| (p[1] - p[0]).cross(p[2] - p[0]);
        let [old, new] = [
            across(nodes.map(|n| n.rest)),
            across(nodes.map(|n| n.place())),
        ];
        // Walls and thread ends have no size before the cut opens.
        let size = nodes.map(|n| n.rest).map(|p| p.distance(nodes[0].rest));
        let long = size[1].max(size[2]);
        if long < 1e-5 || old.length() < 0.12 * long * long || old.dot(new) > 0. {
            continue;
        }
        worst.push((old.normalize().dot(new.normalize_or_zero()), i));
    }
    worst.sort_by(|a, b| a.0.total_cmp(&b.0));
    for (turn, i) in worst.iter().take(2) {
        println!("    face {i} turned over to {turn:.2}");
        for id in sheet.faces[*i as usize] {
            let n = sheet.point(id);
            println!("      {id} at {:.5} moved to {:.5}", n.rest, n.place());
        }
    }
    worst.len()
}

/// Faces that would stretch between two loose parts, or that hold no number.
fn torn(body: &Body) -> usize {
    let cloth = body.cloth.iter().flatten();
    let sheets = [&body.skin, &body.flesh].into_iter().chain(cloth);
    let bad = |sheet: &Sheet| {
        let faces = sheet.triangles().filter(|(i, corners)| {
            let [a, b, c] = sheet.faces[*i as usize].map(|k| sheet.piece(k));
            a != b || b != c || corners.iter().any(|p| !p.is_finite())
        });
        faces.count()
    };
    sheets.map(bad).sum()
}

/// The spare faces, and what moves the points of the man, as the renderer
/// holds them after every edit so far.
#[derive(Default)]
struct Drawn(
    std::collections::HashMap<(usize, u32), [u32; 3]>,
    shell::Held,
);

impl Drawn {
    fn take(&mut self, edit: &Edit, spare: &Spare) {
        let mut id = spare.vertices.start + edit.first;
        let mut new = edit.bindings.iter();
        for &(count, follow) in &edit.runs {
            let stiff = matches!(follow, crate::accel::Follow::Stiff(_));
            for binding in new.by_ref().take(count as usize) {
                self.1.insert(id, (!stiff).then_some(*binding));
                id += 1;
            }
        }
        for moved in [&edit.rebound, &edit.hair] {
            let mut bindings = moved.items.iter();
            for &(first, count) in &moved.spans {
                let these = (first..first + count).zip(bindings.by_ref().map(|b| Some(*b)));
                self.1.extend(these);
            }
        }
        for (first, count) in edit.stiff.iter().flat_map(|s| &s.1.spans) {
            self.1.extend((*first..first + count).map(|id| (id, None)));
        }
        let mut placed = std::collections::HashSet::new();
        for (part, first, faces) in &edit.faces {
            for (place, ids) in (*first..).zip(faces) {
                assert!(placed.insert((*part, place)), "one place filled twice");
                self.0.insert((*part, place), *ids);
            }
        }
        let hidden = edit.replaced.iter().filter(|r| spare.parts.contains(&r.0));
        for (part, place, ids) in hidden {
            let was = if ids[0] == ids[1] {
                self.0.remove(&(*part, *place));
                None
            } else {
                // A garment goes on again.
                self.0.insert((*part, *place), *ids)
            };
            assert!(was.is_none(), "a face moved to another place");
        }
    }

    /// What it moves in another way than it should, by surface.
    fn astray(&self, body: &mut Body) -> Result<Vec<String>> {
        let mut found = vec![];
        let mut note = |name: &str, wrong: Vec<shell::Astray>| {
            if let Some((p, held, now)) = wrong.first() {
                let (n, held, now) = (wrong.len(), shell::told(held), shell::told(now));
                found.push(format!("{n} of {name}, at {p:.4} {held} and not {now}"));
            }
        };
        note(
            "hair",
            body.fur.astray(&body.field.hairs, &body.rig, &self.1)?,
        );
        let cloth = body.cloth.iter().flatten();
        for sheet in [&body.skin, &body.flesh].into_iter().chain(cloth) {
            note(sheet.layer.name(), sheet.astray(&body.rig, &self.1));
        }
        Ok(found)
    }

    /// Whether it shows exactly the faces that this man should have.
    fn matches(&self, body: &Body, spare: &Spare) -> bool {
        let layers = crate::scene::spare::LAYERS.map(|l| l.0);
        let cloth = (0..body.cloth.len()).filter_map(|i| body.garment(i));
        let sheets = [&body.skin, &body.flesh].into_iter().chain(cloth);
        let mut count = 0;
        for sheet in sheets {
            let part = layers.iter().position(|l| *l == sheet.layer).unwrap();
            for (place, ids) in sheet.laid() {
                if self.0.get(&(spare.parts.start + part, place)) != Some(&ids) {
                    return false;
                }
                count += 1;
            }
        }
        count == self.0.len()
    }
}

/// Many random blows to one man after another. FLESH_STORM names him.
#[test]
#[ignore = "needs a fitted resident named in FLESH_STORM"]
fn flesh_storm() -> Result<()> {
    let resident: std::path::PathBuf = std::env::var("FLESH_STORM")?.into();
    let start = std::env::var("FLESH_SEED").map_or(Ok(0), |s| s.parse::<i32>())?;
    let source = Arc::new(alone(&resident)?);
    let skin = Sheet::load(&source.skin)?;
    let walk = source.walk.clone();
    // One point for every few centimetres. The head has far more of its own.
    let mut cells = std::collections::HashSet::new();
    let even: Vec<u32> = (0..skin.originals())
        .filter(|&i| cells.insert((skin.rest(i) / 0.025).floor().as_ivec3()))
        .collect();
    let mut failed = 0;
    let place = empty(2).next().unwrap();
    let spare = place.spare.clone();
    for round in start..start + 6 {
        let mut body = Body::load(source.clone(), 0, Room::new(place.clone()), ALL)?;
        let mut drawn = Drawn::default();
        let mut sound = true;
        let mut step = 0;
        let mut dice = || {
            step += 1;
            look::random(glam::IVec3::new(round, step, 7), 5)
        };
        for blow in 0..7 {
            // While his limbs are sound he may change his clothes.
            if sound {
                let any = look::random(glam::IVec3::new(round, blow, 11), 5);
                for dress in [!((any * 256.) as u32), ALL, (any * 4096.) as u32] {
                    for edit in &body.change(dress)?.edits {
                        drawn.take(edit, &spare);
                    }
                    ensure!(drawn.matches(&body, &spare), "he is shown in other clothes");
                }
            }
            // A point of the skin and a blade from anywhere outside.
            let i = even[(dice() * even.len() as f32) as usize];
            let p = skin.rest(i);
            let n = skin.point(i).normal;
            let [a, b, c] =
                std::array::from_fn(|_| Vec3::new(dice() - 0.5, dice() - 0.5, dice() - 0.5));
            let inward = (a - n).normalize();
            let along = b.cross(inward).normalize();
            let joint = shell::carrier(p, &walk);
            let normal = along.cross(inward);
            let kind = dice();
            let limb = Chain::of(joint).is_some();
            let clock = std::time::Instant::now();
            let (what, done) = if limb && kind < 0.35 {
                ("sever", body.sever(rig::bone(joint), p, normal, Vec3::ZERO))
            } else if limb && kind < 0.55 {
                let turn = Quat::from_scaled_axis(c * 1.2);
                let through = dice() < 0.5;
                ("break", body.fracture(rig::bone(joint), p, turn, through))
            } else {
                let wound = Wound {
                    joint,
                    entry: p,
                    along,
                    inward,
                    length: 0.02 + 0.14 * dice(),
                    depth: 0.003 + 0.05 * dice() * dice(),
                    through: Default::default(),
                    area: Default::default(),
                    time: blow as f32,
                };
                ("cut", body.open(&wound))
            };
            let ms = clock.elapsed().as_secs_f64() * 1e3;
            sound &= what == "cut";
            for edit in done.iter().flat_map(|d| &d.edits) {
                drawn.take(edit, &spare);
            }
            ensure!(
                drawn.matches(&body, &spare),
                "the renderer shows other faces"
            );
            let torn = torn(&body);
            let astray = drawn.astray(&mut body)?;
            let mass = done.as_ref().ok().and_then(|d| d.cast.as_ref());
            let whole = |c: &Cast| c.weight.iter().map(|w| w.0.mass).sum::<f32>();
            let mass = mass.map_or(String::new(), |c| format!("{:.2} kg", whole(c)));
            let state = done.as_ref().map_or_else(|e| format!("{e:#}"), |_| mass);
            let used = body.room.state();
            println!(
                "{round}.{blow} {ms:6.0} ms {what:5} joint {joint:2} at {p:.3} {used} {state}"
            );
            let refused = ["already", "again", "full", "many"];
            let fine = done.is_ok() || refused.iter().any(|w| state.contains(w));
            if !fine || torn > 0 || !astray.is_empty() {
                failed += 1;
                println!("   FAILED: {torn} torn faces, along {along:.3} inward {inward:.3}");
                for wrong in &astray {
                    println!("   astray: {wrong}");
                }
                if torn > 0 {
                    break;
                }
            }
        }
    }
    ensure!(failed == 0, "{failed} blows went wrong");
    Ok(())
}

#[test]
#[ignore = "needs a fitted resident named in FLESH_LAB"]
fn flesh_lab() -> Result<()> {
    let case: Case = serde_json::from_slice(&std::fs::read(std::env::var("FLESH_LAB")?)?)?;
    std::fs::create_dir_all(&case.folder)?;
    let source = Arc::new(alone(&case.resident)?);
    let walk = source.walk.clone();
    let place = empty(2).next().unwrap();
    let mut body = Body::load(source.clone(), 0, Room::new(place.clone()), ALL)?;
    let mut near = vec![];
    let mut bends = vec![];
    let mut lying = vec![];
    let mut loose = 0;
    for event in &case.events {
        let clock = std::time::Instant::now();
        let mut done = match *event {
            Event::Open { entry, .. } => {
                near.push(Vec3::from(entry));
                body.open(&event.wound(&walk).unwrap())?
            }
            Event::Sever {
                joint,
                point,
                normal,
                push,
                ..
            } => {
                near.push(Vec3::from(point));
                body.sever(joint, point.into(), normal.into(), push.into())?
            }
            Event::Fracture {
                joint,
                point,
                inward,
                degrees,
                through,
                ..
            } => {
                near.push(Vec3::from(point));
                let turn = Flesh::yielding(joint, inward.into(), degrees);
                body.fracture(joint, point.into(), turn, through)?
            }
        };
        let edit = &done.edits;
        println!(
            "{:7.1} ms  {} vertices  {:?} faces  {} moved",
            clock.elapsed().as_secs_f64() * 1e3,
            edit.iter().map(|e| e.vertices.len()).sum::<usize>(),
            edit.iter()
                .flat_map(|e| e.faces.iter().map(|f| f.2.len()))
                .collect::<Vec<_>>(),
            edit.iter().map(Edit::moved).sum::<usize>(),
        );
        bends.extend(done.bend.map(|b| (b.1, b.2)));
        if let Some(cast) = done.cast.take() {
            let whole = cast.weight.iter().map(|w| w.0).reduce(Weight::with);
            println!("  loose {:?}", whole.unwrap());
            loose += 1;
            let arm = done.edits.iter_mut().find_map(|e| e.arm.take());
            if let (Some(arm), Some(sleeve), Some(up)) = (arm, cast.sleeve, case.up) {
                lying.extend(Lying::new(loose, arm, sleeve, up.into()));
            }
        }
    }
    println!("  {} torn faces", torn(&body));
    let palette = posed(&bends);
    let save = |name: &str, sheet: &Sheet| {
        let path = case.folder.join(name);
        dump(&path, &body, sheet, &palette, &lying, &near, case.reach)
    };
    println!("  {} folded in skin", folded(&body, &body.skin, &palette));
    println!("  {} folded in flesh", folded(&body, &body.flesh, &palette));
    println!("  {} turned over in skin", flipped(&body.skin));
    for (i, sheet) in body.cloth.iter().enumerate() {
        if let Some(sheet) = sheet {
            println!("  {} turned over in garment {i}", flipped(sheet));
        }
    }
    save("skin.f32", &body.skin)?;
    save("flesh.f32", &body.flesh)?;
    for (i, sheet) in body.cloth.iter().enumerate() {
        if let Some(sheet) = sheet {
            save(&format!("cloth-{i}.f32"), sheet)?;
        }
    }
    Ok(())
}
