"""Build the Chinese SmartEdu user manual with real screenshots.

Uses the compact_reference_guide document preset, with an explicit A4 page
override suitable for a Chinese software manual.
"""

from pathlib import Path
from datetime import date

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "docs" / "用户手册"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

NAVY = RGBColor(0x0B, 0x25, 0x45)
BLUE = RGBColor(0x1F, 0x4D, 0x78)
MUTED = RGBColor(0x5B, 0x69, 0x73)
INK = RGBColor(0x22, 0x2A, 0x30)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT_CN = "Microsoft YaHei"


def set_run_font(run, *, size=10.5, color=INK, bold=None, italic=None, font=FONT_CN):
    run.font.name = font
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), font)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), font)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), font)
    run.font.size = Pt(size)
    run.font.color.rgb = color
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def add_text(doc, text, *, size=10.5, color=INK, bold=None, italic=None, after=5, before=0, align=None):
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(before)
    paragraph.paragraph_format.space_after = Pt(after)
    paragraph.paragraph_format.line_spacing = 1.25
    if align is not None:
        paragraph.alignment = align
    run = paragraph.add_run(text)
    set_run_font(run, size=size, color=color, bold=bold, italic=italic)
    return paragraph


def add_heading(doc, text, level=1):
    paragraph = doc.add_paragraph(style=f"Heading {level}")
    paragraph.paragraph_format.keep_with_next = True
    run = paragraph.add_run(text)
    if level == 1:
        paragraph.paragraph_format.space_before = Pt(16)
        paragraph.paragraph_format.space_after = Pt(8)
        set_run_font(run, size=16, color=BLUE, bold=True)
    elif level == 2:
        paragraph.paragraph_format.space_before = Pt(11)
        paragraph.paragraph_format.space_after = Pt(6)
        set_run_font(run, size=13, color=BLUE, bold=True)
    else:
        paragraph.paragraph_format.space_before = Pt(8)
        paragraph.paragraph_format.space_after = Pt(4)
        set_run_font(run, size=11.5, color=NAVY, bold=True)
    return paragraph


def add_bullets(doc, items):
    for item in items:
        paragraph = doc.add_paragraph(style="List Bullet")
        paragraph.paragraph_format.left_indent = Cm(0.95)
        paragraph.paragraph_format.first_line_indent = Cm(-0.45)
        paragraph.paragraph_format.space_after = Pt(3)
        paragraph.paragraph_format.line_spacing = 1.2
        run = paragraph.add_run(item)
        set_run_font(run)


def add_figure(doc, relative_path, caption):
    path = ROOT / relative_path
    if not path.is_file():
        raise FileNotFoundError(path)
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(6)
    paragraph.paragraph_format.space_after = Pt(3)
    run = paragraph.add_run()
    run.add_picture(str(path), width=Inches(6.15))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(10)
    run = cap.add_run(caption)
    set_run_font(run, size=8.5, color=MUTED, italic=True)


def shade_cell(cell, value):
    properties = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), value)
    properties.append(shading)


def set_cell_width(cell, width_cm):
    cell.width = Cm(width_cm)
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.find(qn("w:tcW"))
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(int(width_cm * 567)))
    tc_w.set(qn("w:type"), "dxa")


