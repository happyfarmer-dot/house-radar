import React, { useEffect, useRef, useState } from 'react';
import {
  ArrowDownWideNarrow,
  ChevronDown,
  RotateCcw,
  Sliders,
  X,
} from 'lucide-react';
import {
  AGE_RANGES,
  AREA_PRESETS,
  AUCTION_ROUND_OPTIONS,
  BATHROOM_OPTIONS,
  CITY_DISTRICTS,
  COURT_OPTIONS,
  DECORATION_OPTIONS,
  FLOOR_PRESETS,
  HANDOVER_OPTIONS,
  LISTED_TIME_OPTIONS,
  MRT_LINES,
  PARKING_TYPE_OPTIONS,
  PRICE_PRESETS,
  PROPERTY_TYPES,
  ROOM_OPTIONS,
  SORT_OPTIONS_FORECLOSURE,
  SORT_OPTIONS_MARKET,
  SOURCE_ROLE_OPTIONS,
  UNIT_PRICE_PRESETS,
} from '../constants';
import type { ListingFilterParams } from '../types';

interface FilterBarProps {
  filters: ListingFilterParams;
  totalCount: number;
  onChange: (patch: Partial<ListingFilterParams>) => void;
  onReset: () => void;
}

type OpenDropdown = null | 'region' | 'type' | 'price' | 'more' | 'round' | 'handover' | 'sort';

