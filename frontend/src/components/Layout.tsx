import { NavLink, Outlet } from 'react-router'

import { UserSwitcher } from '../users/UserSwitcher'

export function Layout() {
  return (
    <>
      <header className="app-header">
        <div className="app-header-inner">
          <NavLink to="/deposits" className="brand">
            <img src="/favicon.svg" alt="" width={28} height={28} />
            <span>Deposit Operations</span>
          </NavLink>
          <nav className="tabs" aria-label="Main">
            <NavLink to="/imports" className="tab">
              Imports
            </NavLink>
            <NavLink to="/deposits" className="tab">
              Deposits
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
