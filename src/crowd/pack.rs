//! Make the file of a crowd. Everybody is fitted alone, as a scene would do
//! it, and what the card gets of his near form is written down.
use super::{Form, HEAD, Index, MARK, Map, Shape, Sheet, Sizes, VERSION, key};
use crate::{
    accel,
    nvidia::layers::Layer,
    scene::{self, fold, resident},
};
use anyhow::{Context, Result, ensure};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeSet,
    fs::{self, File},
    io::{Seek, SeekFrom, Write},
    path::{Path, PathBuf},
};

/// Only maps with more texels than this come and go.
const LARGE: usize = 1 << 20;
/// Which of the smaller maps the far form gets. On a face of his size at the
/// distance where he takes that form a texel of it is still no wider than what
/// one ray covers.
const SMALL: usize = 2;
/// Where the parts of the file begin.
const ALIGN: u64 = 4096;

pub(super) struct Writer {
    file: File,
    end: u64,
    index: Index,
}

impl Writer {
    pub fn new(path: &Path) -> Result<Self> {
        let mut file = File::create(path)?;
        file.write_all(&[0; HEAD])?;
        Ok(Self {
            file,
            end: HEAD as u64,
            index: Index {
                version: VERSION,
                ..Default::default()
            },
        })
    }

    /// Write this behind all else. Returns where it lies.
    fn add(&mut self, bytes: &[u8]) -> Result<u64> {
        let at = self.end.next_multiple_of(ALIGN);
        self.file.seek(SeekFrom::Start(at))?;
        self.file.write_all(bytes)?;
        self.end = at + bytes.len() as u64;
        Ok(at)
    }

    /// A map that is large enough, with all smaller ones. Equal ones are kept
    /// once.
    pub fn sheet(&mut self, record: &[u32], woven: bool) -> Result<Option<usize>> {
        let (w, h, _) = fold::shape(record);
        if w * h < LARGE {
            return Ok(None);
        }
        let mut digest = Sha256::new();
        digest.update([u8::from(woven)]);
        digest.update(bytemuck::cast_slice::<u32, u8>(record));
        let digest: String = (digest.finalize().iter())
            .map(|b| format!("{b:02x}"))
            .collect();
        if let Some(known) = self.index.sheets.iter().position(|s| s.digest == digest) {
            return Ok(Some(known));
        }
        let Some((words, levels)) = scene::surface_table::ready(record, woven)? else {
            return Ok(None);
        };
        ensure!(levels.len() >= SMALL, "a large map without smaller ones");
        let at = self.add(bytemuck::cast_slice(&words))?;
        self.index.sheets.push(Sheet {
            digest,
            size: [w as u32, h as u32],
            planes: fold::shape(&words).2,
            levels,
            words: words.len(),
            small: SMALL,
            at,
        });
        Ok(Some(self.index.sheets.len() - 1))
    }

    fn form(&mut self, manifest: &Path) -> Result<()> {
        let text = fs::read(manifest)?;
        let folder = manifest.parent().context("a body without a folder")?;
        let Some(alone) = resident::alone(manifest)? else {
            return Ok(());
        };
        let key = key(folder, &text, &alone.files)?;
        if self.index.forms.iter().any(|form| form.key == key) {
            return Ok(());
        }
        let s = &alone.scene;
        let cloth = |layer| matches!(layer, Some(Layer::Linen | Layer::Wool | Layer::Leather));
        let woven = s.parts.iter().filter(|p| cloth(p.layer));
        let woven = woven.flat_map(|p| &s.indices[3 * p.first as usize..][..3 * p.count as usize]);
        let woven: BTreeSet<_> = woven
            .map(|&id| s.vertices[id as usize].uv.z)
            .filter(|&z| z >= 0.)
            .map(|z| z as usize)
            .collect();
        let mut maps = vec![];
        for (name, at) in &alone.maps {
            let (w, h, planes) = fold::shape(&s.maps[*at..]);
            let record = &s.maps[*at..][..2 + planes * w * h];
            maps.push(match self.sheet(record, woven.contains(at))? {
                Some(sheet) => Map::Lent {
                    name: name.clone(),
                    sheet,
                },
                None => Map::Stays(name.clone()),
            });
        }
        let number = |address| alone.maps.iter().position(|map| map.1 == address);
        let ready = accel::crowd::ready(s, number)?;
        self.keep(key, ready.parts, ready.sizes, maps, &ready.bytes)
    }

    pub fn keep(
        &mut self,
        key: String,
        parts: Vec<Shape>,
        sizes: Sizes,
        maps: Vec<Map>,
        bytes: &[u8],
    ) -> Result<()> {
        let at = self.add(bytes)?;
        self.index.forms.push(Form {
            key,
            parts,
            sizes,
            maps,
            at,
        });
        Ok(())
    }

    pub fn close(mut self) -> Result<Index> {
        let list = serde_json::to_vec(&self.index)?;
        let at = self.add(&list)?;
        self.file.seek(SeekFrom::Start(0))?;
        self.file.write_all(&MARK)?;
        self.file
            .write_all(bytemuck::cast_slice(&[at, list.len() as u64]))?;
        self.file.sync_all()?;
        Ok(self.index)
    }
}

/// Write down everybody of these who has two forms. Without any of them there
/// is no file.
pub(crate) fn pack(bodies: &[PathBuf], to: &Path) -> Result<()> {
    let draft = to.with_extension("draft");
    let write = || -> Result<Index> {
        let mut writer = Writer::new(&draft)?;
        for body in bodies.iter().collect::<BTreeSet<_>>() {
            (writer.form(body)).with_context(|| format!("packing {}", body.display()))?;
        }
        writer.close()
    };
    match write() {
        Ok(index) if !index.forms.is_empty() => {
            let [forms, sheets] = [index.forms.len(), index.sheets.len()];
            println!("{forms} forms and {sheets} maps in {}", to.display());
            Ok(fs::rename(draft, to)?)
        }
        done => {
            fs::remove_file(draft)?;
            done.map(|_| println!("Nobody here has two forms."))
        }
    }
}
