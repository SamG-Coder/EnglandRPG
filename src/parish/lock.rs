//! The locks between two places (`assets/life/roads.json`). A lock is a stretch
//! of road that lies in both of them, with the same ground and the same trees.
//! He goes on from the one into the other there between two pictures. No time
//! goes by, and only the measures are others from then on.
use super::{Basis, Parish, Place, road::ROADS};
use glam::{Vec2, Vec3};
use serde::Deserialize;

/// So far beside its middle he is still in it, in metres.
const BESIDE: f32 = 8.;
/// He goes over a little behind the middle, so that he does not go to and fro
/// between two places while he stands there.
const BEHIND: f32 = 4.;
/// What lies so near to it can be seen from there in both places.
const NEAR: f32 = 45.;
/// So near to a lock he has left the place, and nobody runs after him any
/// further. They have turned back before he is in the middle of it. C
const EDGE: f32 = 36.;
/// Metres at its end in which he goes over whatever he sees.
const LAST: f32 = 6.;

/// The middle of a road, from one point to the next.
#[derive(Clone, Debug, Deserialize)]
pub struct Course(Vec<[f32; 2]>);

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Lock {
    pub from: Place,
    pub to: Place,
    /// Its middle, from the side that he comes from.
    line: Course,
    shift: [f32; 3],
    #[serde(rename = "basis")]
    _basis: Basis,
}

/// Where he is, as the lock sees it.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Stage {
    Outside,
    /// He is in it, but not far enough to go over.
    Before,
    /// He can go over between this picture and the next one.
    Open,
    /// He has come out of it on the other side.
    Through,
}

impl Lock {
    /// Those that leave this place.
    pub fn out_of(place: Place) -> impl Iterator<Item = &'static Self> {
        ROADS.locks.iter().filter(move |it| it.from == place)
    }

    pub fn between(from: Place, to: Place) -> Option<&'static Self> {
        Self::out_of(from).find(|it| it.to == to)
    }

    /// How many of them lie between two places.
    pub fn hops(from: Place, to: Place) -> Option<usize> {
        let mut known = vec![(from, 0)];
        let mut i = 0;
        while let Some(&(here, far)) = known.get(i) {
            if here == to {
                return Some(far);
            }
            for lock in Self::out_of(here) {
                if known.iter().all(|it| it.0 != lock.to) {
                    known.push((lock.to, far + 1));
                }
            }
            i += 1;
        }
        None
    }

    /// What has to be added to a place here for the same place in the measures
    /// of another one, through as many locks as lie between them.
    pub fn through(from: Place, to: Place) -> Option<Vec3> {
        let mut known = vec![(from, Vec3::ZERO)];
        let mut i = 0;
        while let Some(&(here, sum)) = known.get(i) {
            if here == to {
                return Some(sum);
            }
            for lock in Self::out_of(here) {
                if known.iter().all(|it| it.0 != lock.to) {
                    known.push((lock.to, sum + lock.shift()));
                }
            }
            i += 1;
        }
        None
    }

    /// He is on the road that leads away from this place.
    pub fn is_away(place: Place, at: Vec2) -> bool {
        Self::out_of(place).any(|it| it.far(at) < EDGE)
    }

    /// He is about to come out of it on the other side.
    pub fn ends(&self, at: Vec2) -> bool {
        self.line.along(at)[0] > self.long() - LAST
    }

    /// Metres until he comes out of it on the other side, if he is in it.
    pub fn left(&self, at: Vec2) -> Option<f32> {
        let within = matches!(self.stage(at), Stage::Before | Stage::Open);
        within.then(|| self.long() - self.line.along(at)[0])
    }

    /// What has to be added to a place here for the same place there.
    pub fn shift(&self) -> Vec3 {
        self.shift.into()
    }

    /// Metres to the nearest point of it.
    pub fn far(&self, at: Vec2) -> f32 {
        self.line.far(at)
    }

    pub fn long(&self) -> f32 {
        self.line.long()
    }

    /// The same way at the end of a lock leads into the other place. This is
    /// a point so many metres along it.
    pub fn at(&self, along: f32) -> Vec2 {
        self.line.at(along)
    }

    /// Whoever goes along its middle goes over here.
    pub fn over(&self) -> Vec2 {
        self.at(0.5 * self.long() + BEHIND)
    }

    /// The point on its line so many metres after the one where he is.
    #[cfg(test)]
    pub fn after(&self, at: Vec2, metres: f32) -> Vec2 {
        self.at(self.line.along(at)[0] + metres)
    }

    pub fn stage(&self, at: Vec2) -> Stage {
        let ([along, beside], long) = (self.line.along(at), self.long());
        match along {
            _ if beside > BESIDE || along < 0. => Stage::Outside,
            _ if along < 0.5 * long + BEHIND => Stage::Before,
            _ if along <= long => Stage::Open,
            _ => Stage::Through,
        }
    }
}

