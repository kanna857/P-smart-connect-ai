'use client';

import React from 'react';
import Link from 'next/link';
import { LogOut, Menu } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { useAdminSession } from '@/hooks/useAdminSession';

interface HeaderProps {
  onMenuClick: () => void;
}

export function Header({ onMenuClick }: HeaderProps) {
  const { session, signOut } = useAdminSession();

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-6 lg:px-8">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onMenuClick}
          className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 lg:hidden"
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div>
          <h1 className="text-sm font-semibold text-slate-900 sm:text-base">
            Operations Portal
          </h1>
          <p className="hidden text-xs text-slate-500 sm:block">
            Your Contacts. One Scan Away.
          </p>
        </div>
      </div>

      <div className="flex items-center gap-3">
        {session ? (
          <>
            <Badge label={session.user.email ?? 'Admin'} tone="success" />
            <button
              type="button"
              onClick={() => void signOut()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign Out
            </button>
          </>
        ) : (
          <Link
            href="/login"
            className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
          >
            Admin Sign In
          </Link>
        )}
      </div>
    </header>
  );
}
