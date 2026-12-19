import { type RefObject, useEffect, useLayoutEffect, useRef } from 'react'
import type { Catalog } from '../api'
import type { Flight, Item } from '../flights'
import { GEMS } from '../gems'
import { CardFace } from './CardView'
import { Chip } from './Token'

const DURATION = 900
const STAGGER = 90
/** Time to see the last element in its place. */
const REST = 120

const findSpot = (name: string) =>
  document.querySelector(`[data-spot="${name}"]`)?.getBoundingClientRect()

interface Props {
  flights: Flight[]
  catalog: Catalog
  /** Called once everything has arrived. */
  onLanded: () => void
}

/** Draws taken tokens and cards on their way between the board and a player. */
export function Flights({ flights, catalog, onLanded }: Props) {
  useEffect(() => {
    const timer = setTimeout(onLanded, DURATION + STAGGER * (flights.length - 1) + REST)
    return () => clearTimeout(timer)
  }, [flights, onLanded])

  return (
    <div className="flights" aria-hidden="true">
      {flights.map((flight, index) => (
        <FlyingItem key={index} flight={flight} catalog={catalog} delay={index * STAGGER} />
      ))}
    </div>
  )
}

interface FlyingItemProps {
  flight: Flight
  catalog: Catalog
  delay: number
}

function FlyingItem({ flight, catalog, delay }: FlyingItemProps) {
  const ref = useRef<HTMLDivElement>(null)
  useFlight(ref, flight, delay)
  return (
    <div ref={ref} className="flight">
      <ItemView item={flight.item} catalog={catalog} />
    </div>
  )
}

function useFlight(ref: RefObject<HTMLDivElement | null>, flight: Flight, delay: number) {
  useLayoutEffect(() => {
    const element = ref.current
    const from = findSpot(flight.from)
    const to = findSpot(flight.to)
    // Places are measured from the corner of the page, so scrolling does not shift the flight.
    const page = element?.offsetParent?.getBoundingClientRect()
    if (!element || !page || !from || !to) return

    const isToken = flight.item.kind === 'token'
    const width = isToken ? Math.min(from.height, from.width, 40) : from.width
    const height = isToken ? width : from.height
    element.style.width = `${width}px`
    element.style.height = `${height}px`

    const at = (box: DOMRect, scale: number) => {
      const x = box.left - page.left + box.width / 2 - width / 2
      const y = box.top - page.top + box.height / 2 - height / 2
      return `translate(${x}px, ${y}px) scale(${scale})`
    }
    const endScale = Math.min(1, Math.max(to.height / height, 0.25))
    const animation = element.animate(
      [
        { transform: at(from, 1), opacity: 1 },
        { transform: at(from, 1.12), opacity: 1, offset: 0.2 },
        { transform: at(to, endScale), opacity: 1 },
      ],
      { duration: DURATION, delay, easing: 'ease-in-out', fill: 'both' },
    )
    return () => animation.cancel()
  }, [ref, flight, delay])
}

function ItemView({ item, catalog }: { item: Item; catalog: Catalog }) {
  switch (item.kind) {
    case 'token':
      return <Chip token={item.token} />
    case 'card': {
      const card = catalog.cards[item.card]
      return (
        <div className={`card ${GEMS[card.bonus]}`}>
          <CardFace card={card} />
        </div>
      )
    }
    case 'back':
      return <div className="card back">{'•'.repeat(item.tier)}</div>
    case 'noble':
      return (
        <div className="noble">
          <b className="points">{catalog.nobles[item.noble].points}</b>
        </div>
      )
  }
}
