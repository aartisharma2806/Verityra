import * as Dialog from '@radix-ui/react-dialog';

import { overlayClass } from '../ui/overlays';
import { SidebarContent } from './Sidebar';

interface MobileSidebarProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function MobileSidebar({ open, onOpenChange }: MobileSidebarProps) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className={overlayClass} />
        <Dialog.Content className="dialog-content fixed inset-y-0 left-0 z-50 w-[288px] max-w-[86vw] overflow-hidden rounded-r-panel bg-brand-deep shadow-popover focus:outline-none">
          <Dialog.Title className="sr-only">Navigation</Dialog.Title>
          <Dialog.Description className="sr-only">
            Main navigation for Verityra. The current demo workspace is shown at the top.
          </Dialog.Description>
          <SidebarContent
            collapsed={false}
            onNavigate={() => onOpenChange(false)}
            onCloseMobile={() => onOpenChange(false)}
          />
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
