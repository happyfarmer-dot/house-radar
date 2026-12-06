import React from 'react';
import { BellPlus, Flame, ShieldCheck, SlidersHorizontal } from 'lucide-react';
import { BARGAIN_PCT_CHIPS, BARGAIN_QUICK_CHIPS } from '../constants';
import type { ListingFilterParams } from '../types';

interface BargainFilterBarProps {
  filters: ListingFilterParams;
  onChange: (patch: Partial<ListingFilterParams>) => void;
  onSaveAsRadar: () => void;
}

export const BargainFilterBar: React.FC<BargainFilterBarProps> = ({
  filters,
  onChange,
  onSaveAsRadar,
}) => {
  const isWan = filters.bargain_mode === 'wan';
  const currentVal = isWan
    ? (filters.min_below_market_wan ?? 0)
    : (filters.min_below_market_pct ?? 0);

  return (
    <section className="bg-gradient-to-r from-orange-50 via-amber-50/70 to-rose-50 border border-orange-200/80 rounded-2xl p-3.5 sm:p-4 shadow-xs">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        {/* Left: Title + Mode Switch + Slider */}
        <div className="flex-1 space-y-2.5">
          <div className="flex flex-wrap items-center gap-2 sm:gap-3">
            <div className="flex items-center gap-1.5 text-orange-700 font-bold text-sm">
              <Flame className="w-4 h-4 text-orange-600 fill-orange-500" />
              <span>低於實價登錄行情篩選</span>
            </div>

            {/* Mode Switch */}
            <div className="inline-flex rounded-lg bg-white border border-orange-200 p-0.5 text-xs">
              <button
                onClick={() =>
                  onChange({
                    bargain_mode: 'wan',
                    min_below_market_pct: undefined,
                  })
                }
                className={`px-2.5 py-1 rounded-md font-medium transition-colors cursor-pointer ${
                  isWan ? 'bg-orange-500 text-white shadow-xs' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                每坪低於 (1~30萬)
              </button>
              <button
                onClick={() =>
                  onChange({
                    bargain_mode: 'pct',
                    min_below_market_wan: undefined,
                    max_below_market_wan: undefined,
                  })
                }
                className={`px-2.5 py-1 rounded-md font-medium transition-colors cursor-pointer ${
                  !isWan ? 'bg-orange-500 text-white shadow-xs' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                低於行情比例 (%)
              </button>
            </div>

            {/* Exclude Special Risks Toggle */}
            <label className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700 bg-white/90 border border-slate-200 px-2.5 py-1 rounded-lg cursor-pointer hover:border-emerald-400 transition-colors">
              <input
                type="checkbox"
                checked={!!filters.exclude_special_risks}
                onChange={(e) => onChange({ exclude_special_risks: e.target.checked })}
                className="accent-emerald-600 rounded"
              />
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
              <span>排除凶宅／持分／地上權／不點交</span>
            </label>
          </div>

          {/* Slider + Quick Chips */}
          <div className="flex flex-col sm:flex-row sm:items-center gap-3">
            <div className="flex items-center gap-2.5 bg-white/90 border border-orange-200/80 rounded-xl px-3 py-1.5 shrink-0">
              <SlidersHorizontal className="w-3.5 h-3.5 text-orange-500" />
              <span className="text-xs text-slate-600 whitespace-nowrap">
                {isWan ? '至少低於' : '折價門檻'}
              </span>
              <input
                type="range"
                min={0}
                max={isWan ? 30 : 35}
                step={1}
                value={currentVal}
                onChange={(e) => {
                  const v = Number(e.target.value);
                  if (isWan) {
                    onChange({ min_below_market_wan: v > 0 ? v : undefined });
                  } else {
                    onChange({ min_below_market_pct: v > 0 ? v : undefined });
                  }
                }}
                className="w-28 sm:w-36 accent-orange-500 cursor-pointer"
              />
              <span className="text-xs font-bold text-orange-600 min-w-[68px] text-right">
                {currentVal > 0
                  ? isWan
                    ? `≥ ${currentVal} 萬/坪`
                    : `≥ ${currentVal}%`
                  : '不限'}
              </span>
            </div>

            {/* Quick Chips */}
            <div className="flex flex-wrap items-center gap-1.5">
              {(isWan ? BARGAIN_QUICK_CHIPS : BARGAIN_PCT_CHIPS).map((chip) => {
                const active = isWan
                  ? filters.min_below_market_wan === chip.min
                  : filters.min_below_market_pct === chip.min;
                return (
                  <button
                    key={chip.label}
                    onClick={() =>
                      isWan
                        ? onChange({ min_below_market_wan: chip.min })
                        : onChange({ min_below_market_pct: chip.min })
                    }
                    className={`px-2.5 py-1 rounded-full text-xs font-medium transition-all cursor-pointer ${
                      active
                        ? 'bg-orange-600 text-white shadow-xs'
                        : 'bg-white text-slate-600 border border-orange-200/70 hover:border-orange-400 hover:text-orange-700'
                    }`}
                  >
                    {chip.label}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Right: Save Current Search as Instant Push Radar */}
        <div className="shrink-0 flex items-center">
          <button
            onClick={onSaveAsRadar}
            className="w-full lg:w-auto flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-gradient-to-r from-orange-500 to-rose-500 hover:from-orange-600 hover:to-rose-600 text-white text-xs sm:text-sm font-semibold shadow-sm transition-all cursor-pointer"
          >
            <BellPlus className="w-4 h-4" />
            <span>儲存為即時低價推播雷達</span>
          </button>
        </div>
      </div>
    </section>
  );
};
