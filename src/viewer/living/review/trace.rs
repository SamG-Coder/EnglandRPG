//! What everybody does in each picture of a list, for `tools/motion/sheet.py`:
//! where the landmarks of their bodies are, how their bones are turned, and the
//! lens before them. `{"trace": 2}` in a list keeps it for the first two.
use crate::{
    people::{Frame, JOINTS, Walk, landmarks, landmarks::Landmark},
    scene::Camera,
};
use anyhow::Result;
use serde_json::json;
use std::{collections::BTreeMap, path::Path, sync::Arc};

pub(in crate::viewer) struct Trace {
    men: Vec<Vec<Landmark>>,
    /// For each picture the lens, and then for each man his landmarks and the
    /// turn of each of his joints.
    rows: Vec<f32>,
    count: usize,
    pictures: BTreeMap<String, usize>,
}

impl Trace {
    pub fn new<'a>(walks: impl Iterator<Item = &'a Arc<Walk>>) -> Self {
        Self {
            men: walks.map(|walk| walk.landmarks()).collect(),
            rows: vec![],
            count: 0,
            pictures: BTreeMap::new(),
        }
    }

    pub fn take(&mut self, lens: &Camera, frames: &[Frame]) {
        self.rows.extend(lens.eye.to_array());
        self.rows.extend(lens.forward.to_array());
        self.rows.push(lens.fov);
        for (marks, frame) in self.men.iter().zip(frames) {
            for at in landmarks::seen(marks, frame) {
                self.rows.extend(at.to_array());
            }
            for i in 0..JOINTS {
                self.rows.extend(frame.joint(i).rotation.to_array());
            }
        }
        self.count += 1;
    }

    /// The last picture is kept under this name.
    pub fn name(&mut self, name: &str) {
        self.pictures.insert(name.into(), self.count - 1);
    }

    pub fn save(&self, dir: &Path, hz: u32) -> Result<()> {
        let marks = self.men.iter().map(|marks| {
            let own = marks.iter().map(|it| json!([it.name, it.joint]));
            own.collect::<Vec<_>>()
        });
        let head = json!({
            "hz": hz, "pictures": self.pictures, "count": self.count, "joints": JOINTS,
            "marks": marks.collect::<Vec<_>>(),
        });
        std::fs::write(dir.join("trace.json"), head.to_string())?;
        std::fs::write(dir.join("trace.bin"), bytemuck::cast_slice(&self.rows))?;
        Ok(())
    }
}
