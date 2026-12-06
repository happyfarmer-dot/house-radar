import type {
  Listing,
  ListingDetailResponse,
  ListingFilterParams,
  PushNotification,
  SearchResponse,
  SystemStats,
  TabType,
  WatchRule,
} from './types';

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(options?.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json();
}

export const api = {
  searchListings: (params: ListingFilterParams) =>
    request<SearchResponse>('/api/listings/search', {
      method: 'POST',
      body: JSON.stringify(params),
    }),

  getListingDetail: (id: number) =>
    request<ListingDetailResponse>(`/api/listings/${id}`),

  getStats: () => request<SystemStats>('/api/stats'),

  getFavorites: () => request<{ items: Listing[]; total: number }>('/api/favorites'),

  addFavorite: (id: number, note = '') =>
    request<{ ok: boolean }>(`/api/favorites/${id}`, {
      method: 'POST',
      body: JSON.stringify({ note }),
    }),

  removeFavorite: (id: number) =>
    request<{ ok: boolean }>(`/api/favorites/${id}`, { method: 'DELETE' }),

  getWatchRules: () => request<{ items: WatchRule[] }>('/api/watch-rules'),

  createWatchRule: (payload: {
    name: string;
    tab: TabType;
    filters: Partial<ListingFilterParams>;
    is_enabled?: boolean;
    sound_enabled?: boolean;
    browser_notify?: boolean;
  }) =>
    request<{ id: number; matched_notifications: number }>('/api/watch-rules', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateWatchRule: (
    id: number,
    payload: Partial<{
      name: string;
      filters: Partial<ListingFilterParams>;
      is_enabled: boolean;
      sound_enabled: boolean;
      browser_notify: boolean;
    }>
  ) =>
    request<{ ok: boolean }>(`/api/watch-rules/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteWatchRule: (id: number) =>
    request<{ ok: boolean }>(`/api/watch-rules/${id}`, { method: 'DELETE' }),

  getNotifications: () =>
    request<{ items: PushNotification[]; unread_count: number }>('/api/notifications'),

  markNotificationRead: (id: number) =>
    request<{ ok: boolean }>(`/api/notifications/${id}/read`, { method: 'POST' }),

  markAllNotificationsRead: () =>
    request<{ ok: boolean }>('/api/notifications/read-all', { method: 'POST' }),

  clearNotifications: () =>
    request<{ ok: boolean }>('/api/notifications', { method: 'DELETE' }),

  simulateEvent: (payload: {
    event_type: 'new_bargain' | 'price_drop' | 'next_round' | 'new_foreclosure';
    city?: string;
    target_below_wan?: number;
  }) =>
    request<{
      listing_id: number;
      action: string;
      new_price_wan: number;
      notifications_triggered: number;
      notifications: PushNotification[];
    }>('/api/simulate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  uploadLvrCsv: async (file: File, defaultCity: string) => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('default_city', defaultCity);
    const res = await fetch('/api/import/lvr-csv', { method: 'POST', body: fd });
    if (!res.ok) throw new Error(await res.text());
    return res.json() as Promise<{
      imported_records: number;
      skipped_records: number;
      recalculated_listings: number;
      notifications_triggered: number;
    }>;
  },

  ingestWebhook: (listingsJson: unknown) =>
    request<{ processed: number; notifications_triggered: number }>('/api/import/webhook', {
      method: 'POST',
      body: JSON.stringify(listingsJson),
    }),
};
