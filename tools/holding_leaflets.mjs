// Extra material for the two West Row elders. Work on TreeGen's packed
// colour, tangent normal and roughness fields. Leave mask and mesh alone.
// Profile coordinates adapted from TreeGen Studio 2.19.1, © 2026
// SamG-Coder and contributors. See ../fixtures/elder/TreeGen-LICENSE.txt.
import { createHash } from 'node:crypto'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const { abs, cos, exp, hypot, max, min, PI, round, sin } = Math
const edge = 512, half = edge / 2, plane = edge * edge * 4
const clamp = x => min(1, max(0, x))
const sq = x => x * x
const bell = x => exp(-x * x)
const smooth = x => sq(clamp(x)) * (3 - 2 * clamp(x))
const byte = x => round(255 * clamp(x))
const digest = bytes => createHash('sha256').update(bytes).digest('hex')
const elder = id => id === 'elder' || id === 'elder-old'
const linear = x => x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4
const encode = x => x <= .0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - .055

function random(x, y, seed) {
  let i = Math.imul(x, 0x4ccabd3) ^ Math.imul(y, 0x753cf9d) ^ seed
  i = Math.imul(i ^ (i >>> 16), 0x21f0aaad)
  i = Math.imul(i ^ (i >>> 15), 0x735a2d97)
  return ((i ^ (i >>> 15)) >>> 0) / 4294967296
}

// Distance to the nearest fine vein between two irregular areoles. Cell
// diameter is measured on the final texture, independently of quadrature.
function network(u, v, seed) {
  const a = Math.floor(u), b = Math.floor(v)
  let near = 8, next = 8
  for (let j = b - 1; j <= b + 1; ++j) {
    for (let i = a - 1; i <= a + 1; ++i) {
      const x = i + .17 + .66 * random(i, j, seed)
      const y = j + .17 + .66 * random(i, j, seed + 143)
      const d = sq(u - x) + sq(v - y)
      if (d < near) {
        next = near
        near = d
      } else next = min(next, d)
    }
  }
  return bell(6.4 * (Math.sqrt(next) - Math.sqrt(near)))
}

// Coordinates for TreeGen 2.19.1 catalogue 1744. See src/maps.js, the
// compound profile in src/plants/countries/cz-canopy.js and src/foliage.js.
// Check the analytic contour against the entire stored cutout before use.
function coordinates(x, y, tile) {
  const v = (y / half - .021) / .958
  const u = x * 2 / half - 1 + .035 * sin(PI * v) * sin(v * 4 + tile * 3)
  const side = Math.sign(u), dist = abs(u)
  const main = dist < .024 && v > .003 && v < .71
  const apex = clamp((v - .611) / .364)
  const width = .207 * sin(PI * apex) ** .64 * (.87 + .24 * apex)
  if (dist < width * (1 - .135 * (1 - (8 * apex) % 1))) {
    return { key: 4, t: apex, d: u * half / 2, width: width * half / 2,
             length: .364 * half * .958, phase: 0, stalk: false }
  }
  const curve = .204 * dist + .023 * sq(dist) + .011 * dist * sin(12 * v + tile + 2.4 * side)
  const row = (v - .179 - curve) / .381
  const pair = row < .5 ? 0 : 1
  const length = (.936 - .257 * pair) * (.976 + .024 * sin(4.8 * pair + tile + side))
  const along = dist / length
  const t = clamp((along - .051) / .949)
  const w = .218 * sin(PI * t) ** .68
  const tooth = 1 - .135 * (1 - (8 * along + .22 * tile) % 1)
  const units = .381 * half * .958
  if (along < 1 && (abs(row - pair) < w * tooth || (along < .051 && abs(row - pair) < .026))) {
    return { key: pair * 2 + Number(side > 0), t, d: units * (row - pair), width: w * units,
             length: .949 * length * half / 2, phase: .051 * 8 + .22 * tile, stalk: !t }
  }
  if (main) return { key: 5, t: v, d: u * half / 2, width: .024 * half / 2, stalk: true }
}

