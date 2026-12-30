//! A horse from the folder that tools/beasts has filled: his skin with eyes,
//! horn and iron, his mane, and what he can wear. He comes after all men.
//! Beside each mesh lies a file that names what carries every corner of it.
use super::{Capacity, Scene, Vertex, map_address, map_words, next_map, resident};
use crate::{
    beasts::{self, STORED},
    bulk,
    motion::{Kind, Part},
    nvidia::layers::Layer,
    people::{Actor, Piece, Region, Walk, Wear, Weights},
};
use anyhow::{Context, Result, ensure};
use glam::{Quat, Vec4};
use serde::Deserialize;
use std::{collections::BTreeMap, fs, path::Path, path::PathBuf, sync::Arc};

/// How many of them the village can have at once.
pub(crate) const HERD: usize = 3;
const VERTICES: usize = 6_000_000;
const TRIANGLES: usize = 9_000_000;
/// His coat, and the swatches of leather, cloth and wood for what he wears.
const TEXELS: usize = 1024 * (8192 + 3072);
/// The reins as somebody on him holds them.
const HELD: &str = "reins-held";
/// A corner that looks its colour up on the chart beside its mesh.
const OWN_MAP: f32 = -3.;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Manifest {
    version: u32,
    /// How many times as large as he was shaped.
    #[serde(default = "whole")]
    size: f32,
    items: Vec<Item>,
}

