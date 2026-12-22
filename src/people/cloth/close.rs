//! A garment that fits closely. It follows the skin of the wearer and moves
//! against him by a few millimetres, as its fitted room allows.
use super::{
    Air, Bend, Correction, Frame, Node, Pattern, Quat, Region, Rigid, STEP, Vec3, Vec4, Walk,
    bend::palette,
    constraints::Weave,
    lanes::{Field, Lane, Points, Turns, WIDE, gather, scatter},
    skin::{Bones, Bound},
    support, weights,
};
use glam::Vec4Swizzles;

/// The skin below a garment. At a sharply bent hip or knee the joints alone
/// would carry the two through each other.
pub(super) struct Under {
    pub skin: Bound,
    /// Its place in the fitted pose, and now the place and the way out.
    pub rest: Field,
    now: Field,
    out: Field,
    /// The room that every pose leaves, and how far it moves the garment.
    least: Vec<f32>,
    push: Field,
    /// The cells go round it one way or the other.
    side: Lane,
}

impl Under {
    /// How far below the middle of the cloth to look.
    const DEPTH: f32 = 0.006;

    fn new(p: &Pattern, walk: &Walk, region: Region) -> Self {
        let size = p.nodes.len().next_multiple_of(WIDE);
        let field = || Field::new(size);
        let mut under = Self {
            skin: Bound::new(size),
            rest: field(),
            now: field(),
            out: field(),
            least: vec![0.; size],
            push: field(),
            side: Lane::all(1.),
        };
        let mut points = vec![Vec4::ZERO; size];
        for (i, node) in p.nodes.iter().enumerate() {
            let place = node.point - node.outward * Self::DEPTH;
            under.skin.set(i, weights(place, walk, region, None));
            under.rest.set(i, place);
            points[i] = place.extend(0.);
        }
        normals(&points, &p.cells, &mut points.clone(), &mut under.out);
        let room = |(i, node): (usize, &Node)| node.outward.dot(under.out.get(i));
        let room: Vec<f32> = p.nodes.iter().enumerate().map(room).collect();
        let side = room.iter().sum::<f32>().signum();
        under.side = Lane::all(side);
        for (least, room) in under.least.iter_mut().zip(room) {
            // A turned hem lies on itself and has no way out of its own.
            let flat = side * room > 0.8;
            *least = if flat { 0.5 * Self::DEPTH } else { -1. };
        }
        under
    }

    #[inline(always)]
    fn pose(
        &mut self,
        bones: &Bones,
        root: Points,
        cells: &[[u16; 4]],
        points: &mut [Vec4],
        face: &mut [Vec4],
    ) {
        for i in (0..points.len()).step_by(WIDE) {
            let (turn, offset) = self.skin.blend(bones, i);
            let place = turn.rotate(self.rest.load(i)) + offset + root;
            self.now.store(i, place);
            scatter(points, i, place);
        }
        normals(points, cells, face, &mut self.out);
    }

    /// Where the garment has to be instead of this place.
    #[inline(always)]
    fn clear(&mut self, i: usize, cloth: Points) -> Points {
        let out = self.out.load(i) * self.side;
        let room = (cloth - self.now.load(i)).dot(out);
        let push = out * (Lane::load(&self.least, i) - room).max(Lane::all(0.));
        self.push.store(i, push);
        cloth + push
    }
}

pub(super) struct Close {
    pub nodes: Vec<Node>,
    /// Nothing on this garment can move against the body.
    pub still: bool,
    cells: Vec<[u16; 4]>,
    pub skin: Bound,
    /// None where a sewn garment hangs free.
    pub under: Option<Under>,
    /// Broken bones underneath, and the joints from before the first one.
    pub bends: Vec<Bend>,
    pub sound: Option<(Bound, Option<Bound>)>,
    weave: Weave,
    tailoring: Option<support::Tailoring>,
    /// The fitted garment, and how each node can move.
    rest: Field,
    outward: Field,
    bind_normal: Field,
    travel: Vec<f32>,
    clear: Vec<f32>,
    spring: Vec<f32>,
    loose: Vec<f32>,
    goal: Field,
    pub positions: Field,
    pub velocity: Field,
    /// Away from the body, now.
    normal: Field,
    posed_normal: Field,
    turn: Field,
    turn_w: Vec<f32>,
    /// Place against the goal, and the goal, side by side for the threads.
    offsets: Vec<Vec4>,
    around: Vec<Vec4>,
    face: Vec<Vec4>,
}

