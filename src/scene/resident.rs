//! An optional fitted exterior for Village lighting and wardrobe reviews.
//! Append after planting so existing primitive and map addresses are stable.
use super::{Capacity, Scene, Vertex, map_address, map_entries, map_words};
use crate::bulk;
use crate::motion::{Kind, Part};
use crate::nvidia::layers::Layer;
use crate::people::{
    Actor, Bare, Piece, Region, Stretch, Walk, Wear, cloth,
    lids::Lids,
    mouth::{self, Mouth},
};
use anyhow::{Context, Result, ensure};
use glam::{Mat4, Quat, Vec3};
use serde::Deserialize;
use std::{
    collections::{BTreeMap, BTreeSet},
    fs::{self, File},
    path::{Path, PathBuf},
};

// A dense strand groom is outside the terrain and planting allocation. The
// Village with one resident stays within a signed 2 GiB storage range. What
// people have for each corner lies in buffers of its own (accel/bodies.rs),
// and each of those fits the 4 GiB of one binding.
mod coverage;
pub(crate) mod layers;

/// People who only live there, beside the two who can fight.
pub(super) const NEIGHBOURS: usize = 6;
/// And people in their light form (tools/people/light.py), who fill a street.
pub(super) const CROWD: usize = 110;
/// The corners that all of them have together.
pub(super) const CROWDED: usize = 39_000_000;
const VERTICES: usize = 7_500_000;
/// With the hair under his clothes and helmet, and with what he owns besides.
const OWNED: usize = 10_000_000;
const TRIANGLES: usize = 20_000_000;
// One 8 MP exterior plus 4 MP for the linen, wool and leather swatches.
// Budget for V01's three planes, aligned headers and the filtered chains.
const TEXELS: usize = 1024 * 12288;
pub(super) const MATERIAL_WORDS: usize = TEXELS * 4 + 4096;
const LOCAL_MAP: f32 = -3.;
const _: () = assert!((crate::site::VERTEX_BUDGET + VERTICES) * size_of::<Vertex>() < 1 << 31);
const _: () = assert!((crate::site::TRIANGLE_BUDGET + TRIANGLES) * 12 < 1 << 31);
const PEOPLE: usize = super::FIGHTERS + NEIGHBOURS;
const _: () = assert!((PEOPLE * OWNED + CROWDED) * crate::accel::CORNER < 1 << 32);
const _: () = assert!(PEOPLE + CROWD + super::HERD <= crate::people::Crew::BITS as usize);

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Manifest {
    version: u32,
    origin: [f32; 3],
    yaw: f32,
    motion: Option<Walk>,
    /// One of a crowd, made by tools/people/light.py. All that he wears follows
    /// his joints, and he neither blinks nor chews.
    #[serde(default)]
    light: bool,
    /// He is one of them and can have a sword in his hand all the same.
    #[serde(default)]
    armed: bool,
    items: Vec<Item>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Item {
    slot: String,
    asset: String,
    vertices: usize,
    triangles: usize,
    /// Of several items in one slot he wears one at a time. The others are
    /// his as well, and he can put them on.
    #[serde(default = "worn")]
    worn: bool,
    /// It takes the place of the others when he is far away.
    #[serde(default)]
    far: bool,
    /// How far out his arms were when it was fitted, if that was farther than
    /// in the rest pose of his body. They go back there while he wears it.
    spread: Option<f32>,
    /// Whatever is worn in these slots lies under it out of sight.
    #[serde(default)]
    hides: Vec<String>,
    #[serde(default)]
    surface: bool,
    swatch: Option<String>,
    covers: Option<String>,
    sections: Vec<Section>,
    fabric: Option<cloth::Fabric>,
    /// So many corners in a row are one ring of the mail of a light form.
    #[serde(default = "one")]
    link: usize,
}

fn worn() -> bool {
    true
}

fn one() -> usize {
    1
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Section {
    layer: Layer,
    triangles: usize,
    binding: Option<Region>,
    /// The items that hide it.
    #[serde(skip)]
    under: u32,
}

/// Where the white of both eyes lies among the indices of a body. It comes
/// before the clear cornea, which turns with it and stands 2 mm farther out.
fn white(sections: &[Section]) -> std::ops::Range<usize> {
    let mut start = 0;
    for s in sections {
        let end = start + 3 * s.triangles;
        if s.binding == Some(Region::Gaze) {
            return start..end;
        }
        start = end;
    }
    start..start
}

/// Room for the maps of all these people. Most of them share the cloth and the
/// skin of others, and what is equal is kept once. If two only look alike to
/// `bulk::glance`, the room grows when they come.
pub(super) fn reserve(all: &[Outfit], capacity: &mut Capacity) -> Result<()> {
    let maps = all.iter().flat_map(|it| &it.maps);
    capacity.map_words = room(maps, capacity.map_words)?;
    Ok(())
}

/// The words of these files behind so many others, with equal ones only once.
fn room<'a>(maps: impl Iterator<Item = &'a (PathBuf, usize)>, mut taken: usize) -> Result<usize> {
    let (mut seen, mut most) = (BTreeSet::new(), 0);
    for (file, words) in maps {
        if seen.insert((words, bulk::glance(file)?)) {
            taken = super::next_map(taken) + words;
        }
        most = most.max(*words);
    }
    // Each is read behind the others before it is known to be there already.
    Ok(super::next_map(taken) + most)
}

/// Put one swatch after the maps in use and return where it starts.
pub(super) fn place(maps: &mut Vec<u32>, record: &[u32]) -> Result<usize> {
    place_with(maps, |maps| {
        maps.extend_from_slice(record);
        Ok(())
    })
}

/// The same for whoever writes it there himself. Two wearers can share a bolt
/// of linen or a hide, so an equal one is kept once.
pub(super) fn place_with(
    maps: &mut Vec<u32>,
    write: impl FnOnce(&mut Vec<u32>) -> Result<()>,
) -> Result<usize> {
    if *maps == [0] {
        maps.clear();
    }
    let used = maps.len();
    let at = super::next_map(used);
    maps.resize(at, 0);
    write(maps)?;
    let words = maps.len() - at;
    ensure!(
        map_entries(&maps[at..])?.len() == 1,
        "expected one item surface"
    );
    if used > 0 {
        let (earlier, record) = maps.split_at(at);
        let twin = map_entries(&earlier[..used])?
            .into_iter()
            .find(|&e| earlier.get(e..e + words) == Some(record));
        if let Some(twin) = twin {
            maps.truncate(used);
            return Ok(twin);
        }
    }
    Ok(at)
}

impl Item {
    fn validate_sections(&self) -> Result<()> {
        let mut left = self.triangles;
        for s in &self.sections {
            if let Some(binding) = s.binding {
                ensure!(
                    (binding == Region::Gaze) == (s.layer == Layer::Eyes),
                    "invalid eye binding"
                );
            }
            ensure!(
                matches!(
                    s.layer,
                    Layer::Skin
                        | Layer::Eyes
                        | Layer::Hair
                        | Layer::Cloth
                        | Layer::Metal
                        | Layer::Other
                ) && (1..=left).contains(&s.triangles),
                "invalid resident material section"
            );
            left -= s.triangles;
        }
        ensure!(left == 0, "incomplete resident material sections");
        Ok(())
    }

    /// How much farther out his arms were than for the rest of his clothes.
    fn opened(&self, walk: &Walk) -> f32 {
        self.spread.map_or(0., |spread| spread - walk.spread())
    }
}

/// The items that lie over each of them and hide all of it.
fn covers(items: &[&Item]) -> Vec<u32> {
    let over = |own: &Item| {
        let all = items.iter().enumerate();
        all.filter(|(_, item)| item.hides.contains(&own.slot))
            .map(|(bit, _)| 1 << bit)
            .sum()
    };
    items.iter().map(|item| over(item)).collect()
}

struct Asset {
    item: Item,
    mesh: PathBuf,
    cloth: Option<cloth::Pattern>,
    surface: Option<usize>,
}

pub(super) struct Outfit {
    origin: Vec3,
    rotation: Quat,
    motion: Option<Walk>,
    items: Vec<Asset>,
    hidden: Vec<u32>,
    change: bool,
    pub light: bool,
    pub armed: bool,
    pub vertices: usize,
    maps: Vec<(PathBuf, usize)>,
}

pub(super) fn identifier(value: &str) -> bool {
    (1..=64).contains(&value.len())
        && value
            .bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
}

/// He owns each item once and wears no more than one in each slot.
fn check_names(items: &[Item]) -> Result<()> {
    let (mut names, mut worn) = (BTreeSet::new(), BTreeSet::new());
    for item in items {
        ensure!(
            identifier(&item.slot)
                && identifier(&item.asset)
                && names.insert(&item.asset)
                && (item.slot != "body" || item.worn)
                && !item
                    .hides
                    .iter()
                    .any(|slot| slot == "body" || *slot == item.slot)
                && item
                    .spread
                    .is_none_or(|spread| (0.0..=0.21).contains(&spread))
                && (!item.worn || worn.insert((item.far, item.slot.as_str()))),
            "invalid or duplicate resident item"
        );
    }
    ensure!(worn.contains(&(false, "body")), "missing protected body");
    Ok(())
}

impl Outfit {
    /// Whoever can `change` brings everything that he owns and all of his
    /// hair. Nobody else brings more than what shows.
    pub(super) fn open(path: &Path, change: bool, capacity: &mut Capacity) -> Result<Self> {
        let file = File::open(path).context("opening resident manifest")?;
        ensure!(
            file.metadata()?.len() <= 65536,
            "resident manifest too large"
        );
        let m: Manifest = serde_json::from_reader(file)?;
        let root = path.parent().context("resident directory")?;
        let origin = Vec3::from(m.origin);
        ensure!(
            m.version == 1
                && origin.is_finite()
                && m.yaw.is_finite()
                && (1..=32).contains(&m.items.len()),
            "invalid resident manifest"
        );
        check_names(&m.items)?;
        if let Some(walk) = &m.motion {
            walk.validate()?;
        }
        ensure!(
            m.light || !m.items.iter().any(|item| item.far),
            "only one of a crowd has another form"
        );
        let change = change && m.motion.is_some() && !m.light;
        let mut items = Vec::with_capacity(m.items.len());
        let mut maps = Vec::new();
        let mut atlas = BTreeMap::new();
        let mut fabric_budget = cloth::Budget::default();
        let (mut vertices, mut triangles, mut texels) = (0, 0, 0);
        for item in m.items.into_iter().filter(|item| item.worn || change) {
            ensure!(
                (3..=OWNED - vertices).contains(&item.vertices)
                    && (1..=TRIANGLES - triangles).contains(&item.triangles),
                "resident geometry exceeds budget"
            );
            item.validate_sections()?;
            let asset = root.join(format!("{}.bin", item.asset));
            let f = fs::metadata(&asset);
            let f = f.with_context(|| format!("opening {}", asset.display()))?;
            let bytes = item.vertices * size_of::<Vertex>() + 12 * item.triangles;
            ensure!(f.len() == bytes as u64, "wrong size for {}", item.asset);
            vertices += item.vertices;
            triangles += item.triangles;
            ensure!(
                !(item.surface && item.swatch.is_some()),
                "ambiguous garment map"
            );
            let surface =
                if let Some(key) = item.swatch.as_ref().or(item.surface.then_some(&item.asset)) {
                    ensure!(identifier(key), "invalid item map name");
                    let index = if let Some(&index) = atlas.get(key) {
                        index
                    } else {
                        let map = root.join(format!("{key}.maps"));
                        let words = map_words(&map)?;
                        ensure!((words - 2).is_multiple_of(3), "bad item surface size");
                        texels += (words - 2) / 3;
                        ensure!(texels <= TEXELS, "resident material budget exceeded");
                        atlas.insert(key.clone(), maps.len());
                        maps.push((map, words));
                        maps.len() - 1
                    };
                    Some(index)
                } else {
                    None
                };
            ensure!((1..=16).contains(&item.link), "invalid ring of mail");
            let cloth = item
                .fabric
                .filter(|_| !m.light)
                .map(|fabric| {
                    ensure!(
                        m.motion.is_some()
                            && item.slot != "body"
                            && item.sections.len() == 1
                            && item.sections[0].layer == Layer::Cloth,
                        "cloth requires one animated garment"
                    );
                    cloth::Pattern::load(
                        &asset.with_extension("cloth"),
                        fabric,
                        item.vertices,
                        &mut fabric_budget,
                    )
                })
                .transpose()?;
            items.push(Asset {
                cloth,
                item,
                mesh: asset,
                surface,
            });
        }
        let over = covers(&items.iter().map(|a| &a.item).collect::<Vec<_>>());
        for (asset, over) in items.iter_mut().zip(over) {
            (asset.item.sections.iter_mut()).for_each(|section| section.under = over);
        }
        let hidden = coverage::read(root, items.iter().map(|a| &a.item))?;
        let covered = hidden.iter().filter(|&&over| over != 0).count();
        ensure!(
            change || vertices - covered <= VERTICES,
            "resident geometry exceeds budget"
        );
        capacity.vertices += vertices;
        capacity.indices += 3 * triangles;
        Ok(Self {
            origin,
            rotation: Quat::from_rotation_z(m.yaw),
            motion: m.motion,
            hidden,
            items,
            change,
            light: m.light,
            armed: m.armed,
            vertices,
            maps,
        })
    }

    /// The `manner` sets him apart from others who are just as tall. He may be
    /// able to fight, and a blade to open him.
    pub(super) fn append(
        self,
        scene: &mut Scene,
        manner: u32,
        [fights, flesh]: [bool; 2],
    ) -> Result<()> {
        let placement = Mat4::from_rotation_translation(self.rotation, self.origin);
        let items = self.items.iter().enumerate();
        let two = self.items.iter().any(|a| a.item.far);
        let which = |so: &dyn Fn(&Item) -> bool| -> u32 {
            let own = items.clone().filter(|(_, a)| so(&a.item));
            own.map(|(bit, _)| 1 << bit).sum()
        };
        let mut actor = self.motion.map(|mut walk| {
            walk.manner = manner;
            Actor {
                walk: std::sync::Arc::new(walk),
                beast: None,
                pieces: vec![],
                rotation: self.rotation,
                fights,
                flesh,
                items: items.clone().map(|(_, a)| a.item.asset.clone()).collect(),
                dress: which(&|item| item.worn && item.far == two),
                near: if two { which(&|item| !item.far) } else { 0 },
                wide: vec![],
                strands: vec![],
                bare: None,
            }
        });
        let mut addresses = Vec::with_capacity(self.maps.len());
        for (file, words) in self.maps {
            let read = |maps: &mut Vec<u32>| bulk::read(maps, words, &file, 0);
            addresses.push(map_address(place_with(&mut scene.maps, read)?)?);
        }
        // A girdle was fitted over one of these.
        let thick = |a: &Asset| matches!(&a.item.slot[..], "cote" | "aketon" | "mail");
        let below = self.items.iter().enumerate().filter(|(_, a)| thick(a));
        let below = below.map(|(bit, _)| 1 << bit).sum();
        // What comes over each layer of the upper body.
        let slots: Vec<_> = (self.items.iter().enumerate())
            .map(|(bit, a)| (1u32 << bit, a.item.slot.clone()))
            .collect();
        // A coat of rank was fitted without the shirt that nobody sees.
        let lined = |s: &str| matches!(s, "shirt" | "aketon");
        let shirted = slots.iter().any(|(_, slot)| lined(slot));
        let beneath = |slot: &str, layer: Layer| -> u32 {
            let upper: &[&str] = match slot {
                "body" if layer == Layer::Skin && !shirted => &["cote"],
                "body" if layer == Layer::Skin => &["shirt", "aketon"],
                "shirt" => &["cote"],
                "aketon" => &["mail"],
                // They lie closer to his hips than the skin of a stooping man
                // keeps a coat away.
                "braies" | "hose-left" | "hose-right" => &["shirt", "aketon", "cote"],
                _ => &[],
            };
            let all = slots.iter().filter(|(_, slot)| upper.contains(&&slot[..]));
            all.map(|(bit, _)| bit).sum()
        };
        let light = self.light;
        let mut own = vec![];
        for (bit, asset) in self.items.into_iter().enumerate() {
            let Asset {
                mut item,
                mesh,
                mut cloth,
                surface,
            } = asset;
            let base = surface.map(|index| addresses[index]);
            if let Some(a) = &mut actor {
                let opened = item.opened(&a.walk);
                let sleeved = cloth.as_ref().is_some_and(cloth::Pattern::sleeved);
                a.wide.push(if sleeved { opened } else { 0. });
                if let Some(cloth) = &mut cloth {
                    cloth.opened = opened;
                }
            }
            let start = scene.vertices.len();
            let first = scene.indices.len();
            let faces = size_of::<Vertex>() * item.vertices;
            bulk::read(&mut scene.vertices, item.vertices, &mesh, 0)?;
            bulk::read(&mut scene.indices, 3 * item.triangles, &mesh, faces)?;
            let vertices = &mut scene.vertices[start..];
            let indices = &mut scene.indices[first..];
            let stays = actor.is_none();
            let settle = |v: &mut Vertex| {
                ensure!(
                    v.position.is_finite()
                        && v.normal.is_finite()
                        && v.color.is_finite()
                        && v.uv.is_finite()
                        && v.color.w == 0.
                        && matches!(v.uv.z, -1. | -2. | LOCAL_MAP),
                    "invalid local resident vertex"
                );
                if v.uv.z == LOCAL_MAP {
                    v.uv.z = base.context("item surface is missing")?;
                }
                let local = v.position.truncate();
                ensure!(
                    local.length_squared() < 16.,
                    "invalid local resident position"
                );
                if stays {
                    v.position = (self.origin + self.rotation * local).extend(v.position.w);
                    v.normal = (self.rotation * v.normal.truncate()).extend(v.normal.w);
                }
                Ok(())
            };
            bulk::each(vertices, |_, piece| piece.iter_mut().try_for_each(settle))?;
            if item.slot == "body" {
                let mut strands = if self.hidden.is_empty() {
                    let count = item.vertices as u32;
                    vec![Stretch {
                        from: 0,
                        to: 0,
                        count,
                    }]
                } else {
                    coverage::sort(&mut item, &self.hidden, self.change, vertices, indices)?
                };
                strands.iter_mut().for_each(|s| s.to += start as u32);
                if let Some(a) = &mut actor {
                    a.strands = strands;
                }
                scene.vertices.truncate(start + item.vertices);
                scene.indices.truncate(first + 3 * item.triangles);
            }
            bulk::each(&mut scene.indices[first..], |_, piece| {
                for i in piece {
                    ensure!((*i as usize) < item.vertices, "resident index outside item");
                    *i += start as u32;
                }
                Ok(())
            })?;
            let mut at = first / 3;
            let mut end = start as u32;
            if let (Some(a), "body") = (&mut actor, &item.slot[..]) {
                let own = white(&item.sections);
                let balls = &scene.indices[first + own.start..first + own.end];
                let point = |&k: &u32| scene.vertices[k as usize].position.truncate();
                let walk = std::sync::Arc::get_mut(&mut a.walk).context("a shared walk")?;
                walk.find_eyes(balls.iter().map(point));
            }
            let mut openings = None;
            for (index, section) in item.sections.into_iter().enumerate() {
                let name = format!(
                    "Resident | {} | {} | {index} {}",
                    item.slot,
                    item.asset,
                    section.layer.name()
                );
                let mut part = Part::new(&name, at, section.triangles, Kind::Static);
                part.layer = Some(match item.fabric {
                    Some(cloth::Fabric::Linen) => Layer::Linen,
                    Some(cloth::Fabric::Wool) => Layer::Wool,
                    Some(cloth::Fabric::Leather) => Layer::Leather,
                    Some(cloth::Fabric::Mail) => Layer::Metal,
                    None => section.layer,
                });
                if let Some(a) = &mut actor {
                    part.wear = Wear {
                        item: 1 << bit,
                        under: section.under,
                    };
                    // The exporter orders independent material islands. A shared
                    // vertex must never be driven by two different joints.
                    let ids = &scene.indices[at * 3..(at + section.triangles) * 3];
                    let first = *ids.iter().min().unwrap();
                    ensure!(first >= end, "overlapping animated resident sections");
                    end = ids.iter().max().unwrap() + 1;
                    let range = first..end;
                    let point = |k: u32| scene.vertices[k as usize].position.truncate();
                    let mut lips = vec![];
                    if section.layer == Layer::Skin && openings.is_none() && !light {
                        openings = Lids::read(&a.walk, point, ids);
                        // The first one is the player, who can undress.
                        if self.change && scene.actors.is_empty() {
                            a.bare = Bare::read(&a.walk, ids, point);
                        }
                        // People eat where they live by the clock.
                        if self.change {
                            let lining = |k: u32| scene.vertices[k as usize].uv.z == -1.;
                            let found = Mouth::read(&a.walk, ids, point, lining);
                            if let Some((mouth, own)) = found {
                                let walk = std::sync::Arc::get_mut(&mut a.walk);
                                walk.context("a shared walk")?.mouth = Some(mouth);
                                lips = own;
                            }
                        }
                    }
                    let mut lids = match (&openings, section.layer) {
                        (Some(l), Layer::Skin) => l.surface(range.clone(), point),
                        (Some(l), Layer::Eyes) if section.binding.is_none() => {
                            l.surface(range.clone(), point)
                        }
                        (Some(l), Layer::Hair) => l.strands(range.clone(), ids, point),
                        _ => vec![],
                    };
                    let rigid = section.binding == Some(Region::Head)
                        || lids.is_empty()
                            && ((section.layer == Layer::Eyes && section.binding.is_none())
                                || (section.layer == Layer::Hair
                                    && range.clone().all(|k| point(k).z > 1.511 + a.walk.stature)));
                    if section.layer == Layer::Hair && !rigid {
                        lids.extend(mouth::strands(&a.walk, range.clone(), ids, point));
                    }
                    lids.extend(lips);
                    lids.sort_by_key(|(k, _)| *k);
                    part.kind = if rigid {
                        Kind::Head
                    } else {
                        ensure!(
                            cloth.is_none()
                                || (first == start as u32 && range.len() == item.vertices),
                            "garment mapping outside section"
                        );
                        let mut sewn = vec![];
                        if section.binding == Some(Region::Sewn) {
                            let own = &mut scene.vertices[range.start as usize..range.end as usize];
                            sewn.extend(own.iter_mut().map(|v| std::mem::take(&mut v.uv.w)));
                            ensure!(
                                sewn.iter().all(|share| (0. ..=1.).contains(share)),
                                "invalid share of a sleeve"
                            );
                        }
                        a.pieces.push(Piece {
                            sewn,
                            link: item.link,
                            cloth: cloth.take(),
                            wear: part.wear,
                            over: match &item.slot[..] {
                                "girdle" | "buckle" => below,
                                _ => 0,
                            },
                            beneath: if light {
                                0
                            } else {
                                beneath(&item.slot, section.layer)
                            },
                            deep: Default::default(),
                            range,
                            region: section.binding.unwrap_or(if section.layer == Layer::Cloth {
                                Region::Lower
                            } else {
                                Region::Body
                            }),
                            lids,
                        });
                        own.push(scene.parts.len());
                        Kind::Skinned
                    };
                    part.placement = placement;
                    part.actor = scene.actors.len();
                }
                scene.parts.push(part);
                at += section.triangles;
            }
        }
        if let Some(mut a) = actor {
            ensure!(!a.pieces.is_empty(), "missing animated skin");
            layers::split(scene, &mut a, &own);
            a.walk.make_room(a.room(a.dress));
            scene.actors.push(a);
        }
        if !scene.wind.is_empty() {
            scene.wind.resize(scene.vertices.len(), 0);
        }
        Ok(())
    }
}

/// Where he keeps his hairs if he cannot change, without a scene.
#[cfg(test)]
pub(crate) fn strands(manifest: &Path) -> Result<Vec<crate::people::Stretch>> {
    let m: Manifest = serde_json::from_reader(File::open(manifest)?)?;
    let folder = manifest.parent().context("resident directory")?;
    let worn = m.items.iter().filter(|item| item.worn);
    Ok(coverage::left(&coverage::read(folder, worn)?))
}

#[test]
fn only_simple_item_names_resolve_under_the_manifest() {
    assert!(identifier("worker-01"));
    for name in ["", "../wood", "a/b", "a\\b", "a:b", "con.", "A"] {
        assert!(!identifier(name));
    }
}

#[cfg(test)]
fn item(&(slot, asset, more): &(&str, &str, &str)) -> Item {
    let text = format!(
        r#"{{"slot":"{slot}","asset":"{asset}","vertices":3,"triangles":1,{more}
        "sections":[{{"layer":"cloth","triangles":1}}]}}"#
    );
    serde_json::from_str(&text).unwrap()
}

