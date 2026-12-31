//! The surfaces of one man as the wounds have left them. Files are read when
//! the first wound needs them. Each change goes to the renderer as an `Edit`.
use super::{
    field::Hair,
    nets::spread,
    patch::{Face, Map, NEW, Node, Patch},
    rig::{Hold, Rig, shares},
};
use crate::{
    accel::{Binding, Edit, Follow, Runs, Stiff},
    nvidia::layers::Layer,
    people::{
        Region, Spare, Stretch, Walk, Wear,
        cloth::{Attachment, Budget, Fabric, Pattern},
        weights,
    },
    scene::{
        Vertex,
        resident::layers,
        spare::{LAYERS, PAGE, VERTICES},
    },
};
use anyhow::{Context, Result, ensure};
use glam::{Vec3, Vec4};
use std::{
    fs::File,
    io::{Read, Seek, SeekFrom},
    path::PathBuf,
    sync::{
        Arc,
        atomic::{AtomicU32, Ordering},
    },
};

/// Where one skin or garment comes from, and where its faces are drawn.
#[derive(Clone)]
pub(super) struct Origin {
    pub path: PathBuf,
    /// Whole file, then the section that this surface uses.
    pub stored: usize,
    pub vertices: usize,
    pub faces: usize,
    /// Those of them that come after all the others in the scene.
    pub deep: Arc<[u32]>,
    /// Scene part, first scene vertex, and one sample to prove the match.
    pub part: usize,
    pub first: u32,
    pub probe: [Vec4; 2],
    /// Bounds in the bind pose.
    pub bounds: [Vec3; 2],
    pub map: f32,
    pub base: u16,
    pub wear: Wear,
    pub region: Region,
    pub fabric: Option<Fabric>,
    /// What a layer over another garment needs to know of that one.
    pub under: Budget,
    pub layer: Layer,
}

/// Corners and faces that nobody has yet of the store that all wounds share
/// (scene/spare.rs).
pub(super) struct Store([AtomicU32; 2]);

/// Where the surfaces of one man's wounds go. Nothing is in it yet.
#[derive(Clone)]
pub(super) struct Place {
    /// Its number in the scene.
    pub which: usize,
    pub spare: Spare,
    pub store: Arc<Store>,
}

/// What he has of it, until it is dropped.
pub(super) struct Room {
    pub place: Place,
    /// One for each spare part.
    stock: Vec<Stock>,
    pub vertices: u32,
    /// Corners and faces that the store counts as his.
    held: [u32; 2],
}

/// Faces of one material in the spare range.
struct Stock {
    layer: Layer,
    used: u32,
    most: u32,
    /// Places below `used` whose face has gone.
    idle: Vec<u32>,
}

impl Store {
    pub fn new(corners: u32, faces: u32) -> Arc<Self> {
        Arc::new(Self([corners, faces].map(AtomicU32::new)))
    }

    fn free(&self) -> [u32; 2] {
        self.0.each_ref().map(|left| left.load(Ordering::Relaxed))
    }
}

impl Drop for Room {
    fn drop(&mut self) {
        for (left, held) in self.place.store.0.iter().zip(self.held) {
            left.fetch_add(held, Ordering::Relaxed);
        }
    }
}

impl Origin {
    pub fn bounds(vertices: &[Vertex]) -> [Vec3; 2] {
        let points = || vertices.iter().map(|v| v.position.truncate());
        [
            points().fold(Vec3::INFINITY, Vec3::min),
            points().fold(Vec3::NEG_INFINITY, Vec3::max),
        ]
    }

    /// Whether an opening at `p` may meet this garment.
    pub fn covers(&self, p: Vec3) -> bool {
        let [low, high] = self.bounds;
        const REACH: f32 = 0.06;
        p.cmpge(low - REACH).all() && p.cmple(high + REACH).all()
    }
}

impl Room {
    pub fn new(place: Place) -> Self {
        let stock = LAYERS.map(|(layer, most)| Stock {
            layer,
            used: 0,
            most: most as u32,
            idle: vec![],
        });
        Self {
            place,
            stock: stock.into(),
            vertices: 0,
            held: [0; 2],
        }
    }

    fn slot(&self, layer: Layer) -> Result<usize> {
        self.stock
            .iter()
            .position(|s| s.layer == layer)
            .context("no spare part for this material")
    }

    /// Corners and faces that the store still has for him.
    fn left(&self) -> [u32; 2] {
        let [corners, faces] = self.place.store.free();
        [corners + self.held[0] - self.vertices, faces]
    }

    /// Take from the store what the last wound has used, in whole pages.
    fn settle(&mut self) {
        let faces = self.stock.iter().map(|s| s.used).sum();
        let now = [self.vertices.next_multiple_of(PAGE), faces];
        for ((left, held), now) in (self.place.store.0.iter().zip(&mut self.held)).zip(now) {
            left.fetch_sub(now - *held, Ordering::Relaxed);
            *held = now;
        }
    }

