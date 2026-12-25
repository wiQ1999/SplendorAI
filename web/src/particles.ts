import { SHAPES } from './gems'

/** Brighter than the gems on the table, because they fly over a dark background. */
const CONFETTI = ['#f4f8ff', '#4c93ff', '#23c47a', '#ff4d61', '#ffc933', '#ff9d2e', '#c98bff']
const RUBY = ['#ff8a94', '#ef4557', '#c2303c', '#94202c', '#6d1721']
const ASH = ['#8d989f', '#6f7a82', '#a9b3b8']

const GRAVITY = 900
/** The longest step of the simulation, so a hidden tab does not make pieces jump. */
const LONGEST_STEP = 1 / 30

interface Particle {
  x: number
  y: number
  speedX: number
  speedY: number
  size: number
  color: string
  shape: 'paper' | 'ribbon' | 'gem' | 'shard' | 'dust'
  /** Outline of a gem or a shard, one unit wide. */
  path?: Path2D
  angle: number
  spin: number
  /** Turning around the flat side, which makes paper flutter. */
  flip: number
  flipSpeed: number
  /** Share of gravity that pulls the piece. */
  weight: number
  /** How fast the air slows the piece down. */
  drag: number
  age: number
  life: number
  /** Whether the piece stops at the bottom instead of leaving the screen. */
  settles: boolean
}

interface Screen {
  width: number
  height: number
}

/** Adds the pieces that appear between two moments, in seconds from the start. */
type Emitter = (from: number, to: number, screen: Screen) => Particle[]

const between = (low: number, high: number) => low + Math.random() * (high - low)
const oneOf = <T>(items: readonly T[]) => items[Math.floor(Math.random() * items.length)]
const many = (count: number, create: () => Particle) => Array.from({ length: count }, create)
const isWithin = (moment: number, from: number, to: number) => from <= moment && moment < to

/** The number of pieces for a time step when a given number appears every second. */
const flow = (rate: number, seconds: number) =>
  Math.floor(rate * Math.min(seconds, LONGEST_STEP) + Math.random())

/** Small screens get fewer pieces, which look equally dense there. */
const density = ({ width, height }: Screen) =>
  Math.min(1, Math.max(0.45, Math.sqrt(width * height) / 1000))

function scaledGem(shape: string): Path2D {
  const path = new Path2D()
  path.addPath(new Path2D(shape), new DOMMatrix().scale(1 / 18).translate(-12, -12))
  return path
}

function confettiPiece(x: number, y: number, speedX: number, speedY: number): Particle {
  const shape = oneOf(['paper', 'paper', 'paper', 'ribbon', 'gem'] as const)
  return {
    x,
    y,
    speedX,
    speedY,
    shape,
    path: shape === 'gem' ? scaledGem(oneOf(SHAPES)) : undefined,
    size: shape === 'gem' ? between(16, 26) : between(9, 15),
    color: oneOf(CONFETTI),
    angle: between(0, 2 * Math.PI),
    spin: between(-4, 4),
    flip: between(0, 2 * Math.PI),
    flipSpeed: between(5, 12),
    weight: shape === 'gem' ? 0.55 : between(0.28, 0.42),
    drag: shape === 'gem' ? 1 : between(1.5, 2.1),
    age: 0,
    life: 9,
    settles: false,
  }
}

const VOLLEYS = [0.15, 0.75, 1.6]
const SHOWER_END = 4

/** Shots from both bottom corners, then a shower from above. */
export const confetti: Emitter = (from, to, screen) => {
  const { width, height } = screen
  const amount = density(screen)
  const shot = (side: -1 | 1) => () => {
    // Tall screens need steeper shots, or the pieces leave through the opposite edge.
    const reach = between(0.25, 1.15) * width
    const power = between(1.2, 2.5) * Math.sqrt(height * GRAVITY * 0.7)
    const x = side === 1 ? -10 : width + 10
    return confettiPiece(x, height * 0.92, side * reach * 1.7, -power)
  }
  const pieces = VOLLEYS.filter((moment) => isWithin(moment, from, to)).flatMap(() => [
    ...many(Math.round(75 * amount), shot(1)),
    ...many(Math.round(75 * amount), shot(-1)),
  ])
  if (from > 0.9 && from < SHOWER_END) {
    const falling = () =>
      confettiPiece(between(0, width), -20, between(-60, 60), between(40, 180))
    pieces.push(...many(flow(60 * amount, to - from), falling))
  }
  return pieces
}

/** A random triangle, sharp like broken glass. */
function shardOutline(): Path2D {
  const path = new Path2D()
  path.moveTo(between(-0.6, -0.35), between(-0.3, 0.1))
  path.lineTo(between(0.2, 0.6), between(-0.6, -0.2))
  path.lineTo(between(-0.1, 0.35), between(0.3, 0.7))
  path.closePath()
  return path
}

function shard(x: number, y: number, speedX: number, speedY: number, colors: string[]): Particle {
  return {
    x,
    y,
    speedX,
    speedY,
    shape: 'shard',
    path: shardOutline(),
    size: between(9, 30),
    color: oneOf(colors),
    angle: between(0, 2 * Math.PI),
    spin: between(-7, 7),
    flip: between(0, 2 * Math.PI),
    flipSpeed: between(2, 6),
    weight: 0.75,
    drag: 0.5,
    age: 0,
    life: between(6, 9),
    settles: true,
  }
}

function ash(x: number, y: number): Particle {
  return {
    x,
    y,
    speedX: between(-18, 18),
    speedY: between(25, 70),
    shape: 'dust',
    size: between(2, 5),
    color: oneOf(ASH),
    angle: 0,
    spin: 0,
    flip: between(0, 2 * Math.PI),
    flipSpeed: between(1, 2.5),
    weight: 0.02,
    drag: 0.3,
    age: 0,
    life: 14,
    settles: false,
  }
}

