//! Blood in cloth. Yarns pull it along warp and weft until they are full.
//! What they cannot hold runs down the outside, reaches the next garment or
//! gathers along a hem. Every exchange leaves one cell and enters another.
use super::{
    carry::{Bodies, down},
    field::{Field, Lane, coat_of},
    sheet::{Cell, Sheet},
};
use crate::{
    combat::flesh::Lost,
    people::{Rigid, Weights},
    scene::ROOMS,
};
use glam::Vec3;
use std::sync::Arc;

/// Turns per second in which every wet cell is visited once.
pub(super) const RATE: f32 = 15.;
/// The work of one turn is shared between this many ticks.
pub(super) const SLICES: usize = 4;
/// Wet cells followed at once on one body. More blood stays where it is.
const NODES: usize = 24576;
/// Cells that take their turn together.
const BLOCK: usize = 64;
const UNKNOWN: u16 = u16::MAX;
const LINKS: usize = NODES * 9;
/// Pull of gravity on blood inside the yarns, per millimetre of height.
const HEAD: f32 = 1. / 60.;
/// Speed of a loose film, per millimetre and second for a square film.
const RUN: f32 = 420.;
/// Seconds until still blood in cloth has set.
const SET: f32 = 75.;

#[derive(Clone, Copy)]
struct Link {
    to: u32,
    /// Width of the passage over its length.
    k: f32,
    /// Direction and distance in millimetres. Zero between two garments.
    way: Vec3,
    /// One over the area of the other cell.
    inverse: f32,
}

struct Node {
    cell: u32,
    first: u32,
    count: u8,
    coat: u8,
    awake: bool,
    /// It went with a limb. What it holds stays in it.
    off: bool,
    place: u32,
    area: f32,
    vary: f32,
    /// Ease of a film here. Neighbouring streaks run at different speeds.
    ease: f32,
    normal: Vec3,
    point: Vec3,
}

/// One brick of cloth, which moves as a rigid patch.
struct Place {
    coat: u8,
    brick: u32,
    weights: Weights,
    now: Rigid,
    down: Vec3,
    /// Height of the ground below it.
    ground: f32,
    turn: u32,
}

/// Blood that has reached an edge with nothing below it.
pub(super) struct Drain {
    pub coat: usize,
    pub volume: f32,
    /// In the space of the mesh, and in the world.
    pub point: Vec3,
    pub normal: Vec3,
    pub at: Vec3,
}

/// Blood pressed out against the ground.
pub(super) struct Press {
    pub at: Vec3,
    pub volume: f32,
}

#[derive(Default)]
struct Half {
    nodes: Vec<Node>,
    links: Vec<Link>,
    places: Vec<Place>,
    /// Slices in a row in which nothing has moved. After all of them there is
    /// nothing to do here until more blood comes.
    quiet: usize,
}

pub(super) struct Seep {
    /// One for the clothes in each room.
    halves: [Half; ROOMS],
    /// Number of the place of each brick, for each garment.
    known: Vec<Vec<u16>>,
    /// Node number plus one for each cell, and how full each cell is.
    node: Lane<u32>,
    full: Lane<f32>,
    moves: Vec<(u32, f32)>,
    losses: Vec<(u32, f32)>,
    wetted: Vec<u32>,
    turn: u32,
}

/// Finds what carries a piece of a garment, which is the nearest skin.
#[derive(Clone, Copy)]
pub(super) struct Hang<'a> {
    pub sheets: &'a [Arc<Sheet>],
    /// Joint weights at a place on the skin of one man.
    pub skin: &'a dyn Fn(usize, Vec3) -> Weights,
    /// What each of them has lost.
    pub lost: &'a [Vec<Lost>; ROOMS],
}

