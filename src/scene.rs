use crate::{
    bulk,
    crowd::GRAIN,
    motion::{Kind, Part, Thermal, Track},
};
use anyhow::{Context, Result, ensure};
use bytemuck::{Pod, Zeroable};
use glam::{Vec3, Vec4};
use serde::Deserialize;
use std::{collections::BTreeSet, fs, path::Path, sync::LazyLock};

mod annex;
mod arms;
mod beast;
pub(crate) mod crowd;
pub(crate) mod drops;
pub(crate) use beast::HERD;
pub(crate) mod fold;
pub(crate) mod ground_mips;
pub(crate) mod hair;
mod landscape;
pub(crate) mod layer_index;
pub(crate) mod mesh_merge;
pub(crate) mod objects;
pub(crate) mod resident;
mod section;
pub(crate) mod slim;
pub(crate) mod spare;
mod surface_mips;
pub(crate) mod surface_table;

/// The player and the man he can fight.
pub(crate) const FIGHTERS: usize = 2;
/// So many people can show their blood at the same time. Whoever has none on
/// him needs no room, and if a whole town bleeds the nearest have them.
pub(crate) const ROOMS: usize = 32;
/// Who has which room.
pub(crate) type Rooms = [Option<usize>; ROOMS];
/// The two who fight have the first ones from the start.
pub(crate) const AT_FIRST: Rooms = {
    let mut rooms = [None; ROOMS];
    (rooms[0], rooms[1]) = (Some(0), Some(1));
    rooms
};
/// A picture remembers what a surface mirrored by the number of that part.
/// mirrorKey() in shaders/frame.glsl can tell so many of them apart and no more.
/// York with its crowd, whoever comes along the road and all small things has
/// about 7010.
const PARTS: usize = 7167;
/// Words of all the maps that belong to a place.
pub(crate) const MAP_WORDS: usize = 128 * 1024 * 1024;
/// The leaves of the south house, the third croft and the north house. They
/// move in the living village only.
pub const LEAVES: [&str; 3] = [
    "South House | Hung leaves",
    "H01 House | Hung leaves",
    "North House | Hung leaves",
];

#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct Vertex {
    pub position: Vec4, // w = roughness
    pub normal: Vec4,   // w = specular mixture weight, or packed bed depth on mapped water
    pub color: Vec4,    // w = light membership
    pub uv: Vec4,       // z = map offset, -1 plain, -2 dielectric. w in [-2,-1] blends opaque maps.
}

#[derive(Deserialize)]
struct Header {
    version: u32,
    eye: [f32; 3],
    aim: [f32; 3],
    fov: f32,
    light: [[f32; 3]; 4],
    fill: Option<[[f32; 3]; 4]>,
    #[serde(default)]
    fires: Vec<[f32; 4]>,
    vertices: usize,
    triangles: usize,
    parts: Vec<section::Section>,
    track: Option<Track>,
    portal: Option<Portal>,
    site: Option<crate::site::Site>,
    #[serde(default)]
    maps: bool,
    landscape: Option<landscape::Region>,
}

/// Optional proposal for light samples. Describes a rectangular opening
/// parallel to the source, in metres. Does not affect geometry or transport.
#[derive(Deserialize, Clone, Copy, Debug)]
#[serde(deny_unknown_fields)]
pub struct Portal {
    pub center: [f32; 3],
    pub half_size: [f32; 2],
    pub thickness: f32,
}

pub struct Scene {
    pub actors: Vec<crate::people::Actor>,
    pub camera: Camera,
    pub aim: Vec3,
    pub track: Track,
    pub parts: Vec<Part>,
    pub wind: Vec<u32>,
    pub light: [Vec4; 4],
    pub fill: Option<[Vec4; 4]>,
    pub fires: Vec<[f32; 4]>,
    pub portal: Option<Portal>,
    pub site: Option<crate::site::Site>,
    pub vertices: Vec<Vertex>,
    pub indices: Vec<u32>,
    pub maps: Vec<u32>,
    pub landscape: Option<landscape::Landscape>,
    pub layers: layer_index::Index,
    /// Small things that somebody can put anywhere, and drops of water.
    pub objects: Vec<objects::Object>,
    /// The parts for what a blade lays bare, for each whom it can open, and
    /// the corners that all of them share (spare.rs).
    pub rooms: Vec<crate::people::Spare>,
    pub store: std::ops::Range<u32>,
    /// Where the hair begins, which lies behind all other surfaces.
    pub hair: Option<hair::Tail>,
    /// Those whose near form lies in a file of its own.
    pub crowd: Option<crowd::Crowd>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Camera {
    pub eye: Vec3,
    pub forward: Vec3,
    pub fov: f32,
}

impl Camera {
    pub fn new(eye: Vec3, aim: Vec3, fov: f32) -> Result<Self> {
        let forward = (aim - eye).normalize_or_zero();
        ensure!(
            eye.is_finite() && (1.0..160.).contains(&fov) && forward.cross(Vec3::Z).length() > 1e-4,
            "invalid camera"
        );
        Ok(Self { eye, forward, fov })
    }
    /// How far away this is, as it looks in a picture that is 60 degrees wide.
    pub fn away(&self, at: Vec3) -> f32 {
        let film = (0.5 * self.fov.to_radians()).tan() / 30f32.to_radians().tan();
        at.distance(self.eye) * film
    }

    /// Where it looks, in degrees from north to the right.
    pub fn heading(&self) -> f32 {
        let way = self.forward;
        way.x.atan2(way.y).to_degrees().rem_euclid(360.)
    }

