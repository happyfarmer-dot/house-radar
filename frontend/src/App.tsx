import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Download, Flame, Loader2, Sparkles, TrendingDown } from 'lucide-react';
import { api, IS_STATIC_MODE } from './api';
import { staticEngine } from './staticEngine';
import { BargainFilterBar } from './components/BargainFilterBar';
import { DataPipelineModal } from './components/DataPipelineModal';
import { FavoritesView } from './components/FavoritesView';
import { FilterBar } from './components/FilterBar';
import { Header } from './components/Header';
import { ListingCard } from './components/ListingCard';
import { ListingDetailModal } from './components/ListingDetailModal';
import { NotificationCenter, NotificationToasts } from './components/NotificationCenter';
import { RadarModal } from './components/RadarModal';
import { createDefaultFilters } from './constants';
import type {
  Listing,
  ListingFilterParams,
  PushNotification,
  SearchResponse,
  SystemStats,
  TabType,
  ViewMode,
  WatchRule,
} from './types';
import { playAlertChime, sendBrowserNotification } from './utils/sound';

export function App() {
  const [activeTab, setActiveTab] = useState<TabType>('market');
  const [viewMode, setViewMode] = useState<ViewMode>('search');

  // Independent filter state per tab so Market & Foreclosure never mix!
  const [marketFilters, setMarketFilters] = useState<ListingFilterParams>(() => createDefaultFilters('market'));
  const [foreclosureFilters, setForeclosureFilters] = useState<ListingFilterParams>(() => createDefaultFilters('foreclosure'));

  const currentFilters = activeTab === 'market' ? marketFilters : foreclosureFilters;
  const setCurrentFilters = (updater: (prev: ListingFilterParams) => ListingFilterParams) => {
    if (activeTab === 'market') setMarketFilters(updater);
    else setForeclosureFilters(updater);
  };

  const [searchResult, setSearchResult] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [stats, setStats] = useState<SystemStats | null>(null);
  const [favorites, setFavorites] = useState<Listing[]>([]);
  const [watchRules, setWatchRules] = useState<WatchRule[]>([]);
  const [notifications, setNotifications] = useState<PushNotification[]>([]);
  const [toasts, setToasts] = useState<PushNotification[]>([]);

  // Modals & Drawers
  const [selectedListingId, setSelectedListingId] = useState<number | null>(null);
  const [radarOpen, setRadarOpen] = useState(false);
  const [radarCreateMode, setRadarCreateMode] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [pipelineOpen, setPipelineOpen] = useState(false);

  // Realtime SSE & Audio
  const [sseConnected, setSseConnected] = useState(false);
  const [globalMuted, setGlobalMuted] = useState(false);
  const globalMutedRef = useRef(globalMuted);
  globalMutedRef.current = globalMuted;

  const fetchMeta = useCallback(async () => {
    try {
      const [s, r, n, f] = await Promise.all([
        api.getStats(),
        api.getWatchRules(),
        api.getNotifications(),
        api.getFavorites(),
      ]);
      setStats(s);
      setWatchRules(r.items);
      setNotifications(n.items);
      setFavorites(f.items);
    } catch (err) {
      console.error('Meta fetch failed:', err);
    }
  }, []);

  const executeSearch = useCallback(async (params: ListingFilterParams) => {
    setLoading(true);
    try {
      const res = await api.searchListings(params);
      setSearchResult(res);
    } catch (err) {
      console.error('Search failed:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  // Debounced search when filters change
  useEffect(() => {
    const timer = setTimeout(() => {
      executeSearch(currentFilters);
    }, 120);
    return () => clearTimeout(timer);
  }, [currentFilters, executeSearch]);

  useEffect(() => {
    fetchMeta();
  }, [fetchMeta]);

  // Real-time SSE (or Static Mode in-browser) Push Notification Listener
  useEffect(() => {
    const handleIncoming = (notif: PushNotification) => {
      setNotifications((prev) => [notif, ...prev.filter((x) => x.id !== notif.id)]);
      setToasts((prev) => [notif, ...prev].slice(0, 3));
      setStats((prev) =>
        prev
          ? { ...prev, unread_notifications_count: prev.unread_notifications_count + 1 }
          : prev
      );
      if (!globalMutedRef.current && notif.sound_enabled !== false) {
        playAlertChime();
      }
      if (notif.browser_notify !== false) {
        sendBrowserNotification(notif.title, notif.message, () => {
          setSelectedListingId(notif.listing_id);
        });
      }
      setTimeout(() => {
        setToasts((prev) => prev.filter((x) => x.id !== notif.id));
      }, 8000);
    };

    if (IS_STATIC_MODE) {
      setSseConnected(true);
      return staticEngine.subscribeNotifications(handleIncoming);
    }

    const es = new EventSource('/api/events/stream');
    es.onopen = () => setSseConnected(true);
    es.onerror = () => setSseConnected(false);
    es.onmessage = (ev) => {
      try {
        const parsed = JSON.parse(ev.data);
        if (parsed.event === 'connected') {
          setSseConnected(true);
        } else if (parsed.event === 'notification') {
          handleIncoming(parsed.data as PushNotification);
        }
      } catch {
        // ignore heartbeat or non-JSON
      }
    };
    return () => es.close();
  }, []);

  const handleFilterChange = (patch: Partial<ListingFilterParams>) => {
    setCurrentFilters((prev) => ({ ...prev, ...patch, page: 1 }));
  };

  const handleResetFilters = () => {
    setCurrentFilters(() => createDefaultFilters(activeTab));
  };

  const handleToggleFavorite = async (listing: Listing, e?: React.MouseEvent) => {
    if (e) e.stopPropagation();
    try {
      if (listing.is_favorite) {
        await api.removeFavorite(listing.id);
      } else {
        await api.addFavorite(listing.id);
      }
      // Optimistically update search list
      setSearchResult((prev) =>
        prev
          ? {
              ...prev,
              items: prev.items.map((item) =>
                item.id === listing.id ? { ...item, is_favorite: !listing.is_favorite } : item
              ),
            }
          : prev
      );
      fetchMeta();
    } catch (err) {
      console.error(err);
    }
  };

  const handleSelectFromNotification = async (listingId: number, notifId: number) => {
    setSelectedListingId(listingId);
    try {
      await api.markNotificationRead(notifId);
      setNotifications((prev) => prev.map((n) => (n.id === notifId ? { ...n, is_read: true } : n)));
      fetchMeta();
    } catch {
      // ignore
    }
  };

  const handleApplyRule = (rule: WatchRule) => {
    setViewMode('search');
    setActiveTab(rule.tab);
    const merged = { ...createDefaultFilters(rule.tab), ...rule.filters, tab: rule.tab, page: 1 };
    if (rule.tab === 'market') setMarketFilters(merged);
    else setForeclosureFilters(merged);
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <Header
        activeTab={activeTab}
        viewMode={viewMode}
        keyword={currentFilters.keyword || ''}
        stats={stats}
        sseConnected={sseConnected}
        onTabChange={(t) => setActiveTab(t)}
        onViewModeChange={setViewMode}
        onKeywordChange={(kw) => handleFilterChange({ keyword: kw })}
        onOpenRadar={() => {
          setRadarCreateMode(false);
          setRadarOpen(true);
        }}
        onOpenNotifications={() => setNotifOpen(true)}
        onOpenPipeline={() => setPipelineOpen(true)}
      />

      <main className="flex-1 max-w-7xl w-full mx-auto px-3 sm:px-6 py-4 space-y-4">
        {viewMode === 'favorites' ? (
          <FavoritesView
            favorites={favorites}
            onBack={() => setViewMode('search')}
            onSelect={(id) => setSelectedListingId(id)}
            onRemove={(listing) => handleToggleFavorite(listing)}
          />
        ) : (
          <>
            {/* 1. Prominent Below-Market Bargain Filter Strip */}
            <BargainFilterBar
              filters={currentFilters}
              onChange={handleFilterChange}
              onSaveAsRadar={() => {
                setRadarCreateMode(true);
                setRadarOpen(true);
              }}
            />

            {/* 2. 591-Style / Foreclosure Filter Bar */}
            <FilterBar
              filters={currentFilters}
              totalCount={searchResult?.total ?? 0}
              onChange={handleFilterChange}
              onReset={handleResetFilters}
            />

            {/* 3. Live Market Insight Summary Bar */}
            {searchResult && (
              <div className="flex flex-wrap items-center justify-between gap-2 px-1 text-xs sm:text-sm text-slate-600">
                <div className="flex flex-wrap items-center gap-3">
                  <span>
                    共找到 <strong className="text-slate-900 font-bold">{searchResult.total}</strong> 筆
                    {activeTab === 'foreclosure' ? '法拍屋' : '中古／新成屋'}
                  </span>
                  {searchResult.summary.bargain_5w_count > 0 && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 font-medium text-xs">
                      <TrendingDown className="w-3.5 h-3.5" />
                      低於實登 5萬+/坪：{searchResult.summary.bargain_5w_count} 筆
                    </span>
                  )}
                  {searchResult.summary.bargain_10w_count > 0 && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-orange-50 text-orange-700 font-semibold text-xs">
                      <Flame className="w-3.5 h-3.5" />
                      低於 10萬+/坪破盤：{searchResult.summary.bargain_10w_count} 筆
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-3">
                  {searchResult.summary.max_spread_wan > 0 && (
                    <div className="text-xs text-slate-500 flex items-center gap-1">
                      <Sparkles className="w-3.5 h-3.5 text-amber-500" />
                      目前最高預估單戶價差：
                      <strong className="text-rose-600">
                        {Math.round(searchResult.summary.max_spread_wan).toLocaleString()} 萬
                      </strong>
                    </div>
                  )}
                  {searchResult.items.length > 0 && (
                    <button
                      onClick={() => {
                        const headers = ['平台', '縣市', '行政區', '標題', '開價(萬)', '純屋單價(萬/坪)', '修正實登行情(萬/坪)', '低於行情(萬/坪)', '折數(%)', '預估價差(萬)', '投資評分', '格局', '坪數', '屋齡', '原網頁連結'];
                        const rows = searchResult.items.map((x) => [
                          x.source_name,
                          x.city,
                          x.district,
                          `"${x.title.replace(/"/g, '""')}"`,
                          x.total_price_wan,
                          x.house_unit_price_wan,
                          x.adjusted_market_unit_price_wan,
                          x.below_market_wan,
                          `${x.below_market_pct}%`,
                          x.potential_spread_wan,
                          x.investment_score,
                          `${x.rooms}房${x.living_rooms}廳${x.bathrooms}衛`,
                          x.total_area_ping,
                          x.age_years,
                          x.source_url,
                        ]);
                        const csv = '\uFEFF' + [headers.join(','), ...rows.map((r) => r.join(','))].join('\n');
                        const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
                        const url = URL.createObjectURL(blob);
                        const a = document.createElement('a');
                        a.href = url;
                        a.download = `house_radar_${new Date().toISOString().slice(0, 10)}.csv`;
                        a.click();
                        URL.revokeObjectURL(url);
                      }}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white hover:bg-slate-100 text-slate-700 border border-slate-200 text-xs font-semibold cursor-pointer transition-colors"
                      title="匯出目前篩選結果為 Excel/CSV 看屋清單"
                    >
                      <Download className="w-3.5 h-3.5 text-emerald-600" />
                      匯出 CSV 看屋表
                    </button>
                  )}
                </div>
              </div>
            )}

            {/* 4. Listings Feed */}
            {loading && !searchResult ? (
              <div className="py-20 flex flex-col items-center justify-center text-slate-400 gap-2">
                <Loader2 className="w-7 h-7 animate-spin text-orange-500" />
                <span className="text-sm">正在比對實價登錄行情...</span>
              </div>
            ) : searchResult && searchResult.items.length === 0 ? (
              <div className="bg-white rounded-2xl border border-slate-200 py-16 text-center space-y-3">
                <div className="text-slate-600 font-bold text-base">沒有符合目前篩選條件的物件</div>
                <div className="text-xs text-slate-400">
                  你可以放寬「低於行情」門檻、重置條件，或將此條件存為「低價監控雷達」，一有新屋符合就立刻通知你！
                </div>
                <div className="flex items-center justify-center gap-2 pt-2">
                  <button
                    onClick={handleResetFilters}
                    className="px-4 py-2 rounded-xl border border-slate-300 bg-white text-slate-700 text-xs font-semibold cursor-pointer"
                  >
                    重置篩選條件
                  </button>
                  <button
                    onClick={() => {
                      setRadarCreateMode(true);
                      setRadarOpen(true);
                    }}
                    className="px-4 py-2 rounded-xl bg-orange-500 text-white text-xs font-semibold cursor-pointer"
                  >
                    儲存為低價監控雷達
                  </button>
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                {searchResult?.items.map((item) => (
                  <ListingCard
                    key={item.id}
                    listing={item}
                    onSelect={(id) => setSelectedListingId(id)}
                    onToggleFavorite={handleToggleFavorite}
                  />
                ))}
              </div>
            )}

            {/* Pagination */}
            {searchResult && searchResult.total > currentFilters.page_size && (
              <div className="flex items-center justify-center gap-2 pt-4">
                <button
                  disabled={currentFilters.page <= 1}
                  onClick={() => setCurrentFilters((prev) => ({ ...prev, page: prev.page - 1 }))}
                  className="px-3.5 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-medium disabled:opacity-40 cursor-pointer"
                >
                  上一頁
                </button>
                <span className="text-xs text-slate-600">
                  第 {currentFilters.page} / {Math.ceil(searchResult.total / currentFilters.page_size)} 頁
                </span>
                <button
                  disabled={currentFilters.page >= Math.ceil(searchResult.total / currentFilters.page_size)}
                  onClick={() => setCurrentFilters((prev) => ({ ...prev, page: prev.page + 1 }))}
                  className="px-3.5 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-medium disabled:opacity-40 cursor-pointer"
                >
                  下一頁
                </button>
              </div>
            )}
          </>
        )}
      </main>

      {/* Modals & Drawers */}
      <ListingDetailModal
        listingId={selectedListingId}
        onClose={() => setSelectedListingId(null)}
        onToggleFavorite={handleToggleFavorite}
      />

      <RadarModal
        open={radarOpen}
        rules={watchRules}
        currentFilters={currentFilters}
        initialCreateMode={radarCreateMode}
        onClose={() => setRadarOpen(false)}
        onRefresh={fetchMeta}
        onApplyRule={handleApplyRule}
      />

      <NotificationCenter
        open={notifOpen}
        notifications={notifications}
        globalMuted={globalMuted}
        onToggleMute={() => setGlobalMuted((m) => !m)}
        onClose={() => setNotifOpen(false)}
        onSelectListing={handleSelectFromNotification}
        onMarkAllRead={async () => {
          await api.markAllNotificationsRead();
          fetchMeta();
        }}
        onClearAll={async () => {
          await api.clearNotifications();
          fetchMeta();
        }}
      />

      <DataPipelineModal
        open={pipelineOpen}
        onClose={() => setPipelineOpen(false)}
        onDataUpdated={() => {
          executeSearch(currentFilters);
          fetchMeta();
        }}
      />

      {/* Instant In-App Push Toast Popups */}
      <NotificationToasts
        toasts={toasts}
        onDismiss={(id) => setToasts((prev) => prev.filter((x) => x.id !== id))}
        onSelectListing={handleSelectFromNotification}
      />
    </div>
  );
}

export default App;
