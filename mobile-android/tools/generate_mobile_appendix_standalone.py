from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


DESKTOP = Path(r"C:\Users\79232\Desktop")
OUTPUT = DESKTOP / "代码生成" / "附录_移动端课程包接收训练执行与上传教程_单独版.docx"
SCREENSHOT_DIR = DESKTOP / "运行时截图" / "移动端"


SCREENSHOTS = {
    "login": (
        SCREENSHOT_DIR / "Screenshot_2026-05-15-05-00-57-857_com.example.poseonnxdemo[1].jpg",
        "图25  移动端学生信息录入与投屏模式选择界面",
    ),
    "level": (
        SCREENSHOT_DIR / "calibration_test.png",
        "图26  手机放置校准与水平仪提示界面",
    ),
    "body": (
        SCREENSHOT_DIR / "calibration_body_test[1].png",
        "图27  人体站位校准与姿态关键点检测界面",
    ),
    "countdown": (
        SCREENSHOT_DIR / "body_countdown.png",
        "图28  人体站位通过后自动倒计时开始训练界面",
    ),
    "training": (
        SCREENSHOT_DIR / "IMG_20260515_015901[1].jpg",
        "图29  开合跳训练过程中的带教视频悬浮与30秒进度显示界面",
    ),
    "feedback": (
        SCREENSHOT_DIR / "Screenshot_2026-05-15-02-29-26-840_com.example.poseonnxdemo[1].jpg",
        "图30  组间休息阶段动作分析结果与纠错反馈界面",
    ),
}


def set_run_font(run, bold=False, size=12, font="Times New Roman"):
    run.font.name = font
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    run._element.rPr.rFonts.set(qn("w:ascii"), font)
    run._element.rPr.rFonts.set(qn("w:hAnsi"), font)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)


def set_body_format(paragraph, first_line=True, center=False):
    paragraph.style = "Normal"
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.first_line_indent = Cm(0.846) if first_line else None
    paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    paragraph.paragraph_format.line_spacing = Pt(20)
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)


def add_para(doc, text, bold=False, center=False, first_line=True):
    p = doc.add_paragraph()
    set_body_format(p, first_line=first_line, center=center)
    run = p.add_run(text)
    set_run_font(run, bold=bold)
    return p


def add_image(doc, key):
    image_path, caption = SCREENSHOTS[key]
    if not image_path.exists():
        raise FileNotFoundError(image_path)

    # 图片段落不能使用固定20磅行距，否则Word会裁切行内图片。
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = None
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(0)
    p.add_run().add_picture(str(image_path), width=Cm(8.0))

    add_para(doc, caption, center=True, first_line=False)


def set_table_borders(table):
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = "w:" + edge
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "6")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "000000")


def set_cell_text(cell, text, bold=False):
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    cell.text = ""
    p = cell.paragraphs[0]
    set_body_format(p, first_line=False, center=False)
    run = p.add_run(text)
    set_run_font(run, bold=bold)


def add_table(doc, headers, rows):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    set_table_borders(table)
    for i, header in enumerate(headers):
        set_cell_text(table.rows[0].cells[i], header, bold=True)
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            set_cell_text(cells[i], value)
    return table


def add_code_table(doc, code):
    table = doc.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    set_table_borders(table)
    cell = table.cell(0, 0)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = None
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    p.paragraph_format.line_spacing = Pt(14)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run(code)
    set_run_font(run, size=9, font="Consolas")
    return table


