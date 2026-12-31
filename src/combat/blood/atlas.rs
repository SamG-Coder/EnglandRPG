//! Fixed pool of small bricks shared by bodies, blades and ground, found on
//! the graphics card through one open-addressed table. Only bricks that
//! changed cross the bus, and only so many of them per picture.
use crate::scene::{AT_FIRST, ROOMS, Rooms};
use bytemuck::{Pod, Zeroable};
use glam::Vec4;
use std::{
    cell::RefCell,
    collections::VecDeque,
    sync::{Arc, Mutex},
};

/// Bricks for bodies, blades and ground. A full class stops growing. It can
/// never take the space of another class. Somebody with three or four deep
/// wounds takes 500 to 1600 of them.
pub(super) const BODIES: usize = 16384;
pub(super) const BLADES: usize = 2048;
pub(super) const GROUND: usize = 1280;
pub(super) const PAGES: usize = BODIES + BLADES + GROUND;
/// Words per brick. Eight voxels a side, or two words on 16 by 16 ground.
pub(super) const WORDS: usize = 512;
/// Table slots. Under half full even when every brick is taken.
pub(super) const SLOTS: usize = 65536;
/// Longest walk through the table. contact.glsl gives up at the same length.
const REACH: usize = 24;
/// Surfaces that blood can lie on. The last one is the ground.
pub(super) const RECEIVERS: usize = 256;
/// Open wounds of one body that the shaders can read.
pub(super) const CUTS: usize = 8;
/// Seconds after which the clock of the picture starts again. Every page is
/// sent again long before a stain could look younger than it is.
pub(super) const ROUND: f32 = 1024.;
const RENEW: f32 = 100.;
/// Age beyond which nothing changes any more.
const OLD: f32 = 900.;
/// Bricks sent per picture at most. More changes wait for the next one, and
/// slow ones, such as cloth that goes on soaking, only get a part of it.
const SEND: usize = 128;
const SLOW: usize = 32;
const NONE: u16 = u16::MAX;

/// Bounds of what is stained, so a clean surface is refused by one test.
#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq, Pod, Zeroable)]
pub(super) struct Head {
    /// Lower corner and voxels per metre, then upper corner and capacity.
    pub receivers: [[Vec4; 2]; RECEIVERS],
    /// So many rows for the body in each room, those in use first. Entry, and
    /// one, or zero for an unused row. Direction and length of the opening.
    /// Direction inward and depth. Last, how full of blood it is from zero to
    /// one, its age, and microlitres per second.
    pub cuts: [[Vec4; 4]; CUTS * ROOMS],
}

impl Head {
    /// One for anybody or his blade, and two for the ground.
    fn stained(&self) -> u32 {
        let used = |[lo, hi]: &[Vec4; 2]| lo.x <= hi.x;
        let (ground, others) = self.receivers.split_last().expect("there is a ground");
        u32::from(others.iter().any(used)) | u32::from(used(ground)) << 1
    }
}

impl Default for Head {
    fn default() -> Self {
        Self {
            receivers: [[Vec4::splat(1e9), Vec4::splat(-1e9)]; RECEIVERS],
            cuts: [[Vec4::ZERO; 4]; CUTS * ROOMS],
        }
    }
}

/// What changed since the renderer last looked.
pub(super) struct Mail {
    pub clear: bool,
    /// Whose blood lies in which room.
    pub rooms: Rooms,
    pub head: Head,
    /// Seconds of the encounter within one round of the clock.
    pub now: f32,
    pub entries: Vec<(u32, [u32; 2])>,
    pub pages: Vec<Page>,
}

/// The number of a brick, the note on it, and its words.
pub(super) type Page = (u32, u32, [u32; WORDS]);

impl Default for Mail {
    fn default() -> Self {
        Self {
            clear: false,
            rooms: AT_FIRST,
            head: Head::default(),
            now: 0.,
            entries: vec![],
            pages: vec![],
        }
    }
}

impl Mail {
    /// Add later changes and leave them empty. A page that still waits for
    /// the renderer is replaced, so an idle box cannot grow.
    fn add(&mut self, new: &mut Self) {
        if std::mem::take(&mut new.clear) {
            self.clear = true;
            self.entries.clear();
            self.pages.clear();
        }
        (self.head, self.now, self.rooms) = (new.head, new.now, new.rooms);
        if self.pages.is_empty() {
            std::mem::swap(&mut self.pages, &mut new.pages);
        }
        for page in new.pages.drain(..) {
            match self.pages.iter_mut().find(|p| p.0 == page.0) {
                Some(old) => *old = page,
                None => self.pages.push(page),
            }
        }
        self.entries.append(&mut new.entries);
        // Nobody has looked for a long time. Keep the last of each row.
        if self.entries.len() > SLOTS {
            let mut rows = std::collections::BTreeMap::new();
            rows.extend(self.entries.drain(..));
            self.entries.extend(rows);
        }
    }
}