// Sweep seven or eight side veins from the rib towards the tips of the
// existing teeth. Vary their insertions separately on both halves.
function relief(q, seed) {
  const { t, d, width, length, phase } = q
  const y = abs(d)
  const rib = bell(y / (1.06 - .64 * t))
  if (q.stalk) return [rib, 0, 0, 0, .33 * rib]
  const r = clamp(y / max(.3, width))
  const key = seed + 171 * q.key
  const weight = smooth(t * 38) * smooth((1 - t) * 22)
  const reach = .029 + .125 * sin(PI * t) ** .6
  const count = q.key === 4 ? 8 : 7.592
  const guess = (t + reach * (1 - r) * (1 + .38 * r)) * count + phase
  const sign = Math.sign(d)
  let branch = 0, fork = 0, crease = 0
  for (let j = round(guess) - 1; j <= round(guess) + 1; j++) {
    const end = (j - .014 - phase) / count
    if (end < .07 || end > 1) continue
    const root = max(.034, end - .025 - .136 * sin(end * PI) ** .78
                    + .046 * (random(j, sign, key) - .5))
    const bow = .36 + .29 * random(j, sign, key + 7)
    const arc = root + (end - root) * r * (1 - bow + bow * r)
    const slope = (end - root) * (1 - bow + 2 * bow * r) * length / max(4, width)
    const off = (arc - t) * length / hypot(1, slope)
    const thick = .87 - .43 * r
    branch = max(branch, bell(off / thick))
    crease = max(crease, bell(off / (thick * 2.5)))
    const node = .27 + .24 * random(j, sign, key + 11)
    const split = (r - node) / (1 - node)
    if (split > 0) {
      const delta = (1 + .46 * random(j, sign, key + 17)) * (4.1 - 1.7 * t)
      fork = max(fork, bell((off - split * delta) / .52) * smooth(6 * split))
    }
  }
  const u = t * length - y * (.48 + .13 * t)
  const net = network(.19 * u + .19 * sin(.23 * d), .247 * d + .16 * sin(.32 * u), key)
  const cells = net * weight * (1 - .76 * crease) * (1 - .89 * rib)
  const side = weight * (1 - rib) * (1 - .24 * r) * (.84 * branch + .39 * fork + .16 * crease)
  const rim = smooth((r - .79) * 4) * weight
  const lift = .274 * rib + .174 * side + .038 * cells + .064 * crease * weight
             + .035 * sin(11 * t + key) * r * r
  return [rib, side, cells, rim, lift]
}

function tileMaterial(albedo, normal, orm, tile, seed, samples) {
  const height = new Float32Array(plane / 4)
  const ids = []
  const pigment = []
  const old = [0, 0, 0], fresh = [0, 0, 0]
  for (let y = 0; y < half; ++y) {
    for (let x = 0; x < half; ++x) {
      const i = y * edge + x + half * tile, k = i * 4
      const q = coordinates(x + .5, y + .5, tile)
      if (!!q !== (albedo[k + 3] === 255) || ![0, 255].includes(albedo[k + 3])) {
        throw Error('Black Elder leaf contour changed at ' + [tile, x, y])
      }
      if (!q) continue
      let rib = 0, side = 0, cells = 0, rim = 0, lift = 0
      for (let a = 0; a < samples; ++a) {
        for (let b = 0; b < samples; ++b) {
          const sub = coordinates(x + (a + .5) / samples, y + (b + .5) / samples, tile)
          const s = relief(sub ?? q, seed)
          rib += s[0]
          side += s[1]
          cells += s[2]
          rim += s[3]
          lift += s[4]
        }
      }
      const area = samples * samples
      height[i] = lift / area
      const vein = (rib + .78 * side + .21 * cells) / area
      const dry = rim / area
      const speckle = random(x, y, seed + 841)
      const fleck = smooth((speckle - .973) / .027) * (.45 + .55 * dry)
      const autumn = .7 * dry + .28 * (random(q.key, 0, seed) - .5)
      const gain = [1 + .39 * vein + .143 * autumn + .18 * fleck,
                    1 + .245 * vein + .021 * autumn - .078 * fleck,
                    1 + .058 * vein - .092 * autumn - .22 * fleck]
      ids.push(i)
      for (let c = 0; c < 3; ++c) {
        const base = linear(albedo[k + c] / 255)
        const next = linear(clamp(albedo[k + c] / 255 * gain[c]))
        old[c] += base
        fresh[c] += next
        pigment.push(next)
      }
      // Slightly duller at the dry margin and along the raised ribs.
      const rough = .58 + .62 * (orm[k + 1] / 255 - .52) + .053 * vein + .037 * dry
      orm[k + 1] = byte(rough)
      orm[k + 3] = byte(orm[k + 3] / 255 + .42 * height[i])
    }
  }

  // Preserve the area mean in linear reflectance, independently for each
  // pigment channel. Never encode a fixed light, view or occlusion term.
  // Carry each channel's rounding error to the next opaque sample.
  const error = [0, 0, 0]
  let j = 0
  for (const i of ids) {
    const k = 4 * i
    for (let c = 0; c < 3; ++c) {
      const value = pigment[j++] * old[c] / fresh[c] + error[c]
      albedo[k + c] = byte(encode(value))
      error[c] = value - linear(albedo[k + c] / 255)
    }
    const at = t => albedo[4 * t + 3] ? height[t] : height[i]
    const z = max(1, normal[k + 2] - 127.5)
    const x = (normal[k] - 127.5) / z + .5 * (at(i - 1) - at(i + 1))
    const y = (normal[k + 1] - 127.5) / z + .5 * (at(i - edge) - at(i + edge))
    const scale = .5 / hypot(x, y, 1)
    normal[k] = byte(.5 + scale * x)
    normal[k + 1] = byte(.5 + scale * y)
    normal[k + 2] = byte(.5 + scale)
  }
}

