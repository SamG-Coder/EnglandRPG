//! Blood on the ground. A drop spreads by how hard it lands. More of it
//! joins into puddles that creep outward at the depth their edge can hold,
//! stand on boards and stone, and sink into earth.
use super::{
    atlas::{Atlas, GROUND, Key, Owner, RECEIVERS, WORDS, dryness, pack},
    seep::drift,
};
use glam::{IVec2, Vec2, Vec3, Vec4};
use std::collections::HashMap;

/// Metres per cell and cells along one edge of a tile.
pub(super) const STEP: f32 = 0.002;
pub(super) const SIDE: i32 = 16;
const CELLS: usize = (SIDE * SIDE) as usize;
const EDGE: f32 = STEP * SIDE as f32;
const AREA: f32 = STEP * STEP * 1e6;
/// Turns per second for each tile, shared between this many calls.
pub(super) const RATE: f32 = 15.;
pub(super) const SLICES: usize = 4;
/// Millimetres that stand at the edge of a puddle before it creeps on.
const STAND: f32 = 1.15;
/// Millimetres of blood that a patch of trodden earth takes up, and how much
/// of it in a second.
const DEEP: f32 = 2.6;
const SINK: f32 = 0.16;
/// Neighbours with the share of a difference that passes in one turn. One
/// pair after another levels out, so these may add up to more than a half.
const AROUND: [(IVec2, f32); 8] = [
    (IVec2::X, 0.21),
    (IVec2::NEG_X, 0.21),
    (IVec2::Y, 0.21),
    (IVec2::NEG_Y, 0.21),
    (IVec2::new(1, 1), 0.10),
    (IVec2::new(-1, 1), 0.10),
    (IVec2::new(1, -1), 0.10),
    (IVec2::new(-1, -1), 0.10),
];
/// The floor hardly holds deep blood back, so it levels out over longer ways
/// at once. Every other cell takes the slanting ones, in turns.
const FAR: [[(IVec2, f32); 8]; 2] = [
    [
        (IVec2::new(4, 0), 0.12),
        (IVec2::new(-4, 0), 0.12),
        (IVec2::new(0, 4), 0.12),
        (IVec2::new(0, -4), 0.12),
        (IVec2::new(8, 0), 0.08),
        (IVec2::new(-8, 0), 0.08),
        (IVec2::new(0, 8), 0.08),
        (IVec2::new(0, -8), 0.08),
    ],
    [
        (IVec2::new(3, 3), 0.12),
        (IVec2::new(-3, 3), 0.12),
        (IVec2::new(3, -3), 0.12),
        (IVec2::new(-3, -3), 0.12),
        (IVec2::new(6, 6), 0.08),
        (IVec2::new(-6, 6), 0.08),
        (IVec2::new(6, -6), 0.08),
        (IVec2::new(-6, -6), 0.08),
    ],
];
/// Millimetres that count as deep.
const FREE: f32 = 0.8;
/// Smallest difference that still moves, in millimetres, while the blood is
/// fresh and how much it grows until it has set.
const REST: f32 = 0.009;
const STIFF: f32 = 0.7;
/// Cells within 3.4 of the middle one. Its wet share tells how the outline
/// of a puddle bends there, whichever way the cells lie.
const DISC: [IVec2; 36] = disc();

const fn disc() -> [IVec2; 36] {
    let mut out = [IVec2::ZERO; 36];
    let (mut n, mut y) = (0, -3);
    while y <= 3 {
        let mut x = -3;
        while x <= 3 {
            let r = x * x + y * y;
            if r > 0 && r <= 11 {
                out[n] = IVec2::new(x, y);
                n += 1;
            }
            x += 1;
        }
        y += 1;
    }
    out
}

/// Standing and sunk in, in millimetres, and the second of its arrival.
#[derive(Clone, Copy, Default)]
struct Spot {
    pool: f32,
    sunk: f32,
    born: f32,
}

struct Tile {
    at: IVec2,
    page: u16,
    height: f32,
    earth: f32,
    awake: bool,
    wetted: u32,
    /// Millimetres of the floor itself above the middle of the tile.
    lie: Box<[f32; CELLS]>,
    spots: Box<[Spot; CELLS]>,
}

fn index(cell: IVec2) -> usize {
    let l = cell & (SIDE - 1);
    (l.y * SIDE + l.x) as usize
}

/// What lies under a point: its height, and one for earth or zero for a
/// surface that lets nothing through.
pub(super) type Below<'a> = &'a dyn Fn(Vec2) -> (f32, f32);