impl Course {
    /// Each stretch of it, and the metres before it.
    fn stretches(&self) -> impl Iterator<Item = (f32, [Vec2; 2])> {
        let mut before = 0.;
        self.0.windows(2).map(move |ends| {
            let ends = [ends[0], ends[1]].map(Vec2::from);
            let here = before;
            before += ends[0].distance(ends[1]);
            (here, ends)
        })
    }

    pub fn long(&self) -> f32 {
        (self.stretches().last()).map_or(0., |(before, [a, b])| before + a.distance(b))
    }

    /// Metres to the nearest point of it.
    pub fn far(&self, at: Vec2) -> f32 {
        let near = |(_, [a, b]): (f32, [Vec2; 2])| {
            let along = ((at - a).dot(b - a) / a.distance_squared(b)).clamp(0., 1.);
            at.distance(a.lerp(b, along))
        };
        self.stretches().map(near).fold(f32::MAX, f32::min)
    }

    /// How many metres along it he is, and how many beside it. The first and
    /// the last stretch go on beyond its ends.
    pub fn along(&self, at: Vec2) -> [f32; 2] {
        let last = self.0.len().saturating_sub(2);
        let all = self.stretches().enumerate().map(|(i, (before, [a, b]))| {
            let long = a.distance(b);
            let way = (b - a) / long;
            let least = if i == 0 { f32::MIN } else { 0. };
            let most = if i == last { f32::MAX } else { long };
            let along = (at - a).dot(way).clamp(least, most);
            [before + along, at.distance(a + along * way)]
        });
        all.min_by(|a, b| a[1].total_cmp(&b[1]))
            .unwrap_or([0., f32::MAX])
    }

    /// A point so many metres along it.
    pub fn at(&self, along: f32) -> Vec2 {
        let mut last = Vec2::ZERO;
        for (before, [a, b]) in self.stretches() {
            let long = a.distance(b);
            last = a + (along - before) / long * (b - a);
            if along <= before + long {
                break;
            }
        }
        last
    }
}

