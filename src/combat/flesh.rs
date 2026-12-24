//! Bodies that open, come apart and break where a blade went in.
//!
//! [`Flesh::open`] parts the skin and the cloth above it along one `Wound`
//! and shows the real layers below: skin edge, fat, muscle and bone, sampled
//! from the man's own anatomy (tools/combat/flesh.py). [`Flesh::sever`] cuts
//! right through a limb or the neck. Both ends get their true cross-section
//! and the loose part falls as its own rigid body. [`Flesh::fracture`] lets a
//! bone bend where it broke.
//!
//! Places and directions are in the bind pose, as in `Wound`. The caller
//! decides when something happens and what the man can then no longer do.
//! Nothing is loaded before the first call. The geometry is made on a worker
//! thread and reaches the renderer a few frames after the blow. A man without
//! `flesh.hgf` beside his manifest keeps the stains only.
//!
//! What a blade bares needs room on the card, and there is less of it than
//! there are men. [`Flesh::enter`] gives a room to somebody else. Whoever
//! leaves one keeps a list of all that was done to him, and it is done again
//! when he has another.
mod cut;
mod ends;
mod field;
#[cfg(test)]
pub(super) mod lab;
mod look;
mod loose;
mod nets;
mod patch;
mod plane;
pub(super) mod review;
mod rig;
mod sever;
mod shell;

use super::{Fighter, captive::Wood, wound::Wound};
use crate::{
    accel::{Arm, Edit, Girth, Opened, Stiff},
    footing::Footing,
    motion::{Kind, Pose},
    nvidia::layers::Layer,
    people::{
        Crew, Frame, JOINTS, Region, Rigid, Weights,
        cloth::{Bend, Order, Pattern, bent},
        joint, weights,
    },
    scene::{AT_FIRST, Rooms, Scene},
};
use anyhow::{Context, Result, ensure};
use cut::Cut;
use field::Field;
use glam::{Mat4, Quat, Vec3};
use loose::{Loose, Weight};
use patch::{Kind as Cover, Patch};
use rig::{Chain, Hold, Rig};
pub(super) use sever::Lost;
use sever::{Fill, Sever};
use shell::{Fur, Origin, Room, Sheet, Source, Stock, Work};
use std::{
    panic::{AssertUnwindSafe, catch_unwind},
    path::Path,
    sync::{
        Arc, Mutex,
        atomic::{AtomicUsize, Ordering},
        mpsc::{Receiver, Sender, channel},
    },
};

#[derive(Clone)]
enum Job {
    /// He wears these of his fitted items from now on, one bit for each.
    Dress(usize, u32),
    /// Read everything that a wound on this man may need.
    Ready(usize),
    Open(usize, Wound),
    Sever {
        man: usize,
        joint: usize,
        point: Vec3,
        normal: Vec3,
        push: Vec3,
        /// The blow has not come yet.
        ahead: bool,
    },
    Fracture {
        man: usize,
        joint: usize,
        point: Vec3,
        turn: Quat,
        through: bool,
    },
    /// This room belongs to this man from now on. All that was done to him
    /// before is laid out in it.
    Enter(usize, usize, Vec<Job>),
    Reset,
}

/// What a finished job hands back.
#[derive(Default)]
struct Done {
    edits: Vec<Edit>,
    /// It happened long ago, and is only shown again.
    again: bool,
    /// It has not happened yet.
    ahead: bool,
    cast: Option<Cast>,
    /// The man, the break, and the row of what lies past it.
    bend: Option<(usize, Bend, u8)>,
}

/// A part on its way off the body.
struct Cast {
    man: usize,
    chain: Chain,
    /// Its own palette rows, and the joint whose last pose each one keeps.
    rows: Vec<(u8, usize)>,
    /// Rows of the broken bones in it.
    breaks: Vec<u8>,
    main: usize,
    origin: Vec3,
    /// Slice by slice, each with the joints that move it.
    weight: Vec<(Weight, Weights)>,
    outline: Vec<(Vec3, Weights)>,
    sleeve: Option<loose::Sleeve>,
    push: Vec3,
}

/// A loose part in the world.
struct Fallen {
    chain: Chain,
    rows: Vec<(u8, usize)>,
    body: Loose,
    /// The pose of the man when it came off.
    base: Mat4,
    joints: [Rigid; JOINTS],
    /// The far side of each broken bone in it.
    broken: Vec<(u8, Rigid)>,
    sleeve: Option<loose::Sleeve>,
    sword: Option<Mat4>,
}

impl Fallen {
    /// Whether anything of it still changes its place.
    fn moving(&self) -> bool {
        !self.body.resting || self.sleeve.as_ref().is_some_and(|s| s.moving)
    }
}

/// A wound that has been reported, and for how long it has not grown.
struct Seen {
    wound: Wound,
    still: f32,
    sent: bool,
}

/// Note a wound that is new or has gone deeper. One blow may open several
/// parts of the body at the same time.
fn note(seen: &mut Vec<Seen>, wound: &Wound) {
    let new = Seen {
        wound: *wound,
        still: 0.,
        sent: false,
    };
    let same = |w: &Wound| w.time == wound.time && rig::part(w.joint) == rig::part(wound.joint);
    match seen.iter_mut().find(|s| same(&s.wound)) {
        Some(s) if !s.sent && wound.depth > s.wound.depth => *s = new,
        Some(_) => {}
        None => seen.push(new),
    }
}

/// Seconds without a deeper report after which the blade has done its work.
const SETTLED: f32 = 0.02;

/// A plane that has gone right through a limb.
struct Through {
    lost: Lost,
    point: Vec3,
    normal: Vec3,
}

impl Through {
    /// Whether this wound is the start of the same cut.
    fn began(&self, wound: &Wound) -> bool {
        let off = (wound.entry - self.point).dot(self.normal).abs();
        off < 0.02 && self.lost.moves(wound.joint)
    }
}

/// A cut right through a limb that has its shape before the blow comes.
struct Ahead {
    man: usize,
    /// The blow has come.
    due: bool,
    done: Option<Done>,
}

/// The thread that shapes the wounds, one after another.
struct Worker {
    jobs: Sender<Job>,
    finished: Receiver<Done>,
    /// Encounters that are over. It leaves out what it has not begun of them.
    over: Arc<AtomicUsize>,
}

impl Worker {
    fn start(mut bodies: Bodies) -> Self {
        let (jobs, inbox) = channel();
        let (done, finished) = channel();
        let over = Arc::new(AtomicUsize::new(0));
        let ended = over.clone();
        std::thread::spawn(move || {
            let mut closed = 0;
            while let Ok(job) = inbox.recv() {
                let reset = matches!(job, Job::Reset);
                if let Job::Dress(man, now) = job {
                    bodies.dress[man] = now;
                }
                let result = if reset || closed == ended.load(Ordering::Acquire) {
                    // One shape that nobody foresaw must not end the others.
                    let safe = AssertUnwindSafe(|| bodies.work(job));
                    catch_unwind(safe)
                        .unwrap_or_else(|_| Err(anyhow::anyhow!("its shape has no answer")))
                        .unwrap_or_else(|e| {
                            eprintln!("A wound stays closed: {e:#}");
                            Done::default()
                        })
                } else {
                    Done::default()
                };
                closed += usize::from(reset);
                if done.send(result).is_err() {
                    break;
                }
            }
        });
        Self {
            jobs,
            finished,
            over,
        }
    }
}

/// All that has several entries here has one for everybody in the scene.
#[derive(Default)]
pub(super) struct Flesh {
    sources: Vec<Option<Arc<Source>>>,
    /// The rooms as they are while nothing is in them, and who has which.
    places: Vec<Room>,
    rooms: Rooms,
    /// What they wear, as the worker has been told.
    dress: Vec<u32>,
    edits: Arc<Mutex<Vec<Edit>>>,
    worker: Option<Worker>,
    waiting: usize,
    /// Garments of this man have been read ahead of the first wound.
    ready: Vec<bool>,
    /// Something has opened since the start.
    shown: bool,
    seen: Vec<Vec<Seen>>,
    through: Vec<Vec<Through>>,
    fallen: Vec<Vec<Fallen>>,
    bends: Vec<Vec<(Bend, u8)>>,
    /// What was done to them so far, in its order.
    past: Vec<Vec<Job>>,
    /// Joints of the step before, for the speed of a part that comes off.
    last: Vec<Option<(Mat4, [Rigid; JOINTS])>>,
    /// How each sword lay in its hand, and whether that hand is about to come
    /// off. Until then it keeps its grip, whatever the fight makes of the arm,
    /// and for good if no shape is found for the cut.
    grips: Vec<Option<Mat4>>,
    parting: Vec<bool>,
    ahead: Option<Ahead>,
    /// What else a loose part can lie against.
    pub wood: Option<Wood>,
    view: Option<review::View>,
    steady: bool,
}