pub(super) struct Ground {
    tiles: Vec<Tile>,
    find: HashMap<IVec2, u16>,
    origin: Option<Vec2>,
    lo: Vec3,
    hi: Vec3,
    turn: u32,
    /// Volume on tiles that were given up for newer blood.
    pub forgotten: f64,
}

impl Default for Ground {
    fn default() -> Self {
        Self {
            tiles: Vec::with_capacity(GROUND),
            find: HashMap::with_capacity(GROUND),
            origin: None,
            lo: Vec3::INFINITY,
            hi: Vec3::NEG_INFINITY,
            turn: 0,
            forgotten: 0.,
        }
    }
}

impl Tile {
    fn volume(&self) -> f64 {
        let spots = self.spots.iter();
        spots.map(|s| f64::from((s.pool + s.sunk) * AREA)).sum()
    }
}

impl Ground {
    pub fn volume(&self) -> f64 {
        self.tiles.iter().map(Tile::volume).sum()
    }

    pub fn tiles(&self) -> usize {
        self.tiles.len()
    }

    #[cfg(test)]
    fn awake(&self) -> bool {
        self.tiles.iter().any(|t| t.awake)
    }

    fn cell(&self, p: Vec2) -> IVec2 {
        ((p - self.origin.unwrap_or(p)) / STEP).floor().as_ivec2()
    }

    /// Tile for this place. When the pool is full, the tile that has been
    /// left alone longest gives up its page.
    fn tile(&mut self, atlas: &mut Atlas, at: IVec2, below: Below) -> Option<usize> {
        if let Some(&i) = self.find.get(&at) {
            return Some(i as usize);
        }
        if at.abs().max_element() >= 8192 {
            return None;
        }
        let corner = self.origin.unwrap() + at.as_vec2() * EDGE;
        let middle = corner + 0.5 * EDGE;
        let (height, earth) = below(middle);
        let mut slot = self.tiles.len();
        if slot == GROUND {
            slot = (0..slot)
                .filter(|&i| !self.tiles[i].awake)
                .min_by_key(|&i| self.tiles[i].wetted)?;
            let old = &self.tiles[slot];
            if old.wetted + 8 * RATE as u32 > self.turn {
                return None;
            }
            self.forgotten += old.volume();
            self.find.remove(&old.at);
            if old.page != u16::MAX {
                atlas.close(old.page);
            }
        }
        // Heights are kept in steps of 4 mm above 1024 m below the sea.
        let place = ((at.x + 8192) as u32) << 14 | (at.y + 8192) as u32;
        let key = (RECEIVERS as Key - 1) << 28 | Key::from(place);
        let level = ((height + 1024.) * 256.).round().clamp(0., 524_287.) as u32;
        let page = atlas.open(2, key, level, Owner::Tile(slot as u16));
        // The floor at five by five places. Tiles share those along their
        // edges, so no puddle ends at one. A step is cut to half its width.
        let nodes: [[f32; 5]; 5] = std::array::from_fn(|y| {
            std::array::from_fn(|x| {
                let p = corner + Vec2::new(x as f32, y as f32) * 0.25 * EDGE;
                (below(p).0 - height).clamp(-0.5 * EDGE, 0.5 * EDGE)
            })
        });
        let mut lie = Box::new([0f32; CELLS]);
        for (k, z) in lie.iter_mut().enumerate() {
            let c = IVec2::new(k as i32 % SIDE, k as i32 / SIDE);
            let at_node = (c.as_vec2() + 0.5) * 4. / SIDE as f32;
            let (n, t) = (at_node.floor().as_uvec2(), at_node.fract());
            let (x, y) = (n.x as usize, n.y as usize);
            let row = |y: usize| nodes[y][x] + (nodes[y][x + 1] - nodes[y][x]) * t.x;
            let floor = row(y) + (row(y + 1) - row(y)) * t.y;
            let grain = |per, k| wander(at * SIDE + c, per, k);
            let rough = grain(0.13, 0.) - 0.5 + 0.4 * (grain(0.41, 50.) - 0.5);
            // Even a laid floor is a little hollow here and there. Trodden
            // earth has clods and prints that lead a puddle into arms.
            let broad = grain(0.029, 90.) + 0.6 * grain(0.061, 20.) - 0.8;
            *z = 1000. * floor + rough * (0.35 + 2.3 * earth) + broad * (0.45 + 2.6 * earth);
        }
        let new = Tile {
            at,
            // The table can only be too crowded by accident. The place then
            // takes blood like any other but stays unseen.
            page: page.unwrap_or(u16::MAX),
            height,
            earth,
            awake: true,
            wetted: self.turn,
            lie,
            spots: Box::new([Spot::default(); CELLS]),
        };
        if slot == self.tiles.len() {
            self.tiles.push(new);
        } else {
            self.tiles[slot] = new;
        }
        self.find.insert(at, slot as u16);
        self.lo = self.lo.min(corner.extend(height));
        self.hi = self.hi.max((corner + EDGE).extend(height));
        Some(slot)
    }

