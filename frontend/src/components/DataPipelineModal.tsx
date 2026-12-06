import React, { useState } from 'react';
import {
  CheckCircle2,
  Code2,
  Database,
  Download,
  Flame,
  Gavel,
  TrendingDown,
  Upload,
  X,
  Zap,
} from 'lucide-react';
import { api } from '../api';
import { CITY_DISTRICTS } from '../constants';

interface DataPipelineModalProps {
  open: boolean;
  onClose: () => void;
  onDataUpdated: () => void;
}

const SAMPLE_WEBHOOK_JSON = JSON.stringify(
  {
    listings: [
      {
        external_id: 'WH-DEMO-9001',
        market_type: 'secondhand',
        title: '【Webhook匯入】北屯昂峰惟美 屋主急售低於實登14萬/坪',
        city: '台中市',
        district: '北屯區',
        community_name: '昂峰惟美',
        address: '台中市北屯區崇德六路210號',
        property_type: '電梯大樓',
        total_price_wan: 1320,
        total_area_ping: 36.5,
        parking_area_ping: 9.0,
        parking_price_wan: 175,
        rooms: 3,
        living_rooms: 2,
        bathrooms: 2,
        floor: 9,
        total_floors: 15,
        age_years: 3.5,
        decoration: '中檔裝潢',
        source_role: '屋主',
        has_parking: true,
        parking_type: '平面式',
        tags: ['Webhook即時匯入', '破盤急售'],
      },
    ],
  },
  null,
  2
);

