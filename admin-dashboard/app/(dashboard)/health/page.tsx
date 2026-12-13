'use client';

import React from 'react';
import { RefreshCw } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Card } from '@/components/ui/Card';
import { useSystemHealth } from '@/hooks/useSystemHealth';
import { ADMIN_ENV } from '@/lib/api';

export default function SystemHealthPage() {
  const { health, loading, error, refresh } = useSystemHealth();

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">
            System Health
          </h2>
          <p className="text-sm text-slate-600">
            Live probe target: <code className="text-xs">{ADMIN_ENV.API_URL}/health</code>
          </p>
        </div>
        <button
          type="button"
          onClick={() => void refresh()}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:opacity-60"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh Check
        </button>
      </div>

      {error ? (
        <Card className="border-amber-200 bg-amber-50">
          <p className="text-sm font-semibold text-amber-900">
            FastAPI Backend Unreachable
          </p>
          <p className="mt-1 text-sm text-amber-800">{error}</p>
        </Card>
      ) : null}

      {health ? (
        <div className="grid gap-4 md:grid-cols-3">
          {Object.entries(health.checks).map(([key, check]) => (
            <Card key={key}>
              <div className="flex items-center justify-between">
                <p className="text-sm font-semibold capitalize text-slate-900">
                  {key.replace('_', ' ')}
                </p>
                <Badge
                  label={check.status}
                  tone={
                    check.status === 'ok' || check.status === 'connected'
                      ? 'success'
                      : check.status === 'error'
                        ? 'error'
                        : 'warning'
                  }
                />
              </div>
              <p className="mt-3 text-sm text-slate-600">{check.detail}</p>
              <p className="mt-2 text-xs text-slate-400">
                Configured: {check.configured ? 'Yes' : 'No'}
              </p>
            </Card>
          ))}
        </div>
      ) : null}
    </div>
  );
}
