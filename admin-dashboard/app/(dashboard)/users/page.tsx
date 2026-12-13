'use client';

import React, { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { RefreshCw, ShieldAlert, Users } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Card } from '@/components/ui/Card';
import { useAdminSession } from '@/hooks/useAdminSession';
import { adminApi, type AdminUserSummary } from '@/lib/api';

export default function UserManagementPage() {
  const { session, ready } = useAdminSession();
  const [users, setUsers] = useState<AdminUserSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [updatingId, setUpdatingId] = useState<string | null>(null);

  const loadUsers = useCallback(async (token: string) => {
    setLoading(true);
    setError(null);
    try {
      const list = await adminApi.listUsers(token);
      setUsers(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load users.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!ready || !session?.access_token) {
      return;
    }
    let cancelled = false;
    adminApi
      .listUsers(session.access_token)
      .then((list) => {
        if (!cancelled) {
          setUsers(list);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Unable to load users.');
        }
      });
    return () => {
      cancelled = true;
    };
  }, [ready, session?.access_token]);

  const handleToggleSuspend = async (user: AdminUserSummary) => {
    if (!session?.access_token) return;
    const nextStatus = user.account_status === 'active' ? 'suspended' : 'active';
    setUpdatingId(user.id);
    setError(null);
    try {
      const updated = await adminApi.updateUser(session.access_token, user.id, {
        account_status: nextStatus,
      });
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update user status.');
    } finally {
      setUpdatingId(null);
    }
  };

  const handleToggleRole = async (user: AdminUserSummary) => {
    if (!session?.access_token) return;
    const nextRole = user.role === 'admin' ? 'user' : 'admin';
    setUpdatingId(user.id);
    setError(null);
    try {
      const updated = await adminApi.updateUser(session.access_token, user.id, {
        role: nextRole,
      });
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update user role.');
    } finally {
      setUpdatingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">
            User Management
          </h2>
          <p className="text-sm text-slate-600">
            Role-protected user &amp; profile directory (`GET /api/v1/admin/users`).
          </p>
        </div>
        {session ? (
          <button
            type="button"
            onClick={() => void loadUsers(session.access_token)}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:opacity-60"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        ) : (
          <Badge label="Admin Auth Required" tone="warning" />
        )}
      </div>

      {!ready ? (
        <Card>
          <p className="text-sm text-slate-600">Checking administrator session...</p>
        </Card>
      ) : !session ? (
        <Card>
          <div className="flex flex-col items-center py-8 text-center">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-amber-50 text-amber-600">
              <ShieldAlert className="h-7 w-7" />
            </div>
            <h3 className="mt-4 text-lg font-semibold text-slate-900">
              Administrator Sign-In Required
            </h3>
            <p className="mt-2 max-w-lg text-sm text-slate-600">
              User directory endpoints require an authenticated session with{' '}
              <code>role = &apos;admin&apos;</code> in <code>public.users</code>.
            </p>
            <Link
              href="/login"
              className="mt-5 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
            >
              Go to Admin Login
            </Link>
          </div>
        </Card>
      ) : (
        <>
          {error ? (
            <Card className="border-red-200 bg-red-50">
              <p className="text-sm font-semibold text-red-900">Admin Request Failed</p>
              <p className="mt-1 text-sm text-red-700">{error}</p>
            </Card>
          ) : null}

          <Card className="overflow-x-auto p-0">
            {loading && users.length === 0 ? (
              <div className="p-6 text-sm text-slate-600">Loading users...</div>
            ) : users.length === 0 ? (
              <div className="flex flex-col items-center p-10 text-center">
                <Users className="h-8 w-8 text-slate-400" />
                <p className="mt-3 text-sm font-medium text-slate-700">
                  No users returned from backend.
                </p>
              </div>
            ) : (
              <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-6 py-3.5">User</th>
                    <th className="px-6 py-3.5">Role</th>
                    <th className="px-6 py-3.5">Status</th>
                    <th className="px-6 py-3.5">Onboarding</th>
                    <th className="px-6 py-3.5">Cards</th>
                    <th className="px-6 py-3.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {users.map((u) => (
                    <tr key={u.id}>
                      <td className="px-6 py-4">
                        <p className="font-semibold text-slate-900">
                          {u.full_name || 'Unnamed User'}
                        </p>
                        <p className="text-xs text-slate-500">{u.email || u.id}</p>
                      </td>
                      <td className="px-6 py-4">
                        <Badge
                          label={u.role}
                          tone={u.role === 'admin' ? 'blue' : 'slate'}
                        />
                      </td>
                      <td className="px-6 py-4">
                        <Badge
                          label={u.account_status}
                          tone={u.account_status === 'active' ? 'success' : 'error'}
                        />
                      </td>
                      <td className="px-6 py-4 text-xs text-slate-600">
                        {u.onboarding_completed ? 'Completed' : 'Pending'}
                      </td>
                      <td className="px-6 py-4 text-slate-700">
                        {u.business_profile_count}
                      </td>
                      <td className="px-6 py-4 text-right space-x-2">
                        <button
                          type="button"
                          disabled={updatingId === u.id}
                          onClick={() => void handleToggleRole(u)}
                          className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                        >
                          {u.role === 'admin' ? 'Demote' : 'Make Admin'}
                        </button>
                        <button
                          type="button"
                          disabled={updatingId === u.id}
                          onClick={() => void handleToggleSuspend(u)}
                          className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                        >
                          {u.account_status === 'active' ? 'Suspend' : 'Activate'}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
