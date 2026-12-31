//! Exercise the radiance and transmission fields, including the hemisphere
//! behind the eye. These reads happen only during an explicit GPU test.
use super::*;

const HORIZON: usize = (AIR[0] * AIR[1]) as usize;
const PROJECTED: usize = HORIZON + (DOME[0] * DOME[1]) as usize;

fn form(glass: bool, outdoor: bool, fire: bool, living: bool) -> Form {
    Form {
        map_bias: 0,
        threads: false,
        glass,
        fill: false,
        outdoor,
        fire,
        free_canopy: false,
        portal: false,
        armed: false,
        living,
        people: false,
        broad_water: false,
    }
}

#[test]
fn allocate_all_reachable_passes() {
    use crate::dlss::Mode;
    for outdoor in [true, false] {
        for glass in [true, false] {
            for mode in [Mode::QUALITY, Mode::REFERENCE] {
                use Pass::*;
                let has = |pass: Pass| pass.needed(mode, form(glass, outdoor, false, false));
                let always = [
                    Trace,
                    Reproject,
                    FilterFine,
                    FilterMiddle,
                    FilterWide,
                    Counters,
                ];
                assert!(always.into_iter().all(has));
                assert_eq!(has(Transmission), glass);
                let lit = |pass: Pass| pass.needed(mode, form(glass, outdoor, true, false));
                let fires = [Burn, FireDistribution, FireSamples, FireReach];
                assert!(fires.into_iter().all(|it| !has(it) && lit(it)));
                let sky = [CloudNoise, Air, Clouds, CloudShadow];
                let ground = [Breeze, RainCatch, RainFall, Listen];
                assert!(sky.into_iter().chain(ground).all(|it| has(it) == outdoor));
                let eyes = |lives| Meter.needed(mode, form(glass, outdoor, true, lives));
                assert!(eyes(true) && !eyes(false));
                if mode == Mode::QUALITY {
                    let native = [Resolve, Edges, EdgeSupport, GlassEdges];
                    assert!(native.into_iter().all(|it| !has(it)));
                } else {
                    assert!(has(Resolve) && has(Edges));
                    assert_eq!(has(EdgeSupport), !outdoor);
                    assert_eq!(has(GlassEdges), !outdoor && glass);
                }
            }
        }
    }
}

fn sample(r: &mut Renderer, pose: Pose) -> Result<Vec<Vec4>> {
    r.set_pose(pose);
    r.render(1, true, None)?;
    let mut data = read_field(&r.g, &mut r.q, &r.sky.table)?;
    let atmosphere = PROJECTED + (SHADOW * SHADOW) as usize;
    assert_eq!(data.len(), atmosphere + rain::CELLS as usize + HORIZON);
    data.truncate(atmosphere);
    Ok(data)
}

fn check(data: &[Vec4]) {
    assert_eq!(data.len(), PROJECTED + (SHADOW * SHADOW) as usize);
    assert!(data.iter().all(|v| v.is_finite() && v.min_element() >= 0.));
    let air = &data[..HORIZON];
    assert!(
        air.iter()
            .all(|v| v.w == 1. && v.truncate().min_element() > 0.)
    );
    let sky = &data[HORIZON..PROJECTED];
    assert!(
        sky.iter()
            .all(|v| v.w <= 1. && v.truncate().min_element() > 0.)
    );
    let shade = &data[PROJECTED..];
    assert!(
        shade
            .iter()
            .all(|v| v.x <= 1. && (v.x - (-v.y).exp()).abs() < 1e-5)
    );
    for values in [
        sky.iter().map(|v| v.w).collect::<Vec<_>>(),
        shade.iter().map(|v| v.x).collect(),
    ] {
        let dark = values.iter().filter(|&&v| v < 0.15).count();
        let clear = values.iter().filter(|&&v| v > 0.99).count();
        assert!(dark > values.len() / 40 && clear > values.len() / 40);
        println!(
            "{} clear, {} clouded of {} samples",
            clear,
            dark,
            values.len()
        );
    }
}

fn angular_error(a: &[Vec4], b: &[Vec4]) -> f64 {
    // Compare integrated squared radiance over solid angle. Pole
    // texels occupy very small areas on the sphere.
    let mut error = 0.;
    let mut signal = 0.;
    for row in 0..DOME[1] as usize {
        let line = HORIZON + row * DOME[0] as usize;
        let area = ((row as f64 + 0.5) * std::f64::consts::FRAC_PI_2 / DOME[1] as f64).cos();
        for i in line..line + DOME[0] as usize {
            let v = b[i].truncate().as_dvec3();
            signal += area * v.length_squared();
            error += area * (v - a[i].truncate().as_dvec3()).length_squared();
        }
    }
    (error / signal).sqrt()
}

