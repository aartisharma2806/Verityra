import { useEffect, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';

import { cn } from '../../lib/cn';
import { MobileSidebar } from './MobileSidebar';
import { SearchDialog } from './SearchDialog';
import { SidebarContent } from './Sidebar';
import { Topbar } from './Topbar';

const SIDEBAR_STORAGE_KEY = 'verityra.demo.sidebar-collapsed';

function readCollapsedPreference(): boolean {
  try {
    return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true';
  } catch {
    return false;
  }
}

export function AppShell() {
  const { pathname } = useLocation();
  const [collapsed, setCollapsed] = useState<boolean>(readCollapsedPreference);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    function handleGlobalShortcut(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setSearchOpen(true);
      }
    }
    window.addEventListener('keydown', handleGlobalShortcut);
    return () => window.removeEventListener('keydown', handleGlobalShortcut);
  }, []);

  function toggleCollapsed() {
    setCollapsed((current) => {
      const next = !current;
      try {
        window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(next));
      } catch {
        // The layout still toggles for this session when storage is blocked.
      }
      return next;
    });
  }

  return (
    <div className="min-h-screen bg-canvas">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[80] focus:rounded-control focus:bg-surface focus:px-3 focus:py-2 focus:text-sm focus:font-semibold focus:text-brand focus:shadow-popover"
      >
        Skip to main content
      </a>

      <aside
        aria-label="Sidebar"
        className={cn(
          'fixed inset-y-0 left-0 z-40 hidden border-r border-white/[0.06] shadow-sidebar transition-[width] duration-200 lg:block',
          collapsed ? 'w-[76px]' : 'w-[264px]',
        )}
      >
        <SidebarContent
          collapsed={collapsed}
          showCollapseControl
          onCollapseToggle={toggleCollapsed}
        />
      </aside>

      <div
        className={cn(
          'flex min-h-screen min-w-0 flex-col transition-[padding-left] duration-200',
          collapsed ? 'lg:pl-[76px]' : 'lg:pl-[264px]',
        )}
      >
        <Topbar
          onOpenMobile={() => setMobileOpen(true)}
          onOpenSearch={() => setSearchOpen(true)}
        />

        <main
          id="main-content"
          tabIndex={-1}
          className="mx-auto w-full min-w-0 max-w-[1480px] flex-1 px-4 pb-10 pt-6 focus:outline-none sm:px-6 lg:px-8 lg:pt-7"
        >
          <Outlet />
        </main>

        <footer className="mx-auto flex w-full max-w-[1480px] flex-col gap-1 px-4 pb-6 text-[11px] leading-4 text-muted sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <span>Verityra · Milestone 6 preview</span>
          <span>Overview figures are demo data. Organization, procurement, evidence, discrepancy and report records load from the Verityra API.</span>
        </footer>
      </div>

      <MobileSidebar open={mobileOpen} onOpenChange={setMobileOpen} />
      <SearchDialog open={searchOpen} onOpenChange={setSearchOpen} />
    </div>
  );
}
