use super::*;
use crate::weather::Weather;
use std::sync::Arc;

fn field() -> Field {
    let mut probes = [Vec4::ZERO; SAMPLES];
    probes[0].x = Layer::Wood as u8 as f32;
    probes[1].x = Layer::Stone as u8 as f32;
    probes[40..].fill(Vec4::new(0., 24., 0., 0.));
    Field::measure(&probes, Sample::default())
}

fn travel(x: f32, dt: f32) -> Travel {
    Travel {
        eye: Vec3::new(x, 0., 1.6),
        ahead: Vec3::Y,
        seconds: dt,
        grounded: true,
        loaded: false,
        timing: Timing::Distance,
    }
}

#[test]
fn planted_feet_replace_distance_events_and_select_the_correct_surface() {
    let mut gait = Gait::default();
    let mut step = |x, contact| {
        gait.advance(
            Travel {
                timing: Timing::Contact(contact),
                ..travel(x, 0.1)
            },
            field(),
        )
    };
    for x in [0., 0.4, 0.8, 1.2] {
        assert!(step(x, None).is_none());
    }
    assert_eq!(step(1.6, Some(1)).unwrap().surface.material, Layer::Stone);
    assert!(step(1.8, None).is_none());
    assert_eq!(step(1.8, Some(0)).unwrap().surface.material, Layer::Wood);
    assert!(step(20., Some(1)).is_none());
}

#[test]
fn cadence_tracks_travel_across_frame_rates_and_changes_feet() {
    let ground = field();
    let walk = |hz: u32, speed: f32, loaded: bool| {
        let mut gait = Gait::default();
        let dt = 1. / hz as f32;
        let mut steps = 0;
        for i in 0..=hz * 10 {
            let motion = Travel {
                loaded,
                ..travel(i as f32 * dt * speed, dt)
            };
            if let Some(hit) = gait.advance(motion, ground) {
                assert_eq!(hit.right, steps % 2 == 1);
                assert_eq!(
                    hit.surface.material,
                    if hit.right { Layer::Stone } else { Layer::Wood }
                );
                assert!((hit.speed - speed).abs() < 0.002);
                assert_eq!(hit.loaded, loaded);
                steps += 1;
            }
        }
        steps
    };
    for hz in [8, 24, 30, 60, 90, 144, 240] {
        assert_eq!(walk(hz, 1.85, false), 23);
        assert_eq!(walk(hz, 4., false), 32);
        assert_eq!(walk(hz, 1.25, true), 19);
    }
}

#[test]
fn no_steps_on_a_cut_turn_pause_vertical_landing_or_flight() {
    let mut gait = Gait::default();
    let ground = field();
    for (x, z, dt, grounded) in [
        (0., 1.6, 0.1, true),
        (1., 1.6, 0.01, true),
        (1., 2.2, 0.12, true),
        (1., 2.2, 0.01, true),
        (1.4, 2.2, 0., true),
        (1.8, 1.6, 0.11, false),
        (1.8, 1.6, 0.11, true),
        (1.8, 1.6, 0.11, true),
    ] {
        let mut motion = travel(x, dt);
        motion.eye.z = z;
        motion.grounded = grounded;
        assert!(gait.advance(motion, ground).is_none());
    }
    assert!(gait.advance(travel(2.1, 0.12), ground).is_some());
}

#[test]
fn rain_contacts_and_openings_come_from_the_world() {
    let mut hits = [Vec4::ZERO; SAMPLES];
    let rain = Weather::Rain.sample(10., true);
    hits[2..40].fill(Vec4::new(Layer::Water as u8 as f32, -1., 1., -0.8));
    hits[40..].fill(Vec4::new(0., 24., 0., 0.));
    let open = Field::measure(&hits, rain);
    assert_eq!(open.rain, rain.rate);
    assert_eq!(open.pond, 1.);
    assert!((open.pond_side + 0.8).abs() < 0.001);
    assert_eq!(open.cover, 0.);
    hits[2..40].fill(Vec4::new(Layer::Leaves as u8 as f32, 2., 0.5, 0.7));
    let trees = Field::measure(&hits, rain);
    assert_eq!(trees.canopy, 1.);
    assert_eq!(trees.cover, 0.);
    hits[2..40].fill(Vec4::new(Layer::Straw as u8 as f32, 2., 0.5, 0.));
    hits[40..].fill(Vec4::new(Layer::Stone as u8 as f32, 3., 0., 0.));
    hits[40] = Vec4::new(0., 24., 1., 0.);
    let house = Field::measure(&hits, rain);
    assert_eq!(house.room, 1.);
    assert_eq!(house.hard, 1.);
    assert!(house.opening > 0.);
    assert_eq!(house.cover, 1.);
    // In a street there are tiles on one side of him, and their eaves drip.
    hits[2..20].fill(Vec4::new(Layer::Ceramic as u8 as f32, 4., 3.5, 0.9));
    hits[20..40].fill(Vec4::new(Layer::Soil as u8 as f32, -1.5, 1.5, 0.));
    hits[64] = Vec4::new(2., 1.6, 1., 0.);
    let street = Field::measure(&hits, rain);
    assert!(street.tiles > 0.5 && street.tiles_side > 0.8 && street.cover < 0.1);
    assert!(street.eaves > 0.5 && street.eaves_side > 0.7 && street.threads > 0.4);
    let after = Field::measure(&hits, Weather::Clearing.sample(10., true));
    assert!(after.rain == 0. && after.eaves > 0.5);
}

