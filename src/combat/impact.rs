//! Resolve the earliest crossing in each continuous interval. An owner
//! loses all immunity to the falling weapon when the grip opens.
use super::{
    Blade, Duel, Footing, Frame, Sample,
    anatomy::Hit,
    clash,
    wound::{self, Wound},
};
use serde_json::json;

#[derive(Clone, Copy)]
struct Crossing {
    target: usize,
    hit: Hit,
}

impl Duel {
    pub(super) fn record(&mut self, event: serde_json::Value) {
        const EVENTS: usize = 256;
        if self.history.len() == EVENTS {
            self.history.pop_front();
        }
        self.history.push_back(event);
    }

    fn trace_weapon(
        &mut self,
        owner: usize,
        previous: Blade,
        frames: &[Frame; 2],
        sample: Sample,
        dt: f32,
    ) -> Option<Crossing> {
        let f = &self.fighters[owner];
        let loose = !f.sword.held();
        if f.last.is_none()
            || !f.sword.moving()
            || !loose && (!f.stroke.attacking() || sample.effort <= 0.)
        {
            return None;
        }
        let blade = f.sword.blade();
        let mut first = None;
        for (i, pose) in frames.iter().enumerate() {
            if !loose && i == owner {
                continue;
            }
            let target = &self.fighters[i];
            if target.response.down() {
                continue;
            }
            let Some(last) = &target.last else {
                continue;
            };
            let hit = target.anatomy.sweep(
                (last, previous),
                (pose, blade),
                dt,
                if loose { 1. } else { sample.effort },
            );
            let separation = &mut self.fighters[owner].separated[i];
            let Some(hit) = hit.filter(|h| h.energy > 0.) else {
                *separation += dt;
                continue;
            };
            if loose && *separation < 0.10 {
                *separation = 0.;
                continue;
            }
            if first.is_none_or(|c: Crossing| hit.fraction < c.hit.fraction) {
                first = Some(Crossing { target: i, hit });
            }
        }
        first
    }

    pub(super) fn resolve(
        &mut self,
        old: [Blade; 2],
        frames: &[Frame; 2],
        samples: &[Sample; 2],
        floor: &Footing,
        dt: f32,
    ) {
        let new = self.fighters.each_ref().map(|f| f.sword.blade());
        let mut hits = [None; 2];
        let mut active = [false; 2];
        for i in 0..2 {
            let f = &mut self.fighters[i];
            if f.last.is_none() {
                continue;
            }
            if samples[i].effort > 0. && new[i].blocked(floor) {
                f.sword.stop_at(
                    new[i].tip,
                    (old[i].tip - new[i].tip).normalize_or_zero(),
                    0.10,
                );
                f.stroke.interrupt(samples[i].pose, 0.35);
                self.cue = ("Obstructed", 0.45);
                self.record(json!({"kind":"obstruction","by":i,"time":self.elapsed}));
                continue;
            }
            active[i] = samples[i].effort > 0.;
            hits[i] = self.trace_weapon(i, old[i], frames, samples[i], dt);
        }
        // A guard only protects what its blade physically intercepts.
        let defending = samples.each_ref().map(|m| m.covering || m.effort > 0.);
        if defending.iter().all(|&b| b)
            && active.iter().any(|&a| a)
            && let Some(c) = clash::sweep(old, new)
            && hits.iter().flatten().all(|h| c.fraction <= h.hit.fraction)
        {
            let [a, b] = &mut self.fighters;
            let impulse = a.sword.meet(&mut b.sword, c.point, c.normal);
            if impulse > 0.01 {
                for (i, attack) in active.into_iter().enumerate() {
                    if attack {
                        self.fighters[i].stroke.interrupt(samples[i].pose, 0.39);
                        self.fighters[1 - i].parries += 1;
                    }
                }
                self.record(json!({"kind":"parry","time":self.elapsed,"impulse":impulse,"point":c.point.to_array()}));
                self.cue = ("Parried", 0.60);
                return;
            }
        }
        let times = hits.map(|h| h.map_or(f32::INFINITY, |v| v.hit.fraction));
        let first = usize::from(times[1] < times[0]);
        for i in [first, 1 - first] {
            if let Some(c) = hits[i] {
                self.strike(i, c, samples, &frames[c.target], dt);
            }
        }
    }

    fn strike(&mut self, owner: usize, c: Crossing, samples: &[Sample; 2], frame: &Frame, dt: f32) {
        let Crossing { hit, target } = c;
        let loose = !self.fighters[owner].sword.held();
        self.effects.contact(
            owner,
            target,
            hit,
            frame,
            &self.fighters[target].anatomy,
            self.fighters[owner].sword.transform(),
        );
        let time = self.elapsed - (1. - hit.fraction) * dt;
        let f = &mut self.fighters[target];
        f.response.hit(hit);
        if hit.cuts() {
            wound::keep(
                &mut f.wounds,
                Wound {
                    joint: hit.joint,
                    entry: hit.entry,
                    along: hit.spine,
                    inward: hit.inward,
                    length: hit.opening(),
                    depth: hit.depth,
                    through: hit.through,
                    time,
                },
            );
        }
        f.support.knock(hit.velocity * super::sword::MASS);
        f.stroke
            .interrupt(samples[target].pose, f.response.stagger + 0.10);
        let a = &mut self.fighters[owner];
        a.contacts += 1;
        a.separated[target] = 0.;
        a.sword.stop_at(
            hit.point,
            -hit.velocity.normalize_or_zero(),
            if hit.hard_stop() { 0.18 } else { 0. },
        );
        if !loose {
            a.stroke.interrupt(
                samples[owner].pose,
                if hit.hard_stop() { 0.40 } else { 0.28 },
            );
        }
        self.record(json!({"time":time, "kind":"contact", "by":owner,"target":target,
            "loose":loose,"cut":hit.cuts(),"point":hit.point.to_array(),"velocity":hit.velocity.to_array(),"blade_fraction":hit.along,
            "energy":hit.energy,"layers":hit.layers,"joint":hit.joint}));
        self.cue = (
            match (owner, target, hit.cuts()) {
                (0, 0, _) => "Struck by your own blade",
                (_, 0, _) => "Struck",
                (_, _, true) => "Cut",
                _ => "Glancing blow",
            },
            0.7,
        );
    }
}
