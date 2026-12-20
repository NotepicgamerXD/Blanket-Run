import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { Providers } from '@/app/providers';
import { LoginPage } from '@/features/auth/pages/LoginPage';

describe('LoginPage', () => {
  it('renders Cognito login, Bearer JWT form, and UI preview portal selector', () => {
    render(
      <Providers>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </Providers>,
    );

    expect(screen.getAllByText('Blanket Run').length).toBeGreaterThan(0);
    expect(screen.getByRole('heading', { name: 'Sign in to Operations' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Continue with AWS Cognito/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Sign in with Token/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Preview/i })).toBeInTheDocument();
  });
});
