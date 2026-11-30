#!/usr/bin/env python3
"""
automation/generate_quiz_pdf.py

Generates a branded, print-ready A4 HTML and PDF from a New India Education daily Quiz
JSON (quiz-data/YYYY-MM-DD.json) matching the STEP 6 specification:
1. Self-contained print-ready HTML (<meta charset="utf-8">, Google Font "Noto Sans Devanagari")
2. Cover with Navy (#1B2A6B) & Orange (#FF6B00) branding, date,
   "15 प्रश्न — उत्तर व विस्तृत व्याख्या सहित", section-wise topic index
3. Question blocks (page-break-inside: avoid): number, section & difficulty tag,
   question (with preserved line breaks for multi-statement/matching), A/B/C/D options,
   ✔ + green highlight on correct option, and full explanation
4. NO colored emojis — ONLY plain symbols: ★ ✦ ₹ ❖ ◆ ▶ ✔ ● ▪ ➤
5. Running header/footer matching CA PDF (पृष्ठ X / Y)
"""

import argparse
import datetime
import html as html_lib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

try:
    from weasyprint import HTML
    HAVE_WEASYPRINT = True
except Exception:
    HAVE_WEASYPRINT = False

HINDI_MONTHS = {
    1: "जनवरी", 2: "फरवरी", 3: "मार्च", 4: "अप्रैल", 5: "मई", 6: "जून",
    7: "जुलाई", 8: "अगस्त", 9: "सितंबर", 10: "अक्टूबर", 11: "नवंबर", 12: "दिसंबर",
}
HINDI_DAYS = ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"]

ALLOWED_PLAIN_SYMBOLS = set("★✦₹❖◆▶✔●▪➤")

COLOR_EMOJI_RE = re.compile(
    "["
    "\U0001F1E0-\U0001FAFF"
    "\U0001F000-\U0001F0FF"
    "\U00002600-\U000027BF"
    "\U00002B00-\U00002BFF"
    "\U0000FE0F"
    "\U0000200D"
    "]+",
    flags=re.UNICODE,
)


def sanitize_plain_symbols(text):
    """Strip colored emojis while preserving allowed plain symbols ★ ✦ ₹ ❖ ◆ ▶ ✔ ● ▪ ➤."""
    if not text:
        return ""
    out = []
    for ch in text:
        if ch in ALLOWED_PLAIN_SYMBOLS:
            out.append(ch)
        elif COLOR_EMOJI_RE.match(ch):
            continue
        else:
            out.append(ch)
    cleaned = "".join(out)
    # Collapse accidental double spaces left after emoji removal, keeping newlines intact
    cleaned = "\n".join(re.sub(r" {2,}", " ", line).strip() for line in cleaned.splitlines())
    return cleaned.strip()


ORDERED_CATEGORIES = [
    ("National", "राष्ट्रीय घटनाक्रम", "#1B2A6B", "#EEF1FA"),
    ("International", "अंतरराष्ट्रीय घटनाक्रम", "#0B6E9C", "#E8F4FA"),
    ("Economic", "आर्थिक घटनाक्रम", "#9A6B00", "#FBF5E6"),
    ("Science-Defence-Tech", "विज्ञान, रक्षा एवं प्रौद्योगिकी", "#5B3A9E", "#F2EEFA"),
    ("Sports-Awards", "खेल, पुरस्कार एवं व्यक्तित्व", "#B0174F", "#FCEDF3"),
    ("Rajasthan-Sujas", "राजस्थान एवं सुजस", "#E35F00", "#FFF3EA"),
]

CATEGORY_META = {
    cat: (hindi, color, soft) for cat, hindi, color, soft in ORDERED_CATEGORIES
}
# Backwards-compatible aliases for older quiz JSONs
CATEGORY_META["Rajasthan"] = ("राजस्थान", "#E35F00", "#FFF3EA")
CATEGORY_META["Sujas"] = ("सुजस", "#1B2A6B", "#EEF1FA")

