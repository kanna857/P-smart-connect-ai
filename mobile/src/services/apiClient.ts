import { Platform } from 'react-native';

import { ENV } from '@/src/constants/env';
import {
  parseBackendErrorResponse,
  safeJsonParseResponse,
  sendMultipartXhr,
  type MultipartUploadErrorPayload,
} from '@/src/services/multipartUpload';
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
  onUploadProgress?: (percent: number) => void;
}

async function tryRefreshSession(): Promise<string | null> {
  const supabase = getSupabaseClient();
  if (!supabase) return null;
  const { data, error } = await supabase.auth.refreshSession();
  if (!error && data.session) {
    useAuthStore.getState().setSession(data.session);
    return data.session.access_token;
  }
  useAuthStore.getState().clearAuth();
  return null;
}

function toRecordHeaders(headers?: HeadersInit): Record<string, string> {
  if (!headers) return {};
  if (Array.isArray(headers)) {
    return Object.fromEntries(headers);
  }
  if (typeof Headers !== 'undefined' && headers instanceof Headers) {
    const out: Record<string, string> = {};
    headers.forEach((value, key) => {
      out[key] = value;
    });
    return out;
  }
  return { ...(headers as Record<string, string>) };
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const {
    timeoutMs = 8000,
    headers,
    skipAuthRetry = false,
    onUploadProgress,
    ...rest
  } = options;
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  const url = `${ENV.API_URL}${normalizedPath}`;
  const accessToken = useAuthStore.getState().session?.access_token;
  const isFormData = typeof FormData !== 'undefined' && rest.body instanceof FormData;

  // On Android & iOS, use React Native XMLHttpRequest for FormData so native file URIs
  // bypass Expo SDK 58 WinterCG fetch's `Unsupported FormDataPart implementation`.
  if (isFormData && Platform.OS !== 'web') {
    const extraHeaders = toRecordHeaders(headers);
    const method = (rest.method?.toUpperCase() || 'POST') as 'POST' | 'PUT' | 'PATCH';
    try {
      return await sendMultipartXhr<T>({
        method,
        url,
        formData: rest.body as FormData,
        accessToken,
        extraHeaders,
        timeoutMs,
        onUploadProgress,
      });
    } catch (err) {
      const parsed = err as MultipartUploadErrorPayload;
      if (parsed?.statusCode === 401 && accessToken && !skipAuthRetry) {
        const refreshed = await tryRefreshSession();
        if (refreshed) {
          return request<T>(path, { ...options, skipAuthRetry: true });
        }
      }
      throw new ApiError(
        parsed?.message ?? 'Unable to upload file to SmartConnect backend.',
        parsed?.statusCode ?? 0,
        parsed?.code ?? 'UPLOAD_ERROR',
        parsed?.details
      );
    }
  }

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);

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
      const refreshed = await tryRefreshSession();
      if (refreshed) {
        return request<T>(path, { ...options, skipAuthRetry: true });
      }
    }

    const text = await response.text();
    const payload = safeJsonParseResponse(text);

    if (!response.ok) {
      const parsedErr = parseBackendErrorResponse(response.status, text);
      throw new ApiError(
        parsedErr.message,
        parsedErr.statusCode,
        parsedErr.code,
        parsedErr.details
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
