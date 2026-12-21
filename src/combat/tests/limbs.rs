//! One clean cut straight across each limb of a man who stands still. The
//! sword flies free, so the energy it brings is known exactly.
use super::super::{
    cut::{self, Contact},
    response::{Limb, Response, Site},
    sword::Body,
};
use super::*;
use glam::{Mat3, Quat};

struct Chop {
    /// Joules brought and joules left in the body.
    brought: f32,
    spent: f32,
    limb: Limb,
}

/// Bind-space middle of what these joints carry at one height.
fn middle(man: &Fighter, joints: &[usize], z: f32) -> (Vec3, usize) {
    let (mut sum, mut n, mut first) = (Vec3::ZERO, 0., joints[0]);
    for i in -64..64 {
        for k in -40..40 {
            let p = Vec3::new(i as f32 + 0.5, k as f32 + 0.5, 0.) * 0.008 + Vec3::Z * z;
            for &j in joints {
                if let Some((_, layers)) = man.anatomy.cell(p, j)
                    && layers & anatomy::BONE != 0
                {
                    (sum, n, first) = (sum + p, n + 1., j);
                }
            }
        }
    }
    assert!(n > 0., "no bone at {z}");
    (sum / n, first)
}

fn chop(man: &mut Fighter, site: Site, joints: &[usize], z: f32, tip: f32) -> Chop {
    man.anatomy.heal();
    let frame = man.last.clone().unwrap();
    let (centre, joint) = middle(man, joints, z);
    let place = frame.joint(joint);
    // The blade lies across the limb and travels from front to back.
    let spine = place.rotation * Vec3::X;
    let edge = place.rotation * Vec3::Y;
    let rotation = Quat::from_mat3(&Mat3::from_cols(edge, spine.cross(edge), spine));
    // Struck half a metre from the guard by a hand that moves as well.
    let start = place.point(centre) - spine * 0.55 - edge * 0.16;
    let hand = 0.4 * tip;
    let spin = spine.cross(edge) * ((tip - hand) / 0.746);
    let place = Rigid {
        rotation,
        offset: start,
    };
    let mut body = Body::thrown(place, edge * hand, spin);
    let brought = body.joules();
    let mut contact = Contact::default();
    let mut response = Response::default();
    let mut near = vec![];
    for _ in 0..24 {
        let now = Blade::at(body.matrix());
        let next = |p: Vec3| p + body.velocity_at(p - body.position) * STEP;
        let ahead = Blade {
            base: next(now.base),
            tip: next(now.tip),
            ..now
        };
        let travel = cut::reach(&man.anatomy, [now, ahead], [&frame; 2], &mut near);
        near.retain(|n| joints.contains(&n.joint()));
        let parts = cut::parts(travel);
        let h = STEP / parts as f32;
        for i in 0..parts {
            body.fly(h);
            let t = (i + 1) as f32 / parts as f32;
            contact.press(&mut body, &mut man.anatomy, &near, t, STEP, h, false);
        }
        for hit in contact.finish() {
            response.hit(hit, &man.anatomy);
        }
    }
    Chop {
        brought,
        spent: brought - body.joules(),
        limb: response.limbs[site.index()],
    }
}

#[test]
#[ignore = "two fitted adult residents and their local anatomy fields"]
fn fitted_limbs() {
    let (mut duel, floor) = fitted();
    let frame = Locomotion::new(Vec3::ZERO, 0.)
        .step(&duel.fighters[0].walk, Vec3::ZERO, 0., |_| 0.)
        .frame;
    duel.step(&floor, frame, Vec3::Z * EYE, 0.);
    for man in &mut duel.fighters {
        let h = man.walk.stature;
        // Whether one sound cut takes the part off or only goes into it.
        for (site, joints, z, comes_off) in [
            (Site::Forearm(1), vec![15, 16], 0.985 + 0.576 * h, true),
            (Site::Arm(1), vec![14], 1.245 + 0.80 * h, false),
            (Site::Shin(1), vec![18, 19], 0.275 + 0.2 * h, false),
            (Site::Thigh(1), vec![17], 0.66 + 0.55 * h, false),
            (Site::Neck, vec![3], 1.47 + 0.956 * h, false),
        ] {
            print!("{:>8} ", site.name());
            let mut last = Limb::default();
            for tip in [8., 11., 14., 17., 20., 24., 30.] {
                let c = chop(man, site, &joints, z, tip);
                let word = if c.limb.off {
                    "OFF"
                } else if c.limb.broken() {
                    "brk"
                } else {
                    ""
                };
                print!(
                    "| {:4.0}/{:3.0} J b{:.2} m{:.2} {word:3} ",
                    c.spent, c.brought, c.limb.bone, c.limb.muscle
                );
                assert!(
                    c.limb.bone >= last.bone - 0.08 && c.limb.muscle >= last.muscle - 0.08,
                    "a harder cut did less"
                );
                if tip == 8. {
                    assert!(c.limb.bone < 0.05 && c.limb.muscle < 0.3);
                } else if tip == 20. && !comes_off {
                    assert!(!c.limb.off || matches!(site, Site::Arm(_)));
                } else if tip == 24. && comes_off {
                    assert!(c.limb.off);
                }
                last = c.limb;
            }
            println!();
        }
    }
}
