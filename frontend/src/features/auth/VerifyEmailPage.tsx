import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';

import { verifyEmail } from './api';
import { ApiError } from '../../features/organizations/api';
import { AuthLayout } from './AuthLayout';

export function VerifyEmailPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const token = params.get('token') ?? '';
  const [status, setStatus] = useState<'loading' | 'success' | 'error'>('loading');
  const [message, setMessage] = useState<string>('Verifying your email…');

  useEffect(() => {
    if (!token) {
      setStatus('error');
      setMessage('Missing verification token.');
      return;
    }
    let active = true;
    verifyEmail(token)
      .then((response) => {
        if (!active) return;
        setStatus('success');
        setMessage(response.message);
      })
      .catch((err) => {
        if (!active) return;
        setStatus('error');
        setMessage(err instanceof ApiError ? err.message : 'Verification failed.');
      });
    return () => {
      active = false;
    };
  }, [token]);

  return (
    <AuthLayout title="Email verification" subtitle="Confirm your email address.">
      <p className={`text-[13px] ${status === 'error' ? 'text-red-600' : 'text-muted'}`}>{message}</p>
      {status === 'success' ? (
        <button
          type="button"
          onClick={() => navigate('/login', { replace: true })}
          className="mt-4 h-9 w-full rounded-control bg-brand text-[13px] font-semibold text-white hover:bg-brand-deep"
        >
          Continue to sign in
        </button>
      ) : null}
    </AuthLayout>
  );
}