    /// Share of all that he can have which earlier wounds have taken.
    pub fn full(&self) -> f32 {
        let [corners, faces] = self.left();
        let share =
            |used: u32, most: u32, left: u32| used as f32 / most.min(used + left).max(1) as f32;
        let points = share(self.vertices, VERTICES as u32, corners);
        let used = |s: &Stock| share(s.used - s.idle.len() as u32, s.most, faces);
        self.stock.iter().map(used).fold(points, f32::max)
    }

    /// How much coarser than usual a new piece should be. The last limb of a
    /// man who was hit everywhere must still come off.
    pub fn coarse(&self) -> f32 {
        let full = self.full();
        1. + 1.4 * super::look::step(0.40, 0.85, full) + 14. * (full - 0.85).max(0.)
    }

    /// Thousands of points and of faces in use.
    #[cfg(test)]
    pub fn state(&self) -> String {
        let used = |s: &Stock| (s.used as usize - s.idle.len()) / 1000;
        let faces: Vec<_> = self.stock.iter().map(used).collect();
        format!("{:3} {faces:?}", self.vertices / 1000)
    }

    /// Whether some pieces still fit, all of them together.
    pub fn check(&self, pieces: &[(&Sheet, &Patch)]) -> Result<()> {
        let new = |p: &Patch| p.nodes.iter().filter(|n| n.old == NEW).count();
        let points: usize = pieces.iter().map(|p| new(p.1)).sum();
        let [corners, mut left] = self.left().map(|n| n as usize);
        let room = corners.min(VERTICES - self.vertices as usize);
        ensure!(points <= room, "{points} new points and room for {room}");
        for stock in &self.stock {
            let these = pieces.iter().filter(|p| p.0.layer == stock.layer);
            let more: usize = these.map(|(sheet, patch)| sheet.need(patch)).sum();
            let more = more.saturating_sub(stock.idle.len());
            let (name, most) = (stock.layer.name(), (stock.most - stock.used) as usize);
            ensure!(
                more <= most.min(left),
                "{more} new faces of {name} and room for {}",
                most.min(left)
            );
            left -= more;
        }
        Ok(())
    }
}

/// One change under construction.
pub(super) struct Work<'a> {
    pub edit: Edit,
    pub room: &'a mut Room,
    /// What moves his points now, and what moved them before this change.
    pub rig: &'a Rig,
    pub was: &'a Rig,
    /// For loose cloth: the joint whose last pose it keeps, and its new row.
    pub stiff: Option<Stiff>,
    /// Places that this change leaves empty. The next one may fill them.
    pub idle: Vec<(usize, u32)>,
}

impl Work<'_> {
    pub fn done(self) -> Edit {
        for (slot, face) in self.idle {
            self.room.stock[slot].idle.push(face);
        }
        self.room.settle();
        self.edit
    }
}

struct Added {
    shift: Vec3,
    normal: Vec3,
    tie: Attachment,
    piece: u8,
    hold: Hold,
    id: u32,
}

pub(super) struct Sheet {
    pub layer: Layer,
    pub region: Region,
    part: usize,
    first: u32,
    /// First cloth node of this garment among all of his.
    base: u16,
    /// Vertices and faces of the original surface.
    own: [usize; 2],
    pub(super) vertices: Vec<Vertex>,
    added: Vec<Added>,
    pub faces: Vec<[u32; 3]>,
    /// Places of the added faces in the spare part.
    slots: Vec<u32>,
    pub pattern: Option<Pattern>,
    /// Loose piece of each original vertex, once there is one.
    pieces: Vec<u8>,
    /// Original vertices that no longer follow their own joints.
    strayed: Vec<u32>,
    /// Original faces that are hidden now, as they were.
    hidden: Vec<(u32, [u32; 3])>,
}

const GONE: [u32; 3] = [NEW; 3];

pub(super) fn read<T: bytemuck::Pod>(file: &mut File, at: usize, n: usize) -> Result<Vec<T>> {
    let mut data = vec![T::zeroed(); n];
    file.seek(SeekFrom::Start(at as u64))?;
    file.read_exact(bytemuck::cast_slice_mut(&mut data))?;
    Ok(data)
}

impl Sheet {
    pub fn load(from: &Origin) -> Result<Self> {
        let mut file =
            File::open(&from.path).with_context(|| format!("opening {}", from.path.display()))?;
        let mut vertices: Vec<Vertex> = read(&mut file, 0, from.vertices)?;
        let mut faces: Vec<[u32; 3]> =
            read(&mut file, from.stored * size_of::<Vertex>(), from.faces)?;
        ensure!(
            vertices[0].position == from.probe[0]
                && vertices[from.vertices - 1].position == from.probe[1]
                && faces
                    .as_flattened()
                    .iter()
                    .all(|&i| (i as usize) < from.vertices),
            "surface file does not match the loaded body"
        );
        layers::sort_like(&mut faces, &from.deep);
        for v in &mut vertices {
            if v.uv.z == -3. {
                v.uv.z = from.map;
            }
        }
        let pattern = from
            .fabric
            .map(|fabric| {
                let path = from.path.with_extension("cloth");
                Pattern::load(&path, fabric, from.vertices, &mut from.under.clone())
            })
            .transpose()?;
        Ok(Self {
            part: from.part,
            first: from.first,
            base: from.base,
            own: [vertices.len(), faces.len()],
            pieces: vec![0; vertices.len()],
            vertices,
            faces,
            pattern,
            region: from.region,
            ..Self::empty(from.layer)
        })
    }

