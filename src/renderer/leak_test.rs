//! A fully enclosed room has exactly zero radiance at every bounce.
//! The outside control must still see daylight. Rotate the whole shell
//! away from the world axes and exercise both sides of the haze threshold.
use super::*;
use crate::{
    motion::Track,
    scene::Vertex,
    site::{Interior, Site},
};
use glam::{Quat, Vec3};

fn chamber(center: Vec3) -> Result<Scene> {
    let mut vertices = Vec::new();
    let mut indices = Vec::new();
    let mut quad = |p: Vec3, u: Vec3, v: Vec3, lamp: f32| {
        let start = vertices.len() as u32;
        let normal = u.cross(v).normalize().extend(0.025);
        for point in [p - u - v, p + u - v, p + u + v, p - u + v] {
            vertices.push(Vertex {
                position: point.extend(0.72),
                normal,
                color: Vec3::splat(0.55).extend(lamp),
                uv: Vec4::new(0., 0., -1., 0.),
            });
        }
        indices.extend([0, 1, 2, 0, 2, 3].map(|i| start + i));
    };
    let angle = 0.32;
    let turn = Quat::from_rotation_z(angle);
    let half = Vec3::new(24., 6., 4.);
    let [x, y, z] = [Vec3::X * half.x, Vec3::Y * half.y, Vec3::Z * half.z];
    for (axis, u, v) in [(x, y, z), (y, z, x), (z, x, y)] {
        quad(-axis, u, v, 0.);
        quad(axis, v, u, 0.);
    }
    let light = [
        Vec3::new(1536., -2048., 2048.),
        Vec3::new(20., 15., 0.),
        Vec3::new(9., -12., -18.75),
        Vec3::new(18000., 15250., 12000.),
    ];
    quad(light[0], light[1], light[2], 1.);
    // Transform identical local corners in the same order on every face.
    for v in &mut vertices[..24] {
        v.position = (center + turn * v.position.truncate()).extend(v.position.w);
        v.normal = (turn * v.normal.truncate()).extend(v.normal.w);
    }
    let light = light.map(|v| v.extend(0.));
    let aim = center + turn * x;
    let camera = Camera::new(center, aim, 81.)?;
    let scene = Scene {
        actors: Vec::new(),
        layers: Default::default(),
        objects: vec![],
        rooms: vec![],
        store: 0..0,
        landscape: None,
        hair: None,
        crowd: None,
        camera,
        aim,
        track: Track::inspection(camera, aim, light),
        parts: vec![
            Part::new("Room", 0, 12, Kind::Static),
            Part::new("Sun", 12, 2, Kind::Emitter),
        ],
        wind: Vec::new(),
        light,
        fill: None,
        fires: Vec::new(),
        portal: None,
        site: Some(Site {
            first: Default::default(),
            place: Default::default(),
            lower: [-1., -1.],
            pitch: 2.,
            shape: [2, 2],
            height_mm: vec![0; 4],
            barriers: vec![],
            plants: vec![],
            patches: Default::default(),
            solids: Default::default(),
            doors: vec![],
            lofts: vec![],
            looks: Default::default(),
            instances: vec![],
            trough: None,
            gate: None,
            fires: vec![],
            interiors: vec![Interior {
                center: center.into(),
                half: half.into(),
                angle,
                stops: 6.,
                ends: [0.; 2],
                openings: vec![],
            }],
            smokes: vec![],
            clay: [0.; 4],
            stands: [0.; 3],
            clear: 0.,
            glare: 0.,
            lamps: vec![],
            seats: vec![],
            waters: vec![],
            deep: vec![],
            open: false,
            streets: vec![],
            pond: None,
        }),
        vertices,
        indices,
        maps: vec![0],
    };
    scene.validate()?;
    Ok(scene)
}

#[test]
fn chamber_is_closed_along_each_axis() -> Result<()> {
    let scene = chamber(Vec3::new(-50., 128., 5.))?;
    let center = scene.camera.eye;
    let room = &scene.site.as_ref().unwrap().interiors[0];
    assert_eq!(room.margin(center), 4.);
    for face in scene.vertices[..24].chunks_exact(4) {
        for corner in face {
            let p = corner.position.truncate();
            assert!(room.margin(p).abs() < 0.00004);
            let count = scene.vertices[..24]
                .iter()
                .filter(|v| v.position.truncate() == p)
                .count();
            assert_eq!(count, 3);
        }
        assert!(
            face[0]
                .normal
                .truncate()
                .dot(center - face[0].position.truncate())
                > 0.
        );
    }
    Ok(())
}