impl Hang<'_> {
    /// Whether this place on a man has come off with a limb.
    pub fn off(&self, coat: usize, p: Vec3) -> bool {
        let man = coat / 4;
        let joint = || (self.skin)(man, p).dominant();
        self.lost[man].iter().any(|lost| lost.holds(p, joint))
    }

    fn weights(&self, coat: usize, brick: u32) -> Weights {
        let (point, normal) = self.sheets[coat].middle(brick);
        let body = &self.sheets[coat / 4 * 4];
        let found = (0..24).find_map(|i| body.touch(point - normal * (0.0025 * i as f32)));
        (self.skin)(coat / 4, found.map_or(point, |(_, c)| c.point))
    }
}

fn noise(x: u32) -> f32 {
    let mut h = x.wrapping_mul(0x9e37_79b1) ^ 0x5bd1_e995;
    h = (h ^ (h >> 15)).wrapping_mul(0x85eb_ca6b);
    ((h ^ (h >> 13)) & 0xffff) as f32 / 65535.
}

/// Smooth noise between zero and one with a period of one unit.
pub(super) fn drift(p: Vec3) -> f32 {
    let cell = p.floor();
    let t = p - cell;
    let t = t * t * (3. - 2. * t);
    let c = cell.as_ivec3();
    let at = |x: i32, y: i32, z: i32| {
        noise(
            ((c.x + x) as u32).wrapping_mul(73_856_093)
                ^ ((c.y + y) as u32).wrapping_mul(19_349_663)
                ^ ((c.z + z) as u32).wrapping_mul(83_492_791),
        )
    };
    let row = |y, z| at(0, y, z) + (at(1, y, z) - at(0, y, z)) * t.x;
    let sheet = |z| row(0, z) + (row(1, z) - row(0, z)) * t.y;
    sheet(0) + (sheet(1) - sheet(0)) * t.z
}

/// How firmly two layers of clothing lie on each other here. Folds hold
/// them apart in some places. `per` is the number of those in a metre.
pub(super) fn press(p: Vec3, per: f32) -> f32 {
    (2.3 * drift(p * per) - 0.45).clamp(0.05, 1.)
}

impl Seep {
    pub fn new(sheets: &[Arc<Sheet>]) -> Self {
        let sizes = || sheets.iter().map(|sheet| sheet.len());
        let known = sheets.iter().map(|sheet| vec![UNKNOWN; sheet.bricks()]);
        Self {
            halves: Default::default(),
            known: known.collect(),
            node: Lane::new(sizes()),
            full: Lane::new(sizes()),
            moves: Vec::with_capacity(4096),
            losses: Vec::with_capacity(4096),
            wetted: Vec::with_capacity(256),
            turn: 0,
        }
    }

    pub fn clear(&mut self) {
        for actor in 0..ROOMS {
            self.forget(actor);
        }
        self.turn = 0;
    }

    /// Nothing moves in these clothes any more.
    pub fn forget(&mut self, actor: usize) {
        let half = &mut self.halves[actor];
        for n in &half.nodes {
            self.node[n.cell as usize] = 0;
            self.full[n.cell as usize] = 0.;
            for l in &half.links[n.first as usize..][..n.count as usize] {
                self.full[l.to as usize] = 0.;
            }
        }
        for p in &half.places {
            self.known[p.coat as usize][p.brick as usize] = UNKNOWN;
        }
        half.nodes.clear();
        half.links.clear();
        half.places.clear();
    }

    /// Another garment is in the place of this one, and nothing moves in it.
    pub fn change(&mut self, coat: usize, sheet: &Sheet) {
        self.known[coat] = vec![UNKNOWN; sheet.bricks()];
        self.node.change(coat, sheet.len());
        self.full.change(coat, sheet.len());
    }

    /// A limb of this body has come off. The garments now end where `off`
    /// begins.
    pub fn lose(&mut self, actor: usize, off: impl Fn(Vec3) -> bool) {
        let half = &mut self.halves[actor];
        for node in half.nodes.iter_mut().filter(|n| !n.off) {
            node.off = off(node.point);
            for link in &mut half.links[node.first as usize..][..node.count as usize] {
                if off(node.point + link.way * 0.001) {
                    link.k = 0.;
                }
            }
        }
    }

