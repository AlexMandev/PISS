import { Suspense } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { DataStatusBanner } from './DataStatusBanner';
import { ErrorBoundary } from './ErrorBoundary';
import { Loader } from './ui';

const NAV_ITEMS = [
  { to: '/', label: 'Наблюдение' },
  { to: '/scenarios', label: 'Сценарии' },
  { to: '/compare', label: 'Сравнение' },
  { to: '/recommendations', label: 'Препоръки' },
  { to: '/report', label: 'Справка за общината' },
  { to: '/data', label: 'Данни' },
];

export function Layout() {
  const { pathname } = useLocation();
  return (
    <div className="app">
      <header className="topbar no-print">
        <NavLink to="/" className="topbar__brand">
          <img src="/favicon.svg" alt="" width={26} height={26} />
          DroneDash · Цифров двойник
        </NavLink>
        <nav className="topbar__nav" aria-label="Основна навигация">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) => (isActive ? 'topbar__link topbar__link--active' : 'topbar__link')}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </header>
      <DataStatusBanner />
      <main className="app__main">
        <ErrorBoundary key={pathname}>
          <Suspense fallback={<Loader label="Зареждане на страницата…" />}>
            <Outlet />
          </Suspense>
        </ErrorBoundary>
      </main>
    </div>
  );
}