    /// A surface that did not exist before.
    pub fn empty(layer: Layer) -> Self {
        Self {
            layer,
            region: Region::Body,
            part: usize::MAX,
            first: 0,
            base: 0,
            own: [0; 2],
            vertices: vec![],
            added: vec![],
            faces: vec![],
            slots: vec![],
            pattern: None,
            pieces: vec![],
            strayed: vec![],
            hidden: vec![],
        }
    }

    pub fn rest(&self, i: u32) -> Vec3 {
        self.vertices[i as usize].position.truncate()
    }

    pub fn piece(&self, i: u32) -> u8 {
        match (i as usize).checked_sub(self.own[0]) {
            Some(k) => self.added[k].piece,
            None => self.pieces[i as usize],
        }
    }

    /// Corner positions of every face that is still there.
    pub fn triangles(&self) -> impl Iterator<Item = (u32, [Vec3; 3])> + '_ {
        self.faces
            .iter()
            .enumerate()
            .filter(|(_, f)| **f != GONE)
            .map(|(i, f)| (i as u32, f.map(|k| self.rest(k))))
    }

    /// Faces with a corner within `reach` of a point.
    pub fn around(&self, p: Vec3, reach: f32) -> Vec<(u32, [Vec3; 3])> {
        let mut wanted = vec![false; self.faces.len()];
        spread(&mut wanted, 0, &|i| {
            let ids = self.faces[i];
            ids != GONE && self.rest(ids[0]).distance_squared(p) < reach * reach
        });
        (0..self.faces.len())
            .filter(|&i| wanted[i])
            .map(|i| (i as u32, self.faces[i].map(|k| self.rest(k))))
            .collect()
    }

    pub fn normal(&self, i: u32) -> Vec3 {
        self.vertices[i as usize].normal.truncate()
    }

    #[cfg(test)]
    pub fn point(&self, i: u32) -> Node {
        self.node(i)
    }

    /// Places and scene vertices of the added faces that are still there.
    pub fn laid(&self) -> impl Iterator<Item = (u32, [u32; 3])> + '_ {
        let faces = self.faces[self.own[1]..].iter().zip(&self.slots);
        faces
            .filter(|(f, _)| **f != GONE)
            .map(|(f, slot)| (*slot, f.map(|i| self.scene_id(i))))
    }

    /// Show the added faces, or leave them out while he wears it not.
    pub fn show(&self, on: bool, room: &Room, edit: &mut Edit) -> Result<()> {
        let part = room.place.spare.parts.start + room.slot(self.layer)?;
        let blank = [room.place.spare.vertices.start; 3];
        let faces = self
            .laid()
            .map(|(at, ids)| (part, at, if on { ids } else { blank }));
        edit.replaced.extend(faces);
        Ok(())
    }

    pub fn originals(&self) -> u32 {
        self.own[0] as u32
    }

    fn node(&self, i: u32) -> Node {
        let v = &self.vertices[i as usize];
        let added = (i as usize)
            .checked_sub(self.own[0])
            .map(|k| &self.added[k]);
        Node {
            rest: v.position.truncate(),
            shift: added.map_or(Vec3::ZERO, |a| a.shift),
            normal: added.map_or(v.normal.truncate(), |a| a.normal),
            colour: v.color,
            uv: v.uv,
            rough: v.position.w,
            spec: v.normal.w,
            tie: self.tie(i),
            piece: self.piece(i),
            hold: added.map_or(Hold::Soft, |a| a.hold),
            old: i,
        }
    }

    fn tie(&self, i: u32) -> Attachment {
        match ((i as usize).checked_sub(self.own[0]), &self.pattern) {
            (Some(k), _) => self.added[k].tie,
            (None, Some(p)) => p.attachments[i as usize],
            _ => bytemuck::Zeroable::zeroed(),
        }
    }

    /// Take out the faces whose bounds pass a test.
    pub fn lift(&self, near: impl Fn(u32, [Vec3; 3]) -> bool + Sync) -> Patch {
        let mut patch = Patch::default();
        let mut ids = Map::default();
        let mut wanted = vec![false; self.faces.len()];
        spread(&mut wanted, 0, &|i| {
            let ids = self.faces[i];
            ids != GONE && near(i as u32, ids.map(|k| self.rest(k)))
        });
        for i in (0..self.faces.len() as u32).filter(|&i| wanted[i as usize]) {
            let face = self.faces[i as usize].map(|k| {
                *ids.entry(k).or_insert_with(|| {
                    patch.nodes.push(self.node(k));
                    patch.nodes.len() as u32 - 1
                })
            });
            patch.lifted.push(i);
            patch.faces.push(Face { ids: face, old: i });
        }
        patch
    }

    fn scene_id(&self, i: u32) -> u32 {
        match (i as usize).checked_sub(self.own[0]) {
            Some(k) => self.added[k].id,
            None => self.first + i,
        }
    }

    /// How a point is attached: to joints, or to its own cell of sewn cloth.
    fn binding(&self, node: &Node, rig: &Rig) -> Binding {
        let anchor = self.pattern.as_ref().and_then(|p| p.seat(node.tie));
        if let Some(anchor) = anchor {
            Binding::cell(node.place() - anchor, node.normal, node.rest)
        } else {
            let w = rig.bind(node.rest, self.region, node.piece, node.hold);
            Binding::skin(node.place(), node.normal, w)
        }
    }

    fn shared(&self, tie: Attachment) -> Attachment {
        Attachment {
            corner: tie.corner.map(|k| k + self.base),
            uv: tie.uv,
        }
    }

    /// Cut and sewn cloth follows its own cells and needs `Stiff` when it
    /// comes away. Close cloth follows the joints like skin.
    pub fn sewn(&self) -> bool {
        self.pattern
            .as_ref()
            .is_some_and(|p| p.seat(p.attachments[0]).is_some())
    }

    /// Spare faces of a piece that lose their place when it is laid back.
    fn freed(&self, patch: &Patch) -> Vec<u32> {
        let spare = |i: &&u32| **i as usize >= self.own[1];
        let kept = patch.faces.iter().filter(|f| patch.kept(f));
        let kept: std::collections::HashSet<u32> = kept.map(|f| f.old).collect();
        let lifted = patch.lifted.iter().filter(spare);
        lifted.filter(|i| !kept.contains(i)).copied().collect()
    }

    /// How many more places a piece takes than it frees.
    fn need(&self, patch: &Patch) -> usize {
        let fresh = patch.faces.iter().filter(|f| !patch.kept(f)).count();
        fresh.saturating_sub(self.freed(patch).len())
    }

    /// Lay a piece back in place of the faces it was cut from.
    pub fn lay(&mut self, patch: &Patch, work: &mut Work<'_>) -> Result<()> {
        let slot = work.room.slot(self.layer)?;
        let fresh: Vec<_> = patch.faces.iter().filter(|f| !patch.kept(f)).collect();
        let mut used = vec![false; patch.nodes.len()];
        for &i in fresh.iter().flat_map(|f| &f.ids) {
            used[i as usize] = true;
        }
        let mut map: Vec<u32> = patch.nodes.iter().map(|n| n.old).collect();
        // What stays on the man comes first, then what has come away.
        for loose in [false, true] {
            let these = (0..patch.nodes.len()).filter(|&i| {
                let n = &patch.nodes[i];
                used[i] && n.old == NEW && (n.piece != 0) == loose
            });
            let mut count = 0;
            for i in these {
                let node = &patch.nodes[i];
                map[i] = self.vertices.len() as u32;
                let id = work.room.place.spare.vertices.start + work.room.vertices;
                work.room.vertices += 1;
                count += 1;
                let vertex = |p: Vec3| Vertex {
                    position: p.extend(node.rough),
                    normal: node.normal.extend(node.spec),
                    color: node.colour,
                    uv: node.uv,
                };
                self.vertices.push(vertex(node.rest));
                self.added.push(Added {
                    shift: node.shift,
                    normal: node.normal,
                    tie: node.tie,
                    piece: node.piece,
                    hold: node.hold,
                    id,
                });
                work.edit.vertices.push(vertex(node.place()));
                work.edit.bindings.push(self.binding(node, work.rig));
                work.edit.ties.push(self.shared(node.tie));
            }
            if count == 0 {
                continue;
            }
            let follow = match (&self.pattern, loose) {
                (Some(_), false) => Follow::Cloth,
                (Some(_), true) if self.sewn() => {
                    Follow::Stiff(work.stiff.context("loose cloth without a limb")?)
                }
                _ => Follow::Joints,
            };
            work.edit.runs.push((count, follow));
        }
        let keep = patch.faces.iter().filter(|f| patch.kept(f));
        let keep: std::collections::HashSet<u32> = keep.map(|f| f.old).collect();
        let own = self.own[1] as u32;
        for &i in patch.lifted.iter().filter(|i| !keep.contains(i)) {
            if i < own {
                self.hide(i, slot, work);
            }
        }
        // New faces take the places of the ones they replace, then those that
        // earlier wounds left empty. The next piece of this kind finds the
        // others, as `Room::check` has counted them.
        let mut places = vec![];
        for i in self.freed(patch) {
            places.push(self.slots[(i - own) as usize]);
            self.faces[i as usize] = GONE;
        }
        places.sort_unstable();
        let left = places.split_off(fresh.len().min(places.len()));
        let stock = &mut work.room.stock[slot];
        let empty = (fresh.len() - places.len()).min(stock.idle.len());
        places.extend(stock.idle.drain(stock.idle.len() - empty..));
        places.sort_unstable();
        let (used, most) = (stock.used, stock.most);
        let more = (fresh.len() - places.len()) as u32;
        places.extend(used..used + more);
        stock.used += more;
        ensure!(
            work.room.vertices <= VERTICES as u32 && stock.used <= most,
            "no room left for another opening"
        );
        let part = work.room.place.spare.parts.start + slot;
        let blank = [work.room.place.spare.vertices.start; 3];
        for place in left {
            work.edit.replaced.push((part, place, blank));
            work.idle.push((slot, place));
        }
        let first = work.edit.faces.len();
        for (face, place) in fresh.iter().zip(places) {
            let ids = face.ids.map(|i| map[i as usize]);
            self.faces.push(ids);
            self.slots.push(place);
            let ids = ids.map(|i| self.scene_id(i));
            match work.edit.faces[first..].last_mut() {
                Some(run) if run.1 + run.2.len() as u32 == place => run.2.push(ids),
                _ => work.edit.faces.push((part, place, vec![ids])),
            }
        }
        Ok(())
    }

    fn hide(&mut self, i: u32, slot: usize, work: &mut Work<'_>) {
        let (part, face) = match (i as usize).checked_sub(self.own[1]) {
            Some(k) => {
                work.idle.push((slot, self.slots[k]));
                (work.room.place.spare.parts.start + slot, self.slots[k])
            }
            None => {
                self.hidden.push((i, self.faces[i as usize]));
                (self.part, i)
            }
        };
        let blank = [work.room.place.spare.vertices.start; 3];
        work.edit.replaced.push((part, face, blank));
        self.faces[i as usize] = GONE;
    }

    /// Faces that hang between a loose piece and something else.
    pub fn torn(&self, piece: u8) -> Vec<u32> {
        let mut torn = vec![false; self.faces.len()];
        spread(&mut torn, 0, &|i| {
            let ids = self.faces[i];
            let own = |k: u32| self.piece(k) == piece;
            ids != GONE && ids.iter().any(|&k| own(k)) && !ids.iter().all(|&k| own(k))
        });
        (0..torn.len() as u32)
            .filter(|&i| torn[i as usize])
            .collect()
    }

    /// Give every point that is `lost` to a loose piece, and let the others
    /// forget the joints that went with it. Nothing changes away from `near`.
    pub fn detach(
        &mut self,
        piece: u8,
        near: impl Fn(Vec3) -> bool + Sync,
        lost: impl Fn(&Self, u32) -> bool + Sync,
        work: &mut Work<'_>,
    ) -> Result<()> {
        let sewn = self.sewn();
        let new = work.room.place.spare.vertices.start + work.edit.first;
        // Whether each point goes, and whether anything else moves it now.
        let mut fate = vec![(false, false); self.vertices.len()];
        spread(&mut fate, 0, &|i| {
            let added = i.checked_sub(self.own[0]).map(|k| &self.added[k]);
            let (p, i) = (self.rest(i as u32), i as u32);
            if added.is_some_and(|a| a.id >= new) || self.piece(i) != 0 || !near(p) {
                return (false, false);
            }
            let away = lost(self, i);
            let hold = added.map_or(Hold::Soft, |a| a.hold);
            let to = if away { piece } else { 0 };
            let moves = || work.rig.moves(work.was, p, self.region, [0, to], hold);
            (away, if sewn { away } else { moves() })
        });
        let these = |wanted: &dyn Fn(&(bool, bool)) -> bool| -> Vec<u32> {
            let all = (0..fate.len() as u32).zip(&fate);
            all.filter(|f| wanted(f.1)).map(|f| f.0).collect()
        };
        let gone = these(&|f| f.0);
        let moved = these(&|f| f.1);
        for &i in &gone {
            match (i as usize).checked_sub(self.own[0]) {
                Some(k) => self.added[k].piece = piece,
                None => self.pieces[i as usize] = piece,
            }
        }
        // Where the cut runs out, the seam of a sleeve gives way.
        let slot = work.room.slot(self.layer)?;
        for i in self.torn(piece) {
            self.hide(i, slot, work);
        }
        if sewn {
            self.stray(&gone);
            let points = gone.iter().map(|&i| {
                let node = self.node(i);
                let sewn = (self.binding(&node, work.rig), self.shared(node.tie));
                (self.scene_id(i), sewn)
            });
            if let (false, Some(stiff)) = (gone.is_empty(), work.stiff) {
                let mut runs = Runs::default();
                runs.extend(points);
                work.edit.stiff.push((stiff, runs));
            }
            return Ok(());
        }
        self.follow_joints(&moved, work);
        if self.pattern.is_some() {
            self.stray(&gone);
            let freed = gone.iter().map(|&i| (self.scene_id(i), None));
            work.edit.retied.extend(freed);
        }
        Ok(())
    }

    /// Note which of his own points something else moves from now on.
    fn stray(&mut self, points: &[u32]) {
        let own = self.originals();
        self.strayed
            .extend(points.iter().copied().filter(|&i| i < own));
    }

    fn follow_joints(&mut self, moved: &[u32], work: &mut Work<'_>) {
        self.stray(moved);
        let mut bindings = vec![Binding::default(); moved.len()];
        spread(&mut bindings, 0, &|k| {
            self.binding(&self.node(moved[k]), work.rig)
        });
        let ids = moved.iter().map(|&i| self.scene_id(i));
        work.edit.rebound.extend(ids.zip(bindings));
    }

    /// Follow the joints anew near a broken bone.
    pub fn rebind(&mut self, near: impl Fn(Vec3) -> bool + Sync, work: &mut Work<'_>) {
        if self.sewn() {
            return;
        }
        let mut wanted = vec![false; self.vertices.len()];
        spread(&mut wanted, 0, &|i| {
            let added = i.checked_sub(self.own[0]).map(|k| &self.added[k]);
            let hold = added.map_or(Hold::Soft, |a| a.hold);
            let (p, i) = (self.rest(i as u32), i as u32);
            let moves = || work.rig.moves(work.was, p, self.region, [0; 2], hold);
            self.piece(i) == 0 && near(p) && moves()
        });
        let moved: Vec<u32> = (0..wanted.len() as u32)
            .filter(|&i| wanted[i as usize])
            .collect();
        self.follow_joints(&moved, work);
    }

    /// Bring everything back as it was, for a new encounter.
    pub fn restore(&self, walk: &Arc<Walk>, edit: &mut Edit) {
        for &(i, ids) in &self.hidden {
            edit.replaced
                .push((self.part, i, ids.map(|k| k + self.first)));
        }
        let rig = Rig::new(walk.clone());
        let mut strayed = self.strayed.clone();
        strayed.sort_unstable();
        strayed.dedup();
        let back = strayed.iter().map(|&i| {
            let mut node = self.node(i);
            node.piece = 0;
            (self.first + i, self.binding(&node, &rig))
        });
        edit.rebound.extend(back);
        if self.pattern.is_some() {
            let tie = |&i: &u32| (self.first + i, Some(self.shared(self.tie(i))));
            edit.retied.extend(strayed.iter().map(tie));
        }
    }

    /// How much of a point belongs to a sleeve, for cut and sewn garments.
    pub fn sleeve(&self, i: u32) -> Option<f32> {
        self.pattern.as_ref()?.sleeve(self.tie(i))
    }

    /// Points that the renderer moves in another way than `rig` does.
    #[cfg(test)]
    pub fn astray(&self, rig: &Rig, held: &Held) -> Vec<Astray> {
        let plain = Rig::new(rig.walk.clone());
        let mut wrong = vec![None; self.vertices.len()];
        spread(&mut wrong, 0, &|i| {
            let mut node = self.node(i as u32);
            let stiff = node.piece != 0 && self.sewn();
            let now = (!stiff).then(|| self.binding(&node, rig));
            let held = held.get(&self.scene_id(i as u32)).copied();
            node.piece = 0;
            let held = held.unwrap_or_else(|| Some(self.binding(&node, &plain)));
            (!alike(held, now)).then_some((node.rest, held, now))
        });
        wrong.into_iter().flatten().collect()
    }
}

