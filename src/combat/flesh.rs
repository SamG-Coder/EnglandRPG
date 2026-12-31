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
//! What a blade bares needs room on the card. Everybody has some of his own,
//! and it grows with his wounds out of one store for all (scene/spare.rs).
mod body;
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
        Crew, Frame, JOINTS, Region, Rigid, Spare, Weights,
        cloth::{Bend, Order, Pattern, bent},
        joint, weights,
    },
    scene::Scene,
};
use anyhow::{Context, Result, ensure};
use body::Body;
use cut::Cut;
use field::Field;
use glam::{Mat4, Quat, Vec3};
use loose::{Loose, Weight};
use patch::{Kind as Cover, Patch};
use rig::{Chain, Hold, Rig};
pub(super) use sever::Lost;
use sever::{Fill, Sever};
use shell::{Fur, Origin, Place, Room, Sheet, Source, Store, Work};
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
    /// Nothing is open on him any more.
    Close(usize),
    Reset,
}

/// What a finished job hands back.
#[derive(Default)]
struct Done {
    edits: Vec<Edit>,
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

/// The hand that holds the sword.
const HAND: usize = joint::limb(0) + joint::HAND;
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
    /// Everybody's room as it is while nothing is in it.
    places: Vec<Option<Place>>,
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
        let faces = |spare: &Spare| -> u32 {
            let parts = scene.parts[spare.parts.clone()].iter();
            parts.map(|p| p.count).sum()
        };
        let faces = scene.rooms.iter().map(faces).sum();
        let store = Store::new(scene.store.len() as u32, faces);
        let mut places = blank(scene.actors.len());
        for (which, spare) in scene.rooms.iter().enumerate() {
            let man = scene.parts[spare.parts.start].actor;
            places[man] = Some(Place {
                which,
                spare: spare.clone(),
                store: store.clone(),
            });
        }
        let dress = scene.actors.iter().map(|a| a.dress).collect();
        Ok(Self::of(sources.collect::<Result<_>>()?, places, dress))
    }

    fn of(sources: Vec<Option<Arc<Source>>>, places: Vec<Option<Place>>, dress: Vec<u32>) -> Self {
        let mut flesh = Self {
            sources,
            places,
            dress,
            ..Self::default()
        };
        flesh.begin();
        flesh
    }

    /// Everybody is sound.
    fn begin(&mut self) {
        let men = self.sources.len();
        self.ready = blank(men);
        self.seen = blank(men);
        self.through = blank(men);
        self.fallen = blank(men);
        self.bends = blank(men);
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
                if self.worker.is_some() {
                    self.send(Job::Dress(man, now));
                }
            }
        }
    }

    /// Whatever was opened on him has closed again, and nobody sees it.
    pub fn heal(&mut self, man: usize) {
        (self.ready[man], self.parting[man]) = (false, false);
        self.seen[man].clear();
        self.through[man].clear();
        self.fallen[man].clear();
        self.bends[man].clear();
        if self.worker.is_some() {
            self.send(Job::Close(man));
        }
    }

    fn send(&mut self, job: Job) {
        let worker = self.worker.get_or_insert_with(|| {
            Worker::start(Bodies {
                sources: self.sources.clone(),
                places: self.places.clone(),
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
        if self.sources[man].is_none() || self.ahead.is_some() {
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
            }
            _ => self.send(job),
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
            self.send(job);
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
                self.send(Job::Open(man, wound));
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
        for (man, fighter) in men.iter().enumerate().take(self.sources.len()) {
            let Some(fighter) = fighter.filter(|_| self.sources[man].is_some()) else {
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
        for edit in &mut done.edits {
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
        if self.bends[man].is_empty() && self.fallen[man].is_empty() {
            return vec![];
        }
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
        for (place, source) in self.places.iter().zip(&self.sources) {
            if let (Some(place), Some(source)) = (place, source) {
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
        // A row on the very edge would have no length.
        const ROWS: [f32; 4] = [0., 0.33, 0.67, 0.93];
        let across = self.ahead.perp();
        let reach = self.half - THICK;
        let row = |k: i32, down: f32| {
            let y = reach * ROWS[k.unsigned_abs() as usize] * k.signum() as f32;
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
    places: Vec<Option<Place>>,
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
            Job::Close(man) => {
                let body = self.open[man].take();
                Ok(Done {
                    edits: body.map(Body::close).transpose()?.into_iter().collect(),
                    ..Default::default()
                })
            }
            Job::Reset => {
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
            let room = self.places[man].clone();
            let room = room.context("no room for his wounds")?;
            self.open[man] = Some(Body::load(
                source.clone(),
                man,
                Room::new(room),
                self.dress[man],
            )?);
        }
        let body = self.open[man].as_mut().context("no anatomy")?;
        ensure!(!body.midway, "an earlier wound stopped halfway");
        Ok(body)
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

    /// A weight like a head goes over the edge of the block in several ways. It
    /// slides along the wood and never through it.
    #[test]
    fn what_rolls_over_the_edge_of_the_block_does_not_sink_into_it() {
        let wood = Wood {
            at: Vec3::ZERO,
            ahead: glam::Vec2::Y,
            half: 0.23,
            high: 0.5,
            hollow: [0.; 3],
        };
        let ground = |_: Vec3| (0., Vec3::Z);
        let mut worst = 0f32;
        for turn in 0..12 {
            let way = glam::Vec2::from_angle(turn as f32 * 0.52);
            let lift = (0.08 * way).extend(0.62);
            // Points all over a ball of eleven centimetres.
            let points: Vec<Vec3> = (0..240)
                .map(|k| {
                    let z = 1. - 2. * (k as f32 + 0.5) / 240.;
                    let round = glam::Vec2::from_angle(2.4 * k as f32) * (1. - z * z).sqrt();
                    lift + 0.11 * round.extend(z)
                })
                .collect();
            let weight = Weight {
                mass: 4.6,
                centre: lift,
                moment: glam::Mat3::IDENTITY * 0.4 * 4.6 * 0.11 * 0.11,
            };
            let motion = [(0.55 * way).extend(0.15), Vec3::ZERO];
            let mut body = Loose::new(weight, &points, None, motion);
            for _ in 0..180 {
                body.advance(1. / 60., &ground, &wood.bars());
                let at = body.motion(0.);
                for p in &points {
                    let p = at.transform_point3(*p);
                    let deep = (wood.half - p.truncate().length()).min(wood.high - p.z);
                    worst = worst.max(deep);
                }
            }
        }
        assert!(worst < 0.03, "{worst} m inside the wood");
    }

    #[test]
    fn the_block_is_solid_up_to_its_rim() {
        let wood = Wood {
            at: Vec3::new(3., 1., 0.2),
            ahead: glam::Vec2::Y,
            half: 0.23,
            high: 0.5,
            hollow: [0.; 3],
        };
        let bars = wood.bars();
        assert_eq!(bars.len(), 9);
        let mut far = 0f32;
        for bar in &bars {
            let [a, b] = bar.ends;
            assert!(a.distance(b) > 0.1, "a row without a length");
            for end in bar.ends {
                let out = (end - wood.at).truncate().length() + bar.thick;
                far = far.max(out);
                assert!(out <= wood.half + 1e-4, "{out} m from the middle");
            }
        }
        assert!(far > wood.half - 1e-3);
    }
}
