"""Markdown instruction to a readable PDF. DejaVu covers Cyrillic."""

from pathlib import Path

from fpdf import FPDF

ROOT = Path("/workspace/ad-reel/guide")
SRC = ROOT / "grok-bot-instrukciya.md"
OUT = ROOT / "grok-bot-instrukciya.pdf"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def soften(text):
    parts = []
    for token in text.split(" "):
        if len(token) > 42:
            token = token.replace("/", "/ ")
        parts.append(token)
    return " ".join(parts)


def main():
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, margin=18)
    pdf.add_font("Body", "", FONT)
    pdf.add_font("Body", "B", FONTB)
    pdf.add_font("Mono", "", MONO)
    pdf.add_page()
    in_code = False
    for raw in SRC.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            pdf.set_font("Mono", size=8.5)
            pdf.set_text_color(20, 20, 20)
            pdf.multi_cell(0, 4.6, soften(line) if line else " ", new_x="LMARGIN", new_y="NEXT")
            continue
        if line.startswith("# "):
            pdf.ln(2)
            pdf.set_font("Body", "B", 18)
            pdf.multi_cell(0, 9, line[2:], new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
        elif line.startswith("## "):
            pdf.ln(3)
            pdf.set_font("Body", "B", 14)
            pdf.multi_cell(0, 8, line[3:], new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
        elif line.startswith("- "):
            pdf.set_font("Body", size=11)
            pdf.multi_cell(0, 6, soften("• " + line[2:]), new_x="LMARGIN", new_y="NEXT")
        elif line == "":
            pdf.ln(2)
        else:
            pdf.set_font("Body", size=11)
            pdf.multi_cell(0, 6, soften(line), new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(OUT))
    print(OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