/// Nothing yet for each of so many men.
fn blank<T: Default>(men: usize) -> Vec<T> {
    std::iter::repeat_with(T::default).take(men).collect()
}

fn source(scene: &Scene, actor: usize, manifest: &Path) -> Result<Option<Source>> {
    let field = manifest.with_file_name("flesh.hgf");
    let man = &scene.actors[actor];
    if !man.flesh || !field.is_file() {
        return Ok(None);
    }
    let text: serde_json::Value = serde_json::from_slice(&std::fs::read(manifest)?)?;
    let items = text["items"].as_array().context("resident items")?;
    let count = |item: &serde_json::Value, key: &str| item[key].as_u64().unwrap_or(0) as usize;
    let mut order = Order::default();
    let mut bases = std::collections::HashMap::new();
    for piece in &man.pieces {
        if let Some(pattern) = &piece.cloth {
            bases.insert(piece.range.start, order.first(pattern) as u16);
        }
    }
    let mut skin = None;
    let mut cloth = vec![];
    let mut hair = 0;
    let head = |p: &(usize, &crate::motion::Part)| p.1.actor == actor && p.1.kind == Kind::Head;
    let head = scene
        .parts
        .iter()
        .enumerate()
        .filter(head)
        .map(|p| p.0)
        .collect();
    for (i, part) in scene.parts.iter().enumerate() {
        if part.actor != actor || part.spare || part.kind != Kind::Skinned {
            continue;
        }
        let mut name = part.name.split(" | ").skip(1);
        let (Some(slot), Some(asset)) = (name.next(), name.next()) else {
            continue;
        };
        let item = items
            .iter()
            .find(|item| item["asset"] == asset)
            .context("resident item")?;
        let ids = &scene.indices[3 * part.first as usize..][..3 * part.count as usize];
        let some = *ids.first().context("empty surface")?;
        let piece = man
            .pieces
            .iter()
            .find(|p| p.range.contains(&some))
            .context("surface without a piece")?;
        // What lies deep under his clothes belongs to the part before it.
        if part.wear.under & piece.beneath != 0 {
            continue;
        }
        let first = piece.range.start;
        let layer = part.layer.context("surface without a material")?;
        let body = slot == "body";
        if body && layer == Layer::Hair {
            hair += piece.range.len();
        }
        // No blade opens mail, so it is never cut away over a wound.
        let mail = layer == Layer::Metal;
        if body && layer != Layer::Skin || !body && (mail || piece.cloth.is_none()) {
            continue;
        }
        let vertices = &scene.vertices[piece.range.start as usize..piece.range.end as usize];
        let origin = Origin {
            path: manifest.with_file_name(format!("{asset}.bin")),
            stored: count(item, "vertices"),
            vertices: vertices.len(),
            faces: part.count as usize + piece.deep.len(),
            deep: piece.deep.clone(),
            part: i,
            first,
            probe: [vertices[0].position, vertices[vertices.len() - 1].position],
            bounds: Origin::bounds(vertices),
            map: vertices.iter().map(|v| v.uv.z).fold(-1., f32::max),
            base: bases.get(&first).copied().unwrap_or(0),
            wear: piece.wear,
            region: piece.region,
            fabric: item
                .get("fabric")
                .filter(|f| !f.is_null())
                .map(|f| serde_json::from_value(f.clone()))
                .transpose()?,
            under: piece.cloth.as_ref().map(Pattern::alone).unwrap_or_default(),
            layer,
        };
        if body {
            skin = Some(origin);
        } else {
            cloth.push(origin);
        }
    }
    Ok(Some(Source {
        walk: man.walk.clone(),
        field,
        skin: skin.context("missing skin")?,
        cloth,
        strands: man.strands.clone(),
        hair: Some(hair),
        head,
    }))
}

impl Flesh {
    /// The manifests of those whom a blade can open.
    pub fn new(scene: &Scene, paths: &[Option<&Path>]) -> Result<Self> {
        let load = |(i, path): (usize, &Option<&Path>)| {
            let found = path.map(|path| source(scene, i, path)).transpose()?;
            Ok(found.flatten().map(Arc::new))
        };
        let sources = paths.iter().enumerate().map(load);
        let places = scene.rooms.iter().enumerate().map(|(which, spare)| {
            let parts = scene.parts[spare.parts.clone()].iter();
            let stock = parts.map(|p| Stock::new(p.layer.unwrap(), p.count));
            Room::new(which, spare.clone(), stock.collect())
        });
        let dress = scene.actors.iter().map(|a| a.dress).collect();
        Ok(Self::of(
            sources.collect::<Result<_>>()?,
            places.collect(),
            dress,
        ))
    }

    fn of(sources: Vec<Option<Arc<Source>>>, places: Vec<Room>, dress: Vec<u32>) -> Self {
        let mut flesh = Self {
            sources,
            places,
            dress,
            ..Self::default()
        };
        flesh.begin();
        flesh
    }

    /// Everybody is sound, and the first two have the first rooms.
    fn begin(&mut self) {
        let men = self.sources.len();
        self.rooms = AT_FIRST;
        self.ready = blank(men);
        self.seen = blank(men);
        self.through = blank(men);
        self.fallen = blank(men);
        self.bends = blank(men);
        self.past = blank(men);
        self.last = blank(men);
        self.grips = blank(men);
        self.parting = blank(men);
        (self.ahead, self.wood) = (None, None);
    }

    /// What everybody wears now. A blade goes past whatever is off, and the
    /// edges of older cuts come off with the garment.
    pub fn dress(&mut self, dress: &[u32]) {
        for (man, &now) in dress.iter().enumerate().take(self.dress.len()) {
            if self.dress[man] != now {
                self.dress[man] = now;
                if !self.past[man].is_empty() {
                    self.past[man].push(Job::Dress(man, now));
                }
                if self.worker.is_some() {
                    self.send(Job::Dress(man, now));
                }
            }
        }
    }

    /// The room belongs to this man from now on, who has none yet. Whatever
    /// was open on the one before is closed until he has a room again.
    pub fn enter(&mut self, room: usize, man: usize) {
        if let Some(last) = self.rooms[room] {
            self.ready[last] = false;
        }
        self.rooms[room] = Some(man);
        if self.worker.is_some() {
            self.send(Job::Enter(room, man, self.past[man].clone()));
        }
    }

    /// Whatever was opened on him has closed again, and nobody sees it.
    pub fn heal(&mut self, man: usize) {
        (self.ready[man], self.parting[man]) = (false, false);
        self.seen[man].clear();
        self.through[man].clear();
        self.fallen[man].clear();
        self.bends[man].clear();
        self.past[man].clear();
        if let Some(room) = self.rooms.iter().position(|who| *who == Some(man)) {
            self.enter(room, man);
        }
    }

    /// Do this to him now, or as soon as he has a room.
    fn inflict(&mut self, man: usize, job: Job) {
        let past = &mut self.past[man];
        if past.is_empty() {
            past.push(Job::Dress(man, self.dress[man]));
        }
        past.push(job.clone());
        if self.rooms.contains(&Some(man)) {
            self.send(job);
        }
    }

    fn send(&mut self, job: Job) {
        let worker = self.worker.get_or_insert_with(|| {
            Worker::start(Bodies {
                sources: self.sources.clone(),
                places: self.places.clone(),
                rooms: self.rooms,
                dress: self.dress.clone(),
                open: blank(self.sources.len()),
            })
        });
        if worker.jobs.send(job).is_ok() {
            self.waiting += 1;
        }
    }

    /// Somebody strikes at him. That takes longer than reading what it may
    /// open.
    pub fn expect(&mut self, man: usize) {
        if self.sources[man].is_some() && !self.ready[man] {
            self.ready[man] = true;
            self.send(Job::Ready(man));
        }
    }

    /// Open the body of `man` along a wound. Call it for all his wounds on
    /// every step if that is easiest: their time and the part of the body tell
    /// them apart, and each one opens once, as soon as it no longer grows.
    pub fn open(&mut self, man: usize, wound: &Wound) {
        if self.sources[man].is_some() {
            note(&mut self.seen[man], wound);
        }
    }

