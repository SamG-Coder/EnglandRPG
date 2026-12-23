//! What the pictures of a list cost. `{"time": ["name", seconds]}` counts
//! the ones that follow, whatever happens in them. Each is waited for, so
//! the card and the processor stand side by side and never overlap.
use crate::clock::{self, Row};
use serde_json::{Value, json};
use std::collections::BTreeMap;

struct Picture {
    gpu: f64,
    host: f64,
    cpu: Row,
    passes: Row,
}

struct Watch {
    name: String,
    left: u32,
    pictures: Vec<Picture>,
}

#[derive(Default)]
pub(super) struct Times(Vec<Watch>);

impl Times {
    /// Counts so many pictures from the next one on.
    pub fn begin(&mut self, name: &str, count: u32) {
        clock::start();
        self.0.push(Watch {
            name: name.into(),
            left: count,
            pictures: Vec::with_capacity(count as usize),
        });
    }

    /// A picture is done. `gpu` is what the card needed for it.
    pub fn take(&mut self, gpu: f64, passes: &Row) {
        let cpu = clock::take();
        let host = cpu.iter().filter(|(name, _)| *name != "wait");
        let host = host.map(|(_, ms)| ms).sum();
        for watch in self.0.iter_mut().filter(|w| w.left > 0) {
            watch.left -= 1;
            watch.pictures.push(Picture {
                gpu,
                host,
                cpu: cpu.clone(),
                passes: passes.clone(),
            });
        }
    }

    pub fn report(&self) -> Option<Value> {
        let report = |w: &Watch| {
            let of = |pick: fn(&Picture) -> f64| ranks(w.pictures.iter().map(pick).collect());
            let mean = |pick: fn(&Picture) -> &Row| means(w.pictures.iter().map(pick));
            json!({
                "pictures": w.pictures.len(), "missing": w.left,
                "gpu": of(|p| p.gpu), "host": of(|p| p.host),
                "cpu": mean(|p| &p.cpu), "passes": mean(|p| &p.passes),
                "worst": worst(&w.pictures),
            })
        };
        let all: BTreeMap<_, _> = self.0.iter().map(|w| (&w.name, report(w))).collect();
        (!all.is_empty()).then(|| json!(all))
    }
}

/// Median, p95 and p99 by the nearest rank, as in tools/bench.py.
fn ranks(mut ms: Vec<f64>) -> [f64; 3] {
    ms.sort_by(f64::total_cmp);
    [50, 95, 99].map(|p| {
        let at = (ms.len() * p).div_ceil(100).saturating_sub(1);
        ms.get(at).copied().unwrap_or(0.)
    })
}

/// The four slowest pictures, and whatever took a millisecond of them or more.
fn worst(pictures: &[Picture]) -> Vec<Value> {
    let mut order = Vec::from_iter(0..pictures.len());
    let long = |i: &usize| pictures[*i].gpu.max(pictures[*i].host);
    order.sort_by(|a, b| long(b).total_cmp(&long(a)));
    let slow = |row: &Row| -> BTreeMap<_, _> {
        let slow = row.iter().filter(|(_, ms)| *ms >= 1.);
        slow.copied().collect()
    };
    let tell = |&i: &usize| {
        let p = &pictures[i];
        json!({ "picture": i, "gpu": p.gpu, "host": p.host, "cpu": slow(&p.cpu), "passes": slow(&p.passes) })
    };
    order.iter().take(4).map(tell).collect()
}

fn means<'a>(rows: impl ExactSizeIterator<Item = &'a Row>) -> BTreeMap<&'static str, f64> {
    let share = 1. / rows.len().max(1) as f64;
    let mut sum = BTreeMap::new();
    for (name, ms) in rows.flatten() {
        *sum.entry(*name).or_default() += share * ms;
    }
    sum
}

#[test]
fn only_the_pictures_after_the_beginning_count() {
    let mut times = Times::default();
    times.take(9., &vec![]);
    assert!(times.report().is_none());
    times.begin("walk", 3);
    for (gpu, sky) in [(4., 1.), (2., 3.), (3., 2.), (50., 50.)] {
        times.take(gpu, &vec![("sky", sky)]);
    }
    let walk = &times.report().unwrap()["walk"];
    assert_eq!(walk["pictures"], 3);
    assert_eq!(walk["gpu"], json!([3., 4., 4.]));
    assert!((walk["passes"]["sky"].as_f64().unwrap() - 2.).abs() < 1e-9);
    assert_eq!(walk["worst"][0]["picture"], 0);
    assert_eq!(walk["worst"].as_array().unwrap().len(), 3);
}
