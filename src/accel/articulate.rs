//! Move everybody's skin, clothes and hair with his joints. What a corner had
//! before anything moved stays on the card. Only one small list of joints and
//! the corrections of his clothes cross the bus.
use super::{
    Queue, Staging, World,
    bodies::{Bodies, Bound},
    hair::Hair,
    kernel::{Kernel, Program},
    opened::Numbers,
};
use crate::{
    footing::Footing,
    gpu::{Buffer, Gpu, Usage},
    people::{
        Actor, Frame, JOINTS, NUMBER_ROWS, Piece, Press, Region, Rigid, Rule, Walk, Wear, Weights,
        cloth, under, weights,
    },
    scene::{Scene, Vertex},
};
use anyhow::{Context, Result};
mod opened;
#[cfg(test)]
mod tests;
use bytemuck::{Pod, Zeroable};
use glam::Vec3;
pub(super) use opened::Ties;
pub(crate) use opened::{AROUND, Arm, EXTRA, Edit, Follow, Girth, Opened, Runs, Stiff};
use std::{
    cell::OnceCell,
    ops::Range,
    sync::{Arc, mpsc},
};

/// What moves everybody's corners.
pub(super) fn corners_program(g: &Arc<Gpu>) -> Result<Arc<Program<Dispatch>>> {
    let shader = include_bytes!(concat!(env!("OUT_DIR"), "/articulate.spv"));
    Program::new(g, shader, 6)
}

/// What moves the middles of everybody's hair.
pub(super) fn strands_program(g: &Arc<Gpu>) -> Result<Arc<Program<Dispatch>>> {
    let shader = include_bytes!(concat!(env!("OUT_DIR"), "/strands.spv"));
    Program::new(g, shader, 5)
}

/// A corner before it is packed for the card.
#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct Binding {
    pub(super) rest: Vec3,
    joint: [u8; 4],
    pub(super) normal: Vec3,
    weight: [u16; 2],
}

/// One part of a surface, or of the hair. That needs only `first`, `count`
/// and the seat.
#[repr(C)]
#[derive(Clone, Copy, Zeroable, Pod)]
pub(super) struct Dispatch {
    /// Its first corner, and where that one goes in the bound run of places.
    first: u32,
    place: u32,
    count: u32,
    cloth: u32,
    /// The first row of the seat below him, or 0.
    seat: u32,
    /// How much closer it lies to the body than it was fitted.
    snug: f32,
    /// One more than the first of its ways to draw in, or 0 while nothing is
    /// worn over it.
    under: u32,
    /// The same for what moves his skin while it is bare. For hair it is how
    /// much farther on that lies.
    bare: u32,
    /// One more than the first of the rows of his shoulders, and where in the
    /// palette it says how much there is of them, or 0 for both.
    rows: u32,
    much: u32,
}

/// A cote is this thick. Measured at the waist of two men.
const COTE: f32 = 0.0022;

/// What shows of one of a crowd when somebody is near him, as it lies on the
/// card: the first corner or ring of each surface, and how many there are.
#[derive(Clone, Copy)]
pub(super) struct Near {
    pub first: u32,
    pub count: u32,
    pub wear: Wear,
    pub over: u32,
    pub hair: bool,
}

/// Neighbouring parts, and a kernel that reaches only their vertices.
struct Group {
    kernel: Kernel<Dispatch>,
    parts: Vec<Dispatch>,
    wear: Vec<Wear>,
    /// The cote or the armour under a girdle.
    over: Vec<u32>,
    /// What lies over it. Under that it draws in.
    beneath: Vec<u32>,
    /// What it was made to go round, and one more than the first of its ways to
    /// close in without that.
    round: Vec<(u32, u32)>,
}

