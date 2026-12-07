import React from 'react';
import {
  AlertTriangle,
  ArrowDown,
  CalendarClock,
  CheckCircle2,
  ExternalLink,
  Gavel,
  Heart,
  MapPin,
  Sparkles,
  Train,
} from 'lucide-react';
import type { Listing } from '../types';

interface ListingCardProps {
  listing: Listing;
  onSelect: (id: number) => void;
  onToggleFavorite: (listing: Listing, e: React.MouseEvent) => void;
}

const ROUND_LABELS: Record<number, string> = {
  1: '一拍',
  2: '二拍',
  3: '三拍',
  4: '應買',
};

const CONFIDENCE_BADGE: Record<string, { label: string; cls: string }> = {
  high: { label: '高可信實登', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  medium: { label: '中可信實登', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  low: { label: '區域參考', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
};

export const ListingCard: React.FC<ListingCardProps> = ({
  listing,
  onSelect,
  onToggleFavorite,
}) => {
  const isForeclosure = listing.market_type === 'foreclosure';
  const isBargain = listing.below_market_wan >= 3;
  const isSuperBargain = listing.below_market_wan >= 10;
  const conf = CONFIDENCE_BADGE[listing.valuation_confidence] || CONFIDENCE_BADGE.low;

  const scoreColor =
    listing.investment_score >= 85
      ? 'bg-emerald-600 text-white'
      : listing.investment_score >= 70
      ? 'bg-orange-500 text-white'
      : 'bg-slate-700 text-white';

  return (
    <article
      onClick={() => onSelect(listing.id)}
      className={`group bg-white rounded-2xl border transition-all duration-200 cursor-pointer overflow-hidden flex flex-col sm:flex-row hover:shadow-md ${
        isSuperBargain && listing.risk_flags.length === 0
          ? 'border-orange-300 ring-1 ring-orange-100'
          : 'border-slate-200 hover:border-slate-300'
      }`}
    >
      {/* Left Thumbnail */}
      <div className="relative sm:w-56 md:w-64 h-44 sm:h-auto shrink-0 bg-slate-100 overflow-hidden">
        <img
          src={listing.image_url}
          alt={listing.title}
          loading="lazy"
          className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
        />
        {/* Top-left Market Badge */}
        <div className="absolute top-2.5 left-2.5 flex items-center gap-1.5">
          {isForeclosure ? (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-xs font-bold bg-indigo-600 text-white shadow-xs">
              <Gavel className="w-3 h-3" />
              {ROUND_LABELS[listing.auction_round] || '法拍'}
            </span>
          ) : (
            <span
              className={`px-2 py-0.5 rounded-md text-xs font-bold text-white shadow-xs ${
                listing.market_type === 'new_built' ? 'bg-teal-600' : 'bg-orange-500'
              }`}
            >
              {listing.market_type === 'new_built' ? '新成屋' : '中古屋'}
            </span>
          )}
          {isSuperBargain && listing.risk_flags.length === 0 && (
            <span className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded-md text-xs font-bold bg-rose-600 text-white shadow-xs">
              <Sparkles className="w-3 h-3" />
              破盤精選
            </span>
          )}
        </div>

        {/* Top-right Favorite Heart */}
        <button
          onClick={(e) => onToggleFavorite(listing, e)}
          className="absolute top-2.5 right-2.5 w-8 h-8 rounded-full bg-white/90 hover:bg-white flex items-center justify-center shadow-sm transition-transform active:scale-90 cursor-pointer"
          title={listing.is_favorite ? '取消收藏' : '加入收藏追蹤'}
        >
          <Heart
            className={`w-4 h-4 ${
              listing.is_favorite ? 'fill-rose-500 text-rose-500' : 'text-slate-500'
            }`}
          />
        </button>

        {/* Bottom-left Investor Score */}
        <div className={`absolute bottom-2.5 left-2.5 px-2 py-0.5 rounded-lg text-xs font-bold shadow-sm ${scoreColor}`}>
          投資評分 {listing.investment_score}
        </div>
      </div>

      {/* Right Content */}
      <div className="flex-1 p-3.5 sm:p-4 flex flex-col justify-between gap-2.5 min-w-0">
        <div>
          {/* Title & Original Platform Link */}
          <div className="flex items-start justify-between gap-2">
            <h3 className="font-bold text-slate-900 text-sm sm:text-base leading-snug line-clamp-2 group-hover:text-orange-600 transition-colors">
              {listing.title}
            </h3>
            {listing.source_url && (
              <a
                href={listing.source_url}
                target="_blank"
                rel="noopener noreferrer"
                onClick={(e) => e.stopPropagation()}
                className="shrink-0 inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-orange-500 hover:text-white text-slate-700 text-xs font-semibold transition-colors"
                title={`前往 ${listing.source_name} 查看原物件網頁`}
              >
                <span>原網頁</span>
                <ExternalLink className="w-3 h-3" />
              </a>
            )}
          </div>

          {/* Core Specs Row */}
          <div className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-600">
            <span className="font-semibold text-slate-800">
              {listing.rooms}房{listing.living_rooms}廳{listing.bathrooms}衛
            </span>
            <span className="text-slate-300">|</span>
            <span>建坪 {listing.total_area_ping}坪</span>
            {listing.parking_area_ping > 0 && (
              <span className="text-slate-400">(純屋 {listing.house_area_ping}坪)</span>
            )}
            <span className="text-slate-300">|</span>
            <span>{listing.floor_label}</span>
            <span className="text-slate-300">|</span>
            <span>屋齡 {listing.age_years}年</span>
            <span className="text-slate-300">|</span>
            <span>{listing.property_type}</span>
          </div>

          {/* Location & MRT */}
          <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
            <span className="inline-flex items-center gap-1">
              <MapPin className="w-3.5 h-3.5 text-slate-400" />
              {listing.city} {listing.district}
              {listing.community_name && (
                <strong className="text-slate-700 font-medium">・{listing.community_name}</strong>
              )}
            </span>
            {listing.mrt_station && listing.mrt_distance_m <= 1200 && (
              <span className="inline-flex items-center gap-1 text-sky-700 bg-sky-50 px-1.5 py-0.5 rounded">
                <Train className="w-3 h-3" />
                {listing.mrt_station} {listing.mrt_distance_m}m
              </span>
            )}
          </div>

          {/* Foreclosure Specific Metadata Strip */}
          {isForeclosure && (
            <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
              <span
                className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md font-semibold ${
                  listing.handover_status === '點交'
                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                    : listing.handover_status === '部分點交'
                    ? 'bg-amber-50 text-amber-700 border border-amber-200'
                    : 'bg-rose-50 text-rose-700 border border-rose-200'
                }`}
              >
                <CheckCircle2 className="w-3 h-3" />
                {listing.handover_status}
              </span>
              <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700">
                保證金 {Math.round(listing.deposit_wan).toLocaleString()} 萬
              </span>
              {listing.auction_date && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-indigo-50 text-indigo-700 font-medium">
                  <CalendarClock className="w-3 h-3" />
                  開標 {listing.auction_date}
                  {listing.days_until_auction !== null && listing.days_until_auction >= 0 && (
                    <strong>（倒數 {listing.days_until_auction} 天）</strong>
                  )}
                </span>
              )}
            </div>
          )}

          {/* Tags & Risk Flags */}
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            {listing.risk_flags.map((rf) => (
              <span
                key={rf}
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-bold bg-rose-100 text-rose-700 border border-rose-200"
              >
                <AlertTriangle className="w-3 h-3" />
                注意：{rf}
              </span>
            ))}
            <span className={`px-2 py-0.5 rounded text-[11px] font-medium border ${conf.cls}`}>
              {conf.label}
            </span>
            {!isForeclosure && (
              <span className="px-2 py-0.5 rounded text-[11px] bg-slate-100 text-slate-600">
                {listing.decoration}
              </span>
            )}
            {listing.has_parking && (
              <span className="px-2 py-0.5 rounded text-[11px] bg-slate-100 text-slate-600">
                {listing.parking_type}車位
              </span>
            )}
            {listing.tags.slice(0, 3).map((t) => (
              <span key={t} className="px-2 py-0.5 rounded text-[11px] bg-orange-50 text-orange-700">
                {t}
              </span>
            ))}
          </div>
        </div>

        {/* Bottom: Price & Below-Market Valuation Banner */}
        <div className="pt-2.5 border-t border-slate-100 flex flex-col sm:flex-row sm:items-end justify-between gap-2">
          <div>
            <div className="flex items-baseline gap-2">
              <span className="text-xl sm:text-2xl font-extrabold text-rose-600 tracking-tight">
                {Math.round(listing.total_price_wan).toLocaleString()}
                <span className="text-xs font-semibold ml-0.5">萬</span>
              </span>
              {listing.original_price_wan > listing.total_price_wan && (
                <span className="text-xs text-slate-400 line-through">
                  原 {Math.round(listing.original_price_wan).toLocaleString()}萬
                </span>
              )}
              <span className="text-xs font-semibold text-slate-700 bg-slate-100 px-2 py-0.5 rounded">
                純屋 {listing.house_unit_price_wan} 萬/坪
              </span>
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5">
              修正實登行情：{listing.adjusted_market_unit_price_wan} 萬/坪（{listing.valuation_basis}）
            </div>
          </div>

          {/* Below-Market Spread Highlight Pill */}
          {isBargain ? (
            <div className="inline-flex flex-wrap items-center gap-2 px-3 py-1.5 rounded-xl bg-gradient-to-r from-emerald-50 to-teal-50 border border-emerald-200 text-emerald-800">
              <span className="inline-flex items-center gap-0.5 text-xs sm:text-sm font-extrabold text-emerald-700">
                <ArrowDown className="w-4 h-4 stroke-[2.5]" />
                低於行情 {listing.below_market_wan} 萬/坪
              </span>
              <span className="text-xs font-bold px-1.5 py-0.5 rounded bg-emerald-600 text-white">
                -{listing.below_market_pct}%
              </span>
              <span className="text-xs font-semibold text-teal-800">
                估省 {Math.round(listing.potential_spread_wan).toLocaleString()} 萬
              </span>
            </div>
          ) : (
            <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-100 text-slate-600 text-xs">
              {listing.below_market_wan > 0
                ? `略低於行情 ${listing.below_market_wan} 萬/坪`
                : `高於修正行情 ${Math.abs(listing.below_market_wan)} 萬/坪`}
            </div>
          )}
        </div>
      </div>
    </article>
  );
};
