import { Platform } from 'react-native';

/**
 * Public client-safe environment configuration for SmartConnect AI Mobile.
 * Server-side secrets (such as SUPABASE_SERVICE_ROLE_KEY) must NEVER exist here.
 */
const DEFAULT_LOCAL_API = Platform.select({
  android: 'http://10.0.2.2:8000/api/v1',
  default: 'http://localhost:8000/api/v1',
});

export const ENV = {
  APP_NAME: process.env.EXPO_PUBLIC_APP_NAME ?? 'SmartConnect AI',
  APP_ENV: process.env.EXPO_PUBLIC_APP_ENV ?? 'development',
  API_URL: (process.env.EXPO_PUBLIC_API_URL ?? DEFAULT_LOCAL_API).replace(/\/+$/, ''),
  SUPABASE_URL: process.env.EXPO_PUBLIC_SUPABASE_URL ?? '',
  SUPABASE_ANON_KEY: process.env.EXPO_PUBLIC_SUPABASE_ANON_KEY ?? '',
} as const;

export const isSupabaseConfigured = (): boolean => {
  return (
    Boolean(ENV.SUPABASE_URL) &&
    !ENV.SUPABASE_URL.includes('your-project-id') &&
    Boolean(ENV.SUPABASE_ANON_KEY) &&
    !ENV.SUPABASE_ANON_KEY.includes('placeholder')
  );
};
