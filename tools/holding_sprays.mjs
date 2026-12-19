// Curve the low compound grids of the two village elders. Keep each
// petiole pivot, tip and packed motion group together in the TGE1 stream.
import { createHash } from 'node:crypto'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { endianness } from 'node:os'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { elderAtlas } from './holding_leaflets.mjs'

const digest = pack => createHash('sha256').update(pack).digest('hex')
const elder = id => id === 'elder' || id === 'elder-old'
const original = [0, 1, 4, 3, 2, 5, 7, 6, 8]
const sourceIndices = [0, 1, 2, 0, 2, 3, 1, 4, 5, 1, 5, 2, 3, 2, 6, 3, 6, 7, 2, 5, 8, 2, 8, 6]
const length = part => 48 * part.n + 4 * part.i

function arrays(bytes, n, i) {
  if (endianness() !== 'LE') throw Error('TGE1 requires little-endian float32')
  const buffer = bytes ? Uint8Array.from(bytes).buffer : new ArrayBuffer(48 * n + 4 * i)
  return {
    position: new Float32Array(buffer, 0, n * 3),
    normal: new Float32Array(buffer, n * 12, n * 3),
    colour: new Float32Array(buffer, n * 24, n * 3),
    uv: new Float32Array(buffer, n * 36, n * 2),
    wind: new Uint32Array(buffer, n * 44, n),
    indices: new Uint32Array(buffer, n * 48, i),
    buffer,
  }
}

function cards(src) {
  const choices = []
  // enginePack compacts each original 3 by 3 card in index order. Higher
  // detail meshes follow the regular runs and retain their original data.
  for (let v = 0; v + 9 <= src.wind.length; v += 9) {
    const base = choices.length * sourceIndices.length
    if (!sourceIndices.every((q, j) => src.indices[base + j] === v + q)) break
    const phase = src.wind[v] >>> 8
    let low = Infinity
    for (let j = 0; j < 9; ++j) {
      const i = v + original[j]
      const weight = Math.round(Math.floor(j / 3) * 127.5)
      if (src.wind[i] >>> 8 !== phase || (src.wind[i] & 255) !== weight) {
        throw Error('Unexpected compound wind group')
      }
      // TreeGen packs coordinates Y-up. The engine applies plant scales
      // after loading, so this is a shared cutoff in local tree metres.
      low = Math.min(low, src.position[3 * i + 1])
    }
    choices.push(low < 2)
  }
  if (choices.length < 100 || !choices.some(Boolean)) throw Error('Missing regular elder grids')
  return choices
}

function patch(albedo) {
  const points = [], triangles = []
  const keys = new Map()
  const basis = x => [.5 * x * (x - 1), 1 - x * x, .5 * x * (x + 1)]
  const linear = x => [Math.max(-x, 0), 1 - Math.abs(x), Math.max(x, 0)]
  const weights = (u, v) => v.flatMap(a => u.map(b => a * b))
  function point(x, y) {
    const id = 9 * y + x
    if (!keys.has(id)) {
      const u = x / 4 - 1, v = y / 3 - 1
      keys.set(id, points.length)
      points.push({
        u: x / 4, v: y / 3, weight: Math.round(y * 255 / 6),
        quadratic: weights(basis(u), basis(v)), linear: weights(linear(u), linear(v)),
      })
    }
    return keys.get(id)
  }
  function empty(x, y) {
    // Every bilinear tap in the box has zero coverage, including an
    // outward guard for f32 interpolation. Check both material variants.
    const a = i => (.0025 + .495 * i) * 512 - .5
    const lo = i => Math.floor(a(i) - .0625)
    const hi = i => Math.floor(a(i) + .0625) + 1
    for (let j = lo(y / 6); j <= hi((y + 1) / 6); ++j) {
      for (let i = lo(x / 8); i <= hi((x + 1) / 8); ++i) {
        const k = 4 * (j * 512 + i) + 3
        if (albedo[k] || albedo[k + 256 * 4]) return false
      }
    }
    return true
  }
  for (let y = 0; y < 6; ++y) {
    for (let x = 0; x < 8; ++x) {
      if (empty(x, y)) continue
      const a = point(x, y), b = point(x + 1, y)
      const c = point(x, y + 1), d = point(x + 1, y + 1)
      triangles.push(a, b, c, b, d, c)
    }
  }
  if (points.length !== 47 || triangles.length !== 192) throw Error('Unexpected elder contour')
  return { points, triangles }
}

