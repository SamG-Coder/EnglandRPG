//! Finding a way over the ground, and going it. The ground is laid out in
//! small square cells. Each says how dear it is to cross: the nearer to
//! something solid, the steeper and the further from a lane, the dearer. So
//! people keep to the lanes and go through the middle of a door. Nobody turns
//! on the spot in the middle of a walk, so a way has no corners.
use crate::footing::Footing;
use anyhow::{Context, Result};
use glam::{IVec2, UVec2, Vec2};
use std::{
    cmp::Reverse,
    collections::{BinaryHeap, HashMap},
    sync::{
        Arc,
        mpsc::{Receiver, Sender, channel},
    },
    thread,
};

/// Metres along one side of a cell.
const CELL: f32 = 0.25;
/// The middle of a man does not come nearer to a solid than this, and he
/// keeps the second distance where there is room for it.
const TIGHT: f32 = 0.25;
const EASY: f32 = 0.6;
/// What a metre costs away from the lanes, beside one in a lane, and what
/// comes on top of it close to a wall and on a slope of one in one.
const ROUGH: f32 = 1.6;
const WALL: f32 = 2.;
const STEEP: f32 = 14.;
/// Half the width of a lane.
const LANE: f32 = 1.2;
/// The cost of the best ground, as a cell keeps it.
const UNIT: u32 = 16;
/// Solids are looked up by squares of this side.
const SQUARE: f32 = 4.;
/// How often every corner is eased.
const ROUNDS: usize = 50;

/// He looks so far ahead along his way, gains speed and slows down before the
/// end so quickly, and is there when he is so near.
const AHEAD: f32 = 0.45;
const PUSH: f32 = 3.;
const BRAKE: f32 = 1.1;
const THERE: f32 = 0.015;
/// Metres within which he minds other people, and between his middle and
/// theirs when he passes them. He turns aside so many seconds before he would
/// come nearer.
const MINDS: f32 = 4.5;
const WIDE: f32 = 0.78;
const SOON: f32 = 2.;
/// He keeps so much more from a wall than he has to, in metres.
const BESIDE: f32 = 0.15;
/// He turns aside in parts of so many degrees, and by so many of them at most.
/// Where that leads nowhere he does not run to and fro, but only looks for a
/// gap before him.
const TURN: f32 = 10.;
const TURNS: i32 = 11;
const GAP: i32 = 5;
/// He gets on if he makes so many metres of his way, and otherwise he soon
/// knows that it leads nowhere, in seconds.
const GAIN: f32 = 0.3;
const PATIENCE: f32 = 1.5;
/// Nobody goes round others by more than this.
const STRAY: f32 = 3.;
/// Whoever goes faster than this, in metres a second, has no time to lose.
pub const HURRIES: f32 = 1.7;

pub struct Ways {
    lo: Vec2,
    cols: usize,
    /// Nought where nobody can go.
    dear: Vec<u8>,
    /// What stands in each square or close to it.
    solids: HashMap<IVec2, Vec<[Vec2; 2]>>,
}

/// What a search writes down for each cell. It is as large as the village, so
/// one search goes on with that of the last.
#[derive(Default)]
struct Slate {
    /// The cost of the way there, and the step that led to it.
    sum: Vec<u32>,
    back: Vec<u8>,
    used: Vec<usize>,
}

/// A way that somebody needs, and what he calls it.
struct Wanted<K> {
    key: K,
    ends: [Vec2; 2],
    closed: Vec<Closed>,
}

/// Something that stands in the way for now, and how far one keeps from its
/// middle.
#[derive(Clone, Copy, Debug)]
pub struct Closed {
    pub at: Vec2,
    pub wide: f32,
}

impl Closed {
    /// Somebody stands there.
    pub fn person(at: Vec2) -> Self {
        Self { at, wide: WIDE }
    }
}

