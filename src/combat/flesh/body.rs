//! One man on the thread that shapes the wounds: his surfaces, what has been cut
//! into them, and what has come off.

use super::*;

/// One man as his wounds have left him.
pub(super) struct Body {
    man: usize,
    dress: u32,
    source: Arc<Source>,
    pub(super) field: Field,
    pub(super) fur: Fur,
    pub(super) skin: Sheet,
    /// Garments from the skin outwards, once a wound has touched them.
    pub(super) cloth: Vec<Option<Sheet>>,
    pub(super) flesh: Sheet,
    cuts: Vec<Cut>,
    severed: Vec<Sever>,
    pub(super) rig: Rig,
    pub(super) room: Room,
    /// While a wound is being laid in. If it stays, that wound went wrong, and
    /// what is drawn no longer matches what is known here.
    pub(super) midway: bool,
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

impl Body {
    pub(super) fn load(source: Arc<Source>, man: usize, room: Room, dress: u32) -> Result<Self> {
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
            room: self.room.place.which,
            first: self.room.vertices,
            ..Default::default()
        }
    }

    /// Take along what earlier wounds have made of a garment when it comes
    /// off, and bring it back.
    pub(super) fn change(&mut self, dress: u32) -> Result<Done> {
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
    pub(super) fn garment(&self, i: usize) -> Option<&Sheet> {
        let on = self.source.cloth[i].wear.shows(self.dress);
        self.cloth[i].as_ref().filter(|_| on)
    }

    /// Read the garments that he has on and that pass a test.
    pub(super) fn fetch(&mut self, wanted: impl Fn(&Origin) -> bool + Sync) -> Result<()> {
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

    pub(super) fn close(mut self) -> Result<Edit> {
        let mut edit = Edit {
            actor: self.man,
            room: self.room.place.which,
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
            let tissue = self.room.place.spare.parts.start;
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

    pub(super) fn open(&mut self, wound: &Wound) -> Result<Done> {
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

    pub(super) fn sever(
        &mut self,
        joint: usize,
        point: Vec3,
        normal: Vec3,
        push: Vec3,
    ) -> Result<Done> {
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

    pub(super) fn fracture(
        &mut self,
        joint: usize,
        point: Vec3,
        turn: Quat,
        through: bool,
    ) -> Result<Done> {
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
