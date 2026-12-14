import re
from typing import Dict, List, Tuple


RISK_PATTERNS: List[Tuple[str, str]] = [
    ("凶宅", r"非自然身故|凶宅|自殺|他殺|燒炭|墜樓|陳屍"),
    ("海砂/輻射屋", r"海砂|氯離子|輻射鋼筋|輻射屋|鋼筋裸露"),
    ("第三人租約/占用", r"第三人(?:占用|使用|承租)|租賃契約|租約|無權占有|債權人占用|債務人親屬居住"),
    ("增建未保存登記", r"未辦保存登記|增建|違章建築|違建|頂樓加蓋|頂加"),
    ("持分", r"應有部分|持分|共有物|非全部"),
    ("優先購買權", r"優先承買|優先購買權|共有人優先"),
]

STOPPED_PATTERN = re.compile(r"停拍|撤回|停止執行|延緩執行|承受")


def parse_foreclosure_note(note_text: str, handover_hint: str = "", rrange: str = "") -> Dict[str, object]:
    """
    Parse Taiwan foreclosure court transcript ('使用情形' / '備註欄') into structured risk tags,
    normalized handover status, fractional ownership flag, and stopped/withdrawn flag.
    """
    text = (note_text or "").strip()
    risks: List[str] = []

    for label, pattern in RISK_PATTERNS:
        if re.search(pattern, text):
            risks.append(label)

    # Fractional check from rrange (e.g. "2分之1", "1/4")
    is_fractional = "持分" in risks
    if rrange and not any(k in rrange for k in ("1分之1", "全部", "1/1")):
        is_fractional = True
        if "持分" not in risks:
            risks.append("持分")

    # Handover status
    handover = handover_hint.strip()
    if not handover:
        has_pos = bool(re.search(r"(?<!不)點交", text))
        has_neg = "不點交" in text
        if "部分點交" in text or (has_pos and has_neg):
            handover = "部分點交"
        elif has_neg:
            handover = "不點交"
        elif has_pos:
            handover = "點交"
        else:
            handover = "未標明"

    if handover == "不點交" and "不點交" not in risks:
        risks.insert(0, "不點交")

    is_stopped = bool(STOPPED_PATTERN.search(text))

    return {
        "handover_status": handover,
        "is_fractional": is_fractional,
        "is_stopped": is_stopped,
        "risk_flags": risks,
    }
