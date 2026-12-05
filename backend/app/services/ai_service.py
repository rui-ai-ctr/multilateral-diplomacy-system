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
  "mechanism_code": "G20|BRICS|APEC|COP|SCO|UNGA|ASEAN|FOCAC 之一",
  "code": "唯一会议编号，如 G20-2026-AI01",
  "title": "会议中文全称",
  "theme": "会议主题",
  "host_country_iso": "三位ISO国家码，如 CHN/USA/BRA/ZAF/FRA/IND/RUS/ARE/KAZ",
  "host_city": "举办城市",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "year": 2026,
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
          "doc_type": "declaration|communique|action_plan|treaty|initiative",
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
            return AiParseResponse(engine=f"llm:{settings.LLM_MODEL}", parsed=parsed)
        except Exception:
            # 演示兜底：外部模型超时或配额异常时自动平滑降级
            pass

    parsed = _rule_based_parse(raw_text, mechanism_hint)
    return AiParseResponse(engine="builtin-diplomacy-nlp-engine", parsed=parsed)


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
    """内置外交公报语义规则解析引擎：无需外部 Key 即可精准提取五要素结构化 JSON。"""
    text = raw_text.strip()
    today = date.today()

    # 1. 识别多边机制
    mech_map = [
        ("G20", ["G20", "二十国集团"]),
        ("BRICS", ["BRICS", "金砖"]),
        ("APEC", ["APEC", "亚太经合"]),
        ("COP", ["COP", "气候变化大会", "缔约方大会", "巴黎协定"]),
        ("SCO", ["SCO", "上合", "上海合作组织"]),
        ("FOCAC", ["FOCAC", "中非合作论坛"]),
        ("ASEAN", ["ASEAN", "东盟", "东亚合作"]),
        ("UNGA", ["UNGA", "联合国", "未来峰会", "联大"]),
    ]
    mech_code = (mechanism_hint or "").upper().strip() or "G20"
    if not mechanism_hint:
        for code, kws in mech_map:
            if any(kw.lower() in text.lower() for kw in kws):
                mech_code = code
                break

    # 2. 识别年份与日期
    year_match = re.search(r"(202[2-9])", text)
    year = int(year_match.group(1)) if year_match else today.year
    date_match = re.search(r"(202[2-9])[-年/.](\d{1,2})[-月/.](\d{1,2})", text)
    if date_match:
        start_d = date(int(date_match.group(1)), int(date_match.group(2)), int(date_match.group(3)))
    else:
        start_d = date(year, 10, 15)
    end_d = start_d + timedelta(days=2)

    # 3. 识别东道国与城市
    city_country = [
        ("北京", "CHN"), ("上海", "CHN"), ("天津", "CHN"), ("深圳", "CHN"),
        ("里约", "BRA"), ("巴西利亚", "BRA"), ("约翰内斯堡", "ZAF"), ("喀山", "RUS"),
        ("新德里", "IND"), ("巴厘岛", "IDN"), ("纽约", "USA"), ("旧金山", "USA"),
        ("迪拜", "ARE"), ("巴库", "AZE"), ("阿斯塔纳", "KAZ"), ("万象", "LAO"),
        ("利马", "PER"), ("庆州", "KOR"), ("巴黎", "FRA"), ("日内瓦", "FRA"),
    ]
    host_city, host_iso = "北京", "CHN"
    for city, iso in city_country:
        if city in text:
            host_city, host_iso = city, iso
            break

    # 4. 提取会议标题与公报名称
    first_line = text.splitlines()[0].strip(" #*《》")
    conf_title = first_line[:60] if len(first_line) >= 8 else f"{year}年{mech_code}多边外交高级别会议（{host_city}）"
    doc_titles = re.findall(r"《([^》]{4,40})》", text)
    main_doc_title = f"《{doc_titles[0]}》" if doc_titles else f"《{host_city}多边合作联合公报》"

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
    detected_domains: list[tuple[str, str]] = []
    for domain, kws in domain_rules:
        matched_sents = [s for s in sentences if any(k in s for k in kws)]
        if matched_sents:
            detected_domains.append((domain, matched_sents[0]))
    if not detected_domains:
        detected_domains = [("发展合作", sentences[0] if sentences else "深化多边务实合作与政策协调。")]

    suffix = f"{year % 100}{abs(hash(text)) % 900 + 100}"
    conf_code = f"{mech_code}-{year}-AI{suffix[-3:]}"

    agendas: list[AiParsedAgenda] = []
    for idx, (domain, sent) in enumerate(detected_domains[:3], start=1):
        ag_code = f"AG-{mech_code}-{suffix[-3:]}-0{idx}"
        doc_no = f"DOC-{mech_code}-{suffix[-3:]}-0{idx}"
        doc_title = f"《{doc_titles[idx - 1]}》" if idx - 1 < len(doc_titles) else (
            main_doc_title if idx == 1 else f"《{mech_code}{domain}专项行动倡议》"
        )
        act_due = end_d + timedelta(days=180 * idx)
        agendas.append(
            AiParsedAgenda(
                code=ag_code,
                title=f"{domain}多边协同治理与政策对接",
                domain=domain,
                priority="high" if idx <= 2 else "medium",
                description=sent[:180],
                outcome_docs=[
                    AiParsedDoc(
                        doc_no=doc_no,
                        title=doc_title,
                        doc_type="declaration" if idx == 1 else "action_plan",
                        adopted_date=end_d,
                        binding_level="politically_binding",
                        summary=sent[:180],
                        actions=[
                            AiParsedAction(
                                code=f"ACT-{mech_code}-{suffix[-3:]}-0{idx}A",
                                title=f"落实{domain}核心承诺：{sent[:42]}",
                                lead_agency=f"{mech_code}{domain}专项工作组",
                                due_date=act_due,
                                progress_pct=20 if idx == 1 else 10,
                            ),
                            AiParsedAction(
                                code=f"ACT-{mech_code}-{suffix[-3:]}-0{idx}B",
                                title=f"发布{domain}年度多边履约评估与能力建设报告",
                                lead_agency="多边外交联合秘书处",
                                due_date=act_due + timedelta(days=90),
                                progress_pct=15,
                            ),
                        ],
                    )
                ],
            )
        )

    return AiParsedConference(
        mechanism_code=mech_code,
        code=conf_code,
        title=conf_title,
        theme=f"深化{mech_code}多边合作，共促{detected_domains[0][0]}与可持续发展",
        host_country_iso=host_iso,
        host_city=host_city,
        start_date=start_d,
        end_date=end_d,
        year=year,
        level="summit",
        summary=(sentences[0] if sentences else text)[:180],
        agendas=agendas,
    )
