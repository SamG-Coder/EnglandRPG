// The trees and ferns that grow by the way and not in the village.
//   node tools/way/trees.mjs TREEGEN DESTINATION [NAMES]
// A name that ends in .json is a file with other plants in the form of `entries`.
// The checkout of TreeGen is only read.
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { fitShoots } from '../holding_shoots.mjs'

const [treegen, output, ...rest] = process.argv.slice(2)
const file = rest.find(name => name.endsWith('.json')), names = rest.filter(name => name !== file)
const source = relative => import(pathToFileURL(resolve(treegen, relative)).href)
const { createTree, presets } = await source('src/index.js')
const { enginePack } = await source('editor/engine-pack.js')
const commit = execFileSync('git', ['-C', treegen, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim()
mkdirSync(output, { recursive: true })

// Late September: hardly a leaf has turned. The ash of TreeGen is a garden
// form with yellow leaves, so it gets the green of the wild one. What stands
// alone or in a hedge has light on all sides, so its crown begins low.
const wood = { organ: 'none', organDensity: 0, trunkNoise: .125, leafTwist: .19, leafCurl: .068, leafFold: .1, leafCup: .038 }
const ash = { ...wood, leafSize: .262, leaf: '#66893f', tips: '#93ad55', autumn: .05 }
const entries = {
  'ash': ['Golden Ash', { ...ash, seed: 5120, height: 14.6, radius: .42, start: .15, spread: .56, lift: .5, branches: 22,
    forks: 8, density: 1.1 }],
  // a second one, so that two old ashes in a picture are not the same
  'ash-wide': ['Golden Ash', { ...ash, seed: 90210, height: 12.4, radius: .47, start: .12, spread: .68, lift: .36, branches: 19,
    forks: 7, density: 1.05 }],
  'ash-young': ['Golden Ash', { ...ash, seed: 877, height: 7.4, radius: .11, start: .06, spread: .44, branches: 18, forks: 5 }],
  'ash-fallen': ['Golden Ash', { ...ash, seed: 12, habit: 'uprooted', height: 11, radius: .3, start: .2, spread: .4,
    branches: 14, forks: 5, density: .25, leaf: '#6f6a35', tips: '#8a7c3e', autumn: .12 }],
  'birch': ['Silver Birch', { ...wood, seed: 6132, height: 12.2, radius: .14, start: .14, spread: .36, branches: 22,
    forks: 6, autumn: .22 }],
  'birch-thin': ['Silver Birch', { ...wood, seed: 40417, height: 10.1, radius: .10, start: .22, spread: .27, lift: .62,
    branches: 16, forks: 5, density: .85, autumn: .34 }],
  'alder': ['Black Alder', { ...wood, seed: 16227, height: 10.4, radius: .19, start: .07, spread: .36, branches: 24,
    forks: 6, autumn: .02 }],
  // an old blackthorn that nobody has cut, round and green to the ground
  'scrub': ['Blackthorn', { ...wood, seed: 771, height: 4.2, radius: .10, leafSize: .172, branches: 22, forks: 6,
    density: .95, autumn: .06, tips: '#9ba44d', spread: .62 }],
  'holly': ['English Holly', { ...wood, seed: 277446, height: 5.6, radius: .13, branches: 18, forks: 6, autumn: 0 }],
  'bracken': ['Bracken', { seed: 85267, height: 1.02, autumn: .62 }],
  'fern': ['Lady Fern', { seed: 85088, height: .74, autumn: .12 }],
  'bramble': ['Blackberry Bramble', { seed: 281157, height: .95 }],
}
// The game wants a stem and leaves from everything that sways. A fern has only
// leaves, so it gets a stem of one crumb that lies in the earth.
function stemmed(raw) {
  const bytes = Buffer.from(raw), end = 8 + bytes.readUInt32LE(4)
  const header = JSON.parse(bytes.toString('utf8', 8, end))
  if (header.materials.length === 2) return bytes
  const [own] = header.materials
  // A tree in winter lacks the other one, its leaves.
  const bare = own.name === 'bark', name = bare ? 'leaf' : 'bark', put = bare ? 'push' : 'unshift'
  header.materials[put]({ ...own, name, maps: own.maps.map(m => ({ ...m, width: 4, height: 4 })) })
  header.levels[0].parts[put]({ ...header.levels[0].parts[0], name, n: 3, i: 3 })
  const floats = [
    0, 0, 0, .004, 0, 0, 0, 0, .004, 0, 1, 0, 0, 1, 0, 0, 1, 0, .1, .1, .1, .1, .1, .1, .1, .1, .1, 0, 0, 0, 0, 0, 0]
  const crumb = Buffer.concat([Buffer.from(new Float32Array(floats).buffer), Buffer.alloc(12),
    Buffer.from(new Uint32Array([0, 1, 2]).buffer)])
  const json = Buffer.from(JSON.stringify(header)), size = Buffer.alloc(4)
  size.writeUInt32LE(json.length)
  const maps = own.maps.reduce((sum, m) => sum + 4 * m.width * m.height, 0)
  const grey = Buffer.alloc(3 * 64, 128), [drawn, solid] = [bytes.subarray(end, end + maps), bytes.subarray(end + maps)]
  const rest = bare ? [drawn, grey, solid, crumb] : [grey, drawn, crumb, solid]
  return Buffer.concat([bytes.subarray(0, 4), size, json, ...rest])
}

// The height of what is really there. TreeGen counts corners that it does not
// draw. And where a trunk is torn it can paint darker than black.
function measured(bytes) {
  const end = 8 + bytes.readUInt32LE(4), header = JSON.parse(bytes.toString('utf8', 8, end))
  let at = end, low = Infinity, high = -Infinity
  for (const m of header.materials) for (const t of m.maps) at += 4 * t.width * t.height
  for (const { n, i } of header.levels[0].parts) {
    for (let k = 0; k < n; k++) {
      const y = bytes.readFloatLE(at + 12 * k + 4)
      low = Math.min(low, y)
      high = Math.max(high, y)
    }
    for (let k = 0; k < 3 * n; k++) {
      const c = at + 24 * n + 4 * k
      if (bytes.readFloatLE(c) < 0) bytes.writeFloatLE(0, c)
    }
    // A corner between folded faces can have no way that it looks. It looks up.
    for (let k = 0; k < n; k++) {
      const c = at + 12 * n + 12 * k
      if (Math.hypot(...[0, 4, 8].map(o => bytes.readFloatLE(c + o))) < .5) [0, 1, 0].forEach((v, o) => bytes.writeFloatLE(v, c + 4 * o))
    }
    at += 48 * n + 4 * i
  }
  header.height = high - low
  const json = Buffer.from(JSON.stringify(header)), size = Buffer.alloc(4)
  size.writeUInt32LE(json.length)
  return Buffer.concat([bytes.subarray(0, 4), size, json, bytes.subarray(end)])
}

const plants = []
for (const [id, [species, change]] of Object.entries(file ? JSON.parse(readFileSync(file, 'utf8')) : entries)) {
  if (names.length && !names.includes(id)) continue
  const own = presets[species].asset ? {} : { detail: 'closeup', heightMode: 'natural' }
  const recipe = { ...presets[species], species, resolution: 512, ...own, ...change }
  const tree = createTree(recipe)
  try {
    const raw = enginePack(tree, { profile: 'full', count: 1, system: 'none' })
    const item = { id, recipe, sha256: createHash('sha256').update(raw).digest('hex'),
      bounds: { min: tree.bounds.min.toArray(), max: tree.bounds.max.toArray() }, stats: { ...tree.stats } }
    writeFileSync(join(output, id + '.treegen'), measured(stemmed(fitShoots(item, raw))))
    plants.push(item)
    console.log(id, item.stats.triangles, item.stats.leaves, item.bounds.max[1].toFixed(2), (raw.byteLength / 1e6).toFixed(1))
  } catch (e) {
    console.log(id, 'failed:', e.message)
    process.exitCode = 1
  } finally {
    tree.dispose?.()
  }
}
// Whoever makes only some of them again keeps what the list says of the others.
const list = join(output, file ? 'species.json' : 'way-species.json')
if (names.length && existsSync(list)) {
  const old = JSON.parse(readFileSync(list, 'utf8'))
  plants.unshift(...old.plants.filter(it => !plants.some(own => own.id === it.id)).map(it => ({ commit: old.commit, ...it })))
}
writeFileSync(list, JSON.stringify({ commit, plants }, null, 1) + '\n')