/// Sum of the cells around each node, eight nodes at a time in the result.
fn normals(points: &[Vec4], cells: &[[u16; 4]], face: &mut [Vec4], to: &mut Field) {
    face.fill(Vec4::ZERO);
    for cell in cells {
        let [a, b, c, d] = cell.map(|k| points[k as usize]);
        let (u, v) = (c - a, d - b);
        let n = (u.yzxw() * v.zxyw() - u.zxyw() * v.yzxw()).with_w(0.);
        for &k in cell {
            face[k as usize] += n;
        }
    }
    let tiny = Lane::all(1e-20);
    for i in (0..face.len()).step_by(WIDE) {
        let n = gather(face, i);
        let size = n.dot(n);
        let scale = size.below(tiny, Lane::all(0.), Lane::all(1.) / size.max(tiny).sqrt());
        to.store(i, n * scale);
    }
}

/// Shortest turn from one normal to another. A sewn panel can fold across its
/// support normal, so down to a 75° fold it is the exact turn and tapers
/// continuously from there. A collapsed or fully reversed cell has no reliable
/// axis.
#[inline(always)]
pub(super) fn panel_turn(from: Points, to: Points, sewn: bool) -> Turns {
    const LIMIT: f32 = 0.25;
    let (zero, one) = (Lane::all(0.), Lane::all(1.));
    let cosine = from.dot(to);
    let axis = from.cross(to);
    let turn = if sewn {
        let taper = Lane::all(1. + 2. * LIMIT) - cosine;
        Turns {
            v: axis,
            w: cosine.below(Lane::all(LIMIT), taper, one + cosine),
        }
    } else {
        let sure = Lane::all(0.08).below(cosine, one, zero);
        Turns {
            v: axis * sure,
            w: one + cosine * sure,
        }
    };
    turn.unit()
}

impl Close {
    pub fn new(p: &Pattern, walk: &Walk, region: Region) -> Self {
        let nodes = support::fitted_nodes(p, walk);
        let size = nodes.len().next_multiple_of(WIDE);
        let field = || Field::new(size);
        let blank = || vec![0f32; size];
        let mut skin = Bound::new(size);
        let (mut rest, mut outward) = (field(), field());
        let mut points = vec![Vec4::ZERO; size];
        for (i, node) in p.nodes.iter().enumerate() {
            let sleeve = p.sleeves.get(i).map(|&s| f32::from(s) / 255.);
            skin.set(i, weights(node.point, walk, region, sleeve));
            rest.set(i, node.point);
            outward.set(i, node.outward);
            points[i] = node.point.extend(0.);
        }
        let mut face = points.clone();
        let mut bind_normal = field();
        normals(&points, &p.cells, &mut face, &mut bind_normal);
        let mut turn_w = blank();
        turn_w.fill(1.);
        let tailoring = support::Tailoring::new(p, walk);
        let moves = nodes.iter().any(|n| n.travel > 0.);
        let under = moves && tailoring.is_none();
        let mut garment = Self {
            still: false,
            tailoring,
            under: under.then(|| Under::new(p, walk, region)),
            cells: p.cells.clone(),
            skin,
            bends: vec![],
            sound: None,
            weave: Weave::new(&p.nodes, &p.cells, p.fabric, !p.sleeves.is_empty()),
            positions: rest.clone(),
            rest,
            outward,
            bind_normal,
            travel: blank(),
            clear: blank(),
            spring: blank(),
            loose: blank(),
            goal: field(),
            velocity: field(),
            normal: field(),
            posed_normal: field(),
            turn: field(),
            turn_w,
            offsets: vec![Vec4::ZERO; size],
            around: vec![Vec4::ZERO; size],
            face,
            nodes,
        };
        garment.ease();
        garment
    }

    /// Take over how far each node can move.
    fn ease(&mut self) {
        self.still = self.nodes.iter().all(|n| n.travel == 0.);
        for (i, node) in self.nodes.iter().enumerate() {
            self.travel[i] = node.travel;
            self.clear[i] = node.clearance;
            self.spring[i] = 0.032 + 0.085 * (1. - (node.travel / 0.024).min(1.));
            self.loose[i] = f32::from(node.travel != 0.);
        }
    }

