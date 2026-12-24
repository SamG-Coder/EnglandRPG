//! How far the cloth goes along when he lifts an arm. A sleeve should come
//! free of the body high under the arm. Where it does not, cloth goes from the
//! middle of his upper arm straight down to his waist.
//!
//!     CLOTH_FIT=.../resident.json cargo test --release audit_armpits -- --ignored --nocapture
//!
//! He goes through two full swings of a sword, or through CLOTH_POSES. Every
//! shirt of the fitting is tried on him alone, whether he wears it or not. For
//! each picture with an arm raised this tells
//!
//! * how far down that arm the cloth of the body reaches, from his own pit
//!   towards the elbow. It counts where it is off his trunk and nearer to the
//!   arm than to that.
//! * how far the cloth round the sewn pit hangs away from arm and ribs.
//! * how far the sewn pit is from his own.
//!
//! His own pit is where the skin goes over from the arm to the trunk, as on a
//! man without a shirt (people/bare.rs).
use super::*;
use crate::people::{Bare, skeleton::CHEST};

/// Cloth this far from the skin of the trunk has left it.
const OFF: f32 = 0.040;
/// Cloth so near to the sewn pit in the fitted shirt is what hangs there.
const ROUND: f32 = 0.120;
/// An arm this far from hanging down is raised. Cosine of 60 degrees.
const RAISED: f32 = 0.5;
/// One place on the skin in each cell of this size.
const CELL: f32 = 0.008;

/// One place on his bare skin.
struct Spot {
    rest: Vec3,
    own: Weights,
    /// How far it goes straight from the arm to the trunk, not on an arc.
    sinks: f32,
    /// How much of it goes with an arm.
    arm: f32,
}

impl Spot {
    /// The same as articulate.comp.
    fn place(&self, bones: &[[[f32; 4]; 2]; JOINTS], joints: &[Rigid; JOINTS]) -> Vec3 {
        let arc = self.own.resolve(bones).point(self.rest);
        let straight: Vec3 = shares(self.own)
            .map(|(j, w)| w * joints[j].point(self.rest))
            .sum();
        arc.lerp(straight, self.sinks)
    }
}

fn shares(own: Weights) -> impl Iterator<Item = (usize, f32)> {
    let [a, b] = own.weight.map(|w| f32::from(w) / 65535.);
    let joints = own.joint.into_iter().map(usize::from);
    joints.zip([a, b, (1. - a - b).max(0.)])
}

/// His skin from the hips to the neck, and his own pit on either side.
fn skin(root: &Path, item: &Item, walk: &Walk) -> Result<(Vec<Spot>, [usize; 2])> {
    let mut file = BufReader::new(File::open(mesh(root, item))?);
    let raw = floats(&mut file, item.vertices * 16)?;
    let mut index = vec![0u32; item.triangles * 3];
    file.read_exact(bytemuck::cast_slice_mut(&mut index))?;
    let mut at = 0;
    let mut own = None;
    for s in &item.sections {
        if s.layer == "skin" && own.is_none() {
            own = Some(&index[at * 3..(at + s.triangles) * 3]);
        }
        at += s.triangles;
    }
    let ids = own.context("a body without skin")?;
    let point = |i: u32| Vec3::from_slice(&raw[i as usize * 16..]);
    let bare = Bare::read(walk, ids, point).context("no armpits")?;
    let mut all = HashMap::new();
    for &id in ids {
        let rest = point(id);
        let Some([joint, weight, _, more]) = bare.corner(id, rest) else {
            continue;
        };
        let own: Weights = bytemuck::cast([joint, weight]);
        let k = limb(usize::from(rest.x > 0.));
        let with = |j: usize| [ARM, FOREARM, HAND].contains(&j.wrapping_sub(k));
        let arm = shares(own).filter(|s| with(s.0)).map(|s| s.1).sum::<f32>();
        let cell = (rest / CELL).floor().as_ivec3();
        all.entry((cell.to_array(), arm > 0.5)).or_insert(Spot {
            rest,
            own,
            sinks: (more >> 24) as f32 / 255.,
            arm,
        });
    }
    let all: Vec<_> = all.into_values().collect();
    let pit = |left: bool| {
        let here = |s: &Spot| (s.rest.x > 0.) == left && (0.35..0.65).contains(&s.arm);
        let even = (0..all.len()).filter(|&i| here(&all[i]));
        even.min_by(|&a, &b| all[a].rest.z.total_cmp(&all[b].rest.z))
    };
    let pits = [pit(false), pit(true)].map(|p| p.context("no armpit"));
    let [right, left] = pits;
    Ok((all, [right?, left?]))
}

/// The lowest place on either side at which a sleeve meets the body.
fn sewn(p: &Pattern) -> [usize; 2] {
    let key = |k: usize| (p.nodes[k].point * 20000.).round().as_ivec3().to_array();
    let of = |sleeve: bool| (0..p.nodes.len()).filter(move |&k| (p.sleeves[k] > 127) == sleeve);
    let body: HashSet<_> = of(false).map(key).collect();
    [false, true].map(|left| {
        of(true)
            .filter(|&k| (p.nodes[k].point.x > 0.) == left && body.contains(&key(k)))
            .min_by(|&a, &b| p.nodes[a].point.z.total_cmp(&p.nodes[b].point.z))
            .expect("a sleeve that is sewn on")
    })
}

