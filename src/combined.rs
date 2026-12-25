//! Optional aperture and moving elder lighting study. Bind geometry stays
//! local so the standard V01 wind and previous-position shaders are shared.
use crate::{
    motion::Kind,
    scene::{Scene, map_address},
    tree,
};
use anyhow::{Result, ensure};
use glam::{Mat4, Quat, Vec3};
use std::path::Path;

/// Move the existing rectangular source behind the crown and keep its
/// physical mesh coincident with the sampling rectangle. Retain radiance,
/// orientation, power track and the original portal on the window reveal.
fn move_panel(room: &mut Scene) {
    let [origin, u, v, _] = room.light.map(|a| a.truncate());
    let centre = Vec3::new(-1.15, 5.85, 5.);
    let across = Vec3::X * 7.;
    let up = Vec3::Z * 6.1;
    for vertex in &mut room.vertices {
        if vertex.color.w == 1. {
            let delta = vertex.position.truncate() - origin;
            let p = centre + across * delta.dot(u).signum() + up * delta.dot(v).signum();
            vertex.position = p.extend(vertex.position.w);
        }
    }
    room.light[..3].copy_from_slice(&[centre, across, up].map(|a| a.extend(0.)));
    room.track.light_delta = [1.8, 0., -0.5];
}

pub fn with_elder(mut room: Scene, path: &Path) -> Result<Scene> {
    ensure!(
        room.portal.is_some()
            && room.wind.is_empty()
            && room
                .parts
                .iter()
                .any(|p| p.kind == Kind::Rigid && p.name.starts_with("Shutter |"))
            && room.light[1]
                .normalize()
                .abs_diff_eq(Vec3::X.extend(0.), 1e-6)
            && room.light[2]
                .normalize()
                .abs_diff_eq(Vec3::Z.extend(0.), 1e-6),
        "--elder requires the aperture or grain room"
    );
    let mut elder = tree::load(path)?;
    ensure!(
        elder.vertices.len() == 202_521 && elder.indices.len() == 234_359 * 3,
        "--elder expects the full V01.treegen"
    );
    move_panel(&mut room);
    let placement =
        Mat4::from_rotation_translation(Quat::from_rotation_z(-0.25), Vec3::new(-0.15, 2.6, 0.));

    // Place the two small TreeGen records first. The final grain header
    // then starts at 18,223,114 words, still exactly representable as f32.
    if room.maps != [0] {
        for vertex in &mut room.vertices {
            if vertex.uv.z >= 0. {
                vertex.uv.z = map_address(vertex.uv.z as usize + elder.maps.len())?;
            }
        }
        elder.maps.append(&mut room.maps);
    }
    room.maps = elder.maps;
    let base = room.vertices.len() as u32;
    let first = (room.indices.len() / 3) as u32;
    for part in &mut elder.parts {
        part.first += first;
        part.placement = placement;
    }
    room.wind.resize(room.vertices.len(), 0);
    room.wind.append(&mut elder.wind);
    room.parts.append(&mut elder.parts);
    room.indices
        .extend(elder.indices.into_iter().map(|i| i + base));
    room.vertices.append(&mut elder.vertices);
    room.validate()?;
    Ok(room)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::motion::Time;

    #[test]
    fn room_track_tree_bind_pose_and_panel_agree() -> Result<()> {
        let path = Path::new("fixtures/elder/V01.treegen");
        let original = Scene::load(Path::new("fixtures/aperture/aperture.json"))?;
        let tree = tree::load(path)?;
        let time = Time {
            camera: 0.74,
            light: 0.61,
            rigid: 0.82,
            wind: 1.7,
            wheel: 1.7,
        };
        let control = original.pose(time)?;
        let n = original.vertices.len();
        let first = original.indices.len();
        let parts = original.parts.len();
        let room = with_elder(original, path)?;
        assert_eq!(room.parts.len(), parts + 2);
        assert_eq!(room.vertices.len(), n + tree.vertices.len());
        assert_eq!(room.indices.len(), first + tree.indices.len());
        assert!(room.wind[..n].iter().all(|&w| w == 0));
        assert_eq!(room.wind[n..], tree.wind);
        assert_eq!(room.maps, tree.maps);
        assert_eq!(
            bytemuck::cast_slice::<_, u8>(&room.vertices[n..]),
            bytemuck::cast_slice::<_, u8>(&tree.vertices)
        );
        for (&a, &b) in room.indices[first..].iter().zip(&tree.indices) {
            assert_eq!(a as usize, n + b as usize);
        }
        let pose = room.pose(time)?;
        assert_eq!(pose.camera, control.camera);
        assert_eq!(pose.light[3], control.light[3]);
        assert_eq!(pose.wind, time.wind);
        for (i, p) in room.parts[..parts].iter().enumerate() {
            if p.kind == Kind::Emitter {
                let [c, u, v, _] = pose.light.map(|v| v.truncate());
                for vtx in room.vertices.iter().filter(|vtx| vtx.color.w == 1.) {
                    let delta = pose.transforms[i].transform_point3(vtx.position.truncate()) - c;
                    assert!(delta.abs().abs_diff_eq(u + v, 1e-5));
                }
            } else {
                assert_eq!(pose.transforms[i], control.transforms[i]);
            }
        }
        let placement = pose.transforms[parts];
        assert_eq!(pose.transforms[parts + 1], placement);
        assert!((placement.determinant() - 1.).abs() < 1e-6);
        let rest = room.pose(Time::default())?;
        assert_eq!(&rest.transforms[parts..], &pose.transforms[parts..]);
        let wall = room.vertices[..n]
            .iter()
            .filter(|v| v.color.w == 0.)
            .map(|v| v.position.y)
            .fold(f32::NEG_INFINITY, f32::max);
        for v in &tree.vertices {
            let p = placement.transform_point3(v.position.truncate());
            assert!(p.y > wall + 0.25 && p.y < pose.light[0].y - 0.25);
        }
        assert!(with_elder(room, path).is_err());
        Ok(())
    }
}
