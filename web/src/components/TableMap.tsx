import type { Catalog, Corners, MapPart, PhotoReading, TableMap } from '../api'
import { areasIn, colorOf, isUncertain, labelOf, outlineOf } from '../photo'
import { describePart, text } from '../text'

/** Space around the map for the names of players, in millimetres. */
const MARGIN = 45

const toPoints = (corners: Corners) => corners.map((corner) => corner.join(',')).join(' ')

const middleOf = (corners: Corners) =>
  [0, 1].map((axis) => corners.reduce((sum, corner) => sum + corner[axis], 0) / corners.length)

interface MapProps {
  map: TableMap
  seats: number[]
  names: string[]
  /** Parts that cannot lie where they do. */
  mistaken: Set<number>
  catalog: Catalog
  onSelect: (index: number) => void
}

/** The table seen from above, with an outline around the things of each player. */
export function MapView({ map, seats, names, mistaken, catalog, onSelect }: MapProps) {
  const { width, height, parts } = map
  const box = [-MARGIN, -MARGIN, width + 2 * MARGIN, height + 2 * MARGIN]
  return (
    <svg className="map" viewBox={box.join(' ')} role="group" aria-label={text.scan.map}>
      {areasIn(parts).map((area) => {
        const outline = outlineOf(
          parts.filter(({ owner }) => owner === area).flatMap(({ corners }) => corners),
        )
        const [x, y] = middleOf(outline)
        const ys = outline.map((corner) => corner[1])
        return (
          <g key={area} className="area">
            <polygon points={toPoints(outline)} />
            <text x={x} y={y < height / 2 ? Math.min(...ys) - 25 : Math.max(...ys) + 25}>
              {area + 1}. {names[seats[area]]}
            </text>
          </g>
        )
      })}
      {inDrawingOrder(parts).map(([part, index]) => (
        <Part
          key={index}
          part={part}
          corners={part.corners}
          size={26}
          isMistaken={mistaken.has(index)}
          catalog={catalog}
          onSelect={() => onSelect(index)}
        />
      ))}
    </svg>
  )
}

interface PhotoProps {
  url: string
  reading: PhotoReading
  index: number
  parts: MapPart[]
  mistaken: Set<number>
  catalog: Catalog
  onSelect: (index: number) => void
}

/** One photo with everything that was recognised in it. */
export function PhotoView({
  url,
  reading,
  index,
  parts,
  mistaken,
  catalog,
  onSelect,
}: PhotoProps) {
  const { width, height } = reading
  return (
    <svg
      className="map photo"
      viewBox={`0 0 ${width} ${height}`}
      role="group"
      aria-label={text.scan.photo(index + 1)}
    >
      <image href={url} width={width} height={height} />
      {inDrawingOrder(parts).map(([part, i]) => {
        const corners = part.places[index]
        return (
          corners && (
            <Part
              key={i}
              part={part}
              corners={corners}
              size={Math.max(width, height) / 45}
              isMistaken={mistaken.has(i)}
              catalog={catalog}
              onSelect={() => onSelect(i)}
            />
          )
        )
      })}
    </svg>
  )
}

/** Covered cards first, so that those on top of them are drawn and tapped instead. */
function inDrawingOrder(parts: MapPart[]): [MapPart, number][] {
  const order = ({ kind }: MapPart) => (kind === 'covered' ? 0 : 1)
  return parts
    .map((part, index): [MapPart, number] => [part, index])
    .toSorted(([one], [other]) => order(one) - order(other))
}

interface PartProps {
  part: MapPart
  corners: Corners
  size: number
  isMistaken: boolean
  catalog: Catalog
  onSelect: () => void
}

function Part({ part, corners, size, isMistaken, catalog, onSelect }: PartProps) {
  const classes = [
    'part',
    colorOf(part, catalog),
    isUncertain(part) && 'uncertain',
    isMistaken && 'mistaken',
  ]
  const [left, right, , bottom] = corners
  // Only the top of a covered card can be seen, so its label goes there.
  const [x, y] =
    part.kind === 'covered'
      ? [0, 1].map((axis) => (left[axis] + right[axis]) / 2 + (bottom[axis] - left[axis]) * 0.14)
      : middleOf(corners)
  return (
    <g
      className={classes.filter(Boolean).join(' ')}
      role="button"
      tabIndex={0}
      aria-label={describePart(part, catalog)}
      onClick={onSelect}
      onKeyDown={(event) => {
        if (event.key === 'Enter') onSelect()
      }}
    >
      {part.kind === 'token' ? (
        <ellipse
          cx={x}
          cy={y}
          rx={Math.abs(right[0] - left[0]) / 2}
          ry={Math.abs(bottom[1] - left[1]) / 2}
        />
      ) : (
        <polygon points={toPoints(corners)} />
      )}
      <text x={x} y={y} fontSize={size}>
        {labelOf(part, catalog)}
      </text>
    </g>
  )
}
