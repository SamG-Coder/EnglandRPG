//! How much blood every surface cell holds. Skin, garments and blades share
//! one numbering, so blood can pass between them without being lost. The
//! lists cover every cell but only the stained ones are ever touched.
use super::{
    atlas::{Atlas, BLADES, BODIES, Head, Key, Owner, RECEIVERS, WORDS, dryness, pack},
    sheet::{Cell, Sheet},
};
use glam::Vec3;
use std::{
    cell::RefCell,
    ops::{Index, IndexMut, Range},
    sync::Arc,
};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Stuff {
    Skin,
    Linen,
    Wool,
    Leather,
    Steel,
}

/// How one kind of cloth takes up blood. Thickness is in millimetres of
/// blood spread over the surface. Tuned by eye against stains on cloth.
#[derive(Clone, Copy)]
pub(super) struct Fibre {
    /// What the yarns hold when full.
    pub hold: f32,
    /// Spreading rate in the full cloth, square millimetres per second.
    pub wick: f32,
    /// Share that stays where it is once the front has passed.
    pub keep: f32,
    /// Seconds of contact before greasy or tight yarns accept it.
    pub wetting: f32,
    /// Difference between one bundle of threads and the next.
    pub grain: f32,
    /// Film that clings to the outside before it starts to run.
    pub cling: f32,
}

impl Stuff {
    pub fn fibre(self) -> Option<&'static Fibre> {
        const LINEN: Fibre = Fibre {
            hold: 0.32,
            wick: 7.,
            keep: 0.24,
            wetting: 0.15,
            grain: 0.62,
            cling: 0.045,
        };
        // Fulled and still a little greasy. Blood sits on it for a moment.
        const WOOL: Fibre = Fibre {
            hold: 0.88,
            wick: 2.6,
            keep: 0.32,
            wetting: 2.4,
            grain: 0.38,
            cling: 0.10,
        };
        match self {
            Self::Linen => Some(&LINEN),
            Self::Wool => Some(&WOOL),
            _ => None,
        }
    }
}

impl Fibre {
    /// Room in the yarns once `prime` of them have accepted the wet.
    pub fn room(&self, prime: f32) -> f32 {
        self.hold * (0.07 + 0.93 * prime)
    }
}

const UNOPENED: u16 = u16::MAX;
/// The number of a cell has that of its surface above so many bits.
const CELLS: u32 = 24;

/// The surface to which a cell belongs.
pub(super) fn coat_of(cell: u32) -> usize {
    (cell >> CELLS) as usize
}

/// The number of the first cell on a surface.
pub(super) fn first_of(coat: usize) -> u32 {
    (coat as u32) << CELLS
}

/// One value for every cell. A surface has none of its own before the first
/// is written, and the system only backs those pages of it that are.
pub(super) struct Lane<T>(Vec<(usize, Vec<T>)>);

impl<T: Copy + Default> Lane<T> {
    pub fn new(sizes: impl Iterator<Item = usize>) -> Self {
        Self(sizes.map(|size| (size, vec![])).collect())
    }

    /// Another surface of this size comes in the place of this one.
    pub fn change(&mut self, coat: usize, size: usize) {
        self.0[coat] = (size, vec![]);
    }

    /// Forget what was written to some cells of one surface.
    fn wipe(&mut self, cells: Range<usize>) {
        let (coat, cells) = split(cells);
        if let Some(some) = self.0[coat].1.get_mut(cells) {
            some.fill(T::default());
        }
    }
}

fn split(cells: Range<usize>) -> (usize, Range<usize>) {
    let first = cells.start >> CELLS << CELLS;
    let own = cells.start - first..cells.end - first;
    (first >> CELLS, own)
}

macro_rules! lane {
    ($of:ty, $zero:expr) => {
        impl Index<usize> for Lane<$of> {
            type Output = $of;

            fn index(&self, cell: usize) -> &$of {
                let own = cell & ((1 << CELLS) - 1);
                self.0[cell >> CELLS].1.get(own).unwrap_or(&$zero)
            }
        }

        impl IndexMut<usize> for Lane<$of> {
            fn index_mut(&mut self, cell: usize) -> &mut $of {
                let (size, own) = &mut self.0[cell >> CELLS];
                if own.is_empty() {
                    *own = vec![$zero; *size];
                }
                &mut own[cell & ((1 << CELLS) - 1)]
            }
        }
    };
}
lane!(f32, 0.);
lane!(u32, 0);

