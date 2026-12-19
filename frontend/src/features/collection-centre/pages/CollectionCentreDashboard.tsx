// Collection Centre Dashboard Page

import { Link } from 'react-router-dom';
import { Truck, ClipboardCheck, Boxes, History, PlusCircle } from 'lucide-react';
import { Card, CardHeader, CardBody, StatCard, EmptyState, Badge } from '@/shared/components';
import { useApiQuery } from '@/shared/hooks/useApi';
import { donationsApi, inventoryApi } from '@/shared/api';
import { DonationStatus, InventoryStatus } from '@/shared/constants/enums';
import { formatRelativeTime } from '@/shared/utils/format';
import { STATUS_COLORS } from '@/shared/constants/enums';

export function CollectionCentreDashboard() {
  const { data: pendingDonations } = useApiQuery(
    ['collection-centre', 'pending-donations'],
    () => donationsApi.list({ status: DonationStatus.COLLECTION_PENDING, page_size: 5 })
  );

  const { data: inventorySummary } = useApiQuery(
    ['collection-centre', 'inventory-summary'],
    () => inventoryApi.getSummary()
  );

  const stats = [
    {
      title: 'Pending Receipts',
      value: pendingDonations?.total || 0,
      icon: <Truck className="h-6 w-6" />,
      iconColor: '#0ea5e9',
    },
    {
      title: 'Total Batches',
      value: inventorySummary?.total_batches || 0,
      icon: <Boxes className="h-6 w-6" />,
      iconColor: '#22c55e',
    },
    {
      title: 'Available Stock',
      value: inventorySummary?.total_quantity_on_hand || 0,
      icon: <ClipboardCheck className="h-6 w-6" />,
      iconColor: '#0ea5e9',
    },
    {
      title: 'Reserved',
      value: inventorySummary?.total_quantity_reserved || 0,
      icon: <History className="h-6 w-6" />,
      iconColor: '#f59e0b',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="page-title">Collection Centre Dashboard</h1>
          <p className="page-description">Manage donation receipts, verification, and inventory</p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {stats.map((stat, index) => (
          <StatCard key={index} {...stat} />
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Pending Donations */}
        <Card>
          <CardHeader
            title="Pending Donations"
            action={
              <Link to="/collection-centre/receipts" className="text-sm text-primary-600 hover:underline">
                View All
              </Link>
            }
          />
          <CardBody>
            {pendingDonations?.items.length === 0 ? (
              <EmptyState
                icon={<Truck className="h-12 w-12" />}
                title="No pending donations"
                description="Donations awaiting physical receipt will appear here."
              />
            ) : (
              <div className="space-y-3">
                {pendingDonations.items.slice(0, 5).map((donation) => (
                  <Link
                    key={donation.id}
                    to={`/collection-centre/verification/${donation.id}`}
                    className="block p-3 bg-neutral-50 rounded-lg hover:bg-neutral-100 transition-colors"
                  >
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-medium text-neutral-900">Donation #{donation.id.slice(0, 8)}</p>
                        <p className="text-sm text-neutral-500">
                          {donation.items.length} items ΓÇó {donation.declared_total_quantity} declared
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant="neutral" className={STATUS_COLORS[donation.status]}>
                          {donation.status.replace(/_/g, ' ')}
                        </Badge>
                        <span className="text-sm text-neutral-500">{formatRelativeTime(donation.created_at)}</span>
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </CardBody>
        </Card>

        {/* Inventory Alerts */}
        <Card>
          <CardHeader
            title="Inventory Alerts"
            action={
              <Link to="/collection-centre/inventory" className="text-sm text-primary-600 hover:underline">
                View Inventory
              </Link>
            }
          />
          <CardBody>
            <div className="space-y-3">
              <div className="p-3 bg-warning-50 border border-warning-200 rounded-lg">
                <div className="flex items-center gap-2">
                  <svg className="h-5 w-5 text-warning-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                  </svg>
                  <div>
                    <p className="font-medium text-warning-800">Low stock alerts</p>
                    <p className="text-sm text-warning-700">5 items below minimum threshold</p>
                  </div>
                </div>
              </div>
              <div className="p-3 bg-danger-50 border border-danger-200 rounded-lg">
                <div className="flex items-center gap-2">
                  <svg className="h-5 w-5 text-danger-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                  </svg>
                  <div>
                    <p className="font-medium text-danger-800">Expiring soon</p>
                    <p className="text-sm text-danger-700">3 batches expiring within 7 days</p>
                  </div>
                </div>
              </div>
              <div className="p-3 bg-success-50 border border-success-200 rounded-lg">
                <div className="flex items-center gap-2">
                  <svg className="h-5 w-5 text-success-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                  <div>
                    <p className="font-medium text-success-800">All systems operational</p>
                    <p className="text-sm text-success-700">No critical issues detected</p>
                  </div>
                </div>
              </div>
            </div>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
