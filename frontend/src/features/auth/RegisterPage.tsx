import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { useAuth } from '../../app/auth-context';
import { ApiError } from '../../features/organizations/api';
import { AuthLayout } from './AuthLayout';

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await register({ email, full_name: fullName, password });
      navigate('/overview', { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Registration failed. Try again.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout title="Create account" subtitle="Register to access Verityra.">
      <form onSubmit={handleSubmit} className="space-y-4">
        <label className="block">
          <span className="mb-1 block text-[12.5px] font-medium text-ink">Full name</span>
          <input
            type="text"
            required
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="h-9 w-full rounded-control border border-line bg-surface px-3 text-[13px] text-ink focus:border-brand focus:outline-none"
          />
        </label>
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
            minLength={12}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="h-9 w-full rounded-control border border-line bg-surface px-3 text-[13px] text-ink focus:border-brand focus:outline-none"
          />
          <span className="mt-1 block text-[11.5px] text-muted">
            At least 12 characters, with a letter and a number.
          </span>
        </label>
        {error ? <p className="text-[12.5px] text-red-600">{error}</p> : null}
        <button
          type="submit"
          disabled={submitting}
          className="h-9 w-full rounded-control bg-brand text-[13px] font-semibold text-white hover:bg-brand-deep disabled:opacity-50"
        >
          {submitting ? 'Creating account…' : 'Create account'}
        </button>
        <p className="text-center text-[12.5px]">
          <Link to="/login" className="text-brand hover:underline">
            Already have an account? Sign in
          </Link>
        </p>
      </form>
    </AuthLayout>
  );
}