    /// Add millimetres to one cell. True if there was room for it.
    fn wet(&mut self, atlas: &mut Atlas, cell: IVec2, depth: f32, now: f32, below: Below) -> bool {
        let Some(i) = self.tile(atlas, cell >> 4, below) else {
            return false;
        };
        let t = &mut self.tiles[i];
        let s = &mut t.spots[index(cell)];
        let held = s.pool + s.sunk;
        s.pool += depth;
        s.born = now - (now - s.born) * held / (held + depth).max(1e-6);
        t.awake = true;
        t.wetted = self.turn;
        atlas.touch(t.page);
        true
    }

    /// A falling drop. Faster and larger drops spread wider, a slanting one
    /// is drawn out, and the rim breaks into points on a hard floor.
    #[allow(clippy::too_many_arguments)]
    pub fn splash(
        &mut self,
        atlas: &mut Atlas,
        point: Vec3,
        normal: Vec3,
        velocity: Vec3,
        volume: f32,
        now: f32,
        below: Below,
    ) -> f32 {
        self.origin.get_or_insert(point.truncate());
        let speed = velocity.length();
        let earth = below(point.truncate()).1;
        let ball = 2. * (volume * 0.238_732_4).cbrt();
        // Inertia against surface tension.
        let weber = 18.9 * speed * speed * ball;
        let spread = (0.63 * weber.powf(0.25)).clamp(1.25, 4.6) * (1. - 0.42 * earth);
        let mut radius = 0.5 * ball * spread * 0.001;
        // Never thinner than a film that can hold together.
        let area = std::f32::consts::PI * radius * radius * 1e6;
        radius *= (volume / area / 0.10).clamp(0.12, 1.).sqrt();
        let slant = velocity.reject_from_normalized(normal);
        let ratio = 1. + 1.5 * (slant.length() / speed.max(0.01)).powi(2);
        let along = slant.truncate().normalize_or(Vec2::X);
        let long = radius * ratio;
        let wide = radius / ratio.sqrt();
        let seed = point * 977.;
        let rough = (weber / 1600.).min(1.) * (1. - 0.5 * earth);
        let shape = |p: Vec2| {
            let d = p - point.truncate();
            let q = Vec2::new(d.dot(along) / long, d.dot(along.perp()) / wide);
            let r = q.length();
            let dir = q / r.max(1e-4);
            let edge = 0.86 + 0.30 * drift(seed + dir.extend(0.) * (2.2 + 1.8 * rough));
            let spikes = 0.55 * rough * drift(seed + 40. + dir.extend(0.) * 5.5).powi(4);
            let s = r / (edge + spikes);
            // A crown leaves a slightly thicker rim.
            (1. - smooth(0.80, 1.06, s)) * (0.80 + 0.45 * s * s * s)
        };
        const MOST: i32 = 40;
        let reach = Vec2::splat(long.max(wide) * 1.75);
        let origin = self.origin.unwrap();
        let lo = self.cell(point.truncate() - reach);
        let hi = self.cell(point.truncate() + reach);
        let size = (hi - lo + 1).min(IVec2::splat(MOST));
        let mut weights = [0f32; (MOST * MOST) as usize];
        let mut total = 0.;
        for y in 0..size.y {
            for x in 0..size.x {
                // Four samples, so a small drop does not snap to the cells.
                let c = origin + (lo + IVec2::new(x, y)).as_vec2() * STEP;
                let w = [(0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75)]
                    .map(|(a, b)| shape(c + Vec2::new(a, b) * STEP))
                    .iter()
                    .sum::<f32>();
                weights[(y * MOST + x) as usize] = w;
                total += w;
            }
        }
        if total <= 1e-5 {
            return self.seep(atlas, point.truncate(), volume, now, below);
        }
        let scale = volume / (total * AREA);
        let mut lost = 0.;
        for y in 0..size.y {
            for x in 0..size.x {
                let depth = weights[(y * MOST + x) as usize] * scale;
                if depth > 0. && !self.wet(atlas, lo + IVec2::new(x, y), depth, now, below) {
                    lost += depth * AREA;
                }
            }
        }
        lost
    }

