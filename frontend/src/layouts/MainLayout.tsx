import { useEffect, useRef, useState, type FormEvent } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Boxes,
  Building2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Cpu,
  FolderOpen,
  GitPullRequest,
  HeartHandshake,
  LogOut,
  Menu,
  Search,
  Truck,
  User,
  Users,
  X,
} from 'lucide-react';
import { cn } from '@/shared/utils/cn';
import { setDocumentMetadata } from '@/shared/utils/documentMetadata';
import { PortalMode } from '@/shared/constants/enums';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { Button, Field, Input, Modal, Select, useToast } from '@/shared/components';

interface NavGroup {
  portal: PortalMode;
  label: string;
  items: Array<{
    to: string;
    label: string;
    icon: typeof Activity;
    end?: boolean;
  }>;
}

const PORTAL_NAV_GROUPS: NavGroup[] = [
  {
    portal: PortalMode.OPERATIONS,
    label: 'Command',
    items: [{ to: '/', label: 'Command Centre', icon: Activity, end: true }],
  },
  {
    portal: PortalMode.DONATIONS,
    label: 'Donor & Intake',
    items: [{ to: '/donations', label: 'Donations', icon: HeartHandshake }],
  },
  {
    portal: PortalMode.WAREHOUSE,
    label: 'Warehouse',
    items: [{ to: '/inventory', label: 'Inventory & Ledger', icon: Boxes }],
  },
  {
    portal: PortalMode.SHELTER,
    label: 'Shelter',
    items: [{ to: '/requests', label: 'Resource Requests', icon: ClipboardList }],
  },
  {
    portal: PortalMode.COORDINATOR,
    label: 'Allocation Intelligence',
    items: [
      { to: '/optimization', label: 'CP-SAT Optimizer', icon: Cpu },
      { to: '/allocations', label: 'Allocations & Proposals', icon: GitPullRequest },
    ],
  },
  {
    portal: PortalMode.VOLUNTEER,
    label: 'Field Logistics',
    items: [
      { to: '/deliveries', label: 'Delivery Tasks', icon: Truck },
      { to: '/volunteers', label: 'Volunteers', icon: Users },
    ],
  },
  {
    portal: PortalMode.STORAGE,
    label: 'Documents',
    items: [{ to: '/storage', label: 'File Storage', icon: FolderOpen }],
  },
  {
    portal: PortalMode.ANALYTICS,
    label: 'Reporting',
    items: [{ to: '/analytics', label: 'Analytics & Audit', icon: BarChart3 }],
  },
];

const ROUTE_CONTEXT: Array<{ prefix: string; title: string; group: string; description: string }> = [
  {
    prefix: '/donations',
    title: 'Donations & Intake',
    group: 'Donor & Intake',
    description: 'Track pledged donations, incoming shipments, and warehouse receiving verification.',
  },
  {
    prefix: '/inventory',
    title: 'Warehouse Inventory',
    group: 'Warehouse',
    description: 'Manage batch stock balances across available, reserved, and in-transit inventory.',
  },
  {
    prefix: '/requests',
    title: 'Shelter Requests',
    group: 'Shelter',
    description: 'Prioritize shelter resource requests and monitor partial and full fulfillment progress.',
  },
  {
    prefix: '/optimization',
    title: 'CP-SAT Optimizer',
    group: 'Allocation Intelligence',
    description: 'Execute OR-Tools CP-SAT optimization runs and inspect matching explanations.',
  },
  {
    prefix: '/allocations',
    title: 'Allocations & Proposals',
    group: 'Allocation Intelligence',
    description: 'Review allocation proposals, approve reservations, and audit lifecycle transitions.',
  },
  {
    prefix: '/deliveries',
    title: 'Delivery Tasks',
    group: 'Field Logistics',
    description: 'Dispatch volunteers, track custody handovers, and resolve delivery exceptions.',
  },
  {
    prefix: '/volunteers',
    title: 'Volunteer Roster',
    group: 'Field Logistics',
    description: 'Manage volunteer activation, availability windows, service areas, and vehicles.',
  },
  {
    prefix: '/storage',
    title: 'Document Storage',
    group: 'Documents',
    description: 'Securely store manifests, inspection photos, and logistics records.',
  },
  {
    prefix: '/analytics',
    title: 'Analytics & Audit',
    group: 'Reporting',
    description: 'Inspect operational throughput, fulfillment ratios, and movement audit trails.',
  },
];

