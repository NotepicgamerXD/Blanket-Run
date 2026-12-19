// Main application layout with sidebar navigation

import { useState, useEffect } from 'react';
import { Outlet, NavLink, useLocation } from 'react-router-dom';
import { X, Menu, ChevronLeft, ChevronRight, LogOut, User, Settings, Bell } from 'lucide-react';
import { cn } from '@/shared/utils/cn';
import { Button } from '@/shared/components';
import { useAuth, useUser, useActiveMembership } from '@/features/auth';
import { UserRole } from '@/shared/constants/enums';
import { ROLE_LABELS } from '@/shared/constants/enums';

const navigation = {
  donor: [
    { href: '/donor', label: 'Dashboard', icon: 'layout-dashboard' },
    { href: '/donor/donations', label: 'My Donations', icon: 'package' },
    { href: '/donor/create', label: 'New Donation', icon: 'plus-circle' },
  ],
  collection_centre_operator: [
    { href: '/collection-centre', label: 'Dashboard', icon: 'layout-dashboard' },
    { href: '/collection-centre/receipts', label: 'Donation Receipts', icon: 'truck' },
    { href: '/collection-centre/verification', label: 'Verification', icon: 'check-circle' },
    { href: '/collection-centre/inventory', label: 'Inventory', icon: 'boxes' },
    { href: '/collection-centre/history', label: 'History', icon: 'clock' },
  ],
  shelter_coordinator: [
    { href: '/shelter', label: 'Dashboard', icon: 'layout-dashboard' },
    { href: '/shelter/requests', label: 'My Requests', icon: 'file-text' },
    { href: '/shelter/create-request', label: 'New Request', icon: 'plus-circle' },
    { href: '/shelter/allocations', label: 'Allocations', icon: 'shuffle' },
  ],
  volunteer: [
    { href: '/volunteer', label: 'Dashboard', icon: 'layout-dashboard' },
    { href: '/volunteer/tasks', label: 'Available Tasks', icon: 'clipboard-list' },
    { href: '/volunteer/my-tasks', label: 'My Tasks', icon: 'user-check' },
    { href: '/volunteer/history', label: 'History', icon: 'clock' },
  ],
  org_admin: [
    { href: '/admin', label: 'Dashboard', icon: 'layout-dashboard' },
    { href: '/admin/organization', label: 'Organization', icon: 'building' },
    { href: '/admin/members', label: 'Members', icon: 'users' },
    { href: '/admin/locations', label: 'Locations', icon: 'map-pin' },
    { href: '/admin/analytics', label: 'Analytics', icon: 'bar-chart' },
  ],
  platform_admin: [
    { href: '/admin', label: 'Dashboard', icon: 'layout-dashboard' },
    { href: '/admin/organizations', label: 'Organizations', icon: 'building-2' },
    { href: '/admin/users', label: 'Users', icon: 'users' },
    { href: '/admin/analytics', label: 'Analytics', icon: 'bar-chart' },
    { href: '/admin/audit', label: 'Audit Logs', icon: 'shield' },
  ],
} as const;

function NavIcon({ name, className }: { name: string; className?: string }) {
  // Simple icon mapping - in production, use lucide-react icons directly
  const icons: Record<string, React.ReactNode> = {
    'layout-dashboard': <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z" /></svg>,
    package: <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" /></svg>,
    'plus-circle': <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" /></svg>,
    truck: <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 20V4a2 2 0 00-2-2h-4a2 2 0 00-2 2v16" /></svg>,
    'check-circle': <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>,
    boxes: <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" /></svg>,
    clock: <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>,
    'file-text': <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>,
    shuffle: <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4" /></svg>,
    'clipboard-list': <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" /></svg>,
    'user-check': <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" /></svg>,
    building: <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" /></svg>,
    users: <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z" /></svg>,
    'map-pin': <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" /></svg>,
    'bar-chart': <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" /></svg>,
    'building-2': <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" /></svg>,
    shield: <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" /></svg>,
  };
  return React.cloneElement(icons[name] || icons['layout-dashboard'] as React.ReactElement, { className });
}

