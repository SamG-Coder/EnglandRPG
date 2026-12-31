//! Extract a pose in metres from immutable bind geometry. The same function
//! drives interactive motion, deterministic walkthroughs and frozen references.
use crate::scene::{Camera, Scene};
use anyhow::{Context, Result, ensure};
use glam::{Mat4, Quat, Vec3, Vec4};
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    Static,
    Emitter,
    Fill,
    Rigid,
    /// A rigid instance posed by player interaction in the live world.
    Interactive,
    /// Independent rigid pieces driven by a combat pose.
    Equipment,
    /// A small thing that the living village puts somewhere (scene/objects.rs).
    Object,
    Droplet,
    Foliage,
    /// Per-vertex pose with a separate root motion transform.
    Skinned,
    /// Rigidly follows the head (eyes and scalp).
    Head,
}

/// Where things wait that nobody has put anywhere: far below the ground.
pub(crate) const AWAY: Mat4 =
    Mat4::from_cols(Vec4::X, Vec4::Y, Vec4::Z, Vec4::new(0., 0., -16., 1.));

impl Kind {
    pub(crate) fn deforms(self) -> bool {
        matches!(self, Self::Foliage | Self::Skinned)
    }
}

/// Local heat response, independent of placement and animation. The numeric
/// values are shared with emberHeat() in shaders/hearth.glsl.
#[repr(u32)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Thermal {
    #[default]
    Cold = 0,
    EmberCore = 1,
    HeatFissure = 2,
    /// Iron that can come out of a fire.
    Iron = 3,
    /// The far wall of a room that is lit while people are up after dark, and
    /// the horn of a lantern that hangs outside.
    Room = 4,
    Horn = 5,
}

#[derive(Debug)]
pub struct Part {
    pub name: String,
    pub first: u32,
    pub count: u32,
    pub kind: Kind,
    /// Index of the driving palette for skinned and head sections.
    pub actor: usize,
    pub thermal: Thermal,
    /// An explicit first-hit material for untextured fibres and layered optics.
    pub layer: Option<crate::nvidia::layers::Layer>,
    pub motion: Option<Motion>,
    /// World placement of the local wind frame. The immutable room and
    /// original stand-alone material studies use identity throughout.
    pub placement: Mat4,
    /// Room for an opened body (scene/spare.rs). Empty until it is needed.
    pub spare: bool,
    /// Its surface comes from a file when somebody is near (scene/crowd.rs).
    /// The scene has none of its corners and faces.
    pub lent: bool,
    /// The clothes with which it shows. Everything else always does.
    pub(crate) wear: crate::people::Wear,
}

impl Part {
    pub fn new(name: &str, first: usize, count: usize, kind: Kind) -> Self {
        Self {
            name: name.into(),
            first: first as u32,
            count: count as u32,
            kind,
            actor: 0,
            thermal: Thermal::Cold,
            layer: None,
            motion: None,
            placement: Mat4::IDENTITY,
            spare: false,
            lent: false,
            wear: Default::default(),
        }
    }
}

