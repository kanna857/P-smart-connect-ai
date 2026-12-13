import { ENV } from '@/src/constants/env';
import { getSupabaseClient } from '@/src/services/supabaseClient';
import { useAuthStore } from '@/src/store/useAuthStore';

export class ApiError extends Error {
  statusCode: number;
  code: string;
  details?: unknown;

  constructor(message: string, statusCode = 0, code = 'NETWORK_ERROR', details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.statusCode = statusCode;
    this.code = code;
    this.details = details;
  }
}

interface RequestOptions extends RequestInit {
  timeoutMs?: number;
  skipAuthRetry?: boolean;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { timeoutMs = 8000, headers, skipAuthRetry = false, ...rest } = options;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);

  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  const url = `${ENV.API_URL}${normalizedPath}`;
  const accessToken = useAuthStore.getState().session?.access_token;
  const isFormData = typeof FormData !== 'undefined' && rest.body instanceof FormData;

  try {
    const response = await fetch(url, {
      ...rest,
      signal: controller.signal,
      headers: {
        Accept: 'application/json',
        ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
        ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
        ...headers,
      },
    });

    if (response.status === 401 && accessToken && !skipAuthRetry) {
      const supabase = getSupabaseClient();
      if (supabase) {
        const { data, error } = await supabase.auth.refreshSession();
        if (!error && data.session) {
          useAuthStore.getState().setSession(data.session);
          return request<T>(path, { ...options, skipAuthRetry: true });
        }
      }
      useAuthStore.getState().clearAuth();
    }

    const text = await response.text();
    const payload = text ? safeJsonParse(text) : null;

    if (!response.ok) {
      const errorObj =
        payload && typeof payload === 'object' && 'error' in payload
          ? (payload as { error?: { message?: string; code?: string; details?: unknown } }).error
          : undefined;

      throw new ApiError(
        errorObj?.message ?? `Request failed with status ${response.status}`,
        response.status,
        errorObj?.code ?? `HTTP_${response.status}`,
        errorObj?.details
      );
    }

    return payload as T;
  } catch (err) {
    if (err instanceof ApiError) {
      throw err;
    }
    if (err instanceof Error && err.name === 'AbortError') {
      throw new ApiError('Request timed out while contacting the backend.', 408, 'TIMEOUT');
    }
    throw new ApiError(
      err instanceof Error ? err.message : 'Unable to reach SmartConnect backend.',
      0,
      'NETWORK_ERROR'
    );
  } finally {
    clearTimeout(timeout);
  }
}

function safeJsonParse(raw: string): unknown {
  try {
    return JSON.parse(raw);
  } catch {
    return raw;
  }
}

export const apiClient = {
  get: <T>(path: string, options?: RequestOptions) =>
    request<T>(path, { ...options, method: 'GET' }),
  post: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>(path, {
      ...options,
      method: 'POST',
      body:
        body === undefined
          ? undefined
          : typeof FormData !== 'undefined' && body instanceof FormData
            ? body
            : JSON.stringify(body),
    }),
  patch: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>(path, {
      ...options,
      method: 'PATCH',
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  delete: <T = void>(path: string, options?: RequestOptions) =>
    request<T>(path, { ...options, method: 'DELETE' }),
};
