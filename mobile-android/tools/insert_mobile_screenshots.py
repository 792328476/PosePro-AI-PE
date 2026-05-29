from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


DESKTOP = Path(r"C:\Users\79232\Desktop")
DOC_PATH_FILE = DESKTOP / "mobile_docx_path.txt"
SCREENSHOT_DIR = DESKTOP / "运行时截图" / "移动端"


IMAGES = [
    (
        "（三）学生信息录入与训练账号建立",
        SCREENSHOT_DIR / "Screenshot_2026-05-15-05-00-57-857_com.example.poseonnxdemo[1].jpg",
        "图25  移动端学生信息录入与投屏模式选择界面",
    ),
    (
        "（四）训练前校准流程",
        SCREENSHOT_DIR / "calibration_test.png",
        "图26  手机放置校准与水平仪提示界面",
    ),
    (
        "（四）训练前校准流程",
        SCREENSHOT_DIR / "calibration_body_test[1].png",
        "图27  人体站位校准与姿态关键点检测界面",
    ),
    (
        "（四）训练前校准流程",
        SCREENSHOT_DIR / "body_countdown.png",
        "图28  人体站位通过后自动倒计时开始训练界面",
    ),
    (
        "（五）带教视频播放与训练画面组织",
        SCREENSHOT_DIR / "IMG_20260515_015901[1].jpg",
        "图29  开合跳训练过程中的带教视频悬浮与30秒进度显示界面",
    ),
    (
        "（七）组间反馈与语音提示",
        SCREENSHOT_DIR / "Screenshot_2026-05-15-02-29-26-840_com.example.poseonnxdemo[1].jpg",
        "图30  组间休息阶段动作分析结果与纠错反馈界面",
    ),
]


def set_run_font(run, bold=False):
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    run._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
    run._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
    run.font.size = Pt(12)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)


def set_paragraph_format(paragraph, first_line=True, center=False):
    paragraph.style = "Normal"
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.first_line_indent = Cm(0.846) if first_line else None
    paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    paragraph.paragraph_format.line_spacing = Pt(20)
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)


def insert_paragraph_after(paragraph, text="", center=False, first_line=True):
    new_p = OxmlElement("w:p")
    paragraph._p.addnext(new_p)
    p = paragraph._parent.add_paragraph()
    p._p = new_p
    p._element = new_p
    set_paragraph_format(p, first_line=first_line, center=center)
    if text:
        run = p.add_run(text)
        set_run_font(run)
    return p


def find_paragraph(doc, text, start=0):
    for index in range(start, len(doc.paragraphs)):
        if doc.paragraphs[index].text.strip() == text:
            return index, doc.paragraphs[index]
    raise ValueError(f"paragraph not found: {text}")


def find_section_end(doc, heading_index):
    for index in range(heading_index + 1, len(doc.paragraphs)):
        text = doc.paragraphs[index].text.strip()
        if text.startswith("（") and "）" in text:
            return index - 1
        if text.startswith("五、"):
            return index - 1
    return len(doc.paragraphs) - 1


def main():
    source = Path(DOC_PATH_FILE.read_text(encoding="utf-8-sig").strip())
    output = source.with_name(source.stem + "_配图版.docx")
    doc = Document(str(source))

    inserted_for_heading = {}
    for heading, image_path, caption in IMAGES:
        if not image_path.exists():
            raise FileNotFoundError(image_path)
        heading_index, _ = find_paragraph(doc, heading)
        count = inserted_for_heading.get(heading, 0)
        insert_after_index = find_section_end(doc, heading_index)
        insert_after = doc.paragraphs[insert_after_index]
        for _ in range(count):
            insert_after = insert_paragraph_after(insert_after, "")

        image_p = insert_paragraph_after(insert_after, center=True, first_line=False)
        image_p.add_run().add_picture(str(image_path), width=Cm(8.2))
        caption_p = insert_paragraph_after(image_p, caption, center=True, first_line=False)
        inserted_for_heading[heading] = count + 1

    doc.save(str(output))
    (DESKTOP / "mobile_docx_with_images_path.txt").write_text(str(output), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