    /// Blood that arrives without falling, from cloth or a hand laid down.
    pub fn seep(&mut self, atlas: &mut Atlas, p: Vec2, volume: f32, now: f32, below: Below) -> f32 {
        self.origin.get_or_insert(p);
        let c = self.cell(p);
        // A round spot, thickest in the middle.
        let weight = |d: &IVec2| 1. - d.length_squared() as f32 / 12.;
        let share = volume / (1. + DISC.iter().map(weight).sum::<f32>());
        let mut lost = 0.;
        for d in std::iter::once(IVec2::ZERO).chain(DISC) {
            let v = share * weight(&d);
            if !self.wet(atlas, c + d, v / AREA, now, below) {
                lost += v;
            }
        }
        lost
    }

    /// One turn for every fourth tile. Four calls cover the ground.
    pub fn step(&mut self, atlas: &mut Atlas, slice: usize, now: f32, below: Below) {
        if slice == 0 {
            self.turn += 1;
        }
        let dt = 1. / RATE;
        let mut out: Vec<(IVec2, f32)> = Vec::new();
        for i in (slice..self.tiles.len()).step_by(SLICES) {
            if !self.tiles[i].awake {
                continue;
            }
            let t = &self.tiles[i];
            let earth = t.earth;
            let corner = t.at * SIDE;
            let mut next = t.spots.clone();
            // The tiles about this one, and how many millimetres they lie above it.
            let beside: [Option<(&Tile, f32)>; 9] = std::array::from_fn(|k| {
                let at = t.at + IVec2::new(k as i32 % 3, k as i32 / 3) - 1;
                let n = &self.tiles[*self.find.get(&at)? as usize];
                Some((n, (n.height - t.height) * 1000.))
            });
            // Depth and height of any cell, taking a dry one for level.
            let look = |next: &[Spot; CELLS], c: IVec2, mine: f32| -> (f32, f32) {
                let k = index(c);
                let at: IVec2 = (c >> 4) - t.at + 1;
                if at == IVec2::ONE {
                    return (next[k].pool, t.lie[k]);
                }
                let near = beside[(at.y * 3 + at.x) as usize];
                near.map_or((0., mine), |(n, rise)| (n.spots[k].pool, n.lie[k] + rise))
            };
            let (mut change, mut busy) = (0f32, false);
            // Take the cells in four orders, so that none leads the flow.
            let flip = [self.turn & 1, self.turn >> 1 & 1].map(|b| b as i32 * (SIDE - 1));
            for n in 0..CELLS as i32 {
                let at = IVec2::new((n % SIDE) ^ flip[0], (n / SIDE) ^ flip[1]);
                let k = (at.y * SIDE + at.x) as usize;
                let s = next[k];
                if s.pool <= 1e-5 && s.sunk <= 0.3 {
                    continue;
                }
                let c = corner + at;
                let lie = t.lie[k];
                let mut moved = 0.;
                if s.pool > 0.35 {
                    let set = dryness(s.pool, now - s.born);
                    let least = REST + STIFF * set;
                    let slant = (c.x ^ c.y ^ self.turn as i32) & 1;
                    let far = if s.pool > FREE { 8 } else { 0 };
                    let ways = AROUND.iter().chain(&FAR[slant as usize][..far]);
                    for (n, &(d, part)) in ways.enumerate() {
                        let o = c + d;
                        let (pool, theirs) = look(&next, o, lie);
                        // Not across a dry place.
                        if n > 7 && (pool < FREE || look(&next, c + d / 2, lie).0 < FREE) {
                            continue;
                        }
                        let mine = next[k].pool;
                        let mut push = mine.min(lie + mine - theirs - pool);
                        // The rim of a puddle stands until it is deep enough.
                        // Its surface pulls the outline round, so hollows in
                        // it close long before points grow.
                        if pool < 0.12 && push > 0.2 * STAND {
                            let wet = |a: &&IVec2| look(&next, o + **a, lie).0 >= 0.12;
                            let share = DISC.iter().filter(wet).count() as f32 / DISC.len() as f32;
                            push -= STAND * hold(o) * (2. - 2.4 * share).max(0.2);
                        }
                        if push > least {
                            let v = part * push * (1. - set);
                            next[k].pool -= v;
                            moved += v;
                            if o >> 4 == t.at {
                                let near = &mut next[index(o)];
                                let held = near.pool + near.sunk;
                                near.born = now - (now - near.born) * held / (held + v);
                                near.pool += v;
                            } else {
                                out.push((o, v));
                            }
                        }
                    }
                }
                let n = &mut next[k];
                let room = (1. - n.sunk / DEEP).max(0.02);
                let sink = (earth * SINK * room * dt).min(n.pool);
                n.pool -= sink;
                n.sunk += sink;
                // Damp earth passes a little on to the earth beside it.
                if n.sunk > 0.3 {
                    for (d, _) in &AROUND[..4] {
                        let o = c + d;
                        if o >> 4 != t.at {
                            continue;
                        }
                        let v = 0.018 * (next[k].sunk - next[index(o)].sunk - 0.22);
                        if v > 0.0004 {
                            next[k].sunk -= v;
                            let near = &mut next[index(o)];
                            let held = near.pool + near.sunk;
                            near.born = now - (now - near.born) * held / (held + v);
                            near.sunk += v;
                            change = change.max(v);
                            busy = true;
                        }
                    }
                }
                change = change.max(moved + sink);
                busy |= moved > 0. || sink > 1e-5;
            }
            let t = &mut self.tiles[i];
            t.spots = next;
            t.awake = busy;
            if change > 0.02 {
                atlas.touch(t.page);
            } else if change > 0.0015 {
                atlas.touch_late(t.page);
            }
        }
        for (c, v) in out {
            if !self.wet(atlas, c, v, now, below) {
                self.forgotten += f64::from(v * AREA);
            }
        }
    }