/// It looks for ways on a thread of its own, because one can take longer than
/// a picture. Whoever asks goes on with something else in the meantime.
pub struct Finder<K> {
    wanted: Sender<Wanted<K>>,
    found: Receiver<(K, Option<Way>)>,
    open: usize,
    /// Answers that a test has waited for.
    #[cfg(test)]
    kept: Vec<(K, Option<Way>)>,
}

/// A way from one place to another.
#[derive(Debug, PartialEq)]
pub struct Way {
    points: Vec<Vec2>,
    /// Metres from the start to each of them.
    far: Vec<f32>,
}

/// Somebody else, and how fast he goes where.
#[derive(Clone, Copy, Debug, Default)]
pub struct Body {
    pub at: Vec2,
    pub velocity: Vec2,
}

/// Somebody on his way.
#[derive(Clone, Debug)]
pub struct Course {
    way: Arc<Way>,
    /// Metres that lie behind him, and those that he goes in a second.
    gone: f32,
    pace: f32,
    velocity: Vec2,
    /// Where he last got on, and seconds since then.
    mark: f32,
    stuck: f32,
    /// He stands still in the middle of it and turns to this side.
    waits: Option<Vec2>,
    /// He has hold of something. He leaves this way for nobody, and goes it
    /// backwards if this is true.
    holds: Option<bool>,
    /// He goes right up to somebody who stands at the end of it.
    touches: bool,
}

impl<K: Send + 'static> Finder<K> {
    pub fn new(mut ways: Ways) -> Result<Self> {
        let (wanted, asked) = channel::<Wanted<K>>();
        let (answer, found) = channel();
        let look = move || {
            let mut slate = Slate::default();
            // It ends when nobody can ask or listen any more.
            for Wanted { key, ends, closed } in asked {
                let way = ways.without(&closed, |ways| ways.look(ends, &mut slate));
                if answer.send((key, way)).is_err() {
                    break;
                }
            }
        };
        let name = "ways".to_owned();
        (thread::Builder::new().name(name).spawn(look)).context("starting to look for ways")?;
        Ok(Self {
            wanted,
            found,
            open: 0,
            #[cfg(test)]
            kept: vec![],
        })
    }

    /// The way leads round whatever is closed.
    pub fn ask(&mut self, key: K, ends: [Vec2; 2], closed: Vec<Closed>) -> Result<()> {
        self.open += 1;
        let wanted = Wanted { key, ends, closed };
        let sent = self.wanted.send(wanted).ok();
        sent.context("nobody looks for ways any more")
    }

    /// How many answers have not come yet.
    pub fn open(&self) -> usize {
        self.open
    }

    /// The answers since the last time. There may be no way at all.
    pub fn found(&mut self) -> Vec<(K, Option<Way>)> {
        let all: Vec<_> = self.found.try_iter().collect();
        #[cfg(test)]
        let all: Vec<_> = self.kept.drain(..).chain(all).collect();
        self.open -= all.len();
        all
    }

    /// Everything that was asked has its answer the next time. A test that
    /// runs faster than the clock would otherwise find other ways than one
    /// that runs slower.
    #[cfg(test)]
    pub fn settle(&mut self) {
        let left = self.open - self.kept.len();
        self.kept.extend(self.found.iter().take(left));
    }
}

fn from_solid(p: Vec2, [lo, hi]: [Vec2; 2]) -> Vec2 {
    p - p.clamp(lo, hi)
}

fn from_line(p: Vec2, a: Vec2, b: Vec2) -> f32 {
    let along = b - a;
    let t = ((p - a).dot(along) / along.length_squared().max(1e-6)).clamp(0., 1.);
    p.distance(a + along * t)
}

