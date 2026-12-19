/**
 * Shared class recipes for Radix overlays. Keeping them in one place makes
 * dialogs, drawers and menus look the same across every module.
 */
export const overlayClass =
  'dialog-overlay fixed inset-0 z-50 bg-brand-deep/45 backdrop-blur-[2px]';

export const dialogContentClass =
  'dialog-content fixed z-50 rounded-panel border border-line bg-surface shadow-popover focus:outline-none';

export const menuContentClass =
  'menu-content z-50 rounded-card border border-line bg-surface p-1.5 shadow-popover';

export const menuItemClass =
  'flex cursor-pointer select-none items-center gap-2.5 rounded-control px-2.5 py-2 text-[13px] leading-5 text-ink outline-none transition-colors data-[highlighted]:bg-brand-tint data-[disabled]:pointer-events-none data-[disabled]:opacity-60';
