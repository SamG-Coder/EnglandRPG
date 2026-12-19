//! Renderable, fixed-step cross checks for a village build. These views
//! follow real collision and terrain, including the camera's vertical motion.
//! The control points direct the gaze independently from the feet.
use super::*;
use crate::replay::Step;
use std::{env, fs, path::PathBuf};

struct Walk {
    name: &'static str,
    // Time in frames, horizontal foot position.
    feet: &'static [(u32, [f32; 2])],
    // Time in frames, heading clockwise from north, elevation in degrees.
    gaze: &'static [(u32, f32, f32)],
}

const WALKS: [Walk; 3] = [
    Walk {
        name: "gate",
        feet: &[
            (0, [6.88, 6.42]),
            (186, [3.7, 8.4]),
            (322, [1.35, 9.7]),
            (523, [-2.48, 9.7]),
            (599, [-3.95, 9.66]),
        ],
        gaze: &[
            (0, -68., -4.),
            (144, -57., -5.),
            (239, -79., -13.),
            (365, -87., -7.),
            (516, -60., 1.),
            (599, -45., -3.),
        ],
    },
    Walk {
        name: "board",
        feet: &[
            (0, [-5.57, 9.7]),
            (92, [-7.35, 9.7]),
            (259, [-7.35, 13.08]),
            (396, [-7.35, 15.806]),
            (467, [-5.973, 15.806]),
            (502, [-5.372, 15.806]),
            (599, [-5.372, 15.806]),
        ],
        gaze: &[
            (0, -32., -4.),
            (101, 0., -3.),
            (230, 0., -8.),
            (292, -18., -13.),
            (396, 59., -14.),
            (484, 90., -38.),
            (543, 90., -52.),
            (599, 90., -52.),
        ],
    },
    Walk {
        name: "porch",
        feet: &[
            (0, [-56.45, -233.6]),
            (206, [-55.2754, -229.7794]),
            (599, [-53.0885, -222.3965]),
        ],
        gaze: &[
            (0, 16., 6.),
            (107, 24., 4.),
            (198, 16., -4.),
            (380, 16., -7.),
            (495, 28., 1.),
            (599, 105., -2.),
        ],
    },
];

fn interpolate<T: Copy>(now: u32, frames: &[(u32, T)], blend: impl Fn(T, T, f32) -> T) -> T {
    let next = frames.partition_point(|(t, _)| *t < now).max(1);
    let (a, start) = frames[next - 1];
    let (b, end) = frames[next];
    blend(start, end, (now - a) as f32 / (b - a) as f32)
}

fn renderable_steps(w: &Walk, floor: &Footing) -> Vec<Step> {
    let headings = w
        .gaze
        .iter()
        .map(|&(t, yaw, pitch)| (t, Vec2::new(yaw.to_radians(), pitch.to_radians())))
        .collect::<Vec<_>>();
    let mut eye = floor.step(Vec2::from(w.feet[0].1).extend(0.), Vec3::ZERO);
    (0..600)
        .map(|i| {
            let xy = Vec2::from(interpolate(i, w.feet, |a, b, t| {
                Vec2::from(a).lerp(b.into(), t).to_array()
            }));
            let travel = xy - eye.truncate();
            assert!(
                travel.length() < 1.251 / 60.,
                "{} step {} too long {travel}",
                w.name,
                i
            );
            // The walk integrator takes four substeps per 60 Hz interval.
            let prev = eye;
            for j in (1..=4).rev() {
                eye = floor.step(eye, ((xy - eye.truncate()) / (j as f32)).extend(0.));
            }
            assert!(
                eye.truncate().abs_diff_eq(xy, 0.0002) && (eye.z - prev.z).abs() < 0.035,
                "{} blocked at {i}",
                w.name
            );
            let angles = interpolate(i, &headings, |a, b, t| a.lerp(b, t * t * (3. - 2. * t)));
            let (s, c) = angles.x.sin_cos();
            let (up, r) = angles.y.sin_cos();
            let mut step = Step::motion(Time {
                wind: i as f32 / 60.,
                ..Time::default()
            });
            step.eye = Some(eye.to_array());
            step.aim = Some((eye + Vec3::new(r * s, r * c, up) * 4.).to_array());
            step.fov = Some(80.);
            step
        })
        .collect()
}

#[test]
#[ignore = "requires the village export. Set ENGLANDRPG_ROUTES to write new 600-frame camera replays"]
fn author_village_replays() {
    let scene = Scene::load(
        &env::var_os("ENGLANDRPG_SITE")
            .map(PathBuf::from)
            .unwrap_or_else(|| PathBuf::from("out/holding/village.json")),
    )
    .unwrap();
    let floor = Footing::new(&scene).unwrap();
    for w in WALKS {
        let steps = renderable_steps(&w, &floor);
        let length = steps
            .windows(2)
            .map(|p| Vec3::from(p[0].eye.unwrap()).distance(Vec3::from(p[1].eye.unwrap())))
            .sum::<f32>();
        println!("{} {:.3} m, {} steps", w.name, length, steps.len());
        for s in &steps {
            s.extract(&scene, None).unwrap();
        }
        if let Some(dir) = env::var_os("ENGLANDRPG_ROUTES").map(PathBuf::from) {
            fs::create_dir_all(&dir).unwrap();
            let path = dir.join(format!("{}.json", w.name));
            let file = fs::File::create_new(path).unwrap();
            serde_json::to_writer(std::io::BufWriter::new(file), &steps).unwrap();
        }
    }
}