#[derive(Clone, Copy, Debug, Default, Deserialize)]
#[serde(rename_all = "snake_case")]
enum Channel {
    #[default]
    Rigid,
    Prop,
    /// It goes round and round while the mill grinds, `degrees` in a second.
    Wheel,
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Motion {
    #[serde(default)]
    channel: Channel,
    pivot: [f32; 3],
    axis: [f32; 3],
    degrees: f32,
    translation: [f32; 3],
}

impl Motion {
    pub fn validate(&self) -> Result<()> {
        let axis = Vec3::from(self.axis);
        ensure!(
            axis.length().is_finite()
                && axis.length() > 1e-6
                && Vec3::from(self.pivot).abs().max_element() < 1e4
                && Vec3::from(self.translation).abs().max_element() < 1e4
                && self.degrees.abs() <= 3600.,
            "invalid motion"
        );
        Ok(())
    }
    pub(crate) fn is_wheel(&self) -> bool {
        matches!(self.channel, Channel::Wheel)
    }
    fn at(self, time: Time, prop: f32) -> Mat4 {
        match self.channel {
            Channel::Rigid => self.matrix(time.rigid),
            Channel::Prop => self.matrix(prop),
            // Whole turns go first, so that it still runs evenly after hours.
            Channel::Wheel => {
                let turn = 360. / f64::from(self.degrees.abs()).max(1e-3);
                self.matrix((time.wheel % turn) as f32)
            }
        }
    }
    fn matrix(self, t: f32) -> Mat4 {
        if t == 0. {
            return Mat4::IDENTITY;
        }
        let pivot = Vec3::from(self.pivot);
        let rotation = Quat::from_axis_angle(
            Vec3::from(self.axis).normalize(),
            self.degrees.to_radians() * t,
        );
        Mat4::from_rotation_translation(
            rotation,
            pivot - rotation * pivot + Vec3::from(self.translation) * t,
        )
    }
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Track {
    pub eye_end: [f32; 3],
    pub aim_end: [f32; 3],
    pub light_delta: [f32; 3],
    pub power_end: f32,
}

impl Track {
    // A modest inspection move for the original stationary material studies.
    pub fn inspection(camera: Camera, aim: Vec3, light: [Vec4; 4]) -> Self {
        let lateral = camera.forward.cross(Vec3::Z).normalize();
        let distance = camera.eye.distance(aim);
        Self {
            eye_end: (camera.eye + distance * (0.27 * lateral + 0.12 * camera.forward)).to_array(),
            aim_end: aim.to_array(),
            light_delta: (light[1].truncate() * 0.96).to_array(),
            power_end: 0.86,
        }
    }
    pub fn validate(&self) -> Result<()> {
        Camera::new(self.eye_end.into(), self.aim_end.into(), 45.)?;
        ensure!(
            (0.0..=10000.).contains(&self.power_end)
                && Vec3::from(self.light_delta).abs().max_element() < 1e4,
            "invalid light track"
        );
        Ok(())
    }
}

#[derive(Default, Clone, Copy, Debug, Deserialize, Serialize, PartialEq)]
#[serde(default, deny_unknown_fields)]
pub struct Time {
    pub camera: f32,
    pub light: f32,
    pub rigid: f32,
    pub wind: f32,
    /// For how many seconds the mills have ground.
    pub wheel: f64,
}
impl Time {
    pub fn at(t: f32) -> Self {
        Self {
            camera: t,
            light: t,
            rigid: t,
            wind: 4. * t,
            wheel: 4. * f64::from(t),
        }
    }
    pub fn validate(self) -> Result<()> {
        ensure!(
            [self.light, self.camera, self.rigid]
                .iter()
                .all(|v| (0.0..=1.).contains(v))
                && (0.0..=86400.).contains(&self.wind)
                && self.wheel.is_finite()
                && self.wheel >= 0.,
            "time outside the authored range"
        );
        Ok(())
    }
}

/// The light of one hour in the living village. All other scenes keep the sun
/// that they were built under.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Hour {
    /// How far the eyes have opened: a factor for every source of light.
    pub eyes: f32,
    /// Where the man on a page stands, if one is open: his middle and half
    /// his width, as shares of the picture.
    pub him: Option<[f32; 2]>,
    /// What the whole sky gives to level ground, against the old one.
    pub sky: f32,
    /// sunSky, moonSky, lowCloud, highCloud, moonDisc, night and cones in
    /// shaders/frame.glsl.
    pub words: [Vec4; 7],
}

#[derive(Clone, Debug)]
pub struct Pose {
    /// Blood that changed. Empty without an encounter.
    pub marks: Option<crate::combat::Marks>,
    /// Bodies that a blade has opened. None outside the sword fight.
    pub(crate) flesh: Option<crate::accel::Opened>,
    pub actors: Vec<crate::people::Frame>,
    /// What each of them wears, one bit for each fitted item.
    pub dress: Vec<u32>,
    /// Those whom the lens does not see, though everything else does.
    pub unseen: Vec<usize>,
    /// Copies of the scene that something else stands in for, by their number
    /// among all copies.
    pub hidden: Vec<usize>,
    pub camera: Camera,
    /// The opening of the lens, from its middle to its edge, and how far away
    /// everything is sharp, both in metres, and more than nothing if the rays
    /// go through that opening. Without it all of it is sharp.
    pub focus: Option<[f32; 3]>,
    pub light: [Vec4; 4],
    pub hour: Option<Hour>,
    pub fill: Option<[Vec4; 4]>,
    /// Common power multiplier. The authored emitter position, colour,
    /// shutter and wind keep advancing even while the switch is off.
    pub gain: f32,
    pub transforms: Vec<Mat4>,
    pub wind: f32,
    pub fire: f32,
    pub weather: crate::weather::Sample,
    pub fire_power: f32,
    /// Flames that are carried. None without somebody who carries one.
    pub flames: Vec<crate::renderer::Flame>,
    pub sparks: Vec<crate::renderer::Spark>,
    /// What a smith has just taken out of the fire, or still has in it.
    pub iron: Option<crate::renderer::Iron>,
    /// The waves that he makes in the pond, and how wet that has made him: so
    /// far up from his soles, in metres, and what is left of it, up to one.
    pub ripples: Option<crate::renderer::Ripples>,
    pub soaked: Vec4,
    /// A display of fireworks at this moment.
    pub show: Option<crate::show::Now>,
}

impl Pose {
    /// Those who have something on by now. The others keep their shape.
    pub(crate) fn people(&self) -> impl Iterator<Item = (&crate::people::Frame, u32)> {
        self.actors.iter().zip(self.dress.iter().copied())
    }

