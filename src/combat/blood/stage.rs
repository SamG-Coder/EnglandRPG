//! All the blood of one encounter in fixed steps of 1/120 second. It passes
//! from wounds to skin, cloth and steel, through the air and to the ground,
//! and every transfer is booked, so none appears or vanishes.
use super::{
    atlas::{CUTS, Mail, Owner},
    bleed::{Cut, TURN, Wound},
    carry::{Bodies, G, Swing},
    droplet::{Drop, Landing},
    field::{Field, Kept, Stuff, first_of},
    floor::Floor,
    ground::{self, Below, Ground},
    run::{Bead, DT, Known, Left, Local, Runs, Swell},
    seep::{Drain, Hang, Press, SLICES, Seep, drift, press},
    sheet::{Cell, Sheet},
};
use crate::{
    combat::{Make, flesh::Lost},
    people::{Rigid, Weights, work::part},
    scene::{AT_FIRST, ROOMS, Rooms},
};
use glam::{Mat4, Quat, Vec3};
use std::sync::Arc;

pub(super) const DROPS: usize = crate::combat::DROPS;
/// Drops that shoot out of a cut neck in one turn.
const JETS: usize = 6;
/// Wounds of one man that bleed at once. A new one replaces the slightest.
const WOUNDS: usize = CUTS;
/// First blade in the list of surfaces, after four for the body in each room.
pub(super) const BLADES: usize = 4 * ROOMS;

/// Who has this surface on him or in his hand.
pub(super) fn room_of(coat: usize) -> usize {
    coat.checked_sub(BLADES).unwrap_or(coat / 4)
}

/// Wet hems on one man, and on all together. Whoever has none yet gets one all
/// the same.
const HEMS_OF_ONE: usize = 48;
const HEMS: usize = 192;
/// Microlitres that hang from a wet hem before a drop falls.
const DRIP: f32 = 38.;
/// Ticks after which a sore place gives a little more, and what share of all
/// that is in it.
const WEEPS: usize = 12;
const WEEPING: f32 = 0.035;
/// The knots of a cord are so far from its end, and so large, in metres.
const KNOTS: [f32; 2] = [0.012, 0.18];
const KNOT: f32 = 0.0042;
/// How far round a cord the skin reddens, and where that ends, in metres.
const ROUND_IT: [f32; 2] = [0.016, 0.036];
/// Half width of a resting bead from which it is a puddle, and the widest
/// that one can be. Its rim may lie as far below its middle as `BRIM` before
/// it runs over. In metres.
const PUDDLE: f32 = 0.006;
const WIDEST: f32 = 0.028;
const BRIM: f32 = 0.0018;

/// Skin, linen, wool and leather of one man, and a ball around the skin of
/// each joint.
pub(super) struct Man {
    pub sheets: [Arc<Sheet>; 4],
    pub reach: Vec<(Vec3, f32)>,
}

/// Reads one of a crowd, by his number.
type Later = Box<dyn Fn(usize) -> Option<Man> + Send>;
/// What lies on a man while he has no room, his skin first and his sword last.
/// Nothing flows meanwhile.
#[derive(Default)]
struct Away {
    coats: [Kept; 5],
    which: usize,
    volume: f64,
    wounds: Vec<Wound>,
    lost: Vec<Lost>,
}

/// What surrounds the blood during one tick.
pub(super) struct Around<'a> {
    pub bodies: &'a Bodies,
    /// Joint weights at a place on the skin of one man.
    pub skin: &'a dyn Fn(usize, Vec3) -> Weights,
    pub floor: &'a Floor,
    pub below: Below<'a>,
    /// Share of the first blood pressure that is left in each body.
    pub pressure: [f32; ROOMS],
}

/// Somebody whom a drop can meet: a ball round the skin of each joint, and
/// one round all of those.
struct Target {
    room: usize,
    all: (Vec3, f32),
    balls: Vec<(Vec3, f32)>,
}

impl Target {
    fn new(room: usize, balls: Vec<(Vec3, f32)>) -> Self {
        let own = || balls.iter().filter(|ball| ball.1 >= 0.);
        let middle = own().map(|ball| ball.0).sum::<Vec3>() / own().count().max(1) as f32;
        let far = own().map(|ball| ball.0.distance(middle) + ball.1);
        Self {
            room,
            all: (middle, far.fold(0., f32::max)),
            balls,
        }
    }
}

/// The stroke that made a cut, in the world and along the blade.
pub(super) struct Blow {
    /// Whose sword it was, unless something else has cut him.
    pub owner: Option<usize>,
    pub sword: Mat4,
    pub make: &'static Make,
    pub along: f32,
    pub velocity: Vec3,
    pub energy: f32,
}

/// A place where blood gathers before it drips.
struct Hem {
    coat: usize,
    point: Vec3,
    normal: Vec3,
    at: Vec3,
    volume: f32,
    idle: f32,
}

impl Hem {
    /// The cloth takes back what never fell. Returns what found no room.
    fn dry(&mut self, field: &mut Field) -> f32 {
        let volume = std::mem::take(&mut self.volume);
        let mut wetted = Vec::new();
        field.fill(
            self.coat,
            self.point,
            0.004,
            volume,
            9.,
            &mut wetted,
            |_| 1.,
        )
    }
}

/// A place where a whip has broken his skin. It weeps for a little while.
struct Sore {
    coat: usize,
    at: Vec3,
    normal: Vec3,
    /// Cubic millimetres that are still to come.
    left: f32,
}

#[derive(Default)]
struct Books {
    /// Everything that ever left a wound, and what found no place.
    shed: f64,
    unplaced: f64,
    landed: u32,
}

pub(super) struct Stage {
    pub field: Field,
    /// The surfaces in every room.
    sheets: Vec<Arc<Sheet>>,
    /// Every sword that somebody could have, in the order of the makes.
    rack: Vec<Arc<Sheet>>,
    /// Everybody who can bleed, and what lies on those who have no room.
    men: Vec<Option<Man>>,
    later: Later,
    away: Vec<Away>,
    /// Whose blood is followed. In all that follows a man is his room.
    pub rooms: Rooms,
    /// Limbs that have come off each man.
    lost: [Vec<Lost>; ROOMS],
    seep: Seep,
    runs: Runs,
    ground: Ground,
    pub wounds: Vec<Wound>,
    pub drops: [Option<Drop>; DROPS],
    swings: [Swing; ROOMS],
    hems: Vec<Hem>,
    left: Vec<Left>,
    drains: Vec<Drain>,
    presses: Vec<Press>,
    /// Someone has bled since the start of the encounter.
    stained: bool,
    /// How many cords have come down on anybody.
    lashes: u32,
    sores: Vec<Sore>,
    pressure: [f32; ROOMS],
    clock: f32,
    tick: u32,
    seed: u32,
    books: Books,
}

impl Stage {
    /// Everybody who can bleed, by his number, then every sword. The first
    /// two have their rooms at the start, and the first sword of the rack.
    pub fn new(men: Vec<Option<Man>>, rack: Vec<Arc<Sheet>>) -> Self {
        let kinds = [Stuff::Skin, Stuff::Linen, Stuff::Wool, Stuff::Leather];
        // Everybody brings his own when he enters.
        let bodies = (0..ROOMS).flat_map(|_| kinds);
        let blades = (0..ROOMS).map(|_| Stuff::Steel);
        let nothing = Arc::<Sheet>::default();
        let sheets = bodies.chain(blades).map(|kind| (nothing.clone(), kind));
        let sheets: Vec<_> = sheets.collect();
        let list: Vec<_> = sheets.iter().map(|s| s.0.clone()).collect();
        let mut stage = Self {
            rack,
            seep: Seep::new(&list),
            field: Field::new(sheets),
            sheets: list,
            away: men.iter().map(|_| Away::default()).collect(),
            men,
            later: Box::new(|_| None),
            rooms: [None; ROOMS],
            lost: Default::default(),
            runs: Runs::default(),
            ground: Ground::default(),
            wounds: vec![],
            drops: [None; DROPS],
            swings: Default::default(),
            hems: Vec::with_capacity(HEMS + ROOMS),
            left: Vec::new(),
            drains: Vec::new(),
            presses: Vec::new(),
            stained: false,
            lashes: 0,
            sores: vec![],
            pressure: [1.; ROOMS],
            clock: 0.,
            tick: 0,
            seed: 1368,
            books: Books::default(),
        };
        for (room, man) in AT_FIRST.into_iter().enumerate() {
            stage.enter(room, man);
        }
        stage
    }

    /// Those who are not there yet are read by this.
    pub fn with(mut self, later: Later) -> Self {
        self.later = later;
        self
    }

    /// This man has the room from now on, or nobody. All that lies on the one
    /// before goes with him and stays as it is until he comes back.
    pub fn enter(&mut self, room: usize, man: Option<usize>) {
        if self.rooms[room] == man && man.is_some() {
            return;
        }
        let coats = [0, 1, 2, 3, 4].map(|k| if k < 4 { 4 * room + k } else { BLADES + room });
        if let Some(last) = self.rooms[room] {
            let mut rest = self.runs.dry(&mut self.field, |b| coats.contains(&b.coat));
            for h in self.hems.iter_mut().filter(|h| coats.contains(&h.coat)) {
                rest += h.dry(&mut self.field);
            }
            self.hems.retain(|h| !coats.contains(&h.coat));
            self.sores.retain(|it| !coats.contains(&it.coat));
            let mut away = Away {
                coats: coats.map(|coat| self.field.keep(coat)),
                which: self.which(room),
                volume: coats.iter().map(|&coat| self.field.volume(coat)).sum(),
                lost: std::mem::take(&mut self.lost[room]),
                wounds: vec![],
            };
            for w in std::mem::take(&mut self.wounds) {
                match w.cut.actor == room {
                    true => away.wounds.push(w),
                    false => self.wounds.push(w),
                }
            }
            self.book(&away, 1.);
            self.books.unplaced += f64::from(rest);
            self.away[last] = away;
            self.seep.forget(room);
        }
        self.rooms[room] = man;
        self.swings[room] = Swing::default();
        let away = man.map(|man| std::mem::take(&mut self.away[man]));
        let away = away.unwrap_or_default();
        if let Some(who) = man.filter(|who| self.men[*who].is_none()) {
            self.men[who] = (self.later)(who);
        }
        let own = man.and_then(|man| self.men[man].as_ref());
        for (k, coat) in coats.into_iter().enumerate() {
            let sheet = match own {
                _ if k == 4 => self.rack.get(away.which).cloned(),
                own => own.map(|man| man.sheets[k].clone()),
            };
            let sheet = sheet.unwrap_or_default();
            self.field.change(coat, sheet.clone());
            self.seep.change(coat, &sheet);
            self.sheets[coat] = sheet;
        }
        // What lies under a garment is told apart by all of them.
        for (coat, kept) in coats.into_iter().zip(&away.coats) {
            self.field.lay(coat, kept);
        }
        self.book(&away, -1.);
        self.lost[room] = away.lost;
        for mut w in away.wounds {
            w.cut.actor = room;
            self.wounds.push(w);
        }
    }

    /// Nothing is left on this man or his sword, and he bleeds no more.
    pub fn wash(&mut self, man: usize) {
        let room = self.rooms.iter().position(|who| *who == Some(man));
        if let Some(room) = room {
            self.enter(room, None);
        }
        self.away[man] = Away {
            which: self.away[man].which,
            ..Away::default()
        };
        if let Some(room) = room {
            self.enter(room, Some(man));
        }
    }

    /// Whatever goes with a man is out of the books until he comes back.
    fn book(&mut self, away: &Away, sign: f64) {
        let spent: f64 = away.wounds.iter().map(|w| w.spent).sum();
        let held: f64 = away.wounds.iter().map(|w| f64::from(w.held())).sum();
        self.books.shed += sign * spent;
        self.books.unplaced += sign * (held + away.volume);
    }

    /// The number of the sword in this room.
    fn which(&self, room: usize) -> usize {
        let own = &self.sheets[BLADES + room];
        let same = |it: &Arc<Sheet>| Arc::ptr_eq(it, own);
        self.rack.iter().position(same).unwrap_or(0)
    }

    /// This is the sword he has now. What lay on the other one goes out of
    /// sight with it.
    fn take_up(&mut self, man: usize, which: usize) {
        let coat = BLADES + man;
        let sheet = &self.rack[which];
        if Arc::ptr_eq(sheet, &self.sheets[coat]) {
            return;
        }
        let sheet = sheet.clone();
        let rest = self.runs.dry(&mut self.field, |b| b.coat == coat);
        self.books.unplaced += f64::from(rest) + self.field.volume(coat);
        self.field.change(coat, sheet.clone());
        self.sheets[coat] = sheet;
        self.swings[man] = Swing::default();
    }

    pub fn clear(&mut self) {
        if !self.stained {
            self.begin();
            return;
        }
        self.field.clear();
        self.lost = Default::default();
        self.seep.clear();
        self.runs.clear();
        self.ground = Ground::default();
        self.wounds.clear();
        self.drops = [None; DROPS];
        self.swings = Default::default();
        self.hems.clear();
        self.sores.clear();
        (self.stained, self.lashes) = (false, 0);
        self.pressure = [1.; ROOMS];
        (self.clock, self.tick, self.seed) = (0., 0, 1368);
        self.begin();
        self.books = Books::default();
    }

    /// Nothing lies on anybody, and the first two have their rooms.
    fn begin(&mut self) {
        // Whoever comes in now brings nothing along, and whoever goes leaves
        // nothing for later.
        self.away.fill_with(Away::default);
        for (room, man) in AT_FIRST.into_iter().enumerate() {
            if self.rooms[room] != man {
                self.enter(room, man);
            }
        }
        self.away.fill_with(Away::default);
    }

    fn random(&mut self) -> f32 {
        self.seed = self
            .seed
            .wrapping_mul(1_664_525)
            .wrapping_add(1_013_904_223);
        (self.seed >> 8) as f32 / 16_777_216.
    }

    /// Let a drop go. Returns the volume again when the air is full.
    fn throw(&mut self, position: Vec3, velocity: Vec3, volume: f32) -> f32 {
        if volume <= 0. {
            return 0.;
        }
        let Some(slot) = self.drops.iter_mut().find(|d| d.is_none()) else {
            return volume;
        };
        *slot = Some(Drop {
            position,
            velocity,
            volume,
            age: 0.,
        });
        0.
    }

