// Volunteer Dashboard Page

import { Link } from 'react-router-dom';
import { ClipboardList, UserCheck, Clock, CheckCircle, MapPin, AlertTriangle } from 'lucide-react';
import { Card, CardHeader, CardBody, StatCard, EmptyState, Badge } from '@/shared/components';
import { useApiQuery } from '@/shared/hooks/useApi';
import { deliveryApi } from '@/shared/api';
import { DeliveryStatus } from '@/shared/constants/enums';
import { formatRelativeTime } from '@/shared/utils/format';
import { STATUS_COLORS } from '@/shared/constants/enums';

export function VolunteerDashboard() {
  const { data: tasksData } = useApiQuery(
    ['volunteer', 'tasks'],
    () => deliveryApi.listTasks({ volunteer_id: 'current', page_size: 10 })
  );

  const stats = [
    {
      title: 'Available Tasks',
      value: tasksData?.items.filter((t) => t.status === DeliveryStatus.AVAILABLE || t.status === DeliveryStatus.ASSIGNED).length || 0,
      icon: <ClipboardList className="h-6 w-6" />,
      iconColor: '#0ea5e9',
    },
    {
      title: 'My Active Tasks',
      value: tasksData?.items.filter((t) => t.status === DeliveryStatus.ACCEPTED || t.status === DeliveryStatus.PICKUP_PENDING || t.status === DeliveryStatus.PICKED_UP || t.status === DeliveryStatus.IN_TRANSIT).length || 0,
      icon: <UserCheck className="h-6 w-6" />,
      iconColor: '#0ea5e9',
    },
    {
      title: 'Completed',
      value: tasksData?.items.filter((t) => t.status === DeliveryStatus.DELIVERED).length || 0,
      icon: <CheckCircle className="h-6 w-6" />,
      iconColor: '#22c55e',
    },
    {
      title: 'Failed',
      value: tasksData?.items.filter((t) => t.status === DeliveryStatus.FAILED).length || 0,
      icon: <AlertTriangle className="h-6 w-6" />,
      iconColor: '#ef4444',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="page-title">Volunteer Dashboard</h1>
          <p className="page-description">View and manage your delivery tasks</p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {stats.map((stat, index) => (
          <StatCard key={index} {...stat} />
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Available Tasks */}
        <Card>
          <CardHeader
            title="Available Tasks"
            action={
              <Link to="/volunteer/tasks" className="text-sm text-primary-600 hover:underline">
                View All
              </Link>
            }
          />
          <CardBody>
            {tasksData?.items.filter((t) => t.status === DeliveryStatus.AVAILABLE).length === 0 ? (
              <EmptyState
                icon={<ClipboardList className="h-12 w-12" />}
                title="No available tasks"
                description="Check back later for new delivery tasks."
              />
            ) : (
              <div className="space-y-3">
                {tasksData.items
                  .filter((t) => t.status === DeliveryStatus.AVAILABLE)
                  .slice(0, 5)
                  .map((task) => (
                    <Link
                      key={task.id}
                      to={`/volunteer/tasks/${task.id}`}
                      className="block p-3 bg-neutral-50 rounded-lg hover:bg-neutral-100 transition-colors"
                    >
                      <div className="flex items-center justify-between">
                        <div>
                          <p className="font-medium text-neutral-900">{task.allocation_item_name}</p>
                          <p className="text-sm text-neutral-500">
                            {task.allocated_quantity} units ΓÇó {task.pickup_location_name} ΓåÆ {task.delivery_location_name}
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          <Badge variant="neutral" className={STATUS_COLORS[task.status]}>
                            {task.status.replace(/_/g, ' ')}
                          </Badge>
                          <MapPin className="h-4 w-4 text-neutral-400" />
                        </div>
                      </div>
                    </Link>
                  ))}
              </div>
            )}
          </CardBody>
        </Card>

        {/* Active Tasks */}
        <Card>
          <CardHeader
            title="My Active Tasks"
            action={
              <Link to="/volunteer/my-tasks" className="text-sm text-primary-600 hover:underline">
                View All
              </Link>
            }
          />
          <CardBody>
            {tasksData?.items.filter((t) => ['ACCEPTED', 'PICKUP_PENDING', 'PICKED_UP', 'IN_TRANSIT'].includes(t.status)).length === 0 ? (
              <EmptyState
                icon={<UserCheck className="h-12 w-12" />}
                title="No active tasks"
                description="Accept a task to see it here."
              />
            ) : (
              <div className="space-y-3">
                {tasksData.items
                  .filter((t) => ['ACCEPTED', 'PICKUP_PENDING', 'PICKED_UP', 'IN_TRANSIT'].includes(t.status))
                  .slice(0, 5)
                  .map((task) => (
                    <Link
                      key={task.id}
                      to={`/volunteer/tasks/${task.id}`}
                      className="block p-3 bg-neutral-50 rounded-lg hover:bg-neutral-100 transition-colors"
                    >
                      <div className="flex items-center justify-between">
                        <div>
                          <p className="font-medium text-neutral-900">{task.allocation_item_name}</p>
                          <p className="text-sm text-neutral-500">
                            {task.allocated_quantity} units ΓÇó {task.pickup_location_name} ΓåÆ {task.delivery_location_name}
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          <Badge variant="neutral" className={STATUS_COLORS[task.status]}>
                            {task.status.replace(/_/g, ' ')}
                          </Badge>
                          <Clock className="h-4 w-4 text-neutral-400" />
                        </div>
                      </div>
                    </Link>
                  ))}
              </div>
            )}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
