// Shelter Dashboard Page

import { Link } from 'react-router-dom';
import { FileText, PlusCircle, Shuffle, Clock, CheckCircle, AlertTriangle } from 'lucide-react';
import { Card, CardHeader, CardBody, StatCard, EmptyState, Badge } from '@/shared/components';
import { useApiQuery } from '@/shared/hooks/useApi';
import { requestsApi } from '@/shared/api';
import { RequestStatus, RequestUrgency } from '@/shared/constants/enums';
import { formatRelativeTime } from '@/shared/utils/format';
import { STATUS_COLORS } from '@/shared/constants/enums';

export function ShelterDashboard() {
  const { data: requestsData } = useApiQuery(
    ['shelter', 'requests'],
    () => requestsApi.list({ page_size: 10 })
  );

  const stats = [
    {
      title: 'Total Requests',
      value: requestsData?.total || 0,
      icon: <FileText className="h-6 w-6" />,
      iconColor: '#0ea5e9',
    },
    {
      title: 'Pending',
      value: requestsData?.items.filter((r) => r.status === RequestStatus.SUBMITTED || r.status === RequestStatus.UNDER_REVIEW).length || 0,
      icon: <Clock className="h-6 w-6" />,
      iconColor: '#f59e0b',
    },
    {
      title: 'Allocated',
      value: requestsData?.items.filter((r) => r.status === RequestStatus.PARTIALLY_ALLOCATED || r.status === RequestStatus.FULLY_ALLOCATED).length || 0,
      icon: <Shuffle className="h-6 w-6" />,
      iconColor: '#0ea5e9',
    },
    {
      title: 'Fulfilled',
      value: requestsData?.items.filter((r) => r.status === RequestStatus.FULFILLED).length || 0,
      icon: <CheckCircle className="h-6 w-6" />,
      iconColor: '#22c55e',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="page-title">Shelter Dashboard</h1>
          <p className="page-description">Manage your resource requests and track allocations</p>
        </div>
        <Link to="/shelter/create-request">
          <button className="btn btn-primary">
            <PlusCircle className="h-4 w-4" />
            New Request
          </button>
        </Link>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {stats.map((stat, index) => (
          <StatCard key={index} {...stat} />
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Recent Requests */}
        <Card>
          <CardHeader
            title="Recent Requests"
            action={
              <Link to="/shelter/requests" className="text-sm text-primary-600 hover:underline">
                View All
              </Link>
            }
          />
          <CardBody>
            {requestsData?.items.length === 0 ? (
              <EmptyStates.noRequests />
            ) : (
              <div className="space-y-3">
                {requestsData.items.slice(0, 5).map((request) => (
                  <Link
                    key={request.id}
                    to={`/shelter/requests/${request.id}`}
                    className="block p-3 bg-neutral-50 rounded-lg hover:bg-neutral-100 transition-colors"
                  >
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-medium text-neutral-900">Request #{request.id.slice(0, 8)}</p>
                        <p className="text-sm text-neutral-500">
                          {request.items.length} items ΓÇó {request.required_by_date ? `Due: ${new Date(request.required_by_date).toLocaleDateString()}` : 'No deadline'}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant="neutral" className={STATUS_COLORS[request.status]}>
                          {request.status.replace(/_/g, ' ')}
                        </Badge>
                        <span className="text-sm text-neutral-500">{formatRelativeTime(request.created_at)}</span>
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </CardBody>
        </Card>

        {/* Urgency Breakdown */}
        <Card>
          <CardHeader title="Requests by Urgency" />
          <CardBody>
            <div className="space-y-3">
              {Object.values(RequestUrgency).map((urgency) => {
                const count = requestsData?.items.filter((r) => r.urgency === urgency).length || 0;
                const urgencyColors = {
                  [RequestUrgency.CRITICAL]: 'bg-danger-50 border-danger-200 text-danger-800',
                  [RequestUrgency.HIGH]: 'bg-warning-50 border-warning-200 text-warning-800',
                  [RequestUrgency.MEDIUM]: 'bg-primary-50 border-primary-200 text-primary-800',
                  [RequestUrgency.LOW]: 'bg-neutral-50 border-neutral-200 text-neutral-800',
                };
                return (
                  <div key={urgency} className={`p-3 rounded-lg border ${urgencyColors[urgency as RequestUrgency]}`}>
                    <div className="flex items-center justify-between">
                      <span className="font-medium capitalize">{urgency.toLowerCase()}</span>
                      <span className="text-2xl font-bold">{count}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}

// Import EmptyStates
import { EmptyStates } from '@/shared/components/EmptyState';
