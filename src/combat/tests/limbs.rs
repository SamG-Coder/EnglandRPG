//! Cuts straight across each limb of a man who stands still. The sword
//! flies free, so the energy it brings is known exactly.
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
    /// Longest that one injury took to work out, in milliseconds.
    slowest: f32,
}

/// Bind-space middle of the bone that these joints carry at one height.
fn middle(man: &Fighter, site: Site, joints: &[usize], z: f32) -> (Vec3, usize) {
    let (mut sum, mut n, mut first) = (Vec3::ZERO, 0., joints[0]);
    for i in -64..64 {
        for k in -40..40 {
            let p = Vec3::new(i as f32 + 0.5, k as f32 + 0.5, 0.) * 0.008 + Vec3::Z * z;
            if p.x * site.side() < 0. {
                continue;
            }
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

/// `way` is the bind-space direction in which the edge travels.
fn chop(man: &mut Fighter, site: Site, joints: &[usize], z: f32, tip: f32, way: Vec3) -> Chop {
    man.anatomy.heal();
    let frame = man.last.clone().unwrap();
    let (centre, joint) = middle(man, site, joints, z);
    let place = frame.joint(joint);
    // The point ends just past the limb and spares the one beside it.
    let across = if way.x == 0. && site.side() != 0. {
        Vec3::X * -site.side()
    } else {
        way.cross(Vec3::Z)
    };
    let spine = place.rotation * across;
    let edge = place.rotation * way;
    let rotation = Quat::from_mat3(&Mat3::from_cols(edge, spine.cross(edge), spine));
    // Struck well out on the blade by a hand that moves as well.
    let start = place.point(centre) - spine * 0.60 - edge * 0.16;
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
    let mut slowest = 0f32;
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
            let before = std::time::Instant::now();
            response.hit(hit, &man.anatomy);
            slowest = slowest.max(before.elapsed().as_secs_f32() * 1e3);
        }
    }
    Chop {
        brought,
        spent: brought - body.joules(),
        limb: response.limbs[site.index()],
        slowest,
    }
}

/// Site, the joints whose flesh a blade meets there and the height.
fn places(h: f32) -> [(Site, Vec<usize>, f32); 7] {
    let palm = [16].into_iter().chain(36..51).collect();
    [
        (Site::Hand(1), palm, 0.794 + 0.478 * h),
        (Site::Forearm(1), vec![15, 16], 0.985 + 0.576 * h),
        (Site::Arm(1), vec![14], 1.245 + 0.80 * h),
        (Site::Shin(1), vec![18, 19], 0.275 + 0.2 * h),
        (Site::Thigh(1), vec![17, 0], 0.66 + 0.55 * h),
        (Site::Thigh(0), vec![9, 0], 0.72 + 0.58 * h),
        (Site::Neck, vec![3, 2, 4], 1.47 + 0.956 * h),
    ]
}

/// A man standing at the origin, as both of them.
fn standing() -> Duel {
    let (mut duel, floor) = fitted();
    let frame = Locomotion::new(Vec3::ZERO, 0.)
        .step(&duel.fighters[0].walk, Vec3::ZERO, 0., |_| 0.)
        .frame;
    duel.step(&floor, frame, Vec3::Z * EYE, 0.);
    duel
}

/// Open everything within one cell of a slanting plane, up to `reach`
/// metres past the middle of the bone along `way`.
fn part(
    man: &mut Fighter,
    (site, joints, z): &(Site, Vec<usize>, f32),
    way: Vec3,
    slant: f32,
    reach: f32,
) {
    man.anatomy.heal();
    let (centre, _) = middle(man, *site, joints, *z);
    for i in -64..64 {
        for k in -40..40 {
            let flat = Vec3::new(i as f32 + 0.5, k as f32 + 0.5, 0.) * 0.008;
            let along = (flat - centre).dot(way);
            if along > reach || flat.x * site.side() < 0. {
                continue;
            }
            for up in [-0.008, 0., 0.008] {
                let p = flat + Vec3::Z * (z + slant * along + up);
                for &j in joints {
                    if let Some((cell, _)) = man.anatomy.cell(p, j) {
                        man.anatomy.part(cell);
                    }
                }
            }
        }
    }
}

/// A limb hangs on until nothing holds it, whichever side was cut.
#[test]
#[ignore = "two fitted adult residents and their local anatomy fields"]
fn fitted_half_a_limb_still_holds() {
    let mut duel = standing();
    for man in &mut duel.fighters {
        for place in places(man.walk.stature) {
            let (site, z) = (place.0, place.2);
            for way in [Vec3::Y, Vec3::NEG_Y, Vec3::X, Vec3::NEG_X] {
                for slant in [-0.4, 0., 0.4] {
                    let mut worst = [Limb::default(); 2];
                    for (limb, reach) in worst.iter_mut().zip([0.004, 1.]) {
                        part(man, &place, way, slant, reach);
                        limb.cut(site, z, &man.anatomy);
                    }
                    let [half, whole] = worst;
                    let text = format!("{site:?} from {:?} at {slant}: {half:?} {whole:?}", -way);
                    assert!(!half.off && (0.1..0.9).contains(&half.muscle), "{text}");
                    assert!((0.2..=0.9).contains(&half.bone), "{text}");
                    // A slanting cut across the hand may leave the thumb.
                    let thumb = matches!(site, Site::Hand(_)) && slant != 0.;
                    let most = if thumb { 0.75 } else { 0.85 };
                    assert!(whole.bone > most && whole.muscle > most, "{text}");
                    assert!(whole.off || thumb, "{text}");
                }
            }
        }
    }
}

/// The top of the shoulder and the fingertips are not the whole limb.
#[test]
#[ignore = "two fitted adult residents and their local anatomy fields"]
fn fitted_losing_the_end_of_a_bone_breaks_nothing() {
    let mut duel = standing();
    for man in &mut duel.fighters {
        let fingers = (36..51).collect::<Vec<_>>();
        let top = man.anatomy.span(&[14])[1];
        let tips = man.anatomy.span(&fingers)[0];
        for place in [
            (Site::Arm(1), vec![14], top),
            (Site::Hand(1), fingers, tips),
        ] {
            part(man, &place, Vec3::Y, 0., 1.);
            let mut limb = Limb::default();
            limb.cut(place.0, place.2, &man.anatomy);
            println!("{} cut off at {:.3}: {limb:?}", place.0.name(), place.2);
            assert!(!limb.broken() && !limb.off);
        }
    }
}

/// Each finger that is lost loosens his grip, and nothing else.
#[test]
#[ignore = "two fitted adult residents and their local anatomy fields"]
fn fitted_cut_fingers_loosen_the_grip() {
    let mut duel = standing();
    for man in &mut duel.fighters {
        man.anatomy.heal();
        let z = 0.709 + 0.478 * man.walk.stature;
        let mut last = 1.;
        // From the forefinger to the little one.
        for finger in [30, 27, 24, 21] {
            for i in -64..0 {
                for k in -40..40 {
                    for up in -2..=2 {
                        let p = Vec3::new(i as f32 + 0.5, k as f32 + 0.5, up as f32) * 0.008;
                        for joint in finger..finger + 3 {
                            if let Some((cell, _)) = man.anatomy.cell(p + Vec3::Z * z, joint) {
                                man.anatomy.part(cell);
                            }
                        }
                    }
                }
            }
            let mut response = Response::default();
            let hand = &mut response.limbs[Site::Hand(0).index()];
            hand.cut(Site::Hand(0), z, &man.anatomy);
            let hand = *hand;
            println!("{finger}: {hand:?} leaves a grip of {:.2}", response.grip());
            assert!(response.grip() < last - 0.05);
            assert_eq!(response.arm(), [1.; 7]);
            last = response.grip();
        }
        assert!(last < 0.08);
    }
}

#[test]
#[ignore = "two fitted adult residents and their local anatomy fields"]
fn fitted_limbs() {
    let mut duel = standing();
    for man in &mut duel.fighters {
        for ((site, joints, z), way) in places(man.walk.stature)
            .into_iter()
            .flat_map(|p| [Vec3::Y, Vec3::NEG_Y, Vec3::X, Vec3::NEG_X].map(|w| (p.clone(), w)))
        {
            // Nothing swings outwards from between his legs.
            if way.x * site.side() > 0. {
                continue;
            }
            // One sound cut takes off a forearm. It only goes into the rest.
            let comes_off = matches!(site, Site::Forearm(_));
            let side = ["behind", "beside", "front"][(way.y + 1.) as usize];
            print!("{:>8} {side:>6} ", site.name());
            let (mut last, mut slowest) = (Limb::default(), 0f32);
            for tip in [8., 11., 14., 17., 20., 24., 30.] {
                let c = chop(man, site, &joints, z, tip, way);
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
                // A light blow may slide round to where muscle lies near the
                // skin, and a harder one go straight into fat, or spend
                // itself in muscle before it comes to the bone.
                assert!(
                    c.limb.bone >= last.bone - 0.12 && c.limb.muscle >= last.muscle - 0.12,
                    "a harder cut did less"
                );
                if tip == 8. {
                    // The edge of a hand is thin.
                    let most = if matches!(site, Site::Hand(_)) {
                        0.3
                    } else {
                        0.15
                    };
                    assert!(c.limb.bone < most && c.limb.muscle < 0.3);
                } else if tip == 20. && !comes_off {
                    assert!(!c.limb.off || matches!(site, Site::Arm(_)));
                } else if tip == 24. && comes_off {
                    assert!(c.limb.off);
                }
                last = c.limb;
                slowest = slowest.max(c.slowest);
            }
            println!("| {slowest:.2} ms at most");
        }
    }
}
