import React from 'react';
import { ArrowDown, ArrowLeft, Heart, Trash2, TrendingDown } from 'lucide-react';
import type { Listing } from '../types';

interface FavoritesViewProps {
  favorites: Listing[];
  onBack: () => void;
  onSelect: (id: number) => void;
  onRemove: (listing: Listing) => void;
}

export const FavoritesView: React.FC<FavoritesViewProps> = ({
  favorites,
  onBack,
  onSelect,
  onRemove,
}) => {
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between bg-white p-4 rounded-2xl border border-slate-200">
        <div className="flex items-center gap-3">
          <button
            onClick={onBack}
            className="p-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 cursor-pointer"
          >
            <ArrowLeft className="w-4 h-4" />
          </button>
          <div>
            <h2 className="font-bold text-slate-900 text-base flex items-center gap-1.5">
              <Heart className="w-4.5 h-4.5 fill-rose-500 text-rose-500" />
              收藏追蹤清單（{favorites.length}）
            </h2>
            <p className="text-xs text-slate-500">自動比對收藏當下價格與最新售價，即時掌握降價幅度</p>
          </div>
        </div>
      </div>

      {favorites.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 py-16 text-center space-y-2">
          <Heart className="w-10 h-10 text-slate-300 mx-auto" />
          <div className="font-semibold text-slate-600">尚未收藏任何物件</div>
          <div className="text-xs text-slate-400">點擊房源卡片右上角的愛心即可加入追蹤清單</div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3">
          {favorites.map((item) => {
            const diff = item.price_diff_since_saved ?? 0;
            return (
              <div
                key={item.id}
                onClick={() => onSelect(item.id)}
                className="bg-white rounded-2xl border border-slate-200 hover:border-orange-300 p-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 cursor-pointer transition-all"
              >
                <div className="flex items-center gap-3.5 min-w-0">
                  <img
                    src={item.image_url}
                    alt={item.title}
                    className="w-24 h-20 object-cover rounded-xl shrink-0"
                  />
                  <div className="min-w-0 space-y-1">
                    <div className="font-bold text-slate-900 text-sm sm:text-base truncate">
                      {item.title}
                    </div>
                    <div className="text-xs text-slate-500">
                      {item.city} {item.district}・{item.community_name}｜{item.rooms}房{item.bathrooms}衛｜{item.total_area_ping}坪
                    </div>
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="inline-flex items-center gap-0.5 font-bold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded">
                        <ArrowDown className="w-3 h-3" />
                        低於行情 {item.below_market_wan} 萬/坪 (-{item.below_market_pct}%)
                      </span>
                      <span className="text-slate-500">收藏時：{Math.round(item.saved_price_wan || item.total_price_wan)} 萬</span>
                      {diff < 0 && (
                        <span className="inline-flex items-center gap-1 font-bold text-rose-600 bg-rose-50 px-2 py-0.5 rounded">
                          <TrendingDown className="w-3 h-3" />
                          收藏後降價 {Math.round(diff)} 萬！
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-4 shrink-0 self-end sm:self-center">
                  <div className="text-right">
                    <div className="text-xl font-extrabold text-rose-600">
                      {Math.round(item.total_price_wan).toLocaleString()} 萬
                    </div>
                    <div className="text-xs text-slate-500">純屋 {item.house_unit_price_wan} 萬/坪</div>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onRemove(item);
                    }}
                    className="p-2 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 cursor-pointer"
                    title="移除收藏"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