/// What lay on one surface, brick by brick: the millimetres in each of its
/// cells, since when, and how far the yarns have taken the wet.
#[derive(Default)]
pub(super) struct Kept(Vec<(u32, Vec<[f32; 3]>)>);

pub(super) struct Coat {
    pub sheet: Arc<Sheet>,
    pub stuff: Stuff,
    /// Number of the first cell of this sheet among all.
    pub base: u32,
    pages: Vec<u16>,
    lo: Vec3,
    hi: Vec3,
}

pub(super) struct Field {
    pub coats: Vec<Coat>,
    /// Millimetres still able to move and millimetres that have set.
    pub liquid: Lane<f32>,
    pub solid: Lane<f32>,
    /// Second in which the blood of a cell left the body, on average.
    born: Lane<f32>,
    /// How far slow yarns have accepted the wet.
    pub prime: Lane<f32>,
    /// What the picture shows, as the sum of `look`.
    shown: RefCell<Lane<f32>>,
    /// `Sheet::shares` of each smooth brick that was shown, by its page.
    shares: RefCell<Vec<Box<[u32]>>>,
    pub atlas: Atlas,
    /// Seconds since the encounter began.
    pub now: f32,
}

impl Field {
    /// Each surface, and what it is of.
    pub fn new(sheets: Vec<(Arc<Sheet>, Stuff)>) -> Self {
        assert!(sheets.len() < RECEIVERS);
        let sizes: Vec<_> = sheets.iter().map(|it| it.0.len()).collect();
        assert!(sizes.iter().all(|&size| size < 1 << CELLS));
        let coats = sheets.into_iter().enumerate();
        let coats = coats.map(|(coat, (sheet, stuff))| Coat {
            base: first_of(coat),
            pages: vec![UNOPENED; sheet.bricks()],
            lo: Vec3::INFINITY,
            hi: Vec3::NEG_INFINITY,
            stuff,
            sheet,
        });
        let blank = || Lane::new(sizes.iter().copied());
        Self {
            coats: coats.collect(),
            liquid: blank(),
            solid: blank(),
            born: blank(),
            prime: blank(),
            shown: RefCell::new(blank()),
            shares: RefCell::new(vec![Box::default(); BODIES + BLADES]),
            atlas: Atlas::new(),
            now: 0.,
        }
    }

    /// Fresh blood over an old stain makes the surface wet again.
    pub fn add(&mut self, cell: usize, depth: f32) {
        let held = self.liquid[cell] + self.solid[cell];
        self.liquid[cell] += depth;
        let old = held / (held + depth).max(1e-9);
        self.born[cell] = self.now - (self.now - self.born[cell]) * old;
    }

    /// Millimetres that are still wet enough to lead a run along.
    pub fn slick(&self, cell: usize) -> f32 {
        let liquid = self.liquid[cell];
        if liquid <= 0. {
            return 0.;
        }
        let held = liquid + self.solid[cell];
        liquid * (1. - dryness(held, self.now - self.born[cell]))
    }

    /// Clean one surface without giving the memory back. Returns the pages
    /// that it had.
    fn clean(&mut self, coat: usize) -> Vec<u16> {
        let coat = &mut self.coats[coat];
        let mut had = vec![];
        for (brick, page) in coat.pages.iter_mut().enumerate() {
            if *page == UNOPENED {
                continue;
            }
            had.push(std::mem::replace(page, UNOPENED));
            let r = coat.sheet.range(brick as u32);
            let r = r.start + coat.base as usize..r.end + coat.base as usize;
            for lane in [
                &mut self.liquid,
                &mut self.solid,
                &mut self.born,
                &mut self.prime,
                self.shown.get_mut(),
            ] {
                lane.wipe(r.clone());
            }
        }
        coat.lo = Vec3::INFINITY;
        coat.hi = Vec3::NEG_INFINITY;
        had
    }

    /// Write down what lies on a surface. What is still wet will have dried
    /// by the time that anybody sees it again.
    pub fn keep(&self, coat: usize) -> Kept {
        let c = &self.coats[coat];
        let open = c.pages.iter().enumerate().filter(|p| *p.1 != UNOPENED);
        let bricks = open.map(|(brick, _)| {
            let cells = c.sheet.range(brick as u32);
            let cells = cells.start + c.base as usize..cells.end + c.base as usize;
            let cells =
                cells.map(|i| [self.liquid[i] + self.solid[i], self.born[i], self.prime[i]]);
            (brick as u32, cells.collect())
        });
        Kept(bricks.collect())
    }

