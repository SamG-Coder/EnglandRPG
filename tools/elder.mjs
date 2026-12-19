// One retained recipe. No writes in the TreeGen checkout.
import { execFileSync } from 'node:child_process'
import { resolve, join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { mkdirSync, writeFileSync, copyFileSync } from 'node:fs'
import { createHash } from 'node:crypto'

const [root, out] = process.argv.slice(2)
if (!root || !out) throw Error('usage: node tools/elder.mjs TREEGEN OUTPUT_DIRECTORY')
const git = (...args) => execFileSync('git', ['-C', root, ...args], { encoding: 'utf8' }).trim()
const commit = git('rev-parse', 'HEAD')
if (commit !== '5df8658d11978d37c63622b7d07b191880ef7ec1' ||
    git('--no-optional-locks', 'status', '--porcelain', '--', 'src', 'editor', 'package.json', 'package-lock.json'))
  throw Error('TreeGen source differs from the reviewed 2.19.1 checkout')
const source = name => import(pathToFileURL(resolve(root, name)).href)
const { createTree } = await source('src/index.js')
const { enginePack } = await source('editor/engine-pack.js')
const revision = process.argv[4] ?? '2'
if (!['1', '2'].includes(revision)) throw Error('unknown elder revision')
const recipe = {
  species: 'Black Elder', seed: 1368, resolution: 512, organDensity: 0,
  ...(revision === '2' ? {
    detail: 'closeup', leafSize: 0.332, leafFold: 0.092, leafTwist: 0.235,
    leafCurl: 0.066, leafCup: 0.032, radius: 0.128, autumn: 0.065, trunkNoise: 0.12,
  } : {}),
}
const tree = createTree(recipe)
try {
  const pack = enginePack(tree, { profile: 'full', count: 1, system: 'none' })
  const sha256 = createHash('sha256').update(pack).digest('hex')
  const manifest = {
    revision: 'V01.' + revision, commit, catalogue: 1744, botanical: 'Sambucus nigra', recipe,
    season: 'September study, flowers suppressed, fruit unresolved',
    stats: tree.stats, bounds: tree.bounds, sha256,
  }
  mkdirSync(out, { recursive: true })
  writeFileSync(join(out, 'V01.treegen'), pack)
  writeFileSync(join(out, 'recipe.json'), JSON.stringify(manifest, null, 2) + '\n')
  copyFileSync(join(root, 'LICENSE'), join(out, 'TreeGen-LICENSE.txt'))
  console.log(manifest)
} finally {
  tree.dispose()
}
