import * as Dialog from '@radix-ui/react-dialog';
import { CircleAlert, X } from 'lucide-react';
import { useEffect, useState } from 'react';

import { Button } from '../../components/ui/Button';
import { dialogContentClass, overlayClass } from '../../components/ui/overlays';
import { cn } from '../../lib/cn';
import { fieldClasses } from '../organizations/labels';
import { DECISION_LABELS } from './labels';
import type { CandidateDetail, ReviewDecision } from './types';

const DECISION_DESCRIPTIONS: Record<ReviewDecision, string> = {
  accept:
    'Record an accept decision for this candidate pair. Both organization records stay exactly as they are. Verityra does not merge or delete records.',
  reject:
    'Record a reject decision for this candidate pair. The candidate, its explanation and the review history stay available.',
  defer:
    'Keep this candidate open for later investigation. You can accept or reject it after more evidence arrives.',
};

const CONFIRM_LABELS: Record<ReviewDecision, string> = {
  accept: 'Confirm accept',
  reject: 'Confirm reject',
  defer: 'Confirm defer',
};

interface ConfirmDecisionDialogProps {
  open: boolean;
  candidate: CandidateDetail | null;
  decision: ReviewDecision | null;
  busy: boolean;
  error: string | null;
  onOpenChange: (open: boolean) => void;
  onConfirm: (notes: string) => void;
}

export function ConfirmDecisionDialog({
  open,
  candidate,
  decision,
  busy,
  error,
  onOpenChange,
  onConfirm,
}: ConfirmDecisionDialogProps) {
  const [notes, setNotes] = useState('');

  useEffect(() => {
    if (open) setNotes('');
  }, [open, decision]);

  if (!candidate || !decision) return null;

  const isAccept = decision === 'accept';
  const isReject = decision === 'reject';

  return (
    <Dialog.Root open={open} onOpenChange={(next) => (!busy ? onOpenChange(next) : undefined)}>
      <Dialog.Portal>
        <Dialog.Overlay className={overlayClass} />
        <Dialog.Content
          className={cn(
            dialogContentClass,
            'left-1/2 top-1/2 max-h-[calc(100vh-2rem)] w-[calc(100vw-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 overflow-y-auto p-5',
          )}
        >
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">
                Entity Match Review
              </p>
              <Dialog.Title className="mt-1 text-[17px] font-semibold leading-6 tracking-[-0.015em] text-ink">
                {DECISION_LABELS[decision]}?
              </Dialog.Title>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Close dialog"
                disabled={busy}
                className="-mr-1 -mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-control text-muted transition-colors hover:bg-brand-tint hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-50"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </Dialog.Close>
          </div>

          <Dialog.Description className="mt-2 text-[13px] leading-5 text-muted">
            {DECISION_DESCRIPTIONS[decision]}
          </Dialog.Description>

          <div className="mt-4 rounded-control border border-line bg-canvas px-3 py-2.5">
            <p className="break-words text-[12.5px] font-semibold leading-5 text-ink">
              {candidate.organization_a.canonical_name}
            </p>
            <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">and</p>
            <p className="break-words text-[12.5px] font-semibold leading-5 text-ink">
              {candidate.organization_b.canonical_name}
            </p>
          </div>

          <label className="mt-4 block">
            <span className="mb-1 block text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">
              Review notes (optional)
            </span>
            <textarea
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              rows={3}
              maxLength={2000}
              disabled={busy}
              placeholder="Record the reason for this decision and any evidence checked."
              className={cn(fieldClasses, 'h-auto resize-y py-2 leading-5')}
            />
            <span className="mt-1 block text-right text-[11px] text-muted">{notes.length} / 2000</span>
          </label>

          {error ? (
            <p
              role="alert"
              className="mt-3 flex items-start gap-2 rounded-control border border-line bg-discrepancy-soft px-3 py-2 text-[12.5px] leading-5 text-ink"
            >
              <CircleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-discrepancy" aria-hidden="true" />
              {error}
            </p>
          ) : null}

          <div className="mt-5 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Dialog.Close asChild>
              <Button variant="secondary" size="md" disabled={busy}>
                Cancel
              </Button>
            </Dialog.Close>
            <Button
              size="md"
              onClick={() => onConfirm(notes)}
              disabled={busy}
              className={cn(
                isReject && 'border border-discrepancy/50 bg-discrepancy-soft text-ink hover:bg-discrepancy-soft/80',
                !isAccept && !isReject && 'bg-brand',
              )}
            >
              {busy ? 'Saving…' : CONFIRM_LABELS[decision]}
            </Button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