/// Handle carried by each pose. A skipped picture loses nothing, because the
/// changes stay in the box until the renderer collects them.
#[derive(Clone, Default)]
pub(crate) struct Marks(Arc<Mutex<Mail>>);

const TABLE_AT: usize = size_of::<Head>();
const NOTES_AT: usize = TABLE_AT + SLOTS * 8;
const PAGES_AT: usize = NOTES_AT + PAGES * 4;

impl Marks {
    /// Bounds, table, notes and pages, one after the other as in contact.glsl.
    pub(crate) const BYTES: usize = PAGES_AT + PAGES * WORDS * 4;

    pub(super) fn with<T>(&self, f: impl FnOnce(&mut Mail) -> T) -> T {
        f(&mut self.0.lock().unwrap())
    }

    /// Hand over what has changed since the last time.
    pub(super) fn post(&self, new: &mut Mail) {
        self.with(|m| m.add(new));
    }

    /// Contents of the storage before anyone has bled.
    pub(crate) fn blank(write: &mut dyn FnMut(usize, &[u8])) {
        write(0, bytemuck::bytes_of(&Head::default()));
        write(TABLE_AT, &[0; SLOTS * 8]);
    }

    /// Pass on every change as bytes for an offset in the storage. Returns
    /// what carries blood, as `Head::stained`, the time, and who has which
    /// room.
    pub(crate) fn deliver(&self, write: &mut dyn FnMut(usize, &[u8])) -> (u32, f32, Rooms) {
        self.with(|m| {
            if std::mem::take(&mut m.clear) {
                write(TABLE_AT, &[0; SLOTS * 8]);
            }
            for (page, note, words) in m.pages.drain(..) {
                let page = page as usize;
                write(PAGES_AT + page * WORDS * 4, bytemuck::cast_slice(&words));
                write(NOTES_AT + page * 4, bytemuck::bytes_of(&note));
            }
            for (slot, row) in m.entries.drain(..) {
                write(TABLE_AT + slot as usize * 8, bytemuck::cast_slice(&row));
            }
            write(0, bytemuck::bytes_of(&m.head));
            (m.head.stained(), m.now, m.rooms)
        })
    }
}

impl std::fmt::Debug for Marks {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str("Marks")
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) enum Owner {
    Brick { coat: u8, brick: u32 },
    Tile(u16),
}

/// Whether and how a page waits to be sent.
#[derive(Clone, Copy, Default, PartialEq)]
enum Listed {
    #[default]
    No,
    Slow,
    Soon,
}

#[derive(Default)]
struct Queue {
    soon: VecDeque<u16>,
    slow: VecDeque<u16>,
    listed: Vec<Listed>,
    /// Pages that nobody can see. Their changes are never urgent.
    hidden: Vec<bool>,
    entries: Vec<u32>,
    clear: bool,
}

impl Queue {
    /// The next page of one kind. A page that has moved to the other queue
    /// since it was listed here is passed over.
    fn next(&mut self, kind: Listed) -> Option<u16> {
        loop {
            let page = match kind {
                Listed::Soon => self.soon.pop_front()?,
                _ => self.slow.pop_front()?,
            };
            let listed = &mut self.listed[page as usize];
            if *listed == kind {
                *listed = Listed::No;
                return Some(page);
            }
        }
    }

    fn list(&mut self, page: u16, kind: Listed) {
        let kind = if self.hidden[page as usize] {
            Listed::Slow
        } else {
            kind
        };
        let listed = &mut self.listed[page as usize];
        match (*listed, kind) {
            (Listed::Soon, _) | (Listed::Slow, Listed::Slow) => return,
            (_, Listed::Soon) => self.soon.push_back(page),
            _ => self.slow.push_back(page),
        }
        *listed = kind;
    }
}

/// The surface above 28 bits for the place on it.
pub(super) type Key = u64;

pub(super) struct Atlas {
    /// The lower half of a key, then the page and above it the upper half.
    table: Vec<[u32; 2]>,
    /// Which brick has a page, and what is noted of it from the start.
    owners: Vec<Option<(Key, Owner, u32)>>,
    /// Next unused page and the end, for bodies, blades and ground.
    ranges: [[usize; 2]; 3],
    free: [Vec<u16>; 3],
    queue: RefCell<Queue>,
    /// Page that is due next, and pages owed so far.
    due: (usize, f32),
}