    /// A blow is about to take this off him, and nothing else opens him before
    /// it. The section takes shape now and shows as soon as the blow comes,
    /// which is told with the same words to [`Self::sever`].
    pub fn foresee(&mut self, man: usize, joint: usize, [point, normal]: [Vec3; 2], push: Vec3) {
        if self.sources[man].is_none() || !self.rooms.contains(&Some(man)) || self.ahead.is_some() {
            return;
        }
        self.ahead = Some(Ahead {
            man,
            due: false,
            done: None,
        });
        self.send(Job::Sever {
            man,
            joint: rig::bone(joint),
            point,
            normal,
            push,
            ahead: true,
        });
    }

    /// Cut right through the bone of `joint`: any part of an arm or a leg, or
    /// the neck. The plane is a point and either of its normals. For a wound
    /// that is its entry and `along.cross(inward)`. `push` is what the blow
    /// adds to the speed of the loose part, in metres a second in the world,
    /// and `held` whether his sword is still in his hand. Returns what he has
    /// lost, at once and whatever the worker makes of it, or nothing if his
    /// limbs cannot come off.
    pub fn sever(
        &mut self,
        man: usize,
        joint: usize,
        [point, normal]: [Vec3; 2],
        push: Vec3,
        held: bool,
    ) -> Option<Lost> {
        let joint = rig::bone(joint);
        let source = self.sources[man].as_ref()?;
        let lost = Sever::new(joint, point, normal, &source.walk)?.lost();
        self.through[man].push(Through {
            lost,
            point,
            normal: normal.normalize_or_zero(),
        });
        self.parting[man] |= held && lost.armed();
        let job = Job::Sever {
            man,
            joint,
            point,
            normal,
            push,
            ahead: false,
        };
        match &mut self.ahead {
            Some(ahead) if ahead.man == man && !ahead.due => {
                ahead.due = true;
                self.past[man].extend([Job::Dress(man, self.dress[man]), job]);
            }
            _ => self.inflict(man, job),
        }
        Some(lost)
    }

    /// The bone that a blow to this joint goes through. A finger counts as the
    /// hand.
    pub fn bone(joint: usize) -> usize {
        rig::bone(joint)
    }

    /// Break the bone of `joint` at a point. Everything past it follows
    /// `turn`, a rotation in the bind pose about that point. With `through`
    /// the near end comes out of the skin on the outside of the bend.
    pub fn fracture(&mut self, man: usize, joint: usize, point: Vec3, turn: Quat, through: bool) {
        let joint = rig::bone(joint);
        if self.sources[man].is_some() && Chain::of(joint).is_some() {
            let job = Job::Fracture {
                man,
                joint,
                point,
                turn,
                through,
            };
            self.inflict(man, job);
        }
    }

    /// The turn of a bone that gives way to a blow, for [`Self::fracture`].
    /// Its far end goes the way the edge went. A neck gives half as much, or
    /// the chin would sink into the chest.
    pub fn yielding(joint: usize, inward: Vec3, degrees: f32) -> Quat {
        let chain = Chain::of(rig::bone(joint));
        let out = chain.map_or(Vec3::NEG_Z, Chain::outward);
        let axis = out.cross(inward).normalize_or(Vec3::X);
        let share = if chain == Some(Chain::Head) { 0.5 } else { 1. };
        Quat::from_axis_angle(axis, share * degrees.to_radians())
    }

    /// Close everything for a new encounter. This waits for the wound that is
    /// just being shaped, so that the first picture shows sound men and
    /// nothing of the last fight reaches them later.
    pub fn reset(&mut self) {
        self.begin();
        let Some(worker) = &self.worker else { return };
        worker.over.fetch_add(1, Ordering::Release);
        self.send(Job::Reset);
        let mut edits = vec![];
        while let Some(worker) = &self.worker
            && self.waiting != 0
            && let Ok(done) = worker.finished.recv()
        {
            self.waiting -= 1;
            edits.extend(done.edits);
        }
        self.shown |= !edits.is_empty();
        self.hand_over(edits);
    }

    /// The renderer takes these with the next pose, whose rows already know
    /// about them.
    fn hand_over(&self, edits: Vec<Edit>) {
        self.edits
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .extend(edits);
    }

    /// One step of the fight. Hand over wounds, take what the worker has
    /// finished and move the loose parts. `men` are all who can fight.
    pub fn advance(&mut self, men: &[Option<&Fighter>], dt: f32, floor: &Footing) {
        for man in 0..self.seen.len() {
            let mut ready = vec![];
            for s in self.seen[man].iter_mut().filter(|s| !s.sent) {
                s.still += dt;
                if s.still > SETTLED {
                    s.sent = true;
                    // A section takes the place of the cut that made it.
                    if !self.through[man].iter().any(|t| t.began(&s.wound)) {
                        ready.push(s.wound);
                    }
                }
            }
            for wound in ready {
                self.inflict(man, Job::Open(man, wound));
            }
        }
        while self.waiting != 0 {
            let Some(worker) = &self.worker else {
                break;
            };
            // A review waits, so that every opening shows on its own frame.
            let next = if self.steady {
                worker.finished.recv().ok()
            } else {
                worker.finished.try_recv().ok()
            };
            let Some(done) = next else { break };
            self.waiting -= 1;
            match &mut self.ahead {
                Some(ahead) if done.ahead => ahead.done = Some(done),
                _ => self.take(done, men, dt),
            }
        }
        let due = self.ahead.take_if(|it| it.due && it.done.is_some());
        if let Some(done) = due.and_then(|it| it.done) {
            self.take(done, men, dt);
        }
        let ground = |p: Vec3| {
            let at = |d: glam::Vec2| floor.ground_height(p.truncate() + d);
            let (x, y) = (glam::Vec2::X * 0.02, glam::Vec2::Y * 0.02);
            let slope = glam::Vec2::new(at(x) - at(-x), at(y) - at(-y)) / 0.04;
            let up = Vec3::new(-slope.x, -slope.y, 1.).normalize();
            (at(glam::Vec2::ZERO), if up.z > 0.7 { up } else { Vec3::Z })
        };
        let bars = self.bars(men);
        for fallen in &mut self.fallen {
            for part in fallen {
                part.body.advance(dt, &ground, &bars);
                if let Some(sleeve) = &mut part.sleeve {
                    let arm = part.joints[sleeve.joint].matrix();
                    let arm = part.body.motion(0.) * part.base * arm;
                    sleeve.advance(dt, arm, |p| floor.ground_height(p.truncate()));
                }
            }
        }
        for man in self.rooms.into_iter().flatten() {
            let Some(fighter) = men.get(man).copied().flatten() else {
                continue;
            };
            if let Some(frame) = &fighter.last {
                let base = frame.placement(false);
                self.last[man] = Some((base, self.broken(man, frame).0));
                if !self.parting[man] {
                    let palm = base * frame.joints[HAND].matrix();
                    let held = fighter.sword.held();
                    self.grips[man] = held.then(|| palm.inverse() * fighter.sword.transform());
                }
            }
        }
    }

    /// What a wound has changed shows from this step on.
    fn take(&mut self, mut done: Done, men: &[Option<&Fighter>], dt: f32) {
        // Skin and cloth give way together.
        let last = |man: usize| men[man].and_then(|f| f.last.as_ref());
        let now = |man: usize| last(man).map_or(0., |frame| frame.time);
        for edit in done.edits.iter_mut().filter(|_| !done.again) {
            for bend in &mut edit.bends {
                bend.since = now(edit.actor);
            }
        }
        self.shown |= !done.edits.is_empty();
        self.hand_over(done.edits);
        if let Some((man, bend, row)) = done.bend {
            let since = now(man);
            self.bends[man].push((Bend { since, ..bend }, row));
        }
        if let Some(cast) = done.cast
            && let Some(fighter) = men[cast.man]
        {
            self.release(cast, fighter, dt);
        }
    }