def build_document():
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(2.6)

    add_para(doc, "四、移动端课程包接收、训练执行与结果上传操作教程", bold=True)
    add_para(
        doc,
        "本节说明移动端训练软件与桌面端课程导出功能之间的对接流程。桌面端完成动作模型训练、角度标注、动作排序、带教视频绑定和课程包导出后，移动端将课程包复制到工程资源目录中，并在运行时读取课程清单、动作角度配置和带教视频。与桌面端视频校验和早期移动端实时识别方式不同，本系统移动端采用分段离线分析策略：学生训练时先播放带教视频并开始训练，训练进行到一半时后台分析前半段学生动作，训练结束后继续分析后半段，并在组间休息区间汇总完成次数和纠错反馈。该设计用于降低低性能手机实时推理时的丢帧影响，提高动作计数和角度纠错结果的稳定性。"
    )

    add_para(doc, "（一）接收桌面端导出的课程包")
    add_para(
        doc,
        "桌面端点击“导出课程”后，会生成一个以课程编号命名的课程包文件夹。例如本系统测试课程包名称为 course_20260514043524_1_plan。移动端接收该课程包时，需要将整个文件夹复制到 Android 工程的 assets/courses 目录下，保证移动端打包时能够将课程清单、角度配置、动作映射和带教视频一并写入 APK。"
    )
    add_para(doc, "课程包放置路径示例如下：")
    add_code_table(doc, "app/src/main/assets/courses/course_20260514043524_1_plan")
    add_para(
        doc,
        "复制时应保持桌面端导出的目录结构不变。若课程包中包含 coach_videos 文件夹，则该文件夹中的带教视频也应随课程包一同复制；若课程包中包含 angle_settings.json、action_mapping.json、sports_config.json 等配置文件，也应保留在课程包根目录中，避免移动端读取课程时出现路径缺失。"
    )
    add_para(doc, "表2  移动端课程包主要文件说明")
    add_table(
        doc,
        ["文件或目录", "作用", "移动端处理方式"],
        [
            ["course_manifest.json", "记录课程动作顺序、训练次数、组数、休息时间和带教视频路径。", "由 CourseManager 解析，并按顺序生成移动端训练单元。"],
            ["angle_settings.json", "记录主角度阈值、理想角度和子角度纠错条件。", "由 MobilePackageManager/AppRepository 加载，供离线分析和纠错评价使用。"],
            ["action_mapping.json", "记录动作类别索引与中文动作名称之间的映射关系。", "用于保证桌面端导出动作与移动端动作配置一致。"],
            ["coach_videos/", "存放每个动作绑定的带教视频。", "训练开始前全屏播放，训练中缩小为悬浮小窗循环播放。"],
            ["sports_config.json", "记录动作库或运动项目配置。", "作为动作配置的辅助文件随包保存。"],
        ],
    )

    add_para(doc, "（二）移动端课程包读取与训练单元生成")
    add_para(
        doc,
        "移动端启动课程训练时，首先通过 CourseManager 读取 assets/courses 下的课程包。系统优先读取 course_manifest.json，获得动作名称、动作顺序、目标次数、组数、组间休息时间和带教视频路径。若某一动作设置了多组训练，移动端不会把它视为一个单一动作，而是自动展开为多个训练单元。例如开合跳设置为三组时，移动端会生成“开合跳第1组”“开合跳第2组”“开合跳第3组”三个连续训练单元。"
    )
    add_para(
        doc,
        "角度配置由移动端资源包中的 angle_settings.json 读取。该文件中的 max_angle 和 min_angle 用于动作计数阶段切换，ideal_max_angle 和 ideal_min_angle 用于评分或质量评价，correction_rules 用于设置子角度纠错条件。移动端在训练分析阶段会自动把桌面端导出的这些参数加载到本地分析流程中，因此课程包不仅包含课程顺序，也包含动作识别和动作质量判断所需的算法参数。"
    )
    add_para(doc, "代码段11  移动端课程包读取与训练单元生成")
    add_code_table(
        doc,
        """class CourseManager(private val context: Context, private val coursePackagePath: String) {
    private val manifest = loadManifest()
    private val config = loadConfig()
    private val trainingUnits = buildTrainingUnits()

    fun getCurrentAction(index: Int): CourseActionData {
        val unit = trainingUnits[index.coerceIn(0, trainingUnits.lastIndex)]
        return CourseActionData(
            name = unit.action.name,
            coachVideoFile = unit.action.coachVideoFile?.let { "$coursePackagePath/$it" },
            requirement = unit.requirement,
            setIndex = unit.setIndex,
            totalSets = unit.totalSets
        )
    }
}"""
    )

    add_para(doc, "（三）学生信息录入与训练账号建立")
    add_para(
        doc,
        "移动端进入训练前先显示学生信息录入界面。学生需要填写姓名和班级，系统将其作为本次训练的使用者账号信息。姓名和班级通过 Intent 传递到校准页和训练页，并在训练结束时与动作完成情况、纠错结果一起组成训练记录。该流程能够把移动端一次训练行为与具体学生建立对应关系，为后续成绩统计、教师查看和服务器端存储提供基础数据。"
    )
    add_image(doc, "login")
    add_para(doc, "代码段12  学生姓名、班级与投屏模式参数传递")
    add_code_table(
        doc,
        """startActivity(
    Intent(this, CourseCalibrationActivity::class.java)
        .putExtra(CourseTrainingActivityComplete.EXTRA_COURSE_ID, courseId)
        .putExtra(CourseTrainingActivityComplete.EXTRA_STUDENT_NAME, studentName)
        .putExtra(CourseTrainingActivityComplete.EXTRA_STUDENT_CLASS, studentClass)
        .putExtra(CourseTrainingActivityComplete.EXTRA_CASTING_MODE, castingMode)
)"""
    )

    add_para(doc, "（四）训练前校准流程")
    add_para(
        doc,
        "学生信息录入后，移动端进入训练前校准流程。第一步为手机放置校准，系统读取加速度传感器数据，计算 pitch 和 roll 角度，并以水平仪控件提示手机是否放平。该步骤用于减少手机摆放倾斜对画面采集和动作识别造成的影响。若课堂演示或设备条件不允许，学生也可以跳过该步骤。"
    )
    add_image(doc, "level")
    add_para(
        doc,
        "第二步为人体站位校准。界面中显示人体轮廓或姿态提示，学生需要站入画面中央，并按要求完成双手侧平举。系统通过 MediaPipe Pose 检测肩、肘、腕、髋、踝等关键点，判断人体是否居中、全身是否入镜、手臂是否接近侧平举。当校准条件连续满足约2秒后，系统自动进入训练流程。"
    )
    add_image(doc, "body")
    add_image(doc, "countdown")

    add_para(doc, "（五）带教视频播放与训练画面组织")
    add_para(
        doc,
        "每个动作第一组开始前，移动端会读取课程包中的带教视频并全屏播放。带教视频用于向学生展示动作节奏和动作形态。带教视频播放结束后并不会直接关闭，而是缩小为屏幕上方的悬浮小窗继续循环播放，便于学生训练时仍能参考示范动作。训练主画面以摄像头画面为底层；在当前调试和论文截图阶段，系统也支持使用本地测试视频模拟摄像头画面，从而在没有真实学生或拍摄环境不稳定时进行演示。"
    )
    add_image(doc, "training")
    add_para(
        doc,
        "训练界面上方左侧显示简化的分析状态，例如“分析中”“汇总中”“已完成”；底部显示动作名称、当前组数、30秒进度条和当前训练秒数。这样的界面组织方式避免了旧版界面中统计框、提示文字和分析结果互相遮挡的问题，也便于后期将手机画面投屏到电视端展示。"
    )

    add_para(doc, "（六）分段离线分析算法流程")
    add_para(
        doc,
        "移动端训练算法与桌面端实时校验流程不同。桌面端通常依赖本机算力对本地视频进行连续播放和实时校验；而移动端为了适配中低端手机，采用分段离线分析策略。以30秒一组训练为例，训练开始后学生跟随带教视频完成动作，训练进行到15秒时，系统开始分析前15秒画面；训练到30秒结束时，系统进入休息区间，同时继续分析后15秒画面。分析过程中，系统按固定时间间隔从视频中抽取帧，调用 MediaPipe Pose 提取人体关键点，再根据 angle_settings.json 中的主角度阈值和子角度纠错规则完成计数和质量评价。"
    )
    add_para(
        doc,
        "该策略的核心目的是把高负载的姿态推理从训练实时画面中剥离出来。学生训练时界面保持流畅，后台分析可以滞后进行；如果组间休息时间结束而分析尚未完成，系统会停留在休息页显示“动作分析还在进行中”，等待结果生成后再进入下一组。这样可以避免在结果未生成时直接开始下一组，保证反馈内容与当前组动作对应。"
    )
    add_para(doc, "表3  移动端分段分析主要参数")
    add_table(
        doc,
        ["参数", "当前取值", "说明"],
        [
            ["单组训练时长", "30秒", "当前开合跳演示组按30秒计时。"],
            ["分段方式", "前15秒、后15秒", "训练过半开始分析前半段，训练结束后继续分析后半段。"],
            ["抽帧间隔", "100ms", "约10fps抽帧分析，用于提高动作状态捕捉密度。"],
            ["姿态识别模型", "MediaPipe Pose Landmarker Lite", "在移动端提取人体33个姿态关键点。"],
            ["计数依据", "主角度max/min阈值", "通过最大、最小阶段切换判断动作周期。"],
            ["纠错依据", "correction_rules", "对子角度连续达标或不达标进行提示。"],
        ],
    )
    add_para(doc, "代码段13  训练过半分析前半段、训练结束分析后半段")
    add_code_table(
        doc,
        """val durationMs = 30_000L
val halfMs = durationMs / 2L
enqueueSegmentAnalysis(1, file, halfMs, 0L, halfMs, sourceDurationMs)

mainHandler.postDelayed({
    enqueueSegmentAnalysis(2, file, durationMs - halfMs, halfMs, durationMs, sourceDurationMs)
}, halfMs)

mainHandler.postDelayed({
    isTraining = false
    queueAnalysisCompletion()
    onActionCompleted()
}, durationMs)"""
    )

    add_para(doc, "（七）组间反馈与语音提示")
    add_para(
        doc,
        "每组训练完成后，移动端进入休息区间。系统汇总前半段和后半段分析结果，得到本组完成次数、有效识别帧数、处理帧数和子角度纠错结论。若检测到动作幅度不达标，例如开合跳腿部打开不足，休息区间会显示并通过TTS播报“跳跃时，请腿打开一点”等提示；若下一组动作有所改善，则播放恢复提示，例如“做得非常好，腿打开了”。这种反馈方式不是实时打断学生训练，而是在组间休息时给出下一组改进建议，更符合低算力移动端的推理节奏。"
    )
    add_image(doc, "feedback")
    add_para(
        doc,
        "反馈文本由 buildSetFeedback 方法生成，包含动作名称、组数、完成次数、纠错语句和下一组提示。系统使用 Android TextToSpeech 进行语音播报，并在结果生成时刷新休息页内容。"
    )

    add_para(doc, "（八）投屏模式与后置摄像头训练")
    add_para(
        doc,
        "考虑到课堂使用场景，移动端首页提供“投屏模式”选项。教师或学生可先通过系统无线投屏功能将手机画面投射到电视或大屏，再勾选投屏模式进入训练。该模式下，移动端校准和训练优先调用后置摄像头，学生站在手机后方进行动作，电视端同步显示训练界面、带教视频、进度条和休息反馈。由于后置摄像头画面不需要像前置摄像头一样做镜像显示，系统在投屏模式下会关闭姿态覆盖层的水平镜像处理。"
    )

    add_para(doc, "（九）训练结果上传接口预留")
    add_para(
        doc,
        "训练结束后，移动端会将本次训练的学生信息、课程编号、训练开始时间、训练结束时间和每组动作结果封装为 TrainingSessionUploadRequest。每组动作结果包括动作名称、组号、完成次数、纠错是否达标、反馈文本、处理帧数和检测帧数。当前系统尚未接入真实服务器，因此 TrainingUploadClient 中保留 uploadTrainingSession 方法作为上传接口占位。后续部署时，可在该方法中接入 Retrofit 或 OkHttp，将训练记录上传至教师端服务器或学校数据平台。"
    )
    add_para(doc, "代码段14  训练结果上传请求结构")
    add_code_table(
        doc,
        """data class TrainingSessionUploadRequest(
    val studentName: String,
    val studentClass: String,
    val courseId: String,
    val startedAtMillis: Long,
    val finishedAtMillis: Long,
    val actionResults: List<TrainingActionResult>
)"""
    )
    add_para(doc, "代码段15  服务器上传接口预留")
    add_code_table(
        doc,
        """class TrainingUploadClient {
    fun uploadTrainingSession(request: TrainingSessionUploadRequest): Boolean {
        // 服务器地址确定后，可在此处替换为Retrofit或OkHttp网络请求。
        SessionLogger.append("TrainingUploadClient", "upload placeholder")
        return true
    }
}"""
    )

    add_para(doc, "（十）移动端对接流程小结")
    add_para(
        doc,
        "综上，桌面端负责完成动作模型训练、角度阈值标注、课程动作排序、带教视频绑定和课程包导出；移动端负责接收课程包、读取课程清单、建立学生训练账号、完成训练前校准、播放带教视频、分段分析学生动作、在休息区间给出纠错反馈，并在训练结束后预留服务器上传接口。两端通过 course_manifest.json、angle_settings.json、action_mapping.json 和 coach_videos 文件夹实现数据对接，使教师在桌面端制作的课程能够在学生移动端按顺序执行。"
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUTPUT))
    print(OUTPUT)


if __name__ == "__main__":
    build_document()
