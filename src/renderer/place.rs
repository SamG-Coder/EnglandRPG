//! What the card holds of one place. All else belongs to the window and stays
//! when he comes from one place into the next. A place can be made beside a
//! game that is played in another one.
use super::*;
use crate::{gpu::gentle, scene::slim::Source};

/// So many people get into their pose behind one picture of another place.
const FEW: usize = 3;

/// What the programs are made for. Places of the same form take turns with
/// them.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Form {
    pub map_bias: u32,
    pub threads: bool,
    pub glass: bool,
    pub fill: bool,
    pub outdoor: bool,
    pub fire: bool,
    pub free_canopy: bool,
    pub portal: bool,
    pub armed: bool,
    /// Only the living village has small things, and only there the sun moves
    /// and the eyes get used to the light.
    pub living: bool,
    pub people: bool,
    /// A lake or a wide river lies here, see `Role::Water` in section.rs.
    pub broad_water: bool,
}

pub struct Place {
    pub form: Form,
    /// Those that it needs, if the place before it was made for others. After
    /// that they are those of that place.
    pub(super) programs: Option<Programs>,
    pub world: World,
    pub(super) cache: Option<Cache>,
    pub(super) pose: Pose,
    pub(super) loaded: Pose,
    pub(super) old_wind: f32,
    pub(super) transforms: Buffer,
    pub(super) objects: Vec<Transform>,
    pub(super) material_layers: crate::scene::layer_index::Index,
    pub(super) moving_parts: Vec<history::Receiver>,
    pub(super) portal: Option<crate::scene::Portal>,
    /// Louvres that smoke.
    pub(super) smokes: Vec<Vec4>,
    /// Where the soil is clay, and where the place lies and how clear its air
    /// is, see site.rs.
    pub(super) clay: Vec4,
    pub(super) stands: Vec4,
    /// What a lens scatters here.
    pub(super) lens: Vec4,
    /// The hearths, and how many fires the field has room for.
    pub(super) fires: Vec<Vec4>,
    pub(super) fire_places: usize,
    pub(super) fire_field: Buffer,
    pub(super) fire_state: fire::State,
    pub(super) surveyed: bool,
    pub(super) stains: Option<stains::Stains>,
    pub(super) water: Option<ripples::Water>,
    pub(super) terrain: terrain::Terrain,
    pub(super) interiors: Vec<crate::site::Interior>,
    pub(super) reflector: Vec4,
}

/// The most triangles that share a structure which is built beside a game.
const SHARE: u32 = 1_500_000;