    /// Independent sources alter shadow direction and colour. Only the
    /// common master gain can be factored out of the path integral.
    pub fn scale_lamps(&mut self, key: f32, fill: f32) -> Result<()> {
        let lamp = self.fill.as_mut().context("scene has no second lamp")?;
        ensure!(
            [key, fill].into_iter().all(|v| (0.0..=10000.).contains(&v)),
            "invalid independent lamp power"
        );
        self.light[3] *= key;
        lamp[3] *= fill;
        Ok(())
    }
}

/// After upload the viewer needs the authored motion and part ordering,
/// not the CPU copies of the mesh, maps, planting tables or wind words.
/// The borrowed form is used during extraction before the GPU is ready.
pub struct Rig<P = Vec<Part>> {
    pub parts: P,
    walks: Vec<std::sync::Arc<crate::people::Walk>>,
    /// They come after everybody who walks on two legs.
    beasts: Vec<std::sync::Arc<crate::beasts::Build>>,
    dress: Vec<u32>,
    camera: Camera,
    aim: Vec3,
    light: [Vec4; 4],
    fill: Option<[Vec4; 4]>,
    track: Track,
    pub animated: bool,
    pub has_fires: bool,
    pub has_portal: bool,
}

impl Scene {
    pub(crate) fn rig_with<P>(&self, parts: P) -> Rig<P> {
        Rig {
            parts,
            walks: self.men().iter().map(|a| a.walk.clone()).collect(),
            beasts: self.actors.iter().filter_map(|a| a.beast.clone()).collect(),
            dress: self.actors.iter().map(|a| a.dress).collect(),
            camera: self.camera,
            aim: self.aim,
            light: self.light,
            fill: self.fill,
            track: self.track,
            animated: !self.wind.is_empty()
                || self.site.as_ref().is_some_and(|s| !s.patches.is_empty()),
            has_fires: !self.hearths().is_empty(),
            has_portal: self.portal.is_some(),
        }
    }

    pub fn rig(&self) -> Rig<&[Part]> {
        self.rig_with(&self.parts)
    }

    pub fn into_rig(mut self) -> Rig {
        self.slims()
    }

