import type { ReactNode } from 'react';

import { BrandMark } from '../../components/brand/BrandMark';

export function AuthLayout({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-canvas px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-6 flex items-center gap-2">
          <BrandMark className="h-8 w-8" />
          <span className="text-[15px] font-semibold text-ink">Verityra</span>
        </div>
        <div className="rounded-card border border-line bg-surface p-6 shadow-card">
          <h1 className="text-[20px] font-semibold tracking-[-0.01em] text-ink">{title}</h1>
          <p className="mt-1 text-[13px] text-muted">{subtitle}</p>
          <div className="mt-5">{children}</div>
        </div>
      </div>
    </div>
  );
}
