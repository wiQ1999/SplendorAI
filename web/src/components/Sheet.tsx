import { type ReactNode, useEffect, useRef } from 'react'
import { text } from '../text'

interface Props {
  title: string
  /** Waits until the last move has finished moving on the screen. */
  delayed?: boolean
  cancelLabel?: string
  onCancel: () => void
  children: ReactNode
}

/** A modal panel at the bottom of the screen. */
export function Sheet({ title, delayed, cancelLabel, onCancel, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])

  return (
    <dialog
      ref={ref}
      className={delayed ? 'sheet delayed' : 'sheet'}
      aria-label={title}
      onCancel={(event) => {
        event.preventDefault()
        onCancel()
      }}
    >
      <header>
        <h2>{title}</h2>
        <button className="quiet" onClick={onCancel}>
          {cancelLabel ?? text.cancel}
        </button>
      </header>
      {children}
    </dialog>
  )
}
