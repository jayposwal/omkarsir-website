#!/usr/bin/env python3
"""
automation/generate_ca_pdf.py

Generates a branded, print-ready A4 HTML and PDF for New India Education / Omkar Sir
daily Current Affairs matching the STEP 5 specification:
1. Self-contained print-ready HTML (<meta charset="utf-8">, Google Font "Noto Sans Devanagari")
2. Page size A4, ~14mm margin, running header & footer (पृष्ठ X / Y)
3. Page 1 Cover: Navy (#1B2A6B) rounded box with 5px orange (#FF6B00) bottom bar,
   date in light orange (#FFB070), weekday + news count, white credibility bar
4. विषय सूची (Table of Contents) with colored number boxes & " • " joined headlines
5. Each of the 6 sections starts on a new page with exact section colors (main / soft)
6. Continuous numbered cards with section left border, 11pt navy title, bullets,
   and light-background "🎯 परीक्षा के लिए:" box (break-inside: avoid)
7. Section-end 2-column "📌 परीक्षा हेतु मुख्य तथ्य" table (keyword in section color)
8. Closing navy box: "पूरा पढ़ें व रोज़ की Quiz दें: omkarsir.com"
"""

import argparse
import datetime
import html as html_lib
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from bs4 import BeautifulSoup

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

SECTIONS_CONFIG = [
    {
        "id": "national",
        "num": 1,
        "icon": "🇮🇳",
        "hindi": "राष्ट्रीय घटनाक्रम",
        "color": "#1B2A6B",
        "soft": "#EEF1FA",
    },
    {
        "id": "international",
        "num": 2,
        "icon": "🌍",
        "hindi": "अंतरराष्ट्रीय घटनाक्रम",
        "color": "#0B6E9C",
        "soft": "#E8F4FA",
    },
    {
        "id": "economic",
        "num": 3,
        "icon": "💰",
        "hindi": "आर्थिक घटनाक्रम",
        "color": "#9A6B00",
        "soft": "#FBF5E6",
    },
    {
        "id": "science",
        "num": 4,
        "icon": "🔬",
        "hindi": "विज्ञान, रक्षा एवं प्रौद्योगिकी",
        "color": "#5B3A9E",
        "soft": "#F2EEFA",
    },
    {
        "id": "sports",
        "num": 5,
        "icon": "🏆",
        "hindi": "खेल, पुरस्कार एवं व्यक्तित्व",
        "color": "#B0174F",
        "soft": "#FCEDF3",
    },
    {
        "id": "rajasthan",
        "num": 6,
        "icon": "🗺️",
        "hindi": "राजस्थान एवं सुजस",
        "color": "#E35F00",
        "soft": "#FFF3EA",
    },
]


def _font_uri(path):
    if not path:
        return ""
    abs_p = os.path.abspath(path)
    return Path(abs_p).as_uri() if os.path.exists(abs_p) else path


