import { useQuery } from '@tanstack/react-query';

import { systemService } from '@/src/services/systemService';

export function useBackendHealth() {
  return useQuery({
    queryKey: ['backend', 'health'],
    queryFn: systemService.getHealth,
    retry: 1,
    staleTime: 15_000,
  });
}

export function useBackendStatus() {
  return useQuery({
    queryKey: ['backend', 'status'],
    queryFn: systemService.getStatus,
    retry: 1,
    staleTime: 30_000,
  });
}