impl Group {
    /// Write the positions of whatever shows to the run of this turn. Where
    /// something did not show in the last pose, this one stands in for it.
    /// On somebody with a wound nothing draws in and nothing is bare, for its
    /// own surface has to meet the skin and the clothes round it.
    fn record(&self, q: &Queue, turn: usize, dress: Change, behind: Behind, whole: bool) {
        let pose = |turn, shows: &dyn Fn(Wear) -> bool| {
            let over = self.over.iter().zip(&self.beneath).zip(&self.round);
            for ((part, wear), ((over, beneath), (round, tight))) in
                self.parts.iter().zip(&self.wear).zip(over)
            {
                if shows(*wear) {
                    let alone = *over != 0 && dress.now.on & over == 0;
                    let snug = if alone { COTE } else { 0. };
                    let covered = dress.now.on & beneath != 0;
                    let closes = *round != 0 && !covered && dress.now.on & round == 0;
                    let under = if closes { *tight } else { part.under };
                    let when = |so: bool, it: u32| if whole && so { it } else { 0 };
                    let part = Dispatch {
                        seat: behind.seat,
                        much: behind.much,
                        snug,
                        under: when(covered || closes, under),
                        bare: when(!covered, part.bare),
                        ..*part
                    };
                    self.kernel.dispatch(q.cmd, turn, &part, part.count);
                }
            }
        };
        if self.wear.iter().any(|w| dress.appears(*w)) {
            pose(turn ^ 1, &|w| dress.appears(w));
            World::settle(q);
        }
        pose(turn, &|w| dress.now.shows(w));
    }
}

/// What somebody wears, one bit for each item.
#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) struct Dress {
    on: u32,
    /// Cut open. One sees the hair that these would hide.
    open: u32,
}

impl Dress {
    pub fn shows(self, wear: Wear) -> bool {
        let under = wear.under & !self.open;
        Wear { under, ..wear }.shows(self.on)
    }
}

/// What he wears in the pose at hand, and what he wore in the one before.
#[derive(Clone, Copy)]
struct Change {
    now: Dress,
    last: Option<Dress>,
}

impl Change {
    /// Whether this shows for the first time or again.
    fn appears(self, wear: Wear) -> bool {
        self.now.shows(wear) && !self.last.is_some_and(|last| last.shows(wear))
    }
}

/// The first of the rows that some poses have behind the joints, or 0: for the
/// seat below him, and for how much there is of the shapes of his shoulders.
#[derive(Clone, Copy, Default)]
struct Behind {
    seat: u32,
    much: u32,
}

/// Where everything that moves lies on the card.
#[derive(Clone, Copy)]
pub(super) struct Places<'a> {
    pub bodies: &'a Bodies,
    /// Hair, if the card has it as round threads.
    pub hair: Option<&'a Hair>,
    /// The new corners of his wounds, and what ties those of all men to cloth.
    pub numbers: &'a Numbers<'a>,
    pub ties: &'a Arc<Ties>,
}

/// The ground for whoever has clothes that can reach it. All of them share one,
/// for that of a city is 126 MB.
#[derive(Default)]
pub(super) struct Ground(OnceCell<Option<Arc<Footing>>>);

impl Ground {
    fn of(&self, s: &Scene) -> Option<Arc<Footing>> {
        let made = || Footing::new(s).map(Arc::new);
        self.0.get_or_init(made).clone()
    }
}

/// Garments with their latest surface.
type Worn = (cloth::Simulation, Vec<cloth::Correction>);

pub(super) struct Skinner {
    /// The skin and all it carries follow the joints alone.
    body: Option<Group>,
    /// Hair, if the card has it as round threads.
    hair: Option<Group>,
    garments: Option<Group>,
    /// Whatever shows of him from near by only, if that comes and goes.
    near: Vec<Group>,
    /// The same parts, in the order of the scene.
    parts: Vec<Dispatch>,
    palette: Buffer,
    mapping: Buffer,
    motion: Buffer,
    /// How whatever is worn under something else draws in there.
    ways: Buffer,
    dress: Change,
    /// When each piece of the clothing shows.
    clothes: Vec<Wear>,
    /// Away while the thread pool solves it.
    cloth: Option<Worn>,
    solving: Option<mpsc::Receiver<Worn>>,
    time: Option<f32>,
    stale: bool,
    /// The joints of a new pose have been handed over.
    begun: bool,
    extra: Option<opened::Extra>,
    /// Wounds can open on him. Nobody of a crowd has the joints for that.
    opens: bool,
    shape: opened::Shape,
    /// A wound of this man has not been drawn yet.
    wounded: bool,
    /// He has none at all.
    whole: bool,
    behind: Behind,
    /// How his shoulders go with his arms, if that was worked out for him.
    girdle: Option<(Arc<Walk>, Rule)>,
}