    /// Reserve some of the free travel of this underlayer for the next
    /// garment. Adjacent outward-facing patches can slide. A patch on the
    /// far side of a limb or across a narrow inner seam cannot capture it.
    pub fn cover(&mut self, by_height: &[Node]) {
        const SEARCH: f32 = 0.035;
        for inner in &mut self.nodes {
            if inner.travel <= 0.0015 {
                continue;
            }
            let mut limit = inner.travel;
            let start = by_height.partition_point(|v| v.point.z < inner.point.z - SEARCH);
            let end = by_height.partition_point(|v| v.point.z <= inner.point.z + SEARCH);
            for node in &by_height[start..end] {
                let delta = node.point - inner.point;
                let distance = delta.length_squared();
                if distance > SEARCH * SEARCH || inner.outward.dot(node.outward) < 0.24 {
                    continue;
                }
                let gap = delta.dot(node.outward);
                if gap < -0.003 {
                    continue;
                }
                let lateral = (distance - gap * gap).max(0.).sqrt();
                let fade = crate::people::ramp(0.018, 0.029, lateral);
                // The remaining space also has to accommodate interpolation
                // between nodes when the two patterns flex independently.
                let space = (0.22 * (gap - node.clearance - 0.003)).max(0.0005);
                limit = limit.min(space + (inner.travel - space) * fade);
            }
            inner.travel = limit;
            inner.clearance = inner.clearance.min(limit);
        }
        self.ease();
    }

    pub fn change_basis(&mut self, basis: Rigid) {
        let q = basis.rotation;
        let turn = Turns {
            v: Points::all(q.xyz()),
            w: Lane::all(q.w),
        };
        let offset = Points::all(basis.offset);
        for i in (0..self.travel.len()).step_by(WIDE) {
            for field in [&mut self.positions, &mut self.goal] {
                let p = turn.rotate(field.load(i)) + offset;
                field.store(i, p);
            }
            let v = turn.rotate(self.velocity.load(i));
            self.velocity.store(i, v);
        }
    }

    pub fn integrate(
        &mut self,
        frame: &Frame,
        reset: bool,
        air: Air,
        out: Option<&mut [Correction]>,
    ) {
        #[cfg(target_arch = "x86_64")]
        if std::is_x86_feature_detected!("avx2") {
            // SAFETY: the processor has these instructions.
            unsafe { self.wide(frame, reset, air, out) };
            return;
        }
        self.any(frame, reset, air, out);
    }

    #[cfg(target_arch = "x86_64")]
    #[target_feature(enable = "avx2")]
    fn wide(&mut self, frame: &Frame, reset: bool, air: Air, out: Option<&mut [Correction]>) {
        self.any(frame, reset, air, out);
    }

    /// Where a sewn sleeve or skirt wants to hang beside its plain goal.
    fn tailor(
        &self,
        fit: &support::Support,
        i: usize,
        skin: (Turns, Points),
        out: Points,
    ) -> Points {
        let (turn, offset) = skin;
        let mut to = turn.rotate(self.rest.load(i)) + offset;
        let pick = |p: &Points, l: usize| Vec3::new(p.x.0[l], p.y.0[l], p.z.0[l]);
        for l in 0..WIDE.min(self.nodes.len() - i) {
            let rigid = Rigid {
                rotation: Quat::from_vec4(pick(&turn.v, l).extend(turn.w.0[l])),
                offset: pick(&offset, l),
            };
            let p = fit.point(i + l, rigid, self.nodes[i + l], pick(&to, l), pick(&out, l));
            [to.x.0[l], to.y.0[l], to.z.0[l]] = p.to_array();
        }
        to
    }

