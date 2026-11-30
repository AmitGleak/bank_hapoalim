import { ROLE_LABELS, branchLabel, t } from '../i18n/he'
import { DEMO_USERS, useMe, useUser } from './UserContext'

export function UserSwitcher() {
  const { user, setUser } = useUser()
  const me = useMe()

  return (
    <div className="user-switcher">
      {me.data && (
        <span className="badge badge-outline" title={t.serverIdentity}>
          {ROLE_LABELS[me.data.role] ?? me.data.role} · {branchLabel(me.data.branch_id)}
        </span>
      )}
      <label className="sr-only" htmlFor="user-select">
        {t.signedInAs}
      </label>
      <select id="user-select" className="select" value={user} onChange={(e) => setUser(e.target.value)}>
        {DEMO_USERS.map((u) => (
          <option key={u.username} value={u.username}>
            {u.label}
          </option>
        ))}
      </select>
    </div>
  )
}