impl Ways {
    pub fn new(floor: &Footing, lanes: &[Vec<Vec2>]) -> Self {
        let [lo, hi] = floor.bounds();
        let UVec2 { x, y } = ((hi - lo) / CELL).as_uvec2();
        let (cols, cells) = (x as usize, (x * y) as usize);
        let mut it = Self {
            lo,
            cols,
            dear: vec![0; cells],
            solids: HashMap::new(),
        };
        let mut ground = vec![ROUGH; cells];
        for ends in lanes.iter().flat_map(|lane| lane.windows(2)) {
            let (a, b) = (ends[0], ends[1]);
            it.around([a.min(b), a.max(b)], 2. * LANE, |i, p| {
                let off = (from_line(p, a, b) / LANE - 1.).clamp(0., 1.);
                ground[i] = ground[i].min(1. + (ROUGH - 1.) * off);
            });
        }
        // Hundredths of a metre to the nearest solid.
        let mut near = vec![u8::MAX; cells];
        for solid in floor.lasting() {
            it.around(solid, EASY, |i, p| {
                near[i] = near[i].min((100. * from_solid(p, solid).length()) as u8);
            });
            let square = |p: Vec2| (p / SQUARE).floor().as_ivec2();
            let (from, to) = (square(solid[0] - EASY), square(solid[1] + EASY));
            for y in from.y..=to.y {
                for x in from.x..=to.x {
                    let all = it.solids.entry(IVec2::new(x, y));
                    all.or_default().push(solid);
                }
            }
        }
        // The outermost cells stay closed, so that a search never leaves.
        let rows = it.dear.chunks_mut(cols).enumerate();
        rayon_core::scope(|s| {
            for (y, row) in rows.skip(1).take((y as usize).saturating_sub(2)) {
                let (ground, near) = (&ground[y * cols..], &near[y * cols..]);
                s.spawn(move |_| {
                    for x in 1..cols - 1 {
                        let far = f32::from(near[x]) * 0.01;
                        if far < TIGHT {
                            continue;
                        }
                        let p = lo + (Vec2::new(x as f32, y as f32) + 0.5) * CELL;
                        let wall = ((EASY - far) / (EASY - TIGHT)).max(0.);
                        let slope = floor.rise(p).length_squared();
                        let cost = ground[x] * (1. + STEEP * slope) + WALL * wall;
                        row[x] = (UNIT as f32 * cost).min(255.) as u8;
                    }
                });
            }
        });
        it
    }

    /// Every cell within reach of a box, with its middle.
    fn around(&self, [lo, hi]: [Vec2; 2], reach: f32, mut each: impl FnMut(usize, Vec2)) {
        let rows = self.dear.len() / self.cols;
        let last = UVec2::new(self.cols as u32, rows as u32) - 1;
        let cell = |p: Vec2| ((p - self.lo) / CELL).as_uvec2().min(last);
        let (from, to) = (cell(lo - reach), cell(hi + reach));
        for y in from.y..=to.y {
            for x in from.x..=to.x {
                let i = y as usize * self.cols + x as usize;
                each(i, self.middle(i));
            }
        }
    }

    fn middle(&self, cell: usize) -> Vec2 {
        let place = Vec2::new((cell % self.cols) as f32, (cell / self.cols) as f32);
        self.lo + (place + 0.5) * CELL
    }

    /// What it costs to cross the cell under a point.
    fn cost(&self, p: Vec2) -> u8 {
        let UVec2 { x, y } = ((p - self.lo) / CELL).as_uvec2();
        let cell = y as usize * self.cols + x as usize;
        self.dear.get(cell).copied().unwrap_or(0)
    }

    /// The nearest cell that is open. A place may lie close to a wall.
    fn open(&self, p: Vec2) -> Option<usize> {
        let mut best = None;
        self.around([p, p], 3. * CELL, |i, middle| {
            let far = middle.distance_squared(p);
            if self.dear[i] > 0 && best.is_none_or(|(least, _)| far < least) {
                best = Some((far, i));
            }
        });
        best.map(|(_, i)| i)
    }

    /// The best way from here to there, if there is any.
    #[cfg(test)]
    pub fn find(&self, from: Vec2, to: Vec2) -> Option<Way> {
        // In a whole city a new slate would take longer than the search.
        thread_local!(static SLATE: std::cell::RefCell<Slate> = std::cell::RefCell::default());
        SLATE.with_borrow_mut(|slate| {
            if slate.sum.len() != self.dear.len() {
                *slate = Slate::default();
            }
            self.look([from, to], slate)
        })
    }

