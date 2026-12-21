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

const WALKS: [Walk; 10] = [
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
    Walk {
        // Starts on the final gate step. Enter, turn left and look
        // down at the live hearth, retaining the full standing eye height.
        name: "hearth",
        feet: &[
            (0, [-3.95, 9.66]),
            (113, [-6.15, 9.61]),
            (231, [-7.35, 11.6]),
            (396, [-7.35, 14.87]),
            (465, [-8.66, 14.64]),
            (507, [-9.39, 14.35]),
            (565, [-10.47, 14.21]),
            (599, [-10.47, 14.21]),
        ],
        gaze: &[
            (0, -45., -3.),
            (58, -55., -6.),
            (189, -5., -6.),
            (258, -22., -9.),
            (394, -72., -20.),
            (438, -67., -24.),
            (501, -47., -34.),
            (570, 1., -43.),
            (599, 1., -43.),
        ],
    },
    Walk {
        name: "bank",
        feet: &[
            (0, [-66.92, -290.9]),
            (58, [-67., -292.]),
            (366, [-66.3, -298.]),
            (582, [-65.5, -302.]),
            (599, [-65.5, -302.]),
        ],
        gaze: &[
            (0, 153., -11.),
            (162, 160., -15.),
            (345, 129., -28.),
            (465, 104., -32.),
            (584, 92., -6.),
            (599, 92., -6.),
        ],
    },
    Walk {
        name: "descent",
        feet: &[
            (0, [-2.31, -42.1]),
            (151, [-2.8, -45.]),
            (563, [-1.6, -53.]),
            (599, [-1.6, -53.7]),
        ],
        gaze: &[
            (0, 176., -17.),
            (139, 170., -8.),
            (310, 171., -17.),
            (415, 159., -12.),
            (565, 98., -6.),
            (599, 98., -6.),
        ],
    },
    Walk {
        name: "oven",
        feet: &[(0, [-1.6, -53.7]), (68, [-1.6, -55.]), (599, [8.70, -55.])],
        gaze: &[
            (0, 98., -6.),
            (87, 89., -4.),
            (186, 93., 2.),
            (336, 82., -17.),
            (452, 92., -12.),
            (599, 67., -6.),
        ],
    },
    Walk {
        name: "clouds",
        feet: &[
            (0, [-79.55, -225.6]),
            (475, [-80.2, -235.]),
            (599, [-79.99, -237.3]),
        ],
        gaze: &[
            (0, 157., -10.),
            (155, 117., 1.),
            (333, 81., 30.),
            (459, 71., 19.),
            (599, 69., 0.),
        ],
    },
    Walk {
        // Continue from the porch. Settle at the nave inspection point,
        // cross the screen and turn towards the two south chancel lights.
        name: "nave",
        feet: &[
            (0, [-53.0885, -222.3965]),
            (144, [-50.33, -223.20]),
            (189, [-50.33, -223.20]),
            (554, [-43.1264, -225.3474]),
            (599, [-43.1264, -225.3474]),
        ],
        gaze: &[
            (0, 105., -2.),
            (67, 82., 8.),
            (144, 106.61, 6.78),
            (189, 106.61, 6.78),
            (284, 126., 10.),
            (379, 105., 2.),
            (465, 105., 1.),
            (554, 176.3, 12.2),
            (599, 176.3, 12.2),
        ],
    },
    Walk {
        // Follow the barn's eastern hip from the gateway, then walk
        // along its north face and look up at the cut ends of the straw.
        name: "thatch",
        feet: &[
            (0, [0.82, 9.7]),
            (142, [-1.93, 9.79]),
            (187, [-1.93, 9.79]),
            (322, [-4.49, 9.09]),
            (444, [-6.75, 8.35]),
            (554, [-8.77, 7.55]),
            (599, [-8.77, 7.55]),
        ],
        gaze: &[
            (0, -130., 9.),
            (72, -125., 20.),
            (142, -137., 26.),
            (187, -137., 26.),
            (262, -142., 31.),
            (346, -152., 36.),
            (441, -126., 28.),
            (490, -135., 35.),
            (554, -157., 57.),
            (599, -157., 57.),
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

fn same_view(a: &Step, b: &Step, name: &str) {
    for (from, to) in [(a.eye, b.eye), (a.aim, b.aim)] {
        assert!(
            Vec3::from(from.unwrap()).abs_diff_eq(to.unwrap().into(), 0.001),
            "{name} discontinuity"
        );
    }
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
    let output = env::var_os("ENGLANDRPG_ROUTES")
        .filter(|s| !s.is_empty())
        .map(PathBuf::from);
    let mut takes = std::collections::BTreeMap::new();
    for w in WALKS {
        let steps = renderable_steps(&w, &floor);
        let length = steps
            .windows(2)
            .map(|p| Vec3::from(p[0].eye.unwrap()).distance(Vec3::from(p[1].eye.unwrap())))
            .sum::<f32>();
        println!("{} {:.3} m, {} steps", w.name, length, steps.len());
        for s in &steps {
            s.extract(&scene.rig(), None).unwrap();
        }
        if let Some(dir) = &output {
            fs::create_dir_all(dir).unwrap();
            let path = dir.join(format!("{}.json", w.name));
            let file = fs::File::create_new(path).unwrap();
            serde_json::to_writer(std::io::BufWriter::new(file), &steps).unwrap();
        }
        takes.insert(w.name, steps);
    }
    // The camera remains still for 0.75 s while wind and fire continue.
    // These diagnostic walks have their own files and leave the review
    // sequence and its four cuts untouched.
    same_view(&takes["porch"][599], &takes["nave"][0], "nave");
    for (name, first) in [("nave", 144), ("thatch", 142)] {
        let walk = &takes[name];
        assert_eq!(walk.len(), 600);
        for start in [first, 554] {
            for step in &walk[start + 1..=start + 45] {
                same_view(&walk[start], step, name);
            }
        }
    }
    // Four continuous takes at 60 Hz. Do not restart the sky, wind or
    // hearth clock between sections, even at a camera cut.
    let mut review: Vec<Step> = Vec::new();
    for name in ["gate", "hearth", "descent", "oven", "clouds", "bank"] {
        let mut walk = takes.remove(name).unwrap();
        if matches!(name, "hearth" | "oven") {
            same_view(review.last().unwrap(), &walk[0], name);
        } else {
            walk[0].cut = true;
        }
        for mut step in walk {
            step.time.wind = review.len() as f32 / 60.;
            step.extract(&scene.rig(), None).unwrap();
            review.push(step);
        }
    }
    assert_eq!(review.len(), 3600);
    assert_eq!(review.iter().filter(|s| s.cut).count(), 4);
    if let Some(dir) = &output {
        let file = fs::File::create_new(dir.join("village.json")).unwrap();
        serde_json::to_writer(std::io::BufWriter::new(file), &review).unwrap();
    }
}