    pub fn vectors(&self, w: u32, h: u32) -> [Vec4; 4] {
        let d = (0.5 * self.fov.to_radians()).tan();
        let right = self.forward.cross(Vec3::Z).normalize();
        let up = right.cross(self.forward);
        [
            self.eye.extend(1.),
            self.forward.extend(0.),
            (right * d).extend(0.),
            (up * d * h as f32 / w as f32).extend(0.),
        ]
    }
}

// Both mip generators average albedo in linear light and encode only the final texels.
static SRGB_TO_LINEAR: LazyLock<[f64; 256]> = LazyLock::new(|| {
    std::array::from_fn(|code| {
        let x = code as f64 / 255.;
        if x <= 0.04045 {
            x / 12.92
        } else {
            ((x + 0.055) / 1.055).powf(2.4)
        }
    })
});

fn linear_to_srgb(x: f64) -> u8 {
    let code = if x <= 0.0031308 {
        12.92 * x
    } else {
        1.055 * x.powf(1. / 2.4) - 0.055
    };
    (255. * code).round() as u8
}

/// A combined room can cross the consecutive-integer range of f32.
/// Every header address must still survive a round trip to the shader.
pub fn map_address(i: usize) -> Result<f32> {
    ensure!(i as f32 as usize == i, "inexact material address {i}");
    Ok(i as f32)
}

/// Where the next record can begin after so many words. Sixteen apart are
/// exact in a float up to 2^28 of them. Beyond that the steps grow with it.
fn next_map(words: usize) -> usize {
    let digits = usize::BITS - words.leading_zeros();
    words.next_multiple_of(1 << digits.saturating_sub(f32::MANTISSA_DIGITS).max(4))
}

/// A record of so many words is large. It begins with a page of the card, so
/// two places that have the same one can share it (accel/common.rs).
pub(crate) const LARGE: usize = 1 << 18;

/// Where a record of `long` words begins after so many others.
fn next_record(words: usize, long: usize) -> usize {
    if long < LARGE {
        next_map(words)
    } else {
        words.next_multiple_of(GRAIN as usize)
    }
}

/// V01 stores three adjacent RGBA8 planes after two size words. The same
/// format can accompany a Blender export. Offsets are exact integer word
/// addresses, not material numbers or byte indices.
fn map_entries(data: &[u32]) -> Result<BTreeSet<usize>> {
    let mut entries = BTreeSet::new();
    if data == [0] {
        return Ok(entries);
    }
    let mut i: usize = 0;
    while i < data.len() {
        // Older exports pack records tightly. A larger site can align the
        // next header to keep its address exact in a float, and a large record
        // begins with a page.
        let gap = data[i..].iter().take_while(|&&v| v == 0).count();
        if gap > 0 {
            let end = i + gap;
            ensure!(
                end + 2 <= data.len() && [next_map(i), next_record(i, LARGE)].contains(&end),
                "invalid material padding"
            );
            i = end;
        }
        ensure!(i + 2 <= data.len(), "map header");
        map_address(i)?;
        let (w, h, planes) = fold::shape(&data[i..]);
        ensure!(
            (1..=8192).contains(&w) && (1..=8192).contains(&h),
            "map dimensions"
        );
        entries.insert(i);
        ensure!(entries.len() <= 4096, "excessive material count");
        i += 2 + planes * w * h;
        ensure!(i <= data.len(), "truncated material record");
    }
    ensure!(!entries.is_empty(), "empty material package");
    Ok(entries)
}

/// The number of words in a file of maps.
fn map_words(path: &Path) -> Result<usize> {
    let len = fs::metadata(path).context("material maps sidecar")?.len();
    ensure!(
        (20..=512 * 1024 * 1024).contains(&len) && len.is_multiple_of(4),
        "invalid material package size"
    );
    Ok(len as usize / 4)
}

#[derive(Clone, Copy, Default)]
struct Capacity {
    vertices: usize,
    indices: usize,
    map_words: usize,
}

impl Capacity {
    fn include(&mut self, tree: crate::tree::Layout) -> Result<()> {
        // Individual manifest fields have already passed strict size bounds.
        self.vertices += tree.vertices;
        self.indices += tree.indices;
        ensure!(
            self.vertices <= crate::site::VERTEX_BUDGET
                && self.indices <= 3 * crate::site::TRIANGLE_BUDGET,
            "site exceeds native geometry budget: {} vertices, {} triangles",
            self.vertices,
            self.indices / 3
        );
        for words in tree.records {
            self.map_words = next_map(self.map_words) + words;
        }
        ensure!(self.map_words <= MAP_WORDS, "excessive site textures");
        Ok(())
    }

    fn planned(desc: &Header, mesh: &Path, map_words: usize) -> Result<Self> {
        let mut result = Self {
            vertices: desc.vertices,
            indices: desc.triangles * 3,
            map_words,
        };
        if let Some(site) = &desc.site {
            // Validate species and the planting limit before using any
            // asset path. Count each prototype in first-placement order.
            site.validate()?;
            let directory = mesh.parent().context("missing site folder")?.join("trees");
            let mut seen = BTreeSet::new();
            for plant in &site.plants {
                if seen.insert(&plant.species) {
                    let path = directory.join(format!("{}.treegen", plant.species));
                    let tree = crate::tree::layout(&path)
                        .with_context(|| format!("inspecting planted tree {}", path.display()))?;
                    result.include(tree)?;
                }
            }
        }
        Ok(result)
    }
}

// Read only the original records. The spare capacity lets Site::place
// append TreeGen recipes without reallocating entire village buffers.
fn read_records<T: Pod + Send>(
    path: &Path,
    from: usize,
    len: usize,
    capacity: usize,
) -> Result<Vec<T>> {
    let mut result = Vec::new();
    result.try_reserve_exact(capacity)?;
    bulk::read(&mut result, len, path, from)?;
    Ok(result)
}

fn read_geometry(
    path: &Path,
    vertices: usize,
    triangles: usize,
    capacity: Capacity,
) -> Result<(Vec<Vertex>, Vec<u32>)> {
    let first = vertices * size_of::<Vertex>();
    ensure!(
        fs::metadata(path)?.len() == (first + 12 * triangles) as u64,
        "invalid scene payload size"
    );
    Ok((
        read_records(path, 0, vertices, capacity.vertices)?,
        read_records(path, first, 3 * triangles, capacity.indices)?,
    ))
}

/// What comes into a scene besides that which its own files have.
#[derive(Clone, Copy, Default)]
pub struct Wanted<'a> {
    /// Its corners as they are, or in pages of a folder.
    pub pages: mesh_merge::Input<'a>,
    /// More plants of the kinds that it has.
    pub plants: Option<&'a Path>,
    /// Up to two who can carry swords, and those who only live there.
    pub residents: &'a [&'a Path],
    pub neighbours: &'a [&'a Path],
    /// The small things of the living game. Whoever has them can also change
    /// his clothes.
    pub objects: &'a [objects::Model],
    /// The yard, the rooms, and land beyond the village, each like the others.
    pub added: &'a [&'a Path],
    /// Horses, each with his `horse.json`.
    pub beasts: &'a [&'a Path],
    /// The near forms of a crowd (src/crowd.rs), for a card that can bring
    /// them while he plays.
    pub crowd: Option<&'a Path>,
}

