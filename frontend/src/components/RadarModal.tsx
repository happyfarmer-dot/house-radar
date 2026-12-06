import React, { useState } from 'react';
import {
  Bell,
  BellOff,
  Building2,
  Gavel,
  Plus,
  Radar,
  Trash2,
  Volume2,
  VolumeX,
  X,
} from 'lucide-react';
import { api } from '../api';
import type { ListingFilterParams, WatchRule } from '../types';

interface RadarModalProps {
  open: boolean;
  rules: WatchRule[];
  currentFilters: ListingFilterParams;
  initialCreateMode?: boolean;
  onClose: () => void;
  onRefresh: () => void;
  onApplyRule: (rule: WatchRule) => void;
}

function summarizeFilters(f: Partial<ListingFilterParams>): string {
  const parts: string[] = [];
  if (f.city && f.city !== '不限') {
    parts.push(`${f.city}${f.districts?.length ? `(${f.districts.join('、')})` : ''}`);
  } else {
    parts.push('全台灣');
  }
  if (f.bargain_mode === 'pct' && f.min_below_market_pct) {
    parts.push(`低於行情 ≥ ${f.min_below_market_pct}%`);
  } else if (f.min_below_market_wan) {
    parts.push(`每坪低於實登 ≥ ${f.min_below_market_wan}萬`);
  }
  if (f.exclude_special_risks) parts.push('排除特殊風險屋');
  if (f.property_types?.length) parts.push(f.property_types.join('/'));
  if (f.auction_rounds?.length) {
    const rmap: Record<number, string> = { 1: '一拍', 2: '二拍', 3: '三拍', 4: '應買' };
    parts.push(f.auction_rounds.map((r) => rmap[r]).join('/'));
  }
  if (f.handover_statuses?.length) parts.push(f.handover_statuses.join('/'));
  if (f.exclude_fractional) parts.push('排除持分');
  if (f.max_price_wan) parts.push(`${f.max_price_wan}萬以下`);
  return parts.join(' ・ ');
}

