//! Mail on a padded coat. It has no threads of its own and lies on those of
//! the coat. Where it hangs free it goes on a little when the coat stops or
//! turns, swings back and comes to rest where it lay.
use super::{Field, Grid, Lane, Points, asset::Node};
use glam::Quat;

/// How fast free mail swings back, in radians a second, and the share of its
/// speed that the links lose to each other meanwhile.
const SWING: f32 = 15.;
const LOSS: f32 = 0.4;
/// The farthest that a link slides over the padding, in metres.
const SLIDE: f32 = 0.012;
/// How round the padding is on which it slides, in metres.
const ROUND: f32 = 0.06;
/// Mail on cloth that can move so far by itself hangs quite free, in metres.
const FREE: f32 = 0.03;

pub(super) struct Over {
    /// From nothing where the mail lies close to one where it hangs free.
    free: Vec<f32>,
    /// How far it has slid and how fast it slides now.
    slid: Field,
    speed: Field,
    /// How fast the coat went before this step.
    was: Field,
}

impl Over {
    pub fn new(grid: &Grid, nodes: &[Node]) -> Self {
        let field = || Field::new(grid.size);
        let mut free = vec![0.; grid.size];
        for (&i, node) in grid.slot.iter().zip(nodes) {
            free[i as usize] = (node.travel / FREE).min(1.);
        }
        Self {
            free,
            slid: field(),
            speed: field(),
            was: field(),
        }
    }

    /// It lies where it was fitted, on a coat that moves like this.
    pub fn start(&mut self, v: &Field) {
        self.slid.clear();
        self.speed.clear();
        self.was.copy(v);
    }

    pub fn change_basis(&mut self, grid: &Grid, turn: Quat) {
        for &i in &grid.slot {
            for field in [&mut self.slid, &mut self.speed, &mut self.was] {
                field.set(i as usize, turn * field.get(i as usize));
            }
        }
    }

    /// The coat has gone on by one step. The mail keeps its own speed as far
    /// as its weight lets it.
    #[inline(always)]
    pub fn step(&mut self, grid: &Grid, v: &Field, normal: &Field, dt: f32) {
        let (h, pull) = (Lane::all(dt), Lane::all(SWING * SWING * dt));
        let keep = Lane::all(1. / (1. + 2. * LOSS * SWING * dt));
        let (one, most) = (Lane::all(1.), Lane::all(3. * SLIDE));
        for &[i, _] in &grid.lanes {
            let i = i as usize;
            let (n, v) = (normal.load(i), v.load(i));
            let slid = self.slid.load(i);
            let push = (self.was.load(i) - v) * Lane::load(&self.free, i);
            let speed = (self.speed.load(i) + push - slid * pull) * keep;
            let speed = speed - n * speed.dot(n);
            let slid = slid + speed * h;
            let slid = slid - n * slid.dot(n);
            self.slid.store(i, slid * (most / slid.length()).min(one));
            self.speed.store(i, speed);
            self.was.store(i, v);
        }
    }

    /// From a node of the coat to the mail that belongs to it. The farther it
    /// slides, the harder it is held, and the padding lifts it.
    #[inline(always)]
    pub fn off(&self, i: usize, n: Points) -> Points {
        let slid = self.slid.load(i);
        let one = Lane::all(1.);
        let slid = slid * (one / (one + slid.length() * Lane::all(1. / SLIDE)));
        slid + n * (slid.dot(slid) * Lane::all(0.5 / ROUND))
    }
}