impl Place {
    /// The queue says whether this happens beside a game.
    pub fn new<'s>(
        g: &Arc<Gpu>,
        q: &mut Queue,
        s: impl Into<Source<'s>>,
        settings: Settings,
    ) -> Result<Self> {
        Self::take(g, q, s.into(), settings)
    }

    fn take(g: &Arc<Gpu>, q: &mut Queue, mut s: Source<'_>, settings: Settings) -> Result<Self> {
        let level = settings.micromap.unwrap_or_else(|| {
            g.opacity
                .as_ref()
                .map_or(0, |support| support.max_level.min(5))
        });
        let glass = s.vertices.iter().any(|v| v.uv.z == -2. || v.uv.w > 1.);
        let field_edges = s.site.is_some();
        crate::load_mark("geometry flags");
        let threads = settings.threads && g.swept && s.hair.is_some();
        let people = s.people().is_some();
        let cache = Cache::new(g, q, &s, threads, settings.mesh_cache_mib)?;
        let stream_prefix = cache.as_ref().map_or(0, Cache::prefix);
        let ground = terrain::Plan::new(g, &s, settings.temporal)?;
        let map_bias = ground.map_bias();
        // Its images go with all the others as soon as the card has them.
        let terrain = terrain::Terrain::new(g, q, &s, ground)?;
        crate::load_mark("ground images");
        // Nobody sees them before he comes, and then only a few at a time.
        let absent = if q.is_beside() { s.heavy() } else { vec![] };
        let mut world = World::upload(
            g,
            q,
            s.again(),
            crate::accel::UploadOptions {
                stream_prefix,
                micromap: level,
                coverage: settings.temporal
                    && settings.dlss == crate::dlss::Mode::REFERENCE
                    && settings.coverage > 0
                    && !field_edges,
                filtered_maps: settings.temporal,
                map_bias,
                join: settings.join,
                most: q.is_beside().then_some(SHARE),
                threads,
                absent,
            },
        )?;
        crate::load_mark("world uploaded");
        let s: &Scene = &s;
        let pose = s.pose(Time::default())?;
        let mut objects = placed(&s.parts, &world.prefix_offsets, &pose.transforms);
        if let Some(site) = &s.site {
            objects.reserve(site.instances.len());
            for p in &site.instances {
                // Outdoor edges use actual subpixel rays. The otherwise
                // unused coverage offset tags a scaled or sloped placement
                // and carries its base id for half-float reflection keys.
                let mut flags = objects[p.prototype].flags;
                flags.y = 0x8000_0000 | (p.prototype as u32 + 1);
                flags.w |= (p.look as u32) << 15;
                objects.push(Transform {
                    current: p.matrix,
                    previous: p.matrix,
                    flags,
                });
            }
        }
        // Only the wind solver's rooted patches share blade irradiance.
        // The placement bit and the low prototype bits stay unchanged.
        for slot in world.stem_slots() {
            objects[slot].flags.y |= 0x4000_0000;
        }
        let transforms = Buffer::new(
            g,
            (objects.len() * size_of::<Transform>()) as u64,
            Usage::STORAGE_BUFFER,
            true,
        )?;
        transforms.write(&objects)?;
        // Same dimensions as fire_grid.glsl. The field is in world space
        // and never resized with the window.
        let fire_places = fire::places(s);
        let fire_field = Buffer::new(
            g,
            (fire_places as u64 * (FIRE_WORDS + REACH_WORDS) * 16).max(16),
            Usage::STORAGE_BUFFER | Usage::TRANSFER_SRC,
            false,
        )?;
        world.report["terrain_image_bytes"] = terrain.allocated_bytes().into();
        Ok(Self {
            form: Form {
                map_bias: world.map_bias,
                threads,
                glass,
                fill: s.fill.is_some(),
                outdoor: s.site.is_some(),
                fire: fire_places > 0,
                free_canopy: !s.wind.is_empty() && s.portal.is_none(),
                portal: s.portal.is_some(),
                armed: s.armed(),
                living: s.lives(),
                people,
                broad_water: (s.parts.iter())
                    .any(|p| p.layer == Some(crate::nvidia::layers::Layer::Water)),
            },
            programs: None,
            world,
            cache,
            loaded: pose.clone(),
            pose,
            old_wind: 0.,
            transforms,
            objects,
            material_layers: s.layers,
            moving_parts: history::Receiver::moving_parts(s),
            portal: s.portal,
            smokes: (s.site.as_ref()).map_or(vec![], |site| {
                site.smokes.iter().copied().map(Vec4::from).collect()
            }),
            clay: (s.site.as_ref()).map_or(Vec4::ZERO, |site| site.clay.into()),
            lens: (s.site.as_ref()).map_or(Vec4::ZERO, |site| Vec4::X * site.glare),
            stands: (s.site.as_ref()).map_or(Vec4::ZERO, |site| {
                glam::Vec3::from(site.stands).extend(site.clear)
            }),
            fires: s.hearths().iter().copied().map(Vec4::from).collect(),
            fire_places,
            fire_field,
            fire_state: fire::State::default(),
            surveyed: false,
            stains: s.armed().then(|| stains::Stains::new(g, s)).transpose()?,
            water: (s.site.as_ref())
                .filter(|site| site.pond.is_some())
                .map(|_| ripples::Water::new(g))
                .transpose()?,
            terrain,
            interiors: s
                .site
                .as_ref()
                .map_or_else(Vec::new, |site| site.interiors.clone()),
            reflector: reflector_bounds(s),
        })
    }
}

/// He goes from one place into the next between two pictures.
pub struct Over {
    /// What has to be added to a place there for the same place here.
    pub by: glam::Vec3,
    /// Whoever goes on here: his numbers there and here.
    pub who: Vec<[usize; 2]>,
}

impl Place {
    /// It can take the place of one with that form from now on.
    pub fn suits(&mut self, g: &Arc<Gpu>, settings: Settings, before: Form) -> Result<()> {
        if self.form != before {
            self.programs = Some(Programs::new(g, settings, self.form)?);
        }
        Ok(())
    }

    /// How it looks now.
    pub fn pose(&self) -> &Pose {
        &self.pose
    }

    /// Everybody is in this pose from now on, and his clothes hang still. Then
    /// little is left to do in the first picture that shows them.
    pub fn poses(&mut self, q: &mut Queue, mut pose: Pose) -> Result<()> {
        self.world.gathers(&mut pose)?;
        // Beside a game the card takes only a few people behind each picture.
        let all = pose.actors.len();
        let few = if gentle::is_on() { FEW } else { all.max(1) };
        let mut part = pose.clone();
        // The past of a pose is a place of its own, so there is one more after
        // the last of them.
        for turn in 1..=all.div_ceil(few).max(1) + 1 {
            part.dress.clone_from(&pose.dress);
            part.dress.truncate(turn * few);
            self.world.start_clothing(&part)?;
            q.begin()?;
            self.world.update(q, &part, part.wind, false)?;
            q.finish(None)?;
        }
        self.stand(&pose)?;
        self.loaded.clone_from(&pose);
        self.pose = pose;
        Ok(())
    }

