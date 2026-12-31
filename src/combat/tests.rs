mod armour;
mod beats;
mod blows;
mod burden;
mod calibration;
mod easy;
mod fists;
mod footwork;
mod gird;
mod limbs;
mod mend;
mod mercy;
mod peace;
mod places;
pub(crate) mod record;
mod ring;
mod rise;
mod strokes;
mod waster;
use super::*;
use crate::{footing::EYE, people::Locomotion};
use std::{env, fs::File, path::PathBuf};

/// Two men facing each other on a level floor, without a scene to draw.
fn stage([a, b]: [Fighter; 2]) -> (Duel, Footing) {
    crowd(vec![a, b])
}

/// The first two face each other, and any others could.
fn crowd(men: Vec<Fighter>) -> (Duel, Footing) {
    let floor = Footing::level([Vec2::splat(-8.), Vec2::splat(8.)], Vec2::ZERO).unwrap();
    let mut bench: Vec<_> = men.into_iter().map(Some).collect();
    let duel = Duel {
        fighters: [0, 1].map(|i| bench[i].take().unwrap()),
        who: [0, 1],
        rooms: AT_FIRST,
        spaces: bench.len().min(crate::scene::ROOMS),
        marked: vec![false; bench.len()],
        swung: [0; 2],
        settings: Default::default(),
        slots: Default::default(),
        drops: vec![],
        effects: Default::default(),
        flesh: flesh::lab::closed(bench.len()),
        bench,
        rival: opponent::Opponent::new(Vec3::Z * EYE, Vec3::NEG_Y, &floor).unwrap(),
        ring: Default::default(),
        alert: Default::default(),
        lesson: Default::default(),
        target: Default::default(),
        bind: Default::default(),
        near: Default::default(),
        steps: 0,
        cue: ("", 0.),
        history: Default::default(),
        news: vec![],
        rang: None,
        shock: None,
        held: 0.,
        early: None,
        truce: None,
        wood: None,
        lying: vec![],
    };
    (duel, floor)
}

pub(crate) fn fitted() -> (Duel, Footing) {
    stage(["ENGLANDRPG_PLAYER", "ENGLANDRPG_OPPONENT"].map(|key| {
        let path = PathBuf::from(
            env::var_os(key).unwrap_or_else(|| panic!("set {key} to a fitted resident.json")),
        );
        let v: serde_json::Value = serde_json::from_reader(File::open(&path).unwrap()).unwrap();
        let walk: Walk = serde_json::from_value(v["motion"].clone()).unwrap();
        Fighter::load(Arc::new(walk), &path).unwrap()
    }))
}

pub(crate) use super::gird::at_rest;

/// Rounded shells in place of the local fitted men.
pub(crate) fn mannequins() -> (Duel, Footing) {
    shells(&[0.015, -0.035])
}

/// As many as there are statures. The third could take the second one's
/// place.
pub(crate) fn shells(statures: &[f32]) -> (Duel, Footing) {
    let man = |stature: &f32| {
        let walk = Arc::new(crate::people::tests::level(*stature));
        let anatomy = anatomy::tests::mannequin(&walk);
        Fighter::new(walk, anatomy)
    };
    crowd(statures.iter().map(man).collect())
}

impl Duel {
    pub(crate) fn walk(&self, man: usize) -> Arc<Walk> {
        self.man(man).unwrap().walk.clone()
    }

    /// Nought never sees a stroke coming.
    pub(crate) fn skill(&mut self, skill: f32) {
        self.rival.skill = skill;
    }

    /// The kind of this man's sword, and whether it is in his hand.
    pub(crate) fn sword(&self, man: usize) -> (Option<&'static str>, bool) {
        let man = self.man(man).unwrap();
        let kind = man.gird.as_ref().map(|_| man.sword.make.id.as_str());
        (kind, man.sword.held())
    }

    /// What hunger and tiredness have left of the player's strength.
    pub(crate) fn trained(&self) -> Trained {
        self.fighters[0].trained
    }

    pub(crate) fn vigour(&self) -> f32 {
        self.fighters[0].vigour
    }

    pub(crate) fn lets_fall(&mut self, man: usize) {
        self.man_mut(man).unwrap().sword.drop();
    }

    /// A blow that has left him so dazed throws this man down that way.
    pub(crate) fn knocks_down(&mut self, man: usize, way: Vec2, daze: f32) {
        let man = self.man_mut(man).unwrap();
        man.response.fells(way.extend(0.), daze);
    }

    /// He has lost so much of his blood by a cut.
    pub(crate) fn bleeds(&mut self, man: usize, lost: f32) {
        let response = &mut self.man_mut(man).unwrap().response;
        (response.lost, response.wounds) = (lost, response.wounds + 1);
    }

    /// He bleeds as much, and lies there with a broken leg.
    pub(crate) fn maims(&mut self, man: usize, lost: f32) {
        self.bleeds(man, lost);
        let response = &mut self.man_mut(man).unwrap().response;
        let shin = &mut response.limbs[7];
        (shin.muscle, shin.bone, shin.broken) = (0.3, 0.5, true);
        response.fells(Vec3::Y * 0.3, 0.);
    }

    /// What is left of his strength.
    pub(crate) fn capacity(&self, man: usize) -> f32 {
        self.man(man).unwrap().response.capacity()
    }

    /// The player keeps his fists before his face.
    pub(crate) fn covers(&self) -> bool {
        self.fighters[0].fists.covers
    }

