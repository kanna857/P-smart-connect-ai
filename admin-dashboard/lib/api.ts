export const ADMIN_ENV = {
  API_URL: (process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000/api/v1').replace(/\/+$/, ''),
  APP_URL: process.env.NEXT_PUBLIC_APP_URL ?? 'http://localhost:3000',
  SUPABASE_URL: process.env.NEXT_PUBLIC_SUPABASE_URL ?? '',
} as const;

export interface DependencyCheck {
  configured: boolean;
  status: string;
  detail: string;
}

export interface BackendHealthResponse {
  status: 'healthy' | 'degraded';
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  uptime_seconds: number;
  checks: Record<string, DependencyCheck>;
}

export interface BackendStatusResponse {
  service: string;
  version: string;
  environment: string;
  phase: string;
  python_version: string;
  ready: boolean;
  capabilities: Record<string, boolean>;
}

export interface AdminUserSummary {
  id: string;
  email: string | null;
  role: 'user' | 'admin';
  account_status: 'active' | 'suspended' | 'deleted';
  full_name: string | null;
  onboarding_completed: boolean;
  business_profile_count: number;
  created_at: string;
  updated_at: string;
}

export interface AdminOverviewResponse {
  total_users: number;
  active_users: number;
  total_business_profiles: number;
  public_business_profiles: number;
}

async function fetchJson<T>(
  path: string,
  options: { method?: string; token?: string; body?: unknown } = {}
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 6000);

  try {
    const response = await fetch(`${ADMIN_ENV.API_URL}${path}`, {
      method: options.method ?? 'GET',
      signal: controller.signal,
      headers: {
        Accept: 'application/json',
        ...(options.body ? { 'Content-Type': 'application/json' } : {}),
        ...(options.token ? { Authorization: `Bearer ${options.token}` } : {}),
      },
      body: options.body ? JSON.stringify(options.body) : undefined,
      cache: 'no-store',
    });

    const text = await response.text();
    const parsed = text ? safeParse(text) : null;

    if (!response.ok) {
      const errMsg =
        parsed && typeof parsed === 'object' && 'error' in parsed
          ? (parsed as { error?: { message?: string } }).error?.message
          : undefined;
      throw new Error(errMsg ?? `Backend responded with HTTP ${response.status}`);
    }
    return parsed as T;
  } finally {
    clearTimeout(timer);
  }
}

function safeParse(raw: string): unknown {
  try {
    return JSON.parse(raw);
  } catch {
    return raw;
  }
}

export const adminApi = {
  getHealth: () => fetchJson<BackendHealthResponse>('/health'),
  getStatus: () => fetchJson<BackendStatusResponse>('/status'),
  getOverview: (token: string) =>
    fetchJson<AdminOverviewResponse>('/admin/overview', { token }),
  listUsers: (token: string) =>
    fetchJson<AdminUserSummary[]>('/admin/users', { token }),
  updateUser: (
    token: string,
    userId: string,
    payload: { role?: 'user' | 'admin'; account_status?: 'active' | 'suspended' | 'deleted' }
  ) =>
    fetchJson<AdminUserSummary>(`/admin/users/${userId}`, {
      method: 'PATCH',
      token,
      body: payload,
    }),
};