    /// Put that back on the same surface, which is clean now.
    pub fn lay(&mut self, coat: usize, kept: &Kept) {
        for (brick, cells) in &kept.0 {
            if !self.open(coat, *brick) {
                continue;
            }
            let c = &self.coats[coat];
            let first = c.sheet.range(*brick).start + c.base as usize;
            for (i, &[held, born, prime]) in (first..).zip(cells) {
                (self.solid[i], self.born[i], self.prime[i]) = (held, born, prime);
            }
        }
    }

    /// A clean surface comes in the place of this one.
    pub fn change(&mut self, coat: usize, sheet: Arc<Sheet>) {
        for page in self.clean(coat) {
            self.shares.get_mut()[page as usize] = Box::default();
            self.atlas.close(page);
        }
        assert!(sheet.len() < 1 << CELLS, "too large a surface");
        for lane in [
            &mut self.liquid,
            &mut self.solid,
            &mut self.born,
            &mut self.prime,
            self.shown.get_mut(),
        ] {
            lane.change(coat, sheet.len());
        }
        let coat = &mut self.coats[coat];
        coat.pages = vec![UNOPENED; sheet.bricks()];
        coat.sheet = sheet;
    }

    /// Clean everything without giving the memory back.
    pub fn clear(&mut self) {
        for coat in 0..self.coats.len() {
            self.clean(coat);
        }
        self.shares.get_mut().fill(Box::default());
        self.now = 0.;
        self.atlas.clear();
    }

    /// Give a brick its page. False when the pool is full, and then nothing
    /// may be put there.
    pub fn open(&mut self, coat: usize, brick: u32) -> bool {
        let c = &self.coats[coat];
        if c.pages[brick as usize] != UNOPENED {
            return true;
        }
        let at = c.sheet.origin(brick);
        let place = ((at.z + 64) as u32 & 1023) << 18
            | ((at.y + 256) as u32 & 511) << 9
            | ((at.x + 256) as u32 & 511);
        let key = (coat as Key) << 28 | Key::from(place);
        let owner = Owner::Brick {
            coat: coat as u8,
            brick,
        };
        let class = usize::from(c.stuff == Stuff::Steel);
        // Every drop asks again as it runs. The search below is far too slow
        // for that once nothing has room any more.
        if self.atlas.room(class, key).is_none() {
            return false;
        }
        let (p, n) = c.sheet.middle(brick);
        let hidden = self.over(coat, p, n).is_some();
        let Some(new) = self.atlas.open_under(class, key, 0, owner, hidden) else {
            return false;
        };
        let c = &mut self.coats[coat];
        c.pages[brick as usize] = new;
        let edge = super::sheet::SIDE as f32 * c.sheet.step;
        c.lo = c.lo.min(at.as_vec3() * edge);
        c.hi = c.hi.max((at + 1).as_vec3() * edge);
        true
    }

    /// The outermost garment over a place on the skin or the linen. Loose
    /// cloth hangs a few centimetres away.
    pub fn over(&self, coat: usize, p: Vec3, out: Vec3) -> Option<usize> {
        if !matches!(self.coats[coat].stuff, Stuff::Skin | Stuff::Linen) {
            return None;
        }
        let wool = coat / 4 * 4 + 2;
        (coat + 1..=wool).rev().find(|&k| {
            let near = |i| self.coats[k].sheet.touch(p + out * (0.005 * i as f32));
            (1..10).any(|i| near(i).is_some())
        })
    }

    pub fn touch(&self, coat: usize, brick: u32) {
        self.atlas.touch(self.coats[coat].pages[brick as usize]);
    }

    /// Millimetres in one cell, and the part of them that lies on top.
    fn look(&self, fibre: Option<&Fibre>, cell: usize) -> (f32, f32) {
        let liquid = self.liquid[cell];
        let held = liquid + self.solid[cell];
        let film = match fibre {
            Some(f) => (held - f.room(self.prime[cell])).clamp(0., liquid),
            None => liquid,
        };
        (held, film)
    }

    /// Show a brick again once this cell no longer looks as in the picture,
    /// at once if anyone would notice and a little later if hardly.
    pub fn follow(&self, coat: usize, brick: u32, cell: usize) {
        let (held, film) = self.look(self.coats[coat].stuff.fibre(), cell);
        let was = self.shown.borrow()[cell];
        let off = (held + film - was).abs();
        if off > 0.03 + 0.3 * was {
            self.touch(coat, brick);
        } else if off > 0.004 + 0.07 * was {
            let page = self.coats[coat].pages[brick as usize];
            self.atlas.touch_late(page);
        }
    }