export const DataPipelineModal: React.FC<DataPipelineModalProps> = ({
  open,
  onClose,
  onDataUpdated,
}) => {
  const [activeSubTab, setActiveSubTab] = useState<'simulate' | 'csv' | 'webhook'>('simulate');
  const [simCity, setSimCity] = useState<string>('台中市');
  const [simBelowWan, setSimBelowWan] = useState<number>(15);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  // CSV state
  const [csvCity, setCsvCity] = useState('台中市');
  const [csvFile, setCsvFile] = useState<File | null>(null);

  // Webhook state
  const [webhookText, setWebhookText] = useState(SAMPLE_WEBHOOK_JSON);

  if (!open) return null;

  const runSimulation = async (
    eventType: 'new_bargain' | 'price_drop' | 'next_round' | 'new_foreclosure'
  ) => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.simulateEvent({
        event_type: eventType,
        city: simCity === '不限' ? undefined : simCity,
        target_below_wan: simBelowWan,
      });
      setFeedback(
        `✅ 模擬成功！物件 #${res.listing_id}（最新價 ${Math.round(res.new_price_wan)} 萬），已立即觸發 ${res.notifications_triggered} 則站內即時推播。`
      );
      onDataUpdated();
    } catch (err) {
      setFeedback(`❌ 執行失敗：${(err as Error).message}`);
    } finally {
      setBusy(false);
    }
  };

  const handleCsvUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!csvFile) return;
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.uploadLvrCsv(csvFile, csvCity);
      setFeedback(
        `✅ 成功匯入 ${res.imported_records} 筆實價登錄（略過 ${res.skipped_records} 筆），已自動重算 ${res.recalculated_listings} 筆房源行情並觸發 ${res.notifications_triggered} 則推播！`
      );
      onDataUpdated();
    } catch (err) {
      setFeedback(`❌ CSV 匯入失敗：${(err as Error).message}`);
    } finally {
      setBusy(false);
    }
  };

  const handleWebhookIngest = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const parsed = JSON.parse(webhookText);
      const res = await api.ingestWebhook(parsed);
      setFeedback(
        `✅ Webhook 匯入完成！已處理 ${res.processed} 筆物件，觸發 ${res.notifications_triggered} 則即時推播。`
      );
      onDataUpdated();
    } catch (err) {
      setFeedback(`❌ JSON 格式或匯入錯誤：${(err as Error).message}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-3"
      onClick={onClose}
    >
      <div
        className="bg-white w-full max-w-2xl max-h-[90vh] rounded-2xl shadow-2xl overflow-hidden flex flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="px-5 py-4 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Database className="w-5 h-5 text-indigo-600" />
            <div>
              <h2 className="font-bold text-slate-900 text-base">資料管線與即時市場模擬器</h2>
              <p className="text-xs text-slate-500">驗證即時低價推播、匯入內政部實價登錄 CSV 或透過 Webhook 串接房源</p>
            </div>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 cursor-pointer">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-slate-200 px-5 bg-white">
          {[
            { id: 'simulate', label: '⚡ 模擬即時市場事件' },
            { id: 'csv', label: '📄 匯入內政部實登 CSV' },
            { id: 'webhook', label: '🔌 外部房源 Webhook' },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => {
                setActiveSubTab(t.id as 'simulate' | 'csv' | 'webhook');
                setFeedback(null);
              }}
              className={`px-3.5 py-2.5 text-xs sm:text-sm font-semibold border-b-2 transition-colors cursor-pointer ${
                activeSubTab === t.id
                  ? 'border-indigo-600 text-indigo-600'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {feedback && (
            <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{feedback}</span>
            </div>
          )}

          {activeSubTab === 'simulate' && (
            <div className="space-y-4">
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 flex flex-wrap items-center gap-4 text-xs">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-slate-700">目標縣市：</span>
                  <select
                    value={simCity}
                    onChange={(e) => setSimCity(e.target.value)}
                    className="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-slate-800"
                  >
                    {Object.keys(CITY_DISTRICTS).map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-slate-700">模擬低於行情：</span>
                  <input
                    type="number"
                    min={5}
                    max={30}
                    value={simBelowWan}
                    onChange={(e) => setSimBelowWan(Number(e.target.value))}
                    className="w-16 px-2 py-1 rounded-lg border border-slate-300 bg-white text-center font-bold text-orange-600"
                  />
                  <span className="text-slate-500">萬/坪</span>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <button
                  disabled={busy}
                  onClick={() => runSimulation('new_bargain')}
                  className="p-4 rounded-xl border border-orange-200 bg-orange-50/60 hover:bg-orange-100/70 text-left space-y-1 transition-colors cursor-pointer disabled:opacity-50"
                >
                  <div className="font-bold text-orange-800 text-sm flex items-center gap-1.5">
                    <Flame className="w-4 h-4 text-orange-600" />
                    模擬：新破盤中古／新成屋上架
                  </div>
                  <div className="text-xs text-slate-600">
                    立即上架一戶低於實登 {simBelowWan} 萬/坪的急售屋，測試雷達即時彈窗與提示音
                  </div>
                </button>

                <button
                  disabled={busy}
                  onClick={() => runSimulation('price_drop')}
                  className="p-4 rounded-xl border border-rose-200 bg-rose-50/60 hover:bg-rose-100/70 text-left space-y-1 transition-colors cursor-pointer disabled:opacity-50"
                >
                  <div className="font-bold text-rose-800 text-sm flex items-center gap-1.5">
                    <TrendingDown className="w-4 h-4 text-rose-600" />
                    模擬：既有物件屋主降價
                  </div>
                  <div className="text-xs text-slate-600">
                    隨機挑選一筆既有物件降價 8%~14%，驗證「降價再通知」防洗版機制
                  </div>
                </button>

                <button
                  disabled={busy}
                  onClick={() => runSimulation('new_foreclosure')}
                  className="p-4 rounded-xl border border-indigo-200 bg-indigo-50/60 hover:bg-indigo-100/70 text-left space-y-1 transition-colors cursor-pointer disabled:opacity-50"
                >
                  <div className="font-bold text-indigo-800 text-sm flex items-center gap-1.5">
                    <Gavel className="w-4 h-4 text-indigo-600" />
                    模擬：司法院新點交法拍釋出
                  </div>
                  <div className="text-xs text-slate-600">
                    立即匯入一筆二拍／三拍點交低底價法拍屋，觸發法拍專區推播雷達
                  </div>
                </button>

                <button
                  disabled={busy}
                  onClick={() => runSimulation('next_round')}
                  className="p-4 rounded-xl border border-violet-200 bg-violet-50/60 hover:bg-violet-100/70 text-left space-y-1 transition-colors cursor-pointer disabled:opacity-50"
                >
                  <div className="font-bold text-violet-800 text-sm flex items-center gap-1.5">
                    <Zap className="w-4 h-4 text-violet-600" />
                    模擬：法拍流標進入下一拍降底價
                  </div>
                  <div className="text-xs text-slate-600">
                    將一筆既有法拍屋推進至下一拍並打 8 折降底價，觸發法拍降底價通知
                  </div>
                </button>
              </div>
            </div>
          )}

          {activeSubTab === 'csv' && (
            <form onSubmit={handleCsvUpload} className="space-y-4">
              <div className="text-xs text-slate-600 bg-slate-50 p-3.5 rounded-xl border border-slate-200 space-y-2">
                <p>
                  支援直接上傳<strong>內政部不動產交易實價查詢服務網</strong>下載的 Open Data CSV（自動換算平方公尺為坪、民國年轉西元年、拆算車位並自動剔除親友／特殊交易）。
                </p>
                <a
                  href="/api/import/sample-lvr-csv"
                  download="sample_moi_lvr.csv"
                  className="inline-flex items-center gap-1.5 text-indigo-600 font-semibold hover:underline"
                >
                  <Download className="w-3.5 h-3.5" />
                  下載範例實價登錄 CSV 檔案
                </a>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">預設縣市（若 CSV 無縣市欄）</label>
                  <select
                    value={csvCity}
                    onChange={(e) => setCsvCity(e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                  >
                    {Object.keys(CITY_DISTRICTS)
                      .filter((c) => c !== '不限')
                      .map((c) => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">選擇 CSV 檔案</label>
                  <input
                    type="file"
                    accept=".csv"
                    onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                    className="w-full text-xs text-slate-600 file:mr-3 file:py-2 file:px-3 file:rounded-lg file:border-0 file:bg-indigo-50 file:text-indigo-700 file:font-semibold hover:file:bg-indigo-100"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={!csvFile || busy}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold cursor-pointer disabled:opacity-50"
              >
                <Upload className="w-4 h-4" />
                {busy ? '匯入並重算全站行情中...' : '上傳實價登錄 CSV 並重算行情'}
              </button>
            </form>
          )}

          {activeSubTab === 'webhook' && (
            <div className="space-y-3">
              <div className="text-xs text-slate-600 bg-slate-50 p-3 rounded-xl border border-slate-200 flex items-center justify-between">
                <span>標準化外部資料管線端點：<code className="font-mono text-indigo-700 font-semibold">POST /api/import/webhook</code></span>
                <Code2 className="w-4 h-4 text-slate-400" />
              </div>
              <textarea
                rows={11}
                value={webhookText}
                onChange={(e) => setWebhookText(e.target.value)}
                className="w-full font-mono text-xs p-3 border border-slate-300 rounded-xl bg-slate-900 text-emerald-300 outline-none"
              />
              <button
                disabled={busy}
                onClick={handleWebhookIngest}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold cursor-pointer disabled:opacity-50"
              >
                <Zap className="w-4 h-4" />
                {busy ? '匯入處理中...' : '立即送出 Webhook 測試資料'}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
