import { ChevronRight, Menu, Search } from 'lucide-react';
import { useLocation } from 'react-router-dom';

import { getActiveNavItem } from '../../app/navigation';
import { searchShortcutLabel } from '../../lib/format';
import { NotificationMenu } from './NotificationMenu';
import { ProfileMenu } from './ProfileMenu';

interface TopbarProps {
  onOpenMobile: () => void;
  onOpenSearch: () => void;
}

function getPageTitle(pathname: string): string {
  if (pathname === '/procurement' || pathname === '/procurement/overview') return 'Procurement Overview';
  if (pathname === '/evidence') return 'Evidence Explorer';
  if (/^\/evidence\/.+/.test(pathname)) return 'Evidence Detail';
  if (pathname === '/discrepancies') return 'Discrepancy Management';
  if (/^\/discrepancies\/.+/.test(pathname)) return 'Discrepancy Detail';
  if (pathname === '/reports') return 'Research Reports';
  if (/^\/reports\/.+/.test(pathname)) return 'Report Detail';
  if (pathname === '/procurement/import') return 'Import and Data Sources';
  if (/^\/procurement\/notices\/[^/]+$/.test(pathname)) return 'Notice Detail';
  if (/^\/organizations\/[^/]+\/procurement$/.test(pathname)) return 'Organization Procurement Activity';
  const active = getActiveNavItem(pathname);
  if (active) return active.label;
  if (pathname.startsWith('/organizations/')) return 'Organization Profiles';
  return 'Page not found';
}

export function Topbar({ onOpenMobile, onOpenSearch }: TopbarProps) {
  const { pathname } = useLocation();
  const pageTitle = getPageTitle(pathname);
  const shortcut = searchShortcutLabel();

  return (
    <header className="sticky top-0 z-30 flex h-16 shrink-0 items-center gap-2 border-b border-line bg-surface/85 px-4 backdrop-blur-md sm:gap-3 sm:px-6 lg:px-8">
      <button
        type="button"
        onClick={onOpenMobile}
        aria-label="Open navigation"
        className="flex h-10 w-10 shrink-0 items-center justify-center rounded-control border border-line bg-surface text-muted transition-colors hover:border-lavender hover:bg-brand-tint hover:text-brand focus-visible:outline-accent lg:hidden"
      >
        <Menu className="h-[18px] w-[18px]" strokeWidth={1.9} aria-hidden="true" />
      </button>

      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-semibold text-ink sm:hidden">{pageTitle}</p>
        <nav aria-label="Breadcrumb" className="hidden min-w-0 items-center gap-1.5 sm:flex">
          <span className="shrink-0 text-[12.5px] font-medium text-muted">Workspace</span>
          <ChevronRight className="h-3.5 w-3.5 shrink-0 text-muted/60" aria-hidden="true" />
          <span className="truncate text-[12.5px] font-semibold text-ink" aria-current="page">
            {pageTitle}
          </span>
        </nav>
      </div>

      <div className="flex shrink-0 items-center gap-1 sm:gap-1.5">
        <button
          type="button"
          onClick={onOpenSearch}
          aria-label={`Search organizations (${shortcut})`}
          className="hidden h-10 w-[236px] items-center gap-2.5 rounded-control border border-line bg-canvas/70 px-3 text-left text-[12.5px] text-muted transition-colors hover:border-lavender hover:bg-brand-tint focus-visible:outline-accent xl:w-[292px] md:flex"
        >
          <Search className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span className="min-w-0 flex-1 truncate">Search organizations…</span>
          <kbd className="shrink-0 rounded-md border border-line bg-surface px-1.5 py-0.5 font-sans text-[10px] font-semibold text-muted">
            {shortcut}
          </kbd>
        </button>

        <button
          type="button"
          onClick={onOpenSearch}
          aria-label="Search organizations"
          className="flex h-10 w-10 items-center justify-center rounded-control text-muted transition-colors hover:bg-brand-tint hover:text-brand focus-visible:outline-accent md:hidden"
        >
          <Search className="h-[18px] w-[18px]" strokeWidth={1.9} aria-hidden="true" />
        </button>

        <NotificationMenu />

        <span className="mx-0.5 hidden h-5 w-px bg-line sm:block" aria-hidden="true" />

        <ProfileMenu />
      </div>
    </header>
  );
}
