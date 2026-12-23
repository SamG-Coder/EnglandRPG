//! Deform the original covered mesh, including every fibre, in-place.
//! Keep bind data resident. Only one small joint palette crosses the bus.
use super::{
    Queue, Staging, World,
    bodies::{Bodies, Bound},
    hair::Hair,
    kernel::Kernel,
};
use crate::{
    footing::Footing,
    gpu::{Buffer, Gpu, Usage},
    people::{Actor, Frame, JOINTS, Piece, Rigid, Wear, Weights, cloth, weights},
    scene::Scene,
};
use anyhow::{Context, Result};
mod opened;
#[cfg(test)]
mod tests;
use bytemuck::{Pod, Zeroable};
use glam::Vec3;
pub(crate) use opened::{AROUND, Arm, EXTRA, Edit, Follow, Girth, Opened, Runs, Stiff};
use std::{rc::Rc, sync::mpsc};

fn shader() -> &'static [u8] {
    include_bytes!(concat!(env!("OUT_DIR"), "/articulate.spv"))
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
struct Dispatch {
    /// Its first corner, and where that one goes in the bound run of places.
    first: u32,
    place: u32,
    count: u32,
    cloth: u32,
    /// The first row of the seat below him, or 0.
    seat: u32,
    /// How much closer it lies to the body than it was fitted.
    snug: f32,
}

/// A cote is this thick. Measured at the waist of two men.
const COTE: f32 = 0.0022;

/// Neighbouring parts, and a kernel that reaches only their vertices.
struct Group {
    kernel: Kernel<Dispatch>,
    parts: Vec<Dispatch>,
    wear: Vec<Wear>,
    /// The cote or the armour under a girdle.
    over: Vec<u32>,
}

impl Group {
    /// Write the positions of whatever shows to the run of this turn. Where
    /// something did not show in the last pose, this one stands in for it.
    fn record(&self, q: &Queue, turn: usize, dress: Change, seat: u32) {
        let pose = |turn, shows: &dyn Fn(Wear) -> bool| {
            for ((part, wear), over) in self.parts.iter().zip(&self.wear).zip(&self.over) {
                if shows(*wear) {
                    let alone = *over != 0 && dress.now.on & over == 0;
                    let snug = if alone { COTE } else { 0. };
                    let part = Dispatch {
                        seat,
                        snug,
                        ..*part
                    };
                    let groups = part.count.div_ceil(128);
                    self.kernel.dispatch(q.cmd, turn, &part, groups);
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

/// Where everything that moves lies on the card.
#[derive(Clone, Copy)]
pub(super) struct Places<'a> {
    pub bodies: &'a Bodies,
    /// Hair, if the card has it as round threads.
    pub hair: Option<&'a Hair>,
}

/// Garments with their latest surface.
type Worn = (cloth::Simulation, Vec<cloth::Correction>);

pub(super) struct Skinner {
    /// The skin and all it carries follow the joints alone.
    body: Option<Group>,
    /// Hair, if the card has it as round threads.
    hair: Option<Group>,
    garments: Option<Group>,
    /// The same parts, in the order of the scene.
    parts: Vec<Dispatch>,
    palette: Buffer,
    mapping: Buffer,
    motion: Buffer,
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
    shape: opened::Shape,
    /// A wound of this man has not been drawn yet.
    wounded: bool,
    /// The first row of the seat below him, or 0.
    seat: u32,
}

/// How many parts come before the first garment.
pub(super) fn bare<'a>(pieces: impl Iterator<Item = &'a Piece>) -> usize {
    pieces.take_while(|p| p.cloth.is_none()).count()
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

impl Skinner {
    pub fn upload(
        g: &Rc<Gpu>,
        stage: &mut Staging<'_>,
        s: &Scene,
        actor: &Actor,
        places: Places<'_>,
    ) -> Result<Self> {
        let Places { bodies, hair } = places;
        let rings = |piece: &Piece| hair.and_then(|h| h.rings(piece));
        let pieces: Vec<_> = (actor.pieces.iter())
            .filter(|p| rings(p).is_none())
            .collect();
        let mut parts = Vec::with_capacity(pieces.len());
        let mut cloth = cloth::Simulation::new(actor.walk.clone(), actor.rotation);
        let clothes = actor.pieces.iter().filter(|p| p.cloth.is_some());
        let clothes: Vec<_> = clothes.map(|p| p.wear).collect();
        let mut attachments = Vec::new();
        for piece in &pieces {
            let attachment = if let Some(pattern) = &piece.cloth {
                let start = attachments.len() as u32;
                cloth.add(pattern, piece.region, &mut attachments);
                start
            } else {
                u32::MAX
            };
            let mut lids = piece.lids.iter().peekable();
            let own = bodies.own(&piece.range);
            parts.push(Dispatch {
                first: own.start,
                count: own.len() as u32,
                cloth: attachment,
                ..Dispatch::zeroed()
            });
            let corners = &s.vertices[piece.range.start as usize..piece.range.end as usize];
            let bound = corners.iter().enumerate().map(|(i, v)| {
                let rest = v.position.truncate();
                // The spare high byte selects a cloth-cell frame. Attached
                // vertices need only their residual and original normal.
                let (rest, Weights { joint, weight }) =
                    if let Some(anchor) = piece.cloth.as_ref().and_then(|p| p.anchor(i)) {
                        (
                            rest - anchor,
                            Weights {
                                joint: [0, 0, 0, 1],
                                // With a cloth-cell anchor the weight word
                                // is free. Preserve the original point for
                                // marks, before subtracting the anchor.
                                weight: rest_word(rest),
                            },
                        )
                    } else if let Some((_, lid)) = lids.next_if(|(k, _)| *k as usize == i) {
                        (rest, *lid)
                    } else {
                        (rest, weights(rest, &actor.walk, piece.region, None))
                    };
                Bound::from(&Binding {
                    rest,
                    normal: v.normal.truncate(),
                    joint,
                    weight,
                })
            });
            let bound: Vec<_> = bound.collect();
            bodies.bind(stage, own.start, &bound)?;
        }
        cloth.wear(clothes.iter().map(|w| w.shows(actor.dress)));
        if let Some(floor) = cloth.hangs().then(|| Footing::new(s)).flatten() {
            cloth.stand_on(move |p| floor.ground_height(p));
        }
        if attachments.is_empty() {
            attachments.push(cloth::Attachment::zeroed());
        }
        let mapping = stage.upload(&attachments, Usage::empty())?;
        // One spare record holds still, for cloth that has come away.
        let bytes = (cloth.len() + 1) * size_of::<cloth::Correction>();
        let motion = Buffer::new(g, bytes as u64, Usage::STORAGE_BUFFER, true)?;
        motion.write(&vec![cloth::Correction::ID; cloth.len() + 1])?;
        let joints = JOINTS + if actor.spare.is_some() { EXTRA } else { 0 };
        // The last two rows are for a seat.
        let palette = Buffer::new(g, (32 * (joints + 2)) as u64, Usage::STORAGE_BUFFER, true)?;
        let group = |parts: &[Dispatch], pieces: &[&Piece]| {
            // Hair lies behind everything else, whatever its number is.
            let from = parts.iter().map(|p| p.first).min();
            let to = parts.iter().map(|p| p.first + p.count).max();
            let (Some(from), Some(to)) = (from, to) else {
                return Ok(None);
            };
            let (bound, lead) = bodies.bound(from..to, [&palette, &mapping, &motion]);
            let parts = parts.iter().map(|p| Dispatch {
                place: p.first - from + lead,
                ..*p
            });
            anyhow::Ok(Some(Group {
                parts: parts.collect(),
                wear: pieces.iter().map(|p| p.wear).collect(),
                over: pieces.iter().map(|p| p.over).collect(),
                kernel: Kernel::new(g, shader(), bound)?,
            }))
        };
        let threads = |hair: &Hair| {
            let own = actor
                .pieces
                .iter()
                .filter_map(|p| Some((p.wear, rings(p)?)));
            let (wear, parts): (Vec<_>, Vec<_>) = own
                .map(|(wear, rings)| {
                    let part = Dispatch {
                        first: rings.start,
                        count: rings.len() as u32,
                        ..Dispatch::zeroed()
                    };
                    (wear, part)
                })
                .unzip();
            let shader = include_bytes!(concat!(env!("OUT_DIR"), "/strands.spv"));
            anyhow::Ok(Group {
                kernel: Kernel::new(g, shader, hair.bound(&palette))?,
                over: vec![0; parts.len()],
                parts,
                wear,
            })
        };
        let bare = bare(pieces.iter().copied());
        Ok(Self {
            body: group(&parts[..bare], &pieces[..bare])?,
            hair: hair.map(threads).transpose()?,
            garments: group(&parts[bare..], &pieces[bare..])?,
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
            cloth: Some((cloth, Vec::new())),
            solving: None,
            palette,
            time: None,
            stale: false,
            begun: false,
            extra: None,
            shape: Default::default(),
            wounded: false,
            seat: 0,
        })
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
        if self.dress.now.on != dress {
            self.dress.now.on = dress;
            let (cloth, _) = self.cloth.as_mut().context("the clothing is away")?;
            cloth.wear(self.clothes.iter().map(|w| w.shows(dress)));
        }
        let rows = &mut self.shape.rows;
        rows.clear();
        rows.extend(frame.joints.iter().map(|j| j.dual()));
        if let Some(opened) = opened {
            rows.resize(JOINTS + EXTRA, Rigid::ID.dual());
            for (row, joint) in opened {
                rows[usize::from(*row)] = joint.dual();
            }
        }
        self.seat = frame.press.map_or(0, |press| {
            rows.extend(press.rows());
            rows.len() as u32 - 2
        });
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
        for group in [&self.body, &self.hair].into_iter().flatten() {
            group.record(q, turn, self.dress, self.seat);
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
            garments.record(q, turn, self.dress, self.seat);
        }
        if let Some(extra) = &mut self.extra {
            extra.record(q, turn, self.seat);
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