    /// World bounds and cells per metre, then the corner of the grid.
    pub fn head(&self) -> [Vec4; 2] {
        let Some(origin) = self.origin.filter(|_| !self.tiles.is_empty()) else {
            return [Vec4::splat(1e9), Vec4::splat(-1e9)];
        };
        // Grass above the ground can carry some of it.
        [
            (self.lo - Vec3::Z * 0.08).extend(origin.x),
            (self.hi + Vec3::Z * 0.22).extend(origin.y),
        ]
    }

    pub fn write(&self, tile: u16, now: f32, words: &mut [u32; WORDS]) {
        let t = &self.tiles[tile as usize];
        for (k, s) in t.spots.iter().enumerate() {
            words[2 * k] = pack(s.pool, s.pool, now, s.born);
            words[2 * k + 1] = pack(s.sunk, t.earth, now, s.born);
        }
    }
}

/// How well the edge of a puddle holds at this cell. Dust, scratches and
/// pores of every size let it through here and stop it there.
fn hold(cell: IVec2) -> f32 {
    let at = |per, k| wander(cell, per, k);
    0.68 + 0.36 * at(0.37, 3.) + 0.28 * at(0.13, 9.) + 0.14 * at(0.045, 21.)
}

/// Smooth noise with `per` periods for each cell. Every `k` lies at another
/// angle, so that nothing follows the rows of cells.
fn wander(cell: IVec2, per: f32, k: f32) -> f32 {
    let p = Vec2::from_angle(0.5 + 0.7 * k).rotate(cell.as_vec2());
    drift(p.extend(0.) * per + k)
}

fn smooth(a: f32, b: f32, x: f32) -> f32 {
    let t = ((x - a) / (b - a)).clamp(0., 1.);
    t * t * (3. - 2. * t)
}

#[cfg(test)]
mod tests {
    use super::*;

    const LEVEL: Below = &|_| (0., 0.);

    fn settle(ground: &mut Ground, atlas: &mut Atlas, seconds: f32, now: &mut f32, below: Below) {
        for i in 0..(seconds * RATE) as usize * SLICES {
            *now += 1. / (RATE * SLICES as f32);
            ground.step(atlas, i % SLICES, *now, below);
        }
    }

    /// Wet cells, their middle, and the farthest and nearest rim.
    fn outline(ground: &Ground) -> (usize, Vec2, f32, f32) {
        let mut cells = Vec::new();
        for t in &ground.tiles {
            for (k, s) in t.spots.iter().enumerate() {
                if s.pool + s.sunk > 0.06 {
                    let c = t.at * SIDE + IVec2::new(k as i32 % SIDE, k as i32 / SIDE);
                    cells.push(c.as_vec2() * STEP);
                }
            }
        }
        let middle = cells.iter().sum::<Vec2>() / cells.len() as f32;
        // Radius in 24 directions.
        let mut rim = [0f32; 24];
        for p in &cells {
            let d = *p - middle;
            let turn = (d.y.atan2(d.x) / std::f32::consts::TAU + 1.).fract();
            let r = &mut rim[(turn * 24.) as usize % 24];
            *r = r.max(d.length());
        }
        let far = rim.iter().fold(0f32, |a, &b| a.max(b));
        let near = rim.iter().fold(9f32, |a, &b| a.min(b));
        (cells.len(), middle, far, near)
    }

