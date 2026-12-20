// Bake several alternate leaves onto one existing curved shoot. Coordinates
// are fractions of shoot length. The TreeGen materials run from stalk to tip
// along +v. Rotate the tangent normals along with each blade.
const side = 256, stride = side * 2, plane = 4 * stride * stride
const { sin, cos, min, max, abs, round } = Math

// Find the real support of each serrated silhouette. The first leaf may
// extend back past the base of its stalk, especially on broad hazel.
function outline(src, tile) {
  const edge = []
  for (let y = 0; y < side; y++) {
    const row = y * stride + tile * side
    const covered = x => src[4 * (row + x) + 3] > 0
    let a = 0, b = side - 1
    while (a < side && !covered(a)) a++
    while (b >= a && !covered(b)) b--
    if (a <= b) edge.push([a / side - .5, y / side], [(b + 1) / side - .5, y / side])
  }
  return edge
}

function layout(src, { count, fraction, width, aspect }, variant) {
  const blades = [], edges = [outline(src, 0), outline(src, 1)]
  const sign = variant ? -1 : 1
  const stem = y => sign * (.019 * sin(7 * y) + .017 * y)
  const top = 1 - fraction - .013
  for (let i = 0; i < count; i++) {
    const terminal = i === count - 1
    const t = i / (count - 1)
    const wobble = sin(2.74 * i + variant * 2.1)
    const y = terminal ? top : top * (.095 + .92 * t + .024 * wobble)
    const x = stem(y)
    const size = fraction * (terminal ? 1 : .95 + .086 * cos(i * 1.83 + variant))
    const lateral = min(.94, (.46 * aspect - abs(x)) / size)
    const sine = sign * (terminal ? -.084 + .15 * variant :
      (i % 2 ? -1 : 1) * lateral * (.99 - .23 * t + .066 * wobble))
    const cosine = Math.sqrt(1 - sine * sine)
    const tile = (i + variant) % 2, breadth = size * width * (.955 + .09 * wobble)
    let start = y
    for (const [u, v] of edges[tile]) {
      start = max(start, .018 + u * breadth * sine - v * size * cosine)
    }
    blades.push({
      x: stem(start), y: start, sine, cosine, length: size, width: breadth, tile,
      light: .91 + .12 * t + .065 * sin(i * 5 + variant),
    })
  }
  return { blades, stem, top }
}

const channel = value => min(255, max(0, round(value)))

// Supersample the silhouette, preserving the source's alpha, occlusion,
// roughness and transmission channels. Empty samples have no colour weight.
function bake(src, dest, profile, variant) {
  const { blades, stem, top } = layout(src, profile, variant)
  const sum = new Float64Array(12)
  function sample(x, y) {
    for (let i = blades.length - 1; i >= 0; --i) {
      const b = blades[i]
      const dx = x - b.x, dy = y - b.y
      const v = (dx * b.sine + dy * b.cosine) / b.length
      if (v < 0 || v >= 1) continue
      const u = (dx * b.cosine - dy * b.sine) / b.width + .5
      if (u < 0 || u >= 1) continue
      const p = 4 * ((v * side | 0) * stride + (u * side | 0) + b.tile * side)
      const a = src[p + 3] / 255
      if (!a) continue
      const nx = src[p + plane] - 127.5, ny = src[p + plane + 1] - 127.5
      for (let k = 0; k < 3; k++) sum[k] += a * src[p + k] * b.light
      sum[3] += a
      sum[4] += a * (127.5 + nx * b.cosine + ny * b.sine)
      sum[5] += a * (127.5 - nx * b.sine + ny * b.cosine)
      sum[6] += a * src[p + plane + 2]
      sum[7] += a * src[p + plane + 3]
      for (let k = 0; k < 4; k++) sum[8 + k] += a * src[p + 2 * plane + k]
      return
    }
    if (y < top + .015 && abs(x - stem(y)) < (.008 - .004 * y) * profile.aspect) {
      const twig = [99, 92, 52, 1, 128, 128, 255, 255, 225, 184, 0, 8]
      for (let k = 0; k < 12; k++) sum[k] += twig[k]
    }
  }
  let cover = 0
  for (let y = 0; y < side; y++) {
    for (let x = 0; x < side; x++) {
      sum.fill(0)
      for (let j = 0; j < 3; j++) {
        for (let i = 0; i < 3; i++) {
          sample(((x + (i + .5) / 3) / side - .5) * profile.aspect, (y + (j + .5) / 3) / side)
        }
      }
      const p = 4 * (stride * y + variant * side + x)
      if (sum[3]) {
        for (let c = 0; c < 12; c++) {
          if (c !== 3) dest[p + (c >> 2) * plane + (c & 3)] = channel(sum[c] / sum[3])
        }
      }
      dest[p + 3] = channel(255 * sum[3] / 9)
      if (dest[p + 3] && (x < 3 || x >= side - 3 || y >= side - 3 ||
          (y < 3 && abs(x - side / 2) > 6))) throw Error('Cropped leaf tip')
      if (dest[p + 3] >= 128) cover++
    }
  }
  if (cover < .09 * side * side || cover > .84 * side * side) throw Error('Invalid shoot coverage')
  return cover
}

export function shootAtlas(src, profile) {
  if (src.length !== 3 * plane) throw Error('Expected three 512-square leaf maps')
  const dest = Buffer.from(src)
  // Retain the full-size single blade for sculpted and isolated leaves.
  // The lower right panel contains the existing petiole material.
  for (let map = 0; map < 3; map++) {
    for (let y = 0; y < side; y++) {
      const row = map * plane + 4 * stride * y
      dest.set(src.subarray(row, row + 4 * side), row + plane / 2)
    }
  }
  const coverage = [0, 1].map(panel => bake(src, dest, profile, panel))
  return { dest, coverage }
}