    pub fn awake(&self) -> usize {
        self.halves
            .iter()
            .flat_map(|h| &h.nodes)
            .filter(|n| n.awake && !n.off)
            .count()
    }

    fn fill(&mut self, field: &Field, cell: usize, coat: usize) {
        let fibre = field.coats[coat].stuff.fibre().unwrap();
        let vary = 0.86 + 0.28 * noise(cell as u32);
        let room = (fibre.room(field.prime[cell]) * vary - field.solid[cell]).max(0.03);
        self.full[cell] = field.liquid[cell] / room;
    }

    /// Follow a cell from now on. Finds its neighbours along the cloth and
    /// the garment that lies against it.
    fn wake(&mut self, field: &mut Field, coat: usize, cell: u32, hang: Hang) -> bool {
        let half = coat / 4;
        let known = self.node[cell as usize];
        self.halves[half].quiet = 0;
        if known != 0 {
            self.halves[half].nodes[known as usize - 1].awake = true;
            return true;
        }
        let base = field.coats[coat].base;
        let sheet = field.coats[coat].sheet.clone();
        let id = cell - base;
        let brick = sheet.owner(id);
        if self.halves[half].nodes.len() == NODES
            || self.halves[half].links.len() + 28 > LINKS
            || !field.open(coat, brick)
        {
            return false;
        }
        let fibre = field.coats[coat].stuff.fibre().unwrap();
        let c = sheet.cell(id);
        if hang.off(coat, c.point) {
            return false;
        }
        let first = self.halves[half].links.len() as u32;
        let step = sheet.step * 1000.;
        let mut links = [Link {
            to: 0,
            k: 0.,
            way: Vec3::ZERO,
            inverse: 0.,
        }; 28];
        let mut n = 0;
        sheet.near(c.point, sheet.step, |other, to, d| {
            if to == id
                || d.normal.dot(c.normal) < 0.15
                || hang.off(coat, d.point)
                || !field.open(coat, other)
            {
                return;
            }
            let way = (d.point - c.point) * 1000.;
            let far = way.length().max(0.5 * step);
            let near = (-(far * far) / (step * step)).exp();
            // Two cells pass blood in proportion to both their areas. The
            // factor makes a plane sheet spread at the stated rate.
            let mut k = 2. * c.area * d.area / (step * step) * near / (far * far);
            if let Some((t, at)) = sheet.along_threads(id, to) {
                let t2 = t * t / t.length_squared().max(1e-12);
                let bundle = |i: usize| {
                    let row = u32::from(at[i]) / 130;
                    let r = noise(row + 7919 * (i as u32 + 1) + coat as u32 * 104_729);
                    ((2. * r - 1.) * 1.7 * fibre.grain).exp()
                };
                let straight = t2.x * t2.x + t2.y * t2.y;
                k *= (t2.x * bundle(1) + t2.y * bundle(0)) * (0.30 + 0.92 * straight);
            }
            links[n] = Link {
                to: base + to,
                k,
                way,
                inverse: 1. / d.area,
            };
            n += 1;
        });
        // The garment outside or inside this one, if it lies close enough.
        let outward = coat % 4 == 1;
        let other = if outward { coat + 1 } else { coat - 1 };
        let across = field.coats[other].sheet.clone();
        let base = field.coats[other].base;
        let toward = if outward { c.normal } else { -c.normal };
        for i in 0..7 {
            let gap = i as f32 * 0.0025;
            let Some((to, d)) = across.touch(c.point + toward * gap) else {
                continue;
            };
            if d.normal.dot(c.normal) < 0.3 {
                continue;
            }
            if field.open(other, across.owner(to)) {
                let contact = (1. - gap / 0.0185) * press(c.point, 55.);
                links[n] = Link {
                    to: base + to,
                    // Millimetres per second through a touching pair.
                    k: 0.03 * contact * c.area.min(d.area) / (fibre.wick * fibre.hold),
                    way: Vec3::ZERO,
                    inverse: 1. / d.area,
                };
                n += 1;
                self.fill(field, (base + to) as usize, other);
            }
            break;
        }
        let place = self.place(coat, brick, hang);
        let half = &mut self.halves[half];
        half.links.extend_from_slice(&links[..n]);
        half.nodes.push(Node {
            cell,
            first,
            count: n as u8,
            coat: coat as u8,
            awake: true,
            off: false,
            place,
            area: c.area,
            vary: 0.86 + 0.28 * noise(cell),
            ease: (3.4 * drift(c.point * Vec3::new(105., 105., 19.)) - 1.9).exp(),
            normal: c.normal,
            point: c.point,
        });
        self.node[cell as usize] = half.nodes.len() as u32;
        true
    }

