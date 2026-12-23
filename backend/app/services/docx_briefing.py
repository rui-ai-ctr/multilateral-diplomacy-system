"""会议跟踪简报（Word）。"""
from datetime import datetime
from io import BytesIO

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from app.models.entities import AuditLog, Conference

STATUS = {"planned": "筹备中", "ongoing": "进行中", "concluded": "已闭幕"}
LEVEL = {"summit": "领导人峰会", "ministerial": "部长级", "senior_official": "高官级", "working_group": "工作组"}
PRIORITY = {"high": "高", "medium": "中", "low": "低"}
BINDING = {"legally_binding": "法律约束", "politically_binding": "政治承诺", "voluntary": "自愿"}
RISK = {"green": "绿灯", "yellow": "黄灯", "red": "红灯"}
RELATION = {"explicit": "文件写入或中方发起", "aligned": "理念契合（课程标注）"}


def _new_document() -> Document:
    document = Document()
    for name in ("Normal", "Heading 1", "Heading 2"):
        style = document.styles[name]
        style.font.name = "Times New Roman"
        style.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "宋体" if name == "Normal" else "黑体")
        if name != "Normal":
            style.font.color.rgb = RGBColor(0, 0, 0)
    document.styles["Normal"].font.size = Pt(11)
    return document


def _table(document: Document, rows: list[list[str]], widths: list[float], header: bool = True) -> None:
    """widths 为各列宽度，单位厘米。"""
    table = document.add_table(rows=0, cols=len(rows[0]), style="Table Grid")
    table.autofit = False
    for column, width in zip(table.columns, widths):
        column.width = Cm(width)
    for index, row in enumerate(rows):
        cells = table.add_row().cells
        for cell, value, width in zip(cells, row, widths):
            cell.width = Cm(width)
            run = cell.paragraphs[0].add_run(str(value))
            run.font.size = Pt(9.5)
            run.bold = header and index == 0


def build_conference_briefing_docx(conference: Conference, logs: list[AuditLog]) -> BytesIO:
    document = _new_document()
    docs, actions = conference.outcome_docs, conference.action_items
    average = round(sum(a.progress_pct for a in actions) / len(actions), 1) if actions else 0

    for content, size, bold in (
        ("多边外交会议跟踪简报", 18, True),
        (conference.title, 13, True),
        (f"会议编号 {conference.code}    生成时间 {datetime.now():%Y-%m-%d %H:%M}", 9, False),
    ):
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(content)
        run.bold = bold
        run.font.size = Pt(size)

    document.add_heading("一、会议概况", level=1)
    _table(document, [
        ["所属机制", f"{conference.mechanism.name}（{conference.mechanism.code}）", "级别", LEVEL[conference.level]],
        ["东道国与城市", f"{conference.host_country.name_zh}，{conference.host_city}", "会期", f"{conference.start_date} 至 {conference.end_date}"],
        ["主题", conference.theme or "未登记", "状态", STATUS[conference.status]],
        ["参会国", f"{len(conference.participants)} 个", "平均履约率", f"{average}%"],
    ], [2.8, 5.2, 2.4, 4.8], header=False)
    if conference.summary:
        document.add_paragraph()
        document.add_paragraph(conference.summary)

    document.add_heading("二、议题与成果文件", level=1)
    for number, agenda in enumerate(conference.agendas, start=1):
        document.add_paragraph().add_run(f"{number}. {agenda.title}（{agenda.domain}，优先级{PRIORITY[agenda.priority]}）").bold = True
        if agenda.description:
            document.add_paragraph(agenda.description)
        for doc in agenda.outcome_docs:
            document.add_paragraph(f"{doc.title}，{doc.adopted_date} 通过，{BINDING[doc.binding_level]}。{doc.summary or ''}", style="List Bullet")
        if not agenda.outcome_docs:
            document.add_paragraph("尚未形成成果文件。", style="List Bullet")

    document.add_heading("三、中国方案与多边合作", level=1)
    links = [(link.initiative.name, RELATION[link.relation_type], doc.title) for doc in docs for link in doc.initiative_links]
    if links:
        _table(document, [["中国方案", "关联方式", "成果文件"], *map(list, links)], [4.2, 4.2, 6.8])
    else:
        document.add_paragraph("本次会议成果暂未标注与中国方案的关联。")

    document.add_heading("四、落实行动", level=1)
    if actions:
        _table(document, [
            ["行动", "牵头机构", "截止日期", "进度", "风险"],
            *[[a.title, a.lead_agency, str(a.due_date), f"{a.progress_pct}%", RISK[a.risk_level]] for a in actions],
        ], [6.4, 4.0, 2.4, 1.2, 1.2])
    else:
        document.add_paragraph("暂无落实行动。")

    document.add_heading("五、近期操作记录", level=1)
    for entry in logs:
        document.add_paragraph(f"{entry.created_at:%Y-%m-%d %H:%M}  {entry.actor_username}  {entry.detail or entry.new_value or ''}", style="List Bullet")
    if not logs:
        document.add_paragraph("暂无记录。")

    buffer = BytesIO()
    document.save(buffer)
    buffer.seek(0)
    return buffer