    /// Nothing has moved to get there.
    fn stand(&mut self, pose: &Pose) -> Result<()> {
        let dynamic = &mut self.objects[..pose.transforms.len()];
        for (p, &mat) in dynamic.iter_mut().zip(&pose.transforms) {
            (p.previous, p.current) = (mat, mat);
        }
        self.transforms.write_prefix(dynamic)
    }
}

impl Renderer {
    /// What the last picture has shown.
    pub fn shown(&self) -> &Pose {
        &self.place.loaded
    }

    /// He goes on in another place from the next picture on. `first` is the
    /// last picture as it would have been there, so that the next one follows
    /// it like any other one. The place before comes back.
    pub fn goes_over(&mut self, place: &mut Place, mut first: Pose, over: &Over) -> Result<()> {
        let mut eye = self.camera;
        eye.eye += over.by;
        self.exchange(place)?;
        let before = place;
        for who in &over.who {
            let there = &mut before.world;
            self.place.world.takes_over(there, *who, over.by)?;
        }
        let last = &before.loaded;
        first.camera = last.camera;
        first.camera.eye += over.by;
        // The light and the weather are those of the same world.
        (first.light, first.fill, first.hour) = (last.light, last.fill, last.hour);
        (first.weather, first.wind) = (last.weather, last.wind);
        (first.gain, first.fire_power) = (last.gain, last.fire_power);
        before.world.is_left()?;
        self.place.poses(&mut self.q, first)?;
        self.place.old_wind = f32::NAN;
        self.camera = eye;
        Ok(())
    }

    /// Show another place from now on. The one before comes back.
    fn exchange(&mut self, place: &mut Place) -> Result<()> {
        ensure!(
            !self.q.pending(),
            "the card still works on the place before"
        );
        let own = (place.form != self.place.form).then(|| {
            let forms = [place.form, self.place.form];
            let why = || format!("that place needs other programs: {forms:?}");
            place.programs.take().with_context(why)
        });
        let own = own.transpose()?;
        std::mem::swap(&mut self.place, place);
        // What he leaves keeps those that it needs, for he can come back.
        place.programs = own.map(|own| std::mem::replace(&mut self.programs, own));
        self.bind();
        Ok(())
    }

    pub(super) fn bind(&self) {
        self.programs.bind(&self.place, &self.film, &self.sky);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::gpu::{gentle::gently, slice};

    #[test]
    #[ignore = "requires Vulkan ray queries and validation"]
    fn a_place_that_is_made_beside_a_game_looks_the_same() -> Result<()> {
        let room = ["fixtures/room/room.json"].map(str::to_owned);
        let o = crate::Options::parse(room.into_iter())?;
        let g = Gpu::new(None, true, &o.adapter)?;
        let scene = Scene::load(&o.path)?;
        let mut r = Renderer::new(&g, &scene, 320, 240, o.settings)?;
        let picture = |r: &mut Renderer| -> Result<Vec<[f32; 4]>> {
            r.reset_history();
            for _ in 0..4 {
                r.render(1, true, None)?;
            }
            r.capture().map(|it| it.rgb)
        };
        picture(&mut r)?;
        let first = picture(&mut r)?;
        assert!(picture(&mut r)? == first, "it never looks the same twice");
        let (hatch, slices) = slice::hatch();
        let mut place = std::thread::scope(|scope| -> Result<Place> {
            // It goes with this closure, so that nobody waits for a failed one.
            let slices = slices;
            let (scene, g, settings) = (&scene, r.g.clone(), r.settings);
            let work = scope.spawn(move || -> Result<Place> {
                let mut q = Queue::beside(&g, hatch)?;
                gently(|| Place::new(&g, &mut q, scene, settings))
            });
            let mut sent = 0;
            while !work.is_finished() {
                r.render(1, true, None)?;
                if let Some(slice) = slices.next() {
                    slice.send(&r.g)?;
                    sent += 1;
                }
            }
            assert!(sent > 2, "{sent} slices");
            work.join().unwrap()
        })?;
        for _ in 0..2 {
            r.exchange(&mut place)?;
            assert!(picture(&mut r)? == first);
        }
        drop(place);
        r.place.form.glass ^= true;
        let mut other = Place::new(&g, &mut r.q, &scene, o.settings)?;
        assert!(r.exchange(&mut other).is_err());
        Ok(())
    }
}
