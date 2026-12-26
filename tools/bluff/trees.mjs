// Bare trees and limbs for the winter wood, straight ones: trunks.py bends them.
//   node tools/bluff/trees.mjs TREEGEN DESTINATION LIST.json
// The checkout of TreeGen is only read.
import { mkdirSync, readFileSync, writeFileSync, existsSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const [treegen, output, list] = process.argv.slice(2)
const source = relative => import(pathToFileURL(resolve(treegen, relative)).href)
const { createTree, presets } = await source('src/index.js')
const { enginePack } = await source('editor/engine-pack.js')
mkdirSync(output, { recursive: true })
const bare = { organ: 'none', organDensity: 0, density: 0 }
// The height of what is really there: TreeGen counts corners that it does not draw.
// Sprays that hang below the foot of the stem lie on the ground instead.
function measured(raw) {
  const bytes = Buffer.from(raw), end = 8 + bytes.readUInt32LE(4), header = JSON.parse(bytes.toString('utf8', 8, end))
  let at = end, low = Infinity, high = -Infinity
  for (const m of header.materials) for (const t of m.maps) at += 4 * t.width * t.height
  for (const { name, n, i } of header.levels[0].parts) {
    for (let k = 0; k < n; k++) {
      const here = at + 12 * k + 4
      if (name === 'leaf' && bytes.readFloatLE(here) < .04)
        bytes.writeFloatLE(.04 * Math.exp(bytes.readFloatLE(here) / .04 - 1), here)
      const y = bytes.readFloatLE(here)
      low = Math.min(low, y)
      high = Math.max(high, y)
    }
    at += 48 * n + 4 * i
  }
  header.height = high - low
  const json = Buffer.from(JSON.stringify(header)), size = Buffer.alloc(4)
  size.writeUInt32LE(json.length)
  return Buffer.concat([bytes.subarray(0, 4), size, json, bytes.subarray(end)])
}
for (const [id, [species, change]] of Object.entries(JSON.parse(readFileSync(list, 'utf8')))) {
  const file = join(output, id + '.treegen'), note = join(output, id + '.recipe.json')
  const recipe = { ...presets[species], species, resolution: 512, detail: 'closeup', heightMode: 'natural', ...(change.green ? {} : bare), ...change }
  const words = JSON.stringify(recipe)
  if (existsSync(file) && existsSync(note) && readFileSync(note, 'utf8') === words) continue
  const tree = createTree(recipe)
  try {
    writeFileSync(file, measured(enginePack(tree, { profile: 'full', count: 1, system: 'none' })))
    writeFileSync(note, words)
    console.log(id, tree.stats.triangles, tree.bounds.max.toArray().map(v => v.toFixed(2)).join(' '))
  } catch (e) {
    console.log(id, 'failed:', e.message)
  } finally {
    tree.dispose?.()
  }
}
