//! The package: its list, its blocks, and the files that come of them.
use anyhow::{Context, Result, ensure};
use serde::Deserialize;
use sha2::{Digest, Sha256};
use std::{
    collections::HashMap,
    fs::{self, File},
    io::Write,
    os::windows::fs::FileExt,
    path::{Component, Path, PathBuf},
    sync::{
        Mutex,
        atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering::Relaxed},
    },
    thread,
    time::{Duration, SystemTime},
};

const VERSION: u32 = 1;

#[derive(Deserialize)]
struct List {
    version: u32,
    packs: Vec<String>,
    blocks: Vec<Block>,
    files: Vec<Entry>,
}

/// SHA-256, pack, first byte, packed bytes, unpacked bytes, kind, width.
#[derive(Deserialize)]
struct Block(String, usize, u64, usize, usize, u8, usize);

#[derive(Deserialize)]
pub struct Entry {
    path: String,
    pub size: u64,
    sha256: String,
    date: u64,
    blocks: Vec<Piece>,
}

#[derive(Deserialize, Clone, Copy)]
#[serde(untagged)]
enum Piece {
    Plain(usize),
    /// A block of whole numbers, and what has to be added to each of them.
    Raised(usize, u32),
}

pub struct Package {
    list: List,
    packs: Vec<File>,
}

fn hex(digest: impl AsRef<[u8]>) -> String {
    digest.as_ref().iter().map(|b| format!("{b:02x}")).collect()
}

/// Where a file goes. None may leave the folder.
fn inside(to: &Path, name: &str) -> Result<PathBuf> {
    let path = Path::new(name);
    let good = path.components().all(|c| matches!(c, Component::Normal(_)));
    ensure!(
        good && !name.is_empty() && !name.contains([':', '\\']),
        "{name} leads out of the folder"
    );
    Ok(to.join(path))
}

fn date(entry: &Entry) -> SystemTime {
    SystemTime::UNIX_EPOCH + Duration::from_nanos(entry.date)
}

/// The bytes of a block as they were before they were packed.
fn undo(kind: u8, width: usize, packed: Vec<u8>, size: usize) -> Result<Vec<u8>> {
    if kind == 0 {
        return Ok(packed);
    }
    let data = zstd::bulk::decompress(&packed, size)?;
    ensure!(data.len() == size, "another length");
    let width = if kind == 3 { 4 } else { width };
    if kind == 1 {
        return Ok(data);
    }
    ensure!(width > 0 && size.is_multiple_of(width), "another width");
    let rows = size / width;
    let mut out = vec![0; size];
    for (at, plane) in data.chunks_exact(rows.max(1)).enumerate() {
        let mut sum = 0u8;
        for (row, &byte) in plane.iter().enumerate() {
            sum = if kind == 2 {
                sum.wrapping_add(byte)
            } else {
                byte
            };
            out[row * width + at] = sum;
        }
    }
    if kind == 3 {
        let mut sum = 0u32;
        for four in out.chunks_exact_mut(4) {
            let fold = u32::from_le_bytes([four[0], four[1], four[2], four[3]]);
            sum = sum.wrapping_add((fold >> 1) ^ (fold & 1).wrapping_neg());
            four.copy_from_slice(&sum.to_le_bytes());
        }
    }
    Ok(out)
}

impl Package {
    pub fn open(from: &Path) -> Result<Self> {
        let list = from.join("list.json");
        let text = fs::read(&list)
            .with_context(|| format!("{} is missing. Keep all files together.", list.display()))?;
        let list: List = serde_json::from_slice(&text).context("list.json is damaged")?;
        ensure!(list.version == VERSION, "a package of another version");
        let packs = list.packs.iter().map(|name| {
            let path = inside(&from.join("store"), name)?;
            File::open(&path).with_context(|| format!("The file {} is missing.", path.display()))
        });
        let packs = packs.collect::<Result<_>>()?;
        Ok(Self { list, packs })
    }

    /// What is not there yet, or not with the right size and date.
    pub fn missing(&self, to: &Path) -> Vec<&Entry> {
        let there = |file: &Entry| {
            let meta = inside(to, &file.path).ok()?.metadata().ok()?;
            Some(meta.len() == file.size && meta.modified().ok()? == date(file))
        };
        let files = self.list.files.iter();
        files.filter(|file| there(file) != Some(true)).collect()
    }

    fn block(&self, number: usize) -> Result<Vec<u8>> {
        let row = self
            .list
            .blocks
            .get(number)
            .context("list.json is damaged")?;
        let Block(digest, pack, at, long, size, kind, width) = row;
        let name = self.list.packs.get(*pack).context("list.json is damaged")?;
        let mut packed = vec![0; *long];
        let mut read = 0;
        while read < packed.len() {
            let n = self.packs[*pack].seek_read(&mut packed[read..], at + read as u64)?;
            ensure!(n > 0, "{name} is too short. Fetch it again.");
            read += n;
        }
        // Only bytes with the right check sum go on.
        let data = undo(*kind, *width, packed, *size).ok();
        let whole = data.filter(|data| hex(Sha256::digest(data)) == *digest);
        whole.with_context(|| format!("{name} is damaged. Fetch it again."))
    }