def extract_data_from_html(html_path):
    with open(html_path, encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "html.parser")

    base = os.path.basename(html_path)
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", base)
    date_str = m.group(1) if m else datetime.date.today().isoformat()

    y, mo, d = (int(x) for x in date_str.split("-"))
    dt = datetime.date(y, mo, d)
    day_name = HINDI_DAYS[dt.weekday()]
    hindi_date = f"{d} {HINDI_MONTHS[mo]} {y}"

    sections_data = []
    total_items_count = 0
    item_counter = 1

    for conf in SECTIONS_CONFIG:
        sec_id = conf["id"]
        block = soup.find(["section", "div"], id=sec_id)
        if not block and sec_id == "science":
            block = soup.find(["section", "div"], id="sdt")
        if not block and sec_id == "rajasthan":
            block = soup.find(["section", "div"], class_=re.compile(r"raj-sec"))

        if not block:
            continue

        items = []
        cards = block.select("article.card, div.card")
        if cards:
            for card in cards:
                h3 = card.select_one("h3")
                emoji = ""
                h3_text = ""
                if h3:
                    e_span = h3.select_one(".e")
                    if e_span:
                        emoji = e_span.get_text().strip()
                        title_spans = [s for s in h3.find_all("span", recursive=False) if "e" not in (s.get("class") or [])]
                        if title_spans:
                            h3_text = " ".join(s.get_text().strip() for s in title_spans).strip()
                        else:
                            h3_text = h3.get_text().replace(emoji, "", 1).strip()
                    else:
                        h3_text = h3.get_text().strip()

                bullets = []
                for li in card.select("ul li"):
                    b_html = "".join(str(c) for c in li.children)
                    bullets.append(b_html.strip())

                exam = card.select_one(".exam")
                exam_text = ""
                if exam:
                    exam_text = exam.get_text().strip()
                    exam_text = re.sub(r"^🎯\s*(?:परीक्षा\s*के\s*लिए\s*[:：]?)?\s*", "", exam_text)

                items.append({
                    "item_num": item_counter,
                    "emoji": emoji,
                    "title": h3_text,
                    "bullets": bullets,
                    "exam": exam_text,
                })
                item_counter += 1
        else:
            for item in block.select(".ca-item"):
                p = item.select_one("p")
                if p:
                    b_html = "".join(str(c) for c in p.children)
                    items.append({
                        "item_num": item_counter,
                        "emoji": "",
                        "title": "",
                        "bullets": [b_html.strip()],
                        "exam": "",
                    })
                    item_counter += 1

        takeaways = []
        kw_lis = block.select(".kw li")
        if kw_lis:
            for li in kw_lis:
                strong = li.find("strong")
                if strong:
                    key = strong.get_text().strip()
                    val = li.get_text().replace(key, "", 1).strip()
                    val = re.sub(r"^[:：]\s*", "", val)
                    takeaways.append({"key": key, "val": val})
                else:
                    takeaways.append({"key": "तथ्य", "val": li.get_text().strip()})

        total_items_count += len(items)
        sections_data.append({
            "conf": conf,
            "items": items,
            "takeaways": takeaways,
        })

    return {
        "date_str": date_str,
        "hindi_date": hindi_date,
        "day_name": day_name,
        "total_items": total_items_count,
        "sections": sections_data,
    }


