import os
import json
from typing import Any, Dict
import httpx


def build_rule_based_ai_report(listing: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministic fallback investor analysis when Gemini API key is not configured."""
    price = float(listing.get("total_price_wan") or 0)
    below_wan = float(listing.get("below_market_wan") or 0)
    below_pct = float(listing.get("below_market_pct") or 0)
    age = float(listing.get("age_years") or 0)
    score = int(listing.get("investment_score") or 50)
    risks = listing.get("risk_flags") or []

    if score >= 85 and not risks:
        verdict = "強烈建議優先預約看屋"
    elif score >= 70 and not risks:
        verdict = "具議價空間，值得列入追蹤"
    elif risks:
        verdict = "價格誘人但含特殊風險，需審慎評估"
    else:
        verdict = "接近市場行情，建議以實登價向下議價"

    low_bid = max(100, round(price * (0.88 if below_pct < 10 else 0.92)))
    high_bid = max(low_bid + 20, round(price * (0.94 if below_pct < 10 else 0.97)))

    checklist = [
        f"核對謄本與車位權狀：確認實際純屋坪數（系統拆算約 {listing.get('house_area_ping')} 坪）與公設比。",
        "現場檢查天花板、窗框與衛浴滲漏水痕跡，以及周遭巷弄寬度與嫌惡設施。",
    ]
    if age >= 25:
        checklist.append(f"屋齡 {age} 年：務必評估水電管線重拉（約 60～120 萬）與結構耐震狀況。")
    if listing.get("market_type") == "foreclosure":
        checklist.append("法拍屋必查：調閱法院完整查封筆錄、確認點交條件、積欠管理費與水電費。")
    if risks:
        checklist.append(f"特別風險警示（{'、'.join(risks)}）：需確認銀行貸款成數是否受限。")

    script = (
        f"「我有查過{listing.get('city')}{listing.get('district')}同型態近一年實價登錄中位數約 "
        f"{listing.get('adjusted_market_unit_price_wan')} 萬/坪，考量本戶屋齡 {age} 年與未來整理成本，"
        f"如果屋主願意在 {low_bid}～{high_bid} 萬區間談，我可以盡快安排下斡旋。」"
    )

    return {
        "powered_by": "投資客規則模型",
        "verdict": verdict,
        "suggested_bid_range_wan": [low_bid, high_bid],
        "risk_checklist": checklist,
        "negotiation_script": script,
        "summary": f"目前純屋單價 {listing.get('house_unit_price_wan')} 萬/坪，較修正實登行情低 {below_wan} 萬/坪（-{below_pct}%），預估潛在價差約 {round(float(listing.get('potential_spread_wan') or 0))} 萬。",
    }


def analyze_listing_with_gemini(listing: Dict[str, Any]) -> Dict[str, Any]:
    """Use Gemini 2.5 Flash when GEMINI_API_KEY is available, with automatic fallback."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return build_rule_based_ai_report(listing)

    prompt = (
        "你是台灣資深房地產投資顧問。請根據以下真實待售屋與實價登錄比對資料，輸出精簡 JSON（不要 markdown 標記），欄位為：\n"
        "- verdict (string, 15字內投資結論)\n"
        "- suggested_bid_range_wan (array of 2 integers, 建議出價區間萬)\n"
        "- summary (string, 60字內行情與價差總評)\n"
        "- risk_checklist (array of 3-4 short strings, 看屋必查風險重點)\n"
        "- negotiation_script (string, 80字內實戰議價話術)\n\n"
        f"物件資料：{json.dumps({k: listing.get(k) for k in ['title','city','district','address','property_type','total_price_wan','house_unit_price_wan','adjusted_market_unit_price_wan','below_market_wan','below_market_pct','potential_spread_wan','age_years','floor_label','rooms','bathrooms','has_parking','risk_flags','source_name']}, ensure_ascii=False)}"
    )

    try:
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
        resp = httpx.post(
            url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
            },
            timeout=18.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            parsed["powered_by"] = "Gemini 2.5 Flash AI"
            return parsed
    except Exception as exc:
        print(f"[AI] Gemini fallback due to: {exc}")

    return build_rule_based_ai_report(listing)