/// Everybody and everything that is wanted, counted before the scene itself is
/// read, for its lists get room for all of them at once.
struct Guests<'a> {
    wanted: Wanted<'a>,
    annexes: Vec<annex::Annex>,
    outfits: Vec<resident::Outfit>,
    herd: Vec<beast::Beast>,
    shelf: objects::Shelf,
    rack: Option<arms::Rack>,
    book: Option<std::sync::Arc<crate::crowd::Book>>,
    /// Whether each of the people can fight, and whether a blade can open him.
    able: Vec<[bool; 2]>,
    /// Those with a sword, and those whom a blade can open.
    swords: Vec<usize>,
    opened: Vec<usize>,
    /// Somebody can go into the water here.
    wet: bool,
}

impl<'a> Guests<'a> {
    fn open(
        wanted: Wanted<'a>,
        desc: &Header,
        path: &Path,
        capacity: &mut Capacity,
    ) -> Result<Self> {
        let Wanted {
            residents,
            neighbours,
            objects,
            added,
            beasts,
            crowd,
            ..
        } = wanted;
        let book = (crowd.map(|file| crate::crowd::Book::open(file).map(std::sync::Arc::new)))
            .transpose()?;
        let annexes = (added.iter())
            .map(|file| annex::Annex::open(file, path, capacity))
            .collect::<Result<Vec<_>>>()?;
        ensure!(residents.len() <= FIGHTERS, "too many residents");
        // Clothes come off where people live by the clock. Only that village
        // has small things of its own.
        let change = !objects.is_empty();
        let files = || residents.iter().chain(neighbours);
        let outfits = files()
            .map(|file| {
                ensure!(
                    desc.site.is_some() || desc.parts.iter().any(|p| p.is_level_deck()),
                    "resident requires a site or a level studio deck"
                );
                resident::Outfit::open(file, change, capacity, book.as_deref())
            })
            .collect::<Result<Vec<_>>>()?;
        resident::reserve(&outfits, capacity)?;
        let (crowd, whole): (Vec<_>, Vec<_>) = outfits.iter().partition(|it| it.light);
        ensure!(
            whole.len() <= FIGHTERS + resident::NEIGHBOURS && crowd.len() <= resident::CROWD,
            "too many residents"
        );
        ensure!(
            crowd.iter().map(|it| it.vertices).sum::<usize>() <= resident::CROWDED,
            "a crowd with too many corners"
        );
        ensure!(
            beasts.is_empty() || !outfits.is_empty() && beasts.len() <= HERD,
            "too many horses, or nobody who looks after them"
        );
        let herd = (beasts.iter())
            .map(|file| {
                let opening = || format!("opening {}", file.display());
                beast::Beast::open(file, capacity).with_context(opening)
            })
            .collect::<Result<Vec<_>>>()?;
        let shelf = objects::Shelf::open(objects, capacity)?;
        let wet = change || desc.site.as_ref().is_some_and(|site| site.open);
        if wet {
            drops::reserve(capacity);
        }
        // Of those who only live there he can fight whoever has an anatomy.
        let armed = residents.len() == FIGHTERS;
        let able = files().enumerate().map(|(i, file)| {
            let has = |is: fn(&Path) -> bool| armed && (i < FIGHTERS || is(file));
            [has(spare::has_body), has(spare::has_flesh)]
        });
        let able: Vec<[bool; 2]> = able.collect();
        // One of a crowd has a sword only if he was made to have one.
        let swords: Vec<usize> = (outfits.iter().zip(&able).enumerate())
            .filter(|(_, (it, [fights, flesh]))| *flesh || *fights && it.armed)
            .map(|(i, _)| i)
            .collect();
        // Only the living village lets him change his sword.
        let rack = armed
            .then(|| arms::Rack::open(change, swords.len(), capacity))
            .transpose()?;
        let opened = able.iter().enumerate().filter(|(_, it)| it[1]);
        let opened: Vec<usize> = opened.map(|(man, _)| man).collect();
        spare::reserve(capacity, opened.len());
        Ok(Self {
            wanted,
            annexes,
            outfits,
            herd,
            shelf,
            rack,
            book,
            able,
            swords,
            opened,
            wet,
        })
    }

    /// Lay out the ground with its water, its plants and whatever is added.
    fn prepare(&mut self, scene: &mut Scene, path: &Path) -> Result<()> {
        let Some(mut site) = scene.site.take() else {
            return Ok(());
        };
        let Wanted { added, objects, .. } = self.wanted;
        let adding = |file: &Path| format!("adding {}", file.display());
        for (annex, file) in self.annexes.iter_mut().zip(added) {
            annex.clear(&mut site).with_context(|| adding(file))?;
        }
        crate::pond::Basin::check(&site.waters)?;
        if !objects.is_empty() && site.place == crate::parish::Place::Wharram {
            let pond = crate::pond::Pond::read()?;
            pond.dig(scene, &mut site);
            site.pond = Some(crate::pond::Waters::Mill(pond).into());
        } else if self.wet && !site.waters.is_empty() {
            let waters = std::mem::take(&mut site.waters);
            site.pond = Some(crate::pond::Waters::new(waters, &site.deep).into());
        }
        let deep = std::mem::take(&mut site.deep);
        site.barriers.extend(deep);
        site.place(scene, path)?;
        for (annex, file) in self.annexes.drain(..).zip(added) {
            (annex.append(scene, &mut site)).with_context(|| adding(file))?;
        }
        let leaves = if added.is_empty() { &[][..] } else { &LEAVES };
        for part in &mut scene.parts {
            if leaves.contains(&part.name.as_str()) {
                part.kind = Kind::Interactive;
            }
        }
        scene.site = Some(site);
        crate::load_mark("trees planted");
        Ok(())
    }