#[test]
fn bags_have_eight_real_attacks_and_rain_has_no_silent_seam() {
    let bank = bank::Bank::shared().unwrap();
    for pack in &bank.steps {
        for clip in pack.chunks_exact(bank::SLOT) {
            assert!(clip[..9600].iter().any(|x| x.unsigned_abs() > 1500));
            assert!(
                clip[clip.len() - 480..]
                    .iter()
                    .all(|x| x.unsigned_abs() < 30)
            );
        }
    }
    for bed in &bank.beds {
        assert!(bed.iter().all(|x| x.unsigned_abs() < 32767));
        // Between single drops there is nothing to hear.
        if bed.iter().filter(|x| x.unsigned_abs() > 60).count() * 2 < bed.len() {
            continue;
        }
        for end in [&bed[..2400], &bed[bed.len() - 2400..]] {
            assert!(end.iter().any(|x| x.unsigned_abs() > 150));
        }
    }
}

#[test]
fn smooth_weather_controls_remain_bounded_and_reach_silence() {
    let mut mixer = mix::Mixer::new(44100, None).unwrap();
    let mut f = field();
    let mut update = Update {
        field: f,
        ear: Ear::default(),
        levels: Levels::FULL,
        step: None,
        flame: Flame::default(),
        swish: Swish::default(),
        blow: None,
        hour: 12.,
        mouth: None,
        page: false,
    };
    mixer.update(update);
    for _ in 0..10000 {
        assert_eq!(mixer.sample(), glam::Vec2::ZERO);
    }
    f.rain = 1.;
    f.pond = 1.;
    f.pond_side = -1.;
    update.field = f;
    mixer.update(update);
    let power = |m: &mut mix::Mixer| {
        let mut sum = glam::Vec2::ZERO;
        for _ in 0..44100 {
            let x = m.sample();
            assert!(x.is_finite() && x.abs().max_element() <= 0.971);
            sum += x * x;
        }
        sum
    };
    let left = power(&mut mixer);
    assert!(left.x > left.y * 1.25);
    update.field.pond_side = 1.;
    mixer.update(update);
    let right = power(&mut mixer);
    assert!(right.y > right.x * 1.25);
    update.levels.rain = 0;
    mixer.update(update);
    power(&mut mixer);
    assert!(power(&mut mixer).max_element() < 1e-5);
    update.levels = Levels::FULL;
    for material in Layer::ALL {
        update.step = Some(Footfall {
            surface: Sole {
                material,
                turf: 0.45,
                wet: 1.,
                pool: 1.,
            },
            right: true,
            speed: 4.,
            loaded: true,
        });
        mixer.update(update);
        assert!(power(&mut mixer).max_element() > 0.1);
    }
    // A torch is heard beside all that, and no slider but the last one is
    // for it.
    update.levels.steps = 0;
    update.levels.rain = 0;
    update.step = None;
    mixer.update(update);
    power(&mut mixer);
    assert!(power(&mut mixer).max_element() < 1e-5);
    update.flame = Flame {
        burns: 1.,
        air: 2.,
        ..Flame::default()
    };
    mixer.update(update);
    assert!(power(&mut mixer).min_element() > 0.5);
    // So is a blow, once.
    update.flame = Flame::default();
    let (blow, near, side) = (Blow::Axe, 1., 0.);
    update.blow = Some(Strike { blow, near, side });
    mixer.update(update);
    assert!(power(&mut mixer).min_element() > 0.5);
    update.blow = None;
    mixer.update(update);
    power(&mut mixer);
    assert!(power(&mut mixer).max_element() < 1e-5);
    // Behind a page only the music goes on, and the world comes back after it.
    update.flame = Flame {
        burns: 1.,
        air: 2.,
        ..Flame::default()
    };
    mixer.update(update);
    let world = power(&mut mixer);
    update.page = true;
    mixer.update(update);
    power(&mut mixer);
    assert!(power(&mut mixer).max_element() < 1e-5);
    let tone = |i| if i / 50 % 2 == 0 { 9000 } else { -9000 };
    let piece: Arc<[i16]> = (0..2 * 48_000 * 8).map(tone).collect();
    mixer.music.hears(music::Order::Play(piece, 0.1, true));
    power(&mut mixer);
    assert!(power(&mut mixer).min_element() > 0.5);
    mixer.music.hears(music::Order::Fade(0.1));
    update.page = false;
    mixer.update(update);
    power(&mut mixer);
    assert!(power(&mut mixer).min_element() > 0.5 * world.min_element());
    mixer.quiet();
    power(&mut mixer);
    assert!(power(&mut mixer).max_element() < 1e-6);
}
