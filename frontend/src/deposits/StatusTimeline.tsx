import { StatusBadge, TONE_ACCENT, statusMeta } from '../components/badges'
import { t } from '../i18n/he'
import { formatDateTime } from '../lib/format'
import type { HistoryEntry } from './api'

export function StatusTimeline({ entries }: { entries: HistoryEntry[] }) {
  return (
    <ol className="timeline">
      {entries.map((h, i) => (
        <li key={i} style={{ '--dot': TONE_ACCENT[statusMeta(h.to_status).tone] } as React.CSSProperties}>
          <div className="timeline-head">
            <span className="row">
              {h.from_status ? (
                <>
                  <StatusBadge status={h.from_status} live={false} /> <span className="faint">←</span>
                </>
              ) : (
                <span className="faint">{t.depositDetail.createdAs}</span>
              )}
              <StatusBadge status={h.to_status} live={false} />
            </span>
            <span className="faint mono">{formatDateTime(h.at)}</span>
          </div>
          <div className="timeline-body">
            {h.reason && <span>{h.reason}</span>}
            <span className="faint">
              {' · '}
              {t.depositDetail.by} {h.actor}
            </span>
          </div>
        </li>
      ))}
    </ol>
  )
}