    /// All of them come in, in the only order that the card can take.
    fn settle(mut self, scene: &mut Scene, path: &Path) -> Result<()> {
        self.prepare(scene, path)?;
        if let Some(rack) = self.rack {
            rack.append(scene, &self.swords)?;
        }
        self.shelf.append(scene)?;
        if scene.site.as_ref().is_some_and(|site| site.pond.is_some()) {
            drops::append(scene);
        }
        // The card keeps people in a form of their own, so nothing else may
        // come after the first of them.
        let residents = self.wanted.residents.len();
        for (k, (outfit, able)) in self.outfits.into_iter().zip(self.able).enumerate() {
            let manner = (k + 1).saturating_sub(residents);
            outfit.append(scene, manner as u32, able)?;
            crate::load_mark(format_args!("man {k}"));
        }
        for (k, (beast, file)) in self.herd.into_iter().zip(self.wanted.beasts).enumerate() {
            let adding = || format!("adding {}", file.display());
            beast.append(scene).with_context(adding)?;
            crate::load_mark(format_args!("beast {k}"));
        }
        // Room for opened bodies belongs at the end.
        ensure!(
            residents != FIGHTERS || scene.men().len() >= FIGHTERS,
            "combat requires two animated fittings"
        );
        spare::append(scene, &self.opened);
        crate::load_mark("small things");
        Ok(())
    }
}

/// The prepared village, for the tests that need the real one.
#[cfg(test)]
pub fn prepared_village() -> std::path::PathBuf {
    std::env::var_os("ENGLANDRPG_SITE")
        .map_or_else(|| "out/holding/village.json".into(), Into::into)
}

impl Scene {
    /// Nothing at all, for whoever adds something.
    pub(crate) fn empty() -> Self {
        let camera = Camera {
            eye: Vec3::ZERO,
            forward: Vec3::Y,
            fov: 60.,
        };
        let light = [Vec4::ZERO; 4];
        Self {
            actors: vec![],
            camera,
            aim: Vec3::Y,
            track: Track::inspection(camera, Vec3::Y, light),
            parts: vec![],
            wind: vec![],
            light,
            fill: None,
            fires: vec![],
            portal: None,
            site: None,
            vertices: vec![],
            indices: vec![],
            maps: vec![0],
            landscape: None,
            layers: Default::default(),
            objects: vec![],
            rooms: vec![],
            store: 0..0,
            hair: None,
            crowd: None,
        }
    }

    #[cfg(test)]
    pub fn load(path: &Path) -> Result<Self> {
        Self::load_with(path, Wanted::default())
    }

    #[cfg(test)]
    pub fn load_streamed(path: &Path, dir: &Path) -> Result<Self> {
        Self::load_for_view(path, Some(dir), None, &[], &[], &[])
    }

    #[cfg(test)]
    pub fn load_for_view(
        path: &Path,
        pages: Option<&Path>,
        plants: Option<&Path>,
        residents: &[&Path],
        neighbours: &[&Path],
        objects: &[objects::Model],
    ) -> Result<Self> {
        let wanted = Wanted {
            pages: pages.map_or_else(Default::default, mesh_merge::Input::Stream),
            plants,
            residents,
            neighbours,
            objects,
            ..Wanted::default()
        };
        Self::load_with(path, wanted)
    }

    pub fn load_with(path: &Path, wanted: Wanted<'_>) -> Result<Self> {
        ensure!(
            wanted.neighbours.is_empty() || !wanted.residents.is_empty(),
            "neighbours need a resident"
        );
        // Several places are read, and some of them beside a game.
        Self::assemble(path, wanted).with_context(|| format!("loading {}", path.display()))
    }

    /// Everybody who walks on two legs. The beasts come after them.
    pub(crate) fn men(&self) -> &[crate::people::Actor] {
        let men = self.actors.iter().take_while(|a| a.beast.is_none());
        &self.actors[..men.count()]
    }

    /// Everybody but the player of whom the card has much to hold while he is
    /// there: men and beasts without a light form.
    pub(crate) fn heavy(&self) -> Vec<usize> {
        let heavy = |&i: &usize| self.actors[i].near == 0;
        (1..self.actors.len()).filter(heavy).collect()
    }

    /// The names of the fitted items that somebody wears.
    pub fn worn_by(&self, actor: usize) -> Vec<String> {
        let Some(actor) = self.actors.get(actor) else {
            return vec![];
        };
        (actor.items.iter().enumerate())
            .filter(|(bit, _)| actor.dress >> bit & 1 != 0)
            .map(|(_, name)| name.clone())
            .collect()
    }

    pub fn pack_mesh(path: &Path, dir: &Path) -> Result<()> {
        let wanted = Wanted {
            pages: mesh_merge::Input::Pack(dir),
            ..Wanted::default()
        };
        Self::load_with(path, wanted).map(drop)
    }