    /// Does something while nobody can go through these points.
    fn without<T>(&mut self, closed: &[Closed], act: impl FnOnce(&Self) -> T) -> T {
        let mut were = vec![];
        for &Closed { at, wide } in closed {
            self.around([at, at], wide, |i, p| {
                if p.distance(at) < wide {
                    were.push((i, self.dear[i]));
                }
            });
        }
        for &(i, _) in &were {
            self.dear[i] = 0;
        }
        let done = act(self);
        for (i, dear) in were {
            self.dear[i] = dear;
        }
        done
    }

    fn look(&self, [from, to]: [Vec2; 2], slate: &mut Slate) -> Option<Way> {
        let mut cells = self.search(self.open(from)?, self.open(to)?, slate)?;
        // From the point itself instead of the middle of its cell, and to it.
        let last = cells.len() - 1;
        for (i, p) in [(0, from), (last, to)] {
            if self.cost(p) > 0 {
                cells[i] = p;
            }
        }
        let mut points = self.straighten(&cells);
        points.insert(0, from);
        points.push(to);
        points.dedup();
        Some(Way::through(self.ease(&points)))
    }

    /// The cheapest row of cells from one to another.
    fn search(&self, from: usize, to: usize, slate: &mut Slate) -> Option<Vec<Vec2>> {
        let cols = self.cols;
        let left = |i: usize| {
            let x = (i % cols).abs_diff(to % cols) as u32;
            let y = (i / cols).abs_diff(to / cols) as u32;
            2 * UNIT * (5 * x.abs_diff(y) + 7 * x.min(y))
        };
        // Seven to five is a little less than the diagonal of a square.
        const STEPS: [[isize; 2]; 8] = [
            [1, 0],
            [-1, 0],
            [0, 1],
            [0, -1],
            [1, 1],
            [-1, 1],
            [1, -1],
            [-1, -1],
        ];
        let go = |i: usize, x: isize, y: isize| i.wrapping_add_signed(y * cols as isize + x);
        let Slate { sum, back, used } = slate;
        sum.resize(self.dear.len(), u32::MAX);
        back.resize(self.dear.len(), 0);
        for i in used.drain(..) {
            sum[i] = u32::MAX;
        }
        let mut open = BinaryHeap::from([(Reverse(left(from)), from)]);
        sum[from] = 0;
        used.push(from);
        while let Some((Reverse(worth), at)) = open.pop() {
            if at == to {
                let mut way = vec![self.middle(at)];
                let mut at = at;
                while at != from {
                    let [x, y] = STEPS[usize::from(back[at])];
                    at = go(at, -x, -y);
                    way.push(self.middle(at));
                }
                way.reverse();
                return Some(way);
            }
            if worth > sum[at] + left(at) {
                continue;
            }
            for (k, [x, y]) in (0..).zip(STEPS) {
                let next = go(at, x, y);
                let dear = self.dear[next];
                // Not across the corner of something solid either.
                if [next, go(at, x, 0), go(at, 0, y)]
                    .map(|i| self.dear[i])
                    .contains(&0)
                {
                    continue;
                }
                let long = if x != 0 && y != 0 { 7 } else { 5 };
                let cost = sum[at] + long * (u32::from(self.dear[at]) + u32::from(dear));
                if cost < sum[next] {
                    if sum[next] == u32::MAX {
                        used.push(next);
                    }
                    (sum[next], back[next]) = (cost, k);
                    open.push((Reverse(cost + left(next)), next));
                }
            }
        }
        None
    }

    /// What it costs to go straight from one point to another, if nothing
    /// solid is between them.
    fn straight(&self, a: Vec2, b: Vec2) -> Option<f32> {
        let way = b - a;
        let parts = (way.length() / (0.5 * CELL)).ceil().max(1.);
        let mut sum = 0.;
        for i in 0..parts as usize {
            let dear = self.cost(a + way * ((i as f32 + 0.5) / parts));
            if dear == 0 {
                return None;
            }
            sum += f32::from(dear);
        }
        Some(sum * way.length() / parts)
    }

