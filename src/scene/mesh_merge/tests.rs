use super::*;
use crate::motion::{Part, Thermal};
use glam::Vec4;
use std::{
    path::PathBuf,
    sync::atomic::{AtomicUsize, Ordering},
};

struct Scratch(PathBuf);

impl Scratch {
    fn new() -> Self {
        static NEXT: AtomicUsize = AtomicUsize::new(0);
        let path = std::env::temp_dir().join(format!(
            "england-mesh-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
}

impl Drop for Scratch {
    fn drop(&mut self) {
        for name in [
            STREAM,
            DIRECTORY,
            "room.json",
            "room.bin",
            "room.maps",
            "other.json",
            "other.bin",
            "other.maps",
        ] {
            let _ = fs::remove_file(self.0.join(name));
        }
        let _ = fs::remove_dir(&self.0);
    }
}

fn example() -> Scene {
    let mut s = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
    s.parts = vec![
        Part::new("Wall", 0, 2, Kind::Static),
        Part::new("Gate", 2, 1, Kind::Interactive),
        Part::new("Timber", 3, 1, Kind::Static),
        Part::new("Far", 4, 1, Kind::Static),
        Part::new("Plant", 5, 1, Kind::Foliage),
        Part::new("Light", 6, 1, Kind::Emitter),
        Part::new("Shutter", 7, 1, Kind::Rigid),
    ];
    s.indices = vec![
        0, 1, 2, 2, 3, 0, 0, 2, 3, 4, 1, 3, 5, 6, 7, 0, 1, 2, 0, 1, 2, 0, 1, 2,
    ];
    let positions = [
        [1., 1.],
        [2., 1.],
        [2., 2.],
        [1., 2.],
        [1., 1.],
        [-34., 0.],
        [-33., 0.],
        [-33., 1.],
    ];
    s.vertices = positions
        .into_iter()
        .enumerate()
        .map(|(i, [x, y])| Vertex {
            position: Vec4::new(x, y, -0., 0.6),
            normal: Vec4::new(0., 0., 1., 0.1),
            color: Vec4::new(0.4, 0.2, 0.1, 0.),
            uv: Vec4::new(i as f32 * 0.125, 0., -1., 0.),
        })
        .collect();
    s
}

fn round_trip(s: &Scene, dir: &Path, limits: Limits) -> Result<Manifest> {
    let m = compile(s, dir, limits)?;
    let mut reader = Reader::open(dir)?;
    assert_eq!(&m, reader.manifest());
    reader.validate_scene(s)?;
    let mut dst = PageData::default();
    let mut hits = vec![0; s.indices.len()];
    for (i, page) in m.pages.iter().enumerate().rev() {
        reader.read_page(i, &mut dst)?;
        assert!(dst.indices.len() <= limits.max_triangles as usize * 3);
        assert!(dst.vertices.len() <= limits.max_vertices as usize);
        let mut from = 0;
        for span in &dst.vertex_spans {
            let end = from + span.count as usize;
            assert_eq!(
                cast_slice::<_, u8>(&s.vertices[span.range()]),
                cast_slice::<_, u8>(&dst.vertices[from..end])
            );
            from = end;
        }
        assert_eq!(from, page.vertices as usize);
        from = 0;
        for span in &dst.index_spans {
            let end = from + span.count as usize;
            assert_eq!(s.indices[span.range()], dst.indices[from..end]);
            for n in &mut hits[span.range()] {
                *n += 1;
            }
            from = end;
        }
        assert_eq!(from, page.triangles as usize * 3);
    }
    for part in &s.parts {
        let range = 3 * part.first as usize..3 * (part.first + part.count) as usize;
        assert!(
            hits[range]
                .iter()
                .all(|&n| n == u8::from(part.kind == Kind::Static))
        );
    }
    assert!(reader.read_page(m.pages.len(), &mut dst).is_err());
    assert!(dst.indices.is_empty() && dst.vertices.is_empty());
    Ok(m)
}

#[test]
fn merge_adjacent_parts_preserves_original_slots_seams_and_winding() -> Result<()> {
    let a = Scratch::new();
    let b = Scratch::new();
    let s = example();
    let m = round_trip(&s, &a.0, Limits::default())?;
    assert_eq!(m.static_triangles, 4);
    assert_eq!(m.stored_vertices, 8);
    assert_eq!(m.pages.len(), 2);
    assert_eq!(m.pages[0].cell, [-2, 0, 0]);
    let near = &m.pages[1];
    assert_eq!(near.parts, [0, 2]);
    assert_eq!(near.vertices, 5);
    assert_eq!(near.vertex_spans, 1);
    assert_eq!(near.index_spans, 2);
    assert_eq!(near.lo, [1., 1., 0.]);
    assert_eq!(near.hi, [2., 2., 0.]);
    compile(&s, &b.0, Limits::default())?;
    for name in [STREAM, DIRECTORY] {
        assert_eq!(fs::read(a.0.join(name))?, fs::read(b.0.join(name))?);
    }
    Ok(())
}

#[test]
fn hard_caps_and_repeated_indices_preserve_whole_triangles() -> Result<()> {
    let tmp = Scratch::new();
    let mut s = example();
    let m = round_trip(
        &s,
        &tmp.0,
        Limits {
            max_triangles: 1,
            ..Limits::default()
        },
    )?;
    assert_eq!(m.pages.len(), 4);
    assert_eq!(m.stored_vertices, 12);
    s.indices[3..6].copy_from_slice(&[2, 2, 0]);
    let m = round_trip(
        &s,
        &tmp.0,
        Limits {
            max_vertices: 3,
            ..Limits::default()
        },
    )?;
    assert_eq!(m.pages.len(), 3);
    assert!(m.pages.iter().any(|p| p.triangles == 2 && p.vertices == 3));
    Ok(())
}

#[test]
fn local_prototype_is_not_combined_with_world_geometry() -> Result<()> {
    let tmp = Scratch::new();
    let mut s = example();
    s.parts[2].placement = Mat4::from_translation(Vec3::X);
    let m = round_trip(&s, &tmp.0, Limits::default())?;
    assert_eq!(m.pages.len(), 3);
    assert!(m.pages.iter().all(|p| p.parts.len() == 1));
    Ok(())
}

#[test]
fn invalid_sources_and_limits_are_rejected_without_replacing_good_data() -> Result<()> {
    let tmp = Scratch::new();
    let mut s = example();
    let m = compile(&s, &tmp.0, Limits::default())?;
    for limits in [
        Limits {
            max_vertices: 2,
            ..Limits::default()
        },
        Limits {
            max_triangles: u32::MAX,
            ..Limits::default()
        },
        Limits {
            cell_size: 0.,
            ..Limits::default()
        },
        Limits {
            cell_size: f32::NAN,
            ..Limits::default()
        },
    ] {
        assert!(compile(&s, &tmp.0, limits).is_err());
    }
    s.indices[1] = u32::MAX;
    assert!(compile(&s, &tmp.0, Limits::default()).is_err());
    s.indices[1] = 1;
    s.vertices[1].uv.x = f32::INFINITY;
    assert!(compile(&s, &tmp.0, Limits::default()).is_err());
    s.vertices[1].uv.x = 0.77;
    let reader = Reader::open(&tmp.0)?;
    assert_eq!(reader.manifest(), &m);
    assert!(reader.validate_scene(&s).is_err());
    Ok(())
}

#[test]
fn checksum_covers_all_four_lanes_and_both_tails() {
    let mut block = [0x5au8; 95];
    let expected = checksum(&[&block]);
    for i in 0..block.len() {
        block[i] ^= 1;
        assert_ne!(checksum(&[&block]), expected, "missed changed byte {i}");
        block[i] ^= 1;
    }
}

#[test]
fn previous_stream_version_requires_repacking() -> Result<()> {
    let tmp = Scratch::new();
    let path = Path::new("fixtures/room/room.json");
    Scene::pack_mesh(path, &tmp.0)?;
    let binary = tmp.0.join(STREAM);
    File::options()
        .write(true)
        .open(&binary)?
        .write_all(b"MMERGE01")?;
    let error = Scene::pack_mesh(path, &tmp.0).unwrap_err();
    assert!(format!("{error:#}").contains("Repack with --mesh-merge"));
    assert_eq!(&fs::read(&binary)?[..8], b"MMERGE01");
    assert!(Scene::load_streamed(path, &tmp.0).is_err());
    Ok(())
}

#[test]
fn rejects_torn_directory_corrupt_payload_and_truncated_stream() -> Result<()> {
    let tmp = Scratch::new();
    let s = example();
    let m = compile(&s, &tmp.0, Limits::default())?;
    let manifest = tmp.0.join(DIRECTORY);
    let bytes = fs::read(&manifest)?;
    fs::write(&manifest, [bytes.as_slice(), b" "].concat())?;
    assert!(Reader::open(&tmp.0).is_err());
    fs::write(&manifest, bytes)?;
    let stream = tmp.0.join(STREAM);
    let mut binary = fs::read(&stream)?;
    binary[m.pages[0].offset as usize] ^= 1;
    fs::write(&stream, &binary)?;
    let mut reader = Reader::open(&tmp.0)?;
    let mut page = PageData::default();
    reader.read_page(1, &mut page)?;
    assert!(reader.read_page(0, &mut page).is_err());
    assert!(page.vertices.is_empty() && page.indices.is_empty());
    reader.read_page(1, &mut page)?;
    drop(reader);
    binary.pop();
    fs::write(&stream, binary)?;
    assert!(Reader::open(&tmp.0).is_err());
    Ok(())
}

#[test]
fn restore_keeps_dynamic_and_unused_slots_until_the_remainder_is_requested() -> Result<()> {
    let tmp = Scratch::new();
    let mut s = example();
    let mut extra = s.vertices[2];
    extra.uv.x = 0.78125;
    s.vertices.push(extra);
    s.vertices.push(s.vertices[1]);
    s.indices[6] = 8;
    let m = compile(&s, &tmp.0, Limits::default())?;
    assert_eq!(m.remainder_vertices, 2);
    assert_eq!(m.remainder_indices, 12);
    let mut reader = Reader::open(&tmp.0)?;
    let mut vertices = vec![Vertex::zeroed(); s.vertices.len()];
    let mut indices = vec![u32::MAX; s.indices.len()];
    assert!(reader.restore(&mut vertices[..8], &mut indices).is_err());
    reader.restore(&mut vertices, &mut indices)?;
    assert_eq!(
        cast_slice::<_, u8>(&vertices[..8]),
        cast_slice::<_, u8>(&s.vertices[..8])
    );
    assert_eq!(indices[..6], s.indices[..6]);
    assert_eq!(&indices[6..9], &[u32::MAX; 3]);
    assert!(cast_slice::<_, u8>(&vertices[8..]).iter().all(|&b| b == 0));
    reader.restore_all(&mut vertices, &mut indices)?;
    assert_eq!(indices, s.indices);
    assert_eq!(
        cast_slice::<_, u8>(&vertices),
        cast_slice::<_, u8>(&s.vertices)
    );

    // The remainder also handles a scene containing no eligible prototypes.
    drop(reader);
    for part in &mut s.parts {
        part.kind = Kind::Interactive;
    }
    let m = compile(&s, &tmp.0, Limits::default())?;
    assert!(m.pages.is_empty());
    vertices.fill(Vertex::zeroed());
    indices.fill(0);
    Reader::open(&tmp.0)?.restore_all(&mut vertices, &mut indices)?;
    assert_eq!(indices, s.indices);
    assert_eq!(
        cast_slice::<_, u8>(&vertices),
        cast_slice::<_, u8>(&s.vertices)
    );
    Ok(())
}

#[test]
fn contradictory_pages_are_rejected_even_with_matching_checksums() -> Result<()> {
    let tmp = Scratch::new();
    let s = example();
    for duplicate_face in [true, false] {
        let mut m = compile(
            &s,
            &tmp.0,
            Limits {
                max_triangles: 1,
                ..Limits::default()
            },
        )?;
        let (id, page) = m
            .pages
            .iter_mut()
            .enumerate()
            .filter(|(_, p)| p.part == 0)
            .nth(1)
            .unwrap();
        let mut data = PageData::default();
        Reader::open(&tmp.0)?.read_page(id, &mut data)?;
        if duplicate_face {
            data.index_spans[0].first = 0;
        } else {
            // The two pages share vertex zero, including its material bytes.
            data.vertices[0].uv.x = 0.5;
        }
        page.checksum = checksum(&data.payload());
        let mut stream = File::options().write(true).open(tmp.0.join(STREAM))?;
        stream.seek(SeekFrom::Start(page.offset))?;
        for b in data.payload() {
            stream.write_all(b)?;
        }
        let json = serde_json::to_vec(&m)?;
        stream.seek(SeekFrom::Start(8))?;
        stream.write_all(&checksum(&[&json]).to_le_bytes())?;
        drop(stream);
        fs::write(tmp.0.join(DIRECTORY), json)?;
        let mut reader = Reader::open(&tmp.0)?;
        let mut vertices = vec![Vertex::zeroed(); s.vertices.len()];
        let mut indices = vec![0; s.indices.len()];
        assert!(reader.restore(&mut vertices, &mut indices).is_err());
    }
    Ok(())
}

#[test]
fn section_roles_survive_streaming_and_invalidate_stale_pages() -> Result<()> {
    let source = Scratch::new();
    let packed = Scratch::new();
    let path = source.0.join("room.json");
    fs::copy("fixtures/room/room.bin", path.with_extension("bin"))?;
    let mut desc: serde_json::Value =
        serde_json::from_slice(&fs::read("fixtures/room/room.json")?)?;
    let parts = desc["parts"].as_array_mut().unwrap();
    for part in &mut *parts {
        part["role"] = "surface".into();
    }
    parts[0]["name"] = "Emitter".into();
    parts[1]["role"] = "ember_core".into();
    parts[2]["role"] = "heat_fissure".into();
    let panel = parts.last_mut().unwrap();
    panel["name"] = "Renamed panel".into();
    panel["role"] = "emitter".into();
    fs::write(&path, serde_json::to_vec(&desc)?)?;
    Scene::pack_mesh(&path, &packed.0)?;
    for scene in [Scene::load(&path)?, Scene::load_streamed(&path, &packed.0)?] {
        assert_eq!(scene.parts[0].kind, Kind::Static);
        assert_eq!(scene.parts[1].thermal, Thermal::EmberCore);
        assert_eq!(scene.parts[2].thermal, Thermal::HeatFissure);
        assert_eq!(scene.parts.last().unwrap().kind, Kind::Emitter);
    }
    desc["parts"][1]["role"] = "surface".into();
    fs::write(&path, serde_json::to_vec(&desc)?)?;
    assert!(Scene::load_streamed(&path, &packed.0).is_err());
    Ok(())
}

#[test]
fn native_fixture_streams_without_the_source_slab_and_rejects_stale_inputs() -> Result<()> {
    let source = Scratch::new();
    let packed = Scratch::new();
    let path = source.0.join("room.json");
    let bin = path.with_extension("bin");
    let maps = path.with_extension("maps");
    let mut desc: serde_json::Value =
        serde_json::from_slice(&fs::read("fixtures/room/room.json")?)?;
    desc["maps"] = true.into();
    let header = serde_json::to_vec(&desc)?;
    fs::write(&path, &header)?;
    fs::copy("fixtures/room/room.bin", &bin)?;
    let map = [1u32, 1, 0xff00_ffff, 0xffff_8080, 0xff00_00ff];
    fs::write(&maps, cast_slice(&map))?;
    let expected = Scene::load(&path)?;
    assert!(Scene::load_streamed(&path, &packed.0).is_err());
    Scene::pack_mesh(&path, &packed.0)?;
    Scene::load_streamed(&path, &packed.0)?;
    let other = source.0.join("other.json");
    for ext in ["json", "bin", "maps"] {
        fs::copy(path.with_extension(ext), other.with_extension(ext))?;
    }
    assert!(Scene::pack_mesh(&other, &packed.0).is_err());
    assert!(Scene::load_streamed(&other, &packed.0).is_err());
    fs::write(&bin, [0; 4])?;
    assert!(Scene::load_streamed(&path, &packed.0).is_err());
    fs::remove_file(&bin)?;
    let result = Scene::load_streamed(&path, &packed.0)?;
    assert_eq!(result.indices, expected.indices);
    assert_eq!(result.maps, expected.maps);
    assert_eq!(
        cast_slice::<_, u8>(&result.vertices),
        cast_slice::<_, u8>(&expected.vertices)
    );
    assert_eq!(result.parts.len(), expected.parts.len());
    for (a, b) in result.parts.iter().zip(&expected.parts) {
        assert_eq!(
            (&a.name, a.kind, a.first, a.count),
            (&b.name, b.kind, b.first, b.count)
        );
    }
    desc["fov"] = 42.into();
    fs::write(&path, serde_json::to_vec(&desc)?)?;
    assert!(Scene::load_streamed(&path, &packed.0).is_err());
    fs::write(&path, &header)?;
    let mut changed = map;
    changed[2] ^= 1;
    fs::write(&maps, cast_slice(&changed))?;
    assert!(Scene::load_streamed(&path, &packed.0).is_err());
    fs::remove_file(maps)?;
    assert!(Scene::load_streamed(&path, &packed.0).is_err());
    Ok(())
}