DIFFICULTY_META = {
    "easy": ("आसान", "#1B5E20", "#E8F5E9"),
    "medium": ("मध्यम", "#9A6B00", "#FBF5E6"),
    "hard": ("कठिन", "#B0174F", "#FCEDF3"),
}

OPT_LABELS = ["A", "B", "C", "D"]


def _font_uri(path):
    if not path:
        return ""
    abs_p = os.path.abspath(path)
    return Path(abs_p).as_uri() if os.path.exists(abs_p) else path


def _weekday_hindi(date_str):
    try:
        y, m, d = (int(x) for x in date_str.split("-"))
        return HINDI_DAYS[datetime.date(y, m, d).weekday()]
    except Exception:
        return ""


def build_html(data, hindi_date, eng_date="", font_regular="", font_bold="", site_url="omkarsir.com", quiz_page_url=""):
    questions = data["questions"]
    date_str = data.get("date", "")
    day_name = _weekday_hindi(date_str)
    if not quiz_page_url and date_str:
        quiz_page_url = f"https://{site_url}/quiz/{date_str}.html"

    font_reg_uri = _font_uri(font_regular)
    font_bold_uri = _font_uri(font_bold)
    local_font_css = ""
    if font_reg_uri:
        local_font_css += f"@font-face {{ font-family: 'NotoDevaLocal'; src: url('{font_reg_uri}'); font-weight: 400; }}\n"
    if font_bold_uri:
        local_font_css += f"@font-face {{ font-family: 'NotoDevaLocal'; src: url('{font_bold_uri}'); font-weight: 700; }}\n"

    # Count questions per category for topic index
    cat_counts = {}
    for q in questions:
        c = q.get("category", "")
        cat_counts[c] = cat_counts.get(c, 0) + 1

    idx_rows_list = []
    seen = set()
    for idx_num, (cat_key, hindi_name, color, _) in enumerate(ORDERED_CATEGORIES, start=1):
        cnt = cat_counts.get(cat_key, 0)
        if cnt > 0 or cat_key in ("National", "International", "Economic", "Science-Defence-Tech", "Sports-Awards", "Rajasthan-Sujas"):
            seen.add(cat_key)
            cnt_txt = f" ({cnt} प्रश्न)" if cnt else ""
            idx_rows_list.append(
                f'<div class="idx-row"><span class="idx-num" style="background:{color};">{idx_num}</span>'
                f'<span class="idx-name" style="color:{color};">★ {hindi_name}{cnt_txt}</span></div>'
            )
    for cat_key, cnt in cat_counts.items():
        if cat_key not in seen:
            hindi_name, color, _ = CATEGORY_META.get(cat_key, (cat_key, "#1B2A6B", "#EEF1FA"))
            idx_rows_list.append(
                f'<div class="idx-row"><span class="idx-num" style="background:{color};">◆</span>'
                f'<span class="idx-name" style="color:{color};">★ {hindi_name} ({cnt} प्रश्न)</span></div>'
            )
    idx_rows = "".join(idx_rows_list)

    q_html_parts = []
    for i, q in enumerate(questions, start=1):
        cat_hindi, color, soft = CATEGORY_META.get(q.get("category", ""), ("सामान्य", "#1B2A6B", "#EEF1FA"))
        diff_hindi, diff_color, diff_bg = DIFFICULTY_META.get(q.get("difficulty", ""), ("", "#5b6274", "#F3F4F6"))

        opts_parts = []
        for idx, opt in enumerate(q["options"]):
            is_correct = idx == q["correct_index"]
            label = OPT_LABELS[idx] if idx < len(OPT_LABELS) else str(idx + 1)
            opt_txt = html_lib.escape(sanitize_plain_symbols(opt))
            tick_html = ' <span class="tick">✔</span>' if is_correct else ""
            opts_parts.append(
                f'<div class="opt{" correct" if is_correct else ""}">'
                f'<span class="opt-label">({label})</span>'
                f'<span class="opt-text">{opt_txt}{tick_html}</span>'
                f'</div>'
            )

        q_text = html_lib.escape(sanitize_plain_symbols(q["question"]))
        explanation = html_lib.escape(
            sanitize_plain_symbols(q.get("explanation_full") or q.get("explanation_short", ""))
        )
        diff_pill = f'<span class="tag diff" style="color:{diff_color};background:{diff_bg};">● {diff_hindi}</span>' if diff_hindi else ""

        q_html_parts.append(f"""
        <div class="qblock" style="border-left: 4px solid {color};">
          <div class="qmeta">
            <span class="qnum" style="background:{color};">{i}</span>
            <span class="tag cat" style="color:{color};background:{soft};">★ {cat_hindi}</span>
            {diff_pill}
          </div>
          <div class="qtext">{q_text}</div>
          <div class="opts">{"".join(opts_parts)}</div>
          <div class="ans"><b>◆ व्याख्या:</b> {explanation}</div>
        </div>""")

    day_prefix = f"{day_name}, " if day_name else ""

    return f"""<!DOCTYPE html>
<html lang="hi">
<head>
<meta charset="utf-8">
<title>दैनिक करंट अफेयर्स क्विज़ — {hindi_date}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
{local_font_css}
@page {{
  size: A4;
  margin: 14mm;
  @top-left {{
    content: "Omkar Sir | New India Education";
    font-family: 'Noto Sans Devanagari', 'NotoDevaLocal', system-ui, sans-serif;
    font-size: 8pt;
    font-weight: 700;
    color: #1B2A6B;
  }}
  @top-right {{
    content: "दैनिक करंट अफेयर्स क्विज़ — {hindi_date}";
    font-family: 'Noto Sans Devanagari', 'NotoDevaLocal', system-ui, sans-serif;
    font-size: 8pt;
    font-weight: 700;
    color: #E35F00;
  }}
  @bottom-left {{
    content: "omkarsir.com";
    font-family: 'Noto Sans Devanagari', 'NotoDevaLocal', system-ui, sans-serif;
    font-size: 8pt;
    font-weight: 700;
    color: #1B2A6B;
  }}
  @bottom-right {{
    content: "पृष्ठ " counter(page) " / " counter(pages);
    font-family: 'Noto Sans Devanagari', 'NotoDevaLocal', system-ui, sans-serif;
    font-size: 8pt;
    color: #5b6274;
  }}
}}

@page:first {{
  @top-left {{ content: none; }}
  @top-right {{ content: none; }}
}}

* {{
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}}

html, body {{
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}}

body {{
  font-family: 'Noto Sans Devanagari', 'NotoDevaLocal', 'Kohinoor Devanagari', system-ui, sans-serif;
  color: #1f2433;
  font-size: 10pt;
  line-height: 1.5;
  background: #ffffff;
}}

b, strong {{
  font-weight: 700;
  color: #1B2A6B;
}}

a {{
  color: inherit;
  text-decoration: none;
}}

.cover {{
  background: #1B2A6B;
  color: #ffffff;
  border-radius: 12px;
  padding: 18px 20px 14px;
  text-align: center;
  border-bottom: 5px solid #FF6B00;
  margin-bottom: 14px;
}}

.cover-brand {{
  display: inline-block;
  background: rgba(255, 255, 255, 0.14);
  border: 1px solid rgba(255, 255, 255, 0.28);
  padding: 3px 12px;
  border-radius: 999px;
  font-size: 8.5pt;
  font-weight: 700;
  margin-bottom: 8px;
}}

.cover h1 {{
  font-size: 19pt;
  font-weight: 800;
  color: #ffffff;
  line-height: 1.3;
}}

.cover h1 span {{
  color: #FFB070;
}}

.cover-sub {{
  margin-top: 6px;
  font-size: 10pt;
  font-weight: 700;
  color: #FFB070;
}}

.cover-cred {{
  margin-top: 10px;
  background: #ffffff;
  color: #1B2A6B;
  border-radius: 8px;
  padding: 7px 12px;
  font-size: 9pt;
  font-weight: 700;
  border-left: 4px solid #FF6B00;
}}

.cover-link {{
  margin-top: 8px;
  font-size: 8.8pt;
  color: #E5E7EB;
}}

.idx-box {{
  background: #FFFDF9;
  border: 1.2px solid #EADCC5;
  border-radius: 10px;
  padding: 11px 15px;
  margin-bottom: 16px;
}}

.idx-title {{
  font-weight: 800;
  color: #1B2A6B;
  font-size: 11.5pt;
  border-bottom: 2.5px solid #FF6B00;
  padding-bottom: 5px;
  margin-bottom: 9px;
}}

.idx-grid {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px 14px;
}}

.idx-row {{
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 9.4pt;
  font-weight: 700;
}}

.idx-num {{
  display: inline-block;
  color: #ffffff;
  width: 18px;
  height: 18px;
  border-radius: 4px;
  text-align: center;
  line-height: 18px;
  font-size: 8.5pt;
  font-weight: 800;
  flex-shrink: 0;
}}

.qblock {{
  background: #ffffff;
  border-top: 1px solid #E5E7EB;
  border-right: 1px solid #E5E7EB;
  border-bottom: 1px solid #E5E7EB;
  border-radius: 7px;
  padding: 10px 13px;
  margin-bottom: 12px;
  page-break-inside: avoid;
  break-inside: avoid;
}}

.qmeta {{
  display: flex;
  align-items: center;
  gap: 7px;
  margin-bottom: 6px;
  flex-wrap: wrap;
}}

.qnum {{
  display: inline-block;
  color: #ffffff;
  width: 21px;
  height: 21px;
  border-radius: 50%;
  text-align: center;
  line-height: 21px;
  font-size: 9.5pt;
  font-weight: 800;
  flex-shrink: 0;
}}

.tag {{
  font-size: 8.2pt;
  font-weight: 700;
  padding: 2px 9px;
  border-radius: 999px;
}}

.qtext {{
  font-size: 10.2pt;
  font-weight: 700;
  color: #1B2A6B;
  line-height: 1.5;
  margin-bottom: 7px;
  white-space: pre-line;
}}

.opts {{
  margin: 0 0 8px 4px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}}

.opt {{
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 9.6pt;
  line-height: 1.45;
  padding: 4px 8px;
  border-radius: 5px;
  background: #F8F9FC;
  border: 1px solid #E5E7EB;
}}

.opt.correct {{
  background: #E8F5E9;
  border: 1.2px solid #4CAF50;
  border-left: 4px solid #00A651;
  color: #1B5E20;
  font-weight: 700;
}}

.opt-label {{
  font-weight: 800;
  color: #1B2A6B;
  flex-shrink: 0;
}}

.opt.correct .opt-label {{
  color: #1B5E20;
}}

.opt-text {{
  flex: 1;
}}

.tick {{
  color: #00A651;
  font-weight: 800;
  margin-left: 4px;
}}

.ans {{
  background: #FFF8F2;
  border-left: 3.5px solid #FF6B00;
  border-radius: 5px;
  padding: 6px 10px;
  font-size: 9.2pt;
  line-height: 1.48;
  color: #1f2433;
}}

.closing-box {{
  background: #1B2A6B;
  color: #ffffff;
  border-radius: 10px;
  padding: 11px 16px;
  text-align: center;
  margin-top: 14px;
  border-bottom: 4px solid #FF6B00;
  page-break-inside: avoid;
  break-inside: avoid;
}}

.closing-box a {{
  color: #FFB070;
  text-decoration: underline;
  font-weight: 700;
}}
</style>
</head>
<body>

<div class="cover">
  <div class="cover-brand">Omkar Sir | New India Education</div>
  <h1>★ दैनिक करंट अफेयर्स क्विज़ — <span>{hindi_date}</span></h1>
  <div class="cover-sub">{day_prefix}{len(questions)} प्रश्न — उत्तर व विस्तृत व्याख्या सहित</div>
  <div class="cover-cred">पिछले 8 सालों से Rajasthan GK पढ़ाने वाले सबसे Trusted Teacher — 6 लाख+ Students</div>
  <div class="cover-link">▶ ऑनलाइन अभ्यास करें: {quiz_page_url}</div>
</div>

<div class="idx-box">
  <div class="idx-title">◆ विषय सूची (खंडवार प्रश्न)</div>
  <div class="idx-grid">
    {idx_rows}
  </div>
</div>

{"".join(q_html_parts)}

<div class="closing-box">
  ➤ रोज़ की ऑनलाइन क्विज़ हल करें व स्कोर देखें: <a href="{quiz_page_url}">omkarsir.com</a>
</div>

</body>
</html>"""


