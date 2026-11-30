import { TONE_ACCENT, type Tone } from './badges'

interface StatTileProps {
  label: string
  value: number | string
  tone?: Tone
  /** When given, the tile is a toggle button (e.g. a status filter). */
  onClick?: () => void
  pressed?: boolean
}

export function StatTile({ label, value, tone = 'neutral', onClick, pressed }: StatTileProps) {
  const style = { '--tile-accent': TONE_ACCENT[tone] } as React.CSSProperties
  const content = (
    <>
      <div className="tile-label">{label}</div>
      <div className="tile-value mono">{value}</div>
    </>
  )
  if (!onClick) {
    return (
      <div className="tile" style={style}>
        {content}
      </div>
    )
  }
  return (
    <button type="button" className="tile" style={style} onClick={onClick} aria-pressed={pressed}>
      {content}
    </button>
  )
}
