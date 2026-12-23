import hashlib
import json
import re
from datetime import date, timedelta

import httpx

from app.core.config import get_settings
from app.schemas.diplomacy import (
    AiParsedAction,
    AiParsedAgenda,
    AiParsedConference,
    AiParsedDoc,
    AiParseResponse,
)

settings = get_settings()

SYSTEM_PROMPT = """你是一名资深多边外交公报结构化分析专家。
请将用户提供的国际会议公报、联合声明或峰会新闻稿拆解为严格符合以下 JSON Schema 的对象，不要输出任何 Markdown 围栏或多余解释，仅返回纯 JSON：
{
  "mechanism_code": "G20|BRICS|APEC|COP|SCO|UNGA|ASEAN|FOCAC|BRF|C+C5 之一",
  "code": "唯一会议编号，如 G20-2026-AI01",
  "title": "会议中文全称",
  "theme": "会议主题",
  "host_country_iso": "三位ISO国家码，如 CHN/USA/BRA/ZAF/FRA/IND/RUS/ARE/KAZ",
  "host_city": "举办城市",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "level": "summit|ministerial|senior_official|working_group",
  "summary": "会议核心摘要（80字以内）",
  "agendas": [
    {
      "code": "AG-01",
      "title": "议题标题",
      "domain": "气候能源|数字AI|贸易金融|粮食安全|和平安全|发展合作 之一",
      "priority": "high|medium|low",
      "description": "议题要点",
      "outcome_docs": [
        {
          "doc_no": "DOC-01",
          "title": "成果文件标题",
          "doc_type": "declaration|communique|action_plan|treaty|initiative|decision",
          "adopted_date": "YYYY-MM-DD",
          "binding_level": "legally_binding|politically_binding|voluntary",
          "summary": "文件核心承诺",
          "actions": [
            {
              "code": "ACT-01",
              "title": "具体可追踪的落实行动",
              "lead_agency": "牵头落实机构",
              "due_date": "YYYY-MM-DD",
              "progress_pct": 20
            }
          ]
        }
      ]
    }
  ]
}
"""


async def parse_communique(raw_text: str, mechanism_hint: str | None = None) -> AiParseResponse:
    if settings.LLM_API_KEY and settings.LLM_API_KEY.strip():
        try:
            parsed = await _call_openai_compatible(raw_text, mechanism_hint)
            return AiParseResponse(engine=f"大模型 {settings.LLM_MODEL}", parsed=parsed)
        except Exception:
            # 外部模型超时、配额不足或返回格式不符时，改用内置规则引擎
            pass

    parsed = _rule_based_parse(raw_text, mechanism_hint)
    return AiParseResponse(engine="内置规则引擎", parsed=parsed)


async def _call_openai_compatible(raw_text: str, mechanism_hint: str | None) -> AiParsedConference:
    url = settings.LLM_BASE_URL.rstrip("/") + "/chat/completions"
    user_content = raw_text if not mechanism_hint else f"[机制提示: {mechanism_hint}]\n{raw_text}"
    payload = {
        "model": settings.LLM_MODEL,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
    }
    headers = {
        "Authorization": f"Bearer {settings.LLM_API_KEY.strip()}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=40.0) as client:
        resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip())
        obj = json.loads(content)
        return AiParsedConference.model_validate(obj)