/// What moves each point that a wound has changed. None for cloth that lies
/// still around a loose limb.
#[cfg(test)]
pub(super) type Held = std::collections::HashMap<u32, Option<Binding>>;

/// Where a point is, what moves it, and what should.
#[cfg(test)]
pub(super) type Astray = (Vec3, Option<Binding>, Option<Binding>);

#[cfg(test)]
pub(super) fn told(b: &Option<Binding>) -> String {
    b.map_or("still".into(), |b| b.told(shares))
}

#[cfg(test)]
fn alike(a: Option<Binding>, b: Option<Binding>) -> bool {
    match (a, b) {
        (Some(a), Some(b)) => a.alike(&b, shares),
        (a, b) => a.is_none() && b.is_none(),
    }
}

/// The hair of the skin. Its vertices stay in the body's file until some of
/// them have to move.
pub(super) struct Fur {
    file: File,
    region: Region,
    /// Where each hair starts in the scene.
    place: Vec<u32>,
    /// Hairs that a wound has moved or shortened.
    moved: std::collections::HashMap<u32, Fate>,
}

/// What has become of one hair.
#[derive(Clone, Copy, PartialEq)]
struct Fate {
    shift: Vec3,
    piece: u8,
    /// Where the blade went through it, in rings from the root.
    left: f32,
}