    /// Shins and feet, where loose parts end up between the men, and the block
    /// if there is one.
    fn bars(&self, men: &[Option<&Fighter>]) -> Vec<loose::Bar> {
        let mut bars = vec![];
        if self.fallen.iter().all(Vec::is_empty) {
            return bars;
        }
        bars.extend(self.wood.iter().flat_map(Wood::bars));
        for (fighter, fallen) in men.iter().zip(&self.fallen) {
            let Some(frame) = fighter.and_then(|f| f.last.as_ref()) else {
                continue;
            };
            let base = frame.placement(false);
            let own = |i: &usize| fallen.iter().all(|f| f.chain != Chain::Leg(*i));
            for i in (0..2).filter(own) {
                let x = 0.094 * Chain::Leg(i).side();
                let foot = joint::limb(i) + joint::FOOT;
                let shin = [Vec3::new(x, 0.032, 0.40), Vec3::new(x, 0.020, 0.13)];
                let sole = [Vec3::new(x, 0.030, 0.045), Vec3::new(x, -0.165, 0.030)];
                for (j, ends, thick) in [(foot - 1, shin, 0.060), (foot, sole, 0.044)] {
                    let place = base * frame.joints[j].matrix();
                    let ends = ends.map(|p| place.transform_point3(p));
                    bars.push(loose::Bar { ends, thick });
                }
            }
        }
        bars
    }

    /// His joints with every broken bone bent, and the far side of each.
    fn broken(&self, man: usize, frame: &Frame) -> ([Rigid; JOINTS], Vec<Rigid>) {
        let mut joints = frame.joints;
        let bends = self.bends[man].iter().map(|b| &b.0);
        let far = bent(bends, &mut joints, frame.time);
        (joints, far)
    }

    /// How a broken sword arm has moved the hand, in the world.
    fn swayed(&self, frame: &Frame, joints: &[Rigid; JOINTS]) -> Mat4 {
        let base = frame.placement(false);
        let whole = base * frame.joints[HAND].matrix();
        // An inverse is not exactly a rigid motion, and the renderer asks for one.
        rigid(base * joints[HAND].matrix() * whole.inverse()).matrix()
    }

    /// Every joint that a wound has added or changed, as one pose shows him.
    fn rows(&self, man: usize, frame: &Frame, behind: f32) -> Vec<(u8, Rigid)> {
        let (joints, far) = self.broken(man, frame);
        let breaks = &self.bends[man];
        let mut rows: Vec<(u8, Rigid)> = breaks.iter().map(|b| b.1).zip(far).collect();
        for k in breaks.iter().flat_map(|b| &b.0.beyond) {
            rows.push((*k as u8, joints[*k]));
        }
        let back = frame.placement(false).inverse();
        for part in &self.fallen[man] {
            let moved = back * part.body.motion(behind) * part.base;
            let own = part.rows.iter().map(|&(row, j)| (row, part.joints[j]));
            let own = own.chain(part.broken.iter().copied());
            rows.extend(own.map(|(row, joint)| (row, rigid(moved * joint.matrix()))));
            if let Some(sleeve) = &part.sleeve {
                let arm = rigid(moved * part.joints[sleeve.joint].matrix());
                let shifts = sleeve.shifts(part.body.along(behind));
                rows.extend((sleeve.rows..).zip(shifts.map(|p| Rigid {
                    offset: arm.point(p),
                    ..arm
                })));
            }
        }
        rows
    }

    /// Where a joint of what is left of him is, or of the part that came off.
    fn moved(&self, pose: &Pose, man: usize, joint: usize, loose: bool) -> Rigid {
        let part = self.fallen[man]
            .iter()
            .flat_map(|f| &f.rows)
            .find(|r| loose && r.1 == joint)
            .map_or(joint as u8, |r| r.0);
        let mut rows = pose.flesh.iter().flat_map(|f| f.rows[man].iter().rev());
        let row = rows.find(|r| r.0 == part);
        row.map_or(pose.actors[man].joints[joint], |r| r.1)
    }

    /// Where the sword is that went with a severed hand, after the last step.
    pub fn taken(&self, man: usize) -> Option<Mat4> {
        let with = |f: &Fallen| f.sword.map(|sword| f.body.motion(0.) * sword);
        let loose = self.fallen[man].iter().find_map(with);
        let (Some((base, joints)), true) = (&self.last[man], self.parting[man]) else {
            return loose;
        };
        let palm = *base * joints[HAND].matrix();
        loose.or(self.grips[man].map(|grip| palm * grip))
    }

    /// Where his sword is in a pose: with a severed hand that still grips it,
    /// or turned with a broken arm. `whole` is its place without either.
    pub fn sword(&self, man: usize, whole: Mat4, held: bool, pose: &Pose, behind: f32) -> Mat4 {
        for part in &self.fallen[man] {
            if let Some(sword) = part.sword {
                return part.body.motion(behind) * sword;
            }
        }
        let frame = &pose.actors[man];
        let palm = || frame.placement(false) * frame.joints[HAND].matrix();
        let grip = self.grips[man].filter(|_| self.parting[man]);
        let whole = grip.map_or(whole, |grip| rigid(palm() * grip).matrix());
        if !held && grip.is_none() || self.bends[man].is_empty() {
            return whole;
        }
        self.swayed(frame, &self.broken(man, frame).0) * whole
    }

    fn release(&mut self, cast: Cast, fighter: &Fighter, dt: f32) {
        let man = cast.man;
        let Some(frame) = &fighter.last else { return };
        let base = frame.placement(false);
        let (mut joints, far) = self.broken(man, frame);
        let sway = self.swayed(frame, &joints);
        let mut broken = vec![];
        for ((bend, row), far) in self.bends[man].iter().zip(far) {
            if cast.breaks.contains(row) {
                broken.push((*row, far));
            } else if Chain::of(bend.joint) == Some(cast.chain) && bend.share(cast.origin) > 0.5 {
                // Past a break in the same bone, the part goes with the far end.
                joints[bend.joint] = far;
            }
        }
        let main = base * joints[cast.main].matrix();
        let palette = joints.map(Rigid::dual);
        let slices = cast.weight.iter().map(|(weight, by)| {
            let place = base * by.resolve(&palette).matrix();
            weight.turned(Quat::from_mat4(&place), |p| place.transform_point3(p))
        });
        let Some(mut weight) = slices.reduce(Weight::with) else {
            return;
        };
        let mut outline: Vec<Vec3> = cast
            .outline
            .iter()
            .map(|(p, w)| base.transform_point3(w.resolve(&palette).point(*p)))
            .collect();
        // His sword hand keeps its grip.
        let palm = base * frame.joints[HAND].matrix();
        let grip = self.grips[man].take_if(|_| cast.chain == Chain::Arm(0));
        self.parting[man] &= cast.chain != Chain::Arm(0);
        let sword = grip.map(|grip| sway * rigid(palm * grip).matrix());
        if let Some(sword) = sword {
            let (more, ends) = loose::sword(fighter.sword.make, sword);
            weight = weight.with(more);
            outline.extend(ends);
        }
        // Carry on with the speed the limb had.
        let (mut velocity, mut spin) = (Vec3::ZERO, Vec3::ZERO);
        if let (Some((old, last)), true) = (&self.last[man], dt > 0.) {
            let before = *old * last[cast.main].matrix();
            let step = main * before.inverse();
            velocity = (weight.centre - step.inverse().transform_point3(weight.centre)) / dt;
            spin = Quat::from_mat4(&step).to_scaled_axis() / dt;
        }
        velocity = velocity.clamp_length_max(6.) + cast.push;
        // The blade pushed where it went through, not at the centre.
        let arm = main.transform_point3(cast.origin) - weight.centre;
        let blow = weight.moment.inverse() * arm.cross(cast.push * weight.mass);
        spin = spin.clamp_length_max(14.) + (blow * 0.4).clamp_length_max(8.);
        let ankle = match cast.chain {
            Chain::Leg(side) if cast.main != joint::limb(side) + joint::FOOT => {
                let shin = base * joints[joint::limb(side) + joint::FOOT - 1].matrix();
                let ankle = shin.transform_point3(cast.chain.ankle());
                Some([ankle, shin.transform_vector3(Vec3::Z)])
            }
            _ => None,
        };
        let mut sleeve = cast.sleeve;
        if let Some(sleeve) = &mut sleeve {
            let arm = base * joints[sleeve.joint].matrix();
            sleeve.start(arm, |p| velocity + spin.cross(p - weight.centre));
        }
        self.fallen[man].push(Fallen {
            chain: cast.chain,
            rows: cast.rows,
            body: Loose::new(weight, &outline, ankle, [velocity, spin]),
            base,
            joints,
            broken,
            sleeve,
            sword,
        });
    }

