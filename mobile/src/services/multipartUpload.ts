/**
 * React Native compatible multipart FormData uploader built on XMLHttpRequest.
 *
 * Why XMLHttpRequest instead of global fetch on native platforms:
 * Expo SDK 58 replaces global `fetch` with Expo WinterCG fetch (`convertFormDataAsync`),
 * which intentionally throws `Unsupported FormDataPart implementation` when given React Native's
 * `{ uri, name, type }` file descriptors. React Native's `XMLHttpRequest` delegates directly to
 * `RCTNetworking` (OkHttp / NSURLSession), natively streaming `file://` and `content://` URIs
 * without loading entire files into JS Blobs and with genuine upload progress reporting.
 */

export interface NativeFilePart {
  uri: string;
  name: string;
  type: 'image/jpeg' | 'image/png' | 'image/webp';
}

export interface MultipartUploadErrorPayload {
  statusCode: number;
  code: string;
  message: string;
  details?: unknown;
}

export interface XhrLike {
  timeout: number;
  status: number;
  responseText: string;
  upload?: {
    onprogress: ((event: { lengthComputable?: boolean; loaded: number; total: number }) => void) | null;
  };
  onload: (() => void) | null;
  onerror: (() => void) | null;
  ontimeout: (() => void) | null;
  onabort: (() => void) | null;
  open: (method: string, url: string) => void;
  setRequestHeader: (header: string, value: string) => void;
  send: (body: FormData) => void;
}

export function normalizeUploadUri(rawUri: string): string {
  const trimmed = rawUri.trim();
  if (trimmed.startsWith('/')) {
    return `file://${trimmed}`;
  }
  return trimmed;
}

export function buildNativeFilePart(params: {
  uri: string;
  fileName?: string | null;
  mimeType: 'image/jpeg' | 'image/png' | 'image/webp';
  fallbackBaseName?: string;
}): NativeFilePart {
  const ext =
    params.mimeType === 'image/png'
      ? 'png'
      : params.mimeType === 'image/webp'
        ? 'webp'
        : 'jpg';
  const base = (params.fileName ?? '').trim() || `${params.fallbackBaseName || 'upload'}.${ext}`;
  const hasMatchingExt = /\.(jpe?g|png|webp)$/i.test(base);
  const normalizedName = hasMatchingExt ? base : `${base}.${ext}`;

  return {
    uri: normalizeUploadUri(params.uri),
    name: normalizedName,
    type: params.mimeType,
  };
}

export function safeJsonParseResponse(raw: string): unknown {
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return raw;
  }
}

export function parseBackendErrorResponse(
  status: number,
  rawText: string
): MultipartUploadErrorPayload {
  const payload = safeJsonParseResponse(rawText);
  const errorObj =
    payload && typeof payload === 'object' && 'error' in payload
      ? (payload as { error?: { message?: string; code?: string; details?: unknown } }).error
      : undefined;

  return {
    statusCode: status,
    code: errorObj?.code ?? `HTTP_${status}`,
    message: errorObj?.message ?? `Request failed with status ${status}`,
    details: errorObj?.details,
  };
}

export function sendMultipartXhr<T>(params: {
  method: 'POST' | 'PUT' | 'PATCH';
  url: string;
  formData: FormData;
  accessToken?: string | null;
  extraHeaders?: Record<string, string>;
  timeoutMs?: number;
  onUploadProgress?: (percent: number) => void;
  createXhr?: () => XhrLike;
}): Promise<T> {
  const {
    method,
    url,
    formData,
    accessToken,
    extraHeaders,
    timeoutMs = 35_000,
    onUploadProgress,
    createXhr = () => new XMLHttpRequest() as unknown as XhrLike,
  } = params;

  return new Promise<T>((resolve, reject) => {
    const xhr = createXhr();
    xhr.open(method, url);
    xhr.timeout = timeoutMs;
    xhr.setRequestHeader('Accept', 'application/json');

    if (accessToken) {
      xhr.setRequestHeader('Authorization', `Bearer ${accessToken}`);
    }

    // Do NOT set Content-Type on FormData; native RCTNetworking sets the exact multipart boundary.
    if (extraHeaders) {
      for (const [k, v] of Object.entries(extraHeaders)) {
        if (k.toLowerCase() === 'content-type') continue;
        xhr.setRequestHeader(k, v);
      }
    }

    if (xhr.upload && onUploadProgress) {
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && event.total > 0) {
          const pct = Math.max(0, Math.min(100, Math.round((event.loaded / event.total) * 100)));
          onUploadProgress(pct);
        }
      };
    }

    xhr.onload = () => {
      const status = xhr.status || 0;
      const rawText = xhr.responseText || '';
      if (status >= 200 && status < 300) {
        onUploadProgress?.(100);
        resolve(safeJsonParseResponse(rawText) as T);
        return;
      }
      reject(parseBackendErrorResponse(status, rawText));
    };

    xhr.onerror = () => {
      reject({
        statusCode: 0,
        code: 'NETWORK_ERROR',
        message: 'Network error while uploading image. Check Wi-Fi connection to the backend server.',
      } satisfies MultipartUploadErrorPayload);
    };

    xhr.ontimeout = () => {
      reject({
        statusCode: 408,
        code: 'TIMEOUT',
        message: 'Upload timed out while contacting the backend. You can retry.',
      } satisfies MultipartUploadErrorPayload);
    };

    xhr.onabort = () => {
      reject({
        statusCode: 0,
        code: 'UPLOAD_ABORTED',
        message: 'Upload was cancelled.',
      } satisfies MultipartUploadErrorPayload);
    };

    xhr.send(formData);
  });
}
