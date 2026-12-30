//! A horse that somebody leads by the rope. He goes at the right hand of the
//! man, his head a little behind the shoulder, and finds his own way round
//! whatever is between them. Where there is none he stands still, and then the
//! rope holds the man back.
use super::*;
use crate::people::work::{Grip, Hand};
use rope::Rope;

/// His head belongs so far to the right of the man and so far behind him, and
/// it is so far before the middle between his hooves, in metres.
const BESIDE: [f32; 2] = [0.52, 0.28];
const HEAD: f32 = 1.07;
/// Whoever stands there with a rope that hangs loose is not followed.
const LOOSE: f32 = 1.15;
const STILL: f32 = 0.15;
/// Faster than this he only goes with a man who runs.
const WALKS: f32 = 1.9;
const RUNS: f32 = 2.2;
const TROTS: f32 = 3.9;
/// So far from his head the rope is tight, and he goes so much faster than the
/// man until it hangs again.
const PULLS: f32 = 1.7;
const HASTENS: f32 = 0.5;
/// How hard he turns to where he should be, by each radian, and how much
/// faster he goes for each metre that he is behind.
const TURNS: f32 = 2.2;
const CATCHES: f32 = 1.1;
/// He looks so many seconds ahead, before he would have to stop.
const AHEAD: f32 = 0.5;
/// Whoever has stood so long before a wall although the rope draws him tries
/// something longer: one thing for so many seconds, and another one after it,
/// if that brings him so much nearer.
const PONDERS: f32 = 0.4;
const EACH: f32 = 1.2;
const WORTH: f32 = 0.2;
/// What he can do instead: speeds and turns.
const SPEEDS: [f32; 4] = [-0.5, 0., 0.7, 1.4];
const WAYS: [f32; 5] = [-0.9, -0.45, 0., 0.45, 0.9];
/// Seconds in which his way is felt through the rope, and in which his hand
/// gets to it.
const FEELS: f32 = 0.12;
const GRASPS: f32 = 0.45;

/// Where his hand has the rope, as he sees it himself, and how much farther it
/// is drawn when the horse lags behind.
const HAND: Vec3 = Vec3::new(-0.33, -0.21, 1.03);
const DRAWN: f32 = 0.20;
/// Where his elbow is then, as his shoulder sees it.
const ELBOW: Vec3 = Vec3::new(-0.35, 0.55, -0.76);

pub(super) struct Lead {
    pub who: usize,
    /// Where he took him, and whether anything has come of that.
    pub from: Vec3,
    pub told: bool,
    pub saddled: bool,
    /// Where the man was in the last picture, what he covers in a second, how
    /// fast that is and which way he went when he last did not stand.
    man: Vec2,
    pace: Vec2,
    speed: f32,
    way: Vec2,
    grasp: f32,
    rope: Option<Rope>,
    /// What the horse did in the last picture.
    does: Want,
    /// Seconds for which he has found nothing better than to stand, and how he
    /// gets out of there: what he does, and for how many seconds more.
    stuck: f32,
    out: Vec<(Want, f32)>,
}

impl Lead {
    pub fn shift(&mut self, by: Vec3) {
        self.from += by;
        self.man += by.truncate();
        self.rope.iter_mut().for_each(|rope| rope.shift(by));
    }

    pub fn new(who: usize, from: Vec3, [man, way]: [Vec2; 2], saddled: bool) -> Self {
        Self {
            who,
            from,
            told: false,
            saddled,
            man,
            pace: Vec2::ZERO,
            speed: 0.,
            way,
            grasp: 0.,
            rope: None,
            does: Want::default(),
            stuck: 0.,
            out: vec![],
        }
    }

    /// The man is here now.
    pub fn feels(&mut self, man: Vec2, dt: f32) {
        if dt <= 0. {
            return;
        }
        let by = (man - self.man) / dt;
        self.man = man;
        self.pace += (by - self.pace) * (1. - (-dt / FEELS).exp());
        self.speed = self.pace.length();
        if self.speed > STILL {
            self.way = self.pace / self.speed;
        }
        self.grasp = (self.grasp + dt / GRASPS).min(1.);
        self.stuck += dt;
        if let Some((_, left)) = self.out.last_mut() {
            *left -= dt;
        }
        self.out.retain(|(_, left)| *left > 0.);
    }

    /// His hand leaves the rope. Returns whether he still has it.
    pub fn slips(&mut self, dt: f32) -> bool {
        self.grasp -= 2. * dt / GRASPS;
        self.grasp > 0.
    }

    /// What the man covers in a second, unless he stands.
    pub fn goes(&self) -> Vec2 {
        if self.speed > STILL {
            self.pace
        } else {
            Vec2::ZERO
        }
    }

    /// Where his head should be in so many seconds.
    fn place(&self, after: f32) -> Vec2 {
        let right = -self.way.perp();
        self.man + BESIDE[0] * right + (self.speed * after - BESIDE[1]) * self.way
    }