export const RadarModal: React.FC<RadarModalProps> = ({
  open,
  rules,
  currentFilters,
  initialCreateMode = false,
  onClose,
  onRefresh,
  onApplyRule,
}) => {
  const [showCreate, setShowCreate] = useState(initialCreateMode);
  const [name, setName] = useState('');
  const [soundEnabled, setSoundEnabled] = useState(true);
  const [browserNotify, setBrowserNotify] = useState(true);
  const [saving, setSaving] = useState(false);

  React.useEffect(() => {
    if (open) {
      setShowCreate(initialCreateMode);
      const cityPrefix = currentFilters.city && currentFilters.city !== '不限' ? currentFilters.city : '全台';
      const tabLabel = currentFilters.tab === 'foreclosure' ? '法拍撿漏' : '破盤監控';
      const thresh =
        currentFilters.bargain_mode === 'pct' && currentFilters.min_below_market_pct
          ? `低於${currentFilters.min_below_market_pct}%`
          : currentFilters.min_below_market_wan
          ? `低於${currentFilters.min_below_market_wan}萬/坪`
          : '低價雷達';
      setName(`${cityPrefix}${tabLabel}（${thresh}）`);
    }
  }, [open, initialCreateMode, currentFilters]);

  if (!open) return null;

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setSaving(true);
    try {
      await api.createWatchRule({
        name: name.trim(),
        tab: currentFilters.tab,
        filters: currentFilters,
        is_enabled: true,
        sound_enabled: soundEnabled,
        browser_notify: browserNotify,
      });
      setShowCreate(false);
      onRefresh();
    } catch (err) {
      console.error(err);
    } finally {
      setSaving(false);
    }
  };

  const handleToggleEnabled = async (rule: WatchRule) => {
    await api.updateWatchRule(rule.id, { is_enabled: !rule.is_enabled });
    onRefresh();
  };

  const handleToggleSound = async (rule: WatchRule) => {
    await api.updateWatchRule(rule.id, { sound_enabled: !rule.sound_enabled });
    onRefresh();
  };

  const handleDelete = async (id: number) => {
    await api.deleteWatchRule(id);
    onRefresh();
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-3"
      onClick={onClose}
    >
      <div
        className="bg-white w-full max-w-2xl max-h-[88vh] rounded-2xl shadow-2xl overflow-hidden flex flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200 bg-slate-50">
          <div className="flex items-center gap-2">
            <Radar className="w-5 h-5 text-orange-500" />
            <div>
              <h2 className="font-bold text-slate-900 text-base">低價監控雷達（多組推播條件）</h2>
              <p className="text-xs text-slate-500">一有符合條件的新房釋出、降價或法拍進入下一拍，立刻站內＋桌面推播通知</p>
            </div>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 cursor-pointer">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {/* Create from current filters */}
          {showCreate ? (
            <form onSubmit={handleCreate} className="p-4 rounded-xl bg-orange-50/70 border border-orange-200 space-y-3">
              <div className="font-bold text-orange-900 text-sm">將目前搜尋條件存為監控雷達</div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">雷達名稱</label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-white border border-orange-200 rounded-lg focus:border-orange-500 outline-none"
                />
              </div>
              <div className="text-xs bg-white/80 p-2.5 rounded-lg border border-orange-100 text-slate-600">
                <span className="font-semibold text-slate-800">監控分頁：</span>
                {currentFilters.tab === 'foreclosure' ? '法拍屋專區' : '中古屋／新成屋'}
                <br />
                <span className="font-semibold text-slate-800">條件摘要：</span>
                {summarizeFilters(currentFilters)}
              </div>
              <div className="flex flex-wrap items-center gap-4 text-xs text-slate-700">
                <label className="inline-flex items-center gap-1.5 cursor-pointer">
                  <input type="checkbox" checked={soundEnabled} onChange={(e) => setSoundEnabled(e.target.checked)} className="accent-orange-500" />
                  <span>播放提示音</span>
                </label>
                <label className="inline-flex items-center gap-1.5 cursor-pointer">
                  <input type="checkbox" checked={browserNotify} onChange={(e) => setBrowserNotify(e.target.checked)} className="accent-orange-500" />
                  <span>同步發送瀏覽器桌面通知</span>
                </label>
              </div>
              <div className="flex justify-end gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="px-3.5 py-1.5 text-xs rounded-lg border border-slate-300 bg-white text-slate-700 cursor-pointer"
                >
                  取消
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-4 py-1.5 text-xs font-bold rounded-lg bg-orange-600 hover:bg-orange-700 text-white cursor-pointer disabled:opacity-50"
                >
                  {saving ? '建立中...' : '確認建立雷達'}
                </button>
              </div>
            </form>
          ) : (
            <button
              onClick={() => setShowCreate(true)}
              className="w-full py-2.5 rounded-xl border-2 border-dashed border-orange-300 bg-orange-50/40 hover:bg-orange-50 text-orange-700 text-sm font-semibold flex items-center justify-center gap-1.5 cursor-pointer transition-colors"
            >
              <Plus className="w-4 h-4" />
              以目前搜尋條件新增一組監控雷達
            </button>
          )}

          {/* Existing Watch Rules List */}
          <div className="space-y-2.5">
            {rules.length === 0 ? (
              <div className="text-center py-10 text-sm text-slate-400">尚未建立任何監控雷達</div>
            ) : (
              rules.map((rule) => (
                <div
                  key={rule.id}
                  className={`p-4 rounded-xl border transition-all ${
                    rule.is_enabled ? 'bg-white border-slate-200' : 'bg-slate-50 border-slate-200 opacity-65'
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0 space-y-1">
                      <div className="flex items-center gap-2">
                        {rule.tab === 'foreclosure' ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-bold bg-indigo-100 text-indigo-700">
                            <Gavel className="w-3 h-3" />
                            法拍
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-bold bg-orange-100 text-orange-700">
                            <Building2 className="w-3 h-3" />
                            中古/新成
                          </span>
                        )}
                        <span className="font-bold text-slate-900 text-sm truncate">{rule.name}</span>
                      </div>
                      <div className="text-xs text-slate-500">{summarizeFilters(rule.filters)}</div>
                      <div className="text-[11px] text-slate-400 flex items-center gap-3">
                        <span>已觸發通知：{rule.trigger_count} 次</span>
                        <button
                          onClick={() => {
                            onApplyRule(rule);
                            onClose();
                          }}
                          className="text-orange-600 hover:underline font-medium cursor-pointer"
                        >
                          套用此條件瀏覽 →
                        </button>
                      </div>
                    </div>

                    <div className="flex items-center gap-1.5 shrink-0">
                      <button
                        onClick={() => handleToggleSound(rule)}
                        className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500 cursor-pointer"
                        title={rule.sound_enabled ? '關閉提示音' : '開啟提示音'}
                      >
                        {rule.sound_enabled ? <Volume2 className="w-4 h-4 text-orange-500" /> : <VolumeX className="w-4 h-4" />}
                      </button>
                      <button
                        onClick={() => handleToggleEnabled(rule)}
                        className={`p-1.5 rounded-lg cursor-pointer ${
                          rule.is_enabled ? 'bg-emerald-50 text-emerald-600' : 'bg-slate-200 text-slate-500'
                        }`}
                        title={rule.is_enabled ? '暫停監控' : '啟用監控'}
                      >
                        {rule.is_enabled ? <Bell className="w-4 h-4" /> : <BellOff className="w-4 h-4" />}
                      </button>
                      <button
                        onClick={() => handleDelete(rule.id)}
                        className="p-1.5 rounded-lg hover:bg-rose-50 text-slate-400 hover:text-rose-600 cursor-pointer"
                        title="刪除規則"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
