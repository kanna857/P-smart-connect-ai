'use client';

import React from 'react';
import Link from 'next/link';
import { Activity, BarChart3, Database, ShieldCheck, Users } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Card } from '@/components/ui/Card';
import { StatCard } from '@/components/ui/StatCard';
import { useSystemHealth } from '@/hooks/useSystemHealth';

export default function OverviewPage() {
  const { health, loading } = useSystemHealth();

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">
            Platform Overview
          </h2>
          <p className="text-sm text-slate-600">
            Phase 1 foundation across mobile, FastAPI backend, AI engine, and Supabase.
          </p>
        </div>
        <Badge
          label={
            loading
              ? 'Checking Backend...'
              : health
                ? `Backend ${health.status.toUpperCase()}`
                : 'Backend Offline'
          }
          tone={loading ? 'slate' : health ? 'success' : 'warning'}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Backend API"
          value={loading ? '...' : health ? health.status.toUpperCase() : 'Offline'}
          hint="Live check via /api/v1/health"
          icon={Activity}
        />
        <StatCard
          label="Registered Users"
          value="Phase 2"
          hint="Supabase Auth pending"
          icon={Users}
        />
        <StatCard
          label="Card Scans"
          value="Phase 2"
          hint="AI Engine contracts ready"
          icon={BarChart3}
        />
        <StatCard
          label="PostgreSQL RLS"
          value="7 Tables"
          hint="Migrations prepared"
          icon={Database}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-slate-900">
              Phase 1 Module Readiness
            </h3>
            <ShieldCheck className="h-5 w-5 text-blue-600" />
          </div>
          <ul className="mt-4 space-y-3 text-sm text-slate-600">
            <li className="flex items-center justify-between border-b border-slate-100 pb-2">
              <span>Expo Mobile Foundation (9 screens)</span>
              <Badge label="Ready" tone="success" />
            </li>
            <li className="flex items-center justify-between border-b border-slate-100 pb-2">
              <span>FastAPI Backend (/api/v1/health, /status, /config)</span>
              <Badge label="Ready" tone="success" />
            </li>
            <li className="flex items-center justify-between border-b border-slate-100 pb-2">
              <span>AI Engine Provider Contracts</span>
              <Badge label="Ready" tone="success" />
            </li>
            <li className="flex items-center justify-between">
              <span>Supabase Migrations & RLS Policies</span>
              <Badge label="Prepared" tone="blue" />
            </li>
          </ul>
        </Card>

        <Card className="bg-[#0A1628] text-white border-slate-800">
          <h3 className="text-base font-semibold text-white">
            Quick Operations Links
          </h3>
          <p className="mt-1 text-sm text-slate-300">
            Inspect placeholder administration modules prepared for Phase 2+.
          </p>
          <div className="mt-5 grid gap-3 sm:grid-cols-2">
            <Link
              href="/health"
              className="rounded-xl border border-slate-700 bg-[#0F213E] p-3.5 text-sm font-medium text-white transition hover:border-blue-500"
            >
              Inspect System Health →
            </Link>
            <Link
              href="/users"
              className="rounded-xl border border-slate-700 bg-[#0F213E] p-3.5 text-sm font-medium text-white transition hover:border-blue-500"
            >
              User Management →
            </Link>
            <Link
              href="/analytics"
              className="rounded-xl border border-slate-700 bg-[#0F213E] p-3.5 text-sm font-medium text-white transition hover:border-blue-500"
            >
              Scan Analytics →
            </Link>
            <Link
              href="/login"
              className="rounded-xl border border-slate-700 bg-[#0F213E] p-3.5 text-sm font-medium text-white transition hover:border-blue-500"
            >
              Admin Login View →
            </Link>
          </div>
        </Card>
      </div>
    </div>
  );
}
