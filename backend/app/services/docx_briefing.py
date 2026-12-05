from io import BytesIO
from datetime import datetime
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

from app.models.entities import AuditLog, Conference


def build_conference_briefing_docx(conf: Conference, audit_logs: list[AuditLog]) -> BytesIO:
    doc = Document()

    # 标题区
    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title_p.add_run("多边外交会议全链路跟踪简报")
    run.bold = True
    run.font.size = Pt(18)
    run.font.color.rgb = RGBColor(0x0B, 0x2A, 0x5B)

    sub_p = doc.add_paragraph()
    sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub_run = sub_p.add_run(f"{conf.title}（编号：{conf.code}）")
    sub_run.bold = True
    sub_run.font.size = Pt(13)

    meta_p = doc.add_paragraph()
    meta_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_run = meta_p.add_run(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}  |  密级：内部研判参考")
    meta_run.font.size = Pt(9)
    meta_run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    # 一、会议基本概况
    doc.add_heading("一、会议基本概况", level=1)
    table = doc.add_table(rows=4, cols=4)
    table.style = "Table Grid"
    rows_data = [
        ("所属多边机制", f"{conf.mechanism.name} ({conf.mechanism.code})", "会议级别", conf.level),
        ("东道国 / 城市", f"{conf.host_country.name_zh} · {conf.host_city}", "举办时间", f"{conf.start_date} 至 {conf.end_date}"),
        ("核心主题", conf.theme or "-", "会议状态", conf.status),
        ("议题/成果/行动", f"{len(conf.agendas)} 项议题 / {len(conf.outcome_docs)} 份成果 / {len(conf.action_items)} 项行动", "平均履约率",
         f"{round(sum(a.progress_pct for a in conf.action_items) / len(conf.action_items), 1) if conf.action_items else 0}%"),
    ]
    for r_idx, row in enumerate(rows_data):
        for c_idx, val in enumerate(row):
            table.cell(r_idx, c_idx).text = str(val)

    if conf.summary:
        doc.add_paragraph(f"战略背景与摘要：{conf.summary}")

    # 二、核心议题与成果文件
    doc.add_heading("二、核心议题与成果文件清单", level=1)
    for idx, ag in enumerate(conf.agendas, start=1):
        p = doc.add_paragraph()
        r = p.add_run(f"{idx}. [{ag.domain}] {ag.title}（优先级：{ag.priority}）")
        r.bold = True
        if ag.description:
            doc.add_paragraph(f"   讨论要点：{ag.description}")

    if conf.outcome_docs:
        doc.add_heading("主要成果文件", level=2)
        for d in conf.outcome_docs:
            p = doc.add_paragraph(style="List Bullet")
            p.add_run(f"{d.title}（文号：{d.doc_no}，约束力：{d.binding_level}，通过日：{d.adopted_date}）").bold = True
            if d.summary:
                p.add_run(f"\n摘要：{d.summary}")

    # 三、落实行动与红黄绿灯风险评估
    doc.add_heading("三、落实行动与红黄绿灯履约追踪", level=1)
    if conf.action_items:
        act_table = doc.add_table(rows=1, cols=6)
        act_table.style = "Table Grid"
        headers = ["行动编号", "落实行动内容", "牵头机构", "截止日期", "进度", "风险灯"]
        for i, h in enumerate(headers):
            act_table.cell(0, i).text = h
        risk_cn = {"green": "绿灯(正常)", "yellow": "黄灯(关注)", "red": "红灯(预警)"}
        for act in conf.action_items:
            row_cells = act_table.add_row().cells
            row_cells[0].text = act.code
            row_cells[1].text = act.title
            row_cells[2].text = act.lead_agency
            row_cells[3].text = str(act.due_date)
            row_cells[4].text = f"{act.progress_pct}%"
            row_cells[5].text = risk_cn.get(act.risk_level, act.risk_level)
    else:
        doc.add_paragraph("当前会议暂无登记的落实行动项。")

    # 四、近期审计追踪记录
    doc.add_heading("四、近期全链路审计追踪记录", level=1)
    if audit_logs:
        for log in audit_logs[:10]:
            doc.add_paragraph(
                f"[{log.created_at.strftime('%Y-%m-%d %H:%M')}] ({log.actor_username}) {log.detail or log.new_value}",
                style="List Bullet",
            )
    else:
        doc.add_paragraph("暂无近期变更审计记录。")

    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer
