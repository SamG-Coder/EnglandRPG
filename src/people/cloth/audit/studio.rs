//! The skin of a man in a recorded movement, in the files that the motion studio
//! keeps of a body (docs/engineering/motion-studio.md). It needs no stage, no
//! window and no card, so a movement can be judged while it is being made.
//!
//!     CLOTH_FIT=.../resident.json CLOTH_POSES=meal.ndjson STUDIO=FOLDER \
//!         cargo test keeps_him_for_the_studio -- --ignored
//!
//! `tools/motion/bench.py FOLDER` then draws him and looks for strange places.
//! STUDIO_EVERY takes one picture in so many, four without it.
use super::{armpit::Spot, *};
use crate::people::{Bare, landmarks};
use serde_json::json;

/// So many steps to a metre, as in viewer/living/review/figure.rs.
const STEPS: f32 = 10_000.;
/// So many pictures of him are made at once.
const HANDS: usize = 6;

/// All his bare skin, with the faces between its corners.
struct Skin {
    spots: Vec<Spot>,
    faces: Vec<u32>,
    shoulders: Option<Shoulders>,
}

impl Skin {
    fn read(path: &Path, item: &Item, walk: &Walk) -> Result<Self> {
        let root = path.parent().context("fitting folder")?;
        let mut file = BufReader::new(File::open(mesh(root, item))?);
        let raw = floats(&mut file, item.vertices * 16)?;
        let mut index = vec![0u32; item.triangles * 3];
        file.read_exact(bytemuck::cast_slice_mut(&mut index))?;
        let first = item.sections.first().context("a body of nothing")?;
        ensure!(first.layer == "skin", "his skin is not the first of him");
        index.truncate(first.triangles * 3);
        let point = |i: u32| Vec3::from_slice(&raw[i as usize * 16..]);
        let [low, high] = [index.iter().min(), index.iter().max()].map(|it| it.copied());
        let (low, high) = low.zip(high).context("a skin without faces")?;
        let mut bare = Bare::read(walk, &index, point).context("no armpits")?;
        if let Some(own) = Shoulders::read(path, walk)? {
            bare = bare.with(own, walk, |i| point(low + i))?;
        }
        let spot = |id: u32| Spot::of(&bare, (id - low) as usize, point(id), walk);
        Ok(Self {
            spots: (low..=high).map(spot).collect(),
            faces: index.iter().map(|id| id - low).collect(),
            shoulders: bare.shoulders,
        })
    }

    /// Where they are in this picture, in the space of his own bones.
    fn stands(&self, frame: &Frame) -> Vec<[i16; 3]> {
        let bones = frame.joints.map(Rigid::dual);
        let near = |at: Vec3| (at * STEPS).round().to_array().map(|v| v as i16);
        let shoulders = self.shoulders.as_ref();
        let much = shoulders.map(|it| (it, it.rule.numbers(&frame.joints)));
        let place = |it: &Spot| {
            let beyond = much.as_ref().map_or(Vec3::ZERO, |(shoulders, numbers)| {
                it.own.resolve(&bones).rotation * shoulders.beyond(it.row, numbers)
            });
            near(it.place(&bones, &frame.joints) + beyond)
        };
        self.spots.iter().map(place).collect()
    }
}

#[test]
#[ignore = "uses a complete local fitting. Writes to the folder STUDIO"]
fn keeps_him_for_the_studio() -> Result<()> {
    let path = PathBuf::from(std::env::var("CLOTH_FIT")?);
    let out = PathBuf::from(std::env::var("STUDIO")?);
    let every = std::env::var("STUDIO_EVERY").map_or(Ok(4), |it| it.parse())?;
    let fit: Fitting = serde_json::from_reader(File::open(&path)?)?;
    let walk = his_walk(&path)?;
    let skin = Skin::read(&path, &fit.items[0], &walk)?;
    let frames = girded(&path, &fit)?;
    std::fs::create_dir_all(&out)?;
    let rest: Vec<Vec3> = skin.spots.iter().map(|it| it.rest).collect();
    let joints: Vec<u8> = skin
        .spots
        .iter()
        .map(|it| it.own.dominant() as u8)
        .collect();
    let whole = [
        bytemuck::cast_slice(&rest),
        bytemuck::cast_slice(&skin.faces),
        &joints[..],
    ];
    std::fs::write(out.join("figure-rest.bin"), whole.concat())?;
    let moved = skin.spots.iter().flat_map(|it| {
        let [a, b] = it.own.weight.map(|w| f32::from(w) / 65535.);
        let joints = it.own.joint.map(f32::from);
        [joints[0], joints[1], joints[2], a, b, it.sinks]
    });
    let moved: Vec<f32> = moved.collect();
    std::fs::write(out.join("figure-moved.bin"), bytemuck::cast_slice(&moved))?;
    let marks = walk.landmarks();
    let (mut lines, mut bones) = (vec![], vec![]);
    for frame in &frames {
        // The lens before him comes with the pictures.
        lines.extend([0f32; 7]);
        lines.extend(
            landmarks::seen(&marks, frame)
                .iter()
                .flat_map(|p| p.to_array()),
        );
        lines.extend((0..JOINTS).flat_map(|i| frame.joint(i).rotation.to_array()));
    }
    let kept: Vec<_> = (0..frames.len()).step_by(every).collect();
    for frame in kept.iter().map(|&i| &frames[i]) {
        bones.extend(frame.root.to_array());
        bones.extend(frame.facing.unwrap_or_default().to_array());
        for joint in &frame.joints {
            bones.extend(joint.rotation.to_array());
            bones.extend(joint.offset.to_array());
        }
    }
    let mut file = std::io::BufWriter::new(File::create(out.join("figure.bin"))?);
    for some in kept.chunks(HANDS) {
        let all: Vec<_> = std::thread::scope(|scope| {
            let of = |&i: &usize| {
                scope.spawn({
                    let (skin, frame) = (&skin, &frames[i]);
                    move || skin.stands(frame)
                })
            };
            let hands: Vec<_> = some.iter().map(of).collect();
            hands.into_iter().map(|it| it.join().unwrap()).collect()
        });
        for corners in &all {
            file.write_all(bytemuck::cast_slice(corners))?;
        }
    }
    file.flush()?;
    std::fs::write(out.join("figure-bones.bin"), bytemuck::cast_slice(&bones))?;
    std::fs::write(out.join("trace.bin"), bytemuck::cast_slice(&lines))?;
    let [corners, faces] = [rest.len(), skin.faces.len() / 3];
    let piece = json!({
        "name": "body | skin", "item": 0, "under": 0, "cloth": false,
        "corner": 0, "corners": corners, "face": 0, "faces": faces,
    });
    let man = json!({
        "corners": corners, "faces": faces, "shoulder": walk.right_arm()[0].z, "pieces": [piece],
    });
    let row = |i: &usize| json!({"picture": i, "wears": [1u32 << 30]});
    let figure = json!({
        "steps": STEPS, "joints": JOINTS, "men": [man],
        "rows": kept.iter().map(row).collect::<Vec<_>>(),
    });
    std::fs::write(out.join("figure.json"), figure.to_string())?;
    let names: Vec<_> = marks.iter().map(|it| json!([it.name, it.joint])).collect();
    let trace = json!({
        "hz": 60, "pictures": {}, "count": frames.len(), "joints": JOINTS, "marks": [names],
    });
    std::fs::write(out.join("trace.json"), trace.to_string())?;
    println!("{corners} corners in {} pictures", kept.len());
    Ok(())
}