const WHOLE: Fate = Fate {
    shift: Vec3::ZERO,
    piece: 0,
    left: f32::INFINITY,
};

/// A hair is a tube of rings with this many points.
const RING: usize = 3;

impl Fate {
    /// Point `k` of a hair, on the end that is left once it is past that.
    fn point(&self, hair: &[Vertex], k: usize) -> Vec3 {
        let at = |ring: usize| hair[ring * RING + k % RING].position.truncate();
        let ring = k / RING;
        if ring as f32 <= self.left {
            return at(ring);
        }
        let from = self.left as usize;
        at(from).lerp(at(from + 1), self.left.fract())
    }
}

/// Ring where a hair first goes through a blade. `height` tells how far over
/// its plane a point is, near the opening.
fn crossing(hair: &[Vertex], height: impl Fn(Vec3) -> Option<f32>) -> f32 {
    let middle = |ring: &[Vertex]| ring.iter().map(|v| v.position.truncate()).sum::<Vec3>();
    let mut rings = hair.chunks_exact(RING).map(|r| middle(r) / RING as f32);
    let mut last = rings.next().and_then(&height);
    for (i, p) in rings.enumerate() {
        let next = height(p);
        if let (Some(a), Some(b)) = (last, next)
            && (a < 0.) != (b < 0.)
        {
            return i as f32 + a / (a - b);
        }
        last = next;
    }
    f32::INFINITY
}

