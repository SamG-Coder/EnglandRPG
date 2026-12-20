// TGE1 full-level meshes used by both compound and simple leaves.
import { endianness } from 'node:os'

// The same self-inverse permutation maps between TreeGen's row-major
// grid and first-use indexing after enginePack removes loose anchors.
export const gridOrder = [0, 1, 4, 3, 2, 5, 7, 6, 8]
export const sourceIndices = [0, 1, 2, 0, 2, 3, 1, 4, 5, 1, 5, 2, 3, 2, 6, 3, 6, 7, 2, 5, 8, 2, 8, 6]
export const partBytes = part => 48 * part.n + 4 * part.i

export function arrays(bytes, n, i) {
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

export function bounds(bark, leaf, header) {
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity]
  for (const [i, vertices] of [bark, leaf].entries()) {
    const n = header.levels[0].parts[i].n
    for (let j = 0; j < 3 * n; ++j) {
      const p = vertices.readFloatLE(j * 4)
      min[j % 3] = Math.min(min[j % 3], p)
      max[j % 3] = Math.max(max[j % 3], p)
    }
  }
  return { min, max }
}
