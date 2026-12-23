/**
 * The 3D student of the "How it works" section, built from simple shapes with three.js (no model file).
 * The page passes a progress from 0 to 1 (how far the section is scrolled); the scene blends three poses:
 *   0  typing at the desk while skills fly into the laptop       (build your profile)
 *   ½  camera over the shoulder, internship cards sort by match  (get ranked matches)
 *   1  standing up with the application sent, confetti           (apply)
 * Units are roughly metres. The student faces +z; angles are radians. This file is loaded only when needed.
 */
import {
  AmbientLight, BoxGeometry, CanvasTexture, CapsuleGeometry, CircleGeometry, Color, CylinderGeometry, DirectionalLight,
  Group, HemisphereLight, InstancedMesh, MathUtils, Mesh, MeshBasicMaterial, MeshStandardMaterial, Object3D,
  PCFShadowMap, PerspectiveCamera, PlaneGeometry, PointLight, Scene, SphereGeometry, SRGBColorSpace, TorusGeometry,
  WebGLRenderer,
} from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'

const { lerp, smoothstep, damp } = MathUtils

// One value per pose for everything that moves. Arms and legs: 0 hangs down, negative swings forward.
const POSES = {
  hipsY: [0.56, 0.56, 0.98], hipsZ: [0, 0, -0.12], thigh: [-1.5, -1.5, 0], knee: [1.5, 1.5, 0],
  lean: [0.1, -0.04, -0.03], headX: [0.2, -0.12, -0.1],
  leftArm: [-0.62, -0.5, -2.75], leftElbow: [-1.05, -1.15, -0.25], leftOut: [0.02, 0.05, 0.42],
  rightArm: [-0.62, -1.35, -2.5], rightElbow: [-1.05, -0.55, -0.5], rightOut: [0.02, 0.12, 0.3],
  chairZ: [0, 0, -0.45],
  orbit: [0.72, 2.45, 0.4], distance: [4.6, 4.8, 5.2], height: [1.75, 2.05, 1.65], lookY: [0.88, 1.04, 1.1],
  chips: [1, 0, 0], cards: [0, 1, 0], sent: [0, 0, 1],
}
const SKILLS = ['Python', 'SQL', 'Figma', 'React', 'Excel']
// Example cards, best match last to arrive on top: [role, bar length 0–1, place before sorting, rank]
const CARDS = [['UX Research Intern', 0.45, 0, 2], ['Data Analyst Intern', 0.9, 1, 0], ['Web Developer Intern', 0.7, 2, 1]]
const CONFETTI = ['#0a84ff', '#22c1d6', '#7c5cff', '#ffb340', '#34c77b']

function material(color, more = {}) {
  return new MeshStandardMaterial({ color, roughness: 0.75, ...more })
}
function mesh(geometry, mat, [x, y, z] = [0, 0, 0], parent = null) {
  const object = new Mesh(geometry, mat)
  object.position.set(x, y, z)
  object.castShadow = true
  object.receiveShadow = true
  parent?.add(object)
  return object
}
const box = (w, h, d, r = 0.02) => new RoundedBoxGeometry(w, h, d, 3, r)

/** A flat label drawn on a canvas, used for the skill chips, the cards and the laptop screen. */
function panel(width, height, paint, pixels = 420) {
  const canvas = document.createElement('canvas')
  canvas.width = pixels
  canvas.height = Math.round((pixels * height) / width)
  const ctx = canvas.getContext('2d')
  paint(ctx, canvas.width, canvas.height)
  const map = new CanvasTexture(canvas)
  map.colorSpace = SRGBColorSpace
  map.anisotropy = 4
  return new Mesh(new PlaneGeometry(width, height), new MeshBasicMaterial({ map, transparent: true, toneMapped: false }))
}
function pill(ctx, x, y, w, h, r, color) {
  ctx.fillStyle = color
  ctx.beginPath()
  ctx.roundRect(x, y, w, h, r)
  ctx.fill()
}
const FONT = '-apple-system, "Segoe UI", Roboto, Arial, sans-serif'