/// How many parts come before the first garment.
pub(super) fn bare<'a>(pieces: impl Iterator<Item = &'a Piece>) -> usize {
    pieces.take_while(|p| p.cloth.is_none()).count()
}

/// So many joints has somebody in whom wounds can open, or not.
fn room(opens: bool) -> usize {
    JOINTS + if opens { EXTRA } else { 0 }
}

/// His joints as the card reads them, with those that wounds have added. As
/// soon as one man of a scene is wounded there are such lists for all.
fn lay_out(
    rows: &mut Vec<[[f32; 4]; 2]>,
    joints: &[Rigid; JOINTS],
    opened: Option<&[(u8, Rigid)]>,
    opens: bool,
) {
    rows.clear();
    rows.extend(joints.iter().map(|j| j.dual()));
    if let Some(opened) = opened.filter(|_| opens) {
        rows.resize(room(opens), Rigid::ID.dual());
        for (row, joint) in opened {
            rows[usize::from(*row)] = joint.dual();
        }
    }
}

/// Steps of 0.6 mm in the same box as bodies.glsl. It holds the entire
/// standing body.
fn rest_word(p: Vec3) -> [u16; 2] {
    let q = ((p + Vec3::new(0.42, 0.33, 0.045)) * 1625.)
        .round()
        .clamp(Vec3::ZERO, Vec3::new(1364., 1039., 2997.))
        .as_uvec3();
    let word = (q.z * 1040 + q.y) * 1365 + q.x;
    [word as u16, (word >> 16) as u16]
}

#[test]
fn rest_words_lead_back_within_a_third_of_a_millimetre() {
    let (lo, hi) = (
        Vec3::new(-0.42, -0.33, -0.045),
        Vec3::new(0.419, 0.309, 1.799),
    );
    for i in 0..200_000u32 {
        let t = (Vec3::new(0.754_878, 0.569_84, 0.430_16) * i as f32).fract();
        let p = lo + (hi - lo) * t;
        let [a, b] = rest_word(p);
        // The same steps as in bodies.glsl.
        let word = u32::from(a) | u32::from(b) << 16;
        let row = word / 1365;
        let q = [word % 1365, row % 1040, row / 1040].map(|v| v as f32);
        let error = Vec3::from_array(q) / 1625. + lo - p;
        assert!(error.abs().max_element() < 0.00032, "{p} {error}");
    }
}

/// What moves each corner of a surface.
pub(super) fn bound(piece: &Piece, corners: &[Vertex], walk: &Walk) -> Vec<Bound> {
    let mut lids = piece.lids.iter().peekable();
    let rings: Vec<_> = corners.chunks(piece.link).collect();
    let shares: Vec<_> = piece.sewn.chunks(piece.link).collect();
    let bound = corners.iter().enumerate().map(|(i, v)| {
        let at = v.position.truncate();
        // The spare high byte selects a cloth-cell frame. Attached vertices
        // need only their residual and original normal.
        let (rest, Weights { joint, weight }) =
            if let Some(anchor) = piece.cloth.as_ref().and_then(|p| p.anchor(i)) {
                (
                    at - anchor,
                    Weights {
                        joint: [0, 0, 0, 1],
                        // With a cloth-cell anchor the weight word is free.
                        // Preserve the original point for marks, before
                        // subtracting the anchor.
                        weight: rest_word(at),
                    },
                )
            } else if let Some((_, lid)) = lids.next_if(|(k, _)| *k as usize == i) {
                (at, *lid)
            } else {
                let k = i / piece.link;
                let ring = rings[k].iter().map(|v| v.position.truncate());
                let middle = ring.sum::<Vec3>() / rings[k].len() as f32;
                let share = |own: &&[f32]| own.iter().sum::<f32>() / own.len() as f32;
                let sleeve = shares.get(k).map(share);
                (at, weights(middle, walk, piece.region, sleeve))
            };
        Bound::from(&Binding {
            rest,
            normal: v.normal.truncate(),
            joint,
            weight,
        })
    });
    bound.collect()
}