def add_role_table(doc):
    rows = [
        ("角色", "主要入口", "核心工作"),
        ("管理员", "/manage/", "账号、栏目、课程审核、文章审核和教学运营"),
        ("教师", "/teaching/", "班级、课程资源、题库、作业考试、实践和学情"),
        ("学生", "/learning/", "授权课程、作业考试、成绩、问答和虚拟实训"),
        ("内容编辑", "/editor/", "新闻公告草稿和送审"),
    ]
    widths = [2.0, 2.3, 11.7]
    table = doc.add_table(rows=len(rows), cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for row_index, values in enumerate(rows):
        for col_index, value in enumerate(values):
            cell = table.cell(row_index, col_index)
            set_cell_width(cell, widths[col_index])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            shade_cell(cell, "1F4D78" if row_index == 0 else "FFFFFF")
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(2)
            run = paragraph.add_run(value)
            set_run_font(run, size=9.5, color=WHITE if row_index == 0 else INK, bold=row_index == 0)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_page_number_footer(section):
    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("智慧思政教育教学中心平台 V1.0  ·  ")
    set_run_font(run, size=8, color=MUTED)
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    paragraph._p.append(field)
    run = paragraph.add_run(" 页")
    set_run_font(run, size=8, color=MUTED)


doc = Document()
section = doc.sections[0]
section.orientation = WD_ORIENT.PORTRAIT
section.page_width = Cm(21)
section.page_height = Cm(29.7)
section.top_margin = Cm(2.0)
section.bottom_margin = Cm(1.8)
section.left_margin = Cm(2.2)
section.right_margin = Cm(2.2)
section.header_distance = Cm(1.0)
section.footer_distance = Cm(0.9)

styles = doc.styles
normal = styles["Normal"]
normal.font.name = FONT_CN
normal.font.size = Pt(10.5)
normal._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_CN)
normal.paragraph_format.space_after = Pt(5)
normal.paragraph_format.line_spacing = 1.25

header = section.header.paragraphs[0]
header.alignment = WD_ALIGN_PARAGRAPH.LEFT
run = header.add_run("SmartEdu XR  ·  智慧思政教育教学中心平台 V1.0")
set_run_font(run, size=8, color=MUTED)
add_page_number_footer(section)