const skillChip = (name) => panel(0.36, 0.13, (ctx, w, h) => {
  pill(ctx, 4, 4, w - 8, h - 8, h / 2, '#0071e3')
  ctx.fillStyle = '#fff'
  ctx.font = `600 76px ${FONT}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(name, w / 2, h / 2 + 4)
})
const roleCard = ([role, bar]) => panel(0.92, 0.27, (ctx, w, h) => {
  pill(ctx, 3, 3, w - 6, h - 6, 34, '#cfd6e2')
  pill(ctx, 6, 6, w - 12, h - 12, 32, '#ffffff')
  pill(ctx, 30, 36, 72, 72, 18, '#0071e3')
  ctx.fillStyle = '#1d1d1f'
  ctx.font = `600 44px ${FONT}`
  ctx.textBaseline = 'middle'
  ctx.fillText(role, 126, 74)
  pill(ctx, 30, h - 58, w - 60, 22, 11, '#e3e3e8')
  pill(ctx, 30, h - 58, (w - 60) * bar, 22, 11, '#0a84ff')
}, 640)
const sentCard = () => panel(0.5, 0.32, (ctx, w, h) => {
  pill(ctx, 0, 0, w, h, 36, '#1f8a4c')
  ctx.strokeStyle = '#fff'
  ctx.lineWidth = 22
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  ctx.beginPath()
  ctx.moveTo(w / 2 - 52, 88)
  ctx.lineTo(w / 2 - 14, 126)
  ctx.lineTo(w / 2 + 56, 52)
  ctx.stroke()
  ctx.fillStyle = '#fff'
  ctx.font = `700 74px ${FONT}`
  ctx.textAlign = 'center'
  ctx.fillText('Applied', w / 2, h - 48)
})
const laptopScreen = () => panel(0.5, 0.31, (ctx, w, h) => {
  pill(ctx, 0, 0, w, h, 14, '#f5f8fd')
  pill(ctx, 0, 0, w, 36, 0, '#0071e3')
  for (let row = 0; row < 3; row += 1) {
    const y = 54 + row * 66
    pill(ctx, 20, y, w - 40, 54, 12, '#ffffff')
    pill(ctx, 32, y + 11, 32, 32, 8, '#7fb9f1')
    pill(ctx, 80, y + 12, 170, 11, 5, '#424245')
    pill(ctx, 80, y + 32, 260 - row * 60, 10, 5, '#0a84ff')
  }
})

/** A limb: a joint group with a capsule below it, and a second joint at its end. */
function limb(parent, [x, y, z], upper, lower, radius, upperMat, lowerMat) {
  const joint = new Group()
  joint.position.set(x, y, z)
  parent.add(joint)
  mesh(new CapsuleGeometry(radius, upper, 6, 14), upperMat, [0, -upper / 2, 0], joint)
  const middle = new Group()
  middle.position.y = -upper
  joint.add(middle)
  mesh(new CapsuleGeometry(radius * 0.88, lower, 6, 14), lowerMat, [0, -lower / 2, 0], middle)
  const end = new Group()
  end.position.y = -lower
  middle.add(end)
  return { joint, middle, end }
}

function buildStudent() {
  const skin = material('#c98d66')
  const hair = material('#2b1d18', { roughness: 0.9 })
  const hoodie = material('#0a7be8')
  const hoodieDark = material('#075fb8')
  const jeans = material('#34466b')
  const white = material('#f4f6fa')
  const dark = material('#1c1c20', { roughness: 0.4 })

  const hips = new Group()
  mesh(new CapsuleGeometry(0.15, 0.12, 6, 16), jeans, [0, 0.02, 0], hips).rotation.z = Math.PI / 2
  const torso = new Group()
  hips.add(torso)
  const chest = mesh(new CapsuleGeometry(0.19, 0.27, 8, 24), hoodie, [0, 0.3, 0], torso)
  chest.scale.set(1.08, 1, 0.8)
  mesh(new TorusGeometry(0.115, 0.045, 10, 24), hoodieDark, [0, 0.53, -0.02], torso).rotation.x = Math.PI / 2 - 0.25   // hood
  mesh(box(0.2, 0.1, 0.04), hoodieDark, [0, 0.19, 0.145], torso)      // front pocket
  mesh(new CylinderGeometry(0.06, 0.07, 0.12, 16), skin, [0, 0.57, 0], torso)
  // Backpack: seen when the camera goes behind
  mesh(box(0.3, 0.38, 0.14, 0.06), material('#f0a02b'), [0, 0.3, -0.22], torso)
  mesh(box(0.22, 0.16, 0.05, 0.02), material('#d4851a'), [0, 0.22, -0.3], torso)

  const head = new Group()
  head.position.y = 0.6
  torso.add(head)
  mesh(new SphereGeometry(0.2, 32, 24), skin, [0, 0.17, 0], head).scale.set(0.95, 1.05, 0.95)
  mesh(new SphereGeometry(0.218, 32, 20, 0, Math.PI * 2, 0, Math.PI * 0.52), hair, [0, 0.19, -0.022], head).rotation.x = -0.32
  for (const [x, y, z, r] of [[-0.1, 0.34, 0.09, 0.075], [0.02, 0.365, 0.1, 0.085], [0.12, 0.33, 0.07, 0.07]]) {
    mesh(new SphereGeometry(r, 16, 12), hair, [x, y, z], head)        // fringe
  }
  const eyes = [-0.07, 0.07].map((x) => {
    const eye = mesh(new SphereGeometry(0.024, 14, 12), dark, [x, 0.175, 0.178], head)
    mesh(box(0.055, 0.012, 0.012, 0.005), hair, [x, 0.228, 0.18], head)
    const glasses = mesh(new TorusGeometry(0.052, 0.007, 8, 28), dark, [x, 0.175, 0.192], head)
    glasses.castShadow = false
    return eye
  })
  mesh(box(0.04, 0.008, 0.008, 0.003), dark, [0, 0.18, 0.2], head)
  mesh(new SphereGeometry(0.022, 12, 10), skin, [0, 0.135, 0.195], head)
  const smile = mesh(new TorusGeometry(0.045, 0.008, 8, 20, Math.PI * 0.8), material('#7d3b30'), [0, 0.105, 0.172], head)
  smile.rotation.z = Math.PI * 1.1
  // Headphones
  mesh(new TorusGeometry(0.215, 0.018, 10, 32, Math.PI), white, [0, 0.19, -0.02], head)
  for (const x of [-0.205, 0.205]) mesh(new CylinderGeometry(0.06, 0.06, 0.05, 20), white, [x, 0.17, -0.02], head).rotation.z = Math.PI / 2

  const arms = [-1, 1].map((side) => {
    const arm = limb(torso, [side * 0.235, 0.46, 0], 0.26, 0.24, 0.062, hoodie, hoodie)
    mesh(new SphereGeometry(0.062, 16, 14), skin, [0, -0.05, 0], arm.end)
    return arm
  })
  const legs = [-1, 1].map((side) => {
    const leg = limb(hips, [side * 0.1, 0, 0], 0.42, 0.4, 0.082, jeans, jeans)
    mesh(box(0.13, 0.09, 0.26, 0.04), white, [0, -0.08, 0.05], leg.end)
    return leg
  })
  return { hips, torso, head, eyes, arms, legs }
}

function buildRoom() {
  const wood = material('#d8b48a')
  const metal = material('#8f98a8', { roughness: 0.4 })
  const room = new Group()

  mesh(box(1.75, 0.05, 0.75), wood, [0, 0.83, 0.72], room)
  for (const x of [-0.8, 0.8]) for (const z of [0.42, 1.02]) mesh(new CylinderGeometry(0.022, 0.018, 0.81, 12), metal, [x, 0.405, z], room)

  // Laptop: the screen faces the student
  const laptop = new Group()
  laptop.position.set(0, 0.86, 0.6)
  room.add(laptop)
  mesh(box(0.54, 0.02, 0.36, 0.008), metal, [0, 0.01, 0], laptop)
  mesh(box(0.46, 0.004, 0.18, 0.002), material('#3a3f4a'), [0, 0.022, -0.04], laptop)
  const lid = new Group()
  lid.position.set(0, 0.02, 0.18)
  lid.rotation.x = 0.28
  laptop.add(lid)
  mesh(box(0.54, 0.35, 0.016, 0.008), metal, [0, 0.18, 0], lid)
  const mark = mesh(new CircleGeometry(0.035, 28), new MeshBasicMaterial({ color: '#ffffff' }), [0, 0.18, 0.0095], lid)
  mark.castShadow = false
  const screen = laptopScreen()
  screen.position.set(0, 0.18, -0.0095)
  screen.rotation.y = Math.PI
  lid.add(screen)

  // Books, mug and plant
  for (const [n, color, turn] of [[0, '#d9487d', 0.1], [1, '#5b5bd6', -0.12], [2, '#0f8f7e', 0.05]]) {
    mesh(box(0.27, 0.045, 0.2, 0.008), material(color), [-0.6, 0.878 + n * 0.046, 0.75], room).rotation.y = turn
  }
  mesh(new CylinderGeometry(0.045, 0.04, 0.1, 20), material('#f4f6fa'), [0.45, 0.905, 0.62], room)
  mesh(new TorusGeometry(0.03, 0.008, 8, 18), material('#f4f6fa'), [0.5, 0.905, 0.62], room)
  mesh(new CylinderGeometry(0.07, 0.055, 0.12, 20), material('#e07a4f'), [0.7, 0.915, 0.86], room)
  const leaf = material('#2f9e5f')
  for (let n = 0; n < 7; n += 1) {
    const blade = mesh(new SphereGeometry(0.045, 12, 10), leaf, [0.7 + Math.cos(n * 0.9) * 0.06, 1.06 + (n % 3) * 0.035, 0.86 + Math.sin(n * 0.9) * 0.06], room)
    blade.scale.set(0.55, 1.9, 0.55)
    blade.rotation.set(Math.sin(n * 0.9) * 0.5, 0, -Math.cos(n * 0.9) * 0.5)
  }

  const chair = new Group()
  room.add(chair)
  const seat = material('#3b4356')
  mesh(box(0.46, 0.07, 0.44, 0.03), seat, [0, 0.4, -0.02], chair)
  mesh(box(0.42, 0.42, 0.06, 0.03), seat, [0, 0.78, -0.38], chair)
  mesh(box(0.05, 0.36, 0.03, 0.01), metal, [0, 0.55, -0.35], chair)
  mesh(box(0.05, 0.03, 0.18, 0.01), metal, [0, 0.4, -0.28], chair)
  mesh(new CylinderGeometry(0.025, 0.025, 0.32, 12), metal, [0, 0.22, -0.02], chair)
  for (let n = 0; n < 5; n += 1) {
    const angle = (n / 5) * Math.PI * 2
    const foot = mesh(box(0.24, 0.025, 0.035, 0.01), metal, [Math.cos(angle) * 0.12, 0.05, Math.sin(angle) * 0.12 - 0.02], chair)
    foot.rotation.y = -angle
  }
  return { room, chair }
}

function buildConfetti(count = 90) {
  const pieces = new InstancedMesh(new BoxGeometry(0.035, 0.05, 0.004), new MeshBasicMaterial(), count)
  pieces.frustumCulled = false
  const seeds = Array.from({ length: count }, (_, n) => {
    pieces.setColorAt(n, new Color(CONFETTI[n % CONFETTI.length]))
    return { x: (Math.random() - 0.5) * 2.6, z: (Math.random() - 0.5) * 1.8, start: Math.random(), spin: 2 + Math.random() * 5 }
  })
  const dummy = new Object3D()
  function update(time, amount) {
    pieces.visible = amount > 0.02
    if (!pieces.visible) return
    seeds.forEach(({ x, z, start, spin }, n) => {
      const fall = (start + time * 0.22) % 1
      dummy.position.set(x + Math.sin(time + n) * 0.08, 2.5 - fall * 2.4, z)
      dummy.rotation.set(time * spin, time * spin * 0.6, n)
      dummy.scale.setScalar(amount * Math.min(1, (1 - fall) * 5))
      dummy.updateMatrix()
      pieces.setMatrixAt(n, dummy.matrix)
    })
    pieces.instanceMatrix.needsUpdate = true
  }
  return { pieces, update }
}

/** Throws if the browser has no WebGL; the caller then shows the plain steps. */
export function createStudentScene(canvas, { getProgress, dark }) {
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = PCFShadowMap

  const scene = new Scene()
  const camera = new PerspectiveCamera(34, 1, 0.1, 30)
  scene.add(new AmbientLight('#ffffff', dark ? 0.35 : 0.8))
  scene.add(new HemisphereLight('#dcecff', dark ? '#1a2a44' : '#cbbfae', dark ? 0.9 : 1.5))
  const sun = new DirectionalLight('#fff4e4', dark ? 1.6 : 2.3)
  sun.position.set(2.2, 4, 2.6)
  sun.castShadow = true
  sun.shadow.mapSize.set(1024, 1024)
  Object.assign(sun.shadow.camera, { left: -2, right: 2, top: 2.6, bottom: -1.5, near: 0.5, far: 10 })
  sun.shadow.normalBias = 0.02
  sun.shadow.radius = 4
  scene.add(sun)
  const rim = new DirectionalLight('#6cb4ff', dark ? 2.2 : 0.8)
  rim.position.set(-3, 2.5, -3)
  scene.add(rim)
  const glow = new PointLight('#8cc8ff', dark ? 0.35 : 0.3, 1.6)   // light from the laptop screen
  glow.position.set(0, 1.12, 0.5)
  scene.add(glow)

  const floor = mesh(new CircleGeometry(1.25, 64), material(dark ? '#16243a' : '#b9cde6', { roughness: 1 }), [0, 0, 0.35], scene)
  floor.rotation.x = -Math.PI / 2
  floor.castShadow = false

  const student = buildStudent()
  const { room, chair } = buildRoom()
  const confetti = buildConfetti()
  scene.add(student.hips, room, confetti.pieces)
  const chips = SKILLS.map(skillChip)
  const cards = CARDS.map(roleCard)
  const sent = sentCard()
  scene.add(...chips, ...cards, sent)

  let progress = getProgress()
  let frame = 0
  let last = 0
  let time = 0

  /** Value of a named pose setting at the current progress; each pose is held for a while around 0, ½ and 1. */
  function pose(name) {
    const [a, b, c] = POSES[name]
    return progress < 0.5 ? lerp(a, b, smoothstep(progress, 0.2, 0.45)) : lerp(b, c, smoothstep(progress, 0.62, 0.86))
  }

  function placeStudent() {
    const { hips, torso, head, eyes, arms: [left, right], legs } = student
    const typing = pose('chips')
    const cheer = pose('sent')
    const bounce = Math.abs(Math.sin(time * 4)) * 0.035 * cheer
    hips.position.set(0, pose('hipsY') + bounce, pose('hipsZ'))
    torso.rotation.x = pose('lean')
    torso.scale.y = 1 + Math.sin(time * 1.8) * 0.006   // breathing
    head.rotation.set(pose('headX') + Math.sin(time * 1.1) * 0.025, Math.sin(time * 0.6) * 0.1, Math.sin(time * 4) * 0.05 * cheer)
    const blink = time % 3.4 < 0.12 ? 0.1 : 1
    eyes.forEach((eye) => { eye.scale.y = blink })
    left.joint.rotation.set(pose('leftArm') + Math.sin(time * 15) * 0.02 * typing, 0, -pose('leftOut') - Math.sin(time * 4) * 0.08 * cheer)
    right.joint.rotation.set(pose('rightArm') + Math.sin(time * 13 + 1) * 0.02 * typing, 0, pose('rightOut'))
    left.middle.rotation.x = pose('leftElbow') + Math.sin(time * 15) * 0.05 * typing
    right.middle.rotation.x = pose('rightElbow') + Math.sin(time * 13 + 1) * 0.05 * typing
    legs.forEach((leg) => {
      leg.joint.rotation.x = pose('thigh')
      leg.middle.rotation.x = pose('knee')
    })
    chair.position.z = pose('chairZ')
  }

  function placeLabels() {
    const typing = pose('chips')
    chips.forEach((chip, n) => {
      const flight = (time * 0.16 + n / chips.length) % 1   // 0 far away → 1 inside the laptop
      const angle = n * 1.26 + 0.4
      const inward = smoothstep(flight, 0.35, 1)
      chip.position.set(lerp(Math.cos(angle) * 0.85, 0, inward), lerp(1.62 + Math.sin(angle * 2) * 0.22 + Math.sin(time + n) * 0.03, 1.05, inward), lerp(0.75 + Math.sin(angle) * 0.35, 0.62, inward))
      chip.scale.setScalar(Math.max(0.001, typing * smoothstep(flight, 0, 0.12) * (1 - smoothstep(flight, 0.75, 1))))
      chip.quaternion.copy(camera.quaternion)
    })
    const shown = pose('cards')
    const sorted = smoothstep(progress, 0.4, 0.5)
    cards.forEach((card, n) => {
      const [, , before, rank] = CARDS[n]
      const place = lerp(before, rank, sorted)
      card.position.set(-0.12 + Math.sin(sorted * Math.PI) * (n - 1) * 0.16, lerp(1.1, 1.98 - place * 0.31, shown) + Math.sin(time * 1.4 + n) * 0.012, 1.0)
      card.scale.setScalar(Math.max(0.001, shown * (rank === 0 ? 1 + sorted * 0.1 : 1)))
      card.quaternion.copy(camera.quaternion)
    })
    const cheer = pose('sent')
    student.arms[1].end.getWorldPosition(sent.position)
    sent.position.y += 0.27
    sent.scale.setScalar(Math.max(0.001, cheer))
    sent.quaternion.copy(camera.quaternion)
    for (const label of [...chips, ...cards, sent]) label.visible = label.scale.x > 0.01
  }

  function render() {
    const orbit = pose('orbit') + Math.sin(time * 0.3) * 0.05
    const distance = pose('distance') * (camera.aspect < 0.9 ? 1.25 : 1)
    camera.position.set(Math.sin(orbit) * distance, pose('height'), 0.35 + Math.cos(orbit) * distance)
    camera.lookAt(0, pose('lookY'), 0.35)
    camera.updateMatrixWorld()
    placeStudent()
    student.hips.updateMatrixWorld(true)
    placeLabels()
    confetti.update(time, pose('sent'))
    renderer.render(scene, camera)
  }
  function tick(now) {
    const delta = Math.min(0.05, (now - last) / 1000)
    last = now
    time += delta
    progress = damp(progress, getProgress(), 6, delta)   // eases towards the scroll position
    render()
    frame = requestAnimationFrame(tick)
  }

  return {
    resize() {
      const { clientWidth: width, clientHeight: height } = canvas
      if (!width || !height) return
      renderer.setSize(width, height, false)
      camera.aspect = width / height
      camera.updateProjectionMatrix()
      render()
    },
    play() {
      cancelAnimationFrame(frame)
      last = performance.now()
      frame = requestAnimationFrame(tick)
    },
    pause: () => cancelAnimationFrame(frame),
    dispose() {
      cancelAnimationFrame(frame)
      scene.traverse((object) => {
        object.geometry?.dispose()
        object.material?.map?.dispose()
        object.material?.dispose()
      })
      sun.shadow.map?.dispose()
      renderer.dispose()
    },
  }
}