def render_pdf(html_str, output_pdf):
    if HAVE_WEASYPRINT:
        try:
            HTML(string=html_str, base_url=".").write_pdf(output_pdf)
            print("Wrote (via WeasyPrint):", output_pdf)
            return
        except Exception as e:
            print(f"WeasyPrint failed ({e}), falling back to Chrome headless...")

    chrome_candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "google-chrome",
        "chromium",
    ]
    chrome_bin = None
    for cand in chrome_candidates:
        if cand.startswith("/") and os.path.exists(cand):
            chrome_bin = cand
            break
        elif not cand.startswith("/") and shutil.which(cand):
            chrome_bin = cand
            break

    if not chrome_bin:
        raise RuntimeError("Neither working WeasyPrint nor Google Chrome found for PDF generation.")

    with tempfile.NamedTemporaryFile("w", suffix=".html", encoding="utf-8", delete=False) as tf:
        tf.write(html_str)
        tf_path = tf.name

    try:
        cmd = [
            chrome_bin,
            "--headless",
            "--disable-gpu",
            "--disable-background-networking",
            "--no-pdf-header-footer",
            f"--print-to-pdf={os.path.abspath(output_pdf)}",
            Path(tf_path).as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
        if res.returncode != 0:
            raise RuntimeError(f"Chrome PDF generation failed: {res.stderr}")
        print("Wrote (via Chrome headless):", output_pdf)
    finally:
        if os.path.exists(tf_path):
            os.remove(tf_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("quiz_json")
    ap.add_argument("output_pdf")
    ap.add_argument("--hindi-date", required=True)
    ap.add_argument("--eng-date", required=False, default="")
    ap.add_argument("--font-regular", required=False, default="")
    ap.add_argument("--font-bold", required=False, default="")
    ap.add_argument("--site-url", default="omkarsir.com")
    ap.add_argument("--quiz-page-url", required=True)
    ap.add_argument("--html-out", required=False, help="Optional path to save the standalone print-ready HTML")
    args = ap.parse_args()

    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    font_reg = args.font_regular or os.path.join(repo_root, "automation", "fonts", "NotoMerged-Regular.ttf")
    font_bold = args.font_bold or os.path.join(repo_root, "automation", "fonts", "NotoMerged-Bold.ttf")

    with open(args.quiz_json, encoding="utf-8") as f:
        data = json.load(f)

    html_str = build_html(
        data, args.hindi_date, args.eng_date,
        font_reg, font_bold, args.site_url, args.quiz_page_url,
    )
    if args.html_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.html_out)), exist_ok=True)
        with open(args.html_out, "w", encoding="utf-8") as f:
            f.write(html_str)
        print("Wrote print-ready HTML:", args.html_out)

    os.makedirs(os.path.dirname(os.path.abspath(args.output_pdf)), exist_ok=True)
    render_pdf(html_str, args.output_pdf)


if __name__ == "__main__":
    main()
