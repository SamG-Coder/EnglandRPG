// Full TreeGen geometry for chalk grassland. Keep the herbaceous TGE1
// streams separate from trees so they need no dummy bark or stem rig.
import { createHash } from 'node:crypto'
import { writeFileSync } from 'node:fs'
import { join } from 'node:path'

const stock = [
  ['fescue', 'Sheep Fescue', 'Festuca ovina', [
    [19685, '#858c51', '#baa261'], [38402, '#738040', '#bfa368'], [6482, '#6d8248', '#b49c5d'],
  ]],
  ['quaking', 'Quaking Grass', 'Briza media', [
    [2491, '#758040', '#b48e60'], [8173, '#8f9049', '#b9996b'], [4712, '#7b8944', '#97704e'],
  ]],
  ['harebell', 'Harebell', 'Campanula rotundifolia', [
    [36135, '#60803b', '#8c84d0'], [1784, '#677f3b', '#8374c0'],
  ]],
]

export function writeFlora(output, commit, { createTree, speciesCatalog, enginePack }) {
  const plants = []
  for (const [kind, species, botanicalName, variants] of stock) {
    const entry = speciesCatalog.find(s => s.name === species)
    if (entry?.botanicalName !== botanicalName) throw Error('Check TreeGen identity for ' + species)
    for (const [i, [seed, leaf, tips]] of variants.entries()) {
      const id = kind + '-' + String(i + 1).padStart(2, '0')
      const recipe = {
        species, seed, leaf, tips, heightMode: 'natural', detail: 'closeup', resolution: 256,
      }
      const tree = createTree(recipe)
      try {
        const raw = enginePack(tree, { profile: 'full', count: 1, system: 'none' })
        const sha256 = createHash('sha256').update(raw).digest('hex')
        plants.push({ id, recipe, botanicalName, sha256 })
        writeFileSync(join(output, id + '.treegen'), raw)
      } finally {
        tree.dispose()
      }
    }
  }
  writeFileSync(join(output, 'flora.json'), JSON.stringify({ commit, plants }, null, 2) + '\n')
}