    /// Show everybody in one pose as their wounds have left them. `behind` is
    /// how long before the last step the pose looks.
    pub fn apply(&self, pose: &mut Pose, behind: f32) {
        if !self.shown {
            return;
        }
        let men = pose.actors.iter().take(self.sources.len()).enumerate();
        let falls = |parts: &Vec<Fallen>| Crew::from(parts.iter().any(Fallen::moving));
        let falling = self.fallen.iter().map(falls).enumerate();
        pose.flesh = Some(Opened {
            edits: self.edits.clone(),
            rows: men.map(|(i, frame)| self.rows(i, frame, behind)).collect(),
            falling: falling.fold(0, |all, (man, falls)| all | falls << man),
        });
        // What a room holds stands where its owner stands.
        for (place, who) in self.places.iter().zip(self.rooms) {
            if let Some(source) = who.and_then(|who| self.sources[who].as_ref()) {
                let his = pose.transforms[source.skin.part];
                pose.transforms[place.spare.parts.clone()].fill(his);
            }
        }
        for (parts, source) in self.fallen.iter().zip(&self.sources) {
            let head = parts.iter().find(|f| f.chain == Chain::Head);
            if let (Some(part), Some(source)) = (head, source) {
                let place =
                    part.body.motion(behind) * part.base * part.joints[joint::HEAD].matrix();
                for &i in &source.head {
                    pose.transforms[i] = place;
                }
            }
        }
    }
}

impl Wood {
    /// Its top as rows of round timber, and one more row for its side.
    fn bars(&self) -> Vec<loose::Bar> {
        const THICK: f32 = 0.045;
        let across = self.ahead.perp();
        let reach = self.half - THICK;
        let row = |k: i32, down: f32| {
            let y = reach * k as f32 / 3.;
            let x = (reach * reach - y * y).max(0.).sqrt();
            let middle = self.at + (self.ahead * y).extend(self.high - THICK - down);
            let side = (across * x).extend(0.);
            loose::Bar {
                ends: [middle - side, middle + side],
                thick: THICK,
            }
        };
        let rows = (-3..=3).map(|k| row(k, 0.));
        rows.chain([-3, 3].map(|k| row(k, 0.10))).collect()
    }
}

fn rigid(m: Mat4) -> Rigid {
    let (_, rotation, offset) = m.to_scale_rotation_translation();
    Rigid {
        rotation: rotation.normalize(),
        offset,
    }
}

/// What the thread that shapes the wounds has before it.
struct Bodies {
    sources: Vec<Option<Arc<Source>>>,
    places: Vec<Room>,
    rooms: Rooms,
    dress: Vec<u32>,
    open: Vec<Option<Body>>,
}

impl Bodies {
    fn work(&mut self, job: Job) -> Result<Done> {
        match job {
            Job::Dress(man, now) => {
                self.dress[man] = now;
                let body = self.open[man].as_mut();
                body.map_or_else(|| Ok(Done::default()), |body| body.change(now))
            }
            Job::Ready(man) => {
                self.of(man)?.fetch(|_| true)?;
                Ok(Done::default())
            }
            Job::Open(man, wound) => self.of(man)?.open(&wound),
            Job::Sever {
                man,
                joint,
                point,
                normal,
                push,
                ahead,
            } => {
                let done = self.of(man)?.sever(joint, point, normal, push)?;
                Ok(Done { ahead, ..done })
            }
            Job::Fracture {
                man,
                joint,
                point,
                turn,
                through,
            } => self.of(man)?.fracture(joint, point, turn, through),
            Job::Enter(room, man, past) => {
                let mut done = Done {
                    again: true,
                    ..Default::default()
                };
                let last = self.rooms[room].replace(man);
                if let Some(body) = last.and_then(|last| self.open[last].take()) {
                    done.edits.push(body.close()?);
                }
                for job in past {
                    // Whatever found no shape then finds none now.
                    let shown = self.work(job).unwrap_or_default();
                    done.edits.extend(shown.edits);
                }
                Ok(done)
            }
            Job::Reset => {
                self.rooms = AT_FIRST;
                let mut done = Done::default();
                for body in self.open.iter_mut().filter_map(Option::take) {
                    done.edits.push(body.close()?);
                }
                Ok(done)
            }
        }
    }

    /// Read a man's surfaces when his first wound asks for them.
    fn of(&mut self, man: usize) -> Result<&mut Body> {
        if self.open[man].is_none() {
            let source = self.sources[man].as_ref().context("no anatomy")?;
            let room = self.rooms.iter().position(|who| *who == Some(man));
            let room = room.and_then(|room| self.places.get(room));
            let room = room.context("no room for his wounds")?.clone();
            self.open[man] = Some(Body::load(source.clone(), man, room, self.dress[man])?);
        }
        let body = self.open[man].as_mut().context("no anatomy")?;
        ensure!(!body.midway, "an earlier wound stopped halfway");
        Ok(body)
    }
}

/// One man as his wounds have left him.
struct Body {
    man: usize,
    dress: u32,
    source: Arc<Source>,
    field: Field,
    fur: Fur,
    skin: Sheet,
    /// Garments from the skin outwards, once a wound has touched them.
    cloth: Vec<Option<Sheet>>,
    flesh: Sheet,
    cuts: Vec<Cut>,
    severed: Vec<Sever>,
    rig: Rig,
    room: Room,
    /// While a wound is being laid in. If it stays, that wound went wrong, and
    /// what is drawn no longer matches what is known here.
    midway: bool,
}

/// A severed limb before its two ends are laid back, with the side of the
/// plane on which each point lies.
struct Section {
    skin: Patch,
    skin_side: Vec<i8>,
    /// Tissue that earlier wounds have shown.
    old: Patch,
    old_side: Vec<i8>,
    /// The section of each end and its bone.
    stump: [Patch; 2],
    end: [Patch; 2],
    cloth: Vec<(usize, Patch, Vec<i8>)>,
}

/// Living tissue in kg/m³.
const DENSITY: f32 = 1060.;
/// A wound that finds too little room is made again in larger faces, up to
/// about this many times their usual size.
const COARSEST: f32 = 4.;
/// The hand that holds the sword.
const HAND: usize = joint::limb(0) + joint::HAND;

impl Body {
    fn load(source: Arc<Source>, man: usize, room: Room, dress: u32) -> Result<Self> {
        let field = Field::open(&source.field, source.walk.stature, source.walk.spread())?;
        let fur = Fur::new(&source, &field.hairs)?;
        Ok(Self {
            man,
            dress,
            field,
            fur,
            skin: Sheet::load(&source.skin)?,
            cloth: source.cloth.iter().map(|_| None).collect(),
            flesh: Sheet::empty(Layer::Flesh),
            cuts: vec![],
            severed: vec![],
            rig: Rig::new(source.walk.clone()),
            room,
            source,
            midway: false,
        })
    }

    /// The start of whatever changes on him.
    fn edit(&self) -> Edit {
        Edit {
            actor: self.man,
            room: self.room.which,
            first: self.room.vertices,
            ..Default::default()
        }
    }

    /// Take along what earlier wounds have made of a garment when it comes
    /// off, and bring it back.
    fn change(&mut self, dress: u32) -> Result<Done> {
        let mut edit = self.edit();
        for (from, sheet) in self.source.cloth.iter().zip(&self.cloth) {
            let on = from.wear.shows(dress);
            if let Some(sheet) = sheet
                && on != from.wear.shows(self.dress)
            {
                sheet.show(on, &self.room, &mut edit)?;
            }
        }
        self.dress = dress;
        let changed = !edit.replaced.is_empty();
        Ok(Done {
            edits: changed.then_some(edit).into_iter().collect(),
            ..Default::default()
        })
    }

    /// A garment that he has on, once it has been read.
    fn garment(&self, i: usize) -> Option<&Sheet> {
        let on = self.source.cloth[i].wear.shows(self.dress);
        self.cloth[i].as_ref().filter(|_| on)
    }

    /// Read the garments that he has on and that pass a test.
    fn fetch(&mut self, wanted: impl Fn(&Origin) -> bool + Sync) -> Result<()> {
        let mut slots: Vec<(&Origin, &mut Option<Sheet>, Result<()>)> = self
            .source
            .cloth
            .iter()
            .zip(&mut self.cloth)
            .filter(|(from, slot)| slot.is_none() && from.wear.shows(self.dress) && wanted(from))
            .map(|(from, slot)| (from, slot, Ok(())))
            .collect();
        nets::share(
            &mut slots,
            0,
            1,
            &|_, (from, slot, done)| match Sheet::load(from) {
                Ok(sheet) => **slot = Some(sheet),
                Err(e) => *done = Err(e),
            },
        );
        slots.into_iter().try_for_each(|s| s.2)
    }