    /// The same for a drop that cannot stay where it is. It lands at once.
    fn emit(&mut self, position: Vec3, velocity: Vec3, volume: f32, below: Below) {
        let rest = self.throw(position, velocity, volume);
        if rest > 0. {
            let p = position.truncate();
            self.splash(p.extend(below(p).0), Vec3::Z, Vec3::NEG_Z * 2., rest, below);
        }
    }

    fn splash(&mut self, point: Vec3, normal: Vec3, velocity: Vec3, volume: f32, below: Below) {
        let (atlas, now) = (&mut self.field.atlas, self.field.now);
        let rest = self
            .ground
            .splash(atlas, point, normal, velocity, volume, now, below);
        self.books.unplaced += f64::from(rest);
    }

    /// The edge has gone through skin. Marks the blade, the lips and the
    /// cloth, throws a little and leaves a wound that goes on bleeding. A
    /// second report of the same stroke only adds to it.
    pub fn strike(
        &mut self,
        cut: Cut,
        blow: &Blow,
        bodies: &Bodies,
        skin: &dyn Fn(usize, Vec3) -> Weights,
    ) {
        self.stained = true;
        if let Some(owner) = blow.owner {
            self.take_up(owner, blow.make.index());
        }
        let same = self.wounds.iter().position(|w| {
            w.cut.actor == cut.actor
                && w.cut.joint == cut.joint
                && w.age < 0.6
                && w.cut.entry.distance(cut.entry) < 0.05
        });
        let i = if let Some(i) = same {
            self.wounds[i].deepen(cut, &self.field);
            i
        } else {
            let own = (0..self.wounds.len()).filter(|&i| self.wounds[i].cut.actor == cut.actor);
            let own: Vec<_> = own.collect();
            if own.len() >= WOUNDS {
                let rate = |i: usize| self.wounds[i].flow(1.);
                let least = own.into_iter().min_by(|&a, &b| rate(a).total_cmp(&rate(b)));
                let least = least.expect("he has some");
                let old = self.wounds.remove(least);
                self.books.shed += old.spent;
                self.books.unplaced += f64::from(old.held());
            }
            let seed = self.random() * 40.;
            let mut wound = Wound::open(cut, &self.field, seed);
            wound.trim(|p| self.off(4 * cut.actor, p, skin));
            self.wounds.push(wound);
            self.wounds.len() - 1
        };
        let cut = self.wounds[i].cut;
        let seed = self.wounds[i].seed;
        let place = bodies.place(cut.actor, skin(cut.actor, cut.entry));
        if let Some(owner) = blow.owner {
            self.mark_blade(&cut, owner, blow, seed, same.is_none());
        }
        self.wipe(&cut, blow, place, seed);

        // Most of what flies follows the blade. Cloth holds back the rest.
        let forward = blow.velocity.normalize_or(Vec3::X);
        let spine = blow.sword.z_axis.truncate();
        let mouth = self.wounds[i].mouth().map_or(cut.entry, |m| m.0);
        let point = place.point(mouth);
        let normal = place.rotation * -cut.inward;
        let spurts = if self.wounds[i].spurts() { 1.6 } else { 1. };
        let count = ((4. + 14. * blow.energy) * spurts) as usize;
        for _ in self.wounds[i].thrown..count {
            let s = (self.random() - 0.5) * cut.length;
            // Many are fine, and a few leave a stain as wide as a thumbnail.
            let r = self.random();
            let volume = 0.5 + 38. * r * r * r;
            let aside =
                spine * (self.random() - 0.5) + spine.cross(forward) * (self.random() - 0.5);
            let velocity = forward * (0.5 + 1.7 * self.random())
                + aside * (0.8 + blow.energy)
                + normal * (0.35 + 0.9 * self.random())
                + Vec3::Z * (0.7 * self.random() - 0.2);
            let rest = self.throw(point + spine * s + normal * 0.012, velocity, volume);
            self.books.shed += f64::from(volume - rest);
        }
        let thrown = &mut self.wounds[i].thrown;
        *thrown = count.max(*thrown);
    }

    /// This line on the sheet itself, which is not further than 25 mm from it,
    /// with a point on every centimetre.
    fn laid(&self, coat: usize, line: &[Vec3]) -> Vec<Vec3> {
        let sheet = &self.field.coats[coat].sheet;
        let mut laid = vec![];
        for part in line.windows(2) {
            let count = (part[0].distance(part[1]) * 100.).ceil().max(1.) as usize;
            for k in 0..count {
                let p = part[0].lerp(part[1], k as f32 / count as f32);
                let mut best = (0.025f32, None);
                sheet.near(p, best.0, |_, _, c| {
                    let far = c.point.distance(p);
                    if far < best.0 {
                        best = (far, Some(c.point));
                    }
                });
                laid.extend(best.1);
            }
        }
        // It does not follow every single cell.
        for _ in 0..3 {
            let was = laid.clone();
            for (k, p) in was.windows(3).enumerate() {
                laid[k + 1] = 0.25 * (p[0] + p[2]) + 0.5 * p[1];
            }
        }
        laid
    }

    /// One stroke of a whip on the bare back of this man, each line from the end
    /// of a cord on. A cord leaves two red lines with a pale one between them.
    /// Where it came down hardest, under its knots, and where others have hit
    /// him before, the skin breaks.
    pub fn lash(&mut self, room: usize, lines: &[Vec<Vec3>]) {
        self.stained = true;
        let coat = 4 * room;
        let lines: Vec<_> = lines.iter().map(|line| self.laid(coat, line)).collect();
        for line in lines.iter().filter(|line| line.len() > 1) {
            let seed = self.random() * 40.;
            // It never comes down along its whole length at once.
            let begins = 0.015 + 0.05 * self.random();
            let whole: f32 = line.windows(2).map(|p| p[0].distance(p[1])).sum();
            // How far a place is from the cord, and how far along it.
            let off = |p: Vec3| {
                let mut from = 0.;
                let mut near = (f32::INFINITY, 0.);
                for part in line.windows(2) {
                    let way = part[1] - part[0];
                    let t = (p - part[0]).dot(way) / way.length_squared().max(1e-9);
                    let t = t.clamp(0., 1.);
                    let far = p.distance(part[0] + way * t);
                    if far < near.0 {
                        near = (far, from + t * way.length());
                    }
                    from += way.length();
                }
                near
            };
            // Those before have made him sore.
            let sore = (self.lashes as f32 / 18.).min(1.);
            let depth = |c: &Cell| {
                let (far, along) = off(c.point);
                if far > ROUND_IT[1] {
                    return 0.;
                }
                let bump = |x: f32| (-x * x).exp();
                let ends = [along / begins, (whole - along) / 0.06];
                let ends = ends.map(|t| part(0., 1., t));
                let hard = 1. - 0.45 * along / whole;
                let uneven = 0.55 + 0.7 * drift(Vec3::new(along * 45., seed, 0.));
                let share = ends[0] * ends[1] * hard * uneven;
                // Two lines beside the cord, closer together where it lay less
                // hard. All round them his skin reddens, here more than there.
                let apart = 0.0033 * (0.35 + 0.65 * ends[0] * ends[1]);
                let lines = 0.022 * bump((far - apart) / 0.0012) + 0.0035 * bump(far / 0.0062);
                let patchy = 0.45 + 0.9 * drift(c.point * 85.);
                let round = 0.0022 * patchy * bump(far / ROUND_IT[0]) * hard * ends[0].max(0.3);
                // Blood comes through where that was worst, in fine threads.
                let fine = drift(c.point * 620.);
                let knot = KNOTS.map(|at| bump((along - at).hypot(far) / KNOT));
                let knot = (knot[0] + knot[1]) * (0.35 + 0.65 * sore);
                let torn = share + 0.45 * fine - 0.98 + 0.42 * sore;
                let raw = torn.max(0.) * bump(far / 0.0016) + 0.30 * knot * (0.3 + fine).max(0.);
                share * lines + round + 0.16 * raw
            };
            let low = line.iter().fold(Vec3::INFINITY, |low, p| low.min(*p));
            let high = line.iter().fold(Vec3::NEG_INFINITY, |high, p| high.max(*p));
            let radius = 0.5 * low.distance(high) + ROUND_IT[1];
            let mut cells = vec![];
            let volume =
                (self.field).paint(coat, 0.5 * (low + high), radius, |i| cells.push(i), depth);
            self.books.shed += f64::from(volume);
            self.field.set(&cells);
            self.lashes += 1;
            // The second knot is where it bleeds first. Later it does so in
            // other places as well.
            for at in [KNOTS[1], whole * self.random()] {
                let [often, r] = [self.random(), self.random()];
                if often > 0.10 + 0.55 * sore || at > whole {
                    continue;
                }
                let k = ((at / whole) * (line.len() - 1) as f32) as usize;
                let sheet = &self.field.coats[coat].sheet;
                if let Some((_, cell)) = sheet.touch(line[k]) {
                    self.sores.push(Sore {
                        coat,
                        at: cell.point,
                        normal: cell.normal,
                        left: 14. + 60. * r * r,
                    });
                }
            }
        }
    }