    fn place(&mut self, coat: usize, brick: u32, hang: Hang) -> u32 {
        let places = &mut self.halves[coat / 4].places;
        let known = &mut self.known[coat][brick as usize];
        if *known != UNKNOWN {
            return u32::from(*known);
        }
        // There are fewer pages than this for all bodies together.
        *known = places.len() as u16;
        places.push(Place {
            coat: coat as u8,
            brick,
            weights: hang.weights(coat, brick),
            now: Rigid::ID,
            down: Vec3::NEG_Z,
            ground: f32::NEG_INFINITY,
            turn: u32::MAX,
        });
        places.len() as u32 - 1
    }

    /// Put blood straight into the cloth around `p`, up to `most` millimetres
    /// so that it never piles up. Returns what the cloth did not take.
    #[allow(clippy::too_many_arguments)]
    pub fn pour(
        &mut self,
        field: &mut Field,
        coat: usize,
        p: Vec3,
        radius: f32,
        volume: f32,
        most: f32,
        hang: Hang,
        mut weight: impl FnMut(&Cell) -> f32,
    ) -> f32 {
        let mut wetted = std::mem::take(&mut self.wetted);
        let rest = field.fill(coat, p, radius, volume, most, &mut wetted, |c| {
            match hang.off(coat, c.point) {
                true => 0.,
                false => weight(c),
            }
        });
        for &cell in &wetted {
            self.fill(field, cell as usize, coat);
            self.wake(field, coat, cell, hang);
        }
        self.wetted = wetted;
        rest
    }

    /// Millimetres of blood per second that a cell pressed on the skin takes.
    pub fn thirst(&self, cell: u32) -> f32 {
        0.42 * (1.08 - self.full[cell as usize]).clamp(0., 1.)
    }

