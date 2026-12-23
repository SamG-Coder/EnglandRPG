//! The same free blade against bare flesh and against what covers it. It
//! brings a known energy, so what comes through can be read off.
use super::super::{
    armour::{Cover, Suit},
    cut::{self, Contact},
    response::{Response, Site},
    sword::Body,
    wound::Hit,
};
use super::*;
use glam::Mat3;

const NOTHING: Cover = 0;
const AKETON: Cover = 1;
const MAIL: Cover = 2 | AKETON;
const HELMET: Cover = 16;

/// Where a blade is sent: the joints it may meet, a place on the axis of the
/// limb in the bind pose, and which way the limb runs.
struct Aim {
    joints: &'static [usize],
    middle: Vec3,
}

/// His left forearm, a hand below the elbow, and his brow.
const FOREARM: Aim = Aim {
    joints: &[14, 15, 16],
    middle: Vec3::new(0.232, -0.012, 1.00),
};
const BROW: Aim = Aim {
    joints: &[4],
    middle: Vec3::new(0., 0., 1.60),
};

struct Blow {
    brought: f32,
    hits: Vec<Hit>,
    response: Response,
}

impl Blow {
    fn felt(&self) -> f32 {
        self.hits.iter().map(|h| h.joules).sum()
    }

    fn depth(&self) -> f32 {
        self.hits.iter().map(|h| h.depth).fold(0., f32::max)
    }

    fn cuts(&self) -> bool {
        self.hits.iter().any(|h| h.cuts())
    }
}

/// Cut from the front, `speed` metres a second at the point.
fn cut(man: &mut Fighter, aim: &Aim, speed: f32) -> Blow {
    let frame = man.last.clone().unwrap();
    let place = frame.joint(aim.joints[0]);
    let (edge, spine) = (place.rotation * Vec3::Y, place.rotation * Vec3::X);
    let hand = 0.4 * speed;
    let spin = spine.cross(edge) * ((speed - hand) / 0.746);
    let start = Rigid {
        rotation: Quat::from_mat3(&Mat3::from_cols(edge, spine.cross(edge), spine)),
        offset: place.point(aim.middle) - spine * 0.56 - edge * 0.20,
    };
    let body = Body::thrown(<&Make>::default(), start, edge * hand, spin);
    strike(man, aim, body, &frame)
}

fn strike(man: &mut Fighter, aim: &Aim, mut body: Body, frame: &Frame) -> Blow {
    let brought = body.joules();
    let mut contact = Contact::default();
    let mut near = vec![];
    let mut hits = vec![];
    let mut response = Response::default();
    for _ in 0..24 {
        let now = body.blade();
        let next = |p: Vec3| p + body.velocity_at(p - body.position) * STEP;
        let ahead = Blade {
            base: next(now.base),
            tip: next(now.tip),
            ..now
        };
        let travel = cut::reach(&man.anatomy, [now, ahead], [frame; 2], &mut near);
        near.retain(|n| aim.joints.contains(&n.joint()));
        let parts = cut::parts(travel);
        let h = STEP / parts as f32;
        for i in 0..parts {
            body.fly(h);
            let t = (i + 1) as f32 / parts as f32;
            contact.press(&mut body, &mut man.anatomy, &near, t, STEP, h, false);
        }
        for hit in contact.finish() {
            response.hit(hit, &man.anatomy);
            hits.push(hit);
        }
    }
    Blow {
        brought,
        hits,
        response,
    }
}

/// A man who stands at the origin. His contact surface lies this far outside
/// the skin, and `over` tells what he wears at a place.
fn man(out: f32, over: impl Fn(Vec3) -> Cover) -> Fighter {
    let walk = Arc::new(crate::people::tests::level(0.));
    let frame = Locomotion::new(Vec3::ZERO, 0.)
        .step(&walk, Vec3::ZERO, 0., |_| 0.)
        .frame;
    let mut man = Fighter::new(walk.clone(), anatomy::tests::dressed(&walk, out, over));
    man.last = Some(frame);
    man
}

#[test]
fn a_cut_that_opens_a_bare_arm_leaves_no_wound_under_mail() {
    let bare = cut(&mut man(0.013, |_| NOTHING), &FOREARM, 14.);
    assert!(bare.cuts() && bare.depth() > 0.02 && bare.response.flow > 0.);
    let mailed = cut(&mut man(0.028, |_| MAIL), &FOREARM, 14.);
    println!(
        "{:.0} J: bare {:.1} J and {:.0} mm deep, mail {:.1} J felt",
        bare.brought,
        bare.felt(),
        1e3 * bare.depth(),
        mailed.felt()
    );
    assert!(!mailed.cuts() && mailed.response.flow == 0. && mailed.response.wounds == 0);
    // It is no wall. A good part of the blow still arrives as a bruise.
    assert!(mailed.felt() > 0.4 * bare.felt() && mailed.felt() < mailed.brought);
    assert!(mailed.response.shock > 0.);
    assert!(mailed.hits[0].held == MAIL);
    let arm = &mailed.response.limbs[Site::Forearm(1).index()];
    assert!(!arm.off && arm.muscle == 0.);
}

#[test]
fn each_item_of_an_outfit_is_known_as_its_piece() {
    let items = serde_json::json!([
        {"slot": "body"},
        {"slot": "aketon"},
        {"slot": "cote", "worn": false},
        {"slot": "mail", "worn": false},
        {"slot": "helmet", "worn": true},
    ]);
    let mut suit = Suit::of(items.as_array().unwrap());
    assert_eq!(suit.items, [0, 1, 0, 2, 16]);
    assert_eq!((suit.dress, suit.worn), (0b1_0011, AKETON | HELMET));
    suit.put_on(0b0_1010);
    assert_eq!(suit.worn, MAIL);
    assert!(suit.any() && !Suit::of(&[]).any());
}

#[test]
fn mail_that_he_has_taken_off_stops_nothing() {
    let mut other = man(0.028, |_| MAIL);
    other.anatomy.put_on(1);
    assert!(cut(&mut other, &FOREARM, 14.).hits[0].held == AKETON);
    let mut bare = man(0.028, |_| MAIL);
    bare.anatomy.put_on(0);
    let blow = cut(&mut bare, &FOREARM, 14.);
    assert!(blow.cuts() && blow.hits[0].held == NOTHING);
}

#[test]
fn a_blade_that_finds_the_end_of_the_sleeve_cuts() {
    let sleeve = |p: Vec3| if p.z > 1.05 { MAIL } else { NOTHING };
    let below = cut(&mut man(0.013, sleeve), &FOREARM, 14.);
    let bare = cut(&mut man(0.013, |_| NOTHING), &FOREARM, 14.);
    assert_eq!(below.depth(), bare.depth());
    assert_eq!(below.response.flow, bare.response.flow);
}

#[test]
fn a_helmet_turns_a_blow_that_would_open_the_skull() {
    let bare = cut(&mut man(0.013, |_| NOTHING), &BROW, 16.);
    let safe = cut(&mut man(0.024, |_| HELMET), &BROW, 16.);
    println!(
        "{:.0} J: bare head {:.1} J, under the helmet {:.1} J",
        bare.brought,
        bare.felt(),
        safe.felt()
    );
    assert!(bare.cuts() && !safe.cuts());
    assert!(safe.felt() < 0.25 * bare.felt());
}