function refine(src, first, dst, target, grid) {
  const sample = (stream, k, weights) => {
    let sum = 0
    for (let j = 0; j < 9; ++j) sum += stream[(first + original[j]) * 3 + k] * weights[j]
    return sum
  }
  const start = src.uv[first * 2], width = src.uv[(first + 4) * 2] - start
  const height = src.uv[(first + 6) * 2 + 1] - src.uv[first * 2 + 1]
  for (const q of grid.points) {
    for (let k = 0; k < 3; ++k) {
      dst.position[3 * target + k] = sample(src.position, k, q.quadratic)
      dst.colour[3 * target + k] = sample(src.colour, k, q.linear)
      dst.normal[3 * target + k] = sample(src.normal, k, q.linear)
    }
    const n = Math.hypot(...dst.normal.subarray(target * 3, target * 3 + 3))
    if (!(n > .1)) throw Error('Ambiguous elder normal')
    for (let k = 0; k < 3; ++k) dst.normal[3 * target + k] /= n
    dst.uv[target * 2] = start + .5 * width * q.u
    // The original cutout has a clear gutter. Start the UV of the base
    // row within the opaque stem. The next row precedes the first pair.
    dst.uv[target * 2 + 1] = q.v === 0 ? 7.5 / 512 : src.uv[first * 2 + 1] + .5 * height * q.v
    dst.wind[target] = (src.wind[first] & 0xffffff00) | q.weight
    ++target
  }
}

function curve(bytes, part, albedo) {
  const src = arrays(bytes, part.n, part.i)
  const choices = cards(src), count = choices.filter(Boolean).length
  const grid = patch(albedo)
  part.n += count * (grid.points.length - 9)
  part.i += count * (grid.triangles.length - sourceIndices.length)
  const dst = arrays(null, part.n, part.i)
  let v = 0, t = 0, offset = 0
  function copy(n) {
    const end = offset + n
    for (const [k, width] of [['position', 3], ['colour', 3], ['normal', 3], ['uv', 2], ['wind', 1]]) {
      dst[k].set(src[k].subarray(width * offset, width * end), width * v)
    }
    v += n
    offset = end
  }
  for (const active of choices) {
    const local = active ? grid.triangles : sourceIndices
    for (const j of local) dst.indices[t++] = v + j
    if (active) {
      refine(src, offset, dst, v, grid)
      v += grid.points.length
      offset += 9
    } else copy(9)
  }
  const rest = choices.length * sourceIndices.length
  for (let i = rest; i < src.indices.length; ++i) {
    if (src.indices[i] < offset) throw Error('Unexpected shared elder vertex')
    dst.indices[t++] = v + src.indices[i] - offset
  }
  copy(src.wind.length - offset)
  if (v !== part.n || t !== part.i || v > 750000 || t > 4500000) throw Error('Invalid curved grid size')
  return { count, bytes: Buffer.from(dst.buffer) }
}

function bounds(bark, leaf, header) {
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity]
  for (const [i, vertices] of [bark, leaf].entries()) {
    const n = header.levels[0].parts[i].n
    for (let j = 0; j < 3 * n; ++j) {
      const p = vertices.readFloatLE(j * 4)
      min[j % 3] = Math.min(min[j % 3], p)
      max[j % 3] = Math.max(max[j % 3], p)
    }
  }
  if (!(Math.abs(max[1] - min[1] - header.height) < 1e-5)) throw Error('Changed tree height')
  return { min, max }
}

export function curveElder(item, source) {
  if (!elder(item.id)) return source
  const upstream = digest(source)
  if (item.sprays || !item.leaflets || item.sha256 !== upstream) throw Error('Expected the elder surface pass')
  const { end, albedo } = elderAtlas(source)
  const header = JSON.parse(source.toString('utf8', 8, 8 + source.readUInt32LE(4)))
  const [bark, leaf] = header.levels[0].parts
  if (bark.name !== 'bark' || leaf.name !== 'leaf') throw Error('Unexpected TGE1 mesh layout')
  const start = end + length(bark)
  const { count, bytes } = curve(source.subarray(start), leaf, albedo)
  const json = Buffer.from(JSON.stringify(header))
  const size = Buffer.alloc(4)
  size.writeUInt32LE(json.length)
  const pack = Buffer.concat([
    source.subarray(0, 4), size, json,
    source.subarray(8 + source.readUInt32LE(4), start), bytes,
  ])
  item.sprays = { version: 1, count, upstream }
  item.bounds = bounds(source.subarray(end, start), bytes, header)
  item.stats.triangles = (bark.i + leaf.i) / 3
  item.sha256 = digest(pack)
  return pack
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [, , input, destination] = process.argv
  if (!input || !destination) throw Error('node tools/holding_sprays.mjs LEAFLETS NEW_DIRECTORY')
  const read = name => readFileSync(join(input, 'trees', name))
  const records = JSON.parse(read('species.json'))
  const items = records.plants.filter(p => elder(p.id))
  if (items.length !== 2 || items[0].id === items[1].id) throw Error('Expected two elders')
  const packs = items.map(p => curveElder(p, read(p.id + '.treegen')))
  mkdirSync(destination, { recursive: true })
  const out = join(destination, 'trees')
  mkdirSync(out)
  for (const [i, p] of items.entries()) {
    writeFileSync(join(out, p.id + '.treegen'), packs[i], { flag: 'wx' })
    console.log(p.id, p.sprays.count, p.stats.triangles, p.sha256)
  }
  writeFileSync(join(out, 'species.json'), JSON.stringify(records, null, 2) + '\n', { flag: 'wx' })
}