fn slot(key: Key) -> usize {
    let [low, high] = [key as u32, (key >> 32) as u32];
    let mixed = low.wrapping_mul(0x9e37_79b1);
    mixed.wrapping_add(high.wrapping_mul(0x85eb_ca6b)) as usize >> 16
}

/// The key of a row, which has none if it is empty.
fn key([low, high]: [u32; 2]) -> Key {
    u64::from(high >> 16) << 32 | u64::from(low)
}

impl Atlas {
    pub fn new() -> Self {
        let mut a = Self {
            table: vec![[0; 2]; SLOTS],
            owners: vec![None; PAGES],
            ranges: [[0; 2]; 3],
            free: [vec![], vec![], Vec::with_capacity(GROUND)],
            queue: Default::default(),
            due: (0, 0.),
        };
        let q = a.queue.get_mut();
        q.listed = vec![Listed::No; PAGES];
        q.hidden = vec![false; PAGES];
        a.clear();
        a
    }

    pub fn clear(&mut self) {
        self.table.fill([0; 2]);
        self.owners.fill(None);
        self.ranges = [
            [0, BODIES],
            [BODIES, BODIES + BLADES],
            [BODIES + BLADES, PAGES],
        ];
        self.free.iter_mut().for_each(Vec::clear);
        self.due = (0, 0.);
        let q = self.queue.get_mut();
        q.soon.clear();
        q.slow.clear();
        q.listed.fill(Listed::No);
        q.hidden.fill(false);
        q.entries.clear();
        q.clear = true;
    }

    /// A page for this key, or nothing when its class or the table is full. The
    /// shaders find `value` in its note.
    pub fn open(&mut self, class: usize, key: Key, value: u32, owner: Owner) -> Option<u16> {
        self.open_under(class, key, value, owner, false)
    }

    /// The same for a place that may be `hidden` under something else.
    pub fn open_under(
        &mut self,
        class: usize,
        key: Key,
        value: u32,
        owner: Owner,
        hidden: bool,
    ) -> Option<u16> {
        let entry = self.room(class, key)?;
        let page = if let Some(page) = self.free[class].pop() {
            page
        } else {
            let [next, end] = &mut self.ranges[class];
            if next == end {
                return None;
            }
            *next += 1;
            (*next - 1) as u16
        };
        self.table[entry] = [key as u32, u32::from(page) | (key >> 32 << 16) as u32];
        self.owners[page as usize] = Some((key, owner, value));
        let q = self.queue.get_mut();
        q.hidden[page as usize] = hidden;
        q.entries.push(entry as u32);
        self.touch(page);
        Some(page)
    }

    /// Where the table would keep this key, if its class has a page left.
    pub fn room(&self, class: usize, key: Key) -> Option<usize> {
        let [next, end] = self.ranges[class];
        if self.free[class].is_empty() && next == end {
            return None;
        }
        let start = slot(key);
        (0..REACH)
            .map(|i| (start + i) % SLOTS)
            .find(|&i| self.table[i][0] == 0)
    }

    /// Where the table keeps a key that it holds.
    fn entry(&self, key: Key) -> usize {
        let mut i = slot(key);
        while self::key(self.table[i]) != key {
            i = (i + 1) % SLOTS;
        }
        i
    }

    /// Return a page to its class. Later keys on the same walk close the gap.
    pub fn close(&mut self, page: u16) {
        let Some((key, ..)) = self.owners[page as usize].take() else {
            return;
        };
        let mut hole = self.entry(key);
        let mut next = hole;
        loop {
            self.queue.get_mut().entries.push(hole as u32);
            self.table[hole] = [0; 2];
            loop {
                next = (next + 1) % SLOTS;
                let other = self.table[next];
                if other[0] == 0 {
                    let class =
                        [BODIES, BODIES + BLADES].partition_point(|&end| end <= page as usize);
                    self.free[class].push(page);
                    return;
                }
                // Move it only if its own walk passes the hole.
                let home = slot(self::key(other));
                if (next + SLOTS - home) % SLOTS >= (next + SLOTS - hole) % SLOTS {
                    self.table[hole] = self.table[next];
                    hole = next;
                    break;
                }
            }
        }
    }

    /// Send this page again with the next picture.
    pub fn touch(&self, page: u16) {
        if page != NONE {
            self.queue.borrow_mut().list(page, Listed::Soon);
        }
    }

    /// Send it when there is room beside the pages that change quickly.
    pub fn touch_late(&self, page: u16) {
        if page != NONE {
            self.queue.borrow_mut().list(page, Listed::Slow);
        }
    }

