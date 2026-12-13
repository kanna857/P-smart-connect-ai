'use client';

import { useCallback, useEffect, useState } from 'react';
import { adminApi, type BackendHealthResponse } from '@/lib/api';

interface UseSystemHealthResult {
  health: BackendHealthResponse | null;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
}

export function useSystemHealth(): UseSystemHealthResult {
  const [health, setHealth] = useState<BackendHealthResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await adminApi.getHealth();
      setHealth(data);
    } catch (err) {
      setHealth(null);
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to reach SmartConnect FastAPI backend.'
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    adminApi
      .getHealth()
      .then((data) => {
        if (!cancelled) {
          setHealth(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setHealth(null);
          setError(
            err instanceof Error
              ? err.message
              : 'Unable to reach SmartConnect FastAPI backend.'
          );
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  return { health, loading, error, refresh };
}
