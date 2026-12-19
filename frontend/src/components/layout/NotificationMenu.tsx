import * as DropdownMenu from '@radix-ui/react-dropdown-menu';
import { Bell } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { cn } from '../../lib/cn';
import { Badge } from '../ui/Badge';
import { menuContentClass } from '../ui/overlays';

interface DemoNotification {
  id: string;
  title: string;
  detail: string;
  time: string;
  to: string;
  tone: 'accent' | 'pending' | 'discrepancy';
}

const DEMO_NOTIFICATIONS: DemoNotification[] = [
  {
    id: 'note-1',
    title: '3 entity candidates are ready for review',
    detail: 'High confidence band',
    time: '10 min ago',
    to: '/entity-review',
    tone: 'pending',
  },
  {
    id: 'note-2',
    title: 'Discrepancy opened on Aurelia Civic Systems',
    detail: 'Registration identifier differs between two sources',
    time: '2 hr ago',
    to: '/discrepancies',
    tone: 'discrepancy',
  },
  {
    id: 'note-3',
    title: 'Procurement notice deadline in 5 days',
    detail: 'Tender 2026-114 · Dunmore Transit Engineering',
    time: '5 hr ago',
    to: '/procurement/notices',
    tone: 'accent',
  },
];

const dotTone: Record<DemoNotification['tone'], string> = {
  accent: 'bg-accent',
  pending: 'bg-pending',
  discrepancy: 'bg-discrepancy',
};

export function NotificationMenu() {
  const navigate = useNavigate();
  const [unreadCount, setUnreadCount] = useState(DEMO_NOTIFICATIONS.length);

  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild>
        <button
          type="button"
          aria-label={`Notifications. ${unreadCount} unread.`}
          className="relative flex h-10 w-10 shrink-0 items-center justify-center rounded-control text-muted transition-colors hover:bg-brand-tint hover:text-brand focus-visible:outline-accent data-[state=open]:bg-brand-tint data-[state=open]:text-brand"
        >
          <Bell className="h-[18px] w-[18px]" strokeWidth={1.9} aria-hidden="true" />
          {unreadCount > 0 ? (
            <span
              aria-hidden="true"
              className="absolute right-2.5 top-2.5 h-2 w-2 rounded-full bg-discrepancy ring-2 ring-surface"
            />
          ) : null}
        </button>
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="end"
          sideOffset={10}
          className={cn(menuContentClass, 'w-[min(360px,calc(100vw-24px))] overflow-hidden p-0')}
        >
          <div className="flex items-center justify-between gap-3 border-b border-line px-4 pb-3 pt-4">
            <div className="flex items-center gap-2">
              <p className="text-[13.5px] font-semibold text-ink">Notifications</p>
              <Badge tone="neutral">Demo</Badge>
            </div>
            <button
              type="button"
              onClick={() => setUnreadCount(0)}
              disabled={unreadCount === 0}
              className="rounded-md px-1.5 py-0.5 text-[11.5px] font-semibold text-accent-strong transition-colors hover:bg-brand-tint hover:text-brand focus-visible:outline-accent disabled:cursor-default disabled:text-muted disabled:hover:bg-transparent"
            >
              {unreadCount === 0 ? 'All read' : 'Mark all read'}
            </button>
          </div>

          <div className="max-h-[340px] overflow-y-auto">
            {DEMO_NOTIFICATIONS.map((item, index) => {
              const unread = index < unreadCount;
              return (
                <DropdownMenu.Item
                  key={item.id}
                  onSelect={() => navigate(item.to)}
                  className="flex cursor-pointer select-none items-start gap-3 border-b border-line px-4 py-3 outline-none transition-colors last:border-b-0 data-[highlighted]:bg-brand-tint"
                >
                  <span
                    aria-hidden="true"
                    className={cn(
                      'mt-1.5 h-2 w-2 shrink-0 rounded-full',
                      unread ? dotTone[item.tone] : 'bg-line',
                    )}
                  />
                  <span className="min-w-0 flex-1">
                    <span
                      className={cn(
                        'block text-[12.5px] leading-[1.4]',
                        unread ? 'font-semibold text-ink' : 'font-medium text-muted',
                      )}
                    >
                      {item.title}
                    </span>
                    <span className="mt-0.5 block truncate text-[11.5px] leading-4 text-muted">
                      {item.detail}
                    </span>
                    <span className="mt-1 block text-[10.5px] font-medium text-muted">
                      {item.time} · sample notification
                    </span>
                  </span>
                  {unread ? <span className="sr-only">Unread</span> : null}
                </DropdownMenu.Item>
              );
            })}
          </div>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
