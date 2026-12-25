//! Bounded visibility reports for art reviews. The same primary-hit tags
//! drive temporal history. Aggregate them after the fence instead of
//! keeping depth, motion, colour and hit buffers for every camera.
use super::{Renderer, object_number, read_field};
use crate::{
    nvidia::layers::{COUNT, Layer},
    scene::Scene,
};
use anyhow::{Result, ensure};
use serde_json::{Value, json};

pub struct Survey {
    // Indexed by the one-based film ID. Placed geometry counts towards
    // the original prototype even beyond 65,535 visible instances.
    part: Vec<usize>,
    count: usize,
    turf_address: Option<u32>,
}

#[derive(Default, Clone, Copy)]
struct Span {
    hits: u32,
    lo: [u32; 2],
    hi: [u32; 2],
}

impl Span {
    fn add(&mut self, pixel: [u32; 2]) {
        if self.hits == 0 {
            self.lo = pixel;
            self.hi = pixel;
        }
        self.hits += 1;
        for (k, v) in pixel.into_iter().enumerate() {
            self.lo[k] = self.lo[k].min(v);
            self.hi[k] = self.hi[k].max(v);
        }
    }
    fn row(self, key: u32) -> [u32; 6] {
        [
            key, self.hits, self.lo[0], self.lo[1], self.hi[0], self.hi[1],
        ]
    }
}

impl Survey {
    pub fn new(scene: &Scene) -> Self {
        let count = scene.parts.len();
        let mut part: Vec<_> = (0..=count).collect();
        if let Some(site) = &scene.site {
            part.extend(site.instances.iter().map(|p| p.prototype + 1));
        }
        let turf_address = scene
            .paired_ground()
            .then(|| 2 + 3 * scene.maps[0] * scene.maps[1]);
        Self {
            part,
            count,
            turf_address,
        }
    }

    pub fn frame(&self, r: &mut Renderer) -> Result<Value> {
        ensure!(r.valid, "no displayed image");
        let f = &r.film;
        let hits = read_field::<[u32; 4]>(&r.g, &mut r.q, &f.hits)?;
        let mut parts = vec![Span::default(); self.count + 1];
        for (i, h) in hits.iter().enumerate() {
            let id = object_number(h[2]) as usize;
            ensure!(id < self.part.len(), "unknown film instance {id}");
            parts[self.part[id]].add([i as u32 % f.w, i as u32 / f.w]);
        }
        let visible: Vec<_> = parts
            .iter()
            .enumerate()
            .filter(|(_, span)| span.hits > 0)
            .map(|(id, span)| span.row(id as u32))
            .collect();
        let mut report = json!({"parts":visible});
        if !r.mode().neural().is_some_and(|n| n.layers.enabled) {
            return Ok(report);
        }
        let mut tiles = [Span::default(); 128];
        let mut turf = Span::default();
        let mut layers = [[0u32; 5]; COUNT];
        for (i, word) in read_field::<u32>(&r.g, &mut r.q, &f.layers)?
            .into_iter()
            .enumerate()
        {
            let id = if word & (1 << 12) != 0 {
                Layer::Grass as usize
            } else {
                (word & 31) as usize
            };
            let paths = (word >> 29) as usize;
            let key = ((word >> 13) & 255) as usize;
            ensure!(
                id < COUNT && matches!(paths, 0 | 1 | 2 | 4) && key <= 128,
                "invalid layer record"
            );
            layers[id][paths] += 1;
            if key != 0 {
                let slot = key - 1;
                let pixel = [i as u32 % f.w, i as u32 / f.w];
                // Both ground maps can contribute to a single primary hit.
                let address = (r.place.material_layers.0[slot / 4][slot % 4] >> 5) - 1;
                let fraction = (word >> 5) & 255;
                if self.turf_address.is_some() && address == 0 && fraction > 0 {
                    turf.add(pixel);
                }
                if fraction < 255 {
                    tiles[slot].add(pixel);
                }
            }
        }
        let mut maps: Vec<_> = tiles
            .iter()
            .enumerate()
            .filter(|(_, span)| span.hits > 0)
            .map(|(i, span)| span.row((r.place.material_layers.0[i / 4][i % 4] >> 5) - 1))
            .collect();
        if let Some(address) = self.turf_address.filter(|_| turf.hits > 0) {
            maps.push(turf.row(address));
        }
        report["maps"] = json!(maps);
        for (layer, bins) in Layer::ALL.into_iter().zip(layers) {
            if bins.iter().sum::<u32>() > 0 {
                report["paths"][layer.name()] = json!(bins);
            }
        }
        Ok(report)
    }
}
