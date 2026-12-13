import { apiClient } from '@/src/services/apiClient';
import type {
  BackendHealthResponse,
  BackendStatusResponse,
  PublicConfigResponse,
} from '@/src/types/api';

export const systemService = {
  getHealth: () => apiClient.get<BackendHealthResponse>('/health'),
  getStatus: () => apiClient.get<BackendStatusResponse>('/status'),
  getConfig: () => apiClient.get<PublicConfigResponse>('/config'),
};