    fn close(mut self) -> Result<Edit> {
        let mut edit = Edit {
            actor: self.man,
            room: self.room.which,
            reset: true,
            ..Default::default()
        };
        let walk = &self.source.walk;
        self.skin.restore(walk, &mut edit);
        for sheet in self.cloth.iter().flatten() {
            sheet.restore(walk, &mut edit);
        }
        self.fur.restore(&self.field.hairs, &self.rig, &mut edit)?;
        Ok(edit)
    }

    fn report(&self, what: &str, edit: &Edit, clock: std::time::Instant) {
        if std::env::var_os("ENGLANDRPG_FLESH_REVIEW").is_none() {
            return;
        }
        let faces = |flesh: bool| -> usize {
            let tissue = self.room.spare.parts.start;
            let these = edit.faces.iter().filter(|f| (f.0 == tissue) == flesh);
            these.map(|f| f.2.len()).sum()
        };
        println!(
            "Wound     man {}  {what}  {} vertices  {} faces of tissue  {} of cover  {} moved  {:.1} ms",
            self.man,
            edit.vertices.len(),
            faces(true),
            faces(false),
            edit.moved(),
            clock.elapsed().as_secs_f64() * 1e3
        );
    }

    fn open(&mut self, wound: &Wound) -> Result<Done> {
        // The wound was measured on the man as he was fitted.
        let Some(mut cut) = Cut::new(&self.skin, wound, None) else {
            return Ok(Done::default());
        };
        cut.coarse = self.room.coarse();
        // The same blow may have broken the bone.
        let chain = Chain::of(rig::bone(cut.joint));
        if let Some(out) = chain.and_then(|c| self.rig.snapped(c, cut.origin, cut.across)) {
            cut.snap(out);
        }
        let close = |c: &Cut| c.origin.distance(cut.origin) < 0.012;
        // The last of the room is for limbs.
        if self.cuts.iter().any(close) || self.gone(cut.origin) || self.room.full() > 0.8 {
            return Ok(Done::default());
        }
        self.part(cut, None)
    }

    /// Every garment that a cut goes through, from the skin outwards.
    fn unpick(&self, cut: &Cut) -> Vec<(usize, Patch)> {
        let mut over = 0.;
        let mut parted = vec![];
        for (i, from) in self.source.cloth.iter().enumerate() {
            let Some(sheet) = self.garment(i).filter(|_| from.covers(cut.origin)) else {
                continue;
            };
            let thread = thread(from.layer);
            let patch = cut.apply(sheet, Cover::Cloth { over, thread }, |face| {
                let id = sheet.faces[face as usize][0];
                sheet.piece(id) == 0 && belongs(sheet, id, cut.joint)
            });
            if patch.nodes.iter().any(|n| n.old == patch::NEW) {
                parted.push((i, patch));
                over += 0.0018;
            }
        }
        parted
    }

    /// The garments of some pieces of cloth.
    fn dressed<'a>(
        &'a self,
        cloth: impl Iterator<Item = (usize, &'a Patch)>,
    ) -> impl Iterator<Item = (&'a Sheet, &'a Patch)> {
        cloth.filter_map(|(i, patch)| Some((self.cloth[i].as_ref()?, patch)))
    }

    /// Lay a cut open. `end` is a broken bone that stands in it.
    fn part(&mut self, mut cut: Cut, end: Option<Patch>) -> Result<Done> {
        let clock = std::time::Instant::now();
        let [lo, hi] = cut.bounds();
        let block = self.field.block(lo, hi)?;
        self.fetch(|from| from.covers(cut.origin))?;
        let (skin, old, walls, bone, cloth) = loop {
            let skin = cut.apply(&self.skin, Cover::Skin, |f| {
                self.skin.piece(self.skin.faces[f as usize][0]) == 0
            });
            let ((old, walls, bone), cloth) = rayon_core::join(
                || {
                    let old = cut.apply(&self.flesh, Cover::Skin, |_| true);
                    let mut walls = cut.walls(&skin, &block);
                    for other in &self.cuts {
                        other.cross(&mut walls);
                    }
                    cut::smooth(&mut walls);
                    let bone = end.clone().unwrap_or_else(|| cut.bone(&block, &self.cuts));
                    (old, walls, bone)
                },
                || self.unpick(&cut),
            );
            let tissue = [&old, &walls, &bone].map(|p| (&self.flesh, p));
            let mut pieces = vec![(&self.skin, &skin)];
            pieces.extend(tissue);
            pieces.extend(self.dressed(cloth.iter().map(|c| (c.0, &c.1))));
            match self.room.check(&pieces) {
                Ok(()) => break (skin, old, walls, bone, cloth),
                Err(full) if cut.coarse > COARSEST => return Err(full),
                Err(_) => cut.coarse *= 1.7,
            }
        };
        self.midway = true;
        let mut work = Work {
            edit: self.edit(),
            room: &mut self.room,
            rig: &self.rig,
            was: &self.rig,
            stiff: None,
            idle: vec![],
        };
        self.skin.lay(&skin, &mut work)?;
        self.flesh.lay(&old, &mut work)?;
        self.flesh.lay(&walls, &mut work)?;
        self.flesh.lay(&bone, &mut work)?;
        for (i, patch) in &cloth {
            self.cloth[*i].as_mut().unwrap().lay(patch, &mut work)?;
        }
        // Hairs stand in the skin and go with its edges.
        let follow = |root: Vec3, piece: u8| {
            let shift = cut.hair(root);
            (piece == 0 && shift.length_squared() > 1e-9).then_some((shift, piece))
        };
        let blade = |p: Vec3| cut.blade(p);
        self.fur
            .follow(&self.field.hairs, follow, blade, &mut work)?;
        let edit = work.done();
        self.report(&format!("cut on joint {}", cut.joint), &edit, clock);
        self.cuts.push(cut);
        self.midway = false;
        Ok(Done {
            edits: vec![edit],
            ..Default::default()
        })
    }

    /// Whether a point went with an earlier severed part.
    fn gone(&self, p: Vec3) -> bool {
        self.severed
            .iter()
            .any(|s| s.height(p) > 0. && s.owns(p, &self.source.walk))
    }

    /// Middle and half size of what is left of a limb, where a plane goes
    /// through it.
    fn girth(&self, chain: Chain, origin: Vec3, normal: Vec3) -> Option<[Vec3; 2]> {
        let (mut low, mut high) = (Vec3::INFINITY, Vec3::NEG_INFINITY);
        for i in 0..self.skin.originals() {
            let p = self.skin.rest(i);
            if (p - origin).dot(normal).abs() < 0.003
                && chain.holds(p, self.source.walk.stature)
                && self.skin.piece(i) == 0
            {
                low = low.min(p);
                high = high.max(p);
            }
        }
        (low.x <= high.x).then(|| [(low + high) * 0.5, (high - low) * 0.5])
    }

    /// Every garment on both sides of a severing plane: its number, the piece
    /// to lay back and the side of each point.
    fn tailor(&self, sever: &Sever) -> Vec<(usize, Patch, Vec<i8>)> {
        let mut over = 0.;
        let mut parted = vec![];
        for (i, from) in self.source.cloth.iter().enumerate() {
            let there = past(from, sever.chain, sever.origin);
            let Some(sheet) = self.garment(i).filter(|_| there) else {
                continue;
            };
            let thread = thread(from.layer);
            let (patch, side, _) = sever.apply(sheet, Cover::Cloth { over, thread }, |f, _| {
                let id = sheet.faces[f as usize][0];
                sheet.piece(id) == 0 && worn(sheet, id, sever)
            });
            if patch.nodes.iter().any(|n| n.old == patch::NEW) {
                over += 0.0018;
            }
            parted.push((i, patch, side));
        }
        parted
    }