#[test]
fn he_can_own_several_items_for_a_slot_and_wears_one() {
    let check = |items: &[(&str, &str, &str)]| {
        check_names(&items.iter().map(item).collect::<Vec<_>>()).is_ok()
    };
    let (on, off) = (r#""worn":true,"#, r#""worn":false,"#);
    let body = ("body", "william", "");
    // Whoever says nothing wears it, as in older files.
    assert!(check(&[body, ("shirt", "linen", ""), ("cote", "blue", on)]));
    assert!(check(&[
        body,
        ("cote", "blue", off),
        ("cote", "grey", ""),
        ("cote", "red", off)
    ]));
    assert!(check(&[body, ("cote", "blue", off), ("cote", "grey", off)]));
    assert!(!check(&[body, ("cote", "blue", ""), ("cote", "grey", "")]));
    assert!(!check(&[body, ("cote", "blue", ""), ("cote", "blue", off)]));
    assert!(!check(&[body, ("body", "nicholas", off)]));
    assert!(!check(&[("body", "william", off)]));
    assert!(!check(&[("shirt", "linen", "")]));
    // Nobody holds his arms farther out than this for his clothes.
    let aketon = |more| check(&[body, ("aketon", "padded", more)]);
    assert!(aketon(r#""spread":0.2,"#));
    assert!(!aketon(r#""spread":0.3,"#));
    // Nothing hides a whole body, and nothing itself.
    assert!(aketon(r#""hides":["shirt","cote"],"#));
    assert!(!aketon(r#""hides":["shirt","body"],"#));
    assert!(!aketon(r#""hides":["aketon"],"#));
}

#[test]
fn a_coat_hides_all_that_he_wears_under_it() {
    let hides = r#""worn":false,"hides":["shirt","cote"],"#;
    let items = [
        ("body", "man", ""),
        ("shirt", "linen", ""),
        ("cote", "blue", ""),
        ("cote", "grey", r#""worn":false,"#),
        ("aketon", "padded", hides),
        ("helmet", "round", ""),
    ]
    .map(|text| item(&text));
    let over = covers(&items.each_ref());
    assert_eq!(over, [0, 16, 16, 16, 0, 0]);
    let shirt = Wear {
        item: 2,
        under: over[1],
    };
    assert!(shirt.shows(0b00_0111) && !shirt.shows(0b01_0111));
}

#[test]
fn only_the_white_of_the_eyes_says_how_deep_they_lie() {
    let sections = |text: &str| serde_json::from_str::<Vec<Section>>(text).unwrap();
    let head = sections(
        r#"[{"layer":"skin","triangles":5},{"layer":"eyes","triangles":2},
        {"layer":"eyes","triangles":3,"binding":"gaze"},
        {"layer":"eyes","triangles":4,"binding":"gaze"}]"#,
    );
    assert_eq!(white(&head), 21..30);
    assert!(white(&sections(r#"[{"layer":"skin","triangles":5}]"#)).is_empty());
}

#[test]
fn equal_swatches_are_kept_once() {
    let mut maps = vec![0];
    let mut add = |record: [u32; 5]| place(&mut maps, &record).unwrap();
    assert_eq!(add([1, 1, 7, 8, 9]), 0);
    assert_eq!(add([1, 1, 7, 8, 1]), 16);
    assert_eq!(add([1, 1, 7, 8, 9]), 0);
    assert_eq!(add([1, 1, 2, 2, 2]), 32);
    assert_eq!(maps.len(), 37);
}

#[test]
fn there_is_just_enough_room_for_what_they_share() {
    let folder = std::env::temp_dir().join(format!("englandrpg-shared-{}", std::process::id()));
    fs::create_dir_all(&folder).unwrap();
    let file = |name: &str, side: u32, seed: u32| {
        let texels = (0..3 * side * side).map(|i| i.wrapping_mul(seed));
        let record: Vec<u32> = [side, side].into_iter().chain(texels).collect();
        let path = folder.join(name);
        fs::write(&path, bytemuck::cast_slice(&record)).unwrap();
        (path, record.len())
    };
    // The largest one comes twice, and once more at the end.
    let all = [
        file("a", 30, 7),
        file("b", 40, 7),
        file("c", 40, 7),
        file("d", 40, 9),
        file("e", 40, 7),
    ];
    let mut maps = vec![1_u32; 2 + 3 * 7 * 14];
    (maps[0], maps[1]) = (7, 14);
    let words = room(all.iter(), maps.len()).unwrap();
    maps.reserve_exact(words - maps.len());
    let had = maps.capacity();
    for (path, words) in &all {
        place_with(&mut maps, |maps| bulk::read(maps, *words, path, 0)).unwrap();
    }
    assert!(maps.capacity() == had && maps.len() + 3 * 40 * 40 + 34 > had);
    assert_eq!(map_entries(&maps).unwrap().len(), 4);
    fs::remove_dir_all(folder).unwrap();
}