    /// Out of the steps from cell to cell come straight lines, wherever they
    /// cost no more.
    fn straighten(&self, cells: &[Vec2]) -> Vec<Vec2> {
        let mut sum = vec![0.];
        for ends in cells.windows(2) {
            let cost = self.straight(ends[0], ends[1]).unwrap_or(f32::MAX);
            sum.push(sum[sum.len() - 1] + cost);
        }
        let fits = |i: usize, j: usize| {
            j < cells.len()
                && (self.straight(cells[i], cells[j]))
                    .is_some_and(|cost| cost <= 1.001 * (sum[j] - sum[i]))
        };
        let (mut points, mut i) = (vec![cells[0]], 0);
        while i + 1 < cells.len() {
            // Twice as far each time, and then back by halves.
            let (mut j, mut more) = (i + 1, 1);
            while fits(i, j + more) {
                j += more;
                more *= 2;
            }
            while more > 0 {
                if fits(i, j + more) {
                    j += more;
                }
                more /= 2;
            }
            points.push(cells[j]);
            i = j;
        }
        points
    }

    /// From the nearest solid to this point, if it is close.
    fn away(&self, p: Vec2) -> Option<Vec2> {
        let square = (p / SQUARE).floor().as_ivec2();
        (self.solids.get(&square)?.iter())
            .map(|&solid| from_solid(p, solid))
            .min_by(|a, b| a.length_squared().total_cmp(&b.length_squared()))
            .filter(|away| away.length() < EASY)
    }

    /// The same way without corners. It keeps off walls where it can, and
    /// goes through the middle where there is a wall on both sides.
    fn ease(&self, points: &[Vec2]) -> Vec<Vec2> {
        let rough = Way::through(points.to_vec());
        let parts = (rough.length() / CELL).ceil().max(1.);
        let mut way: Vec<Vec2> = (0..=parts as usize)
            .map(|i| rough.at(rough.length() * i as f32 / parts))
            .collect();
        for _ in 0..ROUNDS {
            for i in 1..way.len() - 1 {
                let between = 0.5 * (way[i - 1] + way[i + 1]);
                let p = 0.5 * (way[i] + between);
                let push = self.away(p).map_or(Vec2::ZERO, |away| {
                    away.normalize_or_zero() * (0.5 * (EASY - away.length()))
                });
                way[i] = p + push;
            }
        }
        way
    }
}

impl Way {
    /// Straight from point to point.
    pub fn through(points: Vec<Vec2>) -> Self {
        let mut far = vec![0.];
        for ends in points.windows(2) {
            far.push(far[far.len() - 1] + ends[0].distance(ends[1]));
        }
        Self { points, far }
    }

    pub fn length(&self) -> f32 {
        self.far[self.far.len() - 1]
    }

    /// Only the first so many metres of it.
    pub fn first(&self, metres: f32) -> Self {
        let on = self.far.partition_point(|far| *far < metres);
        let mut points = self.points[..on].to_vec();
        points.push(self.at(metres));
        Self::through(points)
    }

    /// Where he is after so many metres.
    pub fn at(&self, metres: f32) -> Vec2 {
        let i = self.far.partition_point(|far| *far <= metres);
        if i == 0 || i == self.far.len() {
            return self.points[i.min(self.points.len() - 1)];
        }
        let t = (metres - self.far[i - 1]) / (self.far[i] - self.far[i - 1]);
        self.points[i - 1].lerp(self.points[i], t)
    }
}

impl Course {
    /// So many metres of the way already lie behind him. If there are any he
    /// is in full stride.
    pub fn new(way: Arc<Way>, gone: f32, pace: f32) -> Self {
        let mut it = Self {
            way,
            gone,
            pace,
            velocity: Vec2::ZERO,
            mark: gone,
            stuck: 0.,
            waits: None,
            holds: None,
            touches: false,
        };
        if gone > 0. {
            it.velocity = it.place()[1] * pace;
        }
        it
    }