    /// Show everything around a point with the next picture.
    pub fn show(&self, coat: usize, p: Vec3, radius: f32) {
        let sheet = &self.coats[coat].sheet;
        sheet.near(p, radius, |brick, _, _| self.touch(coat, brick));
    }

    /// Lay `volume` cubic millimetres over the cells that `weight` favours
    /// within `radius`. Returns what could not be placed. The caller says
    /// when the picture should follow.
    pub fn spread(
        &mut self,
        coat: usize,
        p: Vec3,
        radius: f32,
        volume: f32,
        mut weight: impl FnMut(&Cell) -> f32,
    ) -> f32 {
        if volume <= 0. {
            return 0.;
        }
        let sheet = self.coats[coat].sheet.clone();
        let base = self.coats[coat].base;
        let mut total = 0.;
        let mut part: [(u32, f32); 256] = [(0, 0.); 256];
        let mut n = 0;
        let mut last = (u32::MAX, false);
        // Open one voxel beyond the edge. A film must fade into cells that
        // exist, or its rim would follow the borders of the bricks.
        sheet.near(p, radius + sheet.step, |brick, id, c| {
            if brick != last.0 {
                last = (brick, self.open(coat, brick));
            }
            if n == part.len() || !last.1 {
                return;
            }
            let w = weight(&c).max(0.) * c.area;
            if w > 0. {
                part[n] = (base + id, w / c.area);
                n += 1;
                total += w;
            }
        });
        if total <= 0. {
            return volume;
        }
        let share = volume / total;
        for &(cell, w) in &part[..n] {
            self.add(cell as usize, w * share);
        }
        0.
    }

    /// Fill cells up to `most` millimetres where `weight` is one, and to a
    /// part of that elsewhere. The cells that took some are listed in
    /// `wetted`. Returns what did not fit.
    #[allow(clippy::too_many_arguments)]
    pub fn fill(
        &mut self,
        coat: usize,
        p: Vec3,
        radius: f32,
        volume: f32,
        most: f32,
        wetted: &mut Vec<u32>,
        mut weight: impl FnMut(&Cell) -> f32,
    ) -> f32 {
        wetted.clear();
        if volume <= 0. {
            return 0.;
        }
        let sheet = self.coats[coat].sheet.clone();
        let base = self.coats[coat].base;
        let mut part: [(u32, u32, f32); 256] = [(0, 0, 0.); 256];
        let (mut n, mut total) = (0, 0.);
        sheet.near(p, radius + sheet.step, |brick, id, c| {
            if n == part.len() || !self.open(coat, brick) {
                return;
            }
            let i = (base + id) as usize;
            let level = most * weight(&c).clamp(0., 1.);
            let w = level - self.liquid[i] - self.solid[i];
            if w > 1e-6 {
                part[n] = (brick, base + id, w);
                n += 1;
                total += w * c.area;
            }
        });
        if total <= 0. {
            return volume;
        }
        let share = (volume / total).min(1.);
        for &(brick, cell, w) in &part[..n] {
            self.add(cell as usize, w * share);
            self.follow(coat, brick, cell as usize);
            wetted.push(cell);
        }
        (volume - total * share).max(0.)
    }

    /// Wet every cell in the box around `p` to at least `depth` millimetres.
    /// Returns the volume that this took.
    pub fn paint(
        &mut self,
        coat: usize,
        p: Vec3,
        radius: f32,
        mut wetted: impl FnMut(u32),
        depth: impl Fn(&Cell) -> f32,
    ) -> f32 {
        let sheet = self.coats[coat].sheet.clone();
        let base = self.coats[coat].base;
        let mut volume = 0.;
        sheet.near(p, radius, |brick, id, c| {
            let cell = (base + id) as usize;
            let d = depth(&c) - self.liquid[cell];
            if d > 1e-4 && self.open(coat, brick) {
                self.add(cell, d);
                self.touch(coat, brick);
                volume += d * c.area;
                wetted(base + id);
            }
        });
        volume
    }

    /// What is wet in these cells has gone in, and nothing leads it on.
    pub fn set(&mut self, cells: &[u32]) {
        for &cell in cells {
            let cell = cell as usize;
            self.solid[cell] += std::mem::take(&mut self.liquid[cell]);
        }
    }

