// Donor Dashboard Page

import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Package, PlusCircle, Clock, CheckCircle, AlertTriangle, XCircle } from 'lucide-react';
import { Card, CardHeader, CardBody, StatCard, EmptyState, EmptyStates, Badge } from '@/shared/components';
import { donationsApi } from '@/shared/api';
import { useApiQuery } from '@/shared/hooks/useApi';
import { DonationStatus } from '@/shared/constants/enums';
import { formatDate, formatRelativeTime } from '@/shared/utils/format';
import { STATUS_COLORS } from '@/shared/constants/enums';

export function DonorDashboard() {
  const { data: donationsData, isLoading } = useApiQuery(
    ['donor', 'donations'],
    () => donationsApi.list({ page_size: 10 }),
    { enabled: true }
  );

  const stats = [
    {
      title: 'Total Donations',
      value: donationsData?.total || 0,
      icon: <Package className="h-6 w-6" />,
      iconColor: '#0ea5e9',
    },
    {
      title: 'Pending Verification',
      value: donationsData?.items.filter((d) => d.status === DonationStatus.SUBMITTED || d.status === DonationStatus.COLLECTION_PENDING).length || 0,
      icon: <Clock className="h-6 w-6" />,
      iconColor: '#f59e0b',
    },
    {
      title: 'Verified',
      value: donationsData?.items.filter((d) => d.status === DonationStatus.VERIFIED).length || 0,
      icon: <CheckCircle className="h-6 w-6" />,
      iconColor: '#22c55e',
    },
    {
      title: 'Rejected',
      value: donationsData?.items.filter((d) => d.status === DonationStatus.REJECTED).length || 0,
      icon: <XCircle className="h-6 w-6" />,
      iconColor: '#ef4444',
    },
  ];

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="page-title">Dashboard</h1>
            <p className="page-description">Overview of your donations</p>
          </div>
          <Link to="/donor/create">
            <button className="btn btn-primary">
              <PlusCircle className="h-4 w-4" />
              New Donation
            </button>
          </Link>
        </div>
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {stats.map(() => (
            <div key={Math.random()} className="animate-pulse">
              <Card variant="bordered">
                <div className="h-8 bg-neutral-200 rounded w-3/4 mb-2" />
                <div className="h-12 bg-neutral-200 rounded w-1/2" />
              </Card>
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="page-title">Dashboard</h1>
          <p className="page-description">Overview of your donations</p>
        </div>
        <Link to="/donor/create">
          <button className="btn btn-primary">
            <PlusCircle className="h-4 w-4" />
            New Donation
          </button>
        </Link>
      </div>

      {/* Stats Grid */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {stats.map((stat, index) => (
          <StatCard key={index} {...stat} />
        ))}
      </div>

      {/* Recent Donations */}
      <Card>
        <CardHeader
          title="Recent Donations"
          action={
            <Link to="/donor/donations" className="text-sm text-primary-600 hover:underline">
              View All
            </Link>
          }
        />
        <CardBody>
          {donationsData?.items.length === 0 ? (
            <EmptyStates.noDonations />
          ) : (
            <div className="space-y-4">
              {donationsData.items.slice(0, 5).map((donation) => (
                <div
                  key={donation.id}
                  className="flex items-center justify-between p-4 bg-neutral-50 rounded-lg hover:bg-neutral-100 transition-colors"
                >
                  <div className="flex items-center gap-4">
                    <div className="w-12 h-12 rounded-lg bg-primary-100 flex items-center justify-center">
                      <Package className="h-6 w-6 text-primary-600" />
                    </div>
                    <div>
                      <p className="font-medium text-neutral-900">Donation #{donation.id.slice(0, 8)}</p>
                      <p className="text-sm text-neutral-500">
                        {donation.items.length} item(s) ΓÇó {donation.accepted_total_quantity} accepted
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <Badge variant="neutral" className={STATUS_COLORS[donation.status]}>
                      {donation.status.replace(/_/g, ' ')}
                    </Badge>
                    <span className="text-sm text-neutral-500">{formatRelativeTime(donation.created_at)}</span>
                    <Link to={`/donor/donations/${donation.id}`} className="text-primary-600 hover:underline text-sm">
                      View
                    </Link>
                  </div>
                </div>
              ))}
              {donationsData.total > 5 && (
                <div className="text-center pt-4">
                  <Link to="/donor/donations" className="text-primary-600 hover:underline">
                    View all {donationsData.total} donations ΓåÆ
                  </Link>
                </div>
              )}
            </div>
          )}
        </CardBody>
      </Card>
    </div>
  );
}
