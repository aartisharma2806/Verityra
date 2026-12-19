import * as DropdownMenu from '@radix-ui/react-dropdown-menu';
import { ChevronDown, LogOut, Settings } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

import { cn } from '../../lib/cn';
import { Avatar } from '../ui/Avatar';
import { menuContentClass, menuItemClass } from '../ui/overlays';

export function ProfileMenu() {
  const navigate = useNavigate();

  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild>
        <button
          type="button"
          aria-label="Open profile menu for Maya Chen, Research Analyst"
          className="flex h-10 shrink-0 items-center gap-2 rounded-control px-1.5 text-left transition-colors hover:bg-brand-tint focus-visible:outline-accent data-[state=open]:bg-brand-tint"
        >
          <Avatar name="Maya Chen" />
          <span className="hidden min-w-0 lg:block">
            <span className="block text-[12.5px] font-semibold leading-4 text-ink">Maya Chen</span>
            <span className="block text-[10.5px] leading-4 text-muted">Research Analyst</span>
          </span>
          <ChevronDown
            className="hidden h-3.5 w-3.5 shrink-0 text-muted sm:block"
            aria-hidden="true"
          />
        </button>
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="end"
          sideOffset={10}
          className={cn(menuContentClass, 'w-[264px]')}
        >
          <div className="flex items-center gap-3 px-2.5 pb-3 pt-2">
            <Avatar name="Maya Chen" className="h-9 w-9" />
            <div className="min-w-0">
              <p className="truncate text-[13px] font-semibold text-ink">Maya Chen</p>
              <p className="truncate text-[11.5px] text-muted">maya.chen@demo.verityra.invalid</p>
            </div>
          </div>
          <div className="mx-2.5 mb-2 flex items-center justify-between rounded-control bg-brand-tint px-2.5 py-1.5">
            <span className="text-[11px] font-medium text-brand-soft">Research Analyst</span>
            <span className="text-[10.5px] font-medium text-muted">Demo profile</span>
          </div>
          <DropdownMenu.Separator className="my-1 h-px bg-line" />
          <DropdownMenu.Item
            onSelect={() => navigate('/settings')}
            className={menuItemClass}
          >
            <Settings className="h-4 w-4 text-muted" aria-hidden="true" />
            Workspace settings
          </DropdownMenu.Item>
          <DropdownMenu.Item disabled className={menuItemClass}>
            <LogOut className="h-4 w-4 text-muted" aria-hidden="true" />
            <span className="flex-1">Sign out</span>
            <span className="text-[10px] font-semibold uppercase tracking-[0.08em] text-muted">
              In M2
            </span>
          </DropdownMenu.Item>
          <p className="px-2.5 pb-1 pt-2 text-[11px] leading-4 text-muted">
            Sign-in and roles arrive in Milestone 2. This menu is local demo state.
          </p>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