    fn assemble(path: &Path, wanted: Wanted<'_>) -> Result<Self> {
        let (input, plants) = (wanted.pages, wanted.plants);
        ensure!(
            cfg!(target_endian = "little"),
            "little endian data required"
        );
        if path.extension().is_some_and(|e| e == "treegen") {
            ensure!(wanted.residents.is_empty(), "resident requires a site");
            ensure!(plants.is_none(), "additional plantings require a site");
            ensure!(
                matches!(input, mesh_merge::Input::Original),
                "MeshMerge requires a scene header"
            );
            return crate::tree::studio(crate::tree::load(path)?);
        }
        let header = fs::read(path).with_context(|| format!("reading {}", path.display()))?;
        let mut desc: Header = serde_json::from_slice(&header)?;
        let header_id = input.header_id(&header);
        drop(header);
        if let Some(source) = plants {
            let site = desc
                .site
                .as_mut()
                .context("additional plantings require a site")?;
            site.append_plantings(fs::File::open(source).context("opening planting file")?)?;
        }
        let (max_v, max_t) = if desc.site.is_some() {
            (crate::site::VERTEX_BUDGET, crate::site::TRIANGLE_BUDGET)
        } else {
            (8_000_000, 8_000_000)
        };
        ensure!(
            desc.version == 1
                && (3..=max_v).contains(&desc.vertices)
                && (1..=max_t).contains(&desc.triangles),
            "bad scene version or counts"
        );
        let path = path.with_extension("bin");
        let materials = path.with_extension("maps");
        if let Some(site) = &mut desc.site {
            site.level(&path)?;
        }
        let words = (desc.maps.then(|| map_words(&materials))).transpose()?;
        let mut capacity = Capacity::planned(&desc, &path, words.unwrap_or(0))?;
        let mut guests = Guests::open(wanted, &desc, &path, &mut capacity)?;
        capacity.map_words += fold::MOVES;
        let mib = |count: usize, each: usize| (count * each) >> 20;
        crate::load_mark(format_args!(
            "room for {} MiB of corners, {} of faces and {} of maps",
            mib(capacity.vertices, size_of::<Vertex>() + 4),
            mib(capacity.indices, 4),
            mib(capacity.map_words, 4),
        ));
        let (vertices, indices) = if matches!(input, mesh_merge::Input::Stream(_)) {
            (Vec::new(), Vec::new())
        } else {
            read_geometry(&path, desc.vertices, desc.triangles, capacity)?
        };
        let mut wind = Vec::new();
        if desc.site.is_some() && capacity.vertices > desc.vertices {
            wind.try_reserve_exact(capacity.vertices)?;
        }
        let maps = if let Some(len) = words {
            read_records(&materials, 0, len, capacity.map_words)?
        } else {
            // Site::place clears the unmapped sentinel on the first tree.
            let mut maps = Vec::new();
            maps.try_reserve_exact(capacity.map_words.max(1))?;
            maps.push(0);
            maps
        };
        crate::load_mark("the village read");
        let camera = Camera::new(desc.eye.into(), desc.aim.into(), desc.fov)?;
        let aim = Vec3::from(desc.aim);
        let light = desc.light.map(|v| Vec3::from(v).extend(0.));
        let mut first = 0;
        let mut parts = Vec::new();
        for section in desc.parts {
            ensure!(
                section.triangles > 0 && section.triangles <= desc.triangles - first,
                "invalid part interval"
            );
            let part = section.into_part(first, desc.fill.is_some());
            first += part.count as usize;
            parts.push(part);
        }
        let mut scene = Self {
            camera,
            aim,
            parts,
            wind,
            track: desc
                .track
                .unwrap_or_else(|| Track::inspection(camera, aim, light)),
            light,
            fill: desc
                .fill
                .map(|panel| panel.map(|v| Vec3::from(v).extend(0.))),
            portal: desc.portal,
            fires: desc.fires,
            site: desc.site,
            vertices,
            indices,
            landscape: desc
                .landscape
                .map(|region| region.load(&path))
                .transpose()?,
            actors: Vec::new(),
            layers: layer_index::Index::read(&path, &maps).context("its list of surfaces")?,
            maps,
            objects: Vec::new(),
            rooms: Vec::new(),
            store: 0..0,
            hair: None,
            crowd: guests.book.take().map(crowd::Crowd::new),
        };
        // Pack the original Blender slabs. Interactive bindings, TreeGen
        // wind recipes and repeated placements stay on the shared path.
        match input {
            mesh_merge::Input::Original => {}
            mesh_merge::Input::Pack(dir) => {
                scene.validate()?;
                mesh_merge::pack_source(&scene, dir, &path, header_id)?;
                return Ok(scene);
            }
            mesh_merge::Input::Stream(dir) => mesh_merge::load_source(
                &mut scene,
                dir,
                &path,
                header_id,
                [desc.vertices, 3 * desc.triangles],
                capacity,
            )?,
        }
        // Whatever changes the ground of a site goes from face to corner.
        scene.check_faces()?;
        guests.settle(&mut scene, &path)?;
        hair::gather(&mut scene);
        crate::load_mark("hair gathered");
        crowd::number(&mut scene)?;
        scene.validate()?;
        Ok(scene)
    }

    /// The corners of all faces of a part. What comes from a file when somebody
    /// is near has none of them here.
    pub(crate) fn corners(&self, part: &Part) -> &[u32] {
        if part.lent {
            return &[];
        }
        &self.indices[3 * part.first as usize..][..3 * part.count as usize]
    }

    // The Blender packer consumes the temporary sward flag to build the
    // material manifest. Look at the same record the rays actually hit.
    // Scene validation has already checked both headers and all indices.
    pub fn paired_ground(&self) -> bool {
        self.maps.starts_with(&[2048, 2048])
            && self.parts.iter().any(|p| {
                let uv = |&id: &u32| self.vertices[id as usize].uv;
                let first = self.corners(p).first().map(uv);
                first.is_some_and(|uv| uv.z == 0. && uv.w < 0.)
            })
    }

    /// A surveyed, axis-aligned support plane for movement studies.
    /// Both triangles must cover the declared deck at z=0.
    pub fn level_deck(&self) -> Option<[glam::Vec2; 2]> {
        let part = self.parts.iter().find(|part| {
            part.name == section::LEVEL_DECK && part.kind == Kind::Static && part.count == 2
        })?;
        let start = 3 * part.first as usize;
        let v = self.indices.get(start..start + 6)?;
        let point = |i: usize| self.vertices[v[i] as usize].position.truncate();
        let a = point(0);
        let c = point(2);
        (a.z == 0.
            && c.z == 0.
            && c.x - a.x > 2.
            && c.y - a.y > 2.
            && point(1) == Vec3::new(c.x, a.y, 0.)
            && point(3) == a
            && point(4) == c
            && point(5) == Vec3::new(a.x, c.y, 0.))
        .then_some([a.truncate(), c.truncate()])
    }

    /// The first two residents carry swords and can wound each other. Whoever
    /// comes after them only lives there.
    pub fn armed(&self) -> bool {
        self.parts.iter().any(|p| p.kind == Kind::Equipment)
    }