/// The same for what goes with his head as a whole.
pub(super) fn stiff(corners: &[Vertex], walk: &Walk) -> Vec<Bound> {
    let bound = corners.iter().map(|v| {
        let rest = v.position.truncate();
        let Weights { joint, weight } = weights(rest, walk, Region::Head, None);
        Bound::from(&Binding {
            rest,
            normal: v.normal.truncate(),
            joint,
            weight,
        })
    });
    bound.collect()
}

impl Skinner {
    pub fn upload(
        g: &Arc<Gpu>,
        stage: &mut Staging<'_>,
        s: &Scene,
        actor: &Actor,
        (bodies, hair): (&Bodies, Option<&Hair>),
        ground: &Ground,
        near: &[Near],
    ) -> Result<Self> {
        let rings = |piece: &Piece| hair.and_then(|h| h.rings(piece));
        let pieces: Vec<_> = (actor.pieces.iter())
            .filter(|p| rings(p).is_none())
            .collect();
        let mut parts = Vec::with_capacity(pieces.len());
        let mut cloth = cloth::Simulation::new(actor.walk.clone(), actor.rotation);
        let clothes = actor.pieces.iter().filter(|p| p.cloth.is_some());
        let clothes: Vec<_> = clothes.map(|p| p.wear).collect();
        let mut attachments = Vec::new();
        let mut ways = Vec::new();
        let mut closes = Vec::new();
        for piece in &pieces {
            let attachment = if let Some(pattern) = &piece.cloth {
                let start = attachments.len() as u32;
                cloth.add(pattern, piece.region, &mut attachments);
                start
            } else {
                u32::MAX
            };
            let own = bodies.own(&piece.range);
            let corners =
                |piece: &Piece| &s.vertices[piece.range.start as usize..piece.range.end as usize];
            let places = |piece: &Piece| -> Vec<under::Place> {
                let own = corners(piece).iter();
                own.map(|v| [v.position.truncate(), v.normal.truncate()])
                    .collect()
            };
            let upper = pieces.iter().filter(|p| p.wear.item & piece.beneath != 0);
            let upper: Vec<_> = upper.map(|p| places(p)).collect();
            let (mut under, mut bare) = (0, 0);
            if let Some(skin) = actor.bare.as_ref().filter(|_| piece.has_skin()) {
                bare = ways.len() as u32 + 1;
                let as_ever = |own: Weights| {
                    let [joint, weight] = bytemuck::cast(own);
                    [joint, weight, 0, 0, 0]
                };
                let own = corners(piece).iter().enumerate();
                ways.extend(own.flat_map(|(i, v)| {
                    let at = v.position.truncate();
                    skin.corner(i, at)
                        .unwrap_or_else(|| as_ever(weights(at, &actor.walk, piece.region, None)))
                }));
                // The lids and the lips go on by themselves.
                for (k, lid) in &piece.lids {
                    let at = bare as usize - 1 + 5 * *k as usize;
                    ways[at..at + 5].copy_from_slice(&as_ever(*lid));
                }
            }
            if !upper.is_empty() {
                under = ways.len() as u32 + 1;
                let cloth = piece.cloth.is_some();
                let own = under::ways(&places(piece), &upper, cloth, &actor.walk);
                ways.extend(own.into_iter().map(under::word));
            }
            closes.push(piece.round.map_or((0, 0), |(what, shirts)| {
                // The belt itself says how far its buckle has to go.
                let kin = |p: &&&Piece| p.round.is_some_and(|it| it.0 == what);
                let ring = pieces.iter().filter(kin).max_by_key(|p| p.range.len());
                let skin = |p: &&&Piece| p.has_skin() && p.round.is_none();
                let skin = pieces.iter().filter(skin).max_by_key(|p| p.range.len());
                let [ring, skin] = [ring, skin].map(|p| p.map_or(vec![], |p| places(p)));
                let first = ways.len() as u32 + 1;
                let own = under::tight(&places(piece), &ring, &skin, what);
                ways.extend(own.into_iter().map(under::word));
                (shirts, first)
            }));
            parts.push(Dispatch {
                first: own.start,
                count: own.len() as u32,
                cloth: attachment,
                under,
                bare,
                ..Dispatch::zeroed()
            });
            let bound = bound(piece, corners(piece), &actor.walk);
            bodies.bind(stage, own.start, &bound)?;
        }
        cloth.wear(clothes.iter().map(|w| w.shows(actor.dress)));
        // Whoever can undress also works with his hands down at the ground.
        if actor.bare.is_some() {
            cloth.hold_necks();
        }
        if let Some(floor) = cloth.hangs().then(|| ground.of(s)).flatten() {
            cloth.stand_on(move |p| floor.ground_height(p));
        }
        if attachments.is_empty() {
            attachments.push(cloth::Attachment::zeroed());
        }
        let mapping = stage.upload(&attachments, Usage::empty())?;
        let shoulders = actor.bare.as_ref().and_then(|it| it.shoulders.as_ref());
        let rows = shoulders.map_or(0, |_| ways.len() as u32 + 1);
        ways.extend(shoulders.into_iter().flat_map(|it| it.words()));
        for part in parts.iter_mut().filter(|p| p.bare != 0) {
            part.rows = rows;
        }
        if ways.is_empty() {
            ways.push(0);
        }
        let ways = stage.upload(&ways, Usage::empty())?;
        // One spare record holds still, for cloth that has come away.
        let bytes = (cloth.len() + 1) * size_of::<cloth::Correction>();
        let motion = Buffer::new(g, bytes as u64, Usage::STORAGE_BUFFER, true)?;
        motion.write(&vec![cloth::Correction::ID; cloth.len() + 1])?;
        let joints = room(actor.flesh);
        // The last ones are for a seat and for his shoulders.
        let behind = 2 + shoulders.map_or(0, |_| NUMBER_ROWS);
        let bytes = 32 * (joints + behind) as u64;
        let palette = Buffer::new(g, bytes, Usage::STORAGE_BUFFER, true)?;
        let group = |parts: &[Dispatch], worn: &[(Wear, u32, u32, (u32, u32))]| {
            // Hair lies behind everything else, whatever its number is.
            let from = parts.iter().map(|p| p.first).min();
            let to = parts.iter().map(|p| p.first + p.count).max();
            let (Some(from), Some(to)) = (from, to) else {
                return Ok(None);
            };
            let (bound, lead) = bodies.bound(from..to, [&palette, &mapping, &motion, &ways]);
            let parts = parts.iter().map(|p| Dispatch {
                place: p.first - from + lead,
                ..*p
            });
            anyhow::Ok(Some(Group {
                parts: parts.collect(),
                wear: worn.iter().map(|p| p.0).collect(),
                over: worn.iter().map(|p| p.1).collect(),
                beneath: worn.iter().map(|p| p.2).collect(),
                round: worn.iter().map(|p| p.3).collect(),
                kernel: Kernel::new(&bodies.program, bound)?,
            }))
        };
        let skin = pieces
            .iter()
            .find(|p| p.has_skin())
            .map_or(0, |p| p.beneath);
        let threads = |hair: &Hair, own: &mut dyn Iterator<Item = (Wear, Range<u32>)>| {
            let (wear, parts): (Vec<_>, Vec<_>) = own
                .map(|(wear, rings)| {
                    let part = Dispatch {
                        first: rings.start,
                        count: rings.len() as u32,
                        bare: hair.bare(rings.start),
                        rows,
                        ..Dispatch::zeroed()
                    };
                    (wear, part)
                })
                .unzip();
            anyhow::Ok(Group {
                kernel: Kernel::new(&hair.program, hair.bound(&palette, &ways))?,
                over: vec![0; parts.len()],
                // What covers his skin covers the hair on it.
                beneath: vec![skin; parts.len()],
                round: vec![(0, 0); parts.len()],
                parts,
                wear,
            })
        };
        let bare = bare(pieces.iter().copied());
        let worn = pieces.iter().zip(closes);
        let worn = worn.map(|(p, round)| (p.wear, p.over, p.beneath, round));
        let worn: Vec<_> = worn.collect();
        let own = (actor.pieces.iter()).filter_map(|p| Some((p.wear, rings(p)?)));
        let mut own = own.peekable();
        let grows = own.peek().is_some();
        let mut close = vec![];
        if !near.is_empty() {
            let skin = near.iter().filter(|p| !p.hair);
            let (surfaces, worn): (Vec<_>, Vec<_>) = skin
                .map(|p| {
                    let part = Dispatch {
                        first: p.first,
                        count: p.count,
                        cloth: u32::MAX,
                        ..Dispatch::zeroed()
                    };
                    (part, (p.wear, p.over, 0, (0, 0)))
                })
                .unzip();
            close.extend(group(&surfaces, &worn)?);
            let mut own = (near.iter().filter(|p| p.hair))
                .map(|p| (p.wear, p.first..p.first + p.count))
                .peekable();
            if own.peek().is_some() {
                close.push(threads(hair.context("no threads")?, &mut own)?);
            }
        }
        Ok(Self {
            body: group(&parts[..bare], &worn[..bare])?,
            hair: (hair.filter(|_| grows))
                .map(|hair| threads(hair, &mut own))
                .transpose()?,
            garments: group(&parts[bare..], &worn[bare..])?,
            near: close,
            parts,
            dress: Change {
                now: Dress {
                    on: actor.dress,
                    open: 0,
                },
                last: None,
            },
            clothes,
            mapping,
            motion,
            ways,
            cloth: Some((cloth, Vec::new())),
            solving: None,
            palette,
            time: None,
            stale: false,
            begun: false,
            extra: None,
            opens: actor.flesh,
            shape: Default::default(),
            wounded: false,
            whole: true,
            behind: Behind::default(),
            girdle: shoulders.map(|it| (actor.walk.clone(), it.rule.clone())),
        })
    }

