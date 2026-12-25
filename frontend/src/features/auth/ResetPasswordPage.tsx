import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';

import { confirmPasswordReset } from './api';
import { ApiError } from '../../features/organizations/api';
import { AuthLayout } from './AuthLayout';

export function ResetPasswordPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const token = params.get('token') ?? '';
  const [password, setPassword] = useState('');
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!token) setError('Missing reset token.');
  }, [token]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const response = await confirmPasswordReset(token, password);
      setMessage(response.message);
      setTimeout(() => navigate('/login', { replace: true }), 1200);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Reset failed. Try again.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout title="Choose a new password" subtitle="Enter your new password below.">
      <form onSubmit={handleSubmit} className="space-y-4">
        <label className="block">
          <span className="mb-1 block text-[12.5px] font-medium text-ink">New password</span>
          <input
            type="password"
            required
            minLength={12}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="h-9 w-full rounded-control border border-line bg-surface px-3 text-[13px] text-ink focus:border-brand focus:outline-none"
          />
        </label>
        {message ? <p className="text-[12.5px] text-muted">{message}</p> : null}
        {error ? <p className="text-[12.5px] text-red-600">{error}</p> : null}
        <button
          type="submit"
          disabled={submitting || !token}
          className="h-9 w-full rounded-control bg-brand text-[13px] font-semibold text-white hover:bg-brand-deep disabled:opacity-50"
        >
          {submitting ? 'Updating…' : 'Update password'}
        </button>
      </form>
    </AuthLayout>
  );
}
