import { ArrowLeft, Check, Construction } from 'lucide-react';
import { Link } from 'react-router-dom';

import { Badge } from '../components/ui/Badge';
import { Card, CardContent, CardHeader } from '../components/ui/Card';
import { MODULE_SPECS } from './navigation';

interface PendingModulePageProps {
  specKey: string;
}

export function PendingModulePage({ specKey }: PendingModulePageProps) {
  const spec = MODULE_SPECS[specKey];

  if (!spec) {
    return (
      <Card>
        <CardContent>
          <p className="text-sm text-muted">This module is not defined.</p>
          <Link to="/overview" className="mt-3 inline-flex text-sm font-semibold text-accent-strong">
            Back to Overview
          </Link>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="animate-fade-up space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">
            Verityra · Module preview
          </p>
          <h1 className="mt-1.5 text-[26px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[28px]">
            {spec.title}
          </h1>
          <p className="mt-1.5 max-w-2xl text-[13.5px] leading-6 text-muted">{spec.summary}</p>
        </div>
        <Badge tone="lavender" className="self-start">
          Planned · {spec.milestone}
        </Badge>
      </div>

      <Card>
        <CardHeader
          title="This module is not available yet"
          description={`Verityra is being built in phases. This page is planned for ${spec.milestone}.`}
          action={
            <span className="flex h-9 w-9 items-center justify-center rounded-control bg-accent-tint text-accent-strong">
              <Construction className="h-[18px] w-[18px]" aria-hidden="true" />
            </span>
          }
        />
        <CardContent>
          <p className="text-[11.5px] font-semibold uppercase tracking-[0.08em] text-muted">
            What this module will do
          </p>
          <ul className="mt-2.5 grid grid-cols-1 gap-x-6 gap-y-2.5 md:grid-cols-2">
            {spec.capabilities.map((capability) => (
              <li key={capability} className="flex items-start gap-2.5 text-[13px] leading-5 text-ink">
                <span
                  aria-hidden="true"
                  className="mt-0.5 flex h-4.5 w-4.5 shrink-0 items-center justify-center rounded-full bg-verified-soft text-ink"
                >
                  <Check className="h-3 w-3" strokeWidth={2.5} />
                </span>
                {capability}
              </li>
            ))}
          </ul>
          <div className="mt-5 border-t border-line pt-4">
            <Link
              to="/overview"
              className="inline-flex h-9 items-center justify-center gap-2 rounded-control bg-brand px-3.5 text-[13px] font-semibold text-white transition-colors hover:bg-brand-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Overview
            </Link>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
