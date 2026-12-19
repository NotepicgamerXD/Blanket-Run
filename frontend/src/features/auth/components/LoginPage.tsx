// Login page component

import { useAuth } from '@/features/auth/hooks/useAuth';
import { Button } from '@/shared/components';
import { Shield, Truck, Package, Heart } from 'lucide-react';

export function LoginPage() {
  const { login, signup } = useAuth();

  return (
    <div className="min-h-screen bg-gradient-to-br from-primary-50 via-white to-success-50 flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        {/* Logo/Brand */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-primary-600 text-white mb-4">
            <Shield className="h-8 w-8" />
          </div>
          <h1 className="text-3xl font-bold text-neutral-900">Blanket Run</h1>
          <p className="text-neutral-500 mt-2">Every Resource Counts. Every Need Matters.</p>
        </div>

        {/* Login Card */}
        <div className="card">
          <div className="card-body">
            <h2 className="text-xl font-semibold text-neutral-900 mb-6 text-center">Sign in to your account</h2>

            <div className="space-y-4">
              <Button
                variant="primary"
                size="lg"
                fullWidth
                icon={<Truck className="h-5 w-5" />}
                onClick={login}
              >
                Continue with AWS Cognito
              </Button>

              <div className="relative">
                <div className="absolute inset-0 flex items-center">
                  <div className="w-full border-t border-neutral-200" />
                </div>
                <div className="relative flex justify-center text-sm">
                  <span className="px-2 bg-white text-neutral-500">Or continue as</span>
                </div>
              </div>

              <Button
                variant="outline"
                size="lg"
                fullWidth
                icon={<Package className="h-5 w-5" />}
                onClick={() => {}}
                disabled
              >
                Donor Portal
              </Button>

              <Button
                variant="outline"
                size="lg"
                fullWidth
                icon={<Heart className="h-5 w-5" />}
                onClick={() => {}}
                disabled
              >
                Volunteer Portal
              </Button>
            </div>

            <p className="text-center text-sm text-neutral-500 mt-6">
              Don't have an account?{' '}
              <button onClick={signup} className="text-primary-600 hover:underline font-medium">
                Sign up
              </button>
            </p>
          </div>
        </div>

        {/* Features */}
        <div className="mt-8 grid grid-cols-3 gap-4 text-center">
          <div className="p-4 rounded-xl bg-white border border-neutral-200">
            <Package className="h-8 w-8 text-primary-600 mx-auto mb-2" />
            <p className="text-xs font-medium text-neutral-900">Donations</p>
            <p className="text-xs text-neutral-500">Track your donations</p>
          </div>
          <div className="p-4 rounded-xl bg-white border border-neutral-200">
            <Shield className="h-8 w-8 text-success-600 mx-auto mb-2" />
            <p className="text-xs font-medium text-neutral-900">Verified</p>
            <p className="text-xs text-neutral-500">Verified inventory</p>
          </div>
          <div className="p-4 rounded-xl bg-white border border-neutral-200">
            <Truck className="h-8 w-8 text-warning-600 mx-auto mb-2" />
            <p className="text-xs font-medium text-neutral-900">Delivery</p>
            <p className="text-xs text-neutral-500">Track deliveries</p>
          </div>
        </div>
      </div>
    </div>
  );
}
