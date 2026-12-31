//! Finds the keys of the crafts from what is wished for in the data, so that
//! no arm is bent as it would hurt (`people::stroke::search`). They are printed
//! as the data want them.
use super::*;
use crate::people::stroke::search::Wish;
use serde_json::{Value, json};

fn three(it: &Value) -> [f32; 3] {
    serde_json::from_value(it.clone()).unwrap()
}

/// The keys as they are wished for, and the way of the tip.
fn wishes(craft: &Craft) -> (Vec<Key>, Vec<(f32, Vec3)>) {
    let (mut keys, mut tips): (Vec<Key>, Vec<(f32, Vec3)>) = (vec![], vec![]);
    let long = craft._tip;
    let mut grip = None;
    for it in &craft._wish {
        let at = it["at"].as_f64().unwrap() as f32;
        if let Some(k) = it["same"].as_u64() {
            keys.push(Key {
                at,
                ..keys[k as usize]
            });
            tips.push((at, tips[k as usize].1));
            continue;
        }
        let [hand, tip] = ["hand", "tip"].map(|name| Vec3::from(three(&it[name])));
        let trunk: [f32; 2] = serde_json::from_value(it["trunk"].clone()).unwrap();
        let way = (tip - hand) * long.signum();
        let grip = *grip.get_or_insert(long - long.signum() * way.length());
        keys.push(Key {
            at,
            hand: hand.into(),
            along: way.normalize().into(),
            palm: [0.8, 0.2, -0.5],
            elbow: [-0.25, 0.30, -0.92],
            trunk,
            grip,
        });
        tips.push((at, tip));
    }
    if keys.len() == 1 {
        // He only stands there with it.
        keys.push(Key { at: 0.5, ..keys[0] });
        tips.push((0.5, tips[0].1));
    }
    (keys, tips)
}

fn tip(tips: &[(f32, Vec3)], at: f32) -> Vec3 {
    let k = tips
        .partition_point(|it| it.0 <= at)
        .clamp(1, tips.len() - 1);
    let ((a, p), (b, q)) = (tips[k - 1], tips[k]);
    p.lerp(q, part(a, b, at))
}

fn written(keys: &[Key]) -> Value {
    let round = |v: &[f32]| -> Vec<f64> {
        v.iter()
            .map(|x| (f64::from(*x) * 1e3).round() / 1e3)
            .collect()
    };
    keys.iter()
        .map(|k| {
            json!({"at": round(&[k.at])[0], "hand": round(&k.hand), "along": round(&k.along),
                "palm": round(&k.palm), "elbow": round(&k.elbow), "trunk": round(&k.trunk),
                "grip": round(&[k.grip])[0]})
        })
        .collect()
}

#[test]
#[ignore = "finds new keys and prints them"]
fn find_the_crafts() {
    let only = std::env::var("CRAFT").ok();
    for craft in &ALL.crafts {
        if craft._wish.is_empty() || only.as_ref().is_some_and(|it| *it != craft.id) {
            continue;
        }
        let (keys, tips) = wishes(craft);
        let last = keys.len() - 1;
        let deep = craft.deep.unwrap_or(DEEPEST);
        let long = Vec3::Z * craft._tip;
        let pair: Vec<usize> = if craft.left.is_some() {
            vec![0, 1]
        } else {
            vec![0]
        };
        let wish = Wish {
            keys: &keys,
            round: craft.round,
            alike: &[(0, last)],
            strict: &|_| Some(0.8),
            ends: if craft._tip > 0. {
                [Vec3::ZERO, long]
            } else {
                [long, Vec3::Z * 0.7]
            },
            hands: &pair,
            pose: &|keys, round, walk, frame, at| {
                let key = Key::between(keys, at);
                let mut held = key.held();
                held.round = round[0];
                let other = craft.left.map(|along| Held {
                    at: held.at + along,
                    round: round[1],
                    ..held
                });
                let missed = hold(walk, frame, key.trunk(deep), [Some(held), other]);
                (placed(frame, held.thing), missed)
            },
            also: &|at, thing| {
                let off = thing.transform_point3(long).distance(tip(&tips, at));
                let down = craft._down.map_or(0., |axis| {
                    let looks = thing.transform_vector3(axis.into());
                    (looks.angle_between(Vec3::NEG_Z).to_degrees() / 25.).powi(2)
                });
                (off / 0.06).powi(2) + down
            },
        };
        let (worth, found, round) = wish.best(7_000);
        println!(
            "CRAFT {}",
            json!({"id": craft.id, "worth": worth, "round": round, "keys": written(&found)})
        );
        let Some(reach) = &craft._reach else { continue };
        // The left hand by itself, while the right one does its work.
        let key = |at: f32| Key {
            at,
            hand: three(&reach["hand"]),
            along: Vec3::from(three(&reach["along"])).normalize().into(),
            palm: three(&reach["palm"]),
            elbow: [0.25, 0.30, -0.92],
            trunk: found[0].trunk,
            grip: reach["grip"].as_f64().unwrap_or(0.) as f32,
        };
        let end = found[last].at;
        let own = [key(0.), key(0.5 * end), key(end)];
        let wish = Wish {
            keys: &own,
            round: [0.; 2],
            alike: &[(0, 2)],
            strict: &|_| Some(1.),
            ends: [Vec3::Z * -0.04, Vec3::Z * 0.04],
            hands: &[1],
            pose: &|keys, _, walk, frame, at| {
                let right = Key::between(&found, at);
                let left = Key::between(keys, at).held();
                let hands = [Some(right.held()), Some(left)];
                let missed = hold(walk, frame, right.trunk(deep), hands);
                (placed(frame, left.thing), missed)
            },
            also: &|_, _| 0.,
        };
        let (worth, keys, _) = wish.best(5_000);
        println!(
            "CRAFT {}",
            json!({"id": craft.id, "worth": worth, "other": written(&keys)})
        );
    }
}