export function MainLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const location = useLocation();
  const { logout } = useAuth();
  const user = useUser();
  const activeMembership = useActiveMembership();

  // Close sidebar on navigation on mobile
  useEffect(() => {
    setSidebarOpen(false);
  }, [location.pathname]);

  const role = activeMembership?.role;
  const navItems = role ? navigation[role as keyof typeof navigation] || [] : [];

  const handleLogout = async () => {
    await logout();
  };

  return (
    <div className="min-h-screen bg-neutral-50">
      {/* Mobile sidebar overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Sidebar */}
      <aside
        className={cn(
          'sidebar z-40 transition-transform duration-200 ease-in-out',
          sidebarCollapsed && 'sidebar-collapsed',
          sidebarOpen && 'translate-x-0',
          !sidebarOpen && '-translate-x-full lg:translate-x-0'
        )}
        aria-label="Main navigation"
      >
        {/* Logo */}
        <div className="flex items-center justify-between h-16 px-4 border-b border-neutral-200">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-primary-600 flex items-center justify-center">
              <svg className="h-5 w-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
              </svg>
            </div>
            {!sidebarCollapsed && (
              <span className="text-lg font-bold text-neutral-900">Blanket Run</span>
            )}
          </div>
          <button
            onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
            className="btn btn-ghost btn-sm p-1.5 lg:hidden"
            aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {sidebarCollapsed ? <ChevronRight className="h-5 w-5" /> : <ChevronLeft className="h-5 w-5" />}
          </button>
        </div>

        {/* Navigation */}
        <nav className="sidebar-nav flex-1 overflow-y-auto" role="navigation" aria-label="Main menu">
          {navItems.map((item) => (
            <NavLink
              key={item.href}
              to={item.href}
              className={({ isActive }) =>
                cn(
                  'sidebar-item flex items-center gap-3',
                  isActive ? 'sidebar-item-active' : ''
                )
              }
              title={sidebarCollapsed ? item.label : undefined}
            >
              <NavIcon name={item.icon} className="sidebar-item-icon" aria-hidden="true" />
              {!sidebarCollapsed && <span>{item.label}</span>}
            </NavLink>
          ))}

          {/* Role indicator */}
          {!sidebarCollapsed && role && (
            <div className="mt-6 pt-4 border-t border-neutral-200 px-3">
              <p className="text-xs font-medium text-neutral-500 uppercase tracking-wider mb-2">Current Role</p>
              <span className="badge badge-info">{ROLE_LABELS[role as UserRole]}</span>
            </div>
          )}
        </nav>

        {/* User menu */}
        {!sidebarCollapsed && user && (
          <div className="p-4 border-t border-neutral-200">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center">
                <User className="h-4 w-4 text-primary-600" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-neutral-900 truncate">{user.full_name}</p>
                <p className="text-xs text-neutral-500 truncate">{user.email}</p>
              </div>
            </div>
            <div className="flex gap-2 mt-3">
              <Button variant="ghost" size="sm" className="flex-1" onClick={() => {}}>
                <Settings className="h-4 w-4" />
              </Button>
              <Button variant="ghost" size="sm" className="flex-1" onClick={() => {}}>
                <Bell className="h-4 w-4" />
              </Button>
              <Button variant="ghost" size="sm" className="flex-1 text-danger-600 hover:bg-danger-50" onClick={handleLogout}>
                <LogOut className="h-4 w-4" />
              </Button>
            </div>
          </div>
        )}
      </aside>

      {/* Main content */}
      <div
        className={cn(
          'transition-all duration-200 lg:ml-64',
          sidebarCollapsed && 'lg:ml-16'
        )}
      >
        {/* Top bar */}
        <header className="sticky top-0 z-30 bg-white border-b border-neutral-200">
          <div className="flex items-center justify-between h-16 px-4 sm:px-6">
            <div className="flex items-center gap-4">
              <button
                onClick={() => setSidebarOpen(true)}
                className="btn btn-ghost btn-sm lg:hidden"
                aria-label="Open menu"
              >
                <Menu className="h-5 w-5" />
              </button>
              <button
                onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
                className="btn btn-ghost btn-sm hidden lg:flex"
                aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              >
                {sidebarCollapsed ? <ChevronRight className="h-5 w-5" /> : <ChevronLeft className="h-5 w-5" />}
              </button>
            </div>

            <div className="flex items-center gap-4">
              {role && !sidebarCollapsed && (
                <span className="badge badge-info hidden sm:inline-flex">{ROLE_LABELS[role as UserRole]}</span>
              )}
              <div className="flex items-center gap-3">
                <Button variant="ghost" size="sm" onClick={() => {}}>
                  <Bell className="h-5 w-5" />
                </Button>
                {user && (
                  <div className="flex items-center gap-2">
                    <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center">
                      <User className="h-4 w-4 text-primary-600" />
                    </div>
                    <span className="hidden sm:block text-sm font-medium text-neutral-700">{user.full_name}</span>
                  </div>
                )}
              </div>
            </div>
          </div>
        </header>

        {/* Page content */}
        <main className="p-4 sm:p-6 lg:p-8" role="main">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
