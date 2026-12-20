import { useEffect, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ArrowRight, Eye, KeyRound, UserCheck, UserPlus } from 'lucide-react';
import { Button, Field, Input, Select, Textarea } from '@/shared/components';
import { MembershipRole, PortalMode } from '@/shared/constants/enums';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { cn } from '@/shared/utils/cn';
import { setDocumentMetadata } from '@/shared/utils/documentMetadata';

type AuthTab = 'signin' | 'register';

export function LoginPage() {
  const [searchParams] = useSearchParams();
  const {
    signInWithDev,
    signInWithPassword,
    registerAccount,
    signInWithCognito,
    signUpWithCognito,
    signInWithToken,
    enterPreview,
    cognitoConfigured,
  } = useAuth();

  const [tab, setTab] = useState<AuthTab>('signin');

  useEffect(() => {
    setDocumentMetadata({
      title: tab === 'signin' ? 'Sign In' : 'Create Account',
      description:
        tab === 'signin'
          ? 'Sign in to Blanket Run humanitarian operations with email and password, quick dev access, or AWS Cognito.'
          : 'Create a Blanket Run operator account and attach an organization workspace.',
    });
  }, [tab]);

  // Sign-in state
  const [loginEmail, setLoginEmail] = useState('');
  const [loginPassword, setLoginPassword] = useState('');

  // Registration state
  const [regName, setRegName] = useState('');
  const [regEmail, setRegEmail] = useState('');
  const [regPassword, setRegPassword] = useState('');
  const [regConfirmPassword, setRegConfirmPassword] = useState('');
  const [regOrgName, setRegOrgName] = useState('');
  const [regRole, setRegRole] = useState<MembershipRole>(MembershipRole.MANAGER);

  // Advanced & preview
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [tokenInput, setTokenInput] = useState('');
  const [portalChoice, setPortalChoice] = useState<PortalMode>(PortalMode.OPERATIONS);
  const [error, setError] = useState<string | null>(searchParams.get('error'));
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handlePasswordLogin = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      await signInWithPassword(loginEmail.trim(), loginPassword);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign-in failed.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleQuickDevLogin = async () => {
    setError(null);
    setIsSubmitting(true);
    try {
      await signInWithDev({
        email: 'coordinator@blanketrun.local',
        full_name: 'Field Coordinator',
        role: MembershipRole.OWNER,
      });
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Quick dev sign-in failed. Ensure the FastAPI backend is running on port 8000.',
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleRegister = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    if (regPassword.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }
    if (regPassword !== regConfirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setIsSubmitting(true);
    try {
      await registerAccount({
        email: regEmail.trim(),
        full_name: regName.trim(),
        password: regPassword,
        organization_name: regOrgName.trim() || undefined,
        role: regRole,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Account creation failed.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCognitoAction = async () => {
    setError(null);
    try {
      if (tab === 'register') {
        await signUpWithCognito();
      } else {
        await signInWithCognito();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to start Cognito authentication.');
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
        <div>
          <div className="inline-flex rounded-2xl bg-white px-4 py-3 shadow-md ring-1 ring-white/10">
            <img
              src="/brand/blanket-run-logo.png"
              alt="Blanket Run — Donate, Manage, Make an Impact"
              width={260}
              height={103}
              fetchPriority="high"
              className="h-auto w-[250px] object-contain"
            />
          </div>
          <p className="mt-3 text-xs text-slate-400">
            Humanitarian Resource Coordination &amp; NGO Operations
          </p>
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
          Multi-tenant isolation enforced via JWT and X-Organization-ID.
        </p>
      </div>

      {/* Right auth surface */}
      <div className="flex flex-1 flex-col justify-center px-4 py-10 sm:px-8">
        <div className="mx-auto w-full max-w-md space-y-5">
          <div className="flex items-center gap-3 lg:hidden">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-border bg-white p-1 shadow-xs">
              <img
                src="/brand/blanket-run-mark-192.png"
                alt=""
                width={36}
                height={36}
                className="h-9 w-9 object-contain"
              />
            </div>
            <div>
              <span translate="no" className="block text-lg font-semibold text-ink">Blanket Run</span>
              <p className="text-xs text-ink-muted">Donate • Manage • Make an Impact</p>
            </div>
          </div>

          <div className="rounded-xl border border-border bg-surface p-6 shadow-sm space-y-5">
            {/* Sign In / Create Account tabs */}
            <div role="tablist" aria-label="Authentication mode" className="grid grid-cols-2 rounded-lg border border-border bg-surface-subtle p-1">
              <button
                type="button"
                role="tab"
                aria-selected={tab === 'signin'}
                onClick={() => {
                  setTab('signin');
                  setError(null);
                }}
                className={cn(
                  'rounded-md py-1.5 text-xs font-semibold transition-colors cursor-pointer',
                  tab === 'signin'
                    ? 'bg-surface text-ink shadow-xs'
                    : 'text-ink-muted hover:text-ink',
                )}
              >
                Sign In
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={tab === 'register'}
                onClick={() => {
                  setTab('register');
                  setError(null);
                }}
                className={cn(
                  'rounded-md py-1.5 text-xs font-semibold transition-colors cursor-pointer',
                  tab === 'register'
                    ? 'bg-surface text-ink shadow-xs'
                    : 'text-ink-muted hover:text-ink',
                )}
              >
                Create Account
              </button>
            </div>

            <div>
              <h1 className="text-lg font-semibold text-ink">
                {tab === 'signin' ? 'Sign in to Operations' : 'Create Operator Account'}
              </h1>
              <p className="mt-1 text-xs text-ink-muted">
                {tab === 'signin'
                  ? 'Sign in with your account email and password, or use quick dev access.'
                  : 'Register a new user in PostgreSQL and attach an organization workspace.'}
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

            {tab === 'signin' ? (
              <div className="space-y-4">
                <form onSubmit={handlePasswordLogin} className="space-y-3">
                  <Field label="Email" htmlFor="login-email" required>
                    <Input
                      id="login-email"
                      name="email"
                      type="email"
                      inputMode="email"
                      autoComplete="email"
                      spellCheck={false}
                      required
                      value={loginEmail}
                      onChange={(e) => setLoginEmail(e.target.value)}
                      placeholder="you@organization.org"
                    />
                  </Field>
                  <Field label="Password" htmlFor="login-password" required>
                    <Input
                      id="login-password"
                      name="password"
                      type="password"
                      autoComplete="current-password"
                      required
                      value={loginPassword}
                      onChange={(e) => setLoginPassword(e.target.value)}
                      placeholder="Enter your password"
                    />
                  </Field>
                  <Button
                    type="submit"
                    variant="primary"
                    size="lg"
                    className="w-full"
                    isLoading={isSubmitting}
                    icon={<ArrowRight className="h-4 w-4" aria-hidden="true" />}
                  >
                    Sign In
                  </Button>
                </form>

                <div className="relative flex items-center">
                  <div className="grow border-t border-border" />
                  <span className="mx-3 text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                    or quick local access
                  </span>
                  <div className="grow border-t border-border" />
                </div>

                <Button
                  type="button"
                  variant="secondary"
                  className="w-full"
                  isLoading={isSubmitting}
                  onClick={handleQuickDevLogin}
                  icon={<UserCheck className="h-4 w-4" aria-hidden="true" />}
                >
                  Quick Dev Sign-In (coordinator@blanketrun.local)
                </Button>
              </div>
            ) : (
              <form onSubmit={handleRegister} className="space-y-3">
                <Field label="Full Name" htmlFor="reg-name" required>
                  <Input
                    id="reg-name"
                    name="fullName"
                    autoComplete="name"
                    required
                    value={regName}
                    onChange={(e) => setRegName(e.target.value)}
                    placeholder="Alex Rivera"
                  />
                </Field>
                <Field label="Email" htmlFor="reg-email" required>
                  <Input
                    id="reg-email"
                    name="email"
                    type="email"
                    inputMode="email"
                    autoComplete="email"
                    spellCheck={false}
                    required
                    value={regEmail}
                    onChange={(e) => setRegEmail(e.target.value)}
                    placeholder="alex@reliefhub.org"
                  />
                </Field>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="Password" htmlFor="reg-password" required hint="Min. 8 characters">
                    <Input
                      id="reg-password"
                      name="password"
                      type="password"
                      autoComplete="new-password"
                      required
                      minLength={8}
                      value={regPassword}
                      onChange={(e) => setRegPassword(e.target.value)}
                    />
                  </Field>
                  <Field
                    label="Confirm Password"
                    htmlFor="reg-confirm"
                    required
                    error={
                      regConfirmPassword.length > 0 && regConfirmPassword !== regPassword
                        ? 'Passwords do not match'
                        : undefined
                    }
                  >
                    <Input
                      id="reg-confirm"
                      name="confirmPassword"
                      type="password"
                      autoComplete="new-password"
                      required
                      minLength={8}
                      error={regConfirmPassword.length > 0 && regConfirmPassword !== regPassword}
                      value={regConfirmPassword}
                      onChange={(e) => setRegConfirmPassword(e.target.value)}
                    />
                  </Field>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field
                    label="Organization Name"
                    htmlFor="reg-org"
                    hint="Optional — creates a new org or leaves default hub."
                  >
                    <Input
                      id="reg-org"
                      name="organizationName"
                      autoComplete="organization"
                      value={regOrgName}
                      onChange={(e) => setRegOrgName(e.target.value)}
                      placeholder="City Shelter Hub"
                    />
                  </Field>
                  <Field label="Initial Role" htmlFor="reg-role">
                    <Select
                      id="reg-role"
                      name="role"
                      value={regRole}
                      onChange={(e) => setRegRole(e.target.value as MembershipRole)}
                    >
                      <option value={MembershipRole.OWNER}>Owner</option>
                      <option value={MembershipRole.ADMIN}>Admin</option>
                      <option value={MembershipRole.MANAGER}>Manager</option>
                      <option value={MembershipRole.VOLUNTEER}>Volunteer</option>
                      <option value={MembershipRole.VIEWER}>Viewer</option>
                    </Select>
                  </Field>
                </div>
                <Button
                  type="submit"
                  variant="primary"
                  size="lg"
                  className="w-full"
                  isLoading={isSubmitting}
                  icon={<UserPlus className="h-4 w-4" aria-hidden="true" />}
                >
                  Create Account
                </Button>
              </form>
            )}

            {/* Cognito / Bearer JWT toggle */}
            <div className="border-t border-border pt-4 space-y-3">
              <button
                type="button"
                aria-expanded={showAdvanced}
                onClick={() => setShowAdvanced((v) => !v)}
                className="text-xs font-medium text-primary-700 hover:underline cursor-pointer"
              >
                {showAdvanced ? 'Hide AWS Cognito & JWT options' : 'Use AWS Cognito or Bearer JWT instead'}
              </button>

              {showAdvanced && (
                <div className="space-y-4 pt-1">
                  <Button
                    variant="secondary"
                    className="w-full"
                    disabled={!cognitoConfigured}
                    onClick={handleCognitoAction}
                    icon={<KeyRound className="h-4 w-4" aria-hidden="true" />}
                  >
                    {tab === 'register'
                      ? 'Sign Up with AWS Cognito (PKCE)'
                      : 'Continue with AWS Cognito (PKCE)'}
                  </Button>

                  <form onSubmit={handleTokenSubmit} className="space-y-3">
                    <Field
                      label="Cognito Access / ID JWT"
                      htmlFor="bearer-jwt-input"
                      hint="Validated against GET /api/v1/auth/me and /auth/organizations."
                    >
                      <Textarea
                        id="bearer-jwt-input"
                        name="bearerJwt"
                        autoComplete="off"
                        spellCheck={false}
                        rows={3}
                        value={tokenInput}
                        onChange={(e) => setTokenInput(e.target.value)}
                        placeholder="eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9…"
                        className="font-mono text-xs"
                      />
                    </Field>
                    <Button
                      type="submit"
                      variant="outline"
                      className="w-full"
                      isLoading={isSubmitting}
                      disabled={!tokenInput.trim()}
                      icon={<ArrowRight className="h-4 w-4" aria-hidden="true" />}
                    >
                      Sign in with Token
                    </Button>
                  </form>
                </div>
              )}
            </div>

            {/* Offline UI Preview */}
            <div className="border-t border-border pt-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-ink">Offline UI Preview</span>
                <span className="rounded bg-surface-muted px-1.5 py-0.5 text-[11px] text-ink-muted">
                  No backend required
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
                  icon={<Eye className="h-4 w-4" aria-hidden="true" />}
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
