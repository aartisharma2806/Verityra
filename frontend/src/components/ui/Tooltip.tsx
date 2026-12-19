import * as Tooltip from '@radix-ui/react-tooltip';
import type { ReactElement } from 'react';

interface AppTooltipProps {
  label: string;
  children: ReactElement;
  side?: 'top' | 'right' | 'bottom' | 'left';
}

export function AppTooltip({ label, children, side = 'right' }: AppTooltipProps) {
  return (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>{children}</Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content
          side={side}
          sideOffset={10}
          className="animate-fade-in z-[70] rounded-control bg-brand-deep px-2.5 py-1.5 text-xs font-medium text-white shadow-popover"
        >
          {label}
          <Tooltip.Arrow className="fill-brand-deep" />
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}
