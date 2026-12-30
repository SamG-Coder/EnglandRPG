//! Mapped storage for the blood of an encounter, read through its address.
//! The fight hands over only what changed, and only after the last picture
//! has retired, so nothing is copied twice and no pass waits for it.
use super::*;
use crate::{
    combat::Marks,
    scene::{AT_FIRST, ROOMS, Rooms},
};

/// Contact group of a surface that blood cannot stay on.
const CLEAN: u32 = 7;
/// The bits of a group and of a room.
const GROUPS: u32 = 7 << 11 | (ROOMS as u32 - 1) << 15;

/// Contact group of a part, as contact.glsl reads it: the player himself,
/// somebody else, a blade, and zero for the ground and all that stands on it.
/// Above it is the room of whoever has one for his blood.
pub(super) fn group(kind: Kind, actor: usize, rooms: &Rooms) -> u32 {
    let own = match kind {
        Kind::Skinned | Kind::Head if actor == 0 => 1,
        Kind::Skinned | Kind::Head => 2,
        Kind::Equipment => 3,
        Kind::Droplet => CLEAN,
        _ => 0,
    };
    let room = rooms.iter().position(|who| *who == Some(actor));
    match own {
        1..=3 => room.map_or(CLEAN << 11, |room| own << 11 | (room as u32) << 15),
        _ => own << 11,
    }
}

pub(super) struct Stains {
    storage: Buffer,
    /// Everybody's own surfaces, by their number in the scene.
    parts: Vec<(usize, Kind, usize)>,
    /// Who has which room, as the last picture has shown it.
    pub rooms: Rooms,
    moved: bool,
}

impl Stains {
    pub fn new(g: &Arc<Gpu>, s: &Scene) -> Result<Self> {
        let usage = Usage::STORAGE_BUFFER | Usage::SHADER_DEVICE_ADDRESS;
        let storage = Buffer::new(g, Marks::BYTES as u64, usage, true)?;
        storage.patch(Marks::blank)?;
        let own = |p: &Part| matches!(p.kind, Kind::Skinned | Kind::Head | Kind::Equipment);
        let parts = s.parts.iter().enumerate().filter(|(_, p)| own(p));
        Ok(Self {
            storage,
            parts: parts.map(|(i, p)| (i, p.kind, p.actor)).collect(),
            rooms: AT_FIRST,
            moved: false,
        })
    }

    /// The row of the frame that leads a shader here: the address, a bit for
    /// stained people and one for the ground, and the time. Zero while nobody
    /// has bled.
    pub fn collect(&mut self, marks: Option<&Marks>) -> Result<UVec4> {
        let Some(marks) = marks else {
            return Ok(UVec4::ZERO);
        };
        let (mut stained, mut now, mut rooms) = (0, 0f32, self.rooms);
        self.storage
            .patch(|write| (stained, now, rooms) = marks.deliver(write))?;
        self.moved |= rooms != self.rooms;
        self.rooms = rooms;
        let ptr = self.storage.address();
        Ok(UVec4::new(
            ptr as u32,
            (ptr >> 32) as u32,
            stained,
            now.to_bits(),
        ))
    }

    /// Lead everybody's surfaces to the room that he has now. Returns whether
    /// any of them has another one than before.
    pub(super) fn settle(&mut self, objects: &mut [Transform]) -> bool {
        let moved = std::mem::take(&mut self.moved);
        if moved {
            for &(i, kind, actor) in &self.parts {
                let flags = &mut objects[i].flags.w;
                *flags = *flags & !GROUPS | group(kind, actor, &self.rooms);
            }
        }
        moved
    }
}
