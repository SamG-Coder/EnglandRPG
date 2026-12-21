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

    fn build(inventory: Inventory, maps: &[u32]) -> Result<Self> {
        let mut table = Self::default();
        let records = super::map_entries(maps)?;
        for (name, entry) in inventory.maps {
            let layer = entry.layer.unwrap_or_else(|| family(&name));
            let base = entry.address;
            let at = base as usize;
            ensure!(
                base < (1 << 27) - 1 && records.contains(&at) && maps[at..at + 2] == entry.texels,
                "invalid surface layer record for {name}"
            );
            // Key zero terminates the probe. Packed index is a value, never
            // an address for a shader memory access. See layers.glsl.
            let key = (base + 1) << 5;
            let start = ((base >> 4).wrapping_mul(0x9e37_79b9) >> 25) as usize;
            let slot = (0..8)
                .map(|i| (start + i) & 127)
                .find(|&i| {
                    let old = table.0[i / 4][i % 4];
                    old == 0 || old & !31 == key
                })
                .ok_or_else(|| anyhow::anyhow!("surface layer directory full"))?;
            let word = &mut table.0[slot / 4][slot % 4];
            ensure!(*word == 0, "duplicate surface layer record for {name}");
            *word = key | layer as u32;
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
