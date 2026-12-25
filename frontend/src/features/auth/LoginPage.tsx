import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';

import { useAuth } from '../../app/auth-context';
import { ApiError } from '../../features/organizations/api';
import { AuthLayout } from './AuthLayout';

export function LoginPage() {
  const { login, sessionExpired } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from ?? '/overview';

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login({ email, password });
      navigate(from, { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Sign in failed. Try again.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout title="Sign in" subtitle="Use your Verityra account to continue.">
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
        <label className="block">
          <span className="mb-1 block text-[12.5px] font-medium text-ink">Password</span>
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="h-9 w-full rounded-control border border-line bg-surface px-3 text-[13px] text-ink focus:border-brand focus:outline-none"
          />
        </label>
        {sessionExpired && !error ? (
          <p className="text-[12.5px] text-red-600">
            Your session expired. Sign in again.
          </p>
        ) : null}
        {error ? <p className="text-[12.5px] text-red-600">{error}</p> : null}
        <button
          type="submit"
          disabled={submitting}
          className="h-9 w-full rounded-control bg-brand text-[13px] font-semibold text-white hover:bg-brand-deep disabled:opacity-50"
        >
          {submitting ? 'Signing in…' : 'Sign in'}
        </button>
        <div className="flex items-center justify-between text-[12.5px]">
          <Link to="/forgot-password" className="text-brand hover:underline">
            Forgot password?
          </Link>
          <Link to="/register" className="text-brand hover:underline">
            Create account
          </Link>
        </div>
      </form>
    </AuthLayout>
  );
}