    /// Hours have gone by, and all that lies on anybody has dried.
    pub fn dry(&mut self, seconds: f32) {
        let mut rest = self.runs.dry(&mut self.field, |_| true);
        for mut h in std::mem::take(&mut self.hems) {
            rest += h.dry(&mut self.field);
        }
        self.books.unplaced += f64::from(rest);
        self.sores.clear();
        self.field.age(seconds);
    }

    /// The last cut has gone right through a limb. What lies on that dries on
    /// it. From now on his skin and clothes end at the stump, and so does the
    /// way of everything that runs down over them.
    pub fn lose(&mut self, man: usize, lost: Lost, skin: &dyn Fn(usize, Vec3) -> Weights) {
        let off = |p: Vec3| lost.holds(p, || skin(man, p).dominant());
        let far = |w: &Wound| lost.past(w.cut.entry).abs();
        let own = self.wounds.iter_mut().filter(|w| w.cut.actor == man);
        let mut own: Vec<&mut Wound> = own.collect();
        let near = (0..own.len())
            .filter(|&i| lost.moves(own[i].cut.joint) && far(&*own[i]) < 0.12)
            .min_by(|&a, &b| far(&*own[a]).total_cmp(&far(&*own[b])));
        for (i, w) in own.iter_mut().enumerate() {
            if near == Some(i) {
                w.sever(&lost, &self.field);
            } else {
                w.trim(off);
            }
        }
        let there = |b: &Bead| b.coat < BLADES && b.coat / 4 == man && off(b.at);
        let mut rest = self.runs.dry(&mut self.field, there);
        for h in &mut self.hems {
            if h.coat / 4 == man && off(h.point) {
                rest += h.dry(&mut self.field);
            }
        }
        self.hems.retain(|h| h.volume > 0.);
        self.books.unplaced += f64::from(rest);
        self.seep.lose(man, off);
        self.lost[man].push(lost);
    }

    /// Whether this place on a man has come off with a limb.
    fn off(&self, coat: usize, p: Vec3, skin: &dyn Fn(usize, Vec3) -> Weights) -> bool {
        let hang = Hang {
            sheets: &self.sheets,
            skin,
            lost: &self.lost,
        };
        hang.off(coat, p)
    }

    /// A wet, streaked film where the blade went through, and beads along
    /// the edge that the cut wiped last.
    fn mark_blade(&mut self, cut: &Cut, owner: usize, blow: &Blow, seed: f32, fresh: bool) {
        let coat = BLADES + owner;
        let local = blow.sword.transpose().transform_vector3(blow.velocity);
        let lead = if local.x < 0. { -1. } else { 1. };
        let make = blow.make;
        let z = make.reach(blow.along);
        // The streak was drawn for a blade as long and as wide as IX.13.
        let [long, broad] = [make.length() / 0.695, make.half_width(0.) / 0.0218];
        let half = 0.5 * cut.length + 0.016;
        let deep = cut.depth.max(0.004);
        let depth = |c: &Cell| {
            let p = c.point;
            // How far this place is from the end of the cut, and how far
            // behind the leading edge of the flat.
            let end = half - (p.z - z).abs();
            let width = broad * (0.022 - 0.014 * ((p.z - 0.06) / (0.62 * long)).clamp(0., 1.));
            let behind = width - lead * p.x;
            if p.z < 0.045 || end < 0. || behind > 1.6 * deep {
                return 0.;
            }
            // The draw of the cut pulls it out along the blade and a little
            // across. The lips and the cloth wipe most of it off again, here
            // more than there.
            let face = if c.normal.y < 0. { 0. } else { 31. };
            let turn = lead * (0.12 + 0.22 * (seed * 7.3).fract());
            let (s, w) = (p.z + turn * p.x, p.x - turn * p.z);
            let at = |across: f32, along: f32, k: f32| {
                drift(Vec3::new(w * across, s * along, seed + k + face))
            };
            let streak = 0.55 * at(230., 13., 0.) + 0.45 * at(520., 31., 4.);
            let patch = at(95., 42., 9.);
            let end = end / (0.016 + 0.055 * at(210., 24., 17.));
            let body = (deep * (0.35 + 1.2 * at(60., 33., 23.)) - behind) / 0.008;
            let kept = (1.6 * streak + 1.4 * patch - 1.0).clamp(0., 1.3);
            let soft = |x: f32| {
                let x = x.clamp(0., 1.);
                x * x * (3. - 2. * x)
            };
            0.17 * kept * kept * kept * soft(end) * soft(body)
        };
        let radius = half + 0.03;
        let volume = self.field.paint(coat, Vec3::Z * z, radius, |_| (), depth);
        self.books.shed += f64::from(volume);
        if !fresh {
            return;
        }
        let count = (2. + 40. * cut.length.min(0.14)) as usize;
        for _ in 0..count {
            let s = (self.random() * 2. - 1.) * half;
            let face = if self.random() < 0.5 { -1. } else { 1. };
            let x = lead * (0.2 + 0.7 * self.random()) * broad * (0.021 - 0.018 * blow.along);
            let at = Vec3::new(x, face * 0.0025, (z + s).min(make.steel[1] - 0.004));
            let volume = 0.7 + 5. * self.random() * self.random();
            if let Some((p, n)) = self.field.coats[coat].sheet.settle(at, Vec3::Y * face) {
                self.runs.place(coat, p, n, volume);
                self.books.shed += f64::from(volume);
            }
        }
    }