    /// He goes on in the same stride, on another way.
    pub fn onto(&self, way: Arc<Way>, pace: f32) -> Self {
        Self {
            velocity: self.velocity,
            stuck: self.stuck,
            ..Self::new(way, 0., pace)
        }
    }

    /// The same way in a place whose measures lie so far from these.
    pub fn shifted(self, by: Vec2) -> Self {
        let points = self.way.points.iter().map(|at| *at + by).collect();
        Self {
            way: Arc::new(Way::through(points)),
            ..self
        }
    }

    /// He has hold of something that he pushes before him, or that he pulls
    /// and goes backwards.
    pub fn holding(self, back: bool) -> Self {
        Self {
            holds: Some(back),
            ..self
        }
    }

    /// He does something to somebody at the end of it, or only stops beside
    /// him.
    pub fn touching(self, touches: bool) -> Self {
        Self { touches, ..self }
    }

    /// He stands still and turns to this side, until there is none again.
    pub fn wait(&mut self, side: Option<Vec2>) {
        self.waits = side;
    }

    /// Goes on by so many seconds where nothing is in his way. False once he
    /// is there.
    pub fn slide(&mut self, dt: f32) -> bool {
        self.gone += self.pace * dt;
        self.gone < self.way.length()
    }

    /// Where he should be now, and which way he goes there.
    pub fn place(&self) -> [Vec2; 2] {
        let at = self.way.at(self.gone);
        let on = self.way.at(self.gone + AHEAD) - at;
        [at, on.normalize_or(Vec2::NEG_Y)]
    }

    pub fn velocity(&self) -> Vec2 {
        self.velocity
    }

    /// Where he turns to while his body goes like this. He turns before he
    /// goes.
    pub fn front(&self, velocity: Vec2) -> Vec2 {
        if velocity.length() > 0.3 {
            if self.holds == Some(true) {
                -velocity
            } else {
                velocity
            }
        } else if let Some(side) = self.waits {
            side
        } else if self.holds == Some(true) {
            -self.place()[1]
        } else {
            self.place()[1]
        }
    }

    pub fn hurries(&self) -> bool {
        self.pace > HURRIES
    }

    /// Where the way is so many metres further on.
    pub fn ahead(&self, metres: f32) -> Vec2 {
        self.way.at(self.gone + metres)
    }

    /// Metres that lie before him.
    pub fn left(&self) -> f32 {
        (self.way.length() - self.gone).max(0.)
    }

    /// Seconds since he last got on.
    pub fn stuck(&self) -> f32 {
        self.stuck
    }

    /// Something has taken him so far away from it that he needs another way.
    pub fn lost(&self, at: Vec2) -> bool {
        at.distance(self.way.at(self.gone)) > STRAY
    }