    /// He goes on in the place of this one with the clothes that he has on in
    /// the other one, see `Simulation::takes_over`. Two that were not made for
    /// the same man stay as they are.
    pub fn takes_over(&mut self, from: &mut Self, by: Vec3) -> Result<()> {
        self.solved()?;
        from.solved()?;
        if let (Some(own), Some(his)) = (&mut self.cloth, &mut from.cloth)
            && own.0.len() == his.0.len()
            && self.clothes.len() == from.clothes.len()
        {
            own.0.takes_over(&mut his.0, by);
            std::mem::swap(&mut own.1, &mut his.1);
            std::mem::swap(&mut self.dress.now, &mut from.dress.now);
        }
        Ok(())
    }

    pub fn dirty(&self, frame: &Frame, dress: u32) -> bool {
        self.moving(frame, dress) || self.stale
    }

    /// The vertices move, beyond a new entry in their history. A new wound
    /// and other clothes move them too, whatever the clock says.
    pub fn moving(&self, frame: &Frame, dress: u32) -> bool {
        self.time != Some(frame.time)
            || self.wounded
            || self.dress.last.map(|last| last.on) != Some(dress)
    }

    /// What he wears in the pose that has been handed over, if that differs
    /// from the last one.
    pub fn changed_into(&self) -> Option<Dress> {
        (self.dress.last != Some(self.dress.now)).then_some(self.dress.now)
    }

