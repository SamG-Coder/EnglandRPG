//! The people of a review as the card has them in the picture, with the skin
//! and all that they wear. `{"trace": 1, "bodies": 4}` in a list keeps the
//! first man in every fourth picture while others of them are about to be kept,
//! and `tools/motion/strain.py` looks for places where he is stretched, pinched
//! or turned inside out. Clothes that he puts on later are not among them.
use crate::{
    nvidia::layers::Layer,
    people::{Actor, JOINTS, Piece, Wear, weights},
    renderer::Renderer,
    scene::Scene,
};
use anyhow::{Context, Result, ensure};
use glam::Vec3;
use serde_json::{Value, json};
use std::{
    fs::File,
    io::{BufWriter, Write},
    ops::Range,
    path::Path,
};

/// So many steps to a metre. A corner lies in the space of his own bones, at
/// most three metres from his feet.
const STEPS: f32 = 10_000.;

struct Figure {
    pieces: Vec<Shape>,
    /// How high his shoulder joints were fitted.
    shoulder: f32,
}

struct Shape {
    /// Which corners of the scene are its own.
    run: Range<u32>,
    wear: Wear,
    name: String,
    is_cloth: bool,
    /// Where it was fitted, its faces, and the joint that moves each corner
    /// the most.
    rest: Vec<Vec3>,
    faces: Vec<u32>,
    joints: Vec<u8>,
}

impl Shape {
    fn of(scene: &Scene, man: &Actor, piece: &Piece) -> Option<Self> {
        let own = &piece.range;
        // What lies deep under other clothes is a part of its own.
        let parts: Vec<_> = (scene.parts.iter())
            .filter(|part| !part.spare)
            .filter(|part| scene.corners(part).first().is_some_and(|i| own.contains(i)))
            .collect();
        let first = parts.first()?;
        if matches!(first.layer, Some(Layer::Hair | Layer::Eyes)) {
            return None;
        }
        let corners = &scene.vertices[own.start as usize..own.end as usize];
        let rest: Vec<_> = corners.iter().map(|v| v.position.truncate()).collect();
        let joint = |(i, at): (usize, &Vec3)| {
            let sleeve = piece.sewn.get(i).copied();
            let moved = weights(*at, &man.walk, piece.region, sleeve);
            let [a, b] = moved.weight.map(u32::from);
            let shares = [a, b, u32::from(u16::MAX).saturating_sub(a + b)];
            moved.joint[(0..3).max_by_key(|k| shares[*k]).unwrap_or(0)]
        };
        let faces = parts.iter().flat_map(|part| scene.corners(part));
        Some(Self {
            run: own.clone(),
            wear: piece.wear,
            name: first.name.clone(),
            is_cloth: piece.cloth.is_some(),
            faces: faces.map(|i| i - own.start).collect(),
            joints: rest.iter().enumerate().map(joint).collect(),
            rest,
        })
    }
}

impl Figure {
    fn of(scene: &Scene, man: &Actor) -> Self {
        let pieces = man.pieces.iter();
        Self {
            pieces: pieces.filter_map(|it| Shape::of(scene, man, it)).collect(),
            shoulder: man.walk.right_arm()[0].z,
        }
    }

    fn corners(&self) -> usize {
        self.pieces.iter().map(|it| it.rest.len()).sum()
    }

    fn about(&self) -> Value {
        let (mut corner, mut face) = (0, 0);
        let mut pieces = vec![];
        for it in &self.pieces {
            let [corners, faces] = [it.rest.len(), it.faces.len() / 3];
            pieces.push(json!({
                "name": it.name, "item": it.wear.item, "under": it.wear.under,
                "cloth": it.is_cloth, "corner": corner, "corners": corners,
                "face": face, "faces": faces,
            }));
            corner += corners;
            face += faces;
        }
        json!({"corners": corner, "faces": face, "shoulder": self.shoulder, "pieces": pieces})
    }

