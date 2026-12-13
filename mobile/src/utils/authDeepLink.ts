import { getSupabaseClient } from '@/src/services/supabaseClient';
import { useAuthStore } from '@/src/store/useAuthStore';

export type DeepLinkOutcome = 'recovery' | 'verified' | 'none';

function parseUrlParams(url: string): Record<string, string> {
  const result: Record<string, string> = {};
  const queryAndHash = url.split(/[?#]/).slice(1).join('&');
  if (!queryAndHash) return result;

  for (const pair of queryAndHash.split('&')) {
    const eqIndex = pair.indexOf('=');
    if (eqIndex <= 0) continue;
    const key = decodeURIComponent(pair.slice(0, eqIndex));
    const val = decodeURIComponent(pair.slice(eqIndex + 1));
    result[key] = val;
  }
  return result;
}

export async function handleSupabaseAuthUrl(url: string | null): Promise<DeepLinkOutcome> {
  if (!url) return 'none';
  const supabase = getSupabaseClient();
  if (!supabase) return 'none';

  const params = parseUrlParams(url);
  if (params.code) {
    const { data, error } = await supabase.auth.exchangeCodeForSession(params.code);
    if (!error && data.session) {
      useAuthStore.getState().setSession(data.session);
      return params.type === 'recovery' ? 'recovery' : 'verified';
    }
  }

  if (params.access_token && params.refresh_token) {
    const { data, error } = await supabase.auth.setSession({
      access_token: params.access_token,
      refresh_token: params.refresh_token,
    });
    if (!error && data.session) {
      useAuthStore.getState().setSession(data.session);
      return params.type === 'recovery' ? 'recovery' : 'verified';
    }
  }

  return 'none';
}
