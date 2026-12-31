//! Optional map names from the exporter, keyed by the same word address
//! the first hit uses. The ray never classifies an object by its name.
use crate::nvidia::layers::Layer;
use anyhow::{Result, ensure};
use glam::UVec4;
use serde::Deserialize;
use std::{collections::BTreeMap, fs::File, io::ErrorKind, path::Path};

#[derive(Deserialize)]
struct Inventory {
    maps: BTreeMap<String, Record>,
}

#[derive(Deserialize)]
struct Record {
    address: u32,
    texels: [u32; 2],
    layer: Option<Layer>,
}

fn family(key: &str) -> Layer {
    use Layer::*;
    match key {
        "timber" | "endgrain" | "carved" | "osier" => Wood,
        "bark" => Bark,
        "straw" | "stubble" | "rick_culm" | "rick_cut" => Straw,
        "plaster" | "limewash" => Plaster,
        "chalk" | "ashlar" | "slate" | "lava" | "flagstone" | "lime_mortar" => Stone,
        "iron" | "latten" | "edge" => Metal,
        "glaze" | "clay" => Ceramic,
        "flax" | "wool" | "faded_wool" | "striped" | "extended" | "tabby" | "linen" | "fleece"
        | "cord" => Cloth,
        "ground" | "earth" => Soil,
        "blade" | "bank_blade" | "sward" | "rosette" => Grass,
        "bank_leaf" | "veins" | "pea" => Leaves,
        "ripples" => Water,
        _ => Other,
    }
}

/// The pale stone of York and of the road north. It gets wet and sounds like any other, but the picture shows it
/// as it does a surface without a name. (`shaders/layers.glsl`)
const PLAIN_STONE: u32 = 31;
const _: () = assert!(crate::nvidia::layers::COUNT <= PLAIN_STONE as usize);

fn own(key: &str) -> u32 {
    match key {
        "limestone" => PLAIN_STONE,
        _ => family(key) as u32,
    }
}

#[derive(Clone, Copy, Default)]
pub struct Index(pub [UVec4; 32]);

impl Index {
    pub(super) fn read(mesh: &Path, maps: &[u32]) -> Result<Self> {
        let file = match File::open(mesh.with_extension("surfaces.json")) {
            Err(e) if e.kind() == ErrorKind::NotFound => return Ok(Self::default()),
            other => other?,
        };
        ensure!(
            file.metadata()?.len() <= 8 * 1024 * 1024,
            "surface inventory too large"
        );
        let inventory: Inventory = serde_json::from_reader(std::io::BufReader::new(file))?;
        Self::build(inventory, maps)
    }

    /// What the picture takes the map at this address for.
    pub fn of(&self, base: u32) -> Layer {
        let mut all = self.0.iter().flat_map(|row| row.to_array());
        let word = all.find(|word| word >> 5 == base + 1);
        let own = word.and_then(|word| Layer::ALL.get((word & 31) as usize));
        own.copied().unwrap_or(Layer::Other)
    }

    /// The same entries for maps that have moved. One that belongs to no map
    /// any more goes.
    pub(super) fn moved(&self, to: impl Fn(usize) -> Option<usize>) -> Result<Self> {
        let mut table = Self::default();
        for word in self.0.iter().flat_map(|row| row.to_array()) {
            if word != 0
                && let Some(base) = to((word as usize >> 5) - 1)
            {
                table.insert(base as u32, word & 31)?;
            }
        }
        Ok(table)
    }

    /// Whether the map had no layer before.
    fn insert(&mut self, base: u32, layer: u32) -> Result<bool> {
        // Key zero terminates the probe. Packed index is a value, never
        // an address for a shader memory access. See layers.glsl.
        let key = (base + 1) << 5;
        let start = ((base >> 4).wrapping_mul(0x9e37_79b9) >> 25) as usize;
        let slot = (0..8)
            .map(|i| (start + i) & 127)
            .find(|&i| {
                let old = self.0[i / 4][i % 4];
                old == 0 || old & !31 == key
            })
            .ok_or_else(|| anyhow::anyhow!("surface layer directory full"))?;
        let word = &mut self.0[slot / 4][slot % 4];
        let new = *word == 0;
        *word = key | layer;
        Ok(new)
    }

    fn build(inventory: Inventory, maps: &[u32]) -> Result<Self> {
        let mut table = Self::default();
        let records = super::map_entries(maps)?;
        for (name, entry) in inventory.maps {
            let layer = entry.layer.map_or_else(|| own(&name), |it| it as u32);
            let base = entry.address;
            let at = base as usize;
            ensure!(
                base < (1 << 27) - 1 && records.contains(&at) && maps[at..at + 2] == entry.texels,
                "invalid surface layer record for {name}"
            );
            ensure!(
                table.insert(base, layer)?,
                "duplicate surface layer record for {name}"
            );
        }
        Ok(table)
    }
}

#[test]
fn building_finishes_use_the_existing_surface_controls() {
    for key in ["flagstone", "ashlar", "lime_mortar", "chalk"] {
        assert_eq!(family(key), Layer::Stone);
    }
    assert_eq!(family("limewash"), Layer::Plaster);
    assert_eq!(own("ashlar"), Layer::Stone as u32);
    assert_eq!(own("limestone"), PLAIN_STONE);
    let mut table = Index::default();
    table.insert(0, own("ashlar")).unwrap();
    table.insert(5, own("limestone")).unwrap();
    let all = [0, 5, 9].map(|base| table.of(base));
    assert_eq!(all, [Layer::Stone, Layer::Other, Layer::Other]);
}

#[test]
fn map_zero_and_collisions_have_distinct_entries() {
    let maps = [1, 1, 0, 0, 0, 1, 1, 0, 0, 0];
    let parse = |b| {
        Index::build(
            Inventory {
                maps: BTreeMap::from([
                    (
                        "plaster".into(),
                        Record {
                            address: 0,
                            texels: [1, 1],
                            layer: None,
                        },
                    ),
                    (
                        "tile".into(),
                        Record {
                            address: b,
                            texels: [1, 1],
                            layer: Some(Layer::Cloth),
                        },
                    ),
                ]),
            },
            &maps,
        )
    };
    let table = parse(5).unwrap();
    assert_eq!(table.0[0].x, 32 | Layer::Plaster as u32);
    assert_eq!(table.0[0].y, 192 | Layer::Cloth as u32);
    assert!(parse(0).is_err());
    assert!(parse(1).is_err());
}