    /// The sleeve that an arm takes along, and what the renderer has to know
    /// about it. `row` moves the bone of the forearm.
    fn sleeve(&mut self, sever: &Sever, bone: usize, row: u8) -> Option<(Arm, loose::Sleeve)> {
        let walk = &self.source.walk;
        let elbow = 1.111 + 0.674 * walk.stature;
        let skin = (0..self.skin.originals()).step_by(3).filter_map(|i| {
            let p = self.skin.rest(i);
            let away = sever.height(p) > 0. && self.skin.piece(i) == 0 && sever.owns(p, walk);
            away.then(|| (p, self.rig.bind(p, Region::Body, 0, Hold::Soft)))
        });
        let skin: Vec<(Vec3, Weights)> = skin.collect();
        let girth = Girth::new(&skin.iter().map(|s| s.0).collect::<Vec<_>>())?;
        // The outermost one shows.
        let mut slack = vec![];
        let garments = (0..self.cloth.len()).rev().filter_map(|i| self.garment(i));
        for sheet in garments.filter(|s| s.sewn()) {
            let points = (0..sheet.originals()).step_by(5).filter(|&i| {
                let p = sheet.rest(i);
                p.z < elbow - 0.03
                    && sever.height(p) > 0.
                    && sheet.piece(i) == 0
                    && worn(sheet, i, sever)
            });
            slack.extend(points.map(|i| (girth.gap(sheet.rest(i)).0, sheet.rest(i).z)));
            if slack.len() > 40 {
                break;
            }
            slack.clear();
        }
        slack.sort_by(|a, b| a.0.total_cmp(&b.0));
        let loose = slack.get(slack.len() * 3 / 4)?.0;
        if loose < 0.004 {
            return None;
        }
        let z = slack.iter().map(|s| s.1).sum::<f32>() / slack.len() as f32;
        let (middle, wide) = girth.ring(z);
        let rows = self.rig.sleeve()?;
        let arm = Arm {
            like: row,
            rows,
            skin,
            elbow,
            loose: loose * loose::Sleeve::SPAN,
        };
        let sleeve = loose::Sleeve::new(rows, bone, middle.extend(z), wide, loose);
        Some((arm, sleeve))
    }

    /// Where a blow to a limb takes it off, with the garments there at hand.
    fn plane(&mut self, joint: usize, point: Vec3, normal: Vec3) -> Result<Sever> {
        let mut sever = Sever::new(joint, point, normal, &self.source.walk)
            .context("not a cut through a limb")?;
        if let Some([middle, _]) = self.girth(sever.chain, sever.origin, sever.normal) {
            sever.centre(middle);
        }
        sever.coarse = self.room.coarse();
        self.fetch(|from| past(from, sever.chain, sever.origin))?;
        Ok(sever)
    }

    /// Both ends of a limb and everything that covers them.
    fn section(&mut self, sever: &Sever) -> Result<Section> {
        let walk = &self.source.walk.clone();
        let whole = |sheet: &Sheet, f: u32| sheet.piece(sheet.faces[f as usize][0]) == 0;
        let (skin, skin_side, rim) = sever.apply(&self.skin, Cover::Skin, |f, p| {
            whole(&self.skin, f) && sever.owns(p, walk)
        });
        let short = self.severed.iter().any(|s| s.chain == sever.chain);
        let outline = sever.outline(&rim).context(if short {
            "too little of this limb is left to cut again"
        } else {
            "the cut misses the skin"
        })?;
        let (old, old_side, _) = sever.apply(&self.flesh, Cover::Skin, |f, p| {
            whole(&self.flesh, f) && sever.owns(p, walk)
        });
        let [lo, hi] = sever.bounds(&outline);
        let block = self.field.block(lo, hi)?;
        let fill = Fill::new(&outline, sever.coarse);
        let ends = || {
            let bone = |side: i8| sever.bone(&outline, side, &block);
            let (spots, (stump, end)) = rayon_core::join(
                || sever.face(&fill, &block),
                || rayon_core::join(|| bone(-1), || bone(1)),
            );
            let cap = |side: i8, bone: &Patch| sever.cap(&outline, &fill, &spots, side, bone);
            let caps = rayon_core::join(|| cap(-1, &stump), || cap(1, &end));
            ([caps.0, stump], [caps.1, end])
        };
        let ((stump, end), cloth) = rayon_core::join(ends, || self.tailor(sever));
        Ok(Section {
            skin,
            skin_side,
            old,
            old_side,
            stump,
            end,
            cloth,
        })
    }

    fn sever(&mut self, joint: usize, point: Vec3, normal: Vec3, push: Vec3) -> Result<Done> {
        let clock = std::time::Instant::now();
        ensure!(!self.gone(point), "this part has already come off");
        let mut sever = self.plane(joint, point, normal)?;
        let mut slanted = true;
        let Section {
            mut skin,
            skin_side,
            mut old,
            old_side,
            stump: [stump, stump_bone],
            end: [mut end, mut end_bone],
            mut cloth,
        } = loop {
            let cut = match self.section(&sever) {
                Err(_) if std::mem::take(&mut slanted) => {
                    // Its outline does not close: go straight across.
                    sever = self.plane(joint, point, Vec3::ZERO)?;
                    continue;
                }
                cut => cut?,
            };
            let tissue = [&cut.old].into_iter().chain(&cut.stump).chain(&cut.end);
            let mut pieces = vec![(&self.skin, &cut.skin)];
            pieces.extend(tissue.map(|p| (&self.flesh, p)));
            pieces.extend(self.dressed(cut.cloth.iter().map(|c| (c.0, &c.1))));
            match self.room.check(&pieces) {
                Ok(()) => break cut,
                Err(full) if sever.coarse > COARSEST => return Err(full),
                Err(_) => sever.coarse *= 1.7,
            }
        };
        let sever = sever;
        let walk = self.source.walk.clone();
        // A sleeve is taken as the last frame showed it around the forearm.
        let bone = match sever.chain {
            Chain::Arm(i) => joint::limb(i) + joint::HAND - 1,
            _ => joint,
        };
        let like = self.rig.bone(bone, sever.origin);
        let (arm, sleeve) = self.sleeve(&sever, bone, like).unzip();
        let away = |p: Vec3| sever.height(p) > 0.;
        let was = self.rig.clone();
        let rig::Detached {
            piece,
            rows,
            breaks,
        } = self
            .rig
            .detach(joint, away)
            .context("too many loose parts")?;
        self.midway = true;
        let give = |patch: &mut Patch, side: &[i8]| {
            for (node, side) in patch.nodes.iter_mut().zip(side) {
                if *side > 0 {
                    node.piece = piece;
                }
            }
        };
        give(&mut skin, &skin_side);
        give(&mut old, &old_side);
        for patch in [&mut end, &mut end_bone] {
            let all = vec![1; patch.nodes.len()];
            give(patch, &all);
        }
        for (_, patch, side) in &mut cloth {
            give(patch, side);
        }
        let main = rows
            .iter()
            .find(|r| r.1 == bone)
            .context("a part without its own joint")?;
        let mut work = Work {
            edit: Edit { arm, ..self.edit() },
            room: &mut self.room,
            rig: &self.rig,
            was: &was,
            stiff: Some(Stiff { like, row: main.0 }),
            idle: vec![],
        };
        self.skin.lay(&skin, &mut work)?;
        for patch in [&old, &stump, &stump_bone, &end, &end_bone] {
            self.flesh.lay(patch, &mut work)?;
        }
        for (i, patch, _) in &cloth {
            self.cloth[*i].as_mut().unwrap().lay(patch, &mut work)?;
        }
        // Everything past the plane goes too, and what stays near it stops
        // listening to the joints that left.
        let lost = |sheet: &Sheet, id: u32| {
            let p = sheet.rest(id);
            sever.height(p) > 0. && sever.owns(p, &walk)
        };
        let near = |p: Vec3| sever.near(p);
        self.skin.detach(piece, near, lost, &mut work)?;
        self.flesh.detach(piece, near, lost, &mut work)?;
        for (i, _, _) in &cloth {
            let lost = |sheet: &Sheet, id: u32| {
                sever.height(sheet.rest(id)) > 0. && worn(sheet, id, &sever)
            };
            let sheet = self.cloth[*i].as_mut().unwrap();
            sheet.detach(piece, |_| true, lost, &mut work)?;
        }
        let own = |p: Vec3| sever.owns(p, &walk);
        let follow = |root: Vec3, from: u8| {
            // Hairs beside the armpit listen to the arm a little as well.
            (from == 0 && near(root)).then(|| match own(root) {
                true if sever.height(root) > 0. => (sever.hair(root), piece),
                true => (sever.hair(root), 0),
                false => (Vec3::ZERO, 0),
            })
        };
        let blade = |p: Vec3| own(p).then(|| sever.height(p));
        self.fur
            .follow(&self.field.hairs, follow, blade, &mut work)?;
        let edit = work.done();
        // Skin and section together close the loose part.
        let solid = |sheet: &Sheet| -> Vec<[Vec3; 3]> {
            let faces = sheet.triangles();
            faces
                .filter(|(i, _)| sheet.piece(sheet.faces[*i as usize][0]) == piece)
                .map(|f| f.1)
                .collect()
        };
        let mut faces = solid(&self.skin);
        let cap = end
            .faces
            .iter()
            .map(|f| f.ids.map(|i| end.nodes[i as usize].rest));
        faces.extend(cap);
        let weight = Weight::solid(faces.iter().copied(), sever.origin, DENSITY);
        let mut outline: Vec<Vec3> = faces.iter().step_by(5).map(|f| f[0]).collect();
        for (i, _, _) in &cloth {
            let points = solid(self.cloth[*i].as_ref().unwrap());
            outline.extend(points.iter().step_by(11).map(|f| f[0]));
        }
        let bound = |p: Vec3| (p, weights(p, &walk, Region::Body, None));
        self.report(
            &format!("part of {:.2} kg off joint {joint}", weight.mass),
            &edit,
            clock,
        );
        let discs = weight.discs(faces.iter().map(|f| f[0]));
        let cast = Cast {
            man: self.man,
            chain: sever.chain,
            rows,
            breaks,
            main: joint,
            origin: sever.origin,
            weight: discs.into_iter().map(|d| (d, bound(d.centre).1)).collect(),
            outline: outline.into_iter().map(bound).collect(),
            sleeve,
            push,
        };
        self.severed.push(sever);
        self.midway = false;
        Ok(Done {
            edits: vec![edit],
            cast: Some(cast),
            ..Default::default()
        })
    }

