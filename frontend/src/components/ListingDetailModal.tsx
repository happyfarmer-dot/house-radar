import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowDown,
  Award,
  Building2,
  CalendarClock,
  CheckCircle2,
  ExternalLink,
  Gavel,
  Heart,
  History,
  Info,
  MapPin,
  ShieldAlert,
  Sparkles,
  TrendingDown,
  X,
} from 'lucide-react';
import { api } from '../api';
import type { AiAnalysisReport, Listing, ListingDetailResponse } from '../types';

interface ListingDetailModalProps {
  listingId: number | null;
  onClose: () => void;
  onToggleFavorite: (listing: Listing, e?: React.MouseEvent) => void;
}

const ROUND_LABELS: Record<number, string> = {
  1: '一拍',
  2: '二拍',
  3: '三拍',
  4: '應買／特拍',
};

export const ListingDetailModal: React.FC<ListingDetailModalProps> = ({
  listingId,
  onClose,
  onToggleFavorite,
}) => {
  const [data, setData] = useState<ListingDetailResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [aiReport, setAiReport] = useState<AiAnalysisReport | null>(null);
  const [aiLoading, setAiLoading] = useState(false);

  useEffect(() => {
    setAiReport(null);
    if (!listingId) {
      setData(null);
      return;
    }
    setLoading(true);
    api
      .getListingDetail(listingId)
      .then((res) => setData(res))
      .catch((err) => console.error(err))
      .finally(() => setLoading(false));
  }, [listingId]);

  const handleRunAi = async () => {
    if (!listingId) return;
    setAiLoading(true);
    try {
      const report = await api.analyzeListing(listingId);
      setAiReport(report);
    } catch (err) {
      console.error(err);
    } finally {
      setAiLoading(false);
    }
  };

  if (!listingId) return null;

  const listing = data?.listing;
  const details = listing?.valuation_details;

  return (
    <div
      className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-2 sm:p-4 overflow-y-auto"
      onClick={onClose}
    >
      <div
        className="bg-white w-full max-w-4xl max-h-[92vh] rounded-2xl shadow-2xl overflow-hidden flex flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Top Modal Header */}
        <div className="flex items-center justify-between px-4 sm:px-6 py-3.5 border-b border-slate-200 bg-slate-50">
          <div className="flex items-center gap-2 min-w-0">
            {listing?.market_type === 'foreclosure' ? (
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-md text-xs font-bold bg-indigo-600 text-white shrink-0">
                <Gavel className="w-3.5 h-3.5" />
                法拍屋・{ROUND_LABELS[listing.auction_round] || ''}
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-md text-xs font-bold bg-orange-500 text-white shrink-0">
                <Building2 className="w-3.5 h-3.5" />
                {listing?.market_type === 'new_built' ? '新成屋' : '中古屋'}
              </span>
            )}
            <h2 className="font-bold text-slate-900 text-sm sm:text-base truncate">
              {listing?.title || '載入中...'}
            </h2>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {listing?.source_url && (
              <a
                href={listing.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold bg-orange-500 hover:bg-orange-600 text-white shadow-xs transition-colors"
              >
                <span>前往{listing.source_name}看屋</span>
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
            )}
            {listing && (
              <button
                onClick={(e) => {
                  onToggleFavorite(listing, e);
                  setData((prev) =>
                    prev ? { ...prev, listing: { ...prev.listing, is_favorite: !prev.listing.is_favorite } } : prev
                  );
                }}
                className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold border cursor-pointer ${
                  listing.is_favorite
                    ? 'bg-rose-50 text-rose-600 border-rose-200'
                    : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                }`}
              >
                <Heart className={`w-3.5 h-3.5 ${listing.is_favorite ? 'fill-rose-500 text-rose-500' : ''}`} />
                {listing.is_favorite ? '已收藏' : '收藏追蹤'}
              </button>
            )}
            <button
              onClick={onClose}
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/70 cursor-pointer"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-6">
          {loading || !listing ? (
            <div className="py-16 text-center text-slate-500 text-sm">正在載入完整實登估價拆解...</div>
          ) : (
            <>
              {/* Hero Summary Grid */}
              <div className="grid grid-cols-1 md:grid-cols-12 gap-5">
                <div className="md:col-span-5">
                  <img
                    src={listing.image_url}
                    alt={listing.title}
                    className="w-full h-56 object-cover rounded-xl border border-slate-200"
                  />
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {listing.risk_flags.map((rf) => (
                      <span
                        key={rf}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-bold bg-rose-100 text-rose-700 border border-rose-200"
                      >
                        <AlertTriangle className="w-3.5 h-3.5" />
                        風險標記：{rf}
                      </span>
                    ))}
                    {listing.tags.map((t) => (
                      <span key={t} className="px-2 py-0.5 rounded-md text-xs bg-slate-100 text-slate-700">
                        #{t}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="md:col-span-7 space-y-3">
                  <div className="flex flex-wrap items-baseline gap-3">
                    <div className="text-3xl font-extrabold text-rose-600">
                      {Math.round(listing.total_price_wan).toLocaleString()}
                      <span className="text-sm font-semibold ml-1">萬</span>
                    </div>
                    <div className="text-sm font-semibold text-slate-700 bg-slate-100 px-2.5 py-1 rounded-lg">
                      拆算純屋 {listing.house_unit_price_wan} 萬/坪
                    </div>
                    <div className="text-xs text-slate-400">
                      (表定總坪單價 {listing.raw_unit_price_wan} 萬/坪)
                    </div>
                  </div>

                  {/* Key Valuation Metrics Cards */}
                  <div className="grid grid-cols-3 gap-2.5">
                    <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200">
                      <div className="text-[11px] text-emerald-700 font-medium">低於修正行情</div>
                      <div className="text-lg font-extrabold text-emerald-700 flex items-center gap-0.5 mt-0.5">
                        {listing.below_market_wan > 0 && <ArrowDown className="w-4 h-4" />}
                        {listing.below_market_wan} 萬/坪
                      </div>
                      <div className="text-[11px] text-emerald-600 font-semibold">
                        {listing.below_market_pct > 0 ? `-${listing.below_market_pct}%` : `+${Math.abs(listing.below_market_pct)}%`}
                      </div>
                    </div>

                    <div className="p-3 rounded-xl bg-teal-50 border border-teal-200">
                      <div className="text-[11px] text-teal-700 font-medium">預估潛在價差</div>
                      <div className="text-lg font-extrabold text-teal-700 mt-0.5">
                        {Math.round(listing.potential_spread_wan).toLocaleString()} 萬
                      </div>
                      <div className="text-[11px] text-teal-600">純屋 {listing.house_area_ping} 坪試算</div>
                    </div>

                    <div className="p-3 rounded-xl bg-orange-50 border border-orange-200">
                      <div className="text-[11px] text-orange-700 font-medium flex items-center gap-1">
                        <Award className="w-3.5 h-3.5" />
                        投資評分
                      </div>
                      <div className="text-lg font-extrabold text-orange-600 mt-0.5">
                        {listing.investment_score} / 100
                      </div>
                      <div className="text-[11px] text-orange-600">
                        可信度：{listing.valuation_confidence === 'high' ? '高（同社區）' : listing.valuation_confidence === 'medium' ? '中（周邊）' : '低（同區）'}
                      </div>
                    </div>
                  </div>

                  {/* Specs Table */}
                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs bg-slate-50 p-3 rounded-xl border border-slate-100">
                    <div><span className="text-slate-400">格局：</span><strong>{listing.rooms}房{listing.living_rooms}廳{listing.bathrooms}衛</strong></div>
                    <div><span className="text-slate-400">建坪：</span><strong>{listing.total_area_ping} 坪</strong></div>
                    <div><span className="text-slate-400">純屋坪：</span><strong>{listing.house_area_ping} 坪</strong></div>
                    <div><span className="text-slate-400">樓層：</span><strong>{listing.floor_label}</strong></div>
                    <div><span className="text-slate-400">屋齡：</span><strong>{listing.age_years} 年</strong></div>
                    <div><span className="text-slate-400">型態：</span><strong>{listing.property_type}</strong></div>
                    <div><span className="text-slate-400">裝潢：</span><strong>{listing.decoration}</strong></div>
                    <div><span className="text-slate-400">車位：</span><strong>{listing.parking_type}</strong></div>
                    <div><span className="text-slate-400">來源：</span><strong>{listing.source_role} ({listing.source_name})</strong></div>
                  </div>

                  <div className="text-xs text-slate-600 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      <MapPin className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                      <span>{listing.address}（{listing.community_name || '獨立建物'}）</span>
                    </div>
                    <a
                      href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(listing.address || `${listing.city}${listing.district}`)}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-sky-50 hover:bg-sky-100 text-sky-700 font-semibold border border-sky-200 transition-colors"
                    >
                      <MapPin className="w-3 h-3" />
                      Google 街景／生活圈
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  </div>
                </div>
              </div>

              {/* Gemini AI Risk & Negotiation Advisor Panel */}
              <div className="p-4 rounded-2xl bg-gradient-to-r from-violet-50 via-indigo-50/70 to-sky-50 border border-indigo-200 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Sparkles className="w-4.5 h-4.5 text-indigo-600" />
                    <h3 className="font-bold text-indigo-950 text-sm sm:text-base">AI 看屋風險與議價助手</h3>
                  </div>
                  <button
                    onClick={handleRunAi}
                    disabled={aiLoading}
                    className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold shadow-xs transition-colors cursor-pointer disabled:opacity-50"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    {aiLoading ? 'AI 分析中...' : aiReport ? '重新產生分析' : '一鍵生成出價與風險報告'}
                  </button>
                </div>

                {aiReport ? (
                  <div className="space-y-2.5 text-xs bg-white/90 rounded-xl p-3.5 border border-indigo-100">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-extrabold text-indigo-900 text-sm">結論：{aiReport.verdict}</span>
                      <span className="px-2.5 py-1 rounded-lg bg-emerald-100 text-emerald-800 font-bold">
                        建議出價區間：{aiReport.suggested_bid_range_wan[0].toLocaleString()} ～ {aiReport.suggested_bid_range_wan[1].toLocaleString()} 萬
                      </span>
                    </div>
                    <p className="text-slate-700 leading-relaxed">{aiReport.summary}</p>
                    <div>
                      <div className="font-bold text-slate-800 mb-1">看屋必查風險清單：</div>
                      <ul className="list-disc pl-4 space-y-1 text-slate-600">
                        {aiReport.risk_checklist.map((r, i) => (
                          <li key={i}>{r}</li>
                        ))}
                      </ul>
                    </div>
                    <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-950">
                      <span className="font-bold block mb-0.5">實戰議價話術：</span>
                      <span>{aiReport.negotiation_script}</span>
                    </div>
                    <div className="text-[10px] text-slate-400 text-right">分析引擎：{aiReport.powered_by}</div>
                  </div>
                ) : (
                  <p className="text-xs text-indigo-800/80">
                    點擊右上角按鈕，系統將結合實價登錄價差、屋齡與風險標記，自動產出建議出價區間、看屋檢查清單與實戰議價話術。
                  </p>
                )}
              </div>

              {/* Foreclosure Official Info Box */}
              {listing.market_type === 'foreclosure' && (
                <div className="p-4 rounded-xl bg-indigo-50/70 border border-indigo-200 space-y-2">
                  <div className="font-bold text-indigo-900 text-sm flex items-center gap-1.5">
                    <Gavel className="w-4 h-4" />
                    司法院法拍公告資訊
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                    <div><span className="text-indigo-500 block">執行法院</span><strong className="text-indigo-950">{listing.court_name}</strong></div>
                    <div><span className="text-indigo-500 block">案號</span><strong className="text-indigo-950">{listing.case_number}</strong></div>
                    <div><span className="text-indigo-500 block">點交狀態</span><strong className="text-indigo-950">{listing.handover_status}（{listing.is_fractional ? '持分' : '完整產權'}）</strong></div>
                    <div>
                      <span className="text-indigo-500 block">開標日期與保證金</span>
                      <strong className="text-indigo-950 flex items-center gap-1">
                        <CalendarClock className="w-3.5 h-3.5" />
                        {listing.auction_date}・保證金 {Math.round(listing.deposit_wan)} 萬
                      </strong>
                    </div>
                  </div>
                </div>
              )}

              {/* Strict Investor Valuation Waterfall Breakdown */}
              <div className="p-4 sm:p-5 rounded-2xl border border-slate-200 bg-white space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="font-bold text-slate-900 text-sm sm:text-base flex items-center gap-2">
                    <TrendingDown className="w-4.5 h-4.5 text-orange-500" />
                    嚴格投資客估值拆解（透明公式）
                  </h3>
                  <span className="text-xs text-slate-500">{listing.valuation_basis}</span>
                </div>

                <div className="space-y-2 text-xs sm:text-sm">
                  <div className="flex items-center justify-between py-2 border-b border-slate-100">
                    <div>
                      <span className="font-semibold text-slate-800">1. 實價登錄基準中位數</span>
                      <span className="text-slate-500 text-xs block">已自動排除親友、員工等特殊交易樣本</span>
                    </div>
                    <span className="font-bold text-slate-900">{listing.market_unit_price_wan} 萬/坪</span>
                  </div>

                  <div className="flex items-center justify-between py-2 border-b border-slate-100">
                    <div>
                      <span className="font-semibold text-slate-800">2. 樓層修正係數</span>
                      <span className="text-slate-500 text-xs block">{details?.floor_note}</span>
                    </div>
                    <span className={`font-bold ${listing.floor_adjustment_pct >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
                      {listing.floor_adjustment_pct > 0 ? `+${listing.floor_adjustment_pct}%` : `${listing.floor_adjustment_pct}%`}
                    </span>
                  </div>

                  <div className="flex items-center justify-between py-2 border-b border-slate-100">
                    <div>
                      <span className="font-semibold text-slate-800">3. 裝潢估價折算</span>
                      <span className="text-slate-500 text-xs block">{details?.decoration_note}</span>
                    </div>
                    <span className={`font-bold ${listing.decoration_adjustment_wan >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
                      {listing.decoration_adjustment_wan > 0
                        ? `+${listing.decoration_adjustment_wan} 萬/坪`
                        : `${listing.decoration_adjustment_wan} 萬/坪`}
                    </span>
                  </div>

                  <div className="flex items-center justify-between py-2 border-b border-slate-100 bg-slate-50 px-2.5 rounded-lg">
                    <span className="font-bold text-slate-800">4. 修正後合理行情單價</span>
                    <span className="font-extrabold text-slate-900">{listing.adjusted_market_unit_price_wan} 萬/坪</span>
                  </div>

                  <div className="flex items-center justify-between py-2 border-b border-slate-100">
                    <div>
                      <span className="font-semibold text-slate-800">5. 減去：本戶拆算車位後純屋單價</span>
                      <span className="text-slate-500 text-xs block">{details?.parking_note}</span>
                    </div>
                    <span className="font-bold text-rose-600">- {listing.house_unit_price_wan} 萬/坪</span>
                  </div>

                  <div className="flex items-center justify-between py-2.5 bg-emerald-50 px-3 rounded-xl border border-emerald-200">
                    <span className="font-extrabold text-emerald-900">最終預估每坪價差（總價差 {Math.round(listing.potential_spread_wan)} 萬）</span>
                    <span className="font-extrabold text-lg text-emerald-700">
                      {listing.below_market_wan > 0 ? `便宜 ${listing.below_market_wan} 萬/坪 (-${listing.below_market_pct}%)` : `高於行情 ${Math.abs(listing.below_market_wan)} 萬/坪`}
                    </span>
                  </div>
                </div>

                {/* Score Breakdown */}
                {details?.score_breakdown && (
                  <div className="pt-2 flex flex-wrap items-center gap-2 text-[11px] text-slate-600">
                    <Info className="w-3.5 h-3.5 text-slate-400" />
                    <span>評分構成：</span>
                    <span className="px-2 py-0.5 rounded bg-slate-100">折數深度 +{details.score_breakdown.discount_pts}</span>
                    <span className="px-2 py-0.5 rounded bg-slate-100">單坪價差 +{details.score_breakdown.spread_pts}</span>
                    <span className="px-2 py-0.5 rounded bg-slate-100">實登可信度 +{details.score_breakdown.confidence_pts}</span>
                    <span className="px-2 py-0.5 rounded bg-slate-100">流通性 +{details.score_breakdown.liquidity_pts}</span>
                    {details.score_breakdown.risk_penalty > 0 && (
                      <span className="px-2 py-0.5 rounded bg-rose-100 text-rose-700 font-bold">
                        風險扣分 -{details.score_breakdown.risk_penalty}
                      </span>
                    )}
                  </div>
                )}
              </div>

              {/* Comps Table (同社區／周邊實價登錄逐筆明細) */}
              <div className="space-y-2.5">
                <div className="flex items-center justify-between">
                  <h3 className="font-bold text-slate-900 text-sm sm:text-base flex items-center gap-2">
                    <CheckCircle2 className="w-4.5 h-4.5 text-emerald-600" />
                    參考實價登錄逐筆明細（共 {data?.comps.length || 0} 筆有效樣本）
                  </h3>
                </div>
                <div className="overflow-x-auto border border-slate-200 rounded-xl">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-slate-50 text-slate-500 border-b border-slate-200">
                      <tr>
                        <th className="px-3 py-2">交易日期</th>
                        <th className="px-3 py-2">社區／地址</th>
                        <th className="px-3 py-2">樓層</th>
                        <th className="px-3 py-2 text-right">總價(萬)</th>
                        <th className="px-3 py-2 text-right">純屋坪數</th>
                        <th className="px-3 py-2 text-right">車位拆算</th>
                        <th className="px-3 py-2 text-right font-bold text-slate-700">純屋單價(萬/坪)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {data?.comps.map((c) => (
                        <tr key={c.id} className="hover:bg-slate-50">
                          <td className="px-3 py-2 whitespace-nowrap text-slate-600">{c.transaction_date}</td>
                          <td className="px-3 py-2 text-slate-800 font-medium">
                            {c.community_name || c.district}
                            <span className="text-slate-400 font-normal ml-1 hidden sm:inline">{c.address}</span>
                          </td>
                          <td className="px-3 py-2 whitespace-nowrap">{c.floor}F/{c.total_floors}F</td>
                          <td className="px-3 py-2 text-right font-medium">{Math.round(c.total_price_wan).toLocaleString()}</td>
                          <td className="px-3 py-2 text-right">{c.house_area_ping}坪</td>
                          <td className="px-3 py-2 text-right text-slate-500">
                            {c.parking_price_wan > 0 ? `${Math.round(c.parking_price_wan)}萬` : '-'}
                          </td>
                          <td className="px-3 py-2 text-right font-bold text-slate-900">{c.unit_price_wan}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {/* Excluded special trades notice */}
                {data && data.excluded_special_trades.length > 0 && (
                  <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-800 space-y-1">
                    <div className="font-bold flex items-center gap-1.5">
                      <ShieldAlert className="w-4 h-4 text-amber-600" />
                      防誤報機制：已自動剔除同社區 {data.excluded_special_trades.length} 筆親友／特殊交易實登，避免拉低行情基準
                    </div>
                    {data.excluded_special_trades.map((sp) => (
                      <div key={sp.id} className="text-[11px] text-amber-700 pl-5">
                        • {sp.transaction_date}｜{sp.unit_price_wan} 萬/坪（備註：{sp.note}）
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Price History Timeline */}
              {data && data.price_history.length > 0 && (
                <div className="space-y-2">
                  <h3 className="font-bold text-slate-900 text-sm sm:text-base flex items-center gap-2">
                    <History className="w-4.5 h-4.5 text-indigo-500" />
                    價格與拍次變動紀錄
                  </h3>
                  <div className="space-y-2 border-l-2 border-slate-200 ml-2 pl-4">
                    {data.price_history.map((h) => (
                      <div key={h.id} className="relative text-xs flex flex-wrap items-center justify-between gap-2 bg-slate-50 px-3 py-2 rounded-lg">
                        <span className="w-2.5 h-2.5 rounded-full bg-orange-500 absolute -left-[21px] top-3 ring-4 ring-white" />
                        <div>
                          <span className="font-bold text-slate-800">{h.event_label}</span>
                          <span className="text-slate-400 ml-2">{h.recorded_at.slice(0, 16).replace('T', ' ')}</span>
                        </div>
                        <div className="font-bold text-rose-600">
                          {Math.round(h.price_wan).toLocaleString()} 萬
                          <span className="text-slate-500 font-normal ml-1.5">({h.unit_price_wan} 萬/坪)</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};