    /// These items have been cut open.
    pub fn tear(&mut self, items: u32) {
        self.dress.now.open |= items;
    }

    /// He wears this from the next pose on.
    pub fn puts_on(&mut self, dress: u32) -> Result<()> {
        if self.dress.now.on != dress {
            self.dress.now.on = dress;
            let (cloth, _) = self.cloth.as_mut().context("the clothing is away")?;
            cloth.wear(self.clothes.iter().map(|w| w.shows(dress)));
        }
        Ok(())
    }

    /// Hand over a new pose and let the thread pool solve the clothing on it.
    /// A solve touches no graphics resource, so recording goes on meanwhile.
    /// `opened` are the joints that wounds added.
    pub fn start(
        &mut self,
        frame: &Frame,
        dress: u32,
        weather: crate::weather::Sample,
        opened: Option<&[(u8, Rigid)]>,
    ) -> Result<()> {
        if self.begun || !self.dirty(frame, dress) {
            return Ok(());
        }
        self.puts_on(dress)?;
        // His shoulders go along only here, once all that he does is done. His
        // hands stay where they are, and with them whatever he holds.
        let mut girded = None;
        if let Some((walk, _)) = &self.girdle {
            walk.girds(girded.insert(frame.clone()));
        }
        let frame = girded.as_ref().unwrap_or(frame);
        let rows = &mut self.shape.rows;
        lay_out(rows, &frame.joints, opened, self.opens);
        self.behind = Behind::default();
        if let Some(seat) = frame.press.and_then(Press::rows) {
            self.behind.seat = rows.len() as u32;
            rows.extend(seat);
        }
        if let Some((_, rule)) = &self.girdle {
            self.behind.much = rows.len() as u32;
            rows.extend(rule.rows(&frame.joints));
        }
        self.palette.write_prefix(rows)?;
        self.begun = true;
        if let Some((mut cloth, mut surface)) = self.cloth.take_if(|(cloth, _)| cloth.len() != 0) {
            let (done, solved) = mpsc::channel();
            let frame = frame.clone();
            let solve = std::panic::AssertUnwindSafe(move || {
                surface.clear();
                surface.extend_from_slice(cloth.pose(&frame, weather));
                (cloth, surface)
            });
            rayon_core::spawn(move || {
                // A panic has printed its message. The pool would end the
                // process on the spot, so let the waiting frame fail instead.
                if let Ok(worn) = std::panic::catch_unwind(solve) {
                    // The other end is gone only when the renderer closes.
                    let _ = done.send(worn);
                }
            });
            self.solving = Some(solved);
        }
        Ok(())
    }