    /// The flat drags a little over the surface beside the cut.
    fn wipe(&mut self, cut: &Cut, blow: &Blow, place: Rigid, seed: f32) {
        let motion = place.rotation.conjugate() * blow.velocity;
        let slide = motion.reject_from(cut.inward).normalize_or_zero();
        let across = cut.along.cross(cut.inward).normalize_or(Vec3::X);
        let base = 4 * cut.actor;
        let over = self.field.over(base, cut.entry, -cut.inward);
        let coat = over.unwrap_or(base);
        let reach = 0.5 * cut.length + 0.03;
        let depth = |c: &Cell| {
            let r = c.point - cut.entry;
            let (s, w) = (r.dot(cut.along), r.dot(across));
            let toward = if slide.dot(across) < 0. { -w } else { w };
            if c.normal.dot(cut.inward) > -0.1
                || s.abs() > 0.5 * cut.length
                || !(-0.004..0.038).contains(&toward)
            {
                return 0.;
            }
            let fine = drift(Vec3::new(s * 330., w * 30., seed));
            let broad = drift(Vec3::new(s * 80., w * 18., seed + 5.));
            let far = 0.006 + 0.032 * broad * broad;
            let fade = if toward < 0. {
                1. + toward / 0.004
            } else {
                1. - toward / far
            };
            let end = ((0.5 * cut.length - s.abs()) / 0.012).clamp(0., 1.);
            0.055 * fade.clamp(0., 1.) * end * fine * fine
        };
        let volume = self.field.paint(coat, cut.entry, reach, |_| (), depth);
        self.books.shed += f64::from(volume);
    }

    #[cfg(test)]
    pub fn fill_up(&mut self) {
        self.field.atlas.fill_up();
    }

