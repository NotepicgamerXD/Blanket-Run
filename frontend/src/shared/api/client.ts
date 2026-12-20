import axios, { AxiosError, AxiosInstance, AxiosRequestConfig, InternalAxiosRequestConfig } from 'axios';
import { useAuthStore } from '@/features/auth/store/authStore';
import type { ApiErrorBody } from '@/shared/types/api';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1';

export class ApiRequestError extends Error {
  status: number;
  code: string;
  details?: Record<string, unknown>;

  constructor(status: number, message: string, code = 'API_ERROR', details?: Record<string, unknown>) {
    super(message);
    this.name = 'ApiRequestError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function generateIdempotencyKey(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2, 11)}`;
}

function cleanParams(params?: Record<string, unknown>): Record<string, unknown> | undefined {
  if (!params) return undefined;
  const cleaned: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') {
      cleaned[key] = value;
    }
  }
  return cleaned;
}

function extractErrorMessage(error: AxiosError<ApiErrorBody>): ApiRequestError {
  const status = error.response?.status ?? 0;
  const data = error.response?.data;

  if (data) {
    const message = data.message || data.detail || error.message || 'Request failed';
    const code = data.code || `HTTP_${status || 'NETWORK'}`;
    return new ApiRequestError(status, message, code, data.details);
  }

  return new ApiRequestError(status, error.message || 'Network error', 'NETWORK_ERROR');
}

class ApiClient {
  private readonly client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    this.client.interceptors.request.use((config: InternalAxiosRequestConfig) => {
      const state = useAuthStore.getState();

      if (state.accessToken) {
        config.headers.Authorization = `Bearer ${state.accessToken}`;
      }

      const orgId = state.activeOrganizationId || state.user?.organization_id;
      if (orgId) {
        config.headers['X-Organization-ID'] = orgId;
      }

      if (state.user?.user_id) {
        config.headers['X-Actor-ID'] = state.user.user_id;
      }

      const method = config.method?.toUpperCase();
      if (method && ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
        if (!config.headers['Idempotency-Key']) {
          config.headers['Idempotency-Key'] = generateIdempotencyKey();
        }
      }

      return config;
    });

    this.client.interceptors.response.use(
      (response) => response,
      (error: AxiosError<ApiErrorBody>) => {
        if (error.response?.status === 401) {
          const state = useAuthStore.getState();
          if (state.accessToken) {
            state.logout();
          }
        }
        return Promise.reject(extractErrorMessage(error));
      },
    );
  }

  async get<T>(url: string, params?: Record<string, unknown>, config?: AxiosRequestConfig): Promise<T> {
    const response = await this.client.get<T>(url, {
      ...config,
      params: cleanParams(params),
    });
    return response.data;
  }

  async post<T>(
    url: string,
    data?: unknown,
    params?: Record<string, unknown>,
    config?: AxiosRequestConfig,
  ): Promise<T> {
    const response = await this.client.post<T>(url, data ?? null, {
      ...config,
      params: cleanParams(params),
    });
    return response.data;
  }

  async patch<T>(
    url: string,
    data?: unknown,
    params?: Record<string, unknown>,
    config?: AxiosRequestConfig,
  ): Promise<T> {
    const response = await this.client.patch<T>(url, data ?? null, {
      ...config,
      params: cleanParams(params),
    });
    return response.data;
  }

  async delete<T>(url: string, params?: Record<string, unknown>, config?: AxiosRequestConfig): Promise<T> {
    const response = await this.client.delete<T>(url, {
      ...config,
      params: cleanParams(params),
    });
    return response.data;
  }
}

export const apiClient = new ApiClient();