fn whole() -> f32 {
    1.
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Item {
    asset: String,
    vertices: usize,
    triangles: usize,
    /// Whether he has it on from the start.
    #[serde(default = "worn")]
    worn: bool,
    /// The chart that its corners name, if they name one.
    chart: Option<String>,
    /// Other colours for its corners than its mesh has, for a pony of another coat.
    tint: Option<String>,
    sections: Vec<Section>,
}

fn worn() -> bool {
    true
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Section {
    layer: Layer,
    triangles: usize,
    /// The chart that its corners name, if it is not the one of the whole item.
    chart: Option<String>,
}

impl Item {
    /// The chart of each section.
    fn charts(&self) -> impl Iterator<Item = Option<&String>> {
        let own = self.chart.as_ref();
        self.sections.iter().map(move |s| s.chart.as_ref().or(own))
    }
}

/// The root of half the light of a corner, and how rough it is, from 0 to 255.
type Tint = [u8; 4];

pub(super) struct Beast {
    folder: PathBuf,
    size: f32,
    items: Vec<Item>,
    /// How many words each of the charts has.
    charts: BTreeMap<String, usize>,
}

impl Beast {
    pub fn open(path: &Path, capacity: &mut Capacity) -> Result<Self> {
        let text = fs::read(path).with_context(|| format!("opening {}", path.display()))?;
        let it: Manifest = serde_json::from_slice(&text)?;
        let folder = path.parent().context("the folder of a horse")?.to_owned();
        ensure!(
            it.version == 1 && (1..=16).contains(&it.items.len()),
            "invalid horse"
        );
        let mut charts = BTreeMap::new();
        let (mut vertices, mut triangles, mut texels) = (0, 0, 0);
        for item in &it.items {
            ensure!(resident::identifier(&item.asset), "invalid item of a horse");
            let faces: usize = item.sections.iter().map(|s| s.triangles).sum();
            ensure!(
                faces == item.triangles && item.sections.iter().all(|s| s.triangles > 0),
                "the sections of {} do not add up",
                item.asset
            );
            vertices += item.vertices;
            triangles += item.triangles;
            let mesh = item.vertices * size_of::<Vertex>() + 12 * item.triangles;
            let hold = item.vertices * size_of::<Weights>();
            let mut files = vec![(&item.asset, "bin", mesh), (&item.asset, "hold", hold)];
            if let Some(tint) = &item.tint {
                ensure!(resident::identifier(tint), "invalid colours of a horse");
                files.push((tint, "tint", item.vertices * size_of::<Tint>()));
            }
            for (name, end, bytes) in files {
                let file = folder.join(format!("{name}.{end}"));
                let f = fs::metadata(&file);
                let f = f.with_context(|| format!("opening {}", file.display()))?;
                ensure!(f.len() == bytes as u64, "wrong size of {}", file.display());
            }
            for chart in item.charts().flatten() {
                if charts.contains_key(chart) {
                    continue;
                }
                ensure!(resident::identifier(chart), "invalid chart of a horse");
                let words = map_words(&folder.join(format!("{chart}.maps")))?;
                texels += (words - 2) / 3;
                capacity.map_words = next_map(capacity.map_words) + words;
                charts.insert(chart.clone(), words);
            }
        }
        ensure!(
            vertices <= VERTICES && triangles <= TRIANGLES && texels <= TEXELS,
            "a horse beyond his budget"
        );
        capacity.vertices += vertices;
        capacity.indices += 3 * triangles;
        Ok(Self {
            folder,
            size: it.size,
            items: it.items,
            charts,
        })
    }

    pub fn append(self, scene: &mut Scene) -> Result<()> {
        // Nobody asks how he walks on two legs.
        let walk: Walk = serde_json::from_str(r#"{ "stature": 0, "steps": [] }"#)?;
        let who = scene.actors.len();
        let mut actor = Actor {
            walk: Arc::new(walk),
            beast: Some(Arc::new(beasts::Build::pony(self.size)?)),
            pieces: vec![],
            rotation: Quat::IDENTITY,
            fights: false,
            flesh: false,
            items: self.items.iter().map(|it| it.asset.clone()).collect(),
            dress: (self.items.iter().enumerate())
                .filter(|(_, it)| it.worn)
                .map(|(bit, _)| 1 << bit)
                .sum(),
            wide: vec![0.; self.items.len()],
            strands: vec![],
            near: 0,
            bare: None,
        };
        let mut bases = BTreeMap::new();
        for (chart, words) in self.charts {
            let file = self.folder.join(format!("{chart}.maps"));
            let read = |maps: &mut Vec<u32>| bulk::read(maps, words, &file, 0);
            let at = resident::place_with(&mut scene.maps, read)?;
            bases.insert(chart, map_address(at)?);
        }
        for (bit, item) in self.items.into_iter().enumerate() {
            let file = |end: &str| self.folder.join(format!("{}.{end}", item.asset));
            let (start, first) = (scene.vertices.len(), scene.indices.len());
            let mesh = file("bin");
            let faces = size_of::<Vertex>() * item.vertices;
            bulk::read(&mut scene.vertices, item.vertices, &mesh, 0)?;
            bulk::read(&mut scene.indices, 3 * item.triangles, &mesh, faces)?;
            let mut hold: Vec<Weights> = vec![];
            bulk::read(&mut hold, item.vertices, &file("hold"), 0)?;
            ensure!(
                hold.iter().all(carried),
                "a corner of {} without a joint",
                item.asset
            );
            if item.asset == HELD {
                // It hangs from the bit and goes with the hands, not with the neck.
                let corners = scene.vertices[start..].iter();
                for (hold, v) in hold.iter_mut().zip(corners) {
                    *hold = beasts::rein::carries(v.position.truncate());
                }
            }
            if let Some(tint) = &item.tint {
                let file = self.folder.join(format!("{tint}.tint"));
                let mut tints: Vec<Tint> = vec![];
                bulk::read(&mut tints, item.vertices, &file, 0)?;
                for (v, tint) in scene.vertices[start..].iter_mut().zip(tints) {
                    dye(v, tint);
                }
            }
            bulk::each(&mut scene.indices[first..], |_, piece| {
                for i in piece {
                    ensure!(
                        (*i as usize) < item.vertices,
                        "a face of a horse in the air"
                    );
                    *i += start as u32;
                }
                Ok(())
            })?;
            let (mut at, mut end) = (first / 3, start as u32);
            for (index, (section, chart)) in item.sections.iter().zip(item.charts()).enumerate() {
                let ids = &scene.indices[3 * at..3 * (at + section.triangles)];
                let low = *ids.iter().min().context("an empty section")?;
                ensure!(low >= end, "sections of {} share a corner", item.asset);
                let done = end as usize;
                end = ids.iter().max().map_or(low, |id| id + 1);
                let base = chart.map(|chart| bases[chart]);
                bulk::each(&mut scene.vertices[done..end as usize], |_, piece| {
                    let mut corners = piece.iter_mut();
                    corners.try_for_each(|v| settle(v, self.size, base))
                })?;
                let name = format!("Beast | {who} | {} | {index}", item.asset);
                let mut part = Part::new(&name, at, section.triangles, Kind::Skinned);
                part.layer = Some(section.layer);
                part.actor = who;
                part.wear = Wear {
                    item: 1 << bit,
                    under: 0,
                };
                let own = &hold[low as usize - start..end as usize - start];
                actor.pieces.push(Piece {
                    sewn: vec![],
                    link: 1,
                    range: low..end,
                    wear: part.wear,
                    over: 0,
                    beneath: 0,
                    round: None,
                    deep: Default::default(),
                    region: Region::Body,
                    cloth: None,
                    lids: (0..).zip(own.iter().copied()).collect(),
                });
                scene.parts.push(part);
                at += section.triangles;
            }
            ensure!(
                end as usize == scene.vertices.len(),
                "{} has corners without a face",
                item.asset
            );
        }
        scene.actors.push(actor);
        if !scene.wind.is_empty() {
            scene.wind.resize(scene.vertices.len(), 0);
        }
        Ok(())
    }
}

/// It names joints that he has, and shares that add up.
fn carried(it: &Weights) -> bool {
    let shares = it.weight.map(u32::from);
    it.joint.iter().all(|&j| usize::from(j) < beasts::COUNT)
        && it.joint[3] == 0
        && shares[0] + shares[1] <= 65535
}

fn dye(v: &mut Vertex, tint: Tint) {
    let [r, g, b, rough] = tint.map(|t| f32::from(t) / 255.);
    v.color = Vec4::new(2. * r * r, 2. * g * g, 2. * b * b, v.color.w);
    v.position.w = rough;
}

/// Lay a corner down as the card keeps him, and find its chart.
fn settle(v: &mut Vertex, size: f32, base: Option<f32>) -> Result<()> {
    ensure!(
        v.position.is_finite()
            && v.normal.is_finite()
            && v.uv.is_finite()
            && v.color.w == 0.
            && matches!(v.uv.z, -1. | OWN_MAP),
        "invalid corner of a horse"
    );
    if v.uv.z == OWN_MAP {
        v.uv.z = base.context("a horse without his chart")?;
    }
    let lies = STORED.point(size * v.position.truncate());
    ensure!(
        lies.x.abs() < 1. && lies.y.abs() < 1. && (-1.0..3.).contains(&lies.z),
        "a horse too large for the card"
    );
    v.position = lies.extend(v.position.w);
    let n = STORED.rotation * v.normal.truncate();
    v.normal = Vec4::from((n, v.normal.w));
    Ok(())
}

const _: () = {
    let men = (super::FIGHTERS + resident::NEIGHBOURS) * 10_000_000 + resident::CROWDED;
    assert!((men + HERD * VERTICES) * crate::accel::CORNER < 1 << 32);
};

#[test]
fn a_part_of_what_he_wears_may_have_a_chart_of_its_own() {
    let item: Item = serde_json::from_str(
        r#"{ "asset": "saddle", "vertices": 9, "triangles": 3, "worn": false, "chart": "calfskin",
             "sections": [{ "layer": "wood", "triangles": 1, "chart": "ash" },
                          { "layer": "leather", "triangles": 2 }] }"#,
    )
    .unwrap();
    let charts: Vec<_> = item.charts().flatten().collect();
    assert_eq!(charts, ["ash", "calfskin"]);
}
