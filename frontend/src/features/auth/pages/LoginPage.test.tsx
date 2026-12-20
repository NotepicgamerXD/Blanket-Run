import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { Providers } from '@/app/providers';
import { LoginPage } from '@/features/auth/pages/LoginPage';

describe('LoginPage', () => {
  it('renders Sign In, Create Account tab, quick dev sign-in, and Cognito options', () => {
    render(
      <Providers>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </Providers>,
    );

    expect(screen.getAllByText('Blanket Run').length).toBeGreaterThan(0);
    expect(screen.getByRole('heading', { name: 'Sign in to Operations' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Sign In' })).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('button', { name: /^Sign In$/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Quick Dev Sign-In/i })).toBeInTheDocument();

    // Switch to Create Account tab
    fireEvent.click(screen.getByRole('tab', { name: 'Create Account' }));
    expect(screen.getByRole('heading', { name: 'Create Operator Account' })).toBeInTheDocument();
    expect(screen.getByLabelText(/Full Name/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Confirm Password/i)).toBeInTheDocument();

    // Expand Cognito / JWT options
    fireEvent.click(screen.getByRole('button', { name: /Use AWS Cognito or Bearer JWT instead/i }));
    expect(screen.getByRole('button', { name: /Sign Up with AWS Cognito/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Sign in with Token/i })).toBeInTheDocument();
  });
});
