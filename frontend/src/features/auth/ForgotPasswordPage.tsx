import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link } from 'react-router-dom';

import { requestPasswordReset } from './api';
import { ApiError } from '../../features/organizations/api';
import { AuthLayout } from './AuthLayout';

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const response = await requestPasswordReset(email);
      setMessage(response.message);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Request failed. Try again.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout title="Reset password" subtitle="We will send a reset link if the account exists.">
      <form onSubmit={handleSubmit} className="space-y-4">
        <label className="block">
          <span className="mb-1 block text-[12.5px] font-medium text-ink">Email</span>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="h-9 w-full rounded-control border border-line bg-surface px-3 text-[13px] text-ink focus:border-brand focus:outline-none"
          />
        </label>
        {message ? <p className="text-[12.5px] text-muted">{message}</p> : null}
        {error ? <p className="text-[12.5px] text-red-600">{error}</p> : null}
        <button
          type="submit"
          disabled={submitting}
          className="h-9 w-full rounded-control bg-brand text-[13px] font-semibold text-white hover:bg-brand-deep disabled:opacity-50"
        >
          {submitting ? 'Sending…' : 'Send reset link'}
        </button>
        <p className="text-center text-[12.5px]">
          <Link to="/login" className="text-brand hover:underline">
            Back to sign in
          </Link>
        </p>
      </form>
    </AuthLayout>
  );
}
