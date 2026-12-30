//! An optional fitted exterior for Village lighting and wardrobe reviews.
//! Append after planting so existing primitive and map addresses are stable.
use super::crowd::{First, Guest};
use super::{Capacity, Scene, Vertex, map_address, map_entries, map_words};
use crate::bulk;
use crate::crowd::{Book, Map};
use crate::motion::{Kind, Part};
use crate::nvidia::layers::Layer;
use crate::people::{
    Actor, Bare, Piece, Region, Shoulders, Stretch, Walk, Wear, cloth,
    lids::Lids,
    mouth::{self, Mouth},
    under::Round,
};
use anyhow::{Context, Result, ensure};
use glam::{Mat4, Quat, Vec3};
use serde::Deserialize;
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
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
const _: () = assert!((crate::site::VERTEX_BUDGET + VERTICES) * crate::site::PACKED < 1 << 31);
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

/// One of his maps.
struct Swatch {
    file: PathBuf,
    /// The number of the sheet from which he gets a smaller copy.
    small: Option<usize>,
    words: usize,
}

impl Swatch {
    fn name(&self) -> &str {
        let name = self.file.file_name().and_then(|name| name.to_str());
        name.unwrap_or_default()
    }

    /// Tells it from others of its length.
    fn glance(&self) -> Result<Vec<u8>> {
        match self.small {
            Some(sheet) => Ok(sheet.to_le_bytes().to_vec()),
            None => bulk::glance(&self.file),
        }
    }

    fn read(&self, book: Option<&Book>, maps: &mut Vec<u32>) -> Result<()> {
        match self.small {
            Some(sheet) => book.context("no file to read")?.read_small(sheet, maps),
            None => bulk::read(maps, self.words, &self.file, 0),
        }
    }
}