    /// What he would do if nothing were in his way.
    fn wish(&self, at: Vec2, bearing: f32) -> Want {
        let ahead = ahead(bearing);
        let head = at + HEAD * ahead;
        if self.speed < STILL && self.man.distance(head) < LOOSE {
            return Want::default();
        }
        let place = self.place(0.);
        let mut off = ahead.angle_to(place - at);
        if off.abs() > 2.2 {
            // He comes round on the side where the man is.
            off = off.abs() * ahead.perp_dot(self.man - at).signum();
        }
        let along = self.speed * ahead.dot(self.way).max(0.);
        let speed = along + CATCHES * (place - head).dot(ahead);
        let turned = ((off.cos() - 0.2) / 0.8).clamp(0., 1.);
        // The rope lets him run no faster than the horse, so a hard pull has
        // to tell the horse that he wants to.
        let most = if self.speed > RUNS {
            TROTS
        } else if self.man.distance(head) > PULLS {
            WALKS.max(self.speed + HASTENS)
        } else {
            WALKS
        };
        Want {
            speed: speed.clamp(0., most) * turned,
            turn: TURNS * off,
        }
    }

    /// How fast the man goes.
    pub fn speed(&self) -> f32 {
        self.speed
    }

    /// Whether the rope lets the horse come to a place with a bearing. The man
    /// holds the other end, so once it is tight his head goes no farther away.
    pub fn holds(&self, horse: &Strider) -> impl Fn(Vec2, f32) -> bool + use<> {
        let man = self.man;
        let far = move |at: Vec2, bearing: f32| (at + HEAD * ahead(bearing)).distance(man);
        let most = far(horse.at(), horse.bearing()).max(rope::REACH);
        move |at, bearing| far(at, bearing) <= most
    }

    /// What he does with as much room as there is.
    pub fn wants(&mut self, horse: &Strider, room: impl Fn(Vec2, f32) -> bool) -> Want {
        let wish = self.wish(horse.at(), horse.bearing());
        if wish == Want::default() {
            (self.does, self.stuck) = (wish, 0.);
            self.out.clear();
            return wish;
        }
        if let Some(&(want, _)) = self.out.last() {
            if horse.fits(want, AHEAD, &room).is_some() {
                self.does = want;
                return want;
            }
            self.out.clear();
        }
        if horse.fits(wish, AHEAD, &room).is_some() {
            (self.does, self.stuck) = (wish, 0.);
            return wish;
        }
        // Whatever brings his head nearest to where it should be, and his
        // front to the side where that is.
        let place = self.place(AHEAD);
        let did = self.does;
        let harm = |want: Want, (at, bearing): (Vec2, f32)| {
            let ahead = ahead(bearing);
            let off = ahead.angle_to(place - at).abs();
            let other = f32::from(want != did);
            let back = f32::from(want.speed < 0.);
            (at + HEAD * ahead).distance(place) + 0.5 * off + 0.08 * other + 0.10 * back
        };
        let all = || {
            SPEEDS.iter().flat_map(|&speed| {
                let turns = WAYS.iter().map(move |&turn| Want { speed, turn });
                turns.filter(|want| *want != Want::default())
            })
        };
        let fits = all().filter_map(|want| Some((want, horse.fits(want, AHEAD, &room)?)));
        let here = (horse.at(), horse.bearing());
        let stands = (Want::default(), here);
        self.does = fits
            .chain([stands])
            .min_by(|a, b| harm(a.0, a.1).total_cmp(&harm(b.0, b.1)))
            .map_or(Want::default(), |it| it.0);
        if self.does != Want::default() {
            self.stuck = 0.;
        } else if self.stuck > PONDERS {
            self.stuck = 0.;
            let ways = all().filter_map(|first| {
                let to = horse.fits(first, EACH, &room)?;
                let next = all().filter_map(|want| {
                    let end = horse.fits_from(to, want, EACH, &room)?;
                    Some((harm(want, end), want))
                });
                let (harm, then) = next.min_by(|a, b| a.0.total_cmp(&b.0))?;
                Some((harm, [(then, EACH), (first, EACH)]))
            });
            let best = ways.min_by(|a, b| a.0.total_cmp(&b.0));
            if let Some((_, way)) = best.filter(|it| it.0 < harm(self.does, here) - WORTH) {
                self.out = way.to_vec();
                self.does = way[1].0;
            }
        }
        self.does
    }

    /// Where his hand has the rope, and how it lies there.
    pub fn hand(&self, frame: &Frame, halter: Vec3) -> Hand {
        let turn = frame.facing.unwrap_or_default();
        let own = frame.root + turn * HAND;
        let far = ((own.distance(halter) - 0.9) / 0.9).clamp(0., 1.);
        let at = own + (halter - own).normalize_or_zero() * (DRAWN * far);
        let along = ((halter - at).normalize_or_zero() * 0.6 + Vec3::Z * 0.7).normalize();
        Hand {
            at,
            along,
            palm: turn * Vec3::new(1., 0.15, 0.1),
            elbow: ELBOW,
            grip: Grip::Shaft,
            share: self.grasp * self.grasp * (3. - 2. * self.grasp),
        }
    }

    /// The rope between the halter and his hand.
    pub fn swings(&mut self, ends: [Vec3; 2], ground: impl Fn(Vec2) -> f32, dt: f32) {
        (self.rope.get_or_insert_with(|| Rope::new(ends))).step(ends, ground, dt);
    }

    pub fn rope(&self) -> Option<&Rope> {
        self.rope.as_ref()
    }
}
