import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { LoginView } from '../views/LoginView';
import { TurfBoxSidebar } from '../components/TurfBoxSidebar';
import { TurfBoxTopBar } from '../components/TurfBoxTopBar';

describe('PitchBox Full-Stack Authentication & RBAC Suite', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it('LoginView renders Light Theme inputs and all 3 1-Click Quick Demo accounts', () => {
    const onLoginSuccess = vi.fn();
    render(<LoginView onLoginSuccess={onLoginSuccess} />);

    expect(screen.getByText('BoxMyPitch')).toBeInTheDocument();
    expect(screen.getByText('Sign In to Facility')).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/9999999999/)).toBeInTheDocument();
    expect(screen.getByPlaceholderText('••••••••')).toBeInTheDocument();

    // Verify 3 1-click demo accounts
    expect(screen.getByText('Arjun Nair')).toBeInTheDocument();
    expect(screen.getByText('Salim Mohammed')).toBeInTheDocument();
    expect(screen.getByText('Ramesh Kumar')).toBeInTheDocument();
  });

  it('LoginView 1-click Quick Login triggers fetch and passes user and token', async () => {
    const onLoginSuccess = vi.fn();
    const mockUser = {
      id: 'usr-owner-001',
      name: 'Arjun Nair (Owner)',
      mobile: '9999999999',
      role: 'OWNER',
    };

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        access_token: 'mock.jwt.token',
        user: mockUser,
      }),
    });

    render(<LoginView onLoginSuccess={onLoginSuccess} />);

    // Click Owner Quick Login button
    fireEvent.click(screen.getByText('Arjun Nair'));

    await waitFor(() => {
      expect(globalThis.fetch).toHaveBeenCalledWith('/api/v1/auth/login', expect.objectContaining({
        method: 'POST',
      }));
      expect(onLoginSuccess).toHaveBeenCalledWith(mockUser, 'mock.jwt.token');
      expect(localStorage.getItem('pitchbox_token')).toBe('mock.jwt.token');
    });
  });

  it('TurfBoxSidebar filters navigation links strictly by CARETAKER role', () => {
    render(
      <TurfBoxSidebar
        activeTab="pos"
        onSelectTab={() => {}}
        isCollapsed={false}
        onToggleCollapse={() => {}}
        userRole="CARETAKER"
      />
    );

    // Permitted Caretaker routes
    expect(screen.getByTestId('sidebar-link-calendar')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-bookings')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-pos')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-offline-payment')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-handover')).toBeInTheDocument();

    // Forbidden routes for Caretaker must be completely hidden
    expect(screen.queryByTestId('sidebar-link-dashboard')).not.toBeInTheDocument();
    expect(screen.queryByTestId('sidebar-link-partner-profit')).not.toBeInTheDocument();
    expect(screen.queryByTestId('sidebar-link-owner')).not.toBeInTheDocument();
    expect(screen.queryByTestId('sidebar-link-users')).not.toBeInTheDocument();
    expect(screen.queryByTestId('sidebar-link-settings')).not.toBeInTheDocument();
    expect(screen.queryByTestId('sidebar-link-bulk-rules')).not.toBeInTheDocument();
  });

  it('TurfBoxSidebar filters navigation links for MANAGER role', () => {
    render(
      <TurfBoxSidebar
        activeTab="calendar"
        onSelectTab={() => {}}
        isCollapsed={false}
        onToggleCollapse={() => {}}
        userRole="MANAGER"
      />
    );

    // Permitted Manager routes
    expect(screen.getByTestId('sidebar-link-dashboard')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-calendar')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-bookings')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-pos')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-finance')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-coupons')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-whatsapp-hub')).toBeInTheDocument();

    // Forbidden Owner-only routes must be hidden
    expect(screen.queryByTestId('sidebar-link-partner-profit')).not.toBeInTheDocument();
    expect(screen.queryByTestId('sidebar-link-owner')).not.toBeInTheDocument();
    expect(screen.queryByTestId('sidebar-link-users')).not.toBeInTheDocument();
    expect(screen.queryByTestId('sidebar-link-settings')).not.toBeInTheDocument();
  });

  it('TurfBoxSidebar allows complete navigation suite for OWNER role', () => {
    render(
      <TurfBoxSidebar
        activeTab="dashboard"
        onSelectTab={() => {}}
        isCollapsed={false}
        onToggleCollapse={() => {}}
        userRole="OWNER"
      />
    );

    expect(screen.getByTestId('sidebar-link-dashboard')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-partner-profit')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-users')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-settings')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-owner')).toBeInTheDocument();
  });

  it('TurfBoxTopBar displays authenticated user profile and triggers sign out', () => {
    const onSignOut = vi.fn();
    const mockUser = {
      id: 'usr-owner-001',
      name: 'Arjun Nair (Owner)',
      mobile: '9999999999',
      role: 'OWNER',
    };

    render(
      <TurfBoxTopBar
        activeTab="dashboard"
        onSelectTab={() => {}}
        isOnline={true}
        isConnected={true}
        pendingOfflineCount={0}
        onSyncOffline={() => {}}
        onToggleMobileMenu={() => {}}
        onToggleNewBookingDrawer={() => {}}
        currentUser={mockUser}
        onSignOut={onSignOut}
      />
    );

    // Check operator badge shows user role
    const userMenuBtn = screen.getByTestId('topbar-user-menu-btn');
    expect(userMenuBtn).toHaveTextContent(/Arjun.*OWNER/i);

    // Open user popover
    fireEvent.click(userMenuBtn);
    expect(screen.getByTestId('user-menu-popover')).toBeInTheDocument();
    expect(screen.getByText('Arjun Nair (Owner)')).toBeInTheDocument();

    // Click Sign Out
    const signOutBtn = screen.getByTestId('topbar-signout-btn');
    fireEvent.click(signOutBtn);
    expect(onSignOut).toHaveBeenCalledTimes(1);
  });
});