    fn write(&self, file: &Entry, to: &Path, done: &AtomicU64, stop: &AtomicBool) -> Result<()> {
        let path = inside(to, &file.path)?;
        fs::create_dir_all(path.parent().context("no folder")?)?;
        let draft = path.with_added_extension("part");
        let mut out = File::create(&draft)?;
        let mut all = Sha256::new();
        for &piece in &file.blocks {
            if stop.load(Relaxed) {
                drop(out);
                fs::remove_file(&draft)?;
                return Ok(());
            }
            let data = match piece {
                Piece::Plain(number) => self.block(number)?,
                Piece::Raised(number, low) => {
                    let mut data = self.block(number)?;
                    for four in data.chunks_exact_mut(4) {
                        let n = u32::from_le_bytes([four[0], four[1], four[2], four[3]]);
                        four.copy_from_slice(&n.wrapping_add(low).to_le_bytes());
                    }
                    data
                }
            };
            all.update(&data);
            out.write_all(&data)?;
            done.fetch_add(data.len() as u64, Relaxed);
        }
        ensure!(
            hex(all.finalize()) == file.sha256,
            "{} is damaged",
            file.path
        );
        // The game knows some files by their dates.
        out.set_modified(date(file))?;
        drop(out);
        fs::rename(&draft, &path)?;
        Ok(())
    }

    /// Writes the files, several at once. `tell` hears how far it is and says
    /// whether to go on. False comes back if it did not want to.
    pub fn unpack(
        &self,
        files: &[&Entry],
        to: &Path,
        tell: impl Fn(&str, u64) -> bool,
    ) -> Result<bool> {
        let (next, done) = (AtomicUsize::new(0), AtomicU64::new(0));
        let (stop, failed) = (AtomicBool::new(false), Mutex::new(None));
        // Equal files are written once and have a second name.
        let mut first: HashMap<(&str, u64), &Entry> = HashMap::new();
        let (mut own, mut twins) = (Vec::new(), Vec::new());
        for &file in files {
            let key = (file.sha256.as_str(), file.date);
            match first.get(&key) {
                Some(twin) => twins.push((file, *twin)),
                None => {
                    first.insert(key, file);
                    own.push(file);
                }
            }
        }
        let threads = thread::available_parallelism()?.get().clamp(2, 8);
        thread::scope(|scope| {
            let work = || {
                while !stop.load(Relaxed) {
                    let Some(file) = own.get(next.fetch_add(1, Relaxed)) else {
                        break;
                    };
                    if let Err(reason) = self.write(file, to, &done, &stop) {
                        stop.store(true, Relaxed);
                        failed.lock().unwrap().get_or_insert(reason);
                    }
                }
            };
            let all: Vec<_> = (0..threads).map(|_| scope.spawn(work)).collect();
            while !all.iter().all(|one| one.is_finished()) {
                let at = next.load(Relaxed).min(own.len().max(1) - 1);
                let name = own.get(at).map_or("", |file| &file.path);
                if !tell(name, done.load(Relaxed)) {
                    stop.store(true, Relaxed);
                }
                thread::sleep(Duration::from_millis(100));
            }
        });
        if let Some(reason) = failed.into_inner().unwrap() {
            return Err(reason);
        }
        if stop.into_inner() {
            return Ok(false);
        }
        for (file, twin) in twins {
            let (path, twin) = (inside(to, &file.path)?, inside(to, &twin.path)?);
            fs::create_dir_all(path.parent().context("no folder")?)?;
            if path.exists() {
                fs::remove_file(&path)?;
            }
            if fs::hard_link(&twin, &path).is_err() {
                fs::copy(&twin, &path)?;
                File::options()
                    .write(true)
                    .open(&path)?
                    .set_modified(date(file))?;
            }
        }
        Ok(true)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn nothing_leaves_the_folder() {
        for name in ["../a", "/a", "C:/a", "a\\b", "", "a/../../b"] {
            assert!(inside(Path::new("here"), name).is_err(), "{name}");
        }
        assert!(inside(Path::new("here"), "places/york/york.bin").is_ok());
    }

    #[test]
    fn rows_and_steps_come_back() {
        let packed = |data: &[u8]| zstd::bulk::compress(data, 3).unwrap();
        // Two rows of three bytes: 1 2 3 and 5 5 5. First bytes 1, +4, and so on.
        let rows = undo(2, 3, packed(&[1, 4, 2, 3, 3, 2]), 6).unwrap();
        assert_eq!(rows, [1, 2, 3, 5, 5, 5]);
        // 7, then one less, then three more: folded 14, 1, 6.
        let planes = [14, 1, 6, 0, 0, 0, 0, 0, 0, 0, 0, 0];
        let steps = undo(3, 1, packed(&planes), 12).unwrap();
        let steps: Vec<u32> = steps
            .chunks_exact(4)
            .map(|f| u32::from_le_bytes(f.try_into().unwrap()))
            .collect();
        assert_eq!(steps, [7, 6, 9]);
    }
}