/// The words of these files behind so many others, with equal ones only once.
fn room<'a>(maps: impl Iterator<Item = &'a Swatch>, mut taken: usize) -> Result<usize> {
    let (mut seen, mut most) = (BTreeSet::new(), 0);
    for map in maps {
        if seen.insert((map.words, map.glance()?)) {
            taken = super::next_map(taken) + map.words;
        }
        most = most.max(map.words);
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
    /// The name of the map on it.
    fn map(&self) -> Option<&String> {
        (self.swatch.as_ref()).or(self.surface.then_some(&self.asset))
    }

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
    /// It comes from the file of the crowd when somebody is near.
    lent: bool,
}

pub(super) struct Outfit {
    origin: Vec3,
    rotation: Quat,
    motion: Option<Walk>,
    /// What is known of his shoulders, for whoever can undress.
    shoulders: Option<Shoulders>,
    items: Vec<Asset>,
    hidden: Vec<u32>,
    change: bool,
    pub light: bool,
    /// What lies below his skin was worked out for its corners as they are.
    tissue: bool,
    pub armed: bool,
    pub vertices: usize,
    maps: Vec<Swatch>,
    /// The number of his near form in the file of the crowd.
    form: Option<usize>,
    /// All that this form is made of.
    near: Vec<String>,
}

/// The files behind the near form of one of a crowd, in the order of their
/// names. Nobody else has any.
fn near_files(m: &Manifest) -> Vec<String> {
    if !m.light || !m.items.iter().any(|item| item.far) {
        return vec![];
    }
    let near = m.items.iter().filter(|item| item.worn && !item.far);
    let maps = m.items.iter().filter(|item| item.worn);
    let maps = maps.filter_map(|item| item.map().map(|key| format!("{key}.maps")));
    let files: BTreeSet<_> = near
        .map(|item| format!("{}.bin", item.asset))
        .chain(maps)
        .collect();
    files.into_iter().collect()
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
    pub(super) fn open(
        path: &Path,
        change: bool,
        capacity: &mut Capacity,
        book: Option<&Book>,
    ) -> Result<Self> {
        let text = fs::read(path).context("opening resident manifest")?;
        ensure!(text.len() <= 65536, "resident manifest too large");
        let m: Manifest = serde_json::from_slice(&text)?;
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
        let near = near_files(&m);
        let form = match book {
            Some(book) if !near.is_empty() => book.find(root, &text, &near)?,
            _ => None,
        };
        let small = |name: &str| {
            let own = (book.zip(form)).map(|(book, form)| (book, &book.form(form).maps));
            own.and_then(|(book, maps)| {
                maps.iter().find_map(|map| match map {
                    Map::Lent { name: own, sheet } if own == name => {
                        Some((*sheet, book.sheet(*sheet).small_words()))
                    }
                    _ => None,
                })
            })
        };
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
            let lent = form.is_some() && !item.far;
            if !lent {
                let f = fs::metadata(&asset);
                let f = f.with_context(|| format!("opening {}", asset.display()))?;
                let bytes = item.vertices * size_of::<Vertex>() + 12 * item.triangles;
                ensure!(f.len() == bytes as u64, "wrong size for {}", item.asset);
                vertices += item.vertices;
                triangles += item.triangles;
            }
            ensure!(
                !(item.surface && item.swatch.is_some()),
                "ambiguous garment map"
            );
            let surface = if let Some(key) = item.map() {
                ensure!(identifier(key), "invalid item map name");
                let index = if let Some(&index) = atlas.get(key) {
                    index
                } else {
                    let name = format!("{key}.maps");
                    let file = root.join(&name);
                    let small = small(&name);
                    let words = small.map_or_else(|| map_words(&file), |(_, n)| Ok(n))?;
                    let planes = if small.is_some() { 1 } else { 3 };
                    ensure!((words - 2).is_multiple_of(planes), "bad item surface size");
                    texels += (words - 2) / planes;
                    ensure!(texels <= TEXELS, "resident material budget exceeded");
                    atlas.insert(key.clone(), maps.len());
                    maps.push(Swatch {
                        file,
                        small: small.map(|(sheet, _)| sheet),
                        words,
                    });
                    maps.len() - 1
                };
                Some(index)
            } else {
                None
            };
            ensure!((1..=16).contains(&item.link), "invalid ring of mail");
            // A hat or a coif sits on his head and does not hang, so it can do
            // without.
            let sits = ["hat", "coif"].contains(&item.slot.as_str());
            let stiff = m.light || sits && !asset.with_extension("cloth").is_file();
            let cloth = item
                .fabric
                .filter(|_| !stiff)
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
                lent,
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
        let shoulders = match &m.motion {
            Some(walk) if change => Shoulders::read(path, walk)?,
            _ => None,
        };
        Ok(Self {
            shoulders,
            origin,
            rotation: Quat::from_rotation_z(m.yaw),
            motion: m.motion,
            hidden,
            items,
            change,
            light: m.light,
            tissue: path.with_file_name("anatomy.hga").is_file() && !m.light,
            armed: m.armed,
            vertices,
            maps,
            form,
            near,
        })
    }

    /// The `manner` sets him apart from others who are just as tall. He may be
    /// able to fight, and a blade to open him.
    pub(super) fn append(
        self,
        scene: &mut Scene,
        manner: u32,
        [fights, flesh]: [bool; 2],
    ) -> Result<Vec<usize>> {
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
        let book = scene.crowd.as_ref().map(|crowd| crowd.book.clone());
        for map in &self.maps {
            let read = |maps: &mut Vec<u32>| map.read(book.as_deref(), maps);
            addresses.push(place_with(&mut scene.maps, read)?);
        }
        let mut guest = match (self.form, &book) {
            (Some(form), Some(book)) => {
                let stays = |map: &Map| match map {
                    Map::Stays(name) => {
                        let own = self.maps.iter().position(|map| map.name() == name);
                        Ok(Some(addresses[own.context("a map got lost")?]))
                    }
                    Map::Lent { .. } => Ok(None),
                };
                let maps = book.form(form).maps.iter().map(stays);
                Some(Guest {
                    actor: scene.actors.len(),
                    form,
                    parts: vec![],
                    maps: maps.collect::<Result<_>>()?,
                    first: First::default(),
                })
            }
            _ => None,
        };
        // A girdle was fitted over one of these.
        let thick = |a: &Asset| matches!(&a.item.slot[..], "cote" | "aketon" | "mail");
        let below = self.items.iter().enumerate().filter(|(_, a)| thick(a));
        let below = below.map(|(bit, _)| 1 << bit).sum();
        // What comes over each layer of the upper body.
        let slots: Vec<_> = (self.items.iter().enumerate())
            .map(|(bit, a)| (1u32 << bit, a.item.slot.clone()))
            .collect();
        let shirts = slots.iter().filter(|(_, slot)| slot == "shirt");
        let shirts = shirts.map(|(bit, _)| bit).sum();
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
        let mut shoulders = self.shoulders;
        let mut own = vec![];
        for (bit, asset) in self.items.into_iter().enumerate() {
            let Asset {
                mut item,
                mesh,
                mut cloth,
                surface,
                lent,
            } = asset;
            if lent {
                let (Some(a), Some(guest), Some(book)) = (&mut actor, &mut guest, &book) else {
                    anyhow::bail!("a form without anybody");
                };
                a.wide.push(0.);
                let form = book.form(guest.form);
                for shape in form.parts.iter().filter(|s| s.item == bit as u32) {
                    guest.parts.push(scene.parts.len());
                    let mut part = Part::new(&shape.name, 0, 0, Kind::Skinned);
                    part.layer = Some(shape.layer);
                    part.lent = true;
                    part.wear = Wear {
                        item: 1 << bit,
                        under: 0,
                    };
                    part.placement = placement;
                    part.actor = guest.actor;
                    scene.parts.push(part);
                }
                continue;
            }
            let base = surface.map(|index| map_address(addresses[index]));
            let base = base.transpose()?;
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
                scene.vertices.truncate(start + item.vertices);
                scene.indices.truncate(first + 3 * item.triangles);
                // Some points can belong to both lips, most of all in a form with
                // fewer faces.
                let free = !self.tissue && shoulders.is_none();
                let whole = item.sections.first().filter(|s| s.layer == Layer::Skin);
                if free && let (Some(a), Some(skin)) = (&actor, whole) {
                    let (skin, rest) = scene.indices[first..].split_at_mut(3 * skin.triangles);
                    let next = skin.iter().max().map_or(0, |k| k + 1);
                    let own = &scene.vertices[start..];
                    let point = |k: u32| own[k as usize].position.truncate();
                    let both = mouth::part(a.walk.stature, skin, point);
                    for k in rest.iter_mut().filter(|k| **k >= next) {
                        *k += both.len() as u32;
                    }
                    let copies = Vec::from_iter(both.iter().map(|&k| own[k as usize]));
                    let at = start + next as usize;
                    scene.vertices.splice(at..at, copies);
                    item.vertices += both.len();
                    // Everything behind the skin lies so much further on.
                    let halves = |s: Stretch| {
                        let cut = next.saturating_sub(s.to).min(s.count);
                        let behind = Stretch {
                            from: s.from + cut,
                            to: s.to + cut + both.len() as u32,
                            count: s.count - cut,
                        };
                        [Stretch { count: cut, ..s }, behind]
                    };
                    strands = strands.into_iter().flat_map(halves).collect();
                    strands.retain(|s| s.count > 0);
                }
                strands.iter_mut().for_each(|s| s.to += start as u32);
                if let Some(a) = &mut actor {
                    a.strands = strands;
                }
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
                            if let Some(own) = shoulders.take() {
                                let bare = a.bare.take().context("shoulders without arms")?;
                                a.bare = Some(bare.with(own, &a.walk, |i| point(first + i))?);
                            }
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
                    // The light form from near by has kept the line between the lips
                    // and the rims of the lids, so its people can speak too.
                    if section.layer == Layer::Skin && light && a.walk.mouth.is_none() {
                        openings = Lids::read(&a.walk, point, ids);
                        let lining = |k: u32| scene.vertices[k as usize].uv.z == -1.;
                        if let Some((mouth, own)) = Mouth::read(&a.walk, ids, point, lining)
                            && let Some(walk) = std::sync::Arc::get_mut(&mut a.walk)
                        {
                            walk.mouth = Some(mouth);
                            lips = own;
                        }
                    }
                    if section.binding == Some(Region::Skin) {
                        a.bare = Bare::read(&a.walk, ids, point);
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
                            round: match &item.slot[..] {
                                "sword-belt" | "sword-buckle" => Some((Round::Belt, shirts)),
                                "braies" => Some((Round::Linen, shirts)),
                                _ => None,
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
            if light && let Some(walk) = std::sync::Arc::get_mut(&mut a.walk) {
                walk.light = true;
            }
            a.walk.make_room(a.room(a.dress));
            scene.actors.push(a);
        }
        if let (Some(guest), Some(crowd)) = (guest, &mut scene.crowd) {
            ensure!(
                guest.parts.len() == crowd.book.form(guest.form).parts.len(),
                "a form with other items"
            );
            crowd.guests.push(guest);
        }
        if !scene.wind.is_empty() {
            scene.wind.resize(scene.vertices.len(), 0);
        }
        Ok(addresses)
    }
}

/// One of a crowd in a scene of his own, for the file of near forms.
pub(crate) struct Alone {
    pub scene: Scene,
    /// The name of each of his maps, and where it lies.
    pub maps: Vec<(String, usize)>,
    /// What his near form is made of.
    pub files: Vec<String>,
}

/// Nobody if he has only one form, or hairs that something hides.
pub(crate) fn alone(manifest: &Path) -> Result<Option<Alone>> {
    let mut capacity = Capacity::default();
    let outfit = Outfit::open(manifest, false, &mut capacity, None)?;
    if outfit.near.is_empty() || !outfit.hidden.is_empty() {
        return Ok(None);
    }
    let names: Vec<_> = (outfit.maps.iter())
        .map(|map| map.name().to_owned())
        .collect();
    let files = outfit.near.clone();
    let mut scene = Scene::empty();
    let addresses = outfit.append(&mut scene, 0, [false; 2])?;
    super::hair::gather(&mut scene);
    Ok(Some(Alone {
        scene,
        maps: names.into_iter().zip(addresses).collect(),
        files,
    }))
}

/// Where he keeps his hairs if he cannot change, without a scene.
#[cfg(test)]
pub(crate) fn strands(manifest: &Path) -> Result<Vec<crate::people::Stretch>> {
    let m: Manifest = serde_json::from_slice(&fs::read(manifest)?)?;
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
        Swatch {
            file: path,
            small: None,
            words: record.len(),
        }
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
    for map in &all {
        place_with(&mut maps, |maps| map.read(None, maps)).unwrap();
    }
    assert!(maps.capacity() == had && maps.len() + 3 * 40 * 40 + 34 > had);
    assert_eq!(map_entries(&maps).unwrap().len(), 4);
    fs::remove_dir_all(folder).unwrap();
}
