// Original September planting trials for the West Row. Build these from
// TreeGen Studio in the neighbouring checkout, without changing that project.
import { execFileSync } from 'node:child_process'
import { copyFileSync, mkdirSync, writeFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { writeFlora } from './holding_flora.mjs'
import { detailElder } from './holding_leaflets.mjs'
import { fitShoots } from './holding_shoots.mjs'
import { curveElder } from './holding_sprays.mjs'

const [treegen, destination, comparison] = process.argv.slice(2)
const comparisons = ['--original-elders', '--atlas-elders']
if (!treegen || !destination || (comparison && !comparisons.includes(comparison)) || process.argv.length > 5) {
  throw Error('node tools/holding_trees.mjs TREEGEN DESTINATION [--original-elders | --atlas-elders]')
}
const source = relative => import(pathToFileURL(resolve(treegen, relative)).href)
const { createTree, presets, speciesCatalog } = await source('src/index.js')
const { enginePack } = await source('editor/engine-pack.js')
const commit = execFileSync('git', ['-C', treegen, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim()
const output = join(destination, 'trees')
mkdirSync(output, { recursive: true })

// This is a reconstruction of a small number of trees near boundaries,
// using the ecology study. No excavated stump or individually dated tree
// is implied. Suppress showy spring blossom on all September shrubs.
const entries = [
  ['elder', 'Black Elder', 1368, 4.35, 0.109, 0.306, 14, 7, 1.03, 0.075],
  ['thorn', 'Common Hawthorn', 4612, 4.15, 0.153, 0.178, 15, 8, 1.21, 0.095],
  ['hazel', 'Common Hazel', 9087, 3.65, 0.078, 0.247, 12, 6, 0.98, 0.130],
  ['sloe', 'Blackthorn', 3246, 2.58, 0.064, 0.172, 12, 5, 1.04, 0.053],
  ['elm', 'Wych Elm', 3720, 12.20, 0.342, 0.225, 17, 7, 1.42, 0.068],
  ['oak', 'English Oak', 7231, 13.54, 0.392, 0.221, 17, 8, 1.25, 0.042],
  ['rowan', 'European Rowan', 2441, 7.26, 0.174, 0.277, 13, 6, 0.95, 0.127],
  ['thicket', 'Common Hawthorn', 2195, 2.94, 0.106, 0.195, 10, 5, 0.93, 0.121],
  // A few wet-margin specimens. Willow pollen does not identify the
  // species. These two growth habits are a reversible visual trial.
  ['salix', 'Grey Willow', 21681, 4.78, 0.135, 0.155, 16, 7, 1.46, 0.063],
  ['sallow', 'Grey Willow', 14009, 2.73, 0.092, 0.131, 12, 6, 1.34, 0.038],
  ['willow', 'White Willow', 14674, 9.16, 0.255, 0.149, 18, 8, 1.80, 0.046],
  ['elm-young', 'Wych Elm', 7291, 7.48, 0.217, 0.18, 14, 7, 1.34, 0.112],
  ['elder-old', 'Black Elder', 3707, 5.60, 0.174, 0.243, 16, 7, 1.14, 0.047],
  ['thorn-open', 'Common Hawthorn', 32709, 3.38, 0.115, 0.182, 14, 7, 1.02, 0.119],
]
const plants = []

// Refined TreeGen leaves retain the original corners for LOD generation.
// enginePack's visibleGeometry deliberately drops those loose anchors.
// Write the dimensions of that exact visible level into both manifests.
function visibleBounds(tree) {
  const box = tree.bounds.clone().makeEmpty()
  const point = box.min.clone()
  for (const { geometry } of tree.children) {
    const a = geometry.attributes.position
    if (geometry.userData.refinedCards) {
      for (const i of geometry.index.array) box.expandByPoint(point.fromBufferAttribute(a, i))
    } else {
      for (let i = 0; i < a.count; ++i) box.expandByPoint(point.fromBufferAttribute(a, i))
    }
  }
  if (box.isEmpty() || !tree.bounds.containsBox(box)) throw Error('Invalid visible tree extent')
  return box
}

for (const [id, species, seed, height, radius, leafSize, branches, forks, density, autumn] of entries) {
  if (!Object.hasOwn(presets, species)) throw Error('TreeGen does not contain ' + species)
  const recipe = {
    species, seed, height, radius, leafSize, branches, forks, density, autumn,
    resolution: 512, heightMode: 'natural',
    organ: 'none', organDensity: 0, detail: 'closeup', trunkNoise: 0.125, leafTwist: 0.19,
    ...(presets[species].shape === 'bloom' ? {tips: '#9ba44d'} : {}),
    ...(species === 'Wych Elm' ? {
      spread: id === 'elm' ? .41 : .38, start: .25, bend: .4, lift: .58, twist: .5, droop: .21,
    } : {}),
    leafCurl: 0.068, leafFold: 0.1, leafCup: 0.038,
  }
  const tree = createTree(recipe)
  try {
    tree.bounds.copy(visibleBounds(tree))
    const raw = enginePack(tree, {profile: 'full', count: 1, system: 'none'})
    const sha256 = createHash('sha256').update(raw).digest('hex')
    const bounds = {min: tree.bounds.min.toArray(), max: tree.bounds.max.toArray()}
    const item = {id, recipe, sha256, bounds, stats: {...tree.stats}}
    const detailed = comparison === '--original-elders' ? raw : detailElder(item, raw)
    const pack = fitShoots(item, comparison ? detailed : curveElder(item, detailed))
    plants.push(item)
    writeFileSync(join(output, id + '.treegen'), pack)
    console.log(id, item.stats.triangles, item.stats.leaves, item.bounds.max[1].toFixed(2))
  } finally {
    tree.dispose()
  }
}
writeFileSync(join(output, 'species.json'), JSON.stringify({commit, plants}, null, 2) + '\n')
writeFlora(output, commit, { createTree, speciesCatalog, enginePack })
copyFileSync(join(treegen, 'LICENSE'), join(output, 'TreeGen-LICENSE.txt'))
