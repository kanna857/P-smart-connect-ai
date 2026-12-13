'use client';

import { createClient, type SupabaseClient } from '@supabase/supabase-js';

const SUPABASE_URL = (process.env.NEXT_PUBLIC_SUPABASE_URL ?? '').trim();
const SUPABASE_ANON_KEY = (process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY ?? '').trim();

export function isAdminSupabaseConfigured(): boolean {
  return (
    Boolean(SUPABASE_URL) &&
    !SUPABASE_URL.includes('your-project-id') &&
    Boolean(SUPABASE_ANON_KEY) &&
    !SUPABASE_ANON_KEY.includes('placeholder')
  );
}

let cached: SupabaseClient | null = null;

export function getAdminSupabaseClient(): SupabaseClient | null {
  if (!isAdminSupabaseConfigured()) {
    return null;
  }
  if (!cached) {
    cached = createClient(SUPABASE_URL, SUPABASE_ANON_KEY);
  }
  return cached;
}