def _rule_based_parse(raw_text: str, mechanism_hint: str | None = None) -> AiParsedConference:
    """内置规则引擎：按关键词与句式抽取会议、议题、成果和行动，结果需人工校对。"""
    text = raw_text.strip()
    today = date.today()

    # 1. 识别多边机制
    mech_map = [
        ("BRF", ["国际合作高峰论坛"]),
        ("C+C5", ["中国—中亚", "中国-中亚"]),
        ("FOCAC", ["FOCAC", "中非合作论坛"]),
        ("G20", ["G20", "二十国集团"]),
        ("BRICS", ["BRICS", "金砖"]),
        ("APEC", ["APEC", "亚太经合"]),
        ("COP", ["COP", "气候变化大会", "缔约方大会", "巴黎协定"]),
        ("SCO", ["SCO", "上合", "上海合作组织"]),
        ("ASEAN", ["ASEAN", "东盟", "东亚合作"]),
        ("UNGA", ["UNGA", "联合国", "未来峰会", "联大"]),
    ]
    mech_code = (mechanism_hint or "").upper().strip() or "G20"
    if not mechanism_hint:
        for code, kws in mech_map:
            if any(kw.lower() in text.lower() for kw in kws):
                mech_code = code
                break

    # 2. 识别年份与日期；只写出年份时先按当年 1 月 1 日填，由人工校对
    year_match = re.search(r"(20[2-3]\d)", text)
    year = int(year_match.group(1)) if year_match else today.year
    start_d = end_d = date(year, 1, 1)
    date_match = re.search(r"(20[2-3]\d)[-年/.](\d{1,2})[-月/.](\d{1,2})日?(?:(?:至|—|-|到)(\d{1,2})日)?", text)
    if date_match:
        try:
            start_d = end_d = date(*map(int, date_match.groups()[:3]))
            if date_match.group(4):
                end_d = max(start_d, start_d.replace(day=int(date_match.group(4))))
        except ValueError:
            pass

    # 3. 识别东道国与城市
    city_country = [
        ("北京", "CHN"), ("上海", "CHN"), ("天津", "CHN"), ("深圳", "CHN"),
        ("里约", "BRA"), ("巴西利亚", "BRA"), ("约翰内斯堡", "ZAF"), ("喀山", "RUS"),
        ("新德里", "IND"), ("巴厘岛", "IDN"), ("纽约", "USA"), ("旧金山", "USA"),
        ("迪拜", "ARE"), ("巴库", "AZE"), ("阿斯塔纳", "KAZ"), ("万象", "LAO"),
        ("利马", "PER"), ("庆州", "KOR"), ("巴黎", "FRA"), ("日内瓦", "CHE"),
        ("比什凯克", "KGZ"), ("迈阿密", "USA"), ("布拉柴维尔", "COG"), ("吉隆坡", "MYS"), ("贝伦", "BRA"),
        ("安塔利亚", "TUR"), ("西安", "CHN"), ("长沙", "CHN"), ("曼彻斯特", "GBR"), ("亚的斯亚贝巴", "ETH"),
    ]
    host_city, host_iso = "北京", "CHN"
    place_text = re.sub(r"上海(?:合作组织|精神)|北京峰会", "", text)  # 组织名、往届会议名不是本次举办地
    for city, iso in city_country:
        if city in place_text:
            host_city, host_iso = city, iso
            break

    # 4. 提取会议标题与公报名称
    first_line = text.splitlines()[0].strip(" #*《》")
    conf_title = first_line[:60] if len(first_line) >= 8 else f"{year}年{mech_code}会议（{host_city}）"
    doc_titles = re.findall(r"《([^》]{4,40})》", text)
    
    # 5. 根据语义关键词识别议题领域与拆分条款
    domain_rules = [
        ("数字AI", ["人工智能", "AI", "数字", "算力", "数据", "网络"]),
        ("气候能源", ["气候", "碳", "清洁能源", "绿色", "可再生", "减排", "氢能"]),
        ("贸易金融", ["贸易", "金融", "本币", "支付", "关税", "自贸", "债务", "开发银行"]),
        ("粮食安全", ["粮食", "农业", "饥饿", "贫困", "谷物"]),
        ("和平安全", ["和平", "安全", "反恐", "安理会", "停火"]),
        ("发展合作", ["发展", "互联互通", "基础设施", "卫生", "教育", "全球南方"]),
    ]
    sentences = [s.strip() for s in re.split(r"[。；;\n]+", text) if len(s.strip()) >= 12]
    detected_domains: list[tuple[str, list[str]]] = []
    for domain, kws in domain_rules:
        matched_sents = [s for s in sentences if any(k in s for k in kws)]
        if matched_sents:
            detected_domains.append((domain, matched_sents[:2]))
    if not detected_domains:
        detected_domains = [("发展合作", sentences[:2] or [text[:180]])]

    # 同一段原文得到同一编号，重复入库时会被唯一约束拦下
    serial = int(hashlib.md5(text.encode("utf-8")).hexdigest(), 16) % 900 + 100
    conf_code = f"{mech_code}-{year}-AI{serial}"

    # 只使用原文出现的句子和文件名，缺失的信息留给人工补充，不编造
    agendas: list[AiParsedAgenda] = []
    for idx, (domain, clauses) in enumerate(detected_domains[:3], start=1):
        named = doc_titles[idx - 1] if idx <= len(doc_titles) else None
        agendas.append(
            AiParsedAgenda(
                code=f"AG-{serial}-{idx:02d}",
                title=f"{domain}领域合作",
                domain=domain,
                priority="high" if idx <= 2 else "medium",
                description=clauses[0][:180],
                outcome_docs=[
                    AiParsedDoc(
                        doc_no=f"{conf_code}-DOC-{idx:02d}",
                        title=f"《{named}》" if named else f"{domain}相关成果（名称待补充）",
                        doc_type="declaration" if named and "宣言" in named else "communique",
                        adopted_date=end_d,
                        summary=clauses[0][:180],
                        actions=[
                            AiParsedAction(
                                code=f"ACT-{serial}-{idx:02d}-{order}",
                                title=clause[:120],
                                lead_agency="待指定牵头机构",
                                due_date=end_d + timedelta(days=365),
                                progress_pct=0,
                            )
                            for order, clause in enumerate(clauses, start=1)
                        ],
                    )
                ],
            )
        )

    return AiParsedConference(
        mechanism_code=mech_code,
        code=conf_code,
        title=conf_title,
        host_country_iso=host_iso,
        host_city=host_city,
        start_date=start_d,
        end_date=end_d,
        level="summit",
        summary=(sentences[0] if sentences else text)[:180],
        agendas=agendas,
    )
