// TreeGen already supplies a curved, wind-weighted support for each blade.
// Fill the larger supports with a terminal leaf and alternate lateral leaves.
// Keep the sculpted leaves, their stalks and a scatter of single blades.
import { createHash } from 'node:crypto'
import { arrays, bounds, gridOrder, partBytes, sourceIndices } from './holding_tree_mesh.mjs'
import { shootAtlas } from './holding_shoot_atlas.mjs'

const digest = bytes => createHash('sha256').update(bytes).digest('hex')
const plane = 512 * 512 * 4
const profiles = {
  // Number of leaves, lamina and stalk length in metres, blade aspect,
  // terminal fraction of the shoot, shoot aspect and isolated share.
  'Wych Elm': [9, .146, .616, .34, .72, .052],
  'English Oak': [5, .108, .70, .43, .87, .082],
  'Blackthorn': [5, .038, .55, .42, .80, .11],
  'Common Hazel': [3, .099, .89, .52, 1.04, .105],
  'Common Hawthorn': [5, .057, .90, .45, .91, .10],
  'White Willow': [17, .088, .237, .247, .414, .041],
}
const axis = [1, 1, 2, 2, 1, 2, 6, 6, 6]
const weights = [0, 0, 128, 128, 0, 128, 255, 255, 255]

function span(p, a, b) {
  a *= 3
  b *= 3
  return Math.hypot(p[a] - p[b], p[a + 1] - p[b + 1], p[a + 2] - p[b + 2])
}

function measured(src, target) {
  // Retain some of the source's variation within a species. Use the
  // median of the regular grids to remove TreeGen's tree-height scaling.
  const p = src.position, lengths = []
  // Grids without any refined neighbours retain row-major numbering.
  const order = src.indices[2] === 2 ? [0, 1, 2, 3, 4, 5, 6, 7, 8] : gridOrder
  let v = 0
  for (; v + 9 <= src.wind.length; v += 9) {
    const base = lengths.length * sourceIndices.length
    if (!sourceIndices.every((q, i) => src.indices[base + i] === v + order[q])) break
    if (!weights.every((w, i) => (src.wind[v + order[i]] & 255) === w &&
        src.wind[v + order[i]] >>> 8 === src.wind[v] >>> 8)) throw Error('Changed TreeGen bend data')
    lengths.push(span(p, v + 1, v + order[6]))
  }
  if (!lengths.length || (src.wind.length - v) % 131) throw Error('Unrecognised TreeGen leaf topology')
  const middle = lengths.toSorted((a, b) => a - b)[lengths.length >> 1]
  if (!(middle > .035 && middle < .8)) throw Error('Unexpected TreeGen leaf scale')
  return { order, regular: lengths.length, lengths, unit: target / middle }
}

function singleton(uv, base, count) {
  for (let i = base; i < base + count; i++) {
    uv[2 * i] %= .5
    uv[2 * i + 1] += .5
  }
}

function fit(src, profile) {
  const { position: p, uv, wind } = src
  const { order, regular, lengths, unit } = measured(src, profile.length)
  let singles = 0
  function blade(size) {
    const variation = (size * unit / profile.length - 1) * .56
    return profile.length * (1 + Math.max(-.22, Math.min(variation, .22)))
  }
  for (let j = 0, v = 0; j < regular; j++, v += 9) {
    const single = ((Math.imul(j + 1, 0x9e3779b1) >>> 0) / 4294967296) < profile.isolated
    const length = blade(lengths[j]) / (single ? 1 : profile.fraction)
    const aspect = single ? profile.width : profile.aspect
    const along = length / lengths[j], across = length * aspect / span(p, v + 3, v + 5)
    if (!(across > 0 && across < 6)) throw Error('Unexpected blade taper')
    // Scale each rib about the central vein, then the axis about the
    // petiole attachment. Keep the middle and tip until the end.
    for (const i of [0, 3, 4, 5, 7, 8, 2, 6]) {
      for (let k = 0; k < 3; k++) {
        const mid = p[3 * (v + order[axis[i]]) + k], root = p[3 * (v + 1) + k]
        const at = 3 * (v + order[i]) + k
        p[at] = root + (mid - root) * along + (p[at] - mid) * across
      }
    }
    if (single) {
      singleton(uv, v, 9)
      singles++
    }
  }
  // TGE1 refines the closest blades into a 7 x 17 lattice with a
  // separate 12-vertex stalk. Transform both about one attachment.
  for (let v = regular * 9; v < wind.length; v += 131) {
    if ((wind[v + 6] & 255) !== 0 || uv[2 * (v + 119) + 1] < .5) {
      throw Error('Changed sculpted blade layout')
    }
    const size = span(p, v + 6, v + 115)
    const scale = blade(size) / size
    if (!(scale > .08 && scale < 2)) throw Error('Invalid sculpted blade')
    for (let i = 0; i < 131; i++) {
      if (i < 119 && uv[(v + i) * 2 + 1] >= .5) throw Error('Expected single blade material')
      for (let k = 0; k < 3; k++) {
        const root = p[3 * (v + 6) + k], at = 3 * (v + i) + k
        p[at] = root + (p[at] - root) * scale
      }
    }
    singleton(uv, v, 119)
  }
  return { regular, singles, sculpted: (wind.length - regular * 9) / 131 }
}

export function fitShoots(item, raw) {
  const recipe = profiles[item.recipe.species]
  if (!recipe) return raw
  const [count, length, width, fraction, aspect, isolated] = recipe
  const profile = { count, length, width, fraction, aspect, isolated }
  const bytes = Buffer.from(raw)
  const upstream = digest(bytes)
  if (item.shoots || item.sha256 !== upstream || bytes.toString('utf8', 0, 4) !== 'TGE1') {
    throw Error('Expected the original TreeGen pack')
  }
  const end = 8 + bytes.readUInt32LE(4)
  const header = JSON.parse(bytes.toString('utf8', 8, end))
  const [bark, leaf] = header.levels[0].parts
  const geometry = end + 6 * plane
  const start = geometry + partBytes(bark)
  if (header.profile !== 'full' || header.levels.length !== 1 || bark.name !== 'bark' ||
      leaf.name !== 'leaf' || start + partBytes(leaf) !== bytes.length ||
      !header.materials.every(m => m.maps.every(t => t.width === 512 && t.height === 512))) {
    throw Error('Expected a full two-material tree')
  }
  const src = arrays(bytes.subarray(start), leaf.n, leaf.i)
  const stats = fit(src, profile)
  const { dest, coverage } = shootAtlas(bytes.subarray(end + 3 * plane, geometry), profile)
  const wood = bytes.subarray(geometry, start), foliage = Buffer.from(src.buffer)
  item.bounds = bounds(wood, foliage, header)
  header.height = item.bounds.max[1] - item.bounds.min[1]
  const json = Buffer.from(JSON.stringify(header))
  bytes.writeUInt32LE(json.length, 4)
  const result = Buffer.concat([bytes.subarray(0, 8), json, bytes.subarray(end, end + 3 * plane),
    dest, wood, foliage])
  item.shoots = { version: 1, upstream, profile, coverage, ...stats }
  item.sha256 = digest(result)
  return result
}