    /// People live here by the clock, among small things of their own.
    pub fn lives(&self) -> bool {
        self.objects.iter().any(|it| !drops::flies(&it.name))
    }

    pub fn hearths(&self) -> &[[f32; 4]] {
        self.site.as_ref().map_or(&self.fires, |site| &site.fires)
    }

    /// The wind moves none of the corners that somebody has just added.
    fn new_ones_hold_still(&mut self) {
        if !self.wind.is_empty() {
            self.wind.resize(self.vertices.len(), 0);
        }
    }

    /// Every face has its corners.
    fn check_faces(&self) -> Result<()> {
        bulk::check(&self.indices, |_, piece| {
            ensure!(
                (piece.iter()).all(|&i| (i as usize) < self.vertices.len()),
                "index outside vertex buffer"
            );
            Ok(())
        })
    }

    pub fn validate(&self) -> Result<()> {
        ensure!(
            self.site.is_none() || self.fires.is_empty(),
            "place outdoor hearths in the site"
        );
        crate::site::validate_hearths(&self.fires)?;
        self.track.validate()?;
        let [_, u, v, _] = self.light;
        for panel in std::iter::once(self.light).chain(self.fill) {
            let [_, u, v, power] = panel;
            ensure!(
                panel.iter().all(|v| v.is_finite())
                    && u.truncate().cross(v.truncate()).length() > 1e-8
                    && power.min_element() >= 0.,
                "invalid light"
            );
        }
        ensure!(
            self.fill.is_none() || self.site.is_none(),
            "a sky replaces the studio panels"
        );
        if let Some(p) = self.portal {
            ensure!(
                Vec3::from(p.center).abs().max_element() < 10000.
                    && p.half_size.iter().all(|v| (0.0001..10000.).contains(v))
                    && (0.0..10000.).contains(&p.thickness)
                    && u.normalize().dot(v.normalize()).abs() < 1e-5,
                "invalid rectangular portal or skew light axes"
            );
        }
        ensure!(
            self.indices.len().is_multiple_of(3) && !self.indices.is_empty(),
            "incomplete triangles"
        );
        self.check_faces()?;
        ensure!(
            self.wind.is_empty() || self.wind.len() == self.vertices.len(),
            "wind vertex count"
        );
        // The parts follow each other, those of the hair behind all others.
        let faces = self.indices.len() / 3;
        let tail = (self.hair.as_ref()).map_or(faces, |h| h.triangle as usize);
        let mut runs = [(0, tail), (tail, faces)];
        for p in self.parts.iter().filter(|p| !p.lent) {
            let count = p.count as usize;
            let (first, end) = &mut runs[usize::from(p.first as usize >= tail)];
            ensure!(
                !p.name.is_empty()
                    && p.first as usize == *first
                    && count > 0
                    && count <= *end - *first,
                "bad part range for {}",
                p.name
            );
            ensure!(
                p.motion.is_some() == (p.kind == Kind::Rigid)
                    && (p.kind != Kind::Foliage || !self.wind.is_empty())
                    && (!matches!(p.kind, Kind::Head | Kind::Skinned | Kind::Equipment)
                        || p.actor < self.actors.len()),
                "invalid animation for {}",
                p.name
            );
            if let Some(m) = p.motion {
                m.validate()?;
            }
            let expected = match p.kind {
                Kind::Emitter => 1.,
                Kind::Fill => 2.,
                _ => 0.,
            };
            let indices = &self.indices[*first * 3..(*first + count) * 3];
            bulk::check(indices, |_, piece| {
                ensure!(
                    (piece.iter()).all(|&i| self.vertices[i as usize].color.w == expected),
                    "light membership disagrees with section role for {}",
                    p.name
                );
                Ok(())
            })?;
            if p.thermal != Thermal::Cold {
                ensure!(
                    matches!(
                        p.kind,
                        Kind::Static | Kind::Rigid | Kind::Interactive | Kind::Object
                    ) && indices.iter().all(|&i| {
                        let uv = self.vertices[i as usize].uv;
                        uv.z != -2. && uv.w <= 0.
                    }),
                    "thermal response requires an opaque surface for {}",
                    p.name
                );
            }
            *first += count;
        }
        ensure!(
            runs.iter().all(|(at, end)| at == end),
            "incomplete partition"
        );
        let parts = self.parts.len();
        ensure!(parts <= PARTS, "{parts} parts, and at most {PARTS}");
        let entries = map_entries(&self.maps)?;
        bulk::check(&self.vertices, |_, piece| {
            self.validate_vertices(piece, &entries)
        })?;
        self.validate_materials()
    }

    fn validate_vertices(&self, vertices: &[Vertex], entries: &BTreeSet<usize>) -> Result<()> {
        for v in vertices {
            let mapped_interface = v.uv.z >= 0. && v.uv.w > 1.;
            let glass = v.uv.z == -2. || mapped_interface;
            let max_tint = if glass {
                10000.
            } else if v.uv.z >= 0. && v.uv.w > 0. {
                // TGE1 varies leaf tint relative to a linear colour map.
                // material.glsl caps the resulting reflectance at one.
                2.5
            } else if v.uv.z >= 0. {
                2.
            } else {
                1.
            };
            ensure!(
                v.position.is_finite()
                    && v.normal.is_finite()
                    && v.color.is_finite()
                    && v.uv.is_finite()
                    && v.normal.truncate().length_squared() > 0.5
                    && v.color.min_element() >= 0.
                    && (v.color.w == 1.
                        || (self.fill.is_some() && v.color.w == 2.)
                        || (v.color.w == 0. && v.color.max_element() <= max_tint))
                    && (0.0..=1.0).contains(&v.normal.w)
                    && (0.0..=1.0).contains(&v.position.w)
                    && if glass {
                        (1.0..=3.0).contains(&v.uv.w)
                            // Water says there how fast it runs, and how deep.
                            && (mapped_interface || v.position.w == 0.)
                            && (mapped_interface || v.normal.w == 0.)
                            && v.color.w == 0.
                    } else {
                        (0.0..=1.0).contains(&v.uv.w)
                            || (v.uv.z >= 0. && (-2.0..=-1.0).contains(&v.uv.w))
                    },
                "bad vertex {v:?}"
            );
            if v.uv.z != -1. && v.uv.z != -2. {
                let offset = v.uv.z as usize;
                ensure!(
                    v.uv.z >= 0. && v.uv.z.fract() == 0. && entries.contains(&offset),
                    "map offset"
                );
                if v.uv.w < 0. {
                    let size = &self.maps[offset..offset + 2];
                    let next = offset + 2 + 3 * size[0] as usize * size[1] as usize;
                    ensure!(
                        entries.contains(&next) && &self.maps[next..next + 2] == size,
                        "expected matching second material"
                    );
                }
            }
        }
        Ok(())
    }

