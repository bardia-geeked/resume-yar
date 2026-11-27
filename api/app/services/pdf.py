from html import escape
from pathlib import Path

from weasyprint import HTML

from app.schemas.resume import Resume

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
FONTS = Path(__file__).resolve().parent.parent / "static" / "fonts"


def _font_path() -> str:
    return str((FONTS / "Vazirmatn-Regular.ttf").resolve())


def render_sample_pdf() -> bytes:
    html = (TEMPLATES / "sample_resume.html").read_text(encoding="utf-8")
    html = html.replace("{{ font_path }}", _font_path())
    return HTML(string=html, base_url=str(TEMPLATES)).write_pdf()


def render_resume_pdf(resume: Resume) -> bytes:
    rtl = resume.language == "fa"
    summary_block = ""
    if resume.summary:
        heading = "خلاصه" if rtl else "Summary"
        summary_block = f"<h2>{heading}</h2><p>{escape(resume.summary)}</p>"
    skills_block = ""
    if resume.skills:
        heading = "مهارت‌ها" if rtl else "Skills"
        skills_block = f"<h2>{heading}</h2><p class=\"skills\">{escape(' · '.join(resume.skills))}</p>"
    sections_html = []
    for section in resume.sections:
        items = "".join(f"<li>{escape(b.text)}</li>" for b in section.bullets)
        sections_html.append(f"<h2>{escape(section.title)}</h2><ul>{items}</ul>")
    html = (TEMPLATES / "resume.html").read_text(encoding="utf-8")
    html = (
        html.replace("{{ lang }}", "fa" if rtl else "en")
        .replace("{{ dir }}", "rtl" if rtl else "ltr")
        .replace("{{ align }}", "right" if rtl else "left")
        .replace("{{ font_path }}", _font_path())
        .replace("{{ full_name }}", escape(resume.full_name))
        .replace("{{ headline }}", escape(resume.headline))
        .replace("{{ summary_block }}", summary_block)
        .replace("{{ skills_block }}", skills_block)
        .replace("{{ sections_block }}", "".join(sections_html))
    )
    return HTML(string=html, base_url=str(TEMPLATES)).write_pdf()