add_text(doc, "SmartEdu", size=10, color=BLUE, bold=True, after=24, align=WD_ALIGN_PARAGRAPH.CENTER)
add_text(doc, "智慧思政教育教学中心平台 V1.0", size=25, color=NAVY, bold=True, after=8, align=WD_ALIGN_PARAGRAPH.CENTER)
add_text(doc, "用户手册", size=16, color=BLUE, after=20, align=WD_ALIGN_PARAGRAPH.CENTER)
add_text(doc, "适用对象：管理员、教师、学生、内容编辑与授权技术维护人员", size=10.5, color=MUTED, after=4, align=WD_ALIGN_PARAGRAPH.CENTER)
add_text(doc, "交付基线：7ff1ccd  ·  内部代号：SmartEdu XR", size=9.5, color=MUTED, after=30, align=WD_ALIGN_PARAGRAPH.CENTER)
add_text(doc, "本手册依据实际运行的网页端、Windows 客户端和三维资产交付目录编写。", size=10, color=INK, after=6, align=WD_ALIGN_PARAGRAPH.CENTER)
add_text(doc, "当前环境未完成 Android、平板、VR、真实 AI/TTS/ASR 服务和生产级 PostgreSQL/Redis 验证，相关内容按实际状态标记。", size=9.5, color=MUTED, after=0, align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_page_break()

add_heading(doc, "1 启动与登录")
add_text(doc, "项目根目录的「一键启动教学平台.bat」打开教师、学生共用的演示登录页。技术维护人员可在根目录执行以下命令启动开发服务。")
add_text(doc, r".\.venv\Scripts\python.exe manage.py migrate", size=9.5, color=BLUE, bold=True, after=2)
add_text(doc, r".\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000", size=9.5, color=BLUE, bold=True, after=8)
add_text(doc, "浏览器访问 http://127.0.0.1:8000/。统一登录入口为 /accounts/login/。账号由管理员创建，不提供公开注册，也不在交付文件中保存明文密码。")
add_role_table(doc)
add_figure(doc, "artifacts/xr/final-public-1440.png", "图 1  学院融媒体门户首页")
add_figure(doc, "docs/evidence/W02/w02-login-desktop.png", "图 2  统一账号登录页面")

add_heading(doc, "2 管理员操作")
add_text(doc, "进入 /manage/，在业务账号管理中创建、启停教师、学生和内容编辑账号；在栏目管理中配置门户栏目。课程审核位于 /manage/courses/，新闻公告审核位于 /manage/articles/。")
add_bullets(doc, [
    "创建账号时核对角色、组织、显示名称和初始密码，不共享管理员密码。",
    "课程发布前核对课程封面、章节、授权班级和教学资源。",
    "文章发布前核对栏目、摘要、封面、正文和审核意见。",
    "三维场景发布前核对场景资产、许可、版本和授权班级。",
])
add_figure(doc, "docs/evidence/W02/w02-admin-workspace-desktop.png", "图 3  管理员工作台")
add_figure(doc, "docs/evidence/P03_P05/admin-article-review-1440.png", "图 4  新闻公告审核")

add_heading(doc, "3 教师教学中心")
add_text(doc, "进入 /teaching/。教师可创建班级、添加或批量导入学生，创建课程和章节，上传合法教学资源并提交管理员审核。题库支持单选、多选、填空、判断和问答题；作业与考试配置开放时间、截止时间、时长和答题次数。")
add_bullets(doc, [
    "主观题、实践报告和成绩发布均在服务端校验权限和状态。",
    "学生成绩、跨教师课程和未授权班级不能通过修改 URL 获取。",
    "学情分析使用真实课程、学习时长、提交和批阅记录。",
])
add_figure(doc, "artifacts/xr/final-teacher-1440.png", "图 5  教师教学工作台")
add_figure(doc, "docs/evidence/P03_P05/question-bank-1440.png", "图 6  五类题型题库管理")

add_heading(doc, "4 学生学习中心")
add_text(doc, "进入 /learning/。学生只能访问本人班级获得授权的已发布课程。课程学习、作业、考试、实践、问答和成绩均按服务端权限返回。")
add_text(doc, "考试倒计时仅用于界面提示，最终截止时间、答题次数和超时处理由服务端验证。正式提交后不要重复刷新或重复提交；系统具备幂等保护。")
add_figure(doc, "docs/evidence/P03_P05/student-course-learning-1440.png", "图 7  学生课程学习")
add_figure(doc, "docs/evidence/P03_P05/student-exam-taking-1440.png", "图 8  学生考试答题")

add_heading(doc, "5 内容编辑工作台")
add_text(doc, "进入 /editor/。内容编辑可以创建新闻、公告和摘要，使用项目本地富文本工具栏编辑正文并保存草稿。草稿送审后必须由管理员审核；退回稿按审核意见修改后重新送审。")
add_figure(doc, "docs/evidence/P03_P05/article-editor-1440.png", "图 9  内容编辑工作台")

add_heading(doc, "6 三维场景与多人教学")
add_text(doc, "教师进入 /teaching/xr/，选择已启用的三维资产创建场景。编辑器支持真实模型对象选择、拖拽添加、移动、旋转、缩放、网格吸附、墙面吸附、复制、删除、撤销、重做、材质颜色、碰撞代理、热点、保存和历史恢复。")
add_text(doc, "管理员发布场景并授权班级后，学生从 /learning/xr/ 进入。教师创建六位教学房间，学生输入编号加入。系统通过 WebSocket 同步在线成员、位置、朝向和课堂消息；单进程验证已通过，生产多 worker 仍需共享通道和容量测试。")
add_figure(doc, "artifacts/xr/v21-editor-1440.png", "图 10  三维场景编辑器")
add_figure(doc, "artifacts/xr/digital-human-multiroom-1440.png", "图 11  多人教学空间与数字人角色")

doc.add_page_break()
add_heading(doc, "7 AI 教学助手与数字人")
add_text(doc, "进入 /ai/，选择十类内置智能体或自定义智能体，再选择模型服务。会话可以关联当前账号有权访问的课程；系统只向模型提供已授权课程标题、章节和资源标题。AI 返回内容会保存为草稿，必须送审并经管理员审核。")
add_text(doc, "模型服务未配置或未授权时显示“服务未连接”，不会产生模拟回答。不得输入学生隐私、密码、密钥、未公开成绩或未经授权的内部资料。")
add_text(doc, "进入 /ai/digital-human/ 可查看原创技术数字人的待机、行走、讲解和基础口型动画。正式商业美术、声音克隆和肖像授权仍需负责人确认。")
add_figure(doc, "artifacts/xr/ai-workspace-course-1440.png", "图 12  AI 教学助手与课程关联")
add_figure(doc, "artifacts/xr/final-digital-human-1440.png", "图 13  数字人动画预览")

add_heading(doc, "8 Windows 客户端")
add_text(doc, "解压 SmartEdu-XR-Windows-1.0.0-win-x64.zip，运行 SmartEdu.Desktop.exe。客户端支持登录、云端内容、我的课程、本地内容、下载管理、学习记录、个人中心和系统设置。")
add_text(doc, "下载使用短期授权，支持进度、取消、失败重试、Range 续传和 SHA-256 校验。访问令牌通过 Windows DPAPI 保护，不写入明文配置。")
add_figure(doc, "docs/evidence/P06/windows-client-dashboard-final.png", "图 14  Windows 客户端首页")
add_figure(doc, "docs/evidence/P06/windows-client-local-content.png", "图 15  Windows 客户端本地内容")

add_heading(doc, "9 中文模型资产")
add_text(doc, "正式模型副本位于 delivery/中文资产交付/三维模型/，按 001 至 010 场景和 011 数字人分类。每个场景目录包含模型原件、FBX 三维模型、GLB 运行模型、贴图及材质、效果图和原始验证报告。")
add_bullets(doc, [
    "中文文件是交付副本，程序仍使用稳定的内部 asset ID 和原始运行路径。",
    "骨骼、动画、对象层级和内部节点名称不因交付文件中文命名而改变。",
    "Maya 原件在另一台电脑打开时需要重新定位贴图目录。",
    "FBX 伴随纹理目录同时保留原名称和中文同名目录，兼容不同导入器。",
])
add_figure(doc, "delivery/中文资产交付/三维模型/003_中国精神谱系馆/效果图/室内广角.png", "图 16  中文交付场景效果图")

add_heading(doc, "10 故障处理与维护")
add_bullets(doc, [
    "登录失败：核对账号状态、密码和限速提示，不绕过服务端权限。",
    "模型无法加载：核对授权、GLB 完整性、原始运行路径和服务器日志。",
    "下载失败：检查网络、下载授权、磁盘空间及 SHA-256。",
    "AI 服务未连接：由负责人配置合法接口和密钥，不把密钥写入源码或手册。",
    "离线资源过期：重新连接并完成授权，不得无限期绕过撤销策略。",
])
add_text(doc, "升级前先备份数据库和资源文件。production 环境必须使用独立 PostgreSQL/Redis、HTTPS、反向代理和正式备份策略，并完成实际部署验收。")

add_heading(doc, "11 交付边界")
add_text(doc, "本手册不代替学校正式验收、软件著作权证书或授权文件。十套场景目前为候选资产，正式艺术质量、史料内容、字体/贴图/模型授权仍需负责人确认。Android、平板、VR、真实 AI/TTS/ASR 和生产多进程通信未在当前环境完成验证。")

doc.core_properties.title = "智慧思政教育教学中心平台 V1.0 用户手册"
doc.core_properties.subject = "SmartEdu XR 用户手册"
doc.core_properties.author = "SmartEdu XR 项目组"
doc.core_properties.comments = "根据实际运行界面和交付资产整理"

docx_path = OUTPUT_DIR / "智慧思政教育教学中心平台V1.0_用户手册.docx"
doc.save(docx_path)
print(docx_path)
