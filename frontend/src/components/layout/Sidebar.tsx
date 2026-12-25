import * as DropdownMenu from '@radix-ui/react-dropdown-menu';
import {
  Check,
  ChevronsUpDown,
  FlaskConical,
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';

import { isNavItemActive, NAV_SECTIONS, type NavItem } from '../../app/navigation';
import { useWorkspace, workspaceRoleLabel } from '../../app/workspace';
import { cn } from '../../lib/cn';
import { BrandMark } from '../brand/BrandMark';
import { menuContentClass, menuItemClass } from '../ui/overlays';
import { AppTooltip } from '../ui/Tooltip';

interface SidebarContentProps {
  collapsed: boolean;
  showCollapseControl?: boolean;
  onCollapseToggle?: () => void;
  onNavigate?: () => void;
  onCloseMobile?: () => void;
}

function WorkspaceSwitcher({ collapsed }: { collapsed: boolean }) {
  const { workspace, workspaces, setWorkspaceId } = useWorkspace();
  if (!workspace) return null;
  const workspaceInitial = workspace.name.trim().charAt(0).toUpperCase() || 'W';

  const trigger = (
    <button
      type="button"
      aria-label={`Switch workspace. Current workspace: ${workspace.name}`}
      className={cn(
        'flex w-full items-center gap-2.5 rounded-control border border-white/10 bg-white/[0.05] text-left transition-colors hover:bg-white/[0.09] focus-visible:outline-violet-soft data-[state=open]:bg-white/[0.09]',
        collapsed ? 'justify-center px-0 py-2' : 'px-2.5 py-2',
      )}
    >
      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-[8px] bg-accent text-[12px] font-bold text-white">
        {workspaceInitial}
      </span>
      {!collapsed ? (
        <>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-[12.5px] font-semibold leading-4 text-white">
              {workspace.name}
            </span>
            <span className="block truncate text-[10.5px] leading-4 text-lavender/60">
              {workspaceRoleLabel(workspace.role)}
            </span>
          </span>
          <ChevronsUpDown className="h-3.5 w-3.5 shrink-0 text-lavender/55" aria-hidden="true" />
        </>
      ) : null}
    </button>
  );

  return (
    <DropdownMenu.Root>
      {collapsed ? (
        <AppTooltip label={`Workspace: ${workspace.name}`}>
          <span className="block">
            <DropdownMenu.Trigger asChild>{trigger}</DropdownMenu.Trigger>
          </span>
        </AppTooltip>
      ) : (
        <DropdownMenu.Trigger asChild>{trigger}</DropdownMenu.Trigger>
      )}
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          side="right"
          align="start"
          sideOffset={10}
          className={cn(menuContentClass, 'w-[252px]')}
        >
          <DropdownMenu.Label className="px-2.5 pb-1.5 pt-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
            Your workspaces
          </DropdownMenu.Label>
          {workspaces.map((item) => {
            const selected = item.id === workspace.id;
            return (
              <DropdownMenu.Item
                key={item.id}
                onSelect={() => setWorkspaceId(item.id)}
                className={cn(menuItemClass, 'items-start')}
              >
                <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-[8px] bg-brand-tint text-[11px] font-bold text-brand">
                  {item.name.trim().charAt(0).toUpperCase() || 'W'}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[13px] font-semibold leading-5 text-ink">
                    {item.name}
                  </span>
                  <span className="block text-[11px] leading-4 text-muted">
                    {workspaceRoleLabel(item.role)}
                  </span>
                </span>
                {selected ? (
                  <Check className="mt-1 h-4 w-4 shrink-0 text-accent-strong" aria-hidden="true" />
                ) : null}
              </DropdownMenu.Item>
            );
          })}
          <DropdownMenu.Separator className="my-1 h-px bg-line" />
          <p className="px-2.5 pb-1 pt-1 text-[11px] leading-4 text-muted">
            Data reloads for the selected workspace. Access follows your membership and role.
          </p>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}

function SidebarNavItem({
  item,
  collapsed,
  onNavigate,
}: {
  item: NavItem;
  collapsed: boolean;
  onNavigate?: () => void;
}) {
  const { pathname } = useLocation();
  const active = isNavItemActive(pathname, item.href);
  const Icon = item.icon;

  const link = (
    <Link
      to={item.href}
      onClick={onNavigate}
      aria-current={active ? 'page' : undefined}
      className={cn(
        'group relative flex h-10 items-center gap-3 rounded-control text-[13px] font-medium outline-none transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet-soft',
        collapsed ? 'justify-center px-0' : 'px-3',
        active
          ? 'bg-white/[0.11] text-white'
          : 'text-lavender/75 hover:bg-white/[0.06] hover:text-white',
      )}
    >
      {active ? (
        <span
          aria-hidden="true"
          className="absolute left-0 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-r-full bg-violet-soft"
        />
      ) : null}
      <Icon
        className={cn(
          'h-[18px] w-[18px] shrink-0 transition-colors',
          active ? 'text-violet-soft' : 'text-lavender/65 group-hover:text-lavender',
        )}
        strokeWidth={1.9}
        aria-hidden="true"
      />
      {collapsed ? (
        <span className="sr-only">{item.label}</span>
      ) : (
        <span className="truncate">{item.label}</span>
      )}
    </Link>
  );

  if (collapsed) {
    return <AppTooltip label={item.label}>{link}</AppTooltip>;
  }
  return link;
}

export function SidebarContent({
  collapsed,
  showCollapseControl = false,
  onCollapseToggle,
  onNavigate,
  onCloseMobile,
}: SidebarContentProps) {
  return (
    <div className="flex h-full min-h-0 flex-col bg-brand-deep text-white">
      <div
        className={cn(
          'flex items-center gap-3 pb-4 pt-5',
          collapsed ? 'justify-center px-0' : 'px-5',
        )}
      >
        <BrandMark />
        {!collapsed ? (
          <div className="min-w-0 flex-1">
            <p className="text-[19px] font-semibold leading-6 tracking-[-0.02em] text-white">
              Verityra
            </p>
            <p className="text-[10px] font-semibold uppercase tracking-[0.13em] text-lavender/60">
              Organization Intelligence
            </p>
          </div>
        ) : null}
        {onCloseMobile ? (
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-control text-lavender/75 transition-colors hover:bg-white/[0.08] hover:text-white focus-visible:outline-violet-soft"
          >
            <X className="h-[18px] w-[18px]" aria-hidden="true" />
          </button>
        ) : null}
      </div>

      <div className={cn('pb-3', collapsed ? 'px-2.5' : 'px-3')}>
        <WorkspaceSwitcher collapsed={collapsed} />
      </div>

      <nav
        aria-label="Main navigation"
        className={cn(
          'scrollbar-sidebar min-h-0 flex-1 overflow-y-auto pb-3',
          collapsed ? 'px-2.5' : 'px-3',
        )}
      >
        {NAV_SECTIONS.map((section, sectionIndex) => (
          <div
            key={section.label}
            className={cn(
              sectionIndex > 0 &&
                (collapsed
                  ? 'mt-3 border-t border-white/10 pt-3'
                  : 'mt-5'),
            )}
          >
            {!collapsed ? (
              <p className="mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-[0.13em] text-lavender/50">
                {section.label}
              </p>
            ) : null}
            <ul className="space-y-1">
              {section.items.map((item) => (
                <li key={item.href}>
                  <SidebarNavItem item={item} collapsed={collapsed} onNavigate={onNavigate} />
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>

      <div
        className={cn(
          'mt-auto border-t border-white/10 pb-4 pt-3',
          collapsed ? 'px-2.5' : 'px-3',
        )}
      >
        {collapsed ? (
          <AppTooltip label="Demo environment. Seeded sample records, not live intelligence.">
            <div className="flex h-9 items-center justify-center rounded-control bg-white/[0.05] text-violet-soft">
              <FlaskConical className="h-4 w-4" aria-hidden="true" />
              <span className="sr-only">Demo environment</span>
            </div>
          </AppTooltip>
        ) : (
          <div className="flex items-start gap-2.5 rounded-control bg-white/[0.05] px-3 py-2.5">
            <FlaskConical className="mt-0.5 h-3.5 w-3.5 shrink-0 text-violet-soft" aria-hidden="true" />
            <div className="min-w-0">
              <p className="text-[11.5px] font-semibold leading-4 text-white/90">Demo environment</p>
              <p className="mt-0.5 text-[10.5px] leading-4 text-lavender/60">
                Seeded sample records, not live intelligence
              </p>
            </div>
          </div>
        )}

        {showCollapseControl && onCollapseToggle ? (
          collapsed ? (
            <AppTooltip label="Expand sidebar">
              <button
                type="button"
                onClick={onCollapseToggle}
                aria-label="Expand sidebar"
                className="mt-2 flex h-9 w-full items-center justify-center rounded-control text-lavender/70 transition-colors hover:bg-white/[0.06] hover:text-white focus-visible:outline-violet-soft"
              >
                <PanelLeftOpen className="h-[18px] w-[18px]" aria-hidden="true" />
              </button>
            </AppTooltip>
          ) : (
            <button
              type="button"
              onClick={onCollapseToggle}
              aria-label="Collapse sidebar"
              className="mt-2 flex h-9 w-full items-center justify-center gap-2 rounded-control text-[12px] font-medium text-lavender/70 transition-colors hover:bg-white/[0.06] hover:text-white focus-visible:outline-violet-soft"
            >
              <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
              Collapse sidebar
            </button>
          )
        ) : null}
      </div>
    </div>
  );
}