#[test]
#[ignore = "needs a prepared village, Vulkan validation, NVIDIA NGX and a ray-query adapter"]
fn check_village_daylight() -> Result<()> {
    let name = std::env::var("ENGLANDRPG_SITE")?;
    let args = [
        name.as_str(),
        "--view",
        "--animate",
        "--dlss",
        "quality",
        "--leaf-normals",
        "surface",
        "--micromap",
        "auto",
    ];
    let o = crate::Options::parse(args.into_iter().map(str::to_string))?;
    let mut scene = Scene::load(&o.path)?;
    o.leaf_normals.apply(&mut scene)?;
    let gpu = Gpu::new(None, true, &o.adapter)?;
    let mut r = Renderer::new(&gpu, &scene, 960, 540, o.settings)?;
    assert_eq!(r.mode(), crate::dlss::Mode::QUALITY);
    assert!(
        scene.paired_ground(),
        "missing terrain pair in village export"
    );
    assert_eq!(
        r.place.world.report["terrain_image_bytes"],
        r.place.terrain.allocated_bytes()
    );
    let table_bytes = r.place.world.report["ground_table_bytes"].as_u64().unwrap();
    let omitted = r.place.world.report["terrain_omitted_bytes"]
        .as_u64()
        .unwrap();
    assert_eq!(omitted, u64::from(r.place.world.map_bias) * 4);
    assert_eq!(
        r.place.world.maps.size + omitted,
        size_of_val(scene.maps.as_slice()) as u64
            + r.place.world.report["coverage_table_bytes"]
                .as_u64()
                .unwrap()
            + table_bytes
            + r.place.world.report["surface_table_bytes"]
                .as_u64()
                .unwrap()
    );
    if r.place.terrain.active() {
        assert_eq!(omitted, 96 * 1024 * 1024);
        assert_eq!(r.place.world.ground_source, -1.);
        assert_eq!(table_bytes, 0, "redundant software ground mip table");
    } else {
        assert_eq!(omitted, 0);
        assert!(table_bytes > 0);
        assert_eq!(
            r.place.world.ground_source as usize,
            scene.maps.len().next_multiple_of(16),
            "expected the filtered ground after the source maps"
        );
    }
    let base = scene.pose(Time::default())?;
    let first = sample(&mut r, base.clone())?;
    check(&first);
    let mut turn = base.clone();
    turn.camera.forward = glam::Quat::from_rotation_z(0.28) * turn.camera.forward;
    turn.fire = 2.4;
    assert!(
        sample(&mut r, turn)? == first,
        "a camera turn or hearth clock changed the weather"
    );
    let mut walk = base.clone();
    let mut moving = Vec::new();
    for i in 1..=8 {
        walk.wind = i as f32 / 60.;
        walk.camera.eye.x += 0.045;
        moving = sample(&mut r, walk.clone())?;
        assert_eq!(r.sky.quarter, i % 4);
        assert!(moving[..HORIZON] == first[..HORIZON]);
    }
    assert!(
        sample(&mut r, walk.clone())? == moving,
        "wind pause changed the field"
    );
    r.cut();
    let full = sample(&mut r, walk.clone())?;
    let error = angular_error(&moving, &full);
    println!(
        "Walking sky vs full at same pose, relative radiance L2 {:.4}%",
        100. * error
    );
    assert!(error < 0.015);
    assert!(
        moving[PROJECTED..] == full[PROJECTED..],
        "projected light has temporal lag"
    );
    walk.wind = 91.;
    let gust = sample(&mut r, walk.clone())?;
    check(&gust);
    assert_eq!(r.sky.quarter, 0);
    assert!(
        gust[PROJECTED..] != first[PROJECTED..],
        "stationary cloud shade"
    );
    assert!(angular_error(&gust, &first) > 0.05);
    walk.camera.eye.y += 100.;
    let jump = sample(&mut r, walk.clone())?;
    assert!(
        jump[PROJECTED..] == gust[PROJECTED..],
        "eye motion moved the sun's shadow"
    );
    assert!(angular_error(&jump, &gust) > 0.005);
    let rotation = glam::Quat::from_rotation_x(0.1);
    for axis in &mut walk.light[..3] {
        *axis = (rotation * axis.truncate()).extend(axis.w);
    }
    let different = sample(&mut r, walk)?;
    assert!(
        different[..HORIZON] != jump[..HORIZON],
        "solar elevation ignored"
    );
    assert!(
        different[PROJECTED..] != jump[PROJECTED..],
        "sun did not move cloud shade"
    );
    assert!(
        sample(&mut r, base.clone())? == first,
        "wind rewind failed to restore the original sky"
    );
    super::super::ground_test::compare(&mut r, &scene, base.clone())?;
    super::super::breeze_test::compare(&mut r, &scene, base)?;
    drop(r);
    drop(gpu);
    assert_eq!(crate::gpu::validation_errors(), 0);
    Ok(())
}