    /// The corners of a triangle agree about its material, and lamps are
    /// where the light is taken from.
    fn validate_materials(&self) -> Result<()> {
        // A light hit and a sampled point must describe the same rectangle.
        let corners = [self.light, self.fill.unwrap_or_default()].map(|p| {
            let [center, u, v, _] = p.map(|v| v.truncate());
            [
                center - u - v,
                center + u - v,
                center + u + v,
                center - u + v,
            ]
        });
        let panels = std::sync::Mutex::new([Vec::new(), Vec::new()]);
        let (triangles, _) = self.indices.as_chunks::<3>();
        let agree = |tri: &[u32; 3]| {
            let a = self.vertices[tri[0] as usize];
            let mut mask = 0u8;
            for &i in tri {
                let b = self.vertices[i as usize];
                ensure!(
                    a.color.w == b.color.w
                        && a.uv.z == b.uv.z
                        && (a.uv.w == b.uv.w || (a.uv.w < 0. && b.uv.w < 0.)),
                    "mixed triangle material"
                );
                if a.color.w > 0. {
                    ensure!(a.uv.z < 0., "textured emitter");
                    let k = corners[a.color.w as usize - 1]
                        .iter()
                        .position(|c| c.abs_diff_eq(b.position.truncate(), 1e-5))
                        .context("emitter geometry differs from sampled panel")?;
                    mask |= 1 << k;
                }
            }
            if a.color.w > 0. {
                panels.lock().unwrap()[a.color.w as usize - 1].push(mask);
            }
            Ok(())
        };
        bulk::check(triangles, |_, piece| piece.iter().try_for_each(agree))?;
        let mut panels = panels.into_inner().unwrap();
        for panel in &mut panels[..1 + usize::from(self.fill.is_some())] {
            panel.sort_unstable();
            ensure!(
                *panel == [7, 13] || *panel == [11, 14],
                "expected a separate rectangle per emitter"
            );
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn mip_albedo_round_trips_every_srgb_byte() {
        for (code, &linear) in SRGB_TO_LINEAR.iter().enumerate() {
            assert_eq!(linear_to_srgb(linear), code as u8);
        }
    }

    #[test]
    fn direct_read_preserves_both_ranges_and_checks_for_truncation_and_growth() {
        let mut bytes = [Vertex::zeroed(); 3];
        bytes[0].position.x = 1.25;
        bytes[2].uv.w = -1.75;
        let mut payload = bytemuck::cast_slice::<Vertex, u8>(&bytes).to_vec();
        payload.extend_from_slice(bytemuck::cast_slice(&[2u32, 0, 1]));
        let capacity = Capacity {
            vertices: 23,
            indices: 9,
            map_words: 0,
        };
        let path = std::env::temp_dir().join(format!("englandrpg-scene-{}", std::process::id()));
        let read = |payload: &[u8]| {
            fs::write(&path, payload).unwrap();
            read_geometry(&path, 3, 1, capacity)
        };
        let (v, t) = read(&payload).unwrap();
        assert!(v.capacity() >= 23 && t.capacity() >= 9);
        assert_eq!(
            bytemuck::cast_slice::<Vertex, u8>(&v),
            bytemuck::cast_slice::<Vertex, u8>(&bytes)
        );
        assert_eq!(t, [2, 0, 1]);
        assert!(read(&payload[..payload.len() - 1]).is_err());
        assert!(read(&payload[..32]).is_err());
        payload.push(0);
        assert!(read(&payload).is_err());
        fs::remove_file(path).unwrap();
    }

    #[test]
    fn planting_capacity_aligns_both_maps_and_rejects_overflow() {
        let tree = || crate::tree::Layout {
            vertices: 17,
            indices: 24,
            records: [29, 50],
        };
        let base = Capacity {
            vertices: 12,
            indices: 30,
            map_words: 34,
        };
        let mut planned = base;
        planned.include(tree()).unwrap();
        assert_eq!(planned.vertices, 29);
        assert_eq!(planned.indices, 54);
        assert_eq!(planned.map_words, 130); // 48 + 29, then 80 + 50
        for mut full in [
            Capacity {
                vertices: crate::site::VERTEX_BUDGET,
                ..base
            },
            Capacity {
                indices: crate::site::TRIANGLE_BUDGET * 3,
                ..base
            },
            Capacity {
                map_words: MAP_WORDS - 79,
                ..base
            },
        ] {
            assert!(full.include(tree()).is_err());
        }
    }

    #[test]
    fn aligned_map_headers_require_exact_zero_fill_between_records() {
        let mut padded = vec![1, 1, 2, 3, 4];
        padded.resize(16, 0);
        assert!(map_entries(&padded).is_err());
        padded.extend([1, 1, 4, 3, 2]);
        assert_eq!(map_entries(&padded).unwrap(), BTreeSet::from([0, 16]));
        padded[10] = 1;
        assert!(map_entries(&padded).is_err());
        padded[10] = 0;
        padded.insert(5, 0);
        assert!(map_entries(&padded).is_err());
    }

    #[test]
    fn mapped_water_requires_a_valid_record_and_loss_coefficients() {
        let mut s = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        let ids = s.indices[0..6].to_vec();
        s.maps = vec![1, 1, 2, 3, 4];
        for &i in &ids {
            let v = &mut s.vertices[i as usize];
            v.uv.z = 0.;
            v.uv.w = 1.333;
            v.color = Vec4::new(1.17, 0.71, 1.03, 0.);
            v.normal.w = 0.;
            v.position.w = 0.;
        }
        s.validate().unwrap();
        let id = ids[0] as usize;
        // Only mapped water can carry a signed bed depth in normal.w.
        s.vertices[id].normal.w = 0.75;
        s.validate().unwrap();
        s.vertices[id].normal.w = 1.01;
        assert!(s.validate().is_err());
        s.vertices[id].normal.w = 0.;
        // Nor may anything but water run.
        s.vertices[id].position.w = 0.3;
        s.validate().unwrap();
        s.vertices[id].position.w = 1.01;
        assert!(s.validate().is_err());
        s.vertices[id].position.w = 0.;
        s.vertices[id].color.x = -0.01;
        assert!(s.validate().is_err());
        s.vertices[id].color.x = 1.;
        for &i in &ids {
            s.vertices[i as usize].uv.z = 4.;
        }
        assert!(s.validate().is_err());
    }

    #[test]
    fn paired_ground_maps_must_match_and_cannot_mix_with_leaf_vertices() {
        let mut s = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        s.maps = vec![1, 1, 2, 3, 4, 1, 1, 5, 6, 7];
        let ids = s.indices[0..6].to_vec();
        for &i in &ids {
            s.vertices[i as usize].uv.z = 0.;
            s.vertices[i as usize].uv.w = -1.25;
        }
        let i = ids[0] as usize;
        s.vertices[i].uv.w = -2.;
        s.validate().unwrap();
        for forbidden in [0., 0.26, -2.1, -0.9] {
            s.vertices[i].uv.w = forbidden;
            assert!(s.validate().is_err());
        }
        s.vertices[i].uv.w = -1.;
        s.maps.truncate(5);
        assert!(s.validate().is_err());
        s.maps.extend([1, 2, 5, 6, 7, 8, 9, 10]);
        assert!(s.validate().is_err());
    }

    #[test]
    fn material_offsets_point_to_headers() {
        for header in [0, 786_434, 1_572_868, 11_010_054, 17_301_512, 18_223_114] {
            assert_eq!(map_address(header).unwrap() as usize, header);
        }
        assert!(map_address(16_777_217).is_err());
        for words in [
            0,
            5,
            1 << 24,
            (1 << 28) - 3,
            1 << 28,
            (1 << 28) + 16,
            (1 << 30) + 7,
        ] {
            let at = next_map(words);
            assert!((words..words + 128).contains(&at) && at.is_multiple_of(16));
            assert_eq!(map_address(at).unwrap() as usize, at);
        }
        assert_eq!(next_map(296_388_400), 296_388_416);
        assert!(map_address(18_223_115).is_err());
        assert!(map_entries(&[0]).unwrap().is_empty());
        assert_eq!(
            map_entries(&[1, 1, 2, 3, 4, 1, 1, 4, 3, 2]).unwrap(),
            BTreeSet::from([0, 5])
        );
        for data in [
            vec![],
            vec![5],
            vec![1, 1, 1, 1],
            vec![1, 1, 1, 1, 1, 2],
            vec![0, 1],
            vec![8193, 8192],
        ] {
            assert!(map_entries(&data).is_err());
        }
        let mut s = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        s.maps = vec![1, 1, 1, 1, 1, 1, 1, 1, 1, 1];
        let ids = s.indices[0..6].to_vec();
        for i in &ids {
            s.vertices[*i as usize].uv.z = 5.;
        }
        s.validate().unwrap();
        // A payload may start with what look like valid dimensions.
        for i in ids {
            s.vertices[i as usize].uv.z = 2.;
        }
        assert!(s.validate().is_err());
    }
    #[test]
    fn pinhole_axes_and_aspect() {
        let c = Camera::new(Vec3::ZERO, Vec3::Y, 90.).unwrap();
        let [_, _, r, u] = c.vectors(800, 400);
        assert!(r.abs_diff_eq(Vec4::X, 1e-6));
        assert!(u.abs_diff_eq(Vec4::Z * 0.5, 1e-6));
        assert!(Camera::new(Vec3::ZERO, Vec3::Z, 30.).is_err());
    }

    #[test]
    fn reject_gaps_and_incorrect_emitter_membership() {
        let mut s = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        s.parts[1].first += 1;
        assert!(s.validate().is_err());
        s.parts[1].first -= 1;
        s.parts[0].kind = Kind::Emitter;
        assert!(s.validate().is_err());
    }

    #[test]
    fn thermal_roles_require_opaque_non_panel_surfaces() {
        let mut scene = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        scene.parts[0].thermal = Thermal::EmberCore;
        scene.validate().unwrap();
        let panel = scene
            .parts
            .iter_mut()
            .find(|p| p.kind == Kind::Emitter)
            .unwrap();
        panel.thermal = Thermal::HeatFissure;
        assert!(scene.validate().is_err());

        let mut glass = Scene::load(Path::new("fixtures/optics/glass.json")).unwrap();
        let surface = glass
            .parts
            .iter_mut()
            .find(|p| {
                glass.vertices[glass.indices[p.first as usize * 3] as usize]
                    .uv
                    .z
                    == -2.
            })
            .unwrap();
        surface.thermal = Thermal::EmberCore;
        assert!(glass.validate().is_err());
    }

    #[test]
    fn panel_must_match_sampling() {
        let mut s = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        s.light[0].x += 0.01;
        assert!(s.validate().is_err());
    }

    #[test]
    fn fixture_invariants_and_validation() {
        let mut s = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        assert_eq!(s.indices.len(), 36 * 3);
        assert_eq!(s.vertices.len(), 72);
        let area = 4. * s.light[1].truncate().cross(s.light[2].truncate()).length();
        assert!((area - 0.3038).abs() < 1e-6);
        let i = s.indices[0];
        s.indices[0] = u32::MAX;
        assert!(s.validate().is_err());
        s.indices[0] = i;
        s.vertices[0].uv.z = 0.;
        assert!(s.validate().is_err());
        s.vertices[0].uv.z = -1.;
        s.vertices[0].normal.x = f32::NAN;
        assert!(s.validate().is_err());
    }
}