#[test]
#[ignore = "needs ray queries, Vulkan validation and DLSS Quality"]
fn no_sky_in_sealed_room_during_turn() -> Result<()> {
    let opts = crate::Options::parse(
        ["room", "--view", "--depth", "8"]
            .into_iter()
            .map(str::to_string),
    )?;
    let gpu = Gpu::new(None, true, &opts.adapter)?;
    for (center, corner) in [
        (Vec3::new(-50., 128., 5.), false),
        (Vec3::ZERO, false),
        (Vec3::new(3141.25, -2608.625, 134.), false),
        (Vec3::new(-217.75, 612.25, -21.5), true),
    ] {
        let mut scene = chamber(center)?;
        let room = &mut scene.site.as_mut().unwrap().interiors[0];
        let turn = Quat::from_rotation_z(room.angle);
        if corner {
            // Aim the aperture and floor samplers at a closed wall. The
            // target must never inject light or bypass the real occluder.
            let p = center + turn * Vec3::new(0., -6., -2.5);
            let axis = turn * Vec3::X;
            room.openings.push([p.x, p.y, p.z, axis.x, axis.y, 1.5]);
            assert!(room.sun_footprint(scene.light[0].truncate().normalize())[0].w > 0.);
        }
        let mut r = Renderer::new(&gpu, &scene, 960, 600, opts.settings)?;
        let mut pose = scene.pose(Time::default())?;
        let base = pose.camera;
        // A bright pre-roll also checks the history reset on entry.
        pose.camera.eye.z += 8.;
        pose.camera.forward = Vec3::Z.lerp(Vec3::X, 0.75).normalize();
        r.set_pose(pose.clone());
        r.render(1, true, None)?;
        assert!(r.preview_bytes()?.chunks_exact(4).any(|c| c[1] > 100));
        r.cut();
        for k in 0..=96 {
            let angle = std::f32::consts::TAU * (k as f32 / 24.);
            pose.camera.eye = if corner {
                center
                    + turn * Vec3::new(23.94 + 0.03 * angle.sin(), -5.94 + 0.03 * angle.cos(), 3.91)
            } else {
                base.eye + Vec3::new(2. * angle.sin(), 0.5 * angle.cos(), 0.)
            };
            let tilt = if k <= 24 {
                0.
            } else {
                0.57 * (angle * 0.75).cos()
            };
            pose.camera.forward =
                Quat::from_rotation_z(angle) * Quat::from_rotation_y(tilt) * base.forward;
            r.set_pose(pose.clone());
            r.render(1, true, None)?;
            let result = r.capture()?;
            let raw = result.rgb.iter().filter(|s| s[..3] != [0.; 3]).count();
            let display = result.pixels.iter().filter(|p| p[..3] != [0; 3]).count();
            assert_eq!(
                (raw, display),
                (0, 0),
                "nonzero raw or displayed pixels in sealed room at {center:?}, frame {k}"
            );
        }
    }
    Ok(())
}

#[test]
#[ignore = "needs Vulkan validation, ray queries and DLSS Quality"]
fn downpour_stays_outside_the_sealed_shell() -> Result<()> {
    use crate::weather::Weather;
    let opts = crate::Options::parse(
        ["room", "--view", "--depth", "4"]
            .into_iter()
            .map(str::to_string),
    )?;
    let gpu = Gpu::new(None, true, &opts.adapter)?;
    let center = Vec3::new(-51.75, 66.125, -17.);
    let scene = chamber(center)?;
    let turn = Quat::from_rotation_z(scene.site.as_ref().unwrap().interiors[0].angle);
    let mut r = Renderer::new(&gpu, &scene, 960, 600, opts.settings)?;
    let mut pose = scene.pose(Time::default())?;

    // Looking up above the roof, changing only the precipitation clock
    // must move the drops. A disabled rain pass cannot pass this test.
    pose.camera.eye = center + Vec3::Z * 8.;
    pose.camera.forward = Vec3::new(0.7, 0., 0.6).normalize();
    let mut above = |time| -> Result<Vec<u8>> {
        pose.weather = Weather::Downpour.sample(time, true);
        r.reset_history();
        r.set_pose(pose.clone());
        r.render(1, true, None)?;
        r.preview_bytes()
    };
    let a = above(13.)?;
    let b = above(13.04)?;
    let changed = a
        .chunks_exact(4)
        .zip(b.chunks_exact(4))
        .filter(|(x, y)| x[1].abs_diff(y[1]) > 2)
        .count();
    println!("Moving drops above the roof changed {changed} pixels");
    assert!(changed > 120);
    r.cut();
    for i in 0..72 {
        let angle = std::f32::consts::TAU * (i as f32 / 24.);
        pose.weather = Weather::Downpour.sample(13. + i as f32 / 60., i < 48);
        pose.camera.eye = center
            + turn
                * match i / 24 {
                    0 => Vec3::new(2. * angle.sin(), angle.cos(), 0.),
                    1 => Vec3::new(23.945, -5.94, 3.93),
                    _ => Vec3::new(-22.5, 5.965, -3.9),
                };
        pose.camera.forward = turn
            * Quat::from_rotation_z(angle)
            * Quat::from_rotation_y(0.9 * angle.sin())
            * Vec3::X;
        r.set_pose(pose.clone());
        r.render(1, true, None)?;
        let leaks = r
            .preview_bytes()?
            .chunks_exact(4)
            .filter(|p| p[..3] != [0; 3])
            .count();
        if leaks > 0 {
            let raw = r
                .capture()?
                .rgb
                .iter()
                .filter(|pixel| pixel[..3] != [0.; 3])
                .count();
            println!("{raw} nonzero raw transport pixels, {leaks} on display");
        }
        assert_eq!(
            leaks, 0,
            "frame {i} at {:?} in closed room",
            pose.camera.eye
        );
        if i == 0 {
            // Read the GPU's actual catchments. Both grids must agree at
            // this point, well within the roof and below world zero.
            let data: Vec<Vec4> = read_field(&r.g, &mut r.q, &r.sky.table)?;
            let n = rain::SIDE as usize;
            // The moonlit air comes after them.
            let end = data.len() - (sky::AIR[0] * sky::AIR[1]) as usize;
            let columns = &data[end - rain::CELLS as usize..end];
            assert!(columns.iter().all(|v| v.is_finite()));
            // Behind both lies where the eaves drip.
            for level in columns.chunks_exact(n * n).take(2) {
                let hit = level[n / 2 * n + n / 2];
                assert!((hit.x - (center.z + 4.)).abs() < 0.001, "roof at {hit:?}");
                assert_eq!([hit.y, hit.w], [0.; 2]); // opaque, non-ground roof
                assert!(hit.z > 0. && hit.z < 1., "solid rebound at {hit:?}");
            }
        }
    }
    assert_eq!(crate::gpu::validation_errors(), 0);
    Ok(())
}
