import React from 'react';
import { BarChart3 } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Card } from '@/components/ui/Card';

export default function AnalyticsPlaceholderPage() {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">
            Scan Analytics
          </h2>
          <p className="text-sm text-slate-600">
            OCR throughput, confidence distributions, and provider telemetry.
          </p>
        </div>
        <Badge label="Phase 2+ Module" tone="blue" />
      </div>

      <Card>
        <div className="flex flex-col items-center py-10 text-center">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
            <BarChart3 className="h-7 w-7" />
          </div>
          <h3 className="mt-4 text-lg font-semibold text-slate-900">
            Scan Telemetry Placeholder
          </h3>
          <p className="mt-2 max-w-lg text-sm text-slate-600">
            Once `scanned_cards` and `scan_history` events begin flowing through the
            FastAPI backend and AI Engine, aggregate scan volume and confidence metrics
            will render here without exposing private contact fields.
          </p>
        </div>
      </Card>
    </div>
  );
}