/// Where the scene keeps each hair. It may have left out what always lies
/// under clothes.
fn places(strands: &[Stretch], hairs: &[Hair]) -> Vec<u32> {
    let place = |hair: &Hair| {
        if strands.is_empty() {
            return hair.first;
        }
        let next = strands.partition_point(|s| s.from <= hair.first);
        let kept = next.checked_sub(1).map(|i| strands[i]);
        let kept = kept.filter(|s| hair.first < s.from + s.count);
        kept.map_or(NEW, |s| s.to + hair.first - s.from)
    };
    hairs.iter().map(place).collect()
}

impl Fur {
    pub fn new(source: &Source, hairs: &[Hair]) -> Result<Self> {
        ensure!(hairs.is_sorted_by_key(|h| h.first), "hairs out of order");
        let place = places(&source.strands, hairs);
        let shown = hairs.iter().zip(&place).filter(|h| *h.1 != NEW);
        let shown: usize = shown.map(|h| usize::from(h.0.count)).sum();
        ensure!(
            source.hair.is_none_or(|n| n == shown),
            "the hairs in the tissue field belong to a different fitting. Bake it again"
        );
        Ok(Self {
            file: File::open(&source.skin.path)?,
            region: source.skin.region,
            place,
            moved: Default::default(),
        })
    }