    /// Record the vertices of the body.
    pub fn pose(&self, q: &Queue, turn: usize) {
        let always = [&self.body, &self.hair].into_iter().flatten();
        for group in always.chain(&self.near) {
            group.record(q, turn, self.dress, self.behind, self.whole);
        }
    }

    /// Wait until the clothing is solved.
    fn solved(&mut self) -> Result<()> {
        if let Some(solved) = self.solving.take() {
            let worn = solved.recv().context("solving the clothing failed")?;
            self.motion.write_prefix(&worn.1)?;
            self.cloth = Some(worn);
        }
        Ok(())
    }

    /// Wait for the clothing and record its vertices, then those of every
    /// opened surface. The pose is complete.
    pub fn clothe(&mut self, q: &Queue, turn: usize, frame: &Frame, dress: u32) -> Result<()> {
        self.solved()?;
        if let Some(garments) = &self.garments {
            garments.record(q, turn, self.dress, self.behind, self.whole);
        }
        if let Some(extra) = &mut self.extra {
            extra.record(q, turn, self.behind.seat);
        }
        // One more pass when the clock stops. The preceding position is
        // now the same vertex, without another acceleration-structure refit.
        self.stale = self.moving(frame, dress);
        self.dress.last = Some(self.dress.now);
        self.wounded = false;
        self.time = Some(frame.time);
        self.begun = false;
        Ok(())
    }
}