    /// Where he was fitted, his faces and the joints, for all pieces together.
    fn write(&self, out: &mut impl Write) -> Result<()> {
        for it in &self.pieces {
            out.write_all(bytemuck::cast_slice(&it.rest))?;
        }
        let mut first = 0;
        for it in &self.pieces {
            let faces: Vec<u32> = it.faces.iter().map(|i| i + first).collect();
            out.write_all(bytemuck::cast_slice(&faces))?;
            first += it.rest.len() as u32;
        }
        for it in &self.pieces {
            out.write_all(&it.joints)?;
        }
        Ok(())
    }
}

pub(in crate::viewer) struct Figures {
    every: u32,
    men: Vec<Figure>,
    /// The corners, and for each man his feet, the way he faces and his joints.
    out: Option<[BufWriter<File>; 2]>,
    rows: Vec<Value>,
}

impl Figures {
    /// Before the scene lets go of the shapes. Only a list that asks for it
    /// keeps them.
    pub fn wanted(scene: &Scene) -> Option<Self> {
        let list: Value = serde_json::from_str(&std::env::var("ENGLANDRPG_LIVE").ok()?).ok()?;
        let [every, men] = ["bodies", "trace"].map(|key| list[key].as_u64().unwrap_or(0));
        (every > 0 && men > 0).then(|| Self {
            every: every as u32,
            men: (scene.actors.iter().take(men as usize))
                .map(|man| Figure::of(scene, man))
                .collect(),
            out: None,
            rows: vec![],
        })
    }

    /// Behind a picture. One that is kept has to be among them.
    pub fn take(&mut self, r: &mut Renderer, dir: &Path, i: u32, kept: bool) -> Result<()> {
        if !kept && !i.is_multiple_of(self.every) {
            return Ok(());
        }
        let open = |name: &str| -> Result<BufWriter<File>> {
            let file = File::create(dir.join(name))?;
            Ok(BufWriter::with_capacity(1 << 20, file))
        };
        if self.out.is_none() {
            self.out = Some([open("figure.bin")?, open("figure-bones.bin")?]);
            // What lies in his chest would be most of it.
            for (man, dress) in self.men.iter_mut().zip(&r.place.pose().dress) {
                man.pieces.retain(|it| it.wear.shows(*dress));
            }
        }
        let [out, bones] = self.out.as_mut().context("a file")?;
        let pieces = self.men.iter().flat_map(|man| &man.pieces);
        let runs: Vec<_> = pieces.map(|it| it.run.clone()).collect();
        let corners = r.corners(&runs)?;
        let mut rest = &corners[..];
        let pose = r.place.pose();
        let mut wears = vec![];
        for (k, man) in self.men.iter().enumerate() {
            let own = rest.split_off(..man.corners()).context("too few corners")?;
            let near = |p: &Vec3| (*p * STEPS).round().to_array().map(|v| v as i16);
            let near: Vec<[i16; 3]> = own.iter().map(near).collect();
            out.write_all(bytemuck::cast_slice(&near))?;
            let frame = pose.actors.get(k).context("he is gone")?;
            let mut row = frame.root.to_array().to_vec();
            row.extend(frame.facing.unwrap_or_default().to_array());
            for joint in &frame.joints {
                row.extend(joint.rotation.to_array());
                row.extend(joint.offset.to_array());
            }
            bones.write_all(bytemuck::cast_slice(&row))?;
            wears.push(pose.dress.get(k).copied());
        }
        self.rows.push(json!({"picture": i, "wears": wears}));
        Ok(())
    }

    pub fn save(mut self, dir: &Path) -> Result<()> {
        ensure!(!self.rows.is_empty(), "no picture of the bodies");
        for out in self.out.iter_mut().flatten() {
            out.flush()?;
        }
        let mut shapes = BufWriter::new(File::create(dir.join("figure-rest.bin"))?);
        for man in &self.men {
            man.write(&mut shapes)?;
        }
        shapes.flush()?;
        let men: Vec<_> = self.men.iter().map(Figure::about).collect();
        let head = json!({
            "steps": STEPS, "joints": JOINTS, "men": men, "rows": self.rows,
        });
        Ok(std::fs::write(dir.join("figure.json"), head.to_string())?)
    }
}
