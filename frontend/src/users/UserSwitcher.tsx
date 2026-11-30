import { DEMO_USERS, useMe, useUser } from './UserContext'

export function UserSwitcher() {
  const { user, setUser } = useUser()
  const me = useMe()

  return (
    <div className="user-switcher">
      {me.data && (
        <span className="badge badge-outline" title="Role and branch as resolved by the server">
          {me.data.role}
          {me.data.branch_id ? ` · ${me.data.branch_id}` : ' · all branches'}
        </span>
      )}
      <label className="sr-only" htmlFor="user-select">
        Signed in as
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