/** When the gem of a lost game breaks, in seconds. The styles use the same moment. */
const BREAK = 1.25
const ASH_END = 7

/** Splinters of a gem that breaks at a given place, under slowly falling ash. */
export function shatter(center: () => { x: number; y: number }): Emitter {
  return (from, to, screen) => {
    const amount = density(screen)
    const pieces: Particle[] = []
    if (isWithin(BREAK, from, to)) {
      const { x, y } = center()
      const splinter = () => {
        const direction = between(0, 2 * Math.PI)
        const speed = between(120, 620)
        const speedX = Math.cos(direction) * speed
        const speedY = Math.sin(direction) * speed - 220
        return shard(x + between(-30, 30), y + between(-26, 26), speedX, speedY, RUBY)
      }
      pieces.push(...many(Math.round(110 * amount), splinter))
    }
    if (from > BREAK && from < ASH_END) {
      const flake = () => ash(between(0, screen.width), -10)
      pieces.push(...many(flow(32 * amount, to - from), flake))
    }
    return pieces
  }
}

function move(piece: Particle, seconds: number, floor: number) {
  piece.age += seconds
  const slowing = Math.exp(-piece.drag * seconds)
  piece.speedX *= slowing
  piece.speedY = piece.speedY * slowing + GRAVITY * piece.weight * seconds
  piece.x += piece.speedX * seconds
  piece.y += piece.speedY * seconds
  piece.angle += piece.spin * seconds
  piece.flip += piece.flipSpeed * seconds
  if (piece.shape !== 'shard') piece.x += Math.sin(piece.flip * 0.6) * 22 * seconds

  const rest = floor - piece.size * 0.3
  if (!piece.settles || piece.y < rest) return
  piece.y = rest
  const bounces = piece.speedY > 90
  piece.speedY = bounces ? -piece.speedY * 0.32 : 0
  piece.speedX *= bounces ? 0.6 : 0.8
  piece.spin *= bounces ? 0.5 : 0
  piece.flipSpeed *= bounces ? 0.5 : 0
}

function draw(context: CanvasRenderingContext2D, piece: Particle) {
  const { size, path } = piece
  // Below zero the back side is visible, which is a little darker.
  const facing = Math.cos(piece.flip)
  const thickness = Math.max(Math.abs(facing), piece.shape === 'shard' ? 0.35 : 0.12)
  context.save()
  context.globalAlpha = Math.min(1, (piece.life - piece.age) / 1.5)
  context.translate(piece.x, piece.y)
  context.rotate(piece.angle)
  context.fillStyle = piece.color
  switch (piece.shape) {
    case 'dust':
      context.globalAlpha *= 0.55 + 0.25 * facing
      context.beginPath()
      context.arc(0, 0, size / 2, 0, 2 * Math.PI)
      context.fill()
      break
    case 'ribbon':
      context.strokeStyle = piece.color
      context.lineWidth = size * 0.28
      context.lineCap = 'round'
      context.beginPath()
      for (let step = 0; step <= 12; step++) {
        const y = Math.sin(step * 0.95 + piece.flip) * size * 0.38
        context.lineTo((step / 12 - 0.5) * size * 3, y)
      }
      context.stroke()
      break
    default:
      context.scale(size, size * thickness)
      if (path) context.fill(path)
      else context.fillRect(-0.5, -0.32, 1, 0.64)
      context.fillStyle = facing > 0 ? 'rgb(255 255 255 / 0.22)' : 'rgb(0 0 0 / 0.2)'
      if (path) {
        context.fill(path)
        context.strokeStyle = 'rgb(255 255 255 / 0.55)'
        context.lineWidth = 0.05
        context.stroke(path)
      } else context.fillRect(-0.5, -0.32, 1, 0.64)
  }
  context.restore()
}

/** Plays an effect until its last piece is gone. Returns a function that ends it earlier. */
export function playParticles(canvas: HTMLCanvasElement, emit: Emitter, duration: number) {
  const context = canvas.getContext('2d')
  if (!context) return () => {}

  let pieces: Particle[] = []
  let screen: Screen = { width: 0, height: 0 }
  const fit = () => {
    const sharpness = Math.min(devicePixelRatio, 2)
    screen = { width: canvas.clientWidth, height: canvas.clientHeight }
    canvas.width = screen.width * sharpness
    canvas.height = screen.height * sharpness
    context.setTransform(sharpness, 0, 0, sharpness, 0, 0)
  }
  fit()
  addEventListener('resize', fit)

  let time = 0
  let previous = performance.now()
  let frame = 0
  const advance = (now: number) => {
    // Pieces appear by the clock, so they stay in step with the animations of the styles.
    const passed = Math.max(now - previous, 0) / 1000
    const seconds = Math.min(passed, LONGEST_STEP)
    previous = now
    pieces.push(...emit(time, time + passed, screen))
    time += passed
    pieces.forEach((piece) => move(piece, seconds, screen.height))
    pieces = pieces.filter(({ age, life, y }) => age < life && y < screen.height + 60)
    context.clearRect(0, 0, screen.width, screen.height)
    pieces.forEach((piece) => draw(context, piece))
    if (time < duration || pieces.length > 0) frame = requestAnimationFrame(advance)
  }
  frame = requestAnimationFrame(advance)

  return () => {
    cancelAnimationFrame(frame)
    removeEventListener('resize', fit)
  }
}

/** Seconds during which new pieces can appear. */
export const EMISSION = { win: SHOWER_END, loss: ASH_END }