export function MainLayout() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [profileMenuPath, setProfileMenuPath] = useState<string | null>(null);
  const [searchOpen, setSearchOpen] = useState(false);
  const [jumpEntity, setJumpEntity] = useState('donations');
  const [jumpUuid, setJumpUuid] = useState('');
  const profileMenuRef = useRef<HTMLDivElement>(null);

  const location = useLocation();
  const profileMenuOpen = profileMenuPath === location.pathname;
  const navigate = useNavigate();
  const toast = useToast();
  const {
    user,
    organizations,
    activeOrganizationId,
    activePortal,
    isPreviewMode,
    setActivePortal,
    switchOrganization,
    logout,
  } = useAuth();

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setSearchOpen(true);
      } else if (e.key === 'Escape') {
        setProfileMenuPath(null);
        setMobileNavOpen(false);
      }
    };
    const onPointerDown = (e: PointerEvent) => {
      if (profileMenuRef.current && !profileMenuRef.current.contains(e.target as Node)) {
        setProfileMenuPath(null);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('pointerdown', onPointerDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('pointerdown', onPointerDown);
    };
  }, []);

  const currentContext =
    ROUTE_CONTEXT.find((ctx) => location.pathname.startsWith(ctx.prefix)) ?? {
      title: 'Command Centre',
      group: 'Operations',
      description: 'Live humanitarian operations summary across inventory, requests, allocations, and deliveries.',
    };

  const activeOrgName =
    organizations.find((o) => o.id === activeOrganizationId)?.name || user?.organization_name;

  useEffect(() => {
    setDocumentMetadata({
      title: activeOrgName ? `${currentContext.title} · ${activeOrgName}` : currentContext.title,
      description: currentContext.description,
    });
  }, [activeOrgName, currentContext.description, currentContext.title]);

  const handleOrgChange = async (orgId: string) => {
    try {
      await switchOrganization(orgId);
      toast.success('Organization switched');
    } catch (err) {
      toast.error('Could not switch organization', err instanceof Error ? err.message : undefined);
    }
  };

  const handlePortalQuickJump = (portal: PortalMode) => {
    setActivePortal(portal);
    const group = PORTAL_NAV_GROUPS.find((g) => g.portal === portal);
    if (group && group.items[0]) {
      navigate(group.items[0].to);
    }
  };

  const handleQuickJump = (e: FormEvent) => {
    e.preventDefault();
    const id = jumpUuid.trim();
    if (id) {
      navigate(`/${jumpEntity}/${id}`);
    } else {
      navigate(`/${jumpEntity}`);
    }
    setSearchOpen(false);
    setJumpUuid('');
  };

  const renderSidebar = (isMobile = false) => {
    const collapsed = !isMobile && sidebarCollapsed;

    return (
      <div className="flex h-full flex-col bg-navy-900 text-white border-r border-navy-800">
        {/* Brand header */}
        <div className="flex h-14 items-center justify-between border-b border-navy-800 px-3.5">
          <NavLink
            to="/"
            className="flex items-center gap-2.5 min-w-0"
            onClick={() => isMobile && setMobileNavOpen(false)}
          >
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white p-0.5 shadow-xs ring-1 ring-white/15">
              <img
                src="/brand/blanket-run-mark-192.png"
                alt=""
                width={28}
                height={28}
                className="h-7 w-7 rounded object-contain"
              />
            </div>
            {!collapsed && (
              <div className="min-w-0 leading-tight">
                <span translate="no" className="block truncate text-sm font-semibold tracking-tight text-white">
                  Blanket Run
                </span>
                <span className="block truncate text-[11px] text-slate-400">
                  Operations Console
                </span>
              </div>
            )}
          </NavLink>

          {isMobile ? (
            <button
              type="button"
              onClick={() => setMobileNavOpen(false)}
              className="rounded-md p-1 text-slate-300 hover:bg-navy-800 hover:text-white cursor-pointer transition-colors"
              aria-label="Close navigation"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setSidebarCollapsed((c) => !c)}
              className="rounded-md p-1 text-slate-400 hover:bg-navy-800 hover:text-white transition-colors cursor-pointer"
              aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            >
              {collapsed ? (
                <ChevronRight className="h-4 w-4" aria-hidden="true" />
              ) : (
                <ChevronLeft className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          )}
        </div>

        {/* Portal focus selector */}
        {!collapsed && (
          <div className="border-b border-navy-800 px-3 py-3">
            <label
              htmlFor={isMobile ? 'portal-focus-mobile' : 'portal-focus-desktop'}
              className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-1"
            >
              Role / Portal Focus
            </label>
            <select
              id={isMobile ? 'portal-focus-mobile' : 'portal-focus-desktop'}
              value={activePortal}
              onChange={(e) => {
                handlePortalQuickJump(e.target.value as PortalMode);
                if (isMobile) setMobileNavOpen(false);
              }}
              className="h-8 w-full rounded-lg border border-navy-700 bg-navy-800 px-2.5 text-xs font-medium text-white focus:border-primary-500 focus:outline-none"
            >
              <option value={PortalMode.OPERATIONS}>Command Centre</option>
              <option value={PortalMode.DONATIONS}>Donor & Intake</option>
              <option value={PortalMode.WAREHOUSE}>Warehouse Operator</option>
              <option value={PortalMode.SHELTER}>Shelter Coordinator</option>
              <option value={PortalMode.COORDINATOR}>Allocation Intelligence</option>
              <option value={PortalMode.VOLUNTEER}>Field Logistics</option>
              <option value={PortalMode.STORAGE}>Document Storage</option>
              <option value={PortalMode.ANALYTICS}>Analytics & Audit</option>
            </select>
          </div>
        )}

        {/* Navigation groups */}
        <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-4" aria-label="Primary">
          {PORTAL_NAV_GROUPS.map((group) => (
            <div key={group.portal} className="space-y-1">
              {!collapsed && (
                <div className="px-2.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                  {group.label}
                </div>
              )}
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    title={collapsed ? item.label : undefined}
                    onClick={() => {
                      setActivePortal(group.portal);
                      if (isMobile) setMobileNavOpen(false);
                    }}
                    className={({ isActive }) =>
                      cn(
                        'flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm font-medium transition-colors duration-150',
                        collapsed && 'justify-center px-2',
                        isActive
                          ? 'bg-primary-600 text-white shadow-xs'
                          : 'text-slate-300 hover:bg-navy-800 hover:text-white',
                      )
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    {!collapsed && <span className="truncate">{item.label}</span>}
                  </NavLink>
                );
              })}
            </div>
          ))}
        </nav>

        {/* Bottom organization + user footer */}
        <div className="border-t border-navy-800 p-3 space-y-2">
          {!collapsed && (
            <div className="rounded-lg bg-navy-800/80 px-2.5 py-2">
              <p className="truncate text-xs font-medium text-white">
                {user?.organization_name || 'No Organization'}
              </p>
              <p className="truncate text-[11px] text-slate-400">{user?.email || 'Operator'}</p>
            </div>
          )}
          <button
            type="button"
            onClick={logout}
            title={collapsed ? (isPreviewMode ? 'Exit Preview' : 'Sign Out') : undefined}
            className={cn(
              'flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-300 hover:bg-navy-800 hover:text-white transition-colors cursor-pointer',
              collapsed && 'justify-center',
            )}
          >
            <LogOut className="h-3.5 w-3.5 shrink-0" />
            {!collapsed && <span>{isPreviewMode ? 'Exit Preview' : 'Sign Out'}</span>}
          </button>
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-canvas flex">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[60] focus:rounded-lg focus:bg-primary-600 focus:px-3 focus:py-2 focus:text-xs focus:font-semibold focus:text-white focus:shadow-md"
      >
        Skip to main content
      </a>

      {/* Desktop sidebar */}
      <aside
        className={cn(
          'hidden lg:block lg:shrink-0 transition-[width] duration-200',
          sidebarCollapsed ? 'lg:w-[72px]' : 'lg:w-64',
        )}
      >
        <div className="sticky top-0 h-screen">{renderSidebar(false)}</div>
      </aside>

      {/* Mobile drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden overscroll-contain">
          <div
            className="fixed inset-0 bg-navy-950/60"
            onClick={() => setMobileNavOpen(false)}
            aria-hidden="true"
          />
          <div className="relative z-10 w-64 max-w-[85vw]">{renderSidebar(true)}</div>
        </div>
      )}

      {/* Main workspace column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-border bg-surface/95 backdrop-blur-sm px-4 sm:px-6 shadow-xs">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              className="rounded-lg border border-border p-1.5 text-ink hover:bg-surface-muted lg:hidden cursor-pointer touch-manipulation"
              aria-label="Open navigation"
            >
              <Menu className="h-4 w-4" aria-hidden="true" />
            </button>

            <div className="hidden sm:flex items-center gap-2 text-xs text-ink-muted min-w-0">
              <span>{currentContext.group}</span>
              <span aria-hidden="true">/</span>
              <span className="font-semibold text-ink truncate">{currentContext.title}</span>
            </div>

            {isPreviewMode && (
              <span className="inline-flex items-center rounded-md border border-warning-600/30 bg-warning-50 px-2 py-0.5 text-[11px] font-medium text-warning-800 whitespace-nowrap">
                Preview Mode
              </span>
            )}
          </div>

          <div className="flex items-center gap-2.5">
            {/* Quick UUID / Route Jump */}
            <button
              type="button"
              onClick={() => setSearchOpen(true)}
              className="inline-flex h-8 items-center gap-2 rounded-lg border border-border bg-surface-subtle px-2.5 text-xs text-ink-muted hover:border-border-strong hover:text-ink transition-colors cursor-pointer touch-manipulation"
              aria-label="Quick record lookup"
            >
              <Search className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden md:inline">Lookup UUID / Jump…</span>
              <kbd
                translate="no"
                className="hidden md:inline rounded border border-border bg-surface px-1 text-[10px] font-mono text-ink-subtle"
              >
                Ctrl+K
              </kbd>
            </button>

            {/* Organization Switcher */}
            <div className="flex items-center gap-1.5">
              <Building2 className="h-4 w-4 text-ink-muted shrink-0 hidden sm:block" aria-hidden="true" />
              <label htmlFor="org-switcher" className="sr-only">
                Active Organization
              </label>
              <select
                id="org-switcher"
                value={activeOrganizationId || ''}
                onChange={(e) => handleOrgChange(e.target.value)}
                disabled={organizations.length === 0}
                className="h-8 max-w-[200px] rounded-lg border border-border bg-surface-subtle px-2.5 text-xs font-medium text-ink focus:border-primary-600 focus:outline-none cursor-pointer"
              >
                {organizations.length === 0 ? (
                  <option value="">{user?.organization_name || 'No organization'}</option>
                ) : (
                  organizations.map((org) => (
                    <option key={org.id} value={org.id}>
                      {org.name} ({org.status})
                    </option>
                  ))
                )}
              </select>
            </div>

            {/* User Profile Menu */}
            <div ref={profileMenuRef} className="relative">
              <button
                type="button"
                onClick={() =>
                  setProfileMenuPath((cur) => (cur === location.pathname ? null : location.pathname))
                }
                aria-expanded={profileMenuOpen}
                aria-haspopup="menu"
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-surface px-2.5 text-xs font-medium text-ink hover:bg-surface-subtle cursor-pointer touch-manipulation"
              >
                <User className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
                <span className="hidden sm:inline max-w-[120px] truncate">
                  {user?.full_name || 'Operator'}
                </span>
                <ChevronDown className="h-3 w-3 text-ink-muted" aria-hidden="true" />
              </button>

              {profileMenuOpen && (
                <div
                  role="menu"
                  className="absolute right-0 mt-1.5 w-60 rounded-xl border border-border bg-surface p-2 shadow-lg z-40"
                >
                  <div className="border-b border-border px-2.5 py-2">
                    <p className="truncate text-xs font-semibold text-ink">
                      {user?.full_name || 'Operator'}
                    </p>
                    <p className="truncate text-[11px] text-ink-muted">{user?.email || '—'}</p>
                    <p className="mt-1 truncate text-[11px] font-mono text-ink-subtle">
                      Org: {user?.organization_name || '—'}
                    </p>
                  </div>
                  <div className="pt-1.5">
                    <button
                      type="button"
                      role="menuitem"
                      onClick={logout}
                      className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-xs font-medium text-danger-700 hover:bg-danger-50 cursor-pointer transition-colors"
                    >
                      <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>{isPreviewMode ? 'Exit Preview Mode' : 'Sign Out'}</span>
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="flex-1 px-4 py-6 sm:px-6 lg:px-8 focus:outline-none">
          <div className="mx-auto max-w-[1400px]">
            <Outlet />
          </div>
        </main>
      </div>

      <Modal
        open={searchOpen}
        title="Quick Record Lookup & Navigation"
        description="Jump directly to any domain workspace or open a specific entity by UUID."
        onClose={() => setSearchOpen(false)}
      >
        <form onSubmit={handleQuickJump} className="space-y-4">
          <Field label="Domain Workspace">
            <Select value={jumpEntity} onChange={(e) => setJumpEntity(e.target.value)}>
              <option value="donations">Donations</option>
              <option value="inventory">Inventory Batches</option>
              <option value="requests">Shelter Requests</option>
              <option value="optimization">Optimization Runs</option>
              <option value="allocations">Allocations</option>
              <option value="deliveries">Delivery Tasks</option>
              <option value="volunteers">Volunteers</option>
              <option value="storage">File Storage (list)</option>
              <option value="analytics">Analytics & Audit (overview)</option>
            </Select>
          </Field>
          {jumpEntity !== 'storage' && jumpEntity !== 'analytics' && (
            <Field label="Record UUID (optional)" hint="Leave blank to open the domain list view.">
              <Input
                autoFocus
                value={jumpUuid}
                onChange={(e) => setJumpUuid(e.target.value)}
                placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
                className="font-mono text-xs"
              />
            </Field>
          )}
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setSearchOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Go to Workspace</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
