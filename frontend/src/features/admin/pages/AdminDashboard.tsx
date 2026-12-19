// Admin Dashboard Page

import { Link } from 'react-router-dom';
import { Building, Users, MapPin, BarChart, Shield, FileText } from 'lucide-react';
import { Card, CardHeader, CardBody, StatCard } from '@/shared/components';
import { useApiQuery } from '@/shared/hooks/useApi';
import { analyticsApi } from '@/shared/api';

export function AdminDashboard() {
  const { data: overview } = useApiQuery(
    ['admin', 'overview'],
    () => analyticsApi.getOverview()
  );

  const stats = [
    {
      title: 'Total Donations',
      value: overview?.total_donations || 0,
      icon: <FileText className="h-6 w-6" />,
      iconColor: '#0ea5e9',
    },
    {
      title: 'Verified Quantity',
      value: overview?.total_verified_quantity || 0,
      icon: <Building className="h-6 w-6" />,
      iconColor: '#22c55e',
    },
    {
      title: 'Active Requests',
      value: overview?.total_requests || 0,
      icon: <Users className="h-6 w-6" />,
      iconColor: '#f59e0b',
    },
    {
      title: 'In Transit',
      value: overview?.in_transit_deliveries || 0,
      icon: <MapPin className="h-6 w-6" />,
      iconColor: '#ef4444',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="page-title">Admin Dashboard</h1>
          <p className="page-description">Platform-wide overview and management</p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {stats.map((stat, index) => (
          <StatCard key={index} {...stat} />
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader
            title="Organization Management"
            action={
              <Link to="/admin/organization" className="text-sm text-primary-600 hover:underline">
                Manage
              </Link>
            }
          />
          <CardBody>
            <div className="space-y-3">
              <Link to="/admin/organization" className="block p-3 bg-neutral-50 rounded-lg hover:bg-neutral-100 transition-colors flex items-center gap-3">
                <Building className="h-8 w-8 text-primary-600" />
                <div>
                  <p className="font-medium text-neutral-900">Organization Settings</p>
                  <p className="text-sm text-neutral-500">Manage organization details</p>
                </div>
              </Link>
              <Link to="/admin/members" className="block p-3 bg-neutral-50 rounded-lg hover:bg-neutral-100 transition-colors flex items-center gap-3">
                <Users className="h-8 w-8 text-primary-600" />
                <div>
                  <p className="font-medium text-neutral-900">Member Management</p>
                  <p className="text-sm text-neutral-500">Manage members and roles</p>
                </div>
              </Link>
              <Link to="/admin/locations" className="block p-3 bg-neutral-50 rounded-lg hover:bg-neutral-100 transition-colors flex items-center gap-3">
                <MapPin className="h-8 w-8 text-primary-600" />
                <div>
                  <p className="font-medium text-neutral-900">Locations</p>
                  <p className="text-sm text-neutral-500">Manage collection centres and shelters</p>
                </div>
              </Link>
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title="Analytics"
            action={
              <Link to="/admin/analytics" className="text-sm text-primary-600 hover:underline">
                View Reports
              </Link>
            }
          />
          <CardBody>
            <div className="space-y-3">
              <Link to="/admin/analytics" className="block p-3 bg-neutral-50 rounded-lg hover:bg-neutral-100 transition-colors flex items-center gap-3">
                <BarChart className="h-8 w-8 text-primary-600" />
                <div>
                  <p className="font-medium text-neutral-900">Inventory Analytics</p>
                  <p className="text-sm text-neutral-500">Stock levels and movement trends</p>
                </div>
              </Link>
              <Link to="/admin/analytics" className="block p-3 bg-neutral-50 rounded-lg hover:bg-neutral-100 transition-colors flex items-center gap-3">
                <FileText className="h-8 w-8 text-primary-600" />
                <div>
                  <p className="font-medium text-neutral-900">Request Analytics</p>
                  <p className="text-sm text-neutral-500">Fulfillment rates and trends</p>
                </div>
              </Link>
              <Link to="/admin/analytics" className="block p-3 bg-neutral-50 rounded-lg hover:bg-neutral-100 transition-colors flex items-center gap-3">
                <Shield className="h-8 w-8 text-primary-600" />
                <div>
                  <p className="font-medium text-neutral-900">Delivery Analytics</p>
                  <p className="text-sm text-neutral-500">Performance and failure analysis</p>
                </div>
              </Link>
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Quick Actions" />
          <CardBody>
            <div className="space-y-2">
              <button className="btn btn-outline w-full justify-start">
                <PlusCircle className="h-4 w-4" />
                Create Organization
              </button>
              <button className="btn btn-outline w-full justify-start">
                <Users className="h-4 w-4" />
                Invite Member
              </button>
              <button className="btn btn-outline w-full justify-start">
                <MapPin className="h-4 w-4" />
                Add Location
              </button>
              <button className="btn btn-outline w-full justify-start">
                <BarChart className="h-4 w-4" />
                Generate Report
              </button>
            </div>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}

import { PlusCircle } from 'lucide-react';
