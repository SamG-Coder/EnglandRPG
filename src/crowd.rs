//! The people of a crowd as they look from near by, all in one file. It holds
//! them in the very form that the card keeps, so nothing is left to do for
//! them but to read some bytes and to lay them down. A place that has such a
//! file loads its people in their far form alone, and brings the others while
//! he plays (accel/crowd.rs). Whoever is missing in the file, or has changed
//! since it was made, is loaded in both forms as before.
use crate::{bulk, nvidia::layers::Layer};
use anyhow::{Context, Result, ensure};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    collections::HashMap,
    fs::{self, File},
    io::{Read, Seek, SeekFrom},
    path::{Path, PathBuf},
    time::UNIX_EPOCH,
};

pub(crate) mod pack;

/// The file lies beside the cast of its place and has its name.
pub(crate) const EXTENSION: &str = "crowd";

/// Whatever comes and goes in a buffer of the card begins at a multiple of so
/// many elements. Four bytes each fill one page of its memory then.
pub(crate) const GRAIN: u32 = 1 << 14;

/// Another way to keep them needs another number.
const VERSION: u32 = 1;
const MARK: [u8; 8] = *b"ERPGNEAR";
/// The mark, where the list begins and how long it is.
const HEAD: usize = 24;

#[derive(Default, Serialize, Deserialize)]
struct Index {
    version: u32,
    forms: Vec<Form>,
    sheets: Vec<Sheet>,
}

/// One body with all that is worn on it. Several people can have the same.
#[derive(Clone, Default, Serialize, Deserialize)]
pub(crate) struct Form {
    key: String,
    pub parts: Vec<Shape>,
    pub sizes: Sizes,
    pub maps: Vec<Map>,
    at: u64,
}

/// How much there is of it.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub(crate) struct Sizes {
    pub corners: u32,
    pub faces: u32,
    /// Of hair, and the pieces from one ring to the next.
    pub rings: u32,
    pub pieces: u32,
}

/// Where the looks of a form find their colours.
#[derive(Clone, PartialEq, Serialize, Deserialize)]
pub(crate) enum Map {
    /// The place has it for good, for the far form needs all of it. It lies
    /// under this name beside his other things.
    Stays(String),
    /// It comes and goes as well. The far form makes do with a smaller copy.
    Lent { name: String, sheet: usize },
}

/// One surface. All of it follows his joints.
#[derive(Clone, Serialize, Deserialize)]
pub(crate) struct Shape {
    pub name: String,
    pub layer: Layer,
    /// The number of the item that it belongs to.
    pub item: u32,
    /// The items under a girdle.
    pub over: u32,
    pub hair: bool,
    /// Its faces and its corners, or its pieces and its rings.
    pub faces: [u32; 2],
    pub points: [u32; 2],
}

/// A large map with all smaller ones that a picture needs.
#[derive(Clone, Serialize, Deserialize)]
pub(crate) struct Sheet {
    digest: String,
    pub size: [u32; 2],
    pub planes: usize,
    /// Where each smaller one begins among the words of the sheet.
    pub levels: Vec<u32>,
    pub words: usize,
    /// The copy for the far form is one of them.
    pub small: usize,
    at: u64,
}

impl Sheet {
    fn side(&self, level: usize) -> [usize; 2] {
        self.size.map(|n| (n as usize >> level).max(1))
    }

    /// How many words the copy for the far form takes.
    pub fn small_words(&self) -> usize {
        let [w, h] = self.side(self.small);
        2 + self.planes * w * h
    }
}

/// What the card keeps for each corner, face, ring and piece, in bytes.
pub(crate) const LOOK: usize = 24;
pub(crate) const BOUND: usize = 20;
pub(crate) const PLACE: usize = 16;
pub(crate) const FACE: usize = 12;
pub(crate) const REST: usize = 16;
pub(crate) const BINDING: usize = 8;
pub(crate) const SHADE: usize = 4;
pub(crate) const MIDDLE: usize = 12;
pub(crate) const PIECE: usize = 4;

/// What a form consists of, in the order of the file.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) enum Kind {
    Looks,
    Bounds,
    Places,
    Faces,
    Rests,
    Bindings,
    Shades,
    Middles,
    Pieces,
}

impl Kind {
    const ALL: [Self; 9] = [
        Self::Looks,
        Self::Bounds,
        Self::Places,
        Self::Faces,
        Self::Rests,
        Self::Bindings,
        Self::Shades,
        Self::Middles,
        Self::Pieces,
    ];

    /// How large one of them is.
    pub fn bytes(self) -> usize {
        match self {
            Self::Looks => LOOK,
            Self::Bounds => BOUND,
            Self::Places => PLACE,
            Self::Faces => FACE,
            Self::Rests => REST,
            Self::Bindings => BINDING,
            Self::Shades => SHADE,
            Self::Middles => MIDDLE,
            Self::Pieces => PIECE,
        }
    }
}

