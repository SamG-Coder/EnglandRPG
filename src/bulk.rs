//! The village is a few very long arrays. All cores read and check them
//! together, each core one piece at a time.
use anyhow::{Context, Result};
use bytemuck::Pod;
use std::{
    fs::File,
    io::{Read, Seek, SeekFrom},
    mem::MaybeUninit,
    path::Path,
};

/// Entries in one piece. Beside it the cost of handing it over is nothing.
const PIECE: usize = 1 << 17;

/// Give every piece to `work`, with the number of its first entry.
pub(crate) fn each<T: Send>(
    all: &mut [T],
    work: impl Fn(usize, &mut [T]) -> Result<()> + Sync,
) -> Result<()> {
    fn split<T: Send>(
        first: usize,
        all: &mut [T],
        work: &(impl Fn(usize, &mut [T]) -> Result<()> + Sync),
    ) -> Result<()> {
        if all.len() <= PIECE {
            return work(first, all);
        }
        let half = (all.len() / 2).next_multiple_of(PIECE);
        let (a, b) = all.split_at_mut(half);
        let (a, b) = rayon_core::join(|| split(first, a, work), || split(first + half, b, work));
        a.and(b)
    }
    split(0, all, &work)
}

/// The same for a look at them.
pub(crate) fn check<T: Sync>(
    all: &[T],
    work: impl Fn(usize, &[T]) -> Result<()> + Sync,
) -> Result<()> {
    fn split<T: Sync>(
        first: usize,
        all: &[T],
        work: &(impl Fn(usize, &[T]) -> Result<()> + Sync),
    ) -> Result<()> {
        if all.len() <= PIECE {
            return work(first, all);
        }
        let half = (all.len() / 2).next_multiple_of(PIECE);
        let (a, b) = all.split_at(half);
        let (a, b) = rayon_core::join(|| split(first, a, work), || split(first + half, b, work));
        a.and(b)
    }
    split(0, all, &work)
}

/// Read `len` entries from this place in a file and put them behind those
/// that are already there.
pub(crate) fn read<T: Pod + Send>(
    all: &mut Vec<T>,
    len: usize,
    path: &Path,
    from: usize,
) -> Result<()> {
    all.try_reserve_exact(len)?;
    // Windows lets nobody else read through a file that is being read, so
    // every piece opens its own.
    each(&mut all.spare_capacity_mut()[..len], |first, room| {
        room.fill(MaybeUninit::zeroed());
        // SAFETY: all of it has just been written, and any bits are a `T`.
        let room = unsafe { room.assume_init_mut() };
        let mut file = File::open(path)?;
        file.seek(SeekFrom::Start((from + first * size_of::<T>()) as u64))?;
        file.read_exact(bytemuck::cast_slice_mut(room))?;
        Ok(())
    })
    .with_context(|| format!("reading {}", path.display()))?;
    // SAFETY: every piece of that room has been filled.
    unsafe { all.set_len(all.len() + len) };
    Ok(())
}

/// A few bytes from all over a file, to tell it from others of its length.
pub(crate) fn glance(path: &Path) -> Result<Vec<u8>> {
    // Some of them differ in no more than a cheek.
    const PLACES: u64 = 48;
    const BYTES: usize = 1024;
    let mut file = File::open(path).with_context(|| format!("opening {}", path.display()))?;
    let len = file.metadata()?.len();
    let mut all = Vec::with_capacity(PLACES as usize * BYTES);
    for place in 0..PLACES {
        file.seek(SeekFrom::Start(len * (2 * place + 1) / (2 * PLACES)))?;
        (&mut file).take(BYTES as u64).read_to_end(&mut all)?;
    }
    Ok(all)
}

#[cfg(test)]
mod tests {
    use super::*;
    use anyhow::ensure;

    #[test]
    fn every_entry_is_read_once_and_keeps_its_place() {
        let path = std::env::temp_dir().join(format!("englandrpg-bulk-{}", std::process::id()));
        let count = 3 * PIECE + 5;
        let words: Vec<u32> = (0..count as u32).collect();
        std::fs::write(&path, bytemuck::cast_slice(&words)).unwrap();
        let mut all = vec![7_u32, 8];
        read(&mut all, count - 3, &path, 12).unwrap();
        assert_eq!(all[..2], [7, 8]);
        assert_eq!(all[2..], words[3..]);
        // A file that ends too early leaves what was there.
        assert!(read(&mut all, count, &path, 12).is_err());
        assert_eq!(all.len(), count - 1);
        std::fs::remove_file(path).unwrap();
    }

    #[test]
    fn every_piece_knows_where_it_begins_and_can_object() {
        for count in [0, 1, PIECE, PIECE + 1, 2 * PIECE, 5 * PIECE - 1] {
            let mut all = vec![0; count];
            each(&mut all, |first, piece| {
                assert!(piece.len() <= PIECE);
                piece
                    .iter_mut()
                    .enumerate()
                    .for_each(|(k, v)| *v += first + k + 1);
                Ok(())
            })
            .unwrap();
            assert!(all.iter().enumerate().all(|(k, v)| *v == k + 1));
            let odd = |bad: usize| {
                check(&all, |_, piece| {
                    ensure!(!piece.contains(&bad), "found it");
                    Ok(())
                })
            };
            assert!(odd(0).is_ok());
            assert_eq!(odd(count).is_err(), count > 0);
        }
    }
}