// Read the reviewed two-material TGE1 layout. Only the first two quadrants
// of the leaf atlas are used by compound cards in this recipe.
export function elderAtlas(pack) {
  const bytes = Buffer.from(pack.buffer, pack.byteOffset, pack.byteLength)
  if (bytes.toString('ascii', 0, 4) !== 'TGE1') throw Error('Expected TGE1')
  const start = 8 + bytes.readUInt32LE(4)
  const { recipe, profile, materials, levels } = JSON.parse(bytes.toString('utf8', 8, start))
  if (profile !== 'full' || levels.length !== 1 || recipe.species !== 'Black Elder'
      || recipe.shape !== 'bloom' || recipe.detail !== 'closeup' || recipe.organ !== 'none'
      || materials.length !== 2 || materials[0].name !== 'bark' || materials[1].name !== 'leaf'
      || !materials.every(m => m.maps.length === 3 && m.maps.every(
        size => size.width === edge && size.height === edge))) throw Error('Unknown elder profile')
  const offset = start + plane * 3
  const end = offset + plane * 3
  const size = levels[0].parts.reduce((n, part) => n + part.n * 48 + part.i * 4, end)
  if (size !== bytes.length) throw Error('Invalid elder pack length')
  const layer = n => bytes.subarray(offset + plane * n, offset + plane * (n + 1))
  return { recipe, albedo: layer(0), normal: layer(1), orm: layer(2), offset, end }
}

export function detailElder(item, source, resolution = 2048) {
  if (!elder(item.id)) return source
  if (![512, 1024, 2048].includes(resolution)) throw Error('Unsupported leaf source size')
  if (item.leaflets) throw Error('Already detailed ' + item.id)
  const pack = Buffer.from(source)
  const { recipe, albedo, normal, orm } = elderAtlas(pack)
  const upstream = digest(source)
  if (recipe.seed !== item.recipe.seed || (item.sha256 && item.sha256 !== upstream)) {
    throw Error('Tree does not match metadata for ' + item.id)
  }
  for (let tile = 0; tile < 2; ++tile) {
    tileMaterial(albedo, normal, orm, tile, recipe.seed + 817 * tile, resolution / edge)
  }
  item.leaflets = { version: 1, resolution, upstream }
  item.sha256 = digest(pack)
  return pack
}

// Produce a two-pack overlay for comparing the revised materials on a
// separate village export. A normal build uses the same function above.
function stage(directory, destination, size) {
  const input = join(directory, 'trees')
  const output = join(destination, 'trees')
  const species = JSON.parse(readFileSync(join(input, 'species.json'), 'utf8'))
  const plants = species.plants.filter(p => elder(p.id))
  if (plants.length !== 2 || plants[0].id === plants[1].id) throw Error('Expected both elders')
  const packs = plants.map(p => {
    const source = readFileSync(join(input, p.id + '.treegen'))
    return detailElder(p, source, size)
  })
  mkdirSync(destination, { recursive: true })
  mkdirSync(output)
  for (const [i, p] of plants.entries()) {
    writeFileSync(join(output, p.id + '.treegen'), packs[i], { flag: 'wx' })
    console.log(p.id, p.sha256)
  }
  writeFileSync(join(output, 'species.json'), JSON.stringify(species, null, 2) + '\n', { flag: 'wx' })
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  const [, , directory, destination, size] = process.argv
  if (!directory || !destination) throw Error('node tools/holding_leaflets.mjs INPUT NEW_DIRECTORY [2048]')
  stage(directory, destination, Number(size ?? 2048))
}