def build_exact_styled_html(data, font_reg="", font_bold=""):
    hindi_date = data["hindi_date"]
    day_name = data["day_name"]
    total_items = data["total_items"]
    date_str = data["date_str"]

    font_reg_uri = _font_uri(font_reg)
    font_bold_uri = _font_uri(font_bold)
    local_font_css = ""
    if font_reg_uri:
        local_font_css += f"@font-face {{ font-family: 'NotoDevaLocal'; src: url('{font_reg_uri}'); font-weight: 400; }}\n"
    if font_bold_uri:
        local_font_css += f"@font-face {{ font-family: 'NotoDevaLocal'; src: url('{font_bold_uri}'); font-weight: 700; }}\n"

    toc_rows_html = []
    for sec in data["sections"]:
        conf = sec["conf"]
        titles = [html_lib.escape(it["title"]) for it in sec["items"] if it["title"]]
        summary_line = " • ".join(titles)
        row = f"""
        <div class="toc-row">
          <div class="toc-head">
            <span class="toc-badge" style="background:{conf['color']};">{conf['num']}</span>
            <span class="toc-cat-title" style="color:{conf['color']};">{conf['icon']} {conf['hindi']} ({len(sec['items'])} कार्ड)</span>
          </div>
          <div class="toc-summary">{summary_line}</div>
        </div>
        """
        toc_rows_html.append(row)

    sections_html = []
    for sec in data["sections"]:
        conf = sec["conf"]
        banner = f"""
        <div class="sec-banner" style="background:{conf['color']};">
          <span>खंड {conf['num']} | {conf['icon']} {conf['hindi']}</span>
          <span class="sec-cnt">{len(sec['items'])} खबरें</span>
        </div>
        """

        items_html = []
        for it in sec["items"]:
            bullets_li = "".join(
                f'<li><span class="bullet-dot" style="color:{conf["color"]};">•</span><span class="bullet-txt">{b}</span></li>'
                for b in it["bullets"]
            )
            exam_box = ""
            if it["exam"]:
                exam_box = f"""
                <div class="exam-box" style="background:{conf['soft']}; border-left: 3.5px solid {conf['color']};">
                  <span class="exam-label" style="color:{conf['color']};">🎯 परीक्षा के लिए:</span> {html_lib.escape(it['exam'])}
                </div>
                """

            emoji_prefix = f"{html_lib.escape(it['emoji'])} " if it["emoji"] else ""
            card = f"""
            <div class="news-card" style="border-left: 4px solid {conf['color']};">
              <div class="item-header">
                <span class="item-circle" style="background:{conf['color']};">{it['item_num']}</span>
                <span class="item-title">{emoji_prefix}{html_lib.escape(it['title'])}</span>
              </div>
              <ul class="item-bullets">
                {bullets_li}
              </ul>
              {exam_box}
            </div>
            """
            items_html.append(card)

        takeaways_html = ""
        if sec["takeaways"]:
            rows = "".join(
                f'<tr><td class="t-key" style="color:{conf["color"]};">{html_lib.escape(t["key"])}</td><td class="t-val">{html_lib.escape(t["val"])}</td></tr>'
                for t in sec["takeaways"]
            )
            takeaways_html = f"""
            <div class="takeaways-box" style="border-color:{conf['color']}40;">
              <div class="takeaways-title" style="color:{conf['color']};">📌 परीक्षा हेतु मुख्य तथ्य</div>
              <table class="takeaways-table">
                {rows}
              </table>
            </div>
            """

        sec_block = f"""
        <div class="section-container">
          {banner}
          <div class="items-list">
            {"".join(items_html)}
          </div>
          {takeaways_html}
        </div>
        """
        sections_html.append(sec_block)

    full_html = f"""<!DOCTYPE html>
<html lang="hi">
<head>
<meta charset="utf-8">
<title>दैनिक करंट अफेयर्स — {hindi_date} ({day_name})</title>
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
    content: "दैनिक करंट अफेयर्स — {hindi_date}";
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
  box-sizing: border-box;
  margin: 0;
  padding: 0;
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

.cover-box {{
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

.cover-box h1 {{
  font-size: 20pt;
  font-weight: 800;
  color: #ffffff;
  line-height: 1.3;
}}

.cover-box h1 span {{
  color: #FFB070;
}}

.cover-meta {{
  margin-top: 6px;
  font-size: 10pt;
  font-weight: 600;
  color: #F3F4F6;
}}

.cred-strip {{
  margin-top: 12px;
  background: #ffffff;
  color: #1B2A6B;
  border-radius: 8px;
  padding: 8px 12px;
  font-size: 9.2pt;
  font-weight: 700;
  border-left: 4px solid #FF6B00;
}}

.toc-box {{
  background: #FFFDF9;
  border: 1.2px solid #EADCC5;
  border-radius: 10px;
  padding: 12px 15px;
}}

.toc-title {{
  font-size: 12pt;
  font-weight: 800;
  color: #1B2A6B;
  border-bottom: 2.5px solid #FF6B00;
  padding-bottom: 5px;
  margin-bottom: 10px;
}}

.toc-row {{
  margin-bottom: 8px;
}}

.toc-row:last-child {{
  margin-bottom: 0;
}}

.toc-head {{
  display: flex;
  align-items: center;
  gap: 8px;
}}

.toc-badge {{
  display: inline-block;
  color: #ffffff;
  width: 19px;
  height: 19px;
  border-radius: 4px;
  text-align: center;
  line-height: 19px;
  font-size: 9pt;
  font-weight: 800;
  flex-shrink: 0;
}}

.toc-cat-title {{
  font-size: 10.2pt;
  font-weight: 800;
}}

.toc-summary {{
  font-size: 8.6pt;
  color: #374151;
  margin-left: 27px;
  line-height: 1.4;
  margin-top: 2px;
}}

.section-container {{
  page-break-before: always;
  break-before: page;
}}

.sec-banner {{
  color: #ffffff;
  border-radius: 7px;
  padding: 8px 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  font-size: 14pt;
  font-weight: 800;
  page-break-after: avoid;
  break-after: avoid;
}}

.sec-cnt {{
  background: rgba(255, 255, 255, 0.22);
  border-radius: 999px;
  padding: 2px 10px;
  font-size: 9pt;
  font-weight: 700;
}}

.news-card {{
  background: #ffffff;
  border-top: 1px solid #E5E7EB;
  border-right: 1px solid #E5E7EB;
  border-bottom: 1px solid #E5E7EB;
  border-radius: 6px;
  padding: 9px 12px;
  margin-bottom: 11px;
  page-break-inside: avoid;
  break-inside: avoid;
}}

.item-header {{
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 5px;
}}

.item-circle {{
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
  margin-top: 1px;
}}

.item-title {{
  font-size: 11pt;
  font-weight: 800;
  color: #1B2A6B;
  line-height: 1.38;
}}

.item-bullets {{
  margin: 3px 0 6px 26px;
  padding: 0;
  list-style: none;
}}

.item-bullets li {{
  font-size: 9.6pt;
  line-height: 1.48;
  color: #1f2433;
  margin-bottom: 3px;
  display: flex;
  align-items: flex-start;
}}

.bullet-dot {{
  font-weight: 800;
  margin-right: 6px;
  flex-shrink: 0;
  font-size: 10.5pt;
  line-height: 1.25;
}}

.bullet-txt {{
  flex: 1;
}}

.exam-box {{
  margin-left: 26px;
  border-radius: 5px;
  padding: 6px 10px;
  font-size: 9pt;
  line-height: 1.45;
  color: #1f2433;
}}

.exam-label {{
  font-weight: 800;
}}

.takeaways-box {{
  border: 1.5px solid #D1D5DB;
  border-radius: 7px;
  background: #FAFBFD;
  margin: 10px 0 4px;
  padding: 8px 11px;
  page-break-inside: avoid;
  break-inside: avoid;
}}

.takeaways-title {{
  font-size: 10pt;
  font-weight: 800;
  margin-bottom: 5px;
}}

.takeaways-table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 9pt;
}}

.takeaways-table tr {{
  border-top: 1px solid #E5E7EB;
}}

.takeaways-table tr:first-child {{
  border-top: none;
}}

.t-key {{
  width: 28%;
  padding: 4px 6px;
  font-weight: 800;
  vertical-align: top;
}}

.t-val {{
  padding: 4px 6px;
  color: #1f2433;
  line-height: 1.42;
}}

.closing-box {{
  background: #1B2A6B;
  color: #ffffff;
  border-radius: 10px;
  padding: 12px 16px;
  text-align: center;
  margin-top: 16px;
  border-bottom: 4px solid #FF6B00;
  page-break-inside: avoid;
  break-inside: avoid;
}}

.closing-title {{
  font-size: 10.5pt;
  font-weight: 700;
}}

.closing-title a {{
  color: #FFB070;
  text-decoration: underline;
}}

.closing-sub {{
  font-size: 8.5pt;
  color: #E5E7EB;
  margin-top: 4px;
}}
</style>
</head>
<body>

<div class="cover-box">
  <div class="cover-brand">Omkar Sir | New India Education</div>
  <h1>📰 दैनिक करंट अफेयर्स — <span>{hindi_date}</span></h1>
  <div class="cover-meta">{day_name} • 6 खंड • कुल {total_items} परीक्षा-उपयोगी ख़बरें</div>
  <div class="cred-strip">पिछले 8 सालों से Rajasthan GK पढ़ाने वाले सबसे Trusted Teacher — 6 लाख+ Students</div>
</div>

<div class="toc-box">
  <div class="toc-title">📑 विषय सूची</div>
  {"".join(toc_rows_html)}
</div>

{"".join(sections_html)}

<div class="closing-box">
  <div class="closing-title">पूरा पढ़ें व रोज़ की Quiz दें: <a href="https://omkarsir.com/quiz/{date_str}.html">omkarsir.com</a></div>
  <div class="closing-sub">Omkar Sir | New India Education • RAS एवं सभी प्रतियोगी परीक्षाओं हेतु</div>
</div>

</body>
</html>"""
    return full_html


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
    ap.add_argument("html_path")
    ap.add_argument("output_pdf")
    ap.add_argument("--hindi-date", required=False)
    ap.add_argument("--eng-date", required=False)
    ap.add_argument("--font-regular", required=False)
    ap.add_argument("--font-bold", required=False)
    ap.add_argument("--site-url", default="omkarsir.com")
    ap.add_argument("--html-out", required=False, help="Optional path to save the standalone print-ready HTML")
    args = ap.parse_args()

    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    font_reg = args.font_regular or os.path.join(repo_root, "automation", "fonts", "NotoMerged-Regular.ttf")
    font_bold = args.font_bold or os.path.join(repo_root, "automation", "fonts", "NotoMerged-Bold.ttf")

    data = extract_data_from_html(args.html_path)
    print(f"Extracted {len(data['sections'])} sections, {data['total_items']} items for {data['hindi_date']}")

    html_str = build_exact_styled_html(data, font_reg, font_bold)
    if args.html_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.html_out)), exist_ok=True)
        with open(args.html_out, "w", encoding="utf-8") as f:
            f.write(html_str)
        print("Wrote print-ready HTML:", args.html_out)

    os.makedirs(os.path.dirname(os.path.abspath(args.output_pdf)), exist_ok=True)
    render_pdf(html_str, args.output_pdf)


if __name__ == "__main__":
    main()
