import { NavLink, Outlet } from 'react-router'

import { t } from '../i18n/he'
import { UserSwitcher } from '../users/UserSwitcher'

export function Layout() {
  return (
    <>
      <header className="app-header">
        <div className="app-header-inner">
          <NavLink to="/deposits" className="brand">
            <img src="/favicon.svg" alt="" width={28} height={28} />
            <span>{t.appName}</span>
          </NavLink>
          <nav className="tabs" aria-label={t.nav.main}>
            <NavLink to="/imports" className="tab">
              {t.nav.imports}
            </NavLink>
            <NavLink to="/deposits" className="tab">
              {t.nav.deposits}
            </NavLink>
            <NavLink to="/assistant" className="tab">
              {t.nav.assistant}
            </NavLink>
          </nav>
          <UserSwitcher />
        </div>
      </header>
      <main>
        <Outlet />
      </main>
    </>
  )
}