impl Sizes {
    /// The bytes of each kind.
    pub fn runs(&self) -> [(Kind, usize); 9] {
        Kind::ALL.map(|kind| {
            let count = match kind {
                Kind::Looks | Kind::Bounds | Kind::Places => self.corners,
                Kind::Faces => self.faces,
                Kind::Rests | Kind::Bindings | Kind::Shades | Kind::Middles => self.rings,
                Kind::Pieces => self.pieces,
            };
            (kind, count as usize * kind.bytes())
        })
    }

    pub fn bytes(&self) -> usize {
        self.runs().iter().map(|run| run.1).sum()
    }
}

/// The file, of which only the list lies in main memory.
pub(crate) struct Book {
    path: PathBuf,
    index: Index,
    known: HashMap<String, usize>,
}

impl Book {
    pub fn open(path: &Path) -> Result<Self> {
        let read = || -> Result<Index> {
            let mut file = File::open(path)?;
            let mut head = [0; HEAD];
            file.read_exact(&mut head)?;
            let [at, bytes] = [8, 16].map(|k| bytemuck::pod_read_unaligned::<u64>(&head[k..k + 8]));
            ensure!(head[..8] == MARK, "not a file with people");
            ensure!(
                at.checked_add(bytes) == Some(file.metadata()?.len()) && bytes < 1 << 26,
                "it has been cut short"
            );
            file.seek(SeekFrom::Start(at))?;
            let mut list = vec![0; bytes as usize];
            file.read_exact(&mut list)?;
            let index: Index = serde_json::from_slice(&list)?;
            ensure!(index.version == VERSION, "made by another version");
            let lent = |map: &Map| match map {
                Map::Lent { sheet, .. } => *sheet < index.sheets.len(),
                Map::Stays(_) => true,
            };
            ensure!(
                index.forms.iter().all(|form| {
                    form.maps.iter().all(lent) && form.at + form.sizes.bytes() as u64 <= at
                }) && (index.sheets.iter()).all(|s| s.at + 4 * s.words as u64 <= at),
                "it leads nowhere"
            );
            Ok(index)
        };
        let index = read().with_context(|| format!("opening {}", path.display()))?;
        let keys = index.forms.iter().map(|form| form.key.clone());
        Ok(Self {
            path: path.to_owned(),
            known: keys.zip(0..).collect(),
            index,
        })
    }

    /// The form of whoever is described like this, if he has not changed.
    pub fn find(&self, folder: &Path, manifest: &[u8], files: &[String]) -> Result<Option<usize>> {
        Ok(self.known.get(&key(folder, manifest, files)?).copied())
    }

    pub fn form(&self, number: usize) -> &Form {
        &self.index.forms[number]
    }

    pub fn sheet(&self, number: usize) -> &Sheet {
        &self.index.sheets[number]
    }

    /// Everything of a form.
    pub fn read_form(&self, number: usize, into: &mut Vec<u8>) -> Result<()> {
        let form = self.form(number);
        into.clear();
        bulk::read(into, form.sizes.bytes(), &self.path, form.at as usize)
    }

    /// A map with all smaller ones.
    pub fn read_sheet(&self, number: usize, into: &mut Vec<u32>) -> Result<()> {
        let sheet = self.sheet(number);
        into.clear();
        bulk::read(into, sheet.words, &self.path, sheet.at as usize)
    }

    /// Put the copy for the far form behind other maps.
    pub fn read_small(&self, number: usize, into: &mut Vec<u32>) -> Result<()> {
        let sheet = self.sheet(number);
        let first = sheet.at as usize + 4 * sheet.levels[sheet.small - 1] as usize;
        let head = into.len();
        bulk::read(into, sheet.small_words(), &self.path, first)?;
        if sheet.planes == 2 {
            into[head] |= crate::scene::fold::FOLDED;
        }
        Ok(())
    }
}

/// Tells one body from all others and from its own earlier versions. What the
/// maker of people writes anew has another date.
fn key(folder: &Path, manifest: &[u8], files: &[String]) -> Result<String> {
    let mut digest = Sha256::new();
    digest.update(VERSION.to_le_bytes());
    digest.update(manifest);
    for name in files {
        let path = folder.join(name);
        let about = fs::metadata(&path).with_context(|| format!("opening {}", path.display()))?;
        let date = about.modified()?.duration_since(UNIX_EPOCH)?;
        digest.update(name.as_bytes());
        digest.update(about.len().to_le_bytes());
        digest.update(date.as_nanos().to_le_bytes());
    }
    Ok(digest
        .finalize()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect())
}

#[cfg(test)]
mod tests;