    /// Move whole hairs. `to` tells for a root, and for where it is by now,
    /// how much further it goes and which piece it belongs to. `blade` is the
    /// height of a point over a plane that cuts whatever crosses it there.
    pub fn follow(
        &mut self,
        hairs: &[Hair],
        to: impl Fn(Vec3, u8) -> Option<(Vec3, u8)> + Sync,
        blade: impl Fn(Vec3) -> Option<f32> + Sync,
        work: &mut Work<'_>,
    ) -> Result<()> {
        let mut fates = vec![None; hairs.len()];
        spread(&mut fates, 0, &|i| {
            if self.place[i] == NEW {
                return None;
            }
            let fate = self.moved.get(&(i as u32)).copied().unwrap_or(WHOLE);
            to(hairs[i].root(), fate.piece).map(|(more, piece)| Fate {
                shift: fate.shift + more,
                piece,
                ..fate
            })
        });
        let wanted = fates.into_iter().enumerate();
        let wanted = wanted.filter_map(|(i, fate)| fate.map(|fate| (i, fate)));
        let rigs = [work.was, work.rig];
        self.bind(hairs, wanted.collect(), blade, rigs, &mut work.edit)
    }

    /// Give hairs a new fate. They come in the order of the file.
    fn bind(
        &mut self,
        hairs: &[Hair],
        mut wanted: Vec<(usize, Fate)>,
        blade: impl Fn(Vec3) -> Option<f32> + Sync,
        [was, rig]: [&Rig; 2],
        edit: &mut Edit,
    ) -> Result<()> {
        let first = |w: &(usize, Fate)| hairs[w.0].first;
        let mut at = 0;
        while at < wanted.len() {
            // Read across small gaps instead of asking for every hair.
            let start = first(&wanted[at]);
            let mut to = at;
            let mut end = start;
            while to < wanted.len()
                && first(&wanted[to]) <= end + 600
                && first(&wanted[to]) - start < 1 << 16
            {
                end = end.max(first(&wanted[to]) + u32::from(hairs[wanted[to].0].count));
                to += 1;
            }
            let vertices: Vec<Vertex> = read(
                &mut self.file,
                start as usize * size_of::<Vertex>(),
                (end - start) as usize,
            )?;
            let own = |i: usize| {
                let hair = &hairs[i];
                let from = (hair.first - start) as usize;
                &vertices[from..from + usize::from(hair.count)]
            };
            let mut points = vec![];
            for (i, fate) in &mut wanted[at..to] {
                fate.left = fate.left.min(crossing(own(*i), &blade));
                let old = self.moved.get(&(*i as u32)).copied().unwrap_or(WHOLE);
                if *fate != old {
                    self.moved.insert(*i as u32, *fate);
                }
                points.extend((0..own(*i).len()).map(|k| (*i, k, [old, *fate])));
            }
            let mut bindings = vec![(false, Binding::default()); points.len()];
            spread(&mut bindings, 0, &|n| {
                let (i, k, [old, fate]) = points[n];
                let hair = own(i);
                let p = fate.point(hair, k);
                let w = rig.bind(p, self.region, fate.piece, Hold::Soft);
                let before = || was.bind(p, self.region, old.piece, Hold::Soft);
                let stays = Fate { piece: 0, ..old } == Fate { piece: 0, ..fate }
                    && shares(before()) == shares(w);
                let normal = hair[k].normal.truncate();
                (!stays, Binding::skin(p + fate.shift, normal, w))
            });
            let id = |n: usize| self.place[points[n].0] + points[n].1 as u32;
            let mut last = None;
            // A ring stays together. The card may know it as a single point.
            let rings = bindings.chunks_exact(RING).enumerate();
            for (ring, _) in rings.filter(|r| r.1.iter().any(|b| b.0)) {
                let [first, n] = [0, RING - 1].map(|k| RING * ring + k);
                self.moved.insert(points[n].0 as u32, points[n].2[1]);
                // One longer stretch reaches the card sooner than two.
                let near =
                    |&m: &usize| n - m < 64 && id(n).checked_sub(id(m)) == Some((n - m) as u32);
                let from = last.filter(near).map_or(first, |m| m + 1);
                let these = (from..=n).map(|k| (id(k), bindings[k].1));
                edit.hair.extend(these);
                last = Some(n);
            }
            at = to;
        }
        Ok(())
    }