    pub fn advance(
        &mut self,
        dt: f32,
        (swords, makes): ([Mat4; ROOMS], [&'static Make; ROOMS]),
        around: &Around,
    ) {
        for (man, make) in makes.into_iter().enumerate() {
            self.take_up(man, make.index());
        }
        if !self.stained {
            return;
        }
        for (swing, now) in self.swings.iter_mut().zip(swords) {
            swing.follow(now, dt);
        }
        self.pressure = around.pressure;
        // Whole ticks only, so the picture rate cannot change the result.
        self.clock += dt;
        while self.clock > 0.999 * DT {
            self.clock -= DT;
            self.step(around);
        }
    }

    fn step(&mut self, around: &Around) {
        self.tick = self.tick.wrapping_add(1);
        let tick = self.tick as usize;
        self.field.now = tick as f32 * DT;
        for i in 0..self.wounds.len() {
            if (tick + i).is_multiple_of(8) {
                self.bleed(i, around);
            }
        }
        if tick.is_multiple_of(WEEPS) {
            self.weep();
        }
        self.run(around);
        self.soak(tick, around);
        self.fly(around);
        if tick.is_multiple_of(2) {
            let (atlas, now) = (&mut self.field.atlas, self.field.now);
            self.ground
                .step(atlas, tick / 2 % ground::SLICES, now, around.below);
            atlas.renew(2. * DT);
        }
    }

    /// What comes out of broken skin swells to a bead until that runs down.
    /// The next one finds its way wet.
    fn weep(&mut self) {
        for it in &mut self.sores {
            let volume = (it.left * WEEPING).max(0.4).min(it.left);
            it.left -= volume;
            self.runs.place(it.coat, it.at, it.normal, volume);
            self.books.shed += f64::from(volume);
        }
        self.sores.retain(|it| it.left > 0.);
    }

    fn bleed(&mut self, i: usize, around: &Around) {
        let actor = self.wounds[i].cut.actor;
        let weights = (around.skin)(actor, self.wounds[i].cut.entry);
        let place = around.bodies.place(actor, weights);
        let pressure = around.pressure[actor];
        let hang = Hang {
            sheets: &self.sheets,
            skin: around.skin,
            lost: &self.lost,
        };
        let mut wounds = std::mem::take(&mut self.wounds);
        let w = &mut wounds[i];
        let jet = w.turn(
            TURN,
            pressure,
            place,
            &mut self.field,
            &mut self.seep,
            &mut self.runs,
            hang,
        );
        if jet > 0. {
            let (p, n) = w.mouth().unwrap_or((w.cut.entry, Vec3::ZERO));
            let from = place.point(p + n * 0.004);
            let speed = (0.6 + 1.6 * w.push()) * pressure * (-w.age / 9.).exp();
            let mut left = jet;
            for _ in 0..JETS {
                let volume = left.min(jet / JETS as f32 * (0.4 + 1.2 * self.random()));
                let side = Vec3::from_array([0; 3].map(|_| self.random() - 0.5));
                let speed = speed * (0.8 + 0.4 * self.random());
                let out = place.rotation * (n + 0.3 * side) * speed;
                left -= volume - self.throw(from, out, volume);
            }
            w.put(left);
        }
        if w.spurts()
            && w.beats()
            && pressure > 0.2
            && let Some((p, n)) = w.mouth()
        {
            // Short arcs in time with the heart, weaker as it fails.
            let fade = pressure * (-w.age / 25.).exp();
            for _ in 0..3 {
                let volume = w.draw(24. * fade * (0.4 + self.random()));
                let out = place.rotation * (n + 0.35 * w.cut.along * (self.random() - 0.5));
                let speed = fade * (0.7 + 0.8 * self.random());
                let from = place.point(p + n * 0.004);
                w.put(self.throw(from, out * speed + Vec3::Z * 0.25 * speed, volume));
            }
        }
        self.wounds = wounds;
    }

    fn run(&mut self, around: &Around) {
        if self.runs.beads.is_empty() {
            return;
        }
        let mut left = std::mem::take(&mut self.left);
        let mut runs = std::mem::take(&mut self.runs);
        let (seep, swings) = (&self.seep, &self.swings);
        let sheets = &self.sheets;
        let local = |b: &mut Bead| {
            if b.coat >= BLADES {
                let swing = &swings[b.coat - BLADES];
                return Local {
                    pull: swing.pull(b.at),
                    thirst: 0.,
                    place: swing.place,
                    carry: swing.velocity(b.at),
                };
            }
            let actor = b.coat / 4;
            let known = match b.known {
                Some(k) if k.at.distance_squared(b.at) < 1e-5 => k,
                _ => {
                    let cover = cover(sheets, b.coat, b.at, b.normal);
                    let k = Known {
                        at: b.at,
                        weights: (around.skin)(actor, b.at),
                        cover: cover.map(|(coat, id, firm)| (coat, first_of(coat) + id, firm)),
                    };
                    b.known = Some(k);
                    k
                }
            };
            let place = around.bodies.place(actor, known.weights);
            let carry = b.place.map_or(Vec3::ZERO, |old| {
                (place.point(b.at) - old.point(b.at)) / b.wait
            });
            // See `puddles` for larger ones.
            let small = known.cover.filter(|_| b.radius() < PUDDLE);
            let thirst = small.map_or(0., |(_, cell, firm)| firm * seep.thirst(cell));
            Local {
                pull: place.rotation.conjugate() * G,
                thirst,
                place,
                carry,
            }
        };
        let lost = &self.lost;
        let end = |b: &Bead, p: Vec3| {
            let actor = b.coat / 4;
            let joint = || {
                let known = b.known.map(|k| k.weights);
                known.unwrap_or_else(|| (around.skin)(actor, p)).dominant()
            };
            b.coat < BLADES && lost[actor].iter().any(|l| l.holds(p, joint))
        };
        runs.step(&mut self.field, local, end, &mut left);
        // A hand or a face laid on the ground leaves its blood there.
        for b in &mut runs.beads {
            let Some(place) = b.place else { continue };
            let p = place.point(b.at);
            if b.coat < BLADES && around.bodies.high(b.coat / 4, p) {
                continue;
            }
            if p.z - (around.below)(p.truncate()).0 < 0.004 {
                let give = (30. * DT).min(b.volume);
                let (atlas, now) = (&mut self.field.atlas, self.field.now);
                let rest = self
                    .ground
                    .seep(atlas, p.truncate(), give, now, around.below);
                b.volume -= give - rest;
            }
        }
        self.puddles(&mut runs, &mut left, around);
        self.runs = runs;
        for l in left.drain(..) {
            match l {
                Left::Fell {
                    at,
                    volume,
                    velocity,
                    force,
                } => {
                    // A swung blade throws small drops, a chin a large one
                    // and now and then a little one after it.
                    let size = (46. * (9.8 / force.max(9.8)).powf(1.5)).max(3.);
                    let speed = velocity.length();
                    let mut parts = [0.; 5];
                    let (mut rest, mut count) = (volume, 0);
                    while rest > 0. && count < parts.len() {
                        let part = size * (0.8 + 0.4 * self.random());
                        parts[count] = if count == 4 { rest } else { part.min(rest) };
                        rest -= parts[count];
                        count += 1;
                    }
                    for (n, &part) in parts[..count].iter().enumerate() {
                        let stray = Vec3::new(self.random(), self.random(), self.random()) - 0.5;
                        let away = velocity + stray * (0.02 + 0.09 * speed);
                        // They part one after another, so the last one starts
                        // here and those before it are on their way.
                        let ahead = (count - 1 - n) as f32 * 0.045 / (1. + 2. * speed);
                        let fallen = Vec3::NEG_Z * 9.80665 * ahead;
                        let at = at + (away + 0.5 * fallen) * ahead;
                        self.emit(at, away + fallen, part, around.below);
                    }
                }
                Left::Soaked {
                    coat,
                    cell,
                    volume,
                    from,
                } => {
                    let c = &self.field.coats[coat];
                    let p = c.sheet.cell(cell - c.base).point;
                    let rest = self.pour(coat, p, 0.003, 0.0055, volume, 2., around);
                    if rest > 4. {
                        self.run_on(coat, p, from.2, rest, around);
                    } else {
                        self.runs.place(from.0, from.1, from.2, rest);
                    }
                }
            }
        }
        self.left = left;
    }

    /// A resting bead that has grown large, as on the chest of a man who lies
    /// on his back. The cloth over it drinks from all of it, and it runs over
    /// where its rim lies lowest.
    fn puddles(&mut self, runs: &mut Runs, left: &mut Vec<Left>, around: &Around) {
        use std::f32::consts::{PI, TAU};
        for i in 0..runs.beads.len() {
            let b = runs.beads[i];
            let r = b.radius();
            if b.coat >= BLADES || r < PUDDLE || b.velocity.length_squared() > 4e-4 {
                continue;
            }
            let Some(place) = b.place else { continue };
            let sheet = self.field.coats[b.coat].sheet.clone();
            let (x, y) = b.normal.any_orthonormal_pair();
            // Along the surface, which may curve away under a wide puddle.
            let around_it = |turn: f32, far: f32| {
                let mut way = x * turn.cos() + y * turn.sin();
                let steps = (far / 0.004).ceil();
                (0..steps as usize).try_fold((b.at, b.normal), |(p, n), _| {
                    way = (way - n * way.dot(n)).normalize_or_zero();
                    sheet.settle(p + way * (far / steps), n)
                })
            };
            let samples = (r / 0.004).ceil().min(6.);
            let area = PI * r * r * 1e6 / samples;
            for _ in 0..samples as usize {
                let (turn, far) = (TAU * self.random(), r * self.random().sqrt());
                let Some((p, n)) = around_it(turn, far) else {
                    continue;
                };
                let Some((coat, id, firm)) = cover(&self.sheets, b.coat, p, n) else {
                    continue;
                };
                let thirst = self.seep.thirst(self.field.coats[coat].base + id);
                let give = (firm * thirst * area * DT).min(runs.beads[i].volume);
                let to = self.sheets[coat].cell(id).point;
                let rest = self.pour(coat, to, 0.003, 0.0055, give, 2., around);
                runs.beads[i].volume -= give - rest;
            }
            if !(self.tick as usize + i).is_multiple_of(6) {
                continue;
            }
            let down = place.rotation.conjugate() * Vec3::NEG_Z;
            let low = (0..12)
                .filter_map(|k| {
                    let turn = TAU * k as f32 / 12.;
                    around_it(turn, r).map(|(p, _)| (turn, (p - b.at).dot(down)))
                })
                .max_by(|a, b| a.1.total_cmp(&b.1));
            if let Some((turn, drop)) = low
                && (drop > BRIM || r > WIDEST)
                && let Some((p, n)) = around_it(turn, r + 0.006)
            {
                let over = (0.25 * runs.beads[i].volume).min(150.);
                let rim = b.at.lerp(p, r / (r + 0.006));
                if self.off(b.coat, p, around.skin) {
                    // Past the rim of a stump it falls.
                    runs.beads[i].volume -= over;
                    left.push(Left::Fell {
                        at: place.point(rim),
                        volume: over,
                        velocity: Vec3::ZERO,
                        force: G.length(),
                    });
                    continue;
                }
                // What runs over keeps the way between the two wet.
                let half = 0.008;
                let film = self.field.paint(
                    b.coat,
                    rim,
                    half,
                    |_| (),
                    |c| 0.24 * (1. - c.point.distance_squared(rim) / (half * half)).max(0.),
                );
                runs.beads[i].volume -= over + film;
                runs.place(b.coat, p, n, over);
            }
        }
    }

    /// Give blood to the cloth around `p`, most of it to the middle.
    #[allow(clippy::too_many_arguments)]
    fn pour(
        &mut self,
        coat: usize,
        p: Vec3,
        radius: f32,
        fade: f32,
        volume: f32,
        most: f32,
        around: &Around,
    ) -> f32 {
        let hang = Hang {
            sheets: &self.sheets,
            skin: around.skin,
            lost: &self.lost,
        };
        self.seep
            .pour(&mut self.field, coat, p, radius, volume, most, hang, |c| {
                1. - c.point.distance(p) / fade
            })
    }

    fn soak(&mut self, tick: usize, around: &Around) {
        let hang = Hang {
            sheets: &self.sheets,
            skin: around.skin,
            lost: &self.lost,
        };
        // Every body takes its turn in every other tick, half of them in each.
        for room in (tick & 1..ROOMS).step_by(2) {
            self.seep.step(
                &mut self.field,
                around.bodies,
                room,
                tick / 2 % SLICES,
                hang,
                &|p| (around.below)(p.truncate()).0,
                &mut self.drains,
                &mut self.presses,
            );
        }
        let now = self.field.now;
        for p in self.presses.drain(..) {
            let atlas = &mut self.field.atlas;
            let rest = self
                .ground
                .seep(atlas, p.at.truncate(), p.volume, now, around.below);
            self.books.unplaced += f64::from(rest);
        }
        let mut drains = std::mem::take(&mut self.drains);
        for d in drains.drain(..) {
            self.gather(d);
        }
        self.drains = drains;
        let mut i = 0;
        while i < self.hems.len() {
            let h = &mut self.hems[i];
            h.idle += DT;
            let ripe = DRIP * (0.85 + 0.3 * drift(h.point * 700.));
            if h.volume > ripe {
                let volume = 0.92 * h.volume;
                h.volume -= volume;
                let (point, normal, at, coat) = (h.point, h.normal, h.at, h.coat);
                // Against the body it goes on over the skin instead.
                let skin = coat / 4 * 4;
                let sheet = self.field.coats[skin].sheet.clone();
                let close = (0..4).find_map(|k| {
                    sheet
                        .touch(point - normal * (0.0015 + 0.002 * k as f32))
                        .filter(|(_, c)| c.normal.dot(normal) > 0.2)
                        .filter(|(_, c)| !self.off(skin, c.point, around.skin))
                });
                if let Some((_, c)) = close {
                    self.runs.place(skin, c.point, c.normal, volume);
                } else {
                    self.emit(at - Vec3::Z * 0.003, Vec3::ZERO, volume, around.below);
                }
            } else if h.idle > 25. {
                let mut h = self.hems.swap_remove(i);
                self.books.unplaced += f64::from(h.dry(&mut self.field));
                continue;
            }
            i += 1;
        }
    }

    /// Collect what has reached the edge of a garment.
    fn gather(&mut self, d: Drain) {
        let own = |h: &Hem| room_of(h.coat) == room_of(d.coat);
        let his = self.hems.iter().filter(|h| own(h)).count();
        let full = his >= HEMS_OF_ONE || self.hems.len() >= HEMS;
        // It creeps along the edge to the lowest point nearby.
        let near = self
            .hems
            .iter_mut()
            .filter(|h| h.coat == d.coat || full && own(h))
            .min_by(|a, b| {
                let far = |h: &Hem| h.point.distance_squared(d.point);
                far(a).total_cmp(&far(b))
            });
        match near {
            Some(h) if full || h.point.distance(d.point) < 0.028 => {
                h.volume += d.volume;
                h.idle = 0.;
                if h.coat == d.coat && (d.at.z < h.at.z || h.point == d.point) {
                    (h.point, h.normal, h.at) = (d.point, d.normal, d.at);
                }
            }
            _ => self.hems.push(Hem {
                coat: d.coat,
                point: d.point,
                normal: d.normal,
                at: d.at,
                volume: d.volume,
                idle: 0.,
            }),
        }
    }

    fn fly(&mut self, around: &Around) {
        if self.drops.iter().all(Option::is_none) {
            return;
        }
        // Where the skin of every joint is now, as balls in the world.
        let men = self.rooms.iter().enumerate();
        let men = men.filter_map(|(room, man)| Some((room, self.men[(*man)?].as_ref()?)));
        let targets = men.filter_map(|(room, man)| {
            let palettes = around.bodies.palettes.get(room)?;
            let root = around.bodies.roots[room];
            let balls = man.reach.iter().zip(palettes);
            let balls =
                balls.map(|(&(centre, r), palette)| (root.point(rigid(palette).point(centre)), r));
            Some(Target::new(room, balls.collect()))
        });
        let targets: Vec<_> = targets.collect();
        for i in 0..DROPS {
            let Some(mut drop) = self.drops[i] else {
                continue;
            };
            let from = drop.position;
            let landing = drop.advance(DT, around.floor);
            let to = landing.map_or(drop.position, |l| l.point);
            self.drops[i] = None;
            if drop.age > 0.03
                && let Some((coat, p, n)) = self.meets(from, to, &targets, around)
            {
                self.books.landed += 1;
                self.stain(coat, p, n, drop.volume, around);
            } else if let Some(l) = landing {
                self.books.landed += 1;
                self.land(l, around);
            } else if drop.age > 4. {
                self.books.unplaced += f64::from(drop.volume);
            } else {
                self.drops[i] = Some(drop);
            }
        }
    }

    fn land(&mut self, l: Landing, around: &Around) {
        if l.floor {
            let mut volume = l.volume;
            let earth = (around.below)(l.point.truncate()).1;
            if l.velocity.length() > 2.4 && volume > 14. && earth < 0.5 {
                // A heavy drop breaks at its rim and throws a few fine ones.
                for _ in 0..3 {
                    let turn = Quat::from_rotation_z(self.random() * std::f32::consts::TAU);
                    let away = turn * Vec3::X * (0.25 + 0.5 * self.random());
                    let up = Vec3::Z * (0.35 + 0.35 * self.random());
                    let small = 0.05 + 0.4 * self.random() * self.random();
                    let from = l.point + Vec3::Z * 0.003;
                    volume -= small - self.throw(from, away + up, small);
                }
            }
            self.splash(l.point, l.normal, l.velocity, volume, around.below);
            return;
        }
        // The top of a step, a trough or a bench, or the side of anything.
        let above = l.point + Vec3::Z * 0.03;
        let drop = around
            .floor
            .solid_distance(above, l.point - Vec3::Z * 0.02, 0.001);
        if (0.012..0.048).contains(&drop) {
            let point = above - Vec3::Z * drop;
            let level = |_: glam::Vec2| (point.z, 0.);
            self.splash(point, Vec3::Z, l.velocity, l.volume, &level);
        } else {
            let p = (l.point - l.velocity * 0.004).truncate();
            let point = p.extend((around.below)(p).0);
            self.splash(point, Vec3::Z, Vec3::NEG_Z, l.volume, around.below);
        }
    }

    /// The first surface of any man on this short path.
    fn meets(
        &self,
        from: Vec3,
        to: Vec3,
        targets: &[Target],
        around: &Around,
    ) -> Option<(usize, Vec3, Vec3)> {
        for Target { room, all, balls } in targets {
            let room = *room;
            if all.0.distance_squared(to) > all.1 * all.1 {
                continue;
            }
            let root = around.bodies.roots[room];
            for (joint, &(centre, r)) in balls.iter().enumerate() {
                if r < 0. || centre.distance_squared(to) > r * r {
                    continue;
                }
                let pose = rigid(&around.bodies.palettes[room][joint]);
                let local = |p: Vec3| {
                    let p = root.rotation.conjugate() * (p - root.offset);
                    pose.rotation.conjugate() * (p - pose.offset)
                };
                let (a, b) = (local(from), local(to));
                // Outermost garment first, from the coarse bricks inward.
                for k in [2usize, 3, 1, 0] {
                    let coat = 4 * room + k;
                    let sheet = &self.field.coats[coat].sheet;
                    let edge = 8. * sheet.step;
                    if sheet.brick((b / edge).floor().as_ivec3()).is_none() {
                        continue;
                    }
                    let steps = (a.distance(b) / (1.4 * sheet.step)).ceil().max(1.);
                    for s in 0..=steps as usize {
                        let p = a.lerp(b, s as f32 / steps);
                        if let Some((_, c)) = sheet.touch(p)
                            && c.point.distance_squared(p) < 2.2 * sheet.step * sheet.step
                            && (around.skin)(room, c.point).dominant() == joint
                            && !self.off(coat, c.point, around.skin)
                        {
                            return Some((coat, c.point, c.normal));
                        }
                    }
                }
            }
        }
        None
    }

    /// A drop that hits a man instead of the ground.
    fn stain(&mut self, coat: usize, p: Vec3, n: Vec3, volume: f32, around: &Around) {
        if self.field.coats[coat].stuff.fibre().is_none() {
            self.runs.place(coat, p, n, volume);
            return;
        }
        let r = 0.0011 * volume.cbrt() + 0.0015;
        let rest = self.pour(coat, p, r, 1.1 * r, volume, 1.4, around);
        self.field.show(coat, p, r);
        self.run_on(coat, p, n, rest, around);
    }

    /// Cloth that is full lets blood run down over it, to the first place
    /// that still has room or to its lowest edge.
    fn run_on(&mut self, coat: usize, mut p: Vec3, mut n: Vec3, volume: f32, around: &Around) {
        let most = if coat % 4 == 2 { 1.6 } else { 1.1 };
        let sheet = self.sheets[coat].clone();
        let place = |p| around.bodies.place(coat / 4, (around.skin)(coat / 4, p));
        let mut down = Vec3::NEG_Z;
        let mut rest = volume;
        for i in 0..90 {
            rest = self.pour(coat, p, 0.005, 0.008, rest, most, around);
            if rest <= 0. {
                return;
            }
            // The way down turns with every joint that it passes.
            if i % 8 == 0 {
                down = place(p).rotation.conjugate() * Vec3::NEG_Z;
            }
            let way = (down - n * down.dot(n)).normalize_or_zero();
            match sheet.settle(p + way * 0.006, n) {
                Some((q, m)) if (q - p).dot(down) > 0.0015 && !self.off(coat, q, around.skin) => {
                    (p, n) = (q, m)
                }
                _ => break,
            }
        }
        self.gather(Drain {
            coat,
            volume: rest,
            point: p,
            normal: n,
            at: place(p).point(p),
        });
    }

    /// Put what changed in an empty box for the picture. Nothing before the
    /// first cut.
    pub fn show(&self, mail: &mut Mail) {
        mail.rooms = self.rooms;
        if !self.stained {
            // The box still has the bounds of the encounter before.
            mail.head = Default::default();
            return;
        }
        let mut head = self.field.head(self.ground.head());
        let mut rows = [0; ROOMS];
        for w in &self.wounds {
            let room = w.cut.actor;
            head.cuts[CUTS * room + rows[room]] = w.row(self.pressure[room]);
            rows[room] += 1;
        }
        let now = self.field.now;
        let coats = &self.field.coats;
        let blur = |b: &Bead| 0.7 * coats[b.coat].sheet.step;
        let swells = self.runs.beads.iter().map(|b| b.swell(blur(b)));
        let swells: Vec<Swell> = swells.collect();
        let mut near: Vec<Swell> = Vec::with_capacity(swells.len());
        self.field
            .atlas
            .send(mail, now, head, |owner, words| match owner {
                Owner::Tile(tile) => {
                    self.ground.write(tile, now, words);
                    0
                }
                Owner::Brick { coat, brick } => {
                    let coat = coat as usize;
                    let sheet = &self.field.coats[coat].sheet;
                    let centre = sheet.centre(brick);
                    let half = 4.2 * sheet.step;
                    near.clear();
                    near.extend(swells.iter().filter(|b| {
                        b.coat == coat
                            && (b.at - centre).abs().max_element() < half + b.reach + 0.001
                    }));
                    let bulge = |c: &Cell| near.iter().map(|b| b.height(c)).fold(0., f32::max);
                    self.field
                        .write(coat, brick, words, (!near.is_empty()).then_some(bulge))
                }
            });
    }

    /// Microlitres in every place, and the difference that should be zero.
    pub fn balance(&self) -> Balance {
        let sum = |coats: &mut dyn Iterator<Item = usize>| -> f64 {
            coats.map(|coat| self.field.volume(coat)).sum()
        };
        let coat = |k: usize| sum(&mut (k..BLADES).step_by(4));
        let wounds: f64 = self.wounds.iter().map(|w| w.spent).sum();
        let mut b = Balance {
            shed: self.books.shed + wounds,
            inside: self.wounds.iter().map(|w| f64::from(w.held())).sum(),
            skin: coat(0),
            linen: coat(1),
            wool: coat(2),
            leather: coat(3),
            steel: sum(&mut (BLADES..BLADES + ROOMS)),
            beads: self.runs.volume(),
            hems: self.hems.iter().map(|h| f64::from(h.volume)).sum(),
            air: self
                .drops
                .iter()
                .flatten()
                .map(|d| f64::from(d.volume))
                .sum(),
            ground: self.ground.volume(),
            unplaced: self.books.unplaced + self.ground.forgotten,
            error: 0.,
        };
        b.error = b.shed
            - (b.inside + b.skin + b.linen + b.wool + b.leather + b.steel)
            - (b.beads + b.hems + b.air + b.ground + b.unplaced);
        b
    }

    /// How far down blood runs or gathers on one man, in the bind pose.
    #[cfg(test)]
    pub fn lowest(&self, man: usize) -> f32 {
        let beads = self.runs.beads.iter().map(|b| (b.coat, b.at));
        let hems = self.hems.iter().map(|h| (h.coat, h.point));
        let own = beads
            .chain(hems)
            .filter(|(coat, _)| *coat < BLADES && coat / 4 == man);
        own.fold(f32::INFINITY, |low, (_, p)| low.min(p.z))
    }

    /// Wounds, beads, wet cells of cloth, pages, ground tiles, landed drops.
    pub fn gauge(&self) -> [usize; 6] {
        [
            self.wounds.len(),
            self.runs.beads.len(),
            self.seep.awake(),
            self.field.atlas.used(),
            self.ground.tiles(),
            self.books.landed as usize,
        ]
    }
}

/// The first garment over a place on the skin, if any is near: the cell of it
/// and how firmly it lies on, from zero to one.
fn cover(sheets: &[Arc<Sheet>], coat: usize, p: Vec3, out: Vec3) -> Option<(usize, u32, f32)> {
    (0..6).find_map(|i| {
        let at = p + out * (0.0015 + 0.002 * i as f32);
        let firm = (1. - i as f32 / 6.) * press(p, 62.);
        (coat + 1..coat / 4 * 4 + 3).find_map(|k| sheets[k].touch(at).map(|(id, _)| (k, id, firm)))
    })
}

/// Placement of one joint from its dual quaternion.
fn rigid(palette: &[[f32; 4]; 2]) -> Rigid {
    let rotation = Quat::from_array(palette[0]);
    let offset = (Quat::from_array(palette[1]) * 2. * rotation.conjugate()).xyz();
    Rigid { rotation, offset }
}

#[derive(Clone, Copy, Debug, serde::Serialize)]
pub(super) struct Balance {
    pub shed: f64,
    pub inside: f64,
    pub skin: f64,
    pub linen: f64,
    pub wool: f64,
    pub leather: f64,
    pub steel: f64,
    pub beads: f64,
    pub hems: f64,
    pub air: f64,
    pub ground: f64,
    pub unplaced: f64,
    pub error: f64,
}
