import { useEffect, useId, useRef, useState } from 'react'
import { ApiError, api, type Catalog, type MapPart, type PhotoReading, type TableMap } from '../api'
import { areasIn, isUncertain, prepare, withSeat } from '../photo'
import { mistakesIn } from '../mistakes'
import { CancelledError } from '../tasks'
import { describeMistake, photoError, text } from '../text'
import { PartEditor } from './PartEditor'
import { Sheet } from './Sheet'
import { MapView, PhotoView } from './TableMap'

interface Props {
  catalog: Catalog
  names: string[]
  /** Seat of the person using the app, who most likely took the first photo. */
  advised: number
  onUse: (parts: MapPart[], seats: number[]) => void
}

interface Photo {
  url: string
  reading: PhotoReading
}

interface Result {
  map: TableMap
  /** For each area on the map, the seat of the player. */
  seats: number[]
}

/** Reads photos of the whole table, shows a map of it and lets a person correct it. */
export function TableScan({ catalog, names, advised, onUse }: Props) {
  const [photos, setPhotos] = useState<Photo[]>([])
  const [progress, setProgress] = useState<string | null>(null)
  const [result, setResult] = useState<Result | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [shown, setShown] = useState<number | null>(null)
  const [edited, setEdited] = useState<number | null>(null)
  const urls = useRef<string[]>([])
  const reading = useRef<AbortController | null>(null)

  const stop = () => {
    reading.current?.abort()
    reading.current = null
    setProgress(null)
  }

  useEffect(() => () => urls.current.forEach((url) => URL.revokeObjectURL(url)), [])
  useEffect(() => () => reading.current?.abort(), [])

  const read = async (files: File[]) => {
    setError(null)
    const control = new AbortController()
    reading.current = control
    const all = result ? [...photos] : []
    try {
      for (const [index, file] of files.entries()) {
        const show = (place: number | null) =>
          setProgress(text.scan.reading(index + 1, files.length, place))
        show(null)
        const photo = await prepare(file).catch(() => null)
        if (photo === null) throw new ApiError(422, 'photo_format')
        if (control.signal.aborted) throw new CancelledError()
        const reading = await api.readPhoto(photo, { signal: control.signal, onPlace: show })
        const url = URL.createObjectURL(photo)
        urls.current.push(url)
        all.push({ url, reading })
      }
      setProgress(text.scan.joining)
      const readings = all.map(({ reading }) => reading)
      const map = await api.mapTable(readings, names.length)
      if (control.signal.aborted) throw new CancelledError()
      setPhotos(all)
      setResult({ map, seats: names.map((_, area) => (advised + area) % names.length) })
      setShown(null)
    } catch (reason) {
      if (!(reason instanceof CancelledError)) {
        setError(reason instanceof ApiError ? photoError(reason.detail) : text.connectionLost)
      }
    }
    if (reading.current === control) setProgress(null)
  }

  const change = (index: number, part: MapPart | null) => {
    if (!result) return
    const parts = result.map.parts.flatMap((old, i) => (i !== index ? [old] : part ? [part] : []))
    setResult({ ...result, map: { ...result.map, parts } })
    if (part === null) setEdited(null)
  }

  const parts = result?.map.parts ?? []
  const areas = areasIn(parts)
  const mistakes = mistakesIn(parts, names.length, catalog)
  const mistaken = new Set(mistakes.flatMap((mistake) => mistake.parts))
  const uncertain = parts.filter(isUncertain).length

  return (
    <div className="scan">
      <PhotoButton label={text.scan.choose} progress={progress} onFiles={read} onStop={stop} />
      <p className="hint">{text.scan.advice}</p>
      {error && !result && <p role="alert">{error}</p>}

      {result && (
        <Sheet
          title={text.scan.title}
          onCancel={() => {
            stop()
            setResult(null)
          }}
        >
          <div className="views" role="group" aria-label={text.scan.views}>
            {[null, ...photos.keys()].map((view) => (
              <button key={view} aria-pressed={view === shown} onClick={() => setShown(view)}>
                {view === null ? text.scan.map : text.scan.photo(view + 1)}
              </button>
            ))}
          </div>

          {shown === null ? (
            <MapView
              {...result}
              names={names}
              mistaken={mistaken}
              catalog={catalog}
              onSelect={setEdited}
            />
          ) : (
            <PhotoView
              {...photos[shown]}
              index={shown}
              parts={parts}
              mistaken={mistaken}
              catalog={catalog}
              onSelect={setEdited}
            />
          )}

          {mistakes.length > 0 && (
            <div role="status" className="mistakes">
              {text.scan.mistakes}
              <ul>
                {mistakes.map((mistake, i) => (
                  <li key={i}>
                    {describeMistake(mistake, parts, (area) => names[result.seats[area]], catalog)}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <p className="hint">
            {parts.length === 0 ? text.scan.nothing : text.scan.found(parts.length, uncertain)}
          </p>

          {areas.length > 0 && (
            <div className="areas">
              {areas.map((area) => (
                <label key={area}>
                  {text.scan.area(area + 1)}
                  <select
                    value={result.seats[area]}
                    onChange={(event) => {
                      const seat = Number(event.target.value)
                      const seats = withSeat(result.seats, area, seat, areas.length)
                      setResult({ ...result, seats })
                    }}
                  >
                    {names.map((name, seat) => (
                      <option key={seat} value={seat}>
                        {name}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
            </div>
          )}

          {error && <p role="alert">{error}</p>}
          <PhotoButton label={text.scan.more} progress={progress} onFiles={read} onStop={stop} />
          <button
            className="primary"
            disabled={parts.length === 0 || progress !== null}
            onClick={() => {
              onUse(parts, result.seats)
              setResult(null)
            }}
          >
            {text.scan.use}
          </button>

          {edited !== null && parts[edited] && (
            <PartEditor
              part={parts[edited]}
              parts={parts}
              seats={result.seats}
              names={names}
              catalog={catalog}
              onChange={(part) => change(edited, part)}
              onClose={() => setEdited(null)}
            />
          )}
        </Sheet>
      )}
    </div>
  )
}

interface ButtonProps {
  label: string
  /** What is happening now, while the button cannot be used. */
  progress: string | null
  onFiles: (files: File[]) => Promise<void>
  onStop: () => void
}

function PhotoButton({ label, progress, onFiles, onStop }: ButtonProps) {
  const id = useId()
  return (
    <div className="photo-input">
      <label htmlFor={id} className={progress ? 'quiet busy' : 'quiet'}>
        {progress ?? label}
      </label>
      <input
        id={id}
        className="file"
        type="file"
        accept="image/*"
        multiple
        disabled={progress !== null}
        onChange={(event) => {
          const files = [...(event.target.files ?? [])]
          event.target.value = ''
          if (files.length > 0) void onFiles(files)
        }}
      />
      {progress && (
        <button className="quiet" onClick={onStop}>
          {text.cancel}
        </button>
      )}
    </div>
  )
}
