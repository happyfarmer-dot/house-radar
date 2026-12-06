import React, { useState } from 'react';
import {
  Bell,
  BellRing,
  CheckCheck,
  Flame,
  Gavel,
  Trash2,
  TrendingDown,
  Volume2,
  VolumeX,
  X,
} from 'lucide-react';
import type { PushNotification } from '../types';
import { requestBrowserNotificationPermission } from '../utils/sound';

interface NotificationCenterProps {
  open: boolean;
  notifications: PushNotification[];
  globalMuted: boolean;
  onToggleMute: () => void;
  onClose: () => void;
  onSelectListing: (listingId: number, notifId: number) => void;
  onMarkAllRead: () => void;
  onClearAll: () => void;
}

export const NotificationCenter: React.FC<NotificationCenterProps> = ({
  open,
  notifications,
  globalMuted,
  onToggleMute,
  onClose,
  onSelectListing,
  onMarkAllRead,
  onClearAll,
}) => {
  const [permStatus, setPermStatus] = useState<string>(
    typeof window !== 'undefined' && 'Notification' in window ? Notification.permission : 'unsupported'
  );

  if (!open) return null;

  const handleEnableBrowserPush = async () => {
    const res = await requestBrowserNotificationPermission();
    setPermStatus(res);
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-[1px] flex justify-end" onClick={onClose}>
      <div
        className="w-full max-w-md bg-white h-full shadow-2xl flex flex-col animate-slide-in"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="px-5 py-4 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bell className="w-5 h-5 text-orange-500" />
            <h2 className="font-bold text-slate-900 text-base">站內即時推播中心</h2>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              onClick={onToggleMute}
              className={`p-1.5 rounded-lg text-xs flex items-center gap-1 cursor-pointer ${
                globalMuted ? 'bg-slate-200 text-slate-600' : 'bg-orange-100 text-orange-700'
              }`}
              title={globalMuted ? '取消靜音' : '靜音提示音'}
            >
              {globalMuted ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
            </button>
            <button onClick={onClose} className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 cursor-pointer">
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Browser Push Permission Banner */}
        <div className="px-4 py-2.5 bg-slate-100/80 border-b border-slate-200 flex items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-1.5 text-slate-600">
            <BellRing className="w-3.5 h-3.5 text-orange-500 shrink-0" />
            <span>
              桌面通知：
              {permStatus === 'granted' ? (
                <strong className="text-emerald-600">已開啟</strong>
              ) : permStatus === 'denied' ? (
                <strong className="text-rose-600">已封鎖</strong>
              ) : (
                <strong className="text-slate-700">未開啟</strong>
              )}
            </span>
          </div>
          <div className="flex items-center gap-2">
            {permStatus !== 'granted' && permStatus !== 'unsupported' && (
              <button
                onClick={handleEnableBrowserPush}
                className="px-2.5 py-1 rounded-md bg-orange-500 text-white font-semibold hover:bg-orange-600 cursor-pointer"
              >
                開啟桌面推播
              </button>
            )}
            <button onClick={onMarkAllRead} className="text-slate-600 hover:text-slate-900 flex items-center gap-0.5 cursor-pointer">
              <CheckCheck className="w-3.5 h-3.5" />
              全已讀
            </button>
            <button onClick={onClearAll} className="text-slate-400 hover:text-rose-600 cursor-pointer" title="清空通知">
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {/* Notification List */}
        <div className="flex-1 overflow-y-auto divide-y divide-slate-100">
          {notifications.length === 0 ? (
            <div className="py-20 text-center text-slate-400 text-sm space-y-2">
              <Bell className="w-8 h-8 mx-auto text-slate-300" />
              <div>目前尚無推播紀錄</div>
              <div className="text-xs">可點擊右上角「資料與模擬」即時測試破盤上架推播！</div>
            </div>
          ) : (
            notifications.map((n) => (
              <div
                key={n.id}
                onClick={() => {
                  onSelectListing(n.listing_id, n.id);
                  onClose();
                }}
                className={`p-4 hover:bg-slate-50 cursor-pointer transition-colors ${
                  !n.is_read ? 'bg-orange-50/40' : 'bg-white'
                }`}
              >
                <div className="flex items-start gap-2.5">
                  <div
                    className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 mt-0.5 ${
                      n.event_type === 'price_drop'
                        ? 'bg-rose-100 text-rose-600'
                        : n.event_type === 'next_round'
                        ? 'bg-indigo-100 text-indigo-600'
                        : 'bg-orange-100 text-orange-600'
                    }`}
                  >
                    {n.event_type === 'price_drop' ? (
                      <TrendingDown className="w-4 h-4" />
                    ) : n.event_type === 'next_round' ? (
                      <Gavel className="w-4 h-4" />
                    ) : (
                      <Flame className="w-4 h-4" />
                    )}
                  </div>
                  <div className="flex-1 min-w-0 space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-medium text-slate-500 truncate">{n.rule_name}</span>
                      {!n.is_read && <span className="w-2 h-2 rounded-full bg-rose-500 shrink-0" />}
                    </div>
                    <div className="font-bold text-slate-900 text-xs sm:text-sm leading-snug">{n.title}</div>
                    <div className="text-xs text-slate-600 leading-relaxed">{n.message}</div>
                    <div className="flex items-center justify-between pt-1 text-[11px] text-slate-400">
                      <span>{n.created_at.slice(0, 16).replace('T', ' ')}</span>
                      <span className="text-emerald-700 font-bold">
                        低於行情 {n.below_market_wan}萬/坪 (-{n.below_market_pct}%)
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};

interface NotificationToastsProps {
  toasts: PushNotification[];
  onDismiss: (id: number) => void;
  onSelectListing: (listingId: number, notifId: number) => void;
}

export const NotificationToasts: React.FC<NotificationToastsProps> = ({
  toasts,
  onDismiss,
  onSelectListing,
}) => {
  if (toasts.length === 0) return null;

  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2.5 max-w-sm w-[calc(100vw-2rem)]">
      {toasts.map((t) => (
        <div
          key={t.id}
          onClick={() => {
            onSelectListing(t.listing_id, t.id);
            onDismiss(t.id);
          }}
          className="animate-slide-in bg-slate-900 text-white rounded-2xl p-4 shadow-2xl border border-orange-500/50 cursor-pointer hover:bg-slate-800 transition-colors"
        >
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-1.5 text-orange-400 text-xs font-bold">
              <BellRing className="w-4 h-4 animate-bounce" />
              <span>即時破盤推播・{t.rule_name}</span>
            </div>
            <button
              onClick={(e) => {
                e.stopPropagation();
                onDismiss(t.id);
              }}
              className="text-slate-400 hover:text-white cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="font-bold text-sm mt-1.5">{t.title}</div>
          <div className="text-xs text-slate-300 mt-1 leading-relaxed">{t.message}</div>
          <div className="mt-2 flex items-center justify-between text-[11px]">
            <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 font-bold">
              低於行情 {t.below_market_wan}萬/坪・評分 {t.investment_score}
            </span>
            <span className="text-orange-300 font-semibold">點擊查看估價拆解 →</span>
          </div>
        </div>
      ))}
    </div>
  );
};