    /// How fast he goes where, or nothing once he is there. `front` is where
    /// his body faces, and `free` says whether he could stand somewhere.
    pub fn go(
        &mut self,
        at: Vec2,
        front: Vec2,
        others: &[Body],
        free: impl Fn(Vec2) -> bool,
        dt: f32,
    ) -> Option<Vec2> {
        // He has come as far as the point beside him, and never goes back.
        let off = |gone: f32| at.distance_squared(self.way.at(gone));
        while self.gone < self.way.length() && off(self.gone + 0.02) <= off(self.gone) {
            self.gone += 0.02;
        }
        self.stuck += dt;
        if self.gone > self.mark + GAIN || self.waits.is_some() {
            (self.mark, self.stuck) = (self.gone, 0.);
        }
        let end = self.way.at(f32::MAX);
        let left = self.left();
        let near: Vec<&Body> = (others.iter())
            .filter(|o| o.at.distance(at) < MINDS)
            .collect();
        // Where somebody else stands already he stops beside him, whichever
        // side of the place that one is on.
        let there = |o: &&Body| o.at.distance(end) < 0.8 * WIDE && o.velocity.length() < 0.3;
        let beside = |o: &&Body| there(o) && at.distance(end).min(at.distance(o.at)) < 1.3 * WIDE;
        let alone = self.holds.is_none() && !self.touches;
        let taken = alone && near.iter().any(beside);
        if left == 0. || taken || at.distance(end) < THERE {
            return None;
        }
        // With people about he looks further, and does not hurry back to the
        // middle of his way. He does not cut a corner for it.
        let holds = self.holds.is_some();
        let towards = |far: f32| (self.ahead(far) - at).normalize_or_zero();
        let wide = towards(3. * AHEAD);
        let wall = |n: i32| {
            let side = if n % 2 == 0 { BESIDE } else { -BESIDE };
            let p = at + wide * (0.15 * n as f32) + wide.perp() * side;
            !free(p) && near.iter().all(|o| o.at.distance(p) > WIDE)
        };
        let ahead = if near.is_empty() || holds || (2..10).any(wall) {
            towards(AHEAD)
        } else {
            wide
        };
        let mut wish = ahead * self.pace.min((2. * BRAKE * left).sqrt());
        let before = |o: &&Body| o.at.distance(at) < WIDE && (o.at - at).dot(ahead) > 0.;
        if self.waits.is_some() || holds && near.iter().any(before) {
            wish = Vec2::ZERO;
        } else if !holds {
            let turns = if self.stuck > PATIENCE { GAP } else { TURNS };
            let others: Vec<&Body> = near.into_iter().filter(|o| !there(o)).collect();
            wish = past(at, self.velocity, wish, &others, free, turns);
        }
        // He turns before he goes.
        let front = if self.holds == Some(true) {
            -front
        } else {
            front
        };
        let turned = (front.dot(wish.normalize_or_zero()) + 0.35) / 1.35;
        self.velocity = (self.velocity).move_towards(wish * turned.clamp(0.08, 1.), PUSH * dt);
        Some(self.velocity)
    }
}

/// Nobody walks into others. Before he does he turns aside or goes slower,
/// whichever is less, and two who meet keep to their left. `now` is how he goes
/// already, for he does not think again at every step. Where there is no room
/// he comes close and waits.
fn past(
    at: Vec2,
    now: Vec2,
    wish: Vec2,
    others: &[&Body],
    free: impl Fn(Vec2) -> bool,
    turns: i32,
) -> Vec2 {
    // Seconds until he is too near to somebody, if both go on like this.
    let until = |velocity: Vec2| {
        let one = |other: &&Body| {
            let (way, closing) = (other.at - at, velocity - other.velocity);
            let (along, square) = (way.dot(closing), closing.length_squared());
            let room = way.length_squared() - WIDE * WIDE;
            let inside = along * along - square * room;
            if along <= 1e-4 || inside < 0. {
                f32::MAX
            } else {
                ((along - inside.sqrt()) / square).max(0.)
            }
        };
        others.iter().map(one).fold(f32::MAX, f32::min)
    };
    let soon = until(wish);
    if soon > SOON {
        return wish;
    }
    let meets = others.iter().any(|other| other.velocity.dot(wish) < -0.3);
    let right = if meets { 2.5 } else { 0.5 };
    let turned = (-turns..=turns).flat_map(|turn| {
        let way = Vec2::from_angle((turn as f32 * TURN).to_radians()).rotate(wish);
        let aside = turn.abs() as f32 + if turn < 0 { right } else { 0. };
        let other = 0.6 * way.angle_to(now).abs().to_degrees() / TURN;
        let other = if now.length() > 0.1 { other } else { 0. };
        [(way, aside + other), (0.5 * way, aside + other + 3.)]
    });
    let room = |(way, _): &(Vec2, f32)| {
        let ahead = way.normalize_or_zero();
        until(*way) > SOON && free(at + 0.25 * ahead) && free(at + 0.5 * ahead)
    };
    (turned.filter(room))
        .min_by(|a, b| a.1.total_cmp(&b.1))
        .map_or(wish * ((soon - 0.5) / SOON).clamp(0., 1.), |(way, _)| way)
}

#[cfg(test)]
mod tests;
