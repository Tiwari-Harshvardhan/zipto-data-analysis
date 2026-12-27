"""Render submission Markdown to A4 PDFs with the installed matplotlib backend.

This offline renderer is an alternative to browser printing. Layout may differ
from the browser-rendered copies. Run with --output-dir to preview elsewhere.
"""
from argparse import ArgumentParser
from html.parser import HTMLParser
from pathlib import Path
from functools import lru_cache

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import mistune

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "submission"
W, H = 595.28, 841.89


@lru_cache(maxsize=32)
def measure_font(font):
    from PIL import ImageFont
    from matplotlib.font_manager import findfont, FontProperties
    face = findfont(FontProperties(family="DejaVu Sans", weight="bold"))
    return ImageFont.truetype(face, round(font*4))


class Blocks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.kind = None
        self.text = []
        self.table = None
        self.row = None
        self.cell = None
        self.list_stack = []
        self.links = []

    def flush(self):
        if self.kind:
            value = " ".join("".join(self.text).split())
            if value:
                self.blocks.append((self.kind, value))
                self.blocks.extend(("link", link) for link in self.links)
        self.links = []
        self.kind, self.text = None, []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "table":
            self.flush()
            self.table = []
        elif self.table is not None:
            if tag == "tr":
                self.row = []
            elif tag in ("td", "th"):
                self.cell = []
        elif tag in ("h1", "h2", "h3", "p", "li"):
            self.flush()
            self.kind = tag
            if tag == "li":
                self.text = ["• "]
        elif tag == "img":
            self.flush()
            self.blocks.append(("image", attrs.get("src", "")))
        elif tag == "a" and attrs.get("href", "").startswith("https://"):
            self.links.append(attrs["href"])
        elif tag == "div" and "pagebreak" in attrs.get("class", ""):
            self.flush()
            self.blocks.append(("break", ""))
        elif tag == "br":
            self.text.append(" ")

    def handle_endtag(self, tag):
        if self.table is not None:
            if tag in ("td", "th") and self.cell is not None:
                self.row.append(" ".join("".join(self.cell).split()))
                self.cell = None
            elif tag == "tr" and self.row is not None:
                self.table.append(self.row)
                self.row = None
            elif tag == "table":
                self.blocks.append(("table", self.table))
                self.table = None
        elif tag == self.kind:
            self.flush()

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
        elif self.kind:
            self.text.append(data)


def render(name, output):
    markdown = mistune.create_markdown(escape=False, plugins=["table"])
    parser = Blocks()
    parser.feed(markdown((SOURCE / (name + ".md")).read_text(encoding="utf-8")))
    parser.flush()
    memo = name == "CFO_Memo"
    margin = 48 if memo else 43
    size = 11 if memo else 10
    figures = []
    fig = None
    y = 0

    def new_page():
        nonlocal fig, y
        from matplotlib.lines import Line2D
        fig = plt.figure(figsize=(W/72, H/72))
        figures.append(fig)
        y = H-margin
        fig.add_artist(Line2D([margin/W, 1-margin/W], [35/H, 35/H],
                              transform=fig.transFigure, color="#b9cbdc", linewidth=0.8))
        fig.text(margin/W, 21/H, "ZIPTTO NIGHT OWL  /  ANALYSIS",
                 fontsize=7, color="#49627c")
        fig.text(1-margin/W, 21/H, str(len(figures)), ha="right",
                 fontsize=7, color="#49627c")

    def room(height):
        if y-height < 42:
            new_page()

    def line(text, x, top, font, color="#203047", bold=False):
        fig.text(x/W, top/H, text, va="top", fontsize=font,
                 color=color, weight="bold" if bold else "normal")

    def wrap(text, width, font):
        measure = measure_font(font)
        limit = max(12, width-2)*4
        lines, current = [], ""
        for word in text.split():
            candidate = (current + " " + word).strip()
            if measure.getlength(candidate) <= limit:
                current = candidate
                continue
            if current:
                lines.append(current)
            current = ""
            for char in word:
                if current and measure.getlength(current + char) > limit:
                    lines.append(current)
                    current = ""
                current += char
        return lines + ([current] if current else []) or [""]

    new_page()
    for kind, value in parser.blocks:
        if kind == "break":
            if y < H-margin-15:
                new_page()
        elif kind == "image":
            path = (SOURCE / value).resolve()
            if not path.is_file():
                continue
            image = plt.imread(path)
            width = min(W-2*margin, 180*image.shape[1]/image.shape[0])
            height = width*image.shape[0]/image.shape[1]
            room(height+12)
            ax = fig.add_axes([(W-width)/2/W, (y-height)/H, width/W, height/H])
            ax.imshow(image, aspect="auto")
            ax.axis("off")
            y -= height+12
        elif kind == "link":
            room(19)
            label = "Open Tableau Public" if "tableau.com" in value else "Open Ask the Data"
            fig.text(margin/W, y/H, label, va="top", fontsize=10,
                     color="#245c89", url=value)
            y -= 19
        elif kind == "table":
            if not value:
                continue
            cols = max(map(len, value))
            widths = [min(28, max(8, max((len(str(r[i])) for r in value if len(r)>i), default=8)))
                      for i in range(cols)]
            widths = [(W-2*margin)*w/sum(widths) for w in widths]
            font = 8 if not memo else 9
            for rownum, row in enumerate(value):
                cells = [wrap(str(row[i]) if i < len(row) else "", widths[i]-7, font)
                         for i in range(cols)]
                height = max(map(len, cells))*(font+2)+7
                room(height)
                if rownum == 0 or rownum % 2 == 0:
                    from matplotlib.patches import Rectangle
                    fig.add_artist(Rectangle((margin/W, (y-height)/H), (W-2*margin)/W,
                                             height/H, transform=fig.transFigure,
                                             color="#203b60" if rownum == 0 else "#edf3f8",
                                             zorder=-1))
                x = margin+3
                for i, cell in enumerate(cells):
                    for j, item in enumerate(cell):
                        line(item, x, y-3-j*(font+2), font,
                             "#ffffff" if rownum == 0 else "#203047", rownum == 0)
                    x += widths[i]
                y -= height
            y -= 9
        else:
            font = {"h1": 26, "h2": 15, "h3": 12}.get(kind, size)
            bold = kind.startswith("h")
            if bold:
                y -= 7
            lines = wrap(value, W-2*margin, font)
            for item in lines:
                room(font+4)
                line(item, margin, y, font, "#233d60" if bold else "#203047", bold)
                y -= font+4
            y -= 7 if bold else 5
    if memo and len(figures) != 1:
        raise ValueError("Memo exceeds one A4 page")
    with PdfPages(output) as pdf:
        for page in figures:
            page.canvas.draw()
            renderer = page.canvas.get_renderer()
            for item in page.texts:
                bounds = item.get_window_extent(renderer)
                assert (bounds.x0 >= 0 and bounds.y0 >= 0 and
                        bounds.x1 <= page.bbox.width and bounds.y1 <= page.bbox.height), item.get_text()
            pdf.savefig(page)
            plt.close(page)
    return len(figures)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=SOURCE)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    matplotlib.rcParams["pdf.fonttype"] = 42
    for document in ("CFO_Memo", "Final_Analysis_Report"):
        count = render(document, args.output_dir / (document + ".pdf"))
        print(f"{document}: {count} A4 page(s)")