    /// Send old pages again in turn, so that no age runs round the clock.
    pub fn renew(&mut self, dt: f32) {
        let (mut page, mut owed) = self.due;
        owed += dt * PAGES as f32 / RENEW;
        while owed >= 1. {
            owed -= 1.;
            if self.owners[page].is_some() {
                self.touch_late(page as u16);
            }
            page = (page + 1) % PAGES;
        }
        self.due = (page, owed);
    }

    /// Nothing more finds room on the bodies.
    #[cfg(test)]
    pub fn fill_up(&mut self) {
        self.free[0].clear();
        self.ranges[0][0] = self.ranges[0][1];
    }

    /// How many more bricks find room on the bodies.
    #[cfg(test)]
    pub fn left(&self) -> usize {
        let [next, end] = self.ranges[0];
        self.free[0].len() + end - next
    }

    pub fn used(&self) -> usize {
        self.owners.iter().flatten().count()
    }

    /// Put the oldest changes in an empty box. `fill` writes the words of one
    /// page and returns what is to be noted of it now.
    pub fn send(
        &self,
        mail: &mut Mail,
        now: f32,
        head: Head,
        mut fill: impl FnMut(Owner, &mut [u32; WORDS]) -> u32,
    ) {
        let q = &mut *self.queue.borrow_mut();
        mail.clear = std::mem::take(&mut q.clear);
        (mail.head, mail.now) = (head, now % ROUND);
        let mut slow = SLOW;
        while mail.pages.len() < SEND {
            let next = q.next(Listed::Soon).or_else(|| {
                slow = slow.checked_sub(1)?;
                q.next(Listed::Slow)
            });
            let Some(page) = next else {
                break;
            };
            let Some((_, owner, value)) = self.owners[page as usize] else {
                continue;
            };
            let mut words = [0; WORDS];
            let note = value | fill(owner, &mut words);
            mail.pages.push((u32::from(page), note, words));
        }
        // A page must be in place before the table can lead a ray to it. The
        // entry of a new page waits until its words have been sent.
        let mut later = Vec::new();
        for i in q.entries.drain(..) {
            let row = self.table[i as usize];
            let page = (row[1] & 0xffff) as usize;
            if row[0] != 0 && q.listed[page] != Listed::No {
                later.push(i);
            } else {
                mail.entries.push((i, row));
            }
        }
        q.entries = later;
    }

    /// The lookup in contact.glsl, for tests.
    #[cfg(test)]
    pub fn find(&self, key: Key) -> Option<u32> {
        for i in 0..REACH {
            let row = self.table[(slot(key) + i) % SLOTS];
            if self::key(row) == key {
                return Some(row[1] & 0xffff);
            }
            if row[0] == 0 {
                return None;
            }
        }
        None
    }
}

/// Thickness in millimetres of everything the surface holds, the part still
/// liquid on top of it, and the second in which it was wetted. The highest
/// bit marks a voxel that the surface really crosses.
pub(super) const DEEPEST: f32 = 4.;
pub(super) fn pack(total: f32, film: f32, now: f32, born: f32) -> u32 {
    let root = |v: f32, top: f32| ((v.max(0.) / DEEPEST).min(1.).sqrt() * top).round() as u32;
    let second = born.max(now - OLD).rem_euclid(ROUND) as u32;
    1 << 31 | (second & 1023) << 21 | root(film, 1023.) << 11 | root(total, 2047.)
}

/// From fresh to dry. Thick layers take longer. Matches contact.glsl.
pub(super) fn dryness(held: f32, seconds: f32) -> f32 {
    (seconds / (45. + 420. * held)).clamp(0., 1.)
}

#[cfg(test)]
pub(in crate::combat::blood) mod tests {
    use super::*;

    #[test]
    fn every_page_of_a_full_pool_is_found_and_ground_can_be_reused() {
        let mut a = Atlas::new();
        let key = |i: u32| {
            u64::from(i % 5) << 32 | u64::from(0x1000_0000 + i / 5 * 77 + (i % 13) * 262_144)
        };
        let mut open = Vec::new();
        for i in 0..PAGES as u32 {
            let class = if (i as usize) < BODIES {
                0
            } else if (i as usize) < BODIES + BLADES {
                1
            } else {
                2
            };
            if let Some(page) = a.open(class, key(i), 0, Owner::Tile(i as u16)) {
                open.push((key(i), page));
            }
        }
        assert!(open.len() > PAGES * 99 / 100, "{}", open.len());
        assert!(a.open(0, 0xf000_0001, 0, Owner::Tile(0)).is_none());
        let mut seen = vec![false; PAGES];
        for &(key, page) in &open {
            assert_eq!(a.find(key), Some(u32::from(page)));
            assert!(!std::mem::replace(&mut seen[page as usize], true));
        }
        // Remove every third ground page. All others must stay reachable.
        let mut gone = 0;
        for (i, &(key, page)) in open.iter().enumerate() {
            if page as usize >= BODIES + BLADES && i % 3 == 0 {
                a.close(page);
                assert!(a.find(key).is_none());
                gone += 1;
            }
        }
        for (i, &(key, page)) in open.iter().enumerate() {
            let kept = (page as usize) < BODIES + BLADES || i % 3 != 0;
            assert_eq!(a.find(key).is_some(), kept);
        }
        let again = (0..gone + 9)
            .filter(|&i| a.open(2, 0xa000_0000 + i * 31, 0, Owner::Tile(1)).is_some())
            .count();
        assert_eq!(again, gone as usize);
    }