    pub fn pose(&self, time: Time) -> Result<Pose> {
        self.rig().pose(time)
    }
}

/// Where a part of a body is.
fn stands(part: &Part, frame: &crate::people::Frame) -> Mat4 {
    let root = frame.placement(part.kind == Kind::Head);
    if frame.facing.is_some() {
        root
    } else {
        part.placement * root
    }
}

impl<P: AsRef<[Part]>> Rig<P> {
    /// How each of the people walks, with the measures of his body.
    pub(crate) fn walks(&self) -> &[std::sync::Arc<crate::people::Walk>] {
        &self.walks
    }
    pub(crate) fn actors(&self) -> usize {
        self.walks.len() + self.beasts.len()
    }
    pub fn pose(&self, time: Time) -> Result<Pose> {
        self.pose_with_prop(time, 0.)
    }
    pub fn pose_with_prop(&self, time: Time, prop: f32) -> Result<Pose> {
        self.pose_at(time, prop, time.wind)
    }
    pub fn pose_at(&self, time: Time, prop: f32, seconds: f32) -> Result<Pose> {
        self.compose(time, prop, seconds, self.camera_at(time.camera)?, None)
    }

    pub(crate) fn camera_at(&self, phase: f32) -> Result<Camera> {
        if phase == 0. {
            return Ok(self.camera);
        }
        Camera::new(
            self.camera.eye.lerp(self.track.eye_end.into(), phase),
            self.aim.lerp(self.track.aim_end.into(), phase),
            self.camera.fov,
        )
    }

    /// The parts of this body go where it stands in the pose.
    pub(crate) fn follow(&self, pose: &mut Pose, actor: usize) {
        for (part, at) in self.parts.as_ref().iter().zip(&mut pose.transforms) {
            if matches!(part.kind, Kind::Head | Kind::Skinned) && part.actor == actor {
                *at = stands(part, &pose.actors[actor]);
            }
        }
    }