    /// One slice of one body. `ground` gives the height below a point.
    #[allow(clippy::too_many_arguments)]
    pub fn step(
        &mut self,
        field: &mut Field,
        bodies: &Bodies,
        actor: usize,
        slice: usize,
        hang: Hang,
        ground: &dyn Fn(Vec3) -> f32,
        drains: &mut Vec<Drain>,
        presses: &mut Vec<Press>,
    ) {
        let dt = 1. / RATE;
        self.turn = self.turn.wrapping_add(1);
        let turn = self.turn;
        self.moves.clear();
        self.losses.clear();
        let half = &mut self.halves[actor];
        if half.quiet >= SLICES {
            return;
        }
        half.quiet += 1;
        let count = half.nodes.len();
        let blocks = (slice * BLOCK..count).step_by(SLICES * BLOCK);
        for i in blocks.flat_map(|b| b..(b + BLOCK).min(count)) {
            if !half.nodes[i].awake || half.nodes[i].off {
                continue;
            }
            half.quiet = 0;
            let node = &mut half.nodes[i];
            let place = &mut half.places[node.place as usize];
            if place.turn != turn {
                place.turn = turn;
                place.now = bodies.place(actor, place.weights);
                place.down = down(place.now);
                let at = place.now.point(node.point);
                place.ground = match bodies.high(actor, at) {
                    true => f32::NEG_INFINITY,
                    false => ground(at),
                };
            }
            let cell = node.cell as usize;
            field.follow(node.coat as usize, place.brick, cell);
            let fibre = field.coats[node.coat as usize].stuff.fibre().unwrap();
            let mut q = field.liquid[cell];
            // Greasy yarns let go of their resistance only while wet.
            let prime = &mut field.prime[cell];
            let slow = *prime < 1.;
            if slow {
                *prime = (*prime + dt / fibre.wetting * (q * 25.).min(1.)).min(1.);
            }
            let set = q * (1. - (-dt / SET).exp());
            q -= set;
            field.solid[cell] += set;
            field.liquid[cell] = q;
            let room = (fibre.room(*prime) * node.vary - field.solid[cell]).max(0.03);
            let full = q / room;
            self.full[cell] = full;
            let mobile = ((full.min(1.) - fibre.keep) / (1. - fibre.keep)).max(0.);
            let over = (q - room).max(0.);
            let loose = (over - fibre.cling).max(0.);
            if mobile <= 0. {
                node.awake = slow && q > 0.004;
                continue;
            }
            let pull = fibre.wick * fibre.hold * mobile * mobile * mobile;
            let run = RUN * node.ease * over * over * loose;
            let links = &half.links[node.first as usize..][..node.count as usize];
            let mut flows = [0f32; 28];
            let (mut total, mut fall) = (0., 0.);
            for (flow, l) in flows.iter_mut().zip(links) {
                let theirs = self.full[l.to as usize];
                let lower = place.down.dot(l.way);
                let mut f = pull * (full.min(1.) - theirs.min(1.) + HEAD * lower).max(0.);
                if lower > 0. {
                    fall += l.k * lower;
                    f += run * lower;
                } else if l.inverse > 0. && l.way == Vec3::ZERO {
                    // A film between two garments is shared at once.
                    f += pull * 14. * loose * (1.4 - theirs).max(0.);
                }
                *flow = f * l.k;
                total += *flow;
            }
            let spare = (q - fibre.keep * room).max(0.) * node.area;
            let scale = (0.36 * spare / (total * dt).max(1e-9)).min(1.);
            let mut lost = 0.;
            if total * scale * dt > 2e-5 * node.area {
                for (flow, l) in flows.iter().zip(links) {
                    let v = flow * scale * dt;
                    if v > 0. {
                        self.moves.push((l.to, v * l.inverse));
                        lost += v;
                    }
                }
            } else {
                node.awake = slow || loose > 0.;
            }
            if loose > 0. {
                let flat = place.down - node.normal * place.down.dot(node.normal);
                let slope = flat.length();
                let hem = slope > 0.3 && fall < 0.7 * slope;
                let sag = place.down.dot(node.normal) > 0.35 && loose > 0.22;
                if hem || sag {
                    let v = loose * node.area * (dt * 7.).min(0.5);
                    lost += v;
                    drains.push(Drain {
                        coat: node.coat as usize,
                        volume: v,
                        point: node.point,
                        normal: node.normal,
                        at: place.now.point(node.point),
                    });
                }
            }
            // A soaked garment under the body presses blood onto the ground.
            let at = place.now.point(node.point);
            if full > 0.7 && at.z - place.ground < 0.012 {
                let v = (0.055 * mobile * node.area * dt).min(0.3 * spare);
                lost += v;
                presses.push(Press { at, volume: v });
            }
            if lost > 0. {
                self.losses.push((i as u32, lost / node.area));
            }
        }
        for (i, depth) in self.losses.drain(..) {
            field.liquid[half.nodes[i as usize].cell as usize] -= depth;
        }
        let moves = std::mem::take(&mut self.moves);
        for &(to, depth) in &moves {
            let i = to as usize;
            field.add(i, depth);
            let known = self.node[i];
            let coat = coat_of(to);
            if known != 0 {
                self.halves[actor].quiet = 0;
                self.halves[actor].nodes[known as usize - 1].awake = true;
            } else {
                if field.liquid[i] < 0.008 || !self.wake(field, coat, to, hang) {
                    let c = &field.coats[coat];
                    field.follow(coat, c.sheet.owner(to - c.base), i);
                }
            }
            self.fill(field, i, coat);
        }
        self.moves = moves;
    }
}
