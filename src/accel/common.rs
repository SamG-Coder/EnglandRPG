//! The maps of a place on the card. Every two neighbours have many of them in
//! common: his own skin and clothes, the horses, bark, chalk and grass. Whole
//! pages of those go under the buffers of both places (gpu/shelf.rs). No
//! shader knows of that, for the numbers of a place stay its own.
use super::{Buffer, Staging, Usage};
use crate::gpu::{
    pages::{Land, PAGE, Stretch, between},
    shelf::Mark,
};
use anyhow::Result;
use std::{ops::Range, sync::Arc};

/// So many words fill a page.
const WORDS: usize = PAGE as usize / size_of::<u32>();

/// Words that somebody else may have as well, and all others.
#[derive(Debug, PartialEq)]
struct Cut {
    common: Vec<Range<usize>>,
    own: Vec<Range<usize>>,
}

impl Cut {
    /// The records lie one after the other among so many words. Those that
    /// are large begin with a page (`scene::next_record`).
    fn new(words: usize, records: &[Range<usize>]) -> Self {
        let whole = records.iter().map(|it| {
            let start = it.start.next_multiple_of(WORDS);
            start..(it.end / WORDS * WORDS).max(start)
        });
        let large = |it: &Range<usize>| it.len() >= crate::scene::LARGE / 2;
        let common: Vec<_> = whole.filter(large).collect();
        let own = between(words, &common);
        Self { common, own }
    }
}

/// Some of the words of two lists, one behind the other.
fn some<'a>(lists: [&'a [u32]; 2], of: &Range<usize>) -> [&'a [u32]; 2] {
    let [first, then] = lists;
    let seam = first.len();
    [
        &first[of.start.min(seam)..of.end.min(seam)],
        &then[of.start.max(seam) - seam..of.end.max(seam) - seam],
    ]
}

/// A mark for each of them. All cores make them together.
fn marks(lists: [&[u32]; 2], of: &[Range<usize>]) -> Vec<Mark> {
    let mut marks = vec![Mark::default(); of.len()];
    rayon_core::scope(|s| {
        for (mark, range) in marks.iter_mut().zip(of) {
            s.spawn(move |_| {
                let [first, then] = some(lists, range);
                let own = if then.is_empty() { first } else { then };
                *mark = Mark::of(bytemuck::cast_slice(own));
            });
        }
    });
    marks
}

/// The buffer with all maps, and the memory that lies under it.
pub(super) struct Maps {
    pub buffer: Arc<Buffer>,
    pub lands: Vec<Arc<Land>>,
    /// Bytes that another place had brought already.
    pub found: u64,
}