    /// Live input and recorded playback share a single transform pass.
    pub(crate) fn compose(
        &self,
        time: Time,
        prop: f32,
        seconds: f32,
        camera: Camera,
        driven: Option<Vec<crate::people::Frame>>,
    ) -> Result<Pose> {
        ensure!(
            seconds.is_finite() && seconds >= 0.,
            "invalid time for actor"
        );
        let actors = driven.unwrap_or_else(|| {
            let men = self.walks.iter().map(|w| w.sample(seconds));
            men.chain(self.beasts.iter().map(|b| b.waits())).collect()
        });
        ensure!(actors.len() == self.actors(), "incomplete actor pose");
        time.validate()?;
        ensure!((0.0..=1.).contains(&prop), "prop motion outside track");
        let track = self.track;
        let delta = Vec3::from(track.light_delta) * time.light;
        let mut light = self.light;
        light[0] += delta.extend(0.);
        light[3] *= 1. + time.light * (track.power_end - 1.);
        let transforms = self
            .parts
            .as_ref()
            .iter()
            .map(|part| match part.kind {
                Kind::Emitter => Mat4::from_translation(delta),
                Kind::Head | Kind::Skinned => stands(part, &actors[part.actor]),
                Kind::Rigid => {
                    let movement = part.motion.expect("validated rigid part");
                    movement.at(time, prop)
                }
                Kind::Object => AWAY,
                Kind::Static
                | Kind::Foliage
                | Kind::Interactive
                | Kind::Fill
                | Kind::Equipment
                | Kind::Droplet => part.placement,
            })
            .collect();
        Ok(Pose {
            marks: None,
            flesh: None,
            actors,
            dress: self.dress.clone(),
            unseen: vec![],
            hidden: vec![],
            focus: None,
            camera,
            light,
            hour: None,
            fill: self.fill,
            gain: 1.,
            transforms,
            wind: if self.animated { time.wind } else { 0. },
            // Existing recorded routes use the environment time in seconds.
            // Live playback also permits stopping the breeze independently.
            fire: if self.has_fires { time.wind } else { 0. },
            fire_power: 1.,
            flames: vec![],
            sparks: vec![],
            ripples: None,
            show: None,
            soaked: Vec4::ZERO,
            iron: None,
            weather: Default::default(),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::Path;

    #[test]
    fn dropping_upload_sources_preserves_random_access_playback() {
        for name in ["fixtures/room/room.json", "fixtures/elder/V01.treegen"] {
            let source = Scene::load(Path::new(name)).unwrap();
            let times = [0., 0.7, 0.09, 1., 0.];
            let snapshots = times.map(|t| source.pose(Time::at(t)).unwrap());
            let rig = source.into_rig();
            for (t, before) in times.into_iter().zip(snapshots) {
                let after = rig.pose(Time::at(t)).unwrap();
                assert_eq!(after.transforms, before.transforms);
                assert_eq!(after.camera, before.camera);
                assert_eq!(after.light, before.light);
                assert_eq!(after.wind, before.wind);
                assert_eq!(after.fire, before.fire);
            }
        }
    }

    #[test]
    fn hinge_preserves_pivot_and_arc_length() {
        let m = Motion {
            channel: Channel::Rigid,
            pivot: [1., 2., 0.],
            axis: [0., 0., 2.],
            degrees: 90.,
            translation: [0., 0., 0.],
        };
        m.validate().unwrap();
        let pivot = Vec3::from(m.pivot);
        for t in [0., 0.5, 1.] {
            let transform = m.matrix(t);
            assert!(transform.transform_point3(pivot).abs_diff_eq(pivot, 1e-6));
            assert!(
                (transform.transform_point3(pivot + Vec3::X).distance(pivot) - 1.).abs() < 1e-6
            );
        }
        assert!(
            m.matrix(1.)
                .transform_point3(pivot + Vec3::X)
                .abs_diff_eq(pivot + Vec3::Y, 1e-6)
        );
        assert!(Motion { axis: [0.; 3], ..m }.validate().is_err());
    }
    #[test]
    fn a_wheel_turns_by_the_clock_and_runs_evenly_after_a_day() {
        let wheel = Motion {
            channel: Channel::Wheel,
            pivot: [3., 0., 1.],
            axis: [0., 1., 0.],
            degrees: -44.,
            translation: [0., 0., 0.],
        };
        wheel.validate().unwrap();
        let at = |wheel_: f64| {
            let time = Time {
                rigid: 0.7,
                wheel: wheel_,
                ..Time::default()
            };
            wheel.at(time, 0.4)
        };
        assert_eq!(at(0.), Mat4::IDENTITY);
        // A quarter of a turn, and the same one after a thousand whole ones.
        let quarter = 90. / 44.;
        let rim = Vec3::new(5., 0., 1.);
        for whole in [0., 1000.] {
            let seen = at(quarter + whole * 360. / 44.).transform_point3(rim);
            assert!(seen.abs_diff_eq(Vec3::new(3., 0., 3.), 1e-3), "{seen}");
        }
        let long = 80000.;
        let step = at(long + 0.016).transform_point3(rim) - at(long).transform_point3(rim);
        assert!((step.length() - 2. * 44f32.to_radians() * 0.016).abs() < 1e-4);
    }
    #[test]
    fn moving_emitter_stays_coincident() {
        let s = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        let rest = s.pose(Time::default()).unwrap();
        assert!(rest.transforms.iter().all(|m| *m == Mat4::IDENTITY));
        let p = s
            .parts
            .iter()
            .position(|p| p.kind == Kind::Emitter)
            .unwrap();
        let middle = s.pose(Time::at(0.5)).unwrap();
        assert_ne!(middle.light[0], rest.light[0]);
        let moved = middle.transforms[p] * s.light[0].truncate().extend(1.);
        assert!(
            moved
                .truncate()
                .abs_diff_eq(middle.light[0].truncate(), 1e-6)
        );
        assert!(s.pose(Time::at(1.1)).is_err());
    }
}