    pub fn restore(&mut self, hairs: &[Hair], was: &Rig, edit: &mut Edit) -> Result<()> {
        let mut all: Vec<_> = self.moved.keys().map(|&i| (i as usize, WHOLE)).collect();
        all.sort_unstable_by_key(|w| w.0);
        let rig = Rig::new(was.walk.clone());
        self.bind(hairs, all, |_| None, [was, &rig], edit)
    }

    /// Hairs that the renderer moves in another way than `rig` does.
    #[cfg(test)]
    pub fn astray(&mut self, hairs: &[Hair], rig: &Rig, held: &Held) -> Result<Vec<Astray>> {
        let plain = Rig::new(rig.walk.clone());
        let (start, last) = (hairs[0].first, hairs[hairs.len() - 1]);
        let count = last.first + u32::from(last.count) - start;
        let from = start as usize * size_of::<Vertex>();
        let vertices: Vec<Vertex> = read(&mut self.file, from, count as usize)?;
        let mut wrong = vec![None; hairs.len()];
        spread(&mut wrong, 0, &|i| {
            if self.place[i] == NEW {
                return None;
            }
            let hair = &vertices[(hairs[i].first - start) as usize..][..hairs[i].count.into()];
            let fate = self.moved.get(&(i as u32)).copied().unwrap_or(WHOLE);
            let bind = |rig: &Rig, fate: Fate, k: usize| {
                let p = fate.point(hair, k);
                let w = rig.bind(p, self.region, fate.piece, Hold::Soft);
                Some(Binding::skin(p + fate.shift, hair[k].normal.truncate(), w))
            };
            (0..hair.len()).find_map(|k| {
                let held = held.get(&(self.place[i] + k as u32));
                let held = held.copied().unwrap_or_else(|| bind(&plain, WHOLE, k));
                let now = bind(rig, fate, k);
                (!alike(held, now)).then_some((hairs[i].root(), held, now))
            })
        });
        Ok(wrong.into_iter().flatten().collect())
    }
}

/// Shared by both threads: what a man was fitted with.
pub(super) struct Source {
    pub walk: Arc<Walk>,
    pub field: PathBuf,
    pub skin: Origin,
    pub cloth: Vec<Origin>,
    /// Where the scene keeps the hairs of the file.
    pub strands: Vec<Stretch>,
    /// How many points of hair the scene has kept.
    pub hair: Option<usize>,
    /// Parts that ride on the skull: hair, brows and the backs of the eyes.
    pub head: Vec<usize>,
}

/// The joint that moves a point the most.
pub(super) fn carrier(p: Vec3, walk: &Walk) -> usize {
    weights(p, walk, Region::Body, None).dominant()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_hair_that_crosses_the_blade_ends_there() {
        // Five rings, 2 mm apart, leaning over a plane at 3 mm.
        let hair: Vec<Vertex> = (0..5 * RING)
            .map(|i| {
                let (ring, side) = ((i / RING) as f32, (i % RING) as f32);
                Vertex {
                    position: Vec3::new(0.002 * ring, 0.0001 * side, 0.001 * ring).extend(0.),
                    ..bytemuck::Zeroable::zeroed()
                }
            })
            .collect();
        let tip = |fate: Fate| {
            let points = (0..hair.len()).map(|k| fate.point(&hair, k).x);
            points.fold(0., f32::max)
        };
        let left = crossing(&hair, |p| Some(p.x - 0.003));
        assert!((left - 1.5).abs() < 1e-3, "{left}");
        assert!((tip(Fate { left, ..WHOLE }) - 0.003).abs() < 1e-6);
        assert!((tip(WHOLE) - 0.008).abs() < 1e-6);
        // The blade came no higher than its first ring.
        let low = |p: Vec3| (p.z < 0.0005).then_some(p.x - 0.003);
        assert_eq!(crossing(&hair, low), f32::INFINITY);
    }

    #[test]
    fn hairs_are_found_where_the_loader_has_put_them() {
        let hair = |first| {
            let mut hair: Hair = bytemuck::Zeroable::zeroed();
            (hair.first, hair.count) = (first, 6);
            hair
        };
        let hairs: Vec<Hair> = (0..8).map(|i| hair(10 + 6 * i)).collect();
        assert_eq!(
            places(&[], &hairs),
            [10, 16, 22, 28, 34, 40, 46, 52],
            "nothing covers him"
        );
        let stretch = |[from, to, count]: [u32; 3]| Stretch { from, to, count };
        // The second and third lie behind all others, the seventh is gone.
        let kept = [[0, 0, 16], [16, 40, 12], [28, 16, 18], [52, 34, 6]].map(stretch);
        assert_eq!(places(&kept, &hairs), [10, 40, 46, 16, 22, 28, NEW, 34]);
    }
}
