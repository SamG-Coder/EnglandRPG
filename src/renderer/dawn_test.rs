//! Under a sun that stands only some degrees high the flat faces of the
//! ground must not show. The light on a round hump follows the hump, and no
//! face stands in the shadow of the next one.
use super::*;
use crate::{
    motion::{Hour, Track},
    scene::{Vertex, objects::Object},
    site::Site,
};
use glam::{Quat, Vec2, Vec3};

const SIDE: u32 = 240;
/// Metres from one corner to the next, as in the lane, and how much steeper
/// the hump is a metre further on.
const FACE: f32 = 0.125;
const BEND: f32 = 0.4;
/// Degrees of the sun over the horizon. It stands in the east.
const SUN: f32 = 4.;

fn hump(p: Vec2) -> Vec3 {
    p.extend(-0.5 * BEND * p.length_squared())
}

fn upright(p: Vec2) -> Vec3 {
    (BEND * p).extend(1.).normalize()
}

/// The hump as ground of a village, white and without gloss.
fn village() -> Result<Scene> {
    const ROW: u32 = 33;
    let corner = |position: Vec3, normal: Vec3, lamp: f32, uv: Vec4| Vertex {
        position: position.extend(0.9),
        normal: normal.extend(0.),
        color: Vec3::ONE.extend(lamp),
        uv,
    };
    let mut vertices = vec![];
    let mut indices = vec![];
    for y in 0..ROW {
        for x in 0..ROW {
            let p = FACE * (Vec2::new(x as f32, y as f32) - 0.5 * (ROW - 1) as f32);
            vertices.push(corner(hump(p), upright(p), 0., p.extend(0.).extend(-1.)));
            if x + 1 < ROW && y + 1 < ROW {
                let a = y * ROW + x;
                indices.extend([a, a + 1, a + ROW + 1, a, a + ROW + 1, a + ROW]);
            }
        }
    }
    let ground = indices.len() / 3;
    let light = [
        Vec3::new(1536., -2048., 2048.),
        Vec3::new(20., 15., 0.),
        Vec3::new(9., -12., -18.75),
        Vec3::new(18000., 15250., 12000.),
    ];
    let mut quad = |middle: Vec3, u: Vec3, v: Vec3, lamp: f32| {
        let at = vertices.len() as u32;
        let normal = u.cross(v).normalize();
        for p in [-u - v, u - v, u + v, v - u] {
            vertices.push(corner(middle + p, normal, lamp, -Vec4::Z));
        }
        indices.extend([0, 1, 2, 0, 2, 3].map(|i| at + i));
    };
    // Only where things can be put somewhere do the lamps follow the hours.
    // This one lies out of sight under the hump.
    quad(-3. * Vec3::Z, 0.1 * Vec3::X, 0.1 * Vec3::Y, 0.);
    quad(light[0], light[1], light[2], 1.);
    let light = light.map(|v| v.extend(0.));
    let camera = Camera::new(Vec3::new(0., -0.5, 6.), Vec3::ZERO, 20.)?;
    let scene = Scene {
        actors: vec![],
        layers: Default::default(),
        objects: vec![Object {
            name: "slab".into(),
            parts: 1..2,
        }],
        rooms: vec![],
        store: 0..0,
        landscape: None,
        hair: None,
        crowd: None,
        camera,
        aim: Vec3::ZERO,
        track: Track::inspection(camera, Vec3::ZERO, light),
        parts: vec![
            Part::new("Ground | Hump", 0, ground, Kind::Static),
            Part::new("slab", ground, 2, Kind::Object),
            Part::new("Sun", ground + 2, 2, Kind::Emitter),
        ],
        wind: vec![],
        light,
        fill: None,
        fires: vec![],
        portal: None,
        site: Some(Site {
            first: Default::default(),
            place: Default::default(),
            lower: [-2.; 2],
            pitch: 4.,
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
            interiors: vec![],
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
        // Soil and turf, each of one white and level texel.
        maps: [1, 1, u32::MAX, 0xffff_8080, u32::MAX].repeat(2),
    };
    scene.validate()?;
    Ok(scene)
}

/// How far the light on the hump is from the light on a round one, as a rule
/// and at worst, and how much there is behind its edge.
fn off(r: &mut Renderer, sun: Vec3) -> Result<[f32; 3]> {
    r.cut();
    r.render(64, false, None)?;
    let light = r.capture()?.rgb;
    let [eye, ahead, right, over] = r.camera.vectors(SIDE, SIDE).map(Vec4::truncate);
    let mut behind = 0f32;
    let mut lit = vec![];
    for (i, seen) in (0..).zip(&light) {
        let at = |k: u32| (2 * k + 1) as f32 / SIDE as f32 - 1.;
        let ray = ahead + at(i % SIDE) * right - at(i / SIDE) * over;
        // The view goes almost straight down, so this settles at once.
        let mut p = Vec2::ZERO;
        for _ in 0..4 {
            p = (eye + ray * ((hump(p).z - eye.z) / ray.z)).truncate();
        }
        // The sun is as wide as half a degree. Leave out where it rises.
        let falls = upright(p).dot(sun);
        if falls < -0.01 {
            behind = behind.max(seen[0]);
        } else if (0.01..0.25).contains(&falls) {
            lit.push(seen[0] / falls);
        }
    }
    assert!(lit.len() > 10_000);
    let mean = lit.iter().sum::<f32>() / lit.len() as f32;
    let part = |it: &f32| (it / mean - 1.).abs();
    let usual = (lit.iter().map(|it| part(it).powi(2)).sum::<f32>() / lit.len() as f32).sqrt();
    let off = [
        usual,
        lit.iter().map(part).fold(0., f32::max),
        behind / mean,
    ];
    println!("the light is off by {off:.4?}");
    Ok(off)
}

#[test]
#[ignore = "requires Vulkan ray queries and validation"]
fn a_low_sun_does_not_show_the_faces_of_the_ground_gpu() -> Result<()> {
    let device = Gpu::new(None, true, "")?;
    let mut settings = crate::Options::parse(["hump".to_string()].into_iter())?.settings;
    settings.dlss = crate::dlss::Mode::REFERENCE;
    settings.temporal = false;
    // The sun alone, without the light that comes from elsewhere.
    settings.depth = 1;
    let scene = village()?;
    let mut r = Renderer::new(&device, &scene, SIDE, SIDE, settings)?;
    let (up, east) = SUN.to_radians().sin_cos();
    let sun = Vec3::new(east, 0., up);
    let mut pose = scene.pose(Time::default())?;
    let turn = Quat::from_rotation_arc(pose.light[0].truncate().normalize(), sun);
    for edge in &mut pose.light[..3] {
        *edge = (turn * edge.truncate()).extend(edge.w);
    }
    // The shaders know by the glow of the night sky that there is an hour.
    // The air is so calm that no cloud shades a part of the hump.
    let mut words = [Vec4::ZERO; 7];
    words[0] = sun.extend(1.);
    words[1] = (-sun).extend(0.);
    words[3] = 9. * Vec4::W;
    words[5] = 1e-6 * Vec4::X;
    pose.hour = Some(Hour {
        eyes: 1.,
        him: None,
        sky: 1.,
        words,
    });
    r.set_pose(pose.clone());
    let [usual, worst, behind] = off(&mut r, sun)?;
    assert!(usual < 0.02 && worst < 0.25 && behind == 0.);
    // The older modes have no hour and keep the flat faces. This shows that
    // they would be found.
    pose.hour = None;
    r.set_pose(pose);
    let [usual, worst, _] = off(&mut r, sun)?;
    assert!(usual > 0.1 && worst > 0.5);
    drop(r);
    drop(device);
    assert_eq!(crate::gpu::validation_errors(), 0);
    Ok(())
}
