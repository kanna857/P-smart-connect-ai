'use client';

import { useCallback, useEffect, useState } from 'react';
import type { Session } from '@supabase/supabase-js';
import { getAdminSupabaseClient } from '@/lib/supabaseClient';

export function useAdminSession() {
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState<boolean>(() => getAdminSupabaseClient() === null);

  useEffect(() => {
    const supabase = getAdminSupabaseClient();
    if (!supabase) {
      return;
    }

    let mounted = true;
    supabase.auth.getSession().then(({ data }) => {
      if (mounted) {
        setSession(data.session ?? null);
        setReady(true);
      }
    });

    const { data: sub } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      if (mounted) {
        setSession(nextSession ?? null);
        setReady(true);
      }
    });

    return () => {
      mounted = false;
      sub.subscription.unsubscribe();
    };
  }, []);

  const signOut = useCallback(async () => {
    const supabase = getAdminSupabaseClient();
    if (supabase) {
      await supabase.auth.signOut();
    }
    setSession(null);
  }, []);

  return { session, ready, signOut };
}
