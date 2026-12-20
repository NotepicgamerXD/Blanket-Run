import { beforeEach, describe, expect, it, vi } from 'vitest';
import { apiClient } from './client';
import { authApi, donationsApi, inventoryApi, optimizationApi, requestsApi } from './endpoints';
import { useAuthStore } from '@/features/auth/store/authStore';

describe('Backend-aligned API endpoints', () => {
  beforeEach(() => {
    useAuthStore.getState().logout();
    vi.restoreAllMocks();
  });

  it('calls /auth/me and /auth/organizations', async () => {
    const getSpy = vi.spyOn(apiClient, 'get').mockResolvedValue({});
    await authApi.me();
    await authApi.listOrganizations();
    expect(getSpy).toHaveBeenNthCalledWith(1, '/auth/me');
    expect(getSpy).toHaveBeenNthCalledWith(2, '/auth/organizations');
  });

  it('sends query params for POST /donations/ and POST /inventory/batches', async () => {
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue({});
    await donationsApi.create({ donation_number: 'DON-1', title: 'Winter Blankets' });
    await inventoryApi.createBatch({
      sku: 'BLK-1',
      name: 'Wool Blanket',
      category: 'blankets',
      unit_of_measure: 'each',
      quantity_total: 20,
    });

    expect(postSpy).toHaveBeenNthCalledWith(1, '/donations/', undefined, {
      donation_number: 'DON-1',
      title: 'Winter Blankets',
    });
    expect(postSpy).toHaveBeenNthCalledWith(2, '/inventory/batches', undefined, {
      sku: 'BLK-1',
      name: 'Wool Blanket',
      category: 'blankets',
      unit_of_measure: 'each',
      quantity_total: 20,
    });
  });

  it('uses /requests/ and /optimization/runs endpoints', async () => {
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue({});
    await requestsApi.create({ request_number: 'REQ-1', title: 'Shelter Blankets' });
    await optimizationApi.createRun({ time_limit_seconds: 15, respect_priority: true });

    expect(postSpy).toHaveBeenNthCalledWith(1, '/requests/', undefined, {
      request_number: 'REQ-1',
      title: 'Shelter Blankets',
    });
    expect(postSpy).toHaveBeenNthCalledWith(2, '/optimization/runs', {
      time_limit_seconds: 15,
      respect_priority: true,
    });
  });
});