    #[inline(always)]
    fn any(
        &mut self,
        frame: &Frame,
        reset: bool,
        air: Air,
        corrections: Option<&mut [Correction]>,
    ) {
        let whole = frame.joints.map(Rigid::dual);
        let broken = palette(&self.bends, frame);
        let bones = broken.as_deref().unwrap_or(&whole);
        let support = self.tailoring.as_ref().map(|fit| fit.pose(frame));
        let root = Points::all(frame.root);
        let (zero, one) = (Lane::all(0.), Lane::all(1.));
        let (ticks, rate) = (Lane::all(air.ticks), Lane::all(air.ticks.recip()));
        let wind = Points::all(air.velocity * STEP);
        let drag = Lane::all(0.023 / (1. + 0.65 * air.moisture) * air.ticks);
        let keep = Lane::all(1. - (0.090 + 0.085 * air.moisture) * air.ticks);
        let weight = Lane::all(9.81 * STEP * STEP * air.ticks);
        let start = if reset { zero } else { one };
        let size = self.travel.len();
        if let Some(under) = &mut self.under {
            under.pose(bones, root, &self.cells, &mut self.around, &mut self.face);
        }
        for i in (0..size).step_by(WIDE) {
            let (turn, offset) = self.skin.blend(bones, i);
            let outward = turn.rotate(self.outward.load(i));
            let mut target = match &support {
                Some(fit) => self.tailor(fit, i, (turn, offset), outward),
                None => turn.rotate(self.rest.load(i)) + offset,
            } + root;
            if let Some(under) = &mut self.under {
                target = under.clear(i, target);
            }
            let goal = self.goal.load(i);
            let flow = (target - goal) * rate;
            let relative = self.positions.load(i) - goal;
            if corrections.is_some() {
                self.posed_normal
                    .store(i, turn.rotate(self.bind_normal.load(i)));
                self.turn.store(i, turn.v);
                turn.w.store(&mut self.turn_w, i);
            }
            self.goal.store(i, target);
            self.normal.store(i, outward);
            // Store motion in metres per tick. Damp the difference from
            // the moving support so a constant stride doesn't pull cloth back.
            let v = self.velocity.load(i);
            let blown = outward * ((v - wind).dot(outward) * drag);
            let mut lag = (v - flow) * keep - blown;
            lag.z = lag.z - weight;
            let hold = one - Lane::load(&self.spring, i) * ticks * ticks;
            let moves = Lane::load(&self.loose, i) * start;
            scatter(
                &mut self.offsets,
                i,
                (relative + lag * ticks) * (hold * moves),
            );
            scatter(&mut self.around, i, target);
        }
        if !self.still {
            self.weave.drape(&mut self.offsets, &self.around);
        }
        let most = Lane::all(5. * STEP);
        let shorten = |d: Points, most: Lane| {
            let size = d.dot(d).sqrt();
            d * most.below(size, most / size, one)
        };
        for i in (0..size).step_by(WIDE) {
            let n = self.normal.load(i);
            let offset = gather(&self.offsets, i);
            let deep = zero - Lane::load(&self.clear, i) - n.dot(offset);
            let contact = offset + n * deep.max(zero);
            let own = shorten(contact, Lane::load(&self.travel, i));
            let next = self.goal.load(i) + own;
            let v = shorten((next - self.positions.load(i)) * rate, most) * start;
            self.velocity.store(i, v);
            self.positions.store(i, next);
        }
        if let Some(out) = corrections {
            self.surface(out, root);
        }
    }

    #[inline(always)]
    fn surface(&mut self, out: &mut [Correction], root: Points) {
        let size = self.travel.len();
        for i in (0..size).step_by(WIDE) {
            scatter(&mut self.around, i, self.positions.load(i));
        }
        normals(&self.around, &self.cells, &mut self.face, &mut self.normal);
        let sewn = self.tailoring.is_some();
        for (chunk, i) in out.chunks_mut(WIDE).zip((0..size).step_by(WIDE)) {
            let point = self.positions.load(i);
            let turn = panel_turn(self.posed_normal.load(i), self.normal.load(i), sewn);
            let (offset, turn) = if sewn {
                let skin = Turns {
                    v: self.turn.load(i),
                    w: Lane::load(&self.turn_w, i),
                };
                (point - root, turn.after(skin))
            } else {
                let push = self.under.as_ref().map(|u| u.push.load(i));
                let goal = self.goal.load(i);
                (point - push.map_or(goal, |push| goal - push), turn)
            };
            chunk.copy_from_slice(&Correction::eight(offset, turn)[..chunk.len()]);
        }
    }
}
