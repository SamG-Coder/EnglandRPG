//! A blade that turns mirrors something else at once, so its old reflection
//! has to go. At rest it needs its whole history, or it would sparkle.
use super::*;
use crate::{motion::Track, nvidia::layers::Layer, scene::Vertex};
use glam::Vec3;

const SIDE: u32 = 48;

/// A honed plate one metre in front of the lens, lit from behind the lens.
fn plate() -> Result<Scene> {
    let mut vertices = Vec::new();
    let mut quad = |center: Vec3, u: Vec3, v: Vec3, finish: [f32; 2], lamp: f32| {
        for p in [
            center - u - v,
            center + u - v,
            center + u + v,
            center - u + v,
        ] {
            vertices.push(Vertex {
                position: p.extend(finish[0]),
                normal: u.cross(v).normalize().extend(finish[1]),
                color: Vec3::splat(0.5).extend(lamp),
                uv: Vec4::new(0., 0., -1., 0.),
            });
        }
    };
    let lamp = [
        Vec3::new(0., -2., 0.9),
        0.8 * Vec3::X,
        -0.5 * Vec3::Z,
        Vec3::ONE,
    ];
    quad(Vec3::ZERO, 0.3 * Vec3::X, 0.3 * Vec3::Z, [0.3, 0.6], 0.);
    quad(lamp[0], lamp[1], lamp[2], [1., 0.], 1.);
    // Swords need two men to carry them. A drop moves by the same rules.
    let mut steel = Part::new("plate", 0, 2, Kind::Droplet);
    steel.layer = Some(Layer::Metal);
    let camera = Camera::new(-Vec3::Y, Vec3::ZERO, 20.)?;
    let light = lamp.map(|v| v.extend(0.));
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
        aim: Vec3::ZERO,
        track: Track::inspection(camera, Vec3::ZERO, light),
        parts: vec![steel, Part::new("lamp", 2, 2, Kind::Emitter)],
        wind: Vec::new(),
        light,
        fill: None,
        fires: Vec::new(),
        portal: None,
        site: None,
        vertices,
        indices: vec![0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7],
        maps: vec![0],
    };
    scene.validate()?;
    Ok(scene)
}

/// Frames of old reflection in the middle of the plate after it turned
/// steadily about `axis`, by so many degrees a frame, until it faces the lens.
/// A fast turn gets nine frames, so that it never shows its edge.
fn memory(r: &mut Renderer, mut pose: Pose, axis: Vec3, degrees: f32) -> Result<f32> {
    r.reset_history();
    for i in (0..if degrees > 1. { 9 } else { 40 }).rev() {
        pose.transforms[0] = Mat4::from_axis_angle(axis, (degrees * i as f32).to_radians());
        r.set_pose(pose.clone());
        r.render(1, true, None)?;
    }
    let past = r.film.past.as_ref().context("a film without a past")?;
    let newest = &past.histories[(r.frame_index as usize - 1) & 1];
    let records: Vec<[UVec4; 5]> = read_field(&r.g, &mut r.q, newest)?;
    let middle = SIDE / 2 - 4..SIDE / 2 + 4;
    let lengths = middle.clone().flat_map(|y| {
        let records = &records;
        middle.clone().map(move |x| {
            let packed = records[(y * SIDE + x) as usize][1].z >> 16;
            f32::from_bits((packed << 13) + 0x3800_0000)
        })
    });
    Ok(lengths.sum::<f32>() / 64.)
}

#[test]
#[ignore = "requires Vulkan ray queries and validation"]
fn turning_steel_drops_its_old_reflection_gpu() -> Result<()> {
    let device = Gpu::new(None, true, "")?;
    let mut options = crate::Options::parse(["steel".to_string()].into_iter())?;
    options.settings.temporal = true;
    options.settings.dlss = crate::dlss::Mode::REFERENCE;
    let scene = plate()?;
    let mut r = Renderer::new(&device, &scene, SIDE, SIDE, options.settings)?;
    let pose = scene.pose(Time::default())?;
    let mut kept = |axis, degrees| memory(&mut r, pose.clone(), axis, degrees);
    let [still, sway, cut] = [0., 0.1, 4.].map(|degrees| kept(Vec3::Z, degrees));
    let spin = kept(Vec3::Y, 4.);
    let kept = [still?, sway?, cut?, spin?];
    eprintln!("frames kept at rest, swaying, cutting and turning in its own plane: {kept:.1?}");
    assert!(
        kept[0] > 20. && kept[1] > 20.,
        "the history of a resting blade got lost"
    );
    assert!(kept[2] < 1.2, "a cut keeps an old reflection");
    // Its mirror image stays where it is, so all nine frames still fit.
    assert!(kept[3] > 6., "only the mirrored direction counts");
    drop(r);
    drop(device);
    assert_eq!(crate::gpu::validation_errors(), 0);
    Ok(())
}
