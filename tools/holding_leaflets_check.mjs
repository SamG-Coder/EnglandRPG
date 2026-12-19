// CPU checks of material and coverage invariants. No rendering or writes.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { detailElder, elderAtlas } from './holding_leaflets.mjs'

const [input, overlay] = process.argv.slice(2)
if (!input) throw Error('node tools/holding_leaflets_check.mjs ORIGINAL_DIRECTORY [OVERLAY_DIRECTORY]')
const read = (path, file) => readFileSync(join(path, 'trees', file))
const digest = bytes => createHash('sha256').update(bytes).digest('hex')
const metadata = path => JSON.parse(read(path, 'species.json'))
const { abs, max, min, PI, sqrt } = Math
const mean = a => a.reduce((s, x) => s + x, 0) / a.length
const deviation = a => {
  const m = mean(a)
  return sqrt(mean(a.map(x => (x - m) ** 2)))
}
const linear = Array.from({ length: 256 }, (_, i) =>
  i <= 10 ? i / (255 * 12.92) : ((i / 255 + .055) / 1.055) ** 2.4)

// Single green channel of the flat, front-facing groove_v1 material
// (material.glsl). Return f, so a light and a view can exchange places.
// Use albedo at unit vertex tint. Do not include scene visibility.
const smooth = z => z >= .16 ? 1 : (z / .16) ** 2 * (3 - 2 * z / .16)
const g1 = (z, a) => 2 * z / (z + sqrt(z * z + a * a * (1 - z * z)))
function response(n, green, rough, eye, sun) {
  const [x, y, c] = n
  const t = Math.hypot(x, y) / (1 + c)
  const m = t / (1 + t)
  const l = (1 - t * t) / (2 + t + t * t)
  const b = ([u, v, z]) => smooth(z) * (min(1, max(0, -(u * x + v * y) / (c * z))) - m)
  const gain = (1 + l * b(eye) * b(sun) / max(m, 1e-6)) / (1 + l * min(m, .048 * (.5 - m)))
  const diffuse = green * .964 * .74 / PI * gain
  const a = rough * rough, i = sun[2], o = eye[2]
  const h = (i + o) / Math.hypot(eye[0] + sun[0], eye[1] + sun[1], i + o)
  const d = a * a / (PI * (1 + (a * a - 1) * h * h) ** 2)
  const gi = g1(i, a), go = g1(o, a)
  const specular = .036 * d * (gi * go / (gi + go - gi * go)) / (4 * o * i)
  return { total: diffuse + specular, specular }
}

function sample(atlas, offsets) {
  const { albedo, normal, orm } = atlas
  const rgb = [[], [], []], tilts = [], roughness = [], peak = [], shoulder = []
  const eye = [.6, 0, .8], reflected = [-.6, 0, .8], side = [0, .8, .6]
  for (const k of offsets) {
    for (let i = 0; i < 3; ++i) rgb[i].push(linear[albedo[k + i]])
    const unit = [0, 1, 2].map(i => normal[k + i] / 127.5 - 1)
    const len = Math.hypot(...unit)
    assert.ok(abs(len - 1) < .008 && unit[2] > .90, 'invalid tangent normal')
    const n = unit.map(x => x / len)
    tilts.push(Math.acos(n[2]) * 180 / PI)
    const r = orm[k + 1] / 255
    roughness.push(r)
    const g = linear[albedo[k + 1]]
    const f = response(n, g, r, eye, side)
    const back = response(n, g, r, side, eye)
    assert.ok(f.total > 0 && abs(f.total - back.total) < 1e-12, 'reciprocity')
    peak.push(response(n, g, r, eye, reflected).specular)
    shoulder.push(f.specular)
  }
  tilts.sort((a, b) => a - b)
  return {
    rgb: rgb.map(mean), spread: deviation(rgb[1]),
    tilt: tilts[Math.floor(tilts.length * .95)],
    rough: mean(roughness), peak: mean(peak), shoulder: mean(shoulder),
  }
}

function verify(id, old, fresh) {
  const a = elderAtlas(old), b = elderAtlas(fresh)
  assert.equal(a.offset, b.offset)
  assert.equal(a.end, b.end)
  assert.ok(old.subarray(0, a.offset).equals(fresh.subarray(0, b.offset)), 'manifest or bark')
  assert.ok(old.subarray(a.end).equals(fresh.subarray(b.end)), 'geometry, tint, UV, index or wind')
  const tiles = [[], []]
  for (let k = 0; k < a.albedo.length; k += 4) {
    // Equal cutouts, map size and corners imply identical visibility
    // decisions for all bilinear footprints and all opacity micromaps.
    assert.equal(a.albedo[k + 3], b.albedo[k + 3])
    assert.equal(a.normal[k + 3], b.normal[k + 3])
    assert.equal(a.orm[k], b.orm[k])
    assert.equal(a.orm[k + 2], b.orm[k + 2])
    if (k >= a.albedo.length / 2 || a.albedo[k + 3] === 0) {
      for (const plane of ['albedo', 'normal', 'orm']) {
        assert.equal(a[plane].readUInt32LE(k), b[plane].readUInt32LE(k))
      }
    } else tiles[Number(k % (512 * 4) >= 256 * 4)].push(k)
  }
  assert.deepEqual(tiles.map(t => t.length), [14558, 14568])
  for (const [tile, offsets] of tiles.entries()) {
    const first = sample(a, offsets), last = sample(b, offsets)
    const drift = max(...last.rgb.map((c, j) => abs(c / first.rgb[j] - 1)))
    assert.ok(drift < .00002, 'changed mean linear colour')
    assert.ok(last.spread > first.spread * 1.25 && last.spread < first.spread * 1.8, 'vein contrast')
    assert.ok(last.tilt > 8 && last.tilt < 16, 'relief')
    assert.ok(last.rough > .53 && last.rough < .65, 'roughness')
    assert.ok(last.peak < first.peak && last.shoulder > first.shoulder, 'gloss lobe')
    console.log(id, tile, offsets.length, 'opaque, colour drift', (drift * 1e6).toFixed(2),
      'ppm, green SD factor', (last.spread / first.spread).toFixed(3),
      'p95 tilt', last.tilt.toFixed(2), 'roughness', last.rough.toFixed(3),
      'specular ratios', (last.peak / first.peak).toFixed(3), (last.shoulder / first.shoulder).toFixed(3))
  }
}

const info = metadata(input)
const before = structuredClone(info)
let changes = 0
for (const item of info.plants) {
  const name = item.id + '.treegen'
  const original = read(input, name)
  assert.equal(digest(original), item.sha256)
  const fresh = detailElder(item, original)
  if (['elder', 'elder-old'].includes(item.id)) {
    assert.equal(item.leaflets.upstream, digest(original))
    assert.equal(item.sha256, digest(fresh))
    assert.throws(() => detailElder(item, fresh), /Already detailed/)
    if (overlay) assert.ok(fresh.equals(read(overlay, name)), 'staged pack differs')
    verify(item.id, original, fresh)
    ++changes
  } else {
    assert.ok(fresh === original)
    assert.deepEqual(item, before.plants.find(p => p.id === item.id))
  }
}
if (overlay) assert.deepEqual(info, metadata(overlay))
assert.equal(changes, 2)
console.log('ELDER PASS', changes, 'updated,', info.plants.length - changes, 'unchanged')
