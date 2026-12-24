// The trees and ferns that grow by the way and not in the village.
//   node tools/way/trees.mjs TREEGEN DESTINATION [NAMES]
// The checkout of TreeGen is only read.
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { mkdirSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { fitShoots } from '../holding_shoots.mjs'

const [treegen, output, ...names] = process.argv.slice(2)
const source = relative => import(pathToFileURL(resolve(treegen, relative)).href)
const { createTree, presets } = await source('src/index.js')
const { enginePack } = await source('editor/engine-pack.js')
const commit = execFileSync('git', ['-C', treegen, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim()
mkdirSync(output, { recursive: true })

// Late September: hardly a leaf has turned. The ash of TreeGen is a garden
// form with yellow leaves, so it gets the green of the wild one.
const wood = { organ: 'none', organDensity: 0, trunkNoise: .125, leafTwist: .19, leafCurl: .068, leafFold: .1, leafCup: .038 }
const entries = {
  'ash': ['Golden Ash', { ...wood, seed: 5120, height: 16.4, radius: .29, start: .42, spread: .34, branches: 17,
    forks: 7, leafSize: .262, leaf: '#4a6b2c', tips: '#7f9a45', autumn: .05, density: 1.1 }],
  'ash-young': ['Golden Ash', { ...wood, seed: 877, height: 8.6, radius: .11, start: .36, spread: .30, branches: 12,
    forks: 5, leafSize: .262, leaf: '#50722f', tips: '#8aa54b', autumn: .04 }],
  'birch': ['Downy Birch', { ...wood, seed: 81576, height: 12.6, radius: .15, start: .30, spread: .27, branches: 20,
    forks: 6, autumn: .16, bark: '#bdb6a6' }],
  'alder': ['Black Alder', { ...wood, seed: 16227, height: 11.2, radius: .19, start: .20, spread: .30, branches: 21,
    forks: 6, autumn: .02 }],
  'holly': ['English Holly', { ...wood, seed: 277446, height: 5.6, radius: .13, branches: 18, forks: 6, autumn: 0 }],
  'bracken': ['Bracken', { seed: 85267, height: 1.02, autumn: .25 }],
  'fern': ['Lady Fern', { seed: 85088, height: .74, autumn: .12 }],
  'bramble': ['Blackberry Bramble', { seed: 281157, height: .95 }],
}
const plants = []
for (const [id, [species, change]] of Object.entries(entries)) {
  if (names.length && !names.includes(id)) continue
  const own = presets[species].asset ? {} : { detail: 'closeup', heightMode: 'natural' }
  const recipe = { ...presets[species], species, resolution: 512, ...own, ...change }
  const tree = createTree(recipe)
  try {
    const raw = enginePack(tree, { profile: 'full', count: 1, system: 'none' })
    const item = { id, recipe, sha256: createHash('sha256').update(raw).digest('hex'),
      bounds: { min: tree.bounds.min.toArray(), max: tree.bounds.max.toArray() }, stats: { ...tree.stats } }
    writeFileSync(join(output, id + '.treegen'), fitShoots(item, raw))
    plants.push(item)
    console.log(id, item.stats.triangles, item.stats.leaves, item.bounds.max[1].toFixed(2), (raw.byteLength / 1e6).toFixed(1))
  } catch (e) {
    console.log(id, 'failed:', e.message)
  } finally {
    tree.dispose?.()
  }
}
writeFileSync(join(output, 'way-species.json'), JSON.stringify({ commit, plants }, null, 1) + '\n')
