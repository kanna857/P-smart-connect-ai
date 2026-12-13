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

export interface PublicConfigResponse {
  app_name: string;
  app_version: string;
  environment: string;
  api_v1_prefix: string;
  integrations: Record<string, boolean>;
  features: Record<string, unknown>;
}