/// The mean and the most of some lengths in millimetres.
fn mean(all: impl Iterator<Item = f32> + Clone) -> String {
    let count = all.clone().count().max(1) as f32;
    let most = all.clone().fold(0., f32::max);
    let mean = all.sum::<f32>() / count;
    format!("{:.0} mm, at most {:.0}", 1e3 * mean, 1e3 * most)
}

#[test]
#[ignore = "uses a complete local fitting"]
fn audit_armpits() -> Result<()> {
    let path = PathBuf::from(std::env::var("CLOTH_FIT")?);
    let root = path.parent().context("fitting folder")?;
    let fit: Fitting = serde_json::from_reader(File::open(&path)?)?;
    let walk = his_walk(&path)?;
    let frames = if std::env::var_os("CLOTH_POSES").is_some() {
        frames(&fit)?
    } else {
        swings(&walk)
    };
    let (skin, pits) = skin(root, &fit.items[0], &walk)?;
    println!(
        "his own pits are {:.0} and {:.0} mm high",
        1e3 * skin[pits[0]].rest.z,
        1e3 * skin[pits[1]].rest.z
    );
    let arms = [0, 1].map(|i| {
        let [shoulder, elbow, _] = walk.right_arm();
        let side = Vec3::new(if i == 0 { 1. } else { -1. }, 1., 1.);
        let back = walk.arm_bind(i).undo();
        [shoulder * side, back.point(elbow * side)]
    });
    let shirts = fit.items.iter().filter(|i| i.slot == "shirt");
    for item in shirts {
        let name = root.join(format!("{}.cloth", item.asset));
        let fabric = item.fabric.context("a shirt of nothing")?;
        let p = Pattern::load(&name, fabric, item.vertices, &mut Budget::default())?;
        let sewn = sewn(&p);
        let mut sim = Simulation::new(walk.clone(), Quat::IDENTITY);
        sim.add(&p, Region::Lower, &mut vec![]);
        sim.hold_necks();
        // Time and angle, the three lengths and that to the elbow.
        let mut found: Vec<[f32; 6]> = vec![];
        for frame in &frames {
            sim.pose(frame, Sample::default());
            let nodes = &sim.inspect(Vec3::ZERO)[0];
            let nodes: Vec<Vec3> = nodes.iter().map(|n| Vec3::from_slice(&n[..3])).collect();
            let bones = frame.joints.map(Rigid::dual);
            let down = frame.joints[CHEST].rotation * Vec3::NEG_Z;
            for side in 0..2 {
                let [shoulder, elbow] = arms[side].map(|p| frame.joints[limb(side) + ARM].point(p));
                let axis = (elbow - shoulder).normalize();
                if axis.dot(down) > RAISED {
                    continue;
                }
                let own = |s: &&Spot| (s.rest.x > 0.) == (side == 1) || s.arm < 0.5;
                let (arm, trunk): (Vec<_>, Vec<_>) =
                    skin.iter().filter(own).partition(|s| s.arm > 0.5);
                let place = |all: Vec<&Spot>| -> Vec<Vec3> {
                    let all = all.into_iter();
                    all.map(|s| s.place(&bones, &frame.joints)).collect()
                };
                let (arm, trunk) = (place(arm), place(trunk));
                let least = |all: &[Vec3], p: Vec3| {
                    let far = all.iter().map(|q| q.distance_squared(p));
                    far.fold(f32::INFINITY, f32::min).sqrt()
                };
                let pit = skin[pits[side]].place(&bones, &frame.joints);
                let seam = p.nodes[sewn[side]].point;
                let (mut reach, mut hangs) = (0f32, 0f32);
                for (k, &at) in nodes.iter().enumerate() {
                    let rest = p.nodes[k].point;
                    if (rest.x > 0.) != (side == 1) {
                        continue;
                    }
                    let along = (at - pit).dot(axis);
                    let near = rest.distance(seam) < ROUND;
                    let body = p.sleeves[k] <= 127 && along > reach;
                    if !near && !body {
                        continue;
                    }
                    let [to_arm, to_trunk] = [&arm, &trunk].map(|all| least(all, at));
                    if body && to_trunk > OFF && to_arm < to_trunk {
                        reach = along;
                    }
                    if near {
                        hangs = hangs.max(to_arm.min(to_trunk));
                    }
                }
                found.push([
                    frame.time,
                    axis.dot(down).acos().to_degrees(),
                    reach,
                    hangs,
                    nodes[sewn[side]].distance(pit),
                    (elbow - pit).dot(axis),
                ]);
            }
        }
        let all = |k: usize| mean(found.iter().map(move |f| f[k]));
        println!(
            "{}: {} pictures with an arm up. The sewn pits are {:.0} and {:.0} mm high.\n  \
             The body goes down the arm {}, with the elbow at {}.\n  It hangs away {}.\n  The sewn pit is off {}.",
            item.asset,
            found.len(),
            1e3 * p.nodes[sewn[0]].point.z,
            1e3 * p.nodes[sewn[1]].point.z,
            all(2),
            all(5),
            all(3),
            all(4)
        );
        for [time, angle, reach, hangs, off, _] in found.iter().step_by(6) {
            println!(
                "    {time:.2} s, arm at {angle:.0} degrees: {:.0} mm down, {:.0} away, {:.0} off",
                1e3 * reach,
                1e3 * hangs,
                1e3 * off
            );
        }
    }
    Ok(())
}