    fn fracture(&mut self, joint: usize, point: Vec3, turn: Quat, through: bool) -> Result<Done> {
        let clock = std::time::Instant::now();
        ensure!(!self.gone(point), "this part has already come off");
        let chain = Chain::of(joint).context("not a limb")?;
        let axis = chain.outward();
        // Right below the armpit or the crotch is as high as a limb can bend.
        let walk = self.source.walk.clone();
        let root = chain.root(walk.stature).into_iter().map(|p| p.z);
        let high = root.fold(point.z, |a, b| a.min(b - 0.012));
        let point = point.with_z(high);
        let whole = [point, Vec3::splat(0.04)];
        let [middle, half] = self.girth(chain, point, axis).unwrap_or(whole);
        // The ends hinge on each other where the blow left them. That is well
        // inside the limb, or the bones would part.
        let off = (point - middle).reject_from_normalized(axis);
        let off = off.clamp(-0.7 * half, 0.7 * half);
        let point = middle + off;
        // The bend and the overlap of the ends both shorten the skin on its
        // inside. Over too small a length that would fold up.
        let away = (turn * axis).reject_from_normalized(axis);
        let away = away.normalize_or_zero();
        let inside = away.abs().dot(half) - away.dot(off);
        let slip = ends::slip(axis, turn, through);
        let short = inside * axis.angle_between(turn * axis) - axis.dot(slip);
        let mut bend = Bend {
            joint,
            beyond: rig::beyond(joint),
            point,
            axis,
            turn,
            slip,
            soft: (0.95 * short).clamp(0.022, 0.045),
            since: f32::NEG_INFINITY,
        };
        let end = if through {
            let near = Vec3::splat(0.075);
            let block = self.field.block(point - near, point + near)?;
            ends::End::new(&block, &bend, self.room.coarse())
        } else {
            None
        };
        let tear = end
            .as_ref()
            .and_then(|end| Cut::new(&self.skin, &end.wound(joint), Some(end.width())));
        if tear.is_none() {
            bend.slip = ends::slip(axis, turn, false);
        }
        // The boot below a broken shin goes along with the foot.
        let bends = |from: &Origin| from.region == Region::Lower && past(from, chain, point);
        self.fetch(bends)?;
        let was = self.rig.clone();
        let row = self
            .rig
            .snap(bend.clone())
            .context("this bone cannot break again")?;
        self.midway = true;
        let near = |p: Vec3| bend.share(p) > 0. && chain.holds(p, walk.stature);
        let mut work = Work {
            edit: self.edit(),
            room: &mut self.room,
            rig: &self.rig,
            was: &was,
            stiff: None,
            idle: vec![],
        };
        self.skin.rebind(near, &mut work);
        self.flesh.rebind(near, &mut work);
        // A hair may hang into the bend from this far above it, or from the
        // trunk beside it.
        let beside = Vec3::X * chain.side() * 0.02;
        let tips = [Vec3::ZERO, beside].map(|p| [p, p + 0.04 * axis]);
        let follow = |root: Vec3, piece: u8| {
            let hangs = tips.iter().flatten().any(|&tip| near(root + tip));
            (piece == 0 && hangs).then_some((Vec3::ZERO, 0))
        };
        self.fur
            .follow(&self.field.hairs, follow, |_| None, &mut work)?;
        for (from, slot) in self.source.cloth.iter().zip(&mut self.cloth) {
            if let Some(sheet) = slot.as_mut().filter(|_| bends(from)) {
                sheet.rebind(near, &mut work);
            }
        }
        let mut edit = work.done();
        edit.bends.push(bend.clone());
        self.report(&format!("break in joint {joint}"), &edit, clock);
        self.midway = false;
        let mut edits = vec![edit];
        if let (Some(tear), Some(end)) = (tear, end) {
            match self.part(tear, Some(end.bone)) {
                Ok(done) => edits.extend(done.edits),
                Err(e) => eprintln!("A broken bone stays inside: {e:#}"),
            }
        }
        Ok(Done {
            edits,
            bend: Some((self.man, bend, row)),
            ..Default::default()
        })
    }
}

/// Length of the ends that a cut edge leaves. Fulled wool holds its own and
/// leather has none.
fn thread(cloth: Layer) -> f32 {
    match cloth {
        Layer::Linen => 0.0021,
        Layer::Wool => 0.0009,
        _ => 0.,
    }
}

/// Whether a cut in the bone of `joint` may part this point of a garment. The
/// arm hangs beside the ribs and hips in the bind pose, and the legs beside
/// each other. None may be cut by a blow to the next.
fn belongs(sheet: &Sheet, id: u32, joint: usize) -> bool {
    let sewn = sheet.sleeve(id);
    let chain = Chain::of(joint);
    let same = |c: Chain| sheet.rest(id).x * c.side() > 0.;
    match chain {
        Some(c @ Chain::Arm(_)) => sewn.is_some_and(|s| s > 0.3) && same(c),
        Some(c @ Chain::Leg(_)) => sewn.map_or(same(c), |s| s < 0.7),
        _ => sewn.is_none_or(|s| s < 0.7),
    }
}

/// Whether a garment covers a limb where it comes off or breaks, or further
/// down the same leg. The hem of the braies above may listen to the shin too.
fn past(from: &Origin, chain: Chain, at: Vec3) -> bool {
    let [low, high] = from.bounds;
    let side = chain.side();
    let below = low.z < at.z + 0.28 && (low.x * side).max(high.x * side) > 0.;
    from.covers(at) || matches!(chain, Chain::Leg(_)) && below
}

/// Whether a point of a garment goes with the limb that it covers. A shirt or
/// coat stays on him, with the skirt over his legs and the collar.
fn worn(sheet: &Sheet, id: u32, sever: &Sever) -> bool {
    match sever.chain {
        Chain::Arm(_) => belongs(sheet, id, sever.joint),
        Chain::Leg(i) => sheet.sleeve(id).is_none() && usize::from(sheet.rest(id).x > 0.) == i,
        Chain::Head => false,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn one_blow_may_open_two_parts_of_the_body_and_go_deeper() {
        let wound = |joint, depth, time| Wound {
            joint,
            entry: Vec3::ZERO,
            along: Vec3::X,
            inward: Vec3::Y,
            length: 0.05,
            depth,
            through: Default::default(),
            area: Default::default(),
            time,
        };
        const CHEST: usize = 2;
        let (arm, forearm) = (
            joint::limb(1) + joint::ARM,
            joint::limb(1) + joint::HAND - 1,
        );
        let mut seen = vec![];
        for (joint, depth, time) in [
            (CHEST, 0.010, 1.),
            (arm, 0.006, 1.),
            (forearm, 0.008, 1.),
            // The same blow goes on into the hand, then another one follows.
            (forearm + 1, 0.012, 1.),
            (CHEST, 0.004, 2.),
            (arm, 0.006, 1.),
        ] {
            note(&mut seen, &wound(joint, depth, time));
        }
        let kept: Vec<_> = seen.iter().map(|s| (s.wound.joint, s.wound.time)).collect();
        assert_eq!(
            kept,
            [(CHEST, 1.), (arm, 1.), (forearm + 1, 1.), (CHEST, 2.)]
        );
    }
}