    /// Whatever lies on anybody has been there for so much longer.
    pub fn age(&mut self, seconds: f32) {
        let mut cells = vec![];
        for (k, c) in self.coats.iter().enumerate() {
            let open = c.pages.iter().enumerate().filter(|p| *p.1 != UNOPENED);
            for (brick, _) in open {
                let r = c.sheet.range(brick as u32);
                cells.extend(r.map(|i| c.base + i as u32));
                self.touch(k, brick as u32);
            }
        }
        self.set(&cells);
        for cell in cells {
            self.born[cell as usize] -= seconds;
        }
    }

    pub fn head(&self, ground: [glam::Vec4; 2]) -> Head {
        let mut head = Head::default();
        for (row, c) in head.receivers.iter_mut().zip(&self.coats) {
            if c.lo.x <= c.hi.x {
                *row = [
                    c.lo.extend(c.sheet.step.recip()),
                    c.hi.extend(c.stuff.fibre().map_or(0., |f| f.hold)),
                ];
            }
        }
        head.receivers[RECEIVERS - 1] = ground;
        head
    }

    /// Words of one brick. `bulge` adds beads that stand on the film. Returns
    /// a note for hair, which draws up what lies between its roots: one bit
    /// for each wet eighth of a brick of skin, and above them the second in
    /// which that blood came.
    pub fn write(
        &self,
        coat: usize,
        brick: u32,
        words: &mut [u32; WORDS],
        bulge: Option<impl Fn(&Cell) -> f32>,
    ) -> u32 {
        let c = &self.coats[coat];
        let fibre = c.stuff.fibre();
        let mut shown = self.shown.borrow_mut();
        let mut shares = self.shares.borrow_mut();
        let shares = &mut shares[c.pages[brick as usize] as usize];
        if shares.is_empty() && fibre.is_none() {
            *shares = c.sheet.shares(brick);
        }
        let mut shares = shares.iter();
        let (mut wet, mut cells, mut ages) = ([0; 8], 0, 0.);
        let mut word = |voxel: usize, id: u32, bead: f32| {
            let i = (c.base + id) as usize;
            let (mut held, mut film) = self.look(fibre, i);
            shown[i] = held + film;
            let mut age = self.now - self.born[i];
            if fibre.is_none() {
                let mut sum = [0f32; 4];
                for share in shares.by_ref() {
                    let i = (c.base + (share & 0xff_ffff)) as usize;
                    let w = (share >> 24 & 127) as f32;
                    let all = w * (self.liquid[i] + self.solid[i]);
                    sum[0] += w;
                    sum[1] += all;
                    sum[2] += w * self.liquid[i];
                    sum[3] += all * (self.now - self.born[i]);
                    if share >> 31 == 1 {
                        break;
                    }
                }
                (held, film) = (sum[1] / sum[0], sum[2] / sum[0]);
                if sum[1] > 0. {
                    age = sum[3] / sum[1];
                }
            }
            // A bead is fresh even where it lies on an old track.
            age *= 1. - (bead * 4.).min(1.);
            if held + bead > 0.02 {
                wet[voxel >> 2 & 1 | (voxel >> 5 & 1) << 1 | voxel >> 8 << 2] += 1;
                cells += 1;
                ages += age;
            }
            words[voxel] = pack(held + bead, film + bead, self.now, self.now - age);
        };
        match bulge {
            Some(bulge) => c.sheet.each(brick, |voxel, id, mut cell| {
                cell.point = c.sheet.foot(brick, voxel, &cell);
                word(voxel, id, bulge(&cell));
            }),
            None => c.sheet.voxels(brick, |voxel, id| word(voxel, id, 0.)),
        }
        // A quarter of the skin that crosses a whole eighth.
        let near = (0..8).fold(0, |all, i| all | u32::from(wet[i] >= 4) << i);
        if c.stuff != Stuff::Skin || near == 0 {
            return 0;
        }
        let second = pack(0., 0., self.now, self.now - ages / cells as f32) >> 21 & 1023;
        near | second << 8
    }

    /// Cubic millimetres on one coat, for the books and for tests.
    pub fn volume(&self, coat: usize) -> f64 {
        let c = &self.coats[coat];
        let mut sum = 0.;
        for (brick, page) in c.pages.iter().enumerate() {
            if *page != UNOPENED {
                c.sheet.each(brick as u32, |_, id, cell| {
                    let i = (c.base + id) as usize;
                    sum += f64::from((self.liquid[i] + self.solid[i]) * cell.area);
                });
            }
        }
        sum
    }
}
