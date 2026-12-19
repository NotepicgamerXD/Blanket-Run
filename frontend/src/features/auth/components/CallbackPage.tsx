// Auth callback page - handles OAuth redirect

import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Spinner } from '@/shared/components';
import { Shield } from 'lucide-react';

export function CallbackPage() {
  const navigate = useNavigate();

  useEffect(() => {
    // The actual callback handling is done in useAuth hook
    // This page just shows a loading state while the hook processes the callback
  }, [navigate]);

  return (
    <div className="min-h-screen bg-gradient-to-br from-primary-50 via-white to-success-50 flex items-center justify-center p-4">
      <div className="text-center">
        <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-primary-600 text-white mb-4">
          <Shield className="h-8 w-8" />
        </div>
        <h1 className="text-2xl font-bold text-neutral-900 mb-2">Completing sign in...</h1>
        <p className="text-neutral-500 mb-6">Please wait while we authenticate you.</p>
        <Spinner size="lg" />
      </div>
    </div>
  );
}