impl Parish {
    /// He goes on through a lock. `there` is the state after which the people
    /// of that place were put where they belong. Afterwards it is the same for
    /// those of this one, who wait for him there.
    pub fn crosses(&mut self, lock: &Lock, there: &mut Self) {
        let by = lock.shift();
        let shifted = |at: [f32; 3]| (Vec3::from(at) + by).into();
        let near = |at: Vec2| lock.far(at) < NEAR;
        let lying = std::mem::take(&mut self.lying).into_iter();
        let there_too = |it: &super::Lying| near(Vec3::from(it.at).truncate());
        let (along, stays): (Vec<_>, _) = lying.partition(there_too);
        self.lying = stays;
        let stood = self.stood;
        let folk = std::mem::take(&mut self.folk);
        let errands = std::mem::take(&mut self.errands);
        let hidden = std::mem::take(&mut self.hidden);
        let lights = std::mem::take(&mut self.lights);
        self.goes_a_stage(lock.from, lock.to);
        self.arrives(lock.to);
        self.stood = stood.map(|[eye, look]| [shifted(eye), look]);
        self.folk = std::mem::replace(&mut there.folk, folk);
        self.errands = std::mem::replace(&mut there.errands, errands);
        self.hidden = std::mem::replace(&mut there.hidden, hidden);
        self.lights = std::mem::replace(&mut there.lights, lights);
        // They have lived there until now.
        (there.place, there.now) = (lock.from, self.now);
        self.lying.extend(along.into_iter().map(|it| super::Lying {
            at: shifted(it.at),
            ..it
        }));
        for (id, left) in &mut self.left {
            let his = [&self.rope, &self.mounted].map(|it| it.as_ref() == Some(id));
            if left.place == lock.from && (his.contains(&true) || near(left.at.into())) {
                left.at = (Vec2::from(left.at) + by.truncate()).into();
                left.tie = left.tie.map(shifted);
                left.place = lock.to;
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Kinds, Thing};

    #[test]
    fn a_lock_is_the_same_stretch_of_road_from_both_sides() {
        let mut all = 0;
        for lock in Place::ALL.into_iter().flat_map(Lock::out_of) {
            let back = Lock::between(lock.to, lock.from).unwrap();
            assert_eq!(lock.shift(), -back.shift());
            assert!(lock.long() >= 40. && (lock.long() - back.long()).abs() < 0.2);
            for (there, here) in lock.line.0.iter().zip(back.line.0.iter().rev()) {
                let there = Vec2::from(*there) + lock.shift().truncate();
                assert!(there.distance(Vec2::from(*here)) < 0.15, "{there}");
            }
            all += 1;
        }
        // Two ends of the way to York, and seven of the road north.
        assert_eq!(all, 2 * (2 + 7));
        assert!(Lock::through(Place::Wharram, Place::Urquhart).is_some());
    }

    /// The three scenes are built for these points.
    #[test]
    fn the_middle_of_each_lock_lies_where_the_road_has_it() {
        let [village, york] = [[-240.7, 93.8], [179.2, 192.4]];
        let [first, last] = [[489.3, -115.2], [-536.8, 196.4]];
        for (from, to, leaves, arrives) in [
            (Place::Wharram, Place::Way, village, first),
            (Place::Way, Place::York, last, york),
            (Place::York, Place::Way, york, last),
            (Place::Way, Place::Wharram, first, village),
        ] {
            let lock = Lock::between(from, to).unwrap();
            let middle = lock.at(0.5 * lock.long());
            assert!(middle.distance(leaves.into()) < 0.6, "{from:?} {middle}");
            let there = middle + lock.shift().truncate();
            assert!(there.distance(arrives.into()) < 0.6, "{to:?} {there}");
        }
    }

    #[test]
    fn he_goes_over_behind_the_middle_and_not_back_at_once() {
        for lock in Place::ALL.into_iter().flat_map(Lock::out_of) {
            let back = Lock::between(lock.to, lock.from).unwrap();
            let by = lock.shift().truncate();
            let long = lock.long();
            let stages: Vec<_> = (-40..=(4. * long) as i32 + 40)
                .map(|i| lock.stage(lock.at(0.25 * i as f32)))
                .collect();
            let mut each = stages.clone();
            each.dedup();
            let all = [Stage::Outside, Stage::Before, Stage::Open, Stage::Through];
            assert_eq!(each, all);
            // Where he goes over he is not yet so far in the other direction,
            // and has some metres until he would be.
            let open = (0..(10. * long) as i32).map(|i| 0.1 * i as f32);
            let open = { open }
                .find(|m| lock.stage(lock.at(*m)) == Stage::Open)
                .unwrap();
            assert_eq!(back.stage(lock.at(open) + by), Stage::Before);
            assert_eq!(back.stage(lock.at(open - 6.) + by), Stage::Before);
            assert_eq!(back.stage(lock.at(open - 9.) + by), Stage::Open);
            // From there it is still so far to the end that a horse at a
            // gallop needs seconds for it.
            assert!(long - open > 2.2 * 7.5, "{}", long - open);
            let aside = (lock.at(open + 1.) - lock.at(open)).perp();
            assert_eq!(lock.stage(lock.at(open) + 9. * aside), Stage::Outside);
        }
    }

    #[test]
    fn one_place_has_the_measures_of_another_one_behind_two_locks() {
        let first = Lock::between(Place::Wharram, Place::Way).unwrap();
        let second = Lock::between(Place::Way, Place::York).unwrap();
        let both = Lock::through(Place::Wharram, Place::York).unwrap();
        assert_eq!(both, first.shift() + second.shift());
        assert_eq!(Lock::through(Place::York, Place::York), Some(Vec3::ZERO));
        assert_eq!(Lock::through(Place::Wharram, Place::Galtres), None);
    }

    #[test]
    fn he_takes_his_horse_and_what_lies_in_the_lock_along() {
        let kinds = Kinds::read().unwrap();
        let lock = Lock::between(Place::Wharram, Place::Way).unwrap();
        let back = Lock::between(Place::Way, Place::Wharram).unwrap();
        let mut it = Parish::begin(&kinds, &[]);
        let at = lock.at(0.6 * lock.long());
        it.stood = Some([at.extend(3.).into(), [0., -1., 0.]]);
        let brown = crate::parish::Horse::of("brown").unwrap();
        it.leaves(brown, [at + Vec2::X, Vec2::X], None, true);
        it.mounted = Some("brown".into());
        it.lay(Thing::new("torch"), (at + Vec2::Y).extend(1.).into(), 0.);
        let before = it.clone();
        let mut there = before.clone();
        there.arrives(Place::Way);
        there.now = there.now.after(-600.);
        it.crosses(lock, &mut there);
        let by = lock.shift();
        assert_eq!(it.place, Place::Way);
        assert!(it.now == before.now && it.man == before.man);
        assert_eq!(it.stood.unwrap()[0], <[f32; 3]>::from(at.extend(3.) + by));
        assert!(it.is_there("brown", Place::Way) && !it.is_there("grey", Place::Way));
        assert_eq!(it.lying.len(), 1);
        assert_eq!(
            it.lying[0].at,
            <[f32; 3]>::from((at + Vec2::Y).extend(1.) + by)
        );
        // His neighbours wait where they are, and stood there until now.
        assert_eq!(there.now, before.now);
        assert!(there.folk == before.folk && there.place == Place::Wharram);
        it.crosses(back, &mut there);
        assert_eq!(it.place, Place::Wharram);
        assert_eq!(it.lying.len(), before.lying.len());
        let near = Vec2::from(it.left["brown"].at).distance(before.left["brown"].at.into());
        assert!(near < 1e-3 && it.folk == before.folk);
    }
}