    /// The other man lies on the ground.
    pub(crate) fn other_down(&self) -> bool {
        self.fighters[1].response.down()
    }

    /// Height of the point of the player's sword, and whether the other man
    /// is on guard.
    pub(crate) fn stance(&self) -> (f32, bool) {
        (self.fighters[0].sword.blade().tip.z, self.rival.ready)
    }

    pub(crate) fn grip(&mut self, percent: u8) {
        self.settings[0].grip = percent;
    }

    /// Swings, contacts and whether each man still stands.
    pub(crate) fn tally(&self) -> [(u32, u32, bool); 2] {
        self.fighters
            .each_ref()
            .map(|f| (f.swings, f.contacts, !f.response.down()))
    }

    /// Joints and blade stay finite, and the peak of the player's grip.
    pub(crate) fn sound(&self) -> [f32; 2] {
        assert!(self.fighters.iter().all(|f| {
            f.sword.transform().is_finite() && f.muscles.angle.iter().all(|a| a.is_finite())
        }));
        let g = &self.fighters[0].sword.gauge;
        [g.speed, g.slip_mm]
    }
}

/// A sword that slips from a weak hand may fall clear, knock against the man
/// who held it or cut him. The other man stands out of reach.
#[test]
#[ignore = "two fitted adult residents and their local anatomy fields"]
fn free_sword_trials() {
    const GRIPS: [u8; 13] = [0, 10, 20, 25, 30, 35, 40, 45, 50, 55, 65, 80, 100];
    let parts: Vec<[usize; 4]> = std::thread::scope(|s| {
        let threads: Vec<_> = (0..8)
            .map(|k| {
                s.spawn(move || {
                    let mut trials = fitted();
                    let mut sum = [0; 4];
                    for degrees in (0..360).step_by(10).skip(k).step_by(8) {
                        for grip in GRIPS {
                            let one = let_go(&mut trials, degrees as f32, grip);
                            sum = std::array::from_fn(|i| sum[i] + usize::from(one[i]));
                        }
                    }
                    sum
                })
            })
            .collect();
        threads.into_iter().map(|t| t.join().unwrap()).collect()
    });
    let [releases, struck, cuts, misses] =
        std::array::from_fn(|i| parts.iter().map(|p| p[i]).sum::<usize>());
    println!("releases {releases}, self contacts {struck}, cuts {cuts}, misses {misses}");
    assert!(misses > 0 && struck > cuts && cuts > 0);
    assert!(releases < 36 * GRIPS.len());
}

/// One swing in this direction. Did the sword leave the hand, touch its
/// owner, cut him, or fall clear?
fn let_go((duel, floor): &mut (Duel, Footing), degrees: f32, grip: u8) -> [bool; 4] {
    let dir = Vec2::from_angle(degrees.to_radians()) * -7.;
    let eye = Vec3::Z * EYE;
    duel.settings[0].grip = grip;
    duel.reset(eye, Vec3::NEG_Y, floor).unwrap();
    let mut gait = Locomotion::new(Vec3::ZERO, 0.);
    gait.face(Vec2::NEG_Y);
    for (i, dt) in [0.].into_iter().chain([STEP; 250]).enumerate() {
        if i == 33 {
            duel.press(true);
        }
        if i % 2 == 1 && (33..73).contains(&i) {
            duel.drag(dir);
        }
        if i == 73 {
            duel.press(false);
        }
        let frame = gait
            .step(&duel.fighters[0].walk, Vec3::ZERO, dt, |_| 0.)
            .frame;
        duel.step(floor, frame, eye, dt);
    }
    if duel.fighters[0].sword.held() {
        return [false; 4];
    }
    let hit =
        (duel.history.iter()).find(|e| e["kind"] == "contact" && e["by"] == 0 && e["target"] == 0);
    if let Some(hit) = hit {
        assert_eq!(hit["loose"], true, "{degrees} degrees at {grip}%: {hit}");
    }
    let cut = hit.is_some_and(|h| h["cut"] == true);
    let clear = hit.is_none() && duel.fighters[0].response.wounds == 0;
    [true, hit.is_some(), cut, clear]
}

/// What it costs that everybody in a town can be struck.
///
/// `ENGLANDRPG_BODIES` holds manifests of light people, one in each line.
#[test]
#[ignore = "needs the people of a town"]
fn a_crowd_of_bodies() {
    let list = env::var("ENGLANDRPG_BODIES").unwrap();
    let list = std::fs::read_to_string(list).unwrap();
    let start = std::time::Instant::now();
    let mut cells = [0; 4];
    let mut largest = [0; 4];
    for line in list.lines() {
        let path = PathBuf::from(line);
        let v: serde_json::Value = serde_json::from_reader(File::open(&path).unwrap()).unwrap();
        let walk: Walk = serde_json::from_value(v["motion"].clone()).unwrap();
        let before = start.elapsed();
        let man = Fighter::load(Arc::new(walk), &path).unwrap();
        let after = start.elapsed();
        let sheets = blood::cells(&path).unwrap();
        println!(
            "{line}: {:?} {:?} {sheets:?} {}",
            after - before,
            start.elapsed() - after,
            man.anatomy.bounds().len()
        );
        for i in 0..4 {
            cells[i] += sheets[i][0];
            largest[i] = largest[i].max(sheets[i][0]);
        }
    }
    println!("{cells:?} {largest:?}");
}
