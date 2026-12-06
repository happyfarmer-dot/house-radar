import React from 'react';
import {
  Bell,
  Building2,
  Database,
  Gavel,
  Heart,
  Radar,
  Search,
  X,
} from 'lucide-react';
import type { SystemStats, TabType, ViewMode } from '../types';

interface HeaderProps {
  activeTab: TabType;
  viewMode: ViewMode;
  keyword: string;
  stats: SystemStats | null;
  sseConnected: boolean;
  onTabChange: (tab: TabType) => void;
  onViewModeChange: (mode: ViewMode) => void;
  onKeywordChange: (kw: string) => void;
  onOpenRadar: () => void;
  onOpenNotifications: () => void;
  onOpenPipeline: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  activeTab,
  viewMode,
  keyword,
  stats,
  sseConnected,
  onTabChange,
  onViewModeChange,
  onKeywordChange,
  onOpenRadar,
  onOpenNotifications,
  onOpenPipeline,
}) => {
  return (
    <header className="sticky top-0 z-30 bg-white border-b border-slate-200 shadow-xs">
      {/* Top Row: Brand, Search, Utility Icons */}
      <div className="max-w-7xl mx-auto px-3 sm:px-6 h-14 flex items-center gap-2 sm:gap-4">
        {/* Brand */}
        <button
          onClick={() => onViewModeChange('search')}
          className="flex items-center gap-2 shrink-0 cursor-pointer group"
        >
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-orange-500 to-rose-600 text-white flex items-center justify-center shadow-sm">
            <Radar className="w-5 h-5" />
          </div>
          <div className="hidden sm:block text-left leading-tight">
            <div className="font-bold text-slate-900 text-sm tracking-tight group-hover:text-orange-600 transition-colors">
              房市破盤雷達
            </div>
            <div className="text-[10px] text-slate-500 flex items-center gap-1">
              <span
                className={`inline-block w-1.5 h-1.5 rounded-full ${
                  sseConnected ? 'bg-emerald-500 animate-pulse' : 'bg-slate-300'
                }`}
              />
              {sseConnected ? '即時推播連線中' : '連線中...'}
            </div>
          </div>
        </button>

        {/* Search Input (591 style) */}
        <div className="flex-1 max-w-xl relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="text"
            value={keyword}
            onChange={(e) => {
              if (viewMode !== 'search') onViewModeChange('search');
              onKeywordChange(e.target.value);
            }}
            placeholder={
              activeTab === 'foreclosure'
                ? '輸入社區、街道、地方法院或案號...'
                : '請輸入社區名稱、街道或行政區...'
            }
            className="w-full pl-9 pr-8 py-2 text-sm bg-slate-100 hover:bg-slate-100/80 focus:bg-white border border-transparent focus:border-orange-400 rounded-full outline-none transition-all"
          />
          {keyword && (
            <button
              onClick={() => onKeywordChange('')}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 p-0.5 cursor-pointer"
              aria-label="清除關鍵字"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-1 sm:gap-1.5 shrink-0">
          <button
            onClick={() => onViewModeChange(viewMode === 'favorites' ? 'search' : 'favorites')}
            className={`relative flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs sm:text-sm font-medium transition-colors cursor-pointer ${
              viewMode === 'favorites'
                ? 'bg-rose-50 text-rose-600 border border-rose-200'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
            title="收藏追蹤清單"
          >
            <Heart className={`w-4 h-4 ${viewMode === 'favorites' ? 'fill-rose-500 text-rose-500' : ''}`} />
            <span className="hidden md:inline">收藏</span>
            {stats && stats.favorites_count > 0 && (
              <span className="text-[11px] font-semibold px-1.5 py-0.2 rounded-full bg-rose-100 text-rose-700">
                {stats.favorites_count}
              </span>
            )}
          </button>

          <button
            onClick={onOpenRadar}
            className="relative flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs sm:text-sm font-medium text-slate-600 hover:bg-slate-100 transition-colors cursor-pointer"
            title="低價監控雷達規則"
          >
            <Radar className="w-4 h-4 text-orange-500" />
            <span className="hidden md:inline">監控雷達</span>
            {stats && stats.active_rules_count > 0 && (
              <span className="text-[11px] font-semibold px-1.5 rounded-full bg-orange-100 text-orange-700">
                {stats.active_rules_count}
              </span>
            )}
          </button>

          <button
            onClick={onOpenPipeline}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs sm:text-sm font-medium text-slate-600 hover:bg-slate-100 transition-colors cursor-pointer"
            title="模擬即時事件 / 匯入實登CSV與Webhook"
          >
            <Database className="w-4 h-4 text-indigo-500" />
            <span className="hidden lg:inline">資料與模擬</span>
          </button>

          <button
            onClick={onOpenNotifications}
            className="relative flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs sm:text-sm font-medium text-slate-700 hover:bg-slate-100 transition-colors cursor-pointer"
            title="站內推播通知中心"
          >
            <Bell className="w-4.5 h-4.5" />
            {stats && stats.unread_notifications_count > 0 && (
              <span className="absolute -top-0.5 right-0.5 min-w-[18px] h-[18px] px-1 flex items-center justify-center rounded-full bg-rose-600 text-white text-[10px] font-bold shadow-xs">
                {stats.unread_notifications_count > 99 ? '99+' : stats.unread_notifications_count}
              </span>
            )}
          </button>
        </div>
      </div>

      {/* Second Row: Independent Mode Tabs (中古屋／新成屋 vs 法拍屋) */}
      <div className="max-w-7xl mx-auto px-3 sm:px-6 flex items-center justify-between border-t border-slate-100">
        <div className="flex items-center gap-1 sm:gap-2">
          <button
            onClick={() => {
              onViewModeChange('search');
              onTabChange('market');
            }}
            className={`relative flex items-center gap-2 px-3 sm:px-4 py-2.5 text-sm font-semibold transition-colors cursor-pointer ${
              viewMode === 'search' && activeTab === 'market'
                ? 'text-orange-600'
                : 'text-slate-500 hover:text-slate-800'
            }`}
          >
            <Building2 className="w-4 h-4" />
            <span>中古屋／新成屋</span>
            {stats && (
              <span className="text-xs px-1.5 py-0.5 rounded-full bg-slate-100 text-slate-600 font-normal">
                {stats.market_count}
              </span>
            )}
            {viewMode === 'search' && activeTab === 'market' && (
              <span className="absolute bottom-0 left-2 right-2 h-0.5 bg-orange-500 rounded-t-full" />
            )}
          </button>

          <button
            onClick={() => {
              onViewModeChange('search');
              onTabChange('foreclosure');
            }}
            className={`relative flex items-center gap-2 px-3 sm:px-4 py-2.5 text-sm font-semibold transition-colors cursor-pointer ${
              viewMode === 'search' && activeTab === 'foreclosure'
                ? 'text-indigo-600'
                : 'text-slate-500 hover:text-slate-800'
            }`}
          >
            <Gavel className="w-4 h-4" />
            <span>法拍屋專區</span>
            {stats && (
              <span className="text-xs px-1.5 py-0.5 rounded-full bg-indigo-50 text-indigo-700 font-normal">
                {stats.foreclosure_count}
              </span>
            )}
            {viewMode === 'search' && activeTab === 'foreclosure' && (
              <span className="absolute bottom-0 left-2 right-2 h-0.5 bg-indigo-600 rounded-t-full" />
            )}
          </button>
        </div>

        <div className="hidden md:flex items-center gap-3 text-xs text-slate-500">
          <span>實價登錄樣本庫：<strong className="text-slate-700">{stats?.lvr_count ?? '-'}</strong> 筆</span>
        </div>
      </div>
    </header>
  );
};
