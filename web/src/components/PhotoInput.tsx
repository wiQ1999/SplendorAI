import { useEffect, useId, useState } from 'react'
import { ApiError, api, type Catalog, type PhotoReading } from '../api'
import { isUncertain, labelOf, prepare } from '../photo'
import { photoError, text } from '../text'
import { Sheet } from './Sheet'

interface Props {
  catalog: Catalog
  /** What the photo should show, so that it can be read well. */
  advice: string
  onUse: (reading: PhotoReading) => void
}

interface Result {
  url: string
  reading: PhotoReading
}

/** Takes or chooses a photo, shows what was recognised and asks to accept it. */
export function PhotoInput({ catalog, advice, onUse }: Props) {
  const id = useId()
  const [reading, setReading] = useState(false)
  const [result, setResult] = useState<Result | null>(null)
  const [error, setError] = useState<string | null>(null)
  const url = result?.url

  useEffect(() => {
    if (url) return () => URL.revokeObjectURL(url)
  }, [url])

  const read = async (file: File) => {
    setReading(true)
    setError(null)
    try {
      const photo = await prepare(file).catch(() => null)
      if (photo === null) setError(photoError('photo_format'))
      else setResult({ reading: await api.readPhoto(photo), url: URL.createObjectURL(photo) })
    } catch (reason) {
      setError(reason instanceof ApiError ? photoError(reason.detail) : text.connectionLost)
    }
    setReading(false)
  }

  const uncertain = result?.reading.parts.filter(isUncertain).length ?? 0

  return (
    <div className="photo-input">
      <label htmlFor={id} className={reading ? 'quiet busy' : 'quiet'}>
        {reading ? text.photo.reading : text.photo.choose}
      </label>
      <input
        id={id}
        className="file"
        type="file"
        accept="image/*"
        disabled={reading}
        onChange={(event) => {
          const file = event.target.files?.[0]
          event.target.value = ''
          if (file) void read(file)
        }}
      />
      <p className="hint">{advice}</p>
      {error && <p role="alert">{error}</p>}

      {result && (
        <Sheet title={text.photo.check} onCancel={() => setResult(null)}>
          <Overlay catalog={catalog} {...result} />
          <p className="hint">
            {result.reading.parts.length === 0
              ? text.photo.nothing
              : text.photo.found(result.reading.parts.length, uncertain)}
          </p>
          <button
            className="primary"
            disabled={result.reading.parts.length === 0}
            onClick={() => {
              onUse(result.reading)
              setResult(null)
            }}
          >
            {text.photo.use}
          </button>
        </Sheet>
      )}
    </div>
  )
}

function Overlay({ catalog, url, reading }: Result & { catalog: Catalog }) {
  const { width, height, parts } = reading
  const size = Math.max(width, height) / 38
  return (
    <svg className="photo" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={text.photo.check}>
      <image href={url} width={width} height={height} />
      {parts.map((part, index) => {
        const x = part.corners.reduce((sum, corner) => sum + corner[0], 0) / 4
        const y = part.corners.reduce((sum, corner) => sum + corner[1], 0) / 4
        return (
          <g key={index} className={isUncertain(part) ? 'uncertain' : undefined}>
            <polygon points={part.corners.map((corner) => corner.join(',')).join(' ')} />
            <text x={x} y={y} fontSize={size}>
              {labelOf(part, catalog)}
            </text>
          </g>
        )
      })}
    </svg>
  )
}
