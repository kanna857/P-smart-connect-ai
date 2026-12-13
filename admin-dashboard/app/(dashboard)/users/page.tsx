import React from 'react';
import { Users } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Card } from '@/components/ui/Card';

export default function UsersPlaceholderPage() {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">
            User Management
          </h2>
          <p className="text-sm text-slate-600">
            Account directory and role administration placeholder.
          </p>
        </div>
        <Badge label="Phase 2 Module" tone="blue" />
      </div>

      <Card>
        <div className="flex flex-col items-center py-10 text-center">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
            <Users className="h-7 w-7" />
          </div>
          <h3 className="mt-4 text-lg font-semibold text-slate-900">
            No Live User Directory Connected Yet
          </h3>
          <p className="mt-2 max-w-lg text-sm text-slate-600">
            User accounts (`public.users` & `public.user_profiles`) will appear here once
            Supabase Auth and admin RBAC endpoints are enabled in Phase 2. Private
            contact records remain strictly isolated by Row Level Security.
          </p>
        </div>
      </Card>
    </div>
  );
}