    #[test]
    fn a_new_page_never_shows_before_its_contents_arrive() {
        let mut a = Atlas::new();
        for i in 1..=600 {
            a.open(0, i, 0, Owner::Tile(i as u16)).unwrap();
        }
        let send = |a: &Atlas| {
            let mut mail = Mail::default();
            a.send(&mut mail, 0., Head::default(), |_, w| {
                w[0] = 7;
                0
            });
            mail
        };
        let mut ready = std::collections::HashSet::new();
        for turn in 0..6 {
            let m = send(&a);
            assert_eq!(m.clear, turn == 0);
            assert!(m.pages.len() <= SEND);
            ready.extend(m.pages.iter().map(|p| p.0));
            for (_, row) in m.entries {
                assert!(row[0] != 0 && ready.contains(&(row[1] & 0xffff)));
            }
        }
        assert_eq!(ready.len(), 600);
        // Nothing is sent again until something changes.
        assert!(send(&a).pages.is_empty());
        a.touch(5);
        a.touch(5);
        assert_eq!(send(&a).pages.len(), 1);
        // Slow changes come after quick ones, few at a time, and all arrive.
        // A page under clothes is never urgent, however fast it changes.
        a.queue.get_mut().hidden[150] = true;
        (0..200).for_each(|page| a.touch_late(page));
        (150..160).for_each(|page| a.touch(page));
        let mut order = Vec::new();
        while order.len() < 200 {
            let before = order.len();
            order.extend(send(&a).pages.iter().map(|p| p.0));
            assert!((1..=SLOW + 10).contains(&(order.len() - before)));
        }
        assert!(order[..9].iter().all(|p| (151..160).contains(p)));
        order.sort_unstable();
        assert!(order.into_iter().eq(0..200));
    }

    #[test]
    fn a_box_that_nobody_empties_keeps_the_last_of_each_page() {
        let marks = Marks::default();
        for turn in 0..900 {
            let page = |i: u32| ((turn * 7 + i) % 300, i, [turn; WORDS]);
            let mut mail = Mail {
                entries: (0..32).map(|i| (page(i).0, [turn, i])).collect(),
                pages: (0..32).map(page).collect(),
                now: turn as f32,
                ..Default::default()
            };
            marks.post(&mut mail);
            assert!(mail.pages.is_empty() && mail.entries.is_empty());
        }
        let (mut pages, mut last) = (0, 0);
        marks.with(|m| {
            assert!(m.entries.len() <= SLOTS + 32);
            assert_eq!((m.pages.len(), m.now), (300, 899.));
            assert!(m.pages.iter().all(|p| p.2[0] > 840));
            last = m.entries.last().unwrap().1[0];
            pages = m.pages.len();
        });
        assert_eq!((pages, last), (300, 899));
        // A new encounter throws away what belonged to the last one.
        marks.post(&mut Mail {
            clear: true,
            ..Default::default()
        });
        marks.with(|m| assert!(m.clear && m.pages.is_empty() && m.entries.is_empty()));
    }

    #[test]
    fn thin_and_deep_films_survive_packing() {
        for mm in [0., 0.002, 0.02, 0.3, 1.7, 3.9] {
            let word = pack(mm, mm * 0.5, 2000., 1990.4);
            let total = ((word & 2047) as f32 / 2047.).powi(2) * DEEPEST;
            let film = ((word >> 11 & 1023) as f32 / 1023.).powi(2) * DEEPEST;
            assert!((total - mm).abs() <= 0.002 + mm * 0.004, "{mm} {total}");
            assert!((film - mm * 0.5).abs() <= 0.004 + mm * 0.005);
            let age = (2000f32 - (word >> 21 & 1023) as f32).rem_euclid(ROUND);
            assert_eq!(age, 10.);
        }
    }
}
