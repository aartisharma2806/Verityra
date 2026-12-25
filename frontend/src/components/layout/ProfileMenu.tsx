import * as DropdownMenu from '@radix-ui/react-dropdown-menu';
import { ChevronDown, LogOut, Settings } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

import { useAuth } from '../../app/auth-context';
import { cn } from '../../lib/cn';
import { Avatar } from '../ui/Avatar';
import { menuContentClass, menuItemClass } from '../ui/overlays';

export function ProfileMenu() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const displayName = user?.full_name ?? 'Account';
  const email = user?.email ?? '';
  const role = user?.memberships[0]?.role ?? 'Analyst';

  async function handleSignOut() {
    await logout();
    navigate('/login', { replace: true });
  }

  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild>
        <button
          type="button"
          aria-label={`Open profile menu for ${displayName}`}
          className="flex h-10 shrink-0 items-center gap-2 rounded-control px-1.5 text-left transition-colors hover:bg-brand-tint focus-visible:outline-accent data-[state=open]:bg-brand-tint"
        >
          <Avatar name={displayName} />
          <span className="hidden min-w-0 lg:block">
            <span className="block text-[12.5px] font-semibold leading-4 text-ink">{displayName}</span>
            <span className="block text-[10.5px] leading-4 text-muted">{role}</span>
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
            <Avatar name={displayName} className="h-9 w-9" />
            <div className="min-w-0">
              <p className="truncate text-[13px] font-semibold text-ink">{displayName}</p>
              <p className="truncate text-[11.5px] text-muted">{email}</p>
            </div>
          </div>
          <DropdownMenu.Separator className="my-1 h-px bg-line" />
          <DropdownMenu.Item
            onSelect={() => navigate('/settings')}
            className={menuItemClass}
          >
            <Settings className="h-4 w-4 text-muted" aria-hidden="true" />
            Workspace settings
          </DropdownMenu.Item>
          <DropdownMenu.Item onSelect={handleSignOut} className={menuItemClass}>
            <LogOut className="h-4 w-4 text-muted" aria-hidden="true" />
            <span className="flex-1">Sign out</span>
          </DropdownMenu.Item>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
