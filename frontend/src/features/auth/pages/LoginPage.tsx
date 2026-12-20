import { useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ArrowRight, Eye, KeyRound, ShieldCheck } from 'lucide-react';
import { Button, Field, Select, Textarea } from '@/shared/components';
import { PortalMode } from '@/shared/constants/enums';
import { useAuth } from '@/features/auth/hooks/useAuth';

export function LoginPage() {
  const [searchParams] = useSearchParams();
  const { signInWithCognito, signInWithToken, enterPreview, cognitoConfigured } = useAuth();

  const [tokenInput, setTokenInput] = useState('');
  const [portalChoice, setPortalChoice] = useState<PortalMode>(PortalMode.OPERATIONS);
  const [error, setError] = useState<string | null>(searchParams.get('error'));
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleCognitoLogin = async () => {
    setError(null);
    try {
      await signInWithCognito();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to start Cognito login.');
    }
  };

  const handleTokenSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      await signInWithToken(tokenInput);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Token validation failed.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-canvas flex flex-col lg:flex-row">
      {/* Left enterprise context panel */}
      <div className="hidden lg:flex lg:w-[440px] lg:shrink-0 lg:flex-col lg:justify-between bg-navy-900 text-white p-10">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary-600 text-white">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <span className="block text-base font-semibold tracking-tight">Blanket Run</span>
            <span className="block text-xs text-slate-400">Humanitarian Logistics Platform</span>
          </div>
        </div>

        <div className="space-y-6">
          <h2 className="text-2xl font-semibold tracking-tight leading-snug text-white">
            Coordinated relief inventory, optimization, and last-mile delivery.
          </h2>
          <dl className="space-y-4 border-t border-navy-800 pt-6 text-xs text-slate-300">
            <div>
              <dt className="font-semibold text-white">Intake & Verification</dt>
              <dd className="mt-0.5 text-slate-400">
                Track pledged donations into verified, batch-controlled warehouse inventory.
              </dd>
            </div>
            <div>
              <dt className="font-semibold text-white">OR-Tools CP-SAT Matching</dt>
              <dd className="mt-0.5 text-slate-400">
                Generate priority-weighted allocation proposals with explicit approval & reservation.
              </dd>
            </div>
            <div>
              <dt className="font-semibold text-white">Custody & Field Delivery</dt>
              <dd className="mt-0.5 text-slate-400">
                Assign eligible volunteers and audit every pickup, delivery, discrepancy, or return.
              </dd>
            </div>
          </dl>
        </div>

        <p className="text-[11px] text-slate-400">
          Multi-tenant isolation enforced via Cognito JWT and X-Organization-ID.
        </p>
      </div>

      {/* Right auth surface */}
      <div className="flex flex-1 flex-col justify-center px-4 py-12 sm:px-8">
        <div className="mx-auto w-full max-w-md space-y-6">
          <div className="flex items-center gap-3 lg:hidden">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-navy-900 text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <span className="block text-lg font-semibold text-ink">Blanket Run</span>
              <p className="text-xs text-ink-muted">Humanitarian Operations Console</p>
            </div>
          </div>

          <div className="rounded-xl border border-border bg-surface p-6 shadow-sm space-y-6">
            <div>
              <h1 className="text-lg font-semibold text-ink">Sign in to Operations</h1>
              <p className="mt-1 text-xs text-ink-muted">
                Authenticate via AWS Cognito PKCE or supply a Cognito Bearer JWT for the FastAPI backend.
              </p>
            </div>

            {error && (
              <div
                role="alert"
                className="rounded-lg border border-danger-600/25 bg-danger-50 px-3.5 py-2.5 text-xs text-danger-800"
              >
                {error}
              </div>
            )}

            <div className="space-y-2">
              <Button
                variant="primary"
                size="lg"
                className="w-full"
                disabled={!cognitoConfigured}
                onClick={handleCognitoLogin}
                icon={<KeyRound className="h-4 w-4" />}
              >
                Continue with AWS Cognito (PKCE)
              </Button>
              {!cognitoConfigured && (
                <p className="text-[11px] text-ink-muted">
                  Cognito Hosted UI variables are not configured in{' '}
                  <code className="font-mono">frontend/.env.local</code>.
                </p>
              )}
            </div>

            <div className="relative flex items-center">
              <div className="grow border-t border-border" />
              <span className="mx-3 text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                or Bearer JWT
              </span>
              <div className="grow border-t border-border" />
            </div>

            <form onSubmit={handleTokenSubmit} className="space-y-3">
              <Field
                label="Cognito Access / ID JWT"
                htmlFor="bearer-jwt-input"
                hint="Validated against GET /api/v1/auth/me and /auth/organizations."
              >
                <Textarea
                  id="bearer-jwt-input"
                  rows={3}
                  value={tokenInput}
                  onChange={(e) => setTokenInput(e.target.value)}
                  placeholder="eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9..."
                  className="font-mono text-xs"
                />
              </Field>
              <Button
                type="submit"
                variant="secondary"
                className="w-full"
                isLoading={isSubmitting}
                disabled={!tokenInput.trim()}
                icon={<ArrowRight className="h-4 w-4" />}
              >
                Sign in with Token
              </Button>
            </form>

            <div className="border-t border-border pt-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-ink">Local UI Preview (Offline Shell)</span>
                <span className="rounded bg-surface-muted px-1.5 py-0.5 text-[11px] text-ink-muted">
                  No backend auth
                </span>
              </div>
              <div className="flex gap-2">
                <Select
                  aria-label="Choose starting portal"
                  value={portalChoice}
                  onChange={(e) => setPortalChoice(e.target.value as PortalMode)}
                  className="flex-1 text-xs"
                >
                  <option value={PortalMode.OPERATIONS}>Command Centre</option>
                  <option value={PortalMode.DONATIONS}>Donations & Intake</option>
                  <option value={PortalMode.WAREHOUSE}>Warehouse Inventory</option>
                  <option value={PortalMode.SHELTER}>Shelter Requests</option>
                  <option value={PortalMode.COORDINATOR}>Optimizer & Allocations</option>
                  <option value={PortalMode.VOLUNTEER}>Deliveries & Volunteers</option>
                  <option value={PortalMode.STORAGE}>Document Storage</option>
                  <option value={PortalMode.ANALYTICS}>Analytics & Audit</option>
                </Select>
                <Button
                  variant="outline"
                  onClick={() => enterPreview(portalChoice)}
                  icon={<Eye className="h-4 w-4" />}
                >
                  Preview
                </Button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