export const FilterBar: React.FC<FilterBarProps> = ({
  filters,
  totalCount,
  onChange,
  onReset,
}) => {
  const [openMenu, setOpenMenu] = useState<OpenDropdown>(null);
  const [regionTab, setRegionTab] = useState<'area' | 'mrt' | 'nearby'>('area');
  const [priceTab, setPriceTab] = useState<'total' | 'unit'>('total');
  const containerRef = useRef<HTMLDivElement>(null);

  const isForeclosure = filters.tab === 'foreclosure';
  const accentText = isForeclosure ? 'text-indigo-600' : 'text-orange-600';
  const accentBg = isForeclosure ? 'bg-indigo-600' : 'bg-orange-500';
  const accentPill = isForeclosure
    ? 'bg-indigo-50 text-indigo-700 border-indigo-300'
    : 'bg-orange-50 text-orange-700 border-orange-300';

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpenMenu(null);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const toggleArrayItem = <T,>(arr: T[] | undefined, item: T): T[] => {
    const list = arr ? [...arr] : [];
    const idx = list.indexOf(item);
    if (idx >= 0) list.splice(idx, 1);
    else list.push(item);
    return list;
  };

  // Labels for dropdown buttons
  const regionLabel = (() => {
    if (filters.near_mrt_only) return '捷運800m內';
    if (filters.mrt_station) return filters.mrt_station;
    if (filters.mrt_line) return filters.mrt_line;
    if (!filters.city || filters.city === '不限') return '區域';
    if (filters.districts && filters.districts.length > 0) {
      return filters.districts.length === 1
        ? `${filters.city.replace('市', '').replace('縣', '')}・${filters.districts[0]}`
        : `${filters.city}(${filters.districts.length}區)`;
    }
    return filters.city;
  })();

  const typeLabel =
    filters.property_types && filters.property_types.length > 0
      ? filters.property_types.length === 1
        ? filters.property_types[0]
        : `型態(${filters.property_types.length})`
      : '型態';

  const priceLabel = (() => {
    if (filters.min_price_wan || filters.max_price_wan) {
      if (filters.min_price_wan && filters.max_price_wan) return `${filters.min_price_wan}-${filters.max_price_wan}萬`;
      if (filters.max_price_wan) return `${filters.max_price_wan}萬以下`;
      return `${filters.min_price_wan}萬以上`;
    }
    if (filters.min_unit_price_wan || filters.max_unit_price_wan) {
      if (filters.min_unit_price_wan && filters.max_unit_price_wan) return `${filters.min_unit_price_wan}-${filters.max_unit_price_wan}萬/坪`;
      if (filters.max_unit_price_wan) return `${filters.max_unit_price_wan}萬/坪以下`;
      return `${filters.min_unit_price_wan}萬/坪以上`;
    }
    return isForeclosure ? '底價' : '售價';
  })();

  const moreCount =
    (filters.rooms?.length || 0) +
    (filters.bathrooms?.length || 0) +
    (filters.min_area_ping || filters.max_area_ping ? 1 : 0) +
    (filters.min_floor !== undefined || filters.max_floor !== undefined || (filters.floor_presets?.length || 0) > 0 ? 1 : 0) +
    (filters.age_ranges?.length || 0) +
    (filters.listed_within_days ? 1 : 0) +
    (filters.decorations?.length || 0) +
    (filters.source_roles?.length || 0) +
    (filters.has_parking ? 1 : 0) +
    (filters.has_balcony ? 1 : 0) +
    (filters.parking_types?.length || 0) +
    (filters.court_name ? 1 : 0) +
    (filters.auction_date_from || filters.auction_date_to ? 1 : 0);

  const sortOptions = isForeclosure ? SORT_OPTIONS_FORECLOSURE : SORT_OPTIONS_MARKET;
  const currentSortLabel = sortOptions.find((s) => s.value === filters.sort_by)?.label || '排序';

  return (
    <div ref={containerRef} className="relative bg-white border border-slate-200 rounded-2xl shadow-xs">
      {/* Main 591-Style Horizontal Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5">
        <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
          {/* Subtype toggle for Market Tab */}
          {!isForeclosure && (
            <div className="inline-flex rounded-lg bg-slate-100 p-0.5 text-xs mr-1">
              {[
                { label: '全部', value: 'all' },
                { label: '中古屋', value: 'secondhand' },
                { label: '新成屋', value: 'new_built' },
              ].map((opt) => (
                <button
                  key={opt.value}
                  onClick={() => onChange({ market_subtype: opt.value as 'all' | 'secondhand' | 'new_built' })}
                  className={`px-2.5 py-1 rounded-md font-medium transition-colors cursor-pointer ${
                    (filters.market_subtype || 'all') === opt.value
                      ? 'bg-white text-orange-600 shadow-xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          )}

          {/* Region Button */}
          <button
            onClick={() => setOpenMenu(openMenu === 'region' ? null : 'region')}
            className={`flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs sm:text-sm font-medium border transition-colors cursor-pointer ${
              openMenu === 'region' || regionLabel !== '區域'
                ? accentPill
                : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
            }`}
          >
            <span>{regionLabel}</span>
            <ChevronDown className={`w-3.5 h-3.5 transition-transform ${openMenu === 'region' ? 'rotate-180' : ''}`} />
          </button>

          {/* Market: Property Type / Foreclosure: Auction Round */}
          {!isForeclosure ? (
            <button
              onClick={() => setOpenMenu(openMenu === 'type' ? null : 'type')}
              className={`flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs sm:text-sm font-medium border transition-colors cursor-pointer ${
                openMenu === 'type' || (filters.property_types?.length || 0) > 0
                  ? accentPill
                  : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
              }`}
            >
              <span>{typeLabel}</span>
              <ChevronDown className={`w-3.5 h-3.5 transition-transform ${openMenu === 'type' ? 'rotate-180' : ''}`} />
            </button>
          ) : (
            <>
              <button
                onClick={() => setOpenMenu(openMenu === 'round' ? null : 'round')}
                className={`flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs sm:text-sm font-medium border transition-colors cursor-pointer ${
                  openMenu === 'round' || (filters.auction_rounds?.length || 0) > 0
                    ? accentPill
                    : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                }`}
              >
                <span>
                  {filters.auction_rounds && filters.auction_rounds.length > 0
                    ? `拍次(${filters.auction_rounds.length})`
                    : '拍次'}
                </span>
                <ChevronDown className={`w-3.5 h-3.5 transition-transform ${openMenu === 'round' ? 'rotate-180' : ''}`} />
              </button>

              <button
                onClick={() => setOpenMenu(openMenu === 'handover' ? null : 'handover')}
                className={`flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs sm:text-sm font-medium border transition-colors cursor-pointer ${
                  openMenu === 'handover' || (filters.handover_statuses?.length || 0) > 0 || filters.exclude_fractional
                    ? accentPill
                    : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                }`}
              >
                <span>
                  {filters.handover_statuses && filters.handover_statuses.length > 0
                    ? filters.handover_statuses.join('/')
                    : '點交／產權'}
                </span>
                <ChevronDown className={`w-3.5 h-3.5 transition-transform ${openMenu === 'handover' ? 'rotate-180' : ''}`} />
              </button>
            </>
          )}

          {/* Price / Unit Price */}
          <button
            onClick={() => setOpenMenu(openMenu === 'price' ? null : 'price')}
            className={`flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs sm:text-sm font-medium border transition-colors cursor-pointer ${
              openMenu === 'price' || priceLabel !== (isForeclosure ? '底價' : '售價')
                ? accentPill
                : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
            }`}
          >
            <span>{priceLabel}</span>
            <ChevronDown className={`w-3.5 h-3.5 transition-transform ${openMenu === 'price' ? 'rotate-180' : ''}`} />
          </button>

          {/* More Filters (591 complete set) */}
          <button
            onClick={() => setOpenMenu(openMenu === 'more' ? null : 'more')}
            className={`flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs sm:text-sm font-medium border transition-colors cursor-pointer ${
              openMenu === 'more' || moreCount > 0
                ? accentPill
                : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
            }`}
          >
            <Sliders className="w-3.5 h-3.5" />
            <span>更多{moreCount > 0 ? `(${moreCount})` : ''}</span>
            <ChevronDown className={`w-3.5 h-3.5 transition-transform ${openMenu === 'more' ? 'rotate-180' : ''}`} />
          </button>
        </div>

        {/* Right: Sort & Reset */}
        <div className="flex items-center gap-2 ml-auto">
          <button
            onClick={onReset}
            className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs text-slate-500 hover:text-slate-800 hover:bg-slate-100 transition-colors cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>重置</span>
          </button>

          <button
            onClick={() => setOpenMenu(openMenu === 'sort' ? null : 'sort')}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs sm:text-sm font-medium bg-slate-100 hover:bg-slate-200/70 text-slate-700 transition-colors cursor-pointer"
          >
            <ArrowDownWideNarrow className="w-3.5 h-3.5" />
            <span className="max-w-[130px] truncate">{currentSortLabel}</span>
          </button>
        </div>
      </div>

      {/* ================= DROPDOWN PANELS ================= */}

      {/* 1. Region / MRT / Nearby (3-Column 591 Style) */}
      {openMenu === 'region' && (
        <div className="absolute left-0 right-0 top-full mt-1.5 z-40 bg-white border border-slate-200 rounded-2xl shadow-xl overflow-hidden">
          <div className="grid grid-cols-12 min-h-[280px] max-h-[380px]">
            {/* Col 1: 區域 / 捷運 / 附近 */}
            <div className="col-span-3 sm:col-span-2 bg-slate-50 border-r border-slate-100 py-2">
              {[
                { id: 'area', label: '區域' },
                { id: 'mrt', label: '捷運' },
                { id: 'nearby', label: '附近' },
              ].map((t) => (
                <button
                  key={t.id}
                  onClick={() => setRegionTab(t.id as 'area' | 'mrt' | 'nearby')}
                  className={`w-full text-left px-4 py-2.5 text-sm font-medium cursor-pointer ${
                    regionTab === t.id ? `bg-white ${accentText} border-r-2 border-current` : 'text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            {regionTab === 'area' && (
              <>
                {/* Col 2: Cities */}
                <div className="col-span-4 sm:col-span-4 border-r border-slate-100 overflow-y-auto max-h-[340px] py-1">
                  {Object.keys(CITY_DISTRICTS).map((c) => (
                    <button
                      key={c}
                      onClick={() => onChange({ city: c, districts: [], mrt_line: undefined, mrt_station: undefined, near_mrt_only: false })}
                      className={`w-full text-left px-4 py-2 text-sm cursor-pointer ${
                        (filters.city || '不限') === c
                          ? `${accentText} font-semibold bg-orange-50/40`
                          : 'text-slate-700 hover:bg-slate-50'
                      }`}
                    >
                      {c}
                    </button>
                  ))}
                </div>
                {/* Col 3: Districts multi-select */}
                <div className="col-span-5 sm:col-span-6 overflow-y-auto max-h-[340px] py-1 px-2">
                  {!filters.city || filters.city === '不限' ? (
                    <div className="p-4 text-sm text-slate-400">請先選擇縣市，即可多選行政區</div>
                  ) : (
                    <>
                      <label className="flex items-center justify-between px-3 py-2 text-sm rounded-lg hover:bg-slate-50 cursor-pointer">
                        <span className={(filters.districts?.length || 0) === 0 ? `${accentText} font-semibold` : 'text-slate-700'}>
                          不限行政區
                        </span>
                        <input
                          type="checkbox"
                          checked={(filters.districts?.length || 0) === 0}
                          onChange={() => onChange({ districts: [] })}
                          className="accent-orange-500"
                        />
                      </label>
                      {(CITY_DISTRICTS[filters.city] || []).map((d) => {
                        const checked = filters.districts?.includes(d) || false;
                        return (
                          <label
                            key={d}
                            className="flex items-center justify-between px-3 py-2 text-sm rounded-lg hover:bg-slate-50 cursor-pointer"
                          >
                            <span className={checked ? `${accentText} font-semibold` : 'text-slate-700'}>{d}</span>
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() => onChange({ districts: toggleArrayItem(filters.districts, d) })}
                              className="accent-orange-500"
                            />
                          </label>
                        );
                      })}
                    </>
                  )}
                </div>
              </>
            )}

            {regionTab === 'mrt' && (
              <>
                <div className="col-span-4 sm:col-span-4 border-r border-slate-100 overflow-y-auto max-h-[340px] py-1">
                  <button
                    onClick={() => onChange({ mrt_line: undefined, mrt_station: undefined })}
                    className={`w-full text-left px-4 py-2 text-sm cursor-pointer ${!filters.mrt_line ? `${accentText} font-semibold` : 'text-slate-700'}`}
                  >
                    不限路線
                  </button>
                  {Object.keys(MRT_LINES).map((line) => (
                    <button
                      key={line}
                      onClick={() => onChange({ mrt_line: line, mrt_station: undefined, city: '不限', districts: [] })}
                      className={`w-full text-left px-4 py-2 text-sm cursor-pointer ${
                        filters.mrt_line === line ? `${accentText} font-semibold bg-orange-50/40` : 'text-slate-700 hover:bg-slate-50'
                      }`}
                    >
                      {line}
                    </button>
                  ))}
                </div>
                <div className="col-span-5 sm:col-span-6 overflow-y-auto max-h-[340px] py-1 px-2">
                  {!filters.mrt_line ? (
                    <div className="p-4 text-sm text-slate-400">請選擇捷運路線</div>
                  ) : (
                    MRT_LINES[filters.mrt_line].map((st) => (
                      <button
                        key={st}
                        onClick={() => onChange({ mrt_station: filters.mrt_station === st ? undefined : st })}
                        className={`w-full text-left px-3 py-2 text-sm rounded-lg cursor-pointer ${
                          filters.mrt_station === st ? `${accentPill} font-semibold` : 'text-slate-700 hover:bg-slate-50'
                        }`}
                      >
                        {st}
                      </button>
                    ))
                  )}
                </div>
              </>
            )}

            {regionTab === 'nearby' && (
              <div className="col-span-9 sm:col-span-10 p-5 space-y-3">
                <div className="text-sm font-semibold text-slate-800">快速篩選交通優勢物件</div>
                <label className="flex items-center gap-2.5 p-3 rounded-xl border border-slate-200 hover:border-orange-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={!!filters.near_mrt_only}
                    onChange={(e) => onChange({ near_mrt_only: e.target.checked })}
                    className="accent-orange-500 w-4 h-4"
                  />
                  <div>
                    <div className="text-sm font-medium text-slate-800">僅顯示捷運站步行 800 公尺內物件</div>
                    <div className="text-xs text-slate-500">流通性高、出租與轉售皆具抗跌保值優勢</div>
                  </div>
                </label>
              </div>
            )}
          </div>
          <div className="flex items-center justify-end gap-2 px-4 py-2.5 border-t border-slate-100 bg-slate-50">
            <button
              onClick={() => onChange({ city: '不限', districts: [], mrt_line: undefined, mrt_station: undefined, near_mrt_only: false })}
              className="px-4 py-1.5 text-sm rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 cursor-pointer"
            >
              重置
            </button>
            <button
              onClick={() => setOpenMenu(null)}
              className={`px-5 py-1.5 text-sm font-semibold rounded-lg text-white ${accentBg} cursor-pointer`}
            >
              確定 ({totalCount} 筆物件)
            </button>
          </div>
        </div>
      )}

      {/* 2. Property Type (591 Screenshot 2) */}
      {openMenu === 'type' && (
        <div className="absolute left-0 sm:left-24 top-full mt-1.5 z-40 w-full sm:w-80 bg-white border border-slate-200 rounded-2xl shadow-xl overflow-hidden">
          <div className="p-2 divide-y divide-slate-100">
            {PROPERTY_TYPES.map((pt) => {
              const checked = filters.property_types?.includes(pt) || false;
              return (
                <label key={pt} className="flex items-center justify-between px-3 py-2.5 text-sm hover:bg-slate-50 cursor-pointer">
                  <span className={checked ? `${accentText} font-semibold` : 'text-slate-700'}>{pt}</span>
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onChange({ property_types: toggleArrayItem(filters.property_types, pt) })}
                    className="accent-orange-500 w-4 h-4"
                  />
                </label>
              );
            })}
          </div>
          <div className="flex items-center justify-end gap-2 px-3 py-2.5 border-t border-slate-100 bg-slate-50">
            <button
              onClick={() => onChange({ property_types: [] })}
              className="px-3 py-1.5 text-xs rounded-lg border border-slate-300 bg-white text-slate-700 cursor-pointer"
            >
              重置
            </button>
            <button
              onClick={() => setOpenMenu(null)}
              className={`px-4 py-1.5 text-xs font-semibold rounded-lg text-white ${accentBg} cursor-pointer`}
            >
              確定 ({totalCount} 筆)
            </button>
          </div>
        </div>
      )}

      {/* Foreclosure: Auction Round */}
      {openMenu === 'round' && (
        <div className="absolute left-0 sm:left-20 top-full mt-1.5 z-40 w-full sm:w-80 bg-white border border-slate-200 rounded-2xl shadow-xl overflow-hidden">
          <div className="p-2 divide-y divide-slate-100">
            {AUCTION_ROUND_OPTIONS.map((r) => {
              const checked = filters.auction_rounds?.includes(r.value) || false;
              return (
                <label key={r.value} className="flex items-center justify-between px-3 py-2.5 text-sm hover:bg-slate-50 cursor-pointer">
                  <span className={checked ? 'text-indigo-600 font-semibold' : 'text-slate-700'}>{r.label}</span>
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onChange({ auction_rounds: toggleArrayItem(filters.auction_rounds, r.value) })}
                    className="accent-indigo-600 w-4 h-4"
                  />
                </label>
              );
            })}
          </div>
          <div className="flex items-center justify-end gap-2 px-3 py-2.5 border-t border-slate-100 bg-slate-50">
            <button onClick={() => onChange({ auction_rounds: [] })} className="px-3 py-1.5 text-xs rounded-lg border border-slate-300 bg-white cursor-pointer">重置</button>
            <button onClick={() => setOpenMenu(null)} className="px-4 py-1.5 text-xs font-semibold rounded-lg text-white bg-indigo-600 cursor-pointer">確定 ({totalCount} 筆)</button>
          </div>
        </div>
      )}

      {/* Foreclosure: Handover & Ownership */}
      {openMenu === 'handover' && (
        <div className="absolute left-0 sm:left-36 top-full mt-1.5 z-40 w-full sm:w-80 bg-white border border-slate-200 rounded-2xl shadow-xl overflow-hidden">
          <div className="p-3 space-y-3">
            <div>
              <div className="text-xs font-semibold text-slate-500 mb-2">點交狀態</div>
              <div className="flex flex-wrap gap-2">
                {HANDOVER_OPTIONS.map((h) => {
                  const active = filters.handover_statuses?.includes(h) || false;
                  return (
                    <button
                      key={h}
                      onClick={() => onChange({ handover_statuses: toggleArrayItem(filters.handover_statuses, h) })}
                      className={`px-3 py-1.5 rounded-lg text-xs font-medium border cursor-pointer ${
                        active ? 'bg-indigo-600 text-white border-indigo-600' : 'bg-white text-slate-700 border-slate-200'
                      }`}
                    >
                      {h}
                    </button>
                  );
                })}
              </div>
            </div>
            <label className="flex items-center justify-between pt-2 border-t border-slate-100 cursor-pointer">
              <div>
                <div className="text-sm font-medium text-slate-800">僅看完整產權（排除持分）</div>
                <div className="text-xs text-slate-500">避免共有人優先承買與處分困難</div>
              </div>
              <input
                type="checkbox"
                checked={!!filters.exclude_fractional}
                onChange={(e) => onChange({ exclude_fractional: e.target.checked })}
                className="accent-indigo-600 w-4 h-4"
              />
            </label>
          </div>
          <div className="flex items-center justify-end gap-2 px-3 py-2.5 border-t border-slate-100 bg-slate-50">
            <button onClick={() => onChange({ handover_statuses: [], exclude_fractional: false })} className="px-3 py-1.5 text-xs rounded-lg border border-slate-300 bg-white cursor-pointer">重置</button>
            <button onClick={() => setOpenMenu(null)} className="px-4 py-1.5 text-xs font-semibold rounded-lg text-white bg-indigo-600 cursor-pointer">確定 ({totalCount} 筆)</button>
          </div>
        </div>
      )}

      {/* 3. Price / Unit Price (591 Screenshot 3) */}
      {openMenu === 'price' && (
        <div className="absolute left-0 sm:left-40 top-full mt-1.5 z-40 w-full sm:w-[440px] bg-white border border-slate-200 rounded-2xl shadow-xl overflow-hidden">
          <div className="grid grid-cols-12 min-h-[290px]">
            <div className="col-span-4 bg-slate-50 border-r border-slate-100 py-2">
              <button
                onClick={() => setPriceTab('total')}
                className={`w-full text-left px-3.5 py-2.5 text-xs sm:text-sm font-medium cursor-pointer ${
                  priceTab === 'total' ? `bg-white ${accentText} border-r-2 border-current` : 'text-slate-600'
                }`}
              >
                {isForeclosure ? '底價(萬/套)' : '售價(萬/套)'}
              </button>
              <button
                onClick={() => setPriceTab('unit')}
                className={`w-full text-left px-3.5 py-2.5 text-xs sm:text-sm font-medium cursor-pointer ${
                  priceTab === 'unit' ? `bg-white ${accentText} border-r-2 border-current` : 'text-slate-600'
                }`}
              >
                單價(萬/坪)
              </button>
            </div>
            <div className="col-span-8 p-3 space-y-2 max-h-[340px] overflow-y-auto">
              {priceTab === 'total' ? (
                <>
                  {PRICE_PRESETS.map((p) => {
                    const active = filters.min_price_wan === p.min && filters.max_price_wan === p.max;
                    return (
                      <button
                        key={p.label}
                        onClick={() => onChange({ min_price_wan: p.min, max_price_wan: p.max })}
                        className={`w-full text-left px-3 py-1.5 rounded-lg text-sm cursor-pointer ${
                          active ? `${accentPill} font-semibold` : 'text-slate-700 hover:bg-slate-50'
                        }`}
                      >
                        {p.label}
                      </button>
                    );
                  })}
                  <div className="pt-2 border-t border-slate-100">
                    <div className="text-xs text-slate-500 mb-1.5">自訂總價（萬）</div>
                    <div className="flex items-center gap-2">
                      <input
                        type="number"
                        placeholder="最低"
                        value={filters.min_price_wan ?? ''}
                        onChange={(e) => onChange({ min_price_wan: e.target.value ? Number(e.target.value) : undefined })}
                        className="w-full px-2.5 py-1.5 text-sm border border-slate-200 rounded-lg"
                      />
                      <span className="text-slate-400">-</span>
                      <input
                        type="number"
                        placeholder="最高"
                        value={filters.max_price_wan ?? ''}
                        onChange={(e) => onChange({ max_price_wan: e.target.value ? Number(e.target.value) : undefined })}
                        className="w-full px-2.5 py-1.5 text-sm border border-slate-200 rounded-lg"
                      />
                    </div>
                  </div>
                </>
              ) : (
                <>
                  {UNIT_PRICE_PRESETS.map((p) => {
                    const active = filters.min_unit_price_wan === p.min && filters.max_unit_price_wan === p.max;
                    return (
                      <button
                        key={p.label}
                        onClick={() => onChange({ min_unit_price_wan: p.min, max_unit_price_wan: p.max })}
                        className={`w-full text-left px-3 py-1.5 rounded-lg text-sm cursor-pointer ${
                          active ? `${accentPill} font-semibold` : 'text-slate-700 hover:bg-slate-50'
                        }`}
                      >
                        {p.label}
                      </button>
                    );
                  })}
                  <div className="pt-2 border-t border-slate-100">
                    <div className="text-xs text-slate-500 mb-1.5">自訂純屋單價（萬/坪）</div>
                    <div className="flex items-center gap-2">
                      <input
                        type="number"
                        placeholder="最低"
                        value={filters.min_unit_price_wan ?? ''}
                        onChange={(e) => onChange({ min_unit_price_wan: e.target.value ? Number(e.target.value) : undefined })}
                        className="w-full px-2.5 py-1.5 text-sm border border-slate-200 rounded-lg"
                      />
                      <span className="text-slate-400">-</span>
                      <input
                        type="number"
                        placeholder="最高"
                        value={filters.max_unit_price_wan ?? ''}
                        onChange={(e) => onChange({ max_unit_price_wan: e.target.value ? Number(e.target.value) : undefined })}
                        className="w-full px-2.5 py-1.5 text-sm border border-slate-200 rounded-lg"
                      />
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
          <div className="flex items-center justify-end gap-2 px-4 py-2.5 border-t border-slate-100 bg-slate-50">
            <button
              onClick={() => onChange({ min_price_wan: undefined, max_price_wan: undefined, min_unit_price_wan: undefined, max_unit_price_wan: undefined })}
              className="px-3 py-1.5 text-xs rounded-lg border border-slate-300 bg-white cursor-pointer"
            >
              重置
            </button>
            <button onClick={() => setOpenMenu(null)} className={`px-4 py-1.5 text-xs font-semibold rounded-lg text-white ${accentBg} cursor-pointer`}>
              確定 ({totalCount} 筆)
            </button>
          </div>
        </div>
      )}

      {/* 4. More Filters Panel (Full 591 Screenshots 4, 5, 6 + Foreclosure extra) */}
      {openMenu === 'more' && (
        <div className="absolute left-0 right-0 top-full mt-1.5 z-40 bg-white border border-slate-200 rounded-2xl shadow-2xl overflow-hidden">
          <div className="p-4 sm:p-5 max-h-[65vh] overflow-y-auto space-y-5">
            {isForeclosure && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pb-4 border-b border-slate-100">
                <div>
                  <div className="text-xs font-bold text-slate-700 mb-2">建物型態</div>
                  <div className="flex flex-wrap gap-1.5">
                    {PROPERTY_TYPES.map((pt) => {
                      const active = filters.property_types?.includes(pt) || false;
                      return (
                        <button
                          key={pt}
                          onClick={() => onChange({ property_types: toggleArrayItem(filters.property_types, pt) })}
                          className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
                            active ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                          }`}
                        >
                          {pt}
                        </button>
                      );
                    })}
                  </div>
                </div>
                <div>
                  <div className="text-xs font-bold text-slate-700 mb-2">地方法院與開標日期</div>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                    <select
                      value={filters.court_name || ''}
                      onChange={(e) => onChange({ court_name: e.target.value || undefined })}
                      className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
                    >
                      <option value="">不限法院</option>
                      {COURT_OPTIONS.map((c) => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                    </select>
                    <input
                      type="date"
                      value={filters.auction_date_from || ''}
                      onChange={(e) => onChange({ auction_date_from: e.target.value || undefined })}
                      className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg"
                    />
                    <input
                      type="date"
                      value={filters.auction_date_to || ''}
                      onChange={(e) => onChange({ auction_date_to: e.target.value || undefined })}
                      className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg"
                    />
                  </div>
                </div>
              </div>
            )}

            {/* 格局 & 衛浴數 */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <div className="text-xs font-bold text-slate-700 mb-2">格局</div>
                <div className="flex flex-wrap gap-2">
                  {ROOM_OPTIONS.map((r) => {
                    const active = filters.rooms?.includes(r.value) || false;
                    return (
                      <button
                        key={r.value}
                        onClick={() => onChange({ rooms: toggleArrayItem(filters.rooms, r.value) })}
                        className={`px-3.5 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
                          active ? `${accentBg} text-white` : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                        }`}
                      >
                        {r.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <div className="text-xs font-bold text-slate-700 mb-2">衛浴數</div>
                <div className="flex flex-wrap gap-2">
                  {BATHROOM_OPTIONS.map((b) => {
                    const active = filters.bathrooms?.includes(b.value) || false;
                    return (
                      <button
                        key={b.value}
                        onClick={() => onChange({ bathrooms: toggleArrayItem(filters.bathrooms, b.value) })}
                        className={`px-3.5 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
                          active ? `${accentBg} text-white` : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                        }`}
                      >
                        {b.label}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>

            {/* 坪數 */}
            <div>
              <div className="text-xs font-bold text-slate-700 mb-2">坪數</div>
              <div className="flex items-center gap-2 max-w-xs mb-2.5">
                <input
                  type="number"
                  placeholder="最小坪"
                  value={filters.min_area_ping ?? ''}
                  onChange={(e) => onChange({ min_area_ping: e.target.value ? Number(e.target.value) : undefined })}
                  className="w-full px-3 py-1.5 text-xs border border-slate-200 rounded-lg"
                />
                <span className="text-slate-400">-</span>
                <input
                  type="number"
                  placeholder="最大坪"
                  value={filters.max_area_ping ?? ''}
                  onChange={(e) => onChange({ max_area_ping: e.target.value ? Number(e.target.value) : undefined })}
                  className="w-full px-3 py-1.5 text-xs border border-slate-200 rounded-lg"
                />
              </div>
              <div className="flex flex-wrap gap-1.5">
                {AREA_PRESETS.map((a) => {
                  const active = filters.min_area_ping === a.min && filters.max_area_ping === a.max;
                  return (
                    <button
                      key={a.label}
                      onClick={() =>
                        onChange(
                          active
                            ? { min_area_ping: undefined, max_area_ping: undefined }
                            : { min_area_ping: a.min, max_area_ping: a.max }
                        )
                      }
                      className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
                        active ? `${accentBg} text-white` : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                      }`}
                    >
                      {a.label}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* 樓層 & 屋齡 */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <div className="text-xs font-bold text-slate-700 mb-2">樓層</div>
                <div className="flex items-center gap-2 max-w-xs mb-2">
                  <input
                    type="number"
                    placeholder="最低樓層"
                    value={filters.min_floor ?? ''}
                    onChange={(e) => onChange({ min_floor: e.target.value ? Number(e.target.value) : undefined })}
                    className="w-full px-3 py-1.5 text-xs border border-slate-200 rounded-lg"
                  />
                  <span className="text-slate-400">-</span>
                  <input
                    type="number"
                    placeholder="最高樓層"
                    value={filters.max_floor ?? ''}
                    onChange={(e) => onChange({ max_floor: e.target.value ? Number(e.target.value) : undefined })}
                    className="w-full px-3 py-1.5 text-xs border border-slate-200 rounded-lg"
                  />
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {FLOOR_PRESETS.map((fp) => {
                    const active = filters.floor_presets?.includes(fp.value) || false;
                    return (
                      <button
                        key={fp.value}
                        onClick={() => onChange({ floor_presets: toggleArrayItem(filters.floor_presets, fp.value) })}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
                          active ? `${accentBg} text-white` : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                        }`}
                      >
                        {fp.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <div className="text-xs font-bold text-slate-700 mb-2">屋齡</div>
                <div className="flex flex-wrap gap-1.5">
                  {AGE_RANGES.map((ar) => {
                    const active = filters.age_ranges?.includes(ar.value) || false;
                    return (
                      <button
                        key={ar.value}
                        onClick={() => onChange({ age_ranges: toggleArrayItem(filters.age_ranges, ar.value) })}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
                          active ? `${accentBg} text-white` : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                        }`}
                      >
                        {ar.label}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>

            {/* Market-only: 刊登時間, 裝潢程度, 來源, 其他, 車位類型 */}
            {!isForeclosure && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-3 border-t border-slate-100">
                <div>
                  <div className="text-xs font-bold text-slate-700 mb-2">刊登時間</div>
                  <div className="flex flex-wrap gap-1.5">
                    {LISTED_TIME_OPTIONS.map((lt) => {
                      const active = filters.listed_within_days === lt.value;
                      return (
                        <button
                          key={lt.value}
                          onClick={() => onChange({ listed_within_days: active ? undefined : lt.value })}
                          className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
                            active ? `${accentBg} text-white` : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                          }`}
                        >
                          {lt.label}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div>
                  <div className="text-xs font-bold text-slate-700 mb-2">裝潢程度</div>
                  <div className="flex flex-wrap gap-1.5">
                    {DECORATION_OPTIONS.map((dec) => {
                      const active = filters.decorations?.includes(dec) || false;
                      return (
                        <button
                          key={dec}
                          onClick={() => onChange({ decorations: toggleArrayItem(filters.decorations, dec) })}
                          className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
                            active ? `${accentBg} text-white` : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                          }`}
                        >
                          {dec}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div>
                  <div className="text-xs font-bold text-slate-700 mb-2">來源</div>
                  <div className="flex flex-wrap gap-1.5">
                    {SOURCE_ROLE_OPTIONS.map((sr) => {
                      const active = filters.source_roles?.includes(sr) || false;
                      return (
                        <button
                          key={sr}
                          onClick={() => onChange({ source_roles: toggleArrayItem(filters.source_roles, sr) })}
                          className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
                            active ? `${accentBg} text-white` : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                          }`}
                        >
                          {sr}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div>
                  <div className="text-xs font-bold text-slate-700 mb-2">其他與車位類型</div>
                  <div className="flex flex-wrap gap-1.5 mb-2">
                    <button
                      onClick={() => onChange({ has_parking: filters.has_parking ? undefined : true })}
                      className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
                        filters.has_parking ? `${accentBg} text-white` : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                      }`}
                    >
                      有車位
                    </button>
                    <button
                      onClick={() => onChange({ has_balcony: filters.has_balcony ? undefined : true })}
                      className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
                        filters.has_balcony ? `${accentBg} text-white` : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                      }`}
                    >
                      有陽台
                    </button>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {PARKING_TYPE_OPTIONS.map((pt) => {
                      const active = filters.parking_types?.includes(pt) || false;
                      return (
                        <button
                          key={pt}
                          onClick={() => onChange({ parking_types: toggleArrayItem(filters.parking_types, pt) })}
                          className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
                            active ? `${accentBg} text-white` : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                          }`}
                        >
                          {pt}
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>
            )}

            {/* Valuation Confidence Filter */}
            <div className="pt-3 border-t border-slate-100">
              <div className="text-xs font-bold text-slate-700 mb-2">實登比對可信度</div>
              <div className="flex flex-wrap gap-2">
                {[
                  { label: '高可信度（同社區實登）', value: 'high' },
                  { label: '中可信度（周邊500m）', value: 'medium' },
                  { label: '低可信度（同區參考）', value: 'low' },
                ].map((c) => {
                  const active = filters.confidence_levels?.includes(c.value) || false;
                  return (
                    <button
                      key={c.value}
                      onClick={() => onChange({ confidence_levels: toggleArrayItem(filters.confidence_levels, c.value) })}
                      className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
                        active ? `${accentBg} text-white` : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                      }`}
                    >
                      {c.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          <div className="flex items-center justify-end gap-2 px-5 py-3 border-t border-slate-100 bg-slate-50">
            <button onClick={onReset} className="px-4 py-1.5 text-sm rounded-lg border border-slate-300 bg-white text-slate-700 cursor-pointer">
              全部重置
            </button>
            <button onClick={() => setOpenMenu(null)} className={`px-6 py-1.5 text-sm font-semibold rounded-lg text-white ${accentBg} cursor-pointer`}>
              確定 ({totalCount} 筆物件)
            </button>
          </div>
        </div>
      )}

      {/* 5. Sort Dropdown */}
      {openMenu === 'sort' && (
        <div className="absolute right-0 top-full mt-1.5 z-40 w-56 bg-white border border-slate-200 rounded-xl shadow-xl py-1 overflow-hidden">
          {sortOptions.map((opt) => (
            <button
              key={opt.value}
              onClick={() => {
                onChange({ sort_by: opt.value });
                setOpenMenu(null);
              }}
              className={`w-full text-left px-4 py-2 text-xs sm:text-sm cursor-pointer ${
                filters.sort_by === opt.value ? `${accentText} font-semibold bg-slate-50` : 'text-slate-700 hover:bg-slate-50'
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      )}

      {/* Active Filter Summary Chips (if any) */}
      {(filters.city && filters.city !== '不限') ||
      (filters.property_types?.length || 0) > 0 ||
      (filters.auction_rounds?.length || 0) > 0 ||
      (filters.handover_statuses?.length || 0) > 0 ||
      filters.exclude_fractional ? (
        <div className="px-3 pb-2.5 flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-2">
          <span className="text-[11px] text-slate-400">已選條件：</span>
          {filters.city && filters.city !== '不限' && (
            <span className="inline-flex items-center gap-1 text-xs bg-slate-100 text-slate-700 px-2 py-0.5 rounded-full">
              {filters.city}
              {filters.districts?.length ? ` (${filters.districts.join('、')})` : ''}
              <X className="w-3 h-3 cursor-pointer" onClick={() => onChange({ city: '不限', districts: [] })} />
            </span>
          )}
          {filters.property_types?.map((pt) => (
            <span key={pt} className="inline-flex items-center gap-1 text-xs bg-slate-100 text-slate-700 px-2 py-0.5 rounded-full">
              {pt}
              <X className="w-3 h-3 cursor-pointer" onClick={() => onChange({ property_types: toggleArrayItem(filters.property_types, pt) })} />
            </span>
          ))}
          {filters.auction_rounds?.map((r) => (
            <span key={r} className="inline-flex items-center gap-1 text-xs bg-indigo-50 text-indigo-700 px-2 py-0.5 rounded-full">
              {AUCTION_ROUND_OPTIONS.find((x) => x.value === r)?.label}
              <X className="w-3 h-3 cursor-pointer" onClick={() => onChange({ auction_rounds: toggleArrayItem(filters.auction_rounds, r) })} />
            </span>
          ))}
          {filters.handover_statuses?.map((h) => (
            <span key={h} className="inline-flex items-center gap-1 text-xs bg-indigo-50 text-indigo-700 px-2 py-0.5 rounded-full">
              {h}
              <X className="w-3 h-3 cursor-pointer" onClick={() => onChange({ handover_statuses: toggleArrayItem(filters.handover_statuses, h) })} />
            </span>
          ))}
          {filters.exclude_fractional && (
            <span className="inline-flex items-center gap-1 text-xs bg-emerald-50 text-emerald-700 px-2 py-0.5 rounded-full">
              排除持分
              <X className="w-3 h-3 cursor-pointer" onClick={() => onChange({ exclude_fractional: false })} />
            </span>
          )}
        </div>
      ) : null}
    </div>
  );
};