    #[test]
    fn a_drop_from_one_metre_leaves_a_stain_as_wide_as_a_thumb() {
        let (mut g, mut a) = (Ground::default(), Atlas::new());
        let fall = Vec3::NEG_Z * 4.4;
        assert_eq!(
            g.splash(&mut a, Vec3::ZERO, Vec3::Z, fall, 40., 0., LEVEL),
            0.
        );
        assert!((g.volume() - 40.).abs() < 0.01);
        let (_, _, far, near) = outline(&g);
        assert!(near > 0.005 && far < 0.013, "{near} {far}");
    }

    #[test]
    fn a_puddle_is_round_keeps_its_volume_and_comes_to_rest() {
        let (mut g, mut a, mut now) = (Ground::default(), Atlas::new(), 0.);
        for _ in 0..300 {
            let p = Vec3::new(0.001, 0.0005, 0.);
            g.splash(&mut a, p, Vec3::Z, Vec3::NEG_Z * 2., 40., now, LEVEL);
            settle(&mut g, &mut a, 0.1, &mut now, LEVEL);
        }
        settle(&mut g, &mut a, 60., &mut now, LEVEL);
        assert!((g.volume() - 12_000.).abs() < 0.5, "{}", g.volume());
        let (cells, _, far, near) = outline(&g);
        let depth = 12_000. / (cells as f32 * AREA);
        assert!((0.8..2.2).contains(&depth), "{depth} mm deep");
        // It has lobes, but it puts out no arms.
        assert!(near / far > 0.5, "ragged outline, {near} to {far}");
        assert!(!g.awake());
    }

    #[test]
    fn blood_runs_down_a_slope_and_sinks_into_earth() {
        let slope: Below = &|p| (0.08 * p.x, 0.);
        let (mut g, mut a, mut now) = (Ground::default(), Atlas::new(), 0.);
        for _ in 0..200 {
            g.seep(&mut a, Vec2::splat(0.001), 40., now, slope);
            settle(&mut g, &mut a, 0.1, &mut now, slope);
        }
        // It stretches downhill from where it falls and hardly to the sides.
        let (_, middle, far, near) = outline(&g);
        assert!(middle.x < -0.009 && middle.y.abs() < 0.004, "{middle}");
        assert!(far > 1.15 * near, "{near} {far}");

        let earth: Below = &|_| (0., 1.);
        let (mut g, mut a, mut now) = (Ground::default(), Atlas::new(), 0.);
        g.splash(
            &mut a,
            Vec3::ZERO,
            Vec3::Z,
            Vec3::NEG_Z * 4.,
            40.,
            0.,
            earth,
        );
        settle(&mut g, &mut a, 12., &mut now, earth);
        let standing: f32 = g
            .tiles
            .iter()
            .flat_map(|t| t.spots.iter())
            .map(|s| s.pool)
            .sum();
        assert!(standing * AREA < 1., "{standing}");
        assert!((g.volume() - 40.).abs() < 0.01);
    }

    #[test]
    fn a_full_ground_forgets_its_oldest_blood_first() {
        let (mut g, mut a, mut now) = (Ground::default(), Atlas::new(), 0.);
        let place = |i: usize| Vec2::new((i % 64) as f32, (i / 64) as f32) * EDGE + 0.5 * EDGE;
        for i in 0..GROUND + 200 {
            let rest = g.seep(&mut a, place(i), 5., now, LEVEL);
            assert_eq!(rest, 0., "tile {i}");
            settle(&mut g, &mut a, 0.2, &mut now, LEVEL);
        }
        assert_eq!(g.tiles(), GROUND);
        let total = 5. * (GROUND + 200) as f64;
        assert!((g.volume() + g.forgotten - total).abs() < 0.1);
        let last = g.cell(place(GROUND + 199)) >> 4;
        let first = g.cell(place(0)) >> 4;
        assert!(g.find.contains_key(&last) && !g.find.contains_key(&first));
    }
}