impl Maps {
    /// Two lists, one behind the other, with places for `all` words. No record
    /// lies in both.
    #[track_caller]
    pub fn upload(
        stage: &mut Staging<'_>,
        lists: [&[u32]; 2],
        records: &[Range<usize>],
        all: usize,
        extra: Usage,
    ) -> Result<Self> {
        let words = lists[0].len() + lists[1].len();
        if !stage.g.has_pages() {
            return Ok(Self {
                buffer: stage.upload_pair_open(lists, all, extra)?,
                lands: vec![],
                found: 0,
            });
        }
        let usage = Usage::STORAGE_BUFFER | Usage::TRANSFER_DST | extra;
        let bytes = 4 * all.max(words) as u64;
        let buffer = Arc::new(Buffer::paged(stage.g, bytes, 0, usage)?);
        let under = |it: &Range<usize>| Stretch {
            of: buffer.clone(),
            from: 4 * it.start as u64,
            bytes: 4 * it.len() as u64,
        };
        let cut = Cut::new(words, records);
        let mut lands = vec![];
        let mut found = 0;
        for (range, mark) in cut.common.iter().zip(marks(lists, &cut.common)) {
            let under = [under(range)];
            if let Some(land) = stage.g.shelf.find(mark) {
                land.lay(&under)?;
                found += under[0].bytes;
                lands.push(land);
                continue;
            }
            let land = Arc::new(Land::enough(&under)?);
            land.lay(&under)?;
            stage.place_both(some(lists, range), &buffer, under[0].from)?;
            stage.fresh.push((mark, land.clone()));
            lands.push(land);
        }
        let own: Vec<_> = cut.own.iter().map(under).collect();
        if !own.is_empty() {
            let land = Land::enough(&own)?;
            land.lay(&own)?;
            lands.push(Arc::new(land));
        }
        for (range, to) in cut.own.iter().zip(&own) {
            stage.place_both(some(lists, range), &buffer, to.from)?;
        }
        Ok(Self {
            buffer,
            lands,
            found,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        gpu::{Gpu, Queue, validation_errors},
        scene::LARGE,
    };

    #[test]
    fn whole_pages_of_large_records_are_common_and_nothing_is_left_out() {
        let one = |range: Range<usize>| vec![range];
        let large = 2 * WORDS..2 * WORDS + LARGE + 5;
        let small = large.end + 11..large.end + 100;
        let words = small.end + 7;
        let cut = Cut::new(words, &[3..90, large.clone(), small]);
        let end = 2 * WORDS + LARGE;
        assert_eq!(cut.common, one(2 * WORDS..end));
        assert_eq!(cut.own, [0..2 * WORDS, end..words]);
        // One that begins anywhere still has whole pages.
        let cut = Cut::new(4 * LARGE, &one(1..2 * LARGE));
        assert_eq!(cut.common, one(WORDS..2 * LARGE));
        assert_eq!(cut.own, [0..WORDS, 2 * LARGE..4 * LARGE]);
        assert_eq!(Cut::new(0, &[]).own, []);
        let lists = [&[1, 2, 3][..], &[4, 5][..]];
        assert_eq!(some(lists, &(1..3)), [&[2, 3][..], &[]]);
        assert_eq!(some(lists, &(2..4)), [&[3][..], &[4]]);
        assert_eq!(some(lists, &(4..5)), [&[][..], &[5]]);
    }

    /// Two places with a map in common. The first one goes, and the second
    /// one still has it.
    #[test]
    #[ignore = "requires Vulkan ray queries and validation"]
    fn what_two_places_have_in_common_lies_on_the_card_once() -> Result<()> {
        let g = Gpu::new(None, true, "")?;
        assert!(g.has_pages(), "this card has no such buffers");
        let mut q = Queue::new(&g)?;
        let held = |g: &Gpu| g.committed_bytes();
        let list = |seed: u32| (0..LARGE as u32).map(move |i| i.wrapping_mul(0x9e37_79b9) ^ seed);
        // The same record lies after another one, and in the other list.
        let one: Vec<_> = list(1).chain(list(2)).chain([7]).collect();
        let two: Vec<_> = list(3).chain(list(1)).collect();
        let records = [0..LARGE, LARGE..2 * LARGE];
        let bring = |q: &mut Queue, lists: [&[u32]; 2]| -> Result<Maps> {
            let mut stage = Staging::over_tray(&g, q)?;
            let maps = Maps::upload(&mut stage, lists, &records, 0, Usage::TRANSFER_SRC)?;
            stage.arrive()?;
            Ok(maps)
        };
        let before = held(&g);
        let first = bring(&mut q, [&one, &[]])?;
        let alone = held(&g) - before;
        assert_eq!(first.found, 0);
        let second = bring(&mut q, [&two[..LARGE], &two[LARGE..]])?;
        assert_eq!(second.found, 4 * LARGE as u64);
        assert_eq!(held(&g) - before - alone, 4 * LARGE as u64);
        drop(first);
        assert_eq!(held(&g) - before, 8 * LARGE as u64);
        let near = Buffer::new(&g, 8 * LARGE as u64, Usage::TRANSFER_DST, true)?;
        let cmd = q.begin()?;
        let all = ash::vk::BufferCopy::default().size(near.size);
        unsafe { (g.dev).cmd_copy_buffer(cmd, second.buffer.raw, near.raw, &[all]) };
        q.finish(None)?;
        assert!(near.read::<u32>()? == two);
        drop((second, near));
        assert_eq!(held(&g), before);
        // Nobody has it now, so it has to be brought again.
        assert_eq!(bring(&mut q, [&one, &[]])?.found, 0);
        drop((q, g));
        assert_eq!(validation_errors(), 0);
        Ok(())
    }
}
