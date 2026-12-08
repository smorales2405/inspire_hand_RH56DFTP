"""Convierte el informe Markdown a PDF (Markdown -> LaTeX -> xelatex).

Cubre el subconjunto que usa el informe: títulos, párrafos, negrita/cursiva/código,
listas (anidadas), citas, reglas, tablas GFM (con imágenes dentro) y figuras.
Las fotos se giran según su EXIF (LaTeX lo ignora) y se reducen para el PDF.

Uso: python3 informe_md_a_pdf.py informe.md [--out informe.pdf] [--build dir]
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

from markdown_it import MarkdownIt
from PIL import Image, ImageOps

p = argparse.ArgumentParser()
p.add_argument("md")
p.add_argument("--out", default=None)
p.add_argument("--build", default=None)
p.add_argument("--max-px", type=int, default=1800, help="lado mayor de las fotos en el PDF")
a = p.parse_args()

MD = os.path.abspath(a.md)
SRC_DIR = os.path.dirname(MD)
OUT = os.path.abspath(a.out or os.path.splitext(MD)[0] + ".pdf")
BUILD = a.build or tempfile.mkdtemp(prefix="informe_pdf_")
os.makedirs(BUILD, exist_ok=True)

ESC = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&",
       "#": r"\#", "^": r"\^{}", "_": r"\_", "~": r"\textasciitilde{}", "%": r"\%"}
BADGES = {"✅": r"{\color{ok}\bfseries ✔}", "⚠️": r"{\color{warn}\bfseries ⚠}",
          "⚠": r"{\color{warn}\bfseries ⚠}", "❌": r"{\color{bad}\bfseries ✘}"}


def esc(s):
    ph = {}
    for i, (k, v) in enumerate(BADGES.items()):
        tag = f"\uE000{i}\uE001"
        s = s.replace(k, tag)
        ph[tag] = v
    s = s.replace("\uFE0F", "")
    s = "".join(ESC.get(ch, ch) for ch in s)
    for tag, v in ph.items():
        s = s.replace(tag, v)
    return s


def esc_code(s):
    s = esc(s)
    return re.sub(r"(/|\\_|\.|-)", r"\1\\allowbreak{}", s)


_img_n = [0]


def imagen(src):
    """Copia/reduce la imagen al directorio de compilación; devuelve el nombre."""
    path = os.path.join(SRC_DIR, src)
    _img_n[0] += 1
    ext = os.path.splitext(src)[1].lower()
    name = f"img{_img_n[0]:02d}{'.jpg' if ext in ('.jpg', '.jpeg') else ext}"
    dst = os.path.join(BUILD, name)
    if ext in (".jpg", ".jpeg"):
        im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        im.thumbnail((a.max_px, a.max_px))
        im.save(dst, quality=85)
    else:
        shutil.copy(path, dst)
    return name


def inline(tok, in_table=False):
    out = []
    for c in tok.children or []:
        t = c.type
        if t == "text":
            out.append(esc(c.content))
        elif t in ("softbreak",):
            out.append(" ")
        elif t == "hardbreak":
            out.append(r"\newline ")
        elif t == "strong_open":
            out.append(r"\textbf{")
        elif t == "em_open":
            out.append(r"\textit{")
        elif t in ("strong_close", "em_close"):
            out.append("}")
        elif t == "code_inline":
            out.append(r"\texttt{" + esc_code(c.content) + "}")
        elif t == "image":
            n = imagen(c.attrs["src"])
            h = "0.30" if in_table else "0.60"
            out.append(rf"\includegraphics[width=\linewidth,height={h}\textheight,keepaspectratio]{{{n}}}")
        elif t == "link_open":
            out.append(r"\href{" + c.attrs.get("href", "") + "}{")
        elif t == "link_close":
            out.append("}")
    return "".join(out)


def texto_plano(tok):
    n = 0
    for c in tok.children or []:
        n += 40 if c.type == "image" else len(c.content or "")
    return n


def tabla(tokens, i):
    """tokens[i] = table_open. Devuelve (latex, índice tras table_close)."""
    head, body, row, in_head = [], [], None, False
    while tokens[i].type != "table_close":
        t = tokens[i]
        if t.type == "thead_open":
            in_head = True
        elif t.type == "tbody_open":
            in_head = False
        elif t.type == "tr_open":
            row = []
        elif t.type == "tr_close":
            (head if in_head else body).append(row)
        elif t.type == "inline":
            row.append(t)
        i += 1
    ncol = len((head or body)[0])
    lens = []
    for k in range(ncol):
        vals = [texto_plano(r[k]) for r in body if k < len(r)]
        h = 1.15 * texto_plano(head[0][k]) if head and k < len(head[0]) else 0.0
        lens.append(max(6.0, h, sum(vals) / len(vals) if vals else 0.0))
    mean = sum(lens) / ncol
    f = [min(2.4, max(0.55, x / mean)) for x in lens]
    s = sum(f)
    f = [x * ncol / s for x in f]
    spec = " ".join(rf">{{\hsize={x:.3f}\hsize\raggedright\arraybackslash}}X" for x in f)
    L = [r"\begingroup\small", rf"\begin{{xltabular}}{{\linewidth}}{{{spec}}}", r"\toprule"]
    hdr = head[0] if head else None
    if hdr and any((c.content or "").strip() for c in hdr):
        L.append(" & ".join(r"\textbf{" + inline(c, True) + "}" for c in hdr) + r" \\ \midrule")
        L.append(r"\endhead")
    for r in body:
        cells = [inline(c, True) for c in r] + [""] * (ncol - len(r))
        L.append(" & ".join(cells) + r" \\")
    L += [r"\bottomrule", r"\end{xltabular}", r"\endgroup", ""]
    return "\n".join(L), i + 1


md = MarkdownIt("commonmark").enable("table")
tokens = md.parse(open(MD, encoding="utf-8").read())
body, titulo, i, lists = [], None, 0, []
while i < len(tokens):
    t = tokens[i]
    ty = t.type
    if ty == "heading_open":
        txt = inline(tokens[i + 1])
        if t.tag == "h1" and titulo is None:
            titulo = txt
            body.append(r"{\LARGE\bfseries " + txt + r"\par}\vspace{2pt}{\color{gray}\rule{\linewidth}{0.8pt}}\par\medskip")
        elif t.tag in ("h1", "h2"):
            body.append(r"\section*{" + txt + "}")
        else:
            body.append(r"\subsection*{" + txt + "}")
        i += 3
        continue
    if ty == "paragraph_open":
        il = tokens[i + 1]
        kids = [c for c in il.children if not (c.type == "text" and not c.content.strip())]
        if len(kids) == 1 and kids[0].type == "image":
            body.append(r"\begin{center}" + inline(il) + r"\end{center}")
        elif t.hidden:          # párrafo dentro de una lista compacta
            body.append(inline(il))
        else:
            body.append(inline(il) + r"\par")
        i += 3
        continue
    if ty == "bullet_list_open":
        body.append(r"\begin{itemize}[leftmargin=1.4em,itemsep=1pt,topsep=2pt]")
    elif ty == "ordered_list_open":
        body.append(r"\begin{enumerate}[leftmargin=1.6em,itemsep=1pt,topsep=2pt]")
    elif ty == "bullet_list_close":
        body.append(r"\end{itemize}")
    elif ty == "ordered_list_close":
        body.append(r"\end{enumerate}")
    elif ty == "list_item_open":
        body.append(r"\item ")
    elif ty == "blockquote_open":
        body.append(r"\begin{nota}")
    elif ty == "blockquote_close":
        body.append(r"\end{nota}")
    elif ty == "hr":
        body.append(r"\par\smallskip{\color{lightgray}\rule{\linewidth}{0.4pt}}\par\smallskip")
    elif ty == "table_open":
        latex, i = tabla(tokens, i)
        body.append(latex)
        continue
    elif ty == "fence" or ty == "code_block":
        body.append(r"\begin{verbatim}" + "\n" + t.content + r"\end{verbatim}")
    i += 1

titulo_corto = re.sub(r"\\[a-zA-Z]+\{?|[{}]", "", titulo or "Informe")
pre = rf"""\documentclass[10pt,a4paper]{{article}}
\usepackage[margin=1.9cm,headheight=14pt]{{geometry}}
\usepackage[spanish,es-noshorthands]{{babel}}
\usepackage{{fontspec}}
\setmainfont{{DejaVu Sans}}[Scale=0.9]
\setmonofont{{DejaVu Sans Mono}}[Scale=0.82]
\usepackage{{xcolor,graphicx,booktabs,xltabular,array,enumitem,fancyhdr,lastpage}}
\usepackage[hidelinks]{{hyperref}}
\definecolor{{ok}}{{HTML}}{{008a17}}\definecolor{{warn}}{{HTML}}{{b07800}}\definecolor{{bad}}{{HTML}}{{d03030}}
\setlength{{\parindent}}{{0pt}}\setlength{{\parskip}}{{5pt}}
\renewcommand{{\arraystretch}}{{1.25}}
\newenvironment{{nota}}{{\par\smallskip\begin{{minipage}}{{\linewidth}}\color{{darkgray}}\leftskip=1em\small}}{{\end{{minipage}}\par\smallskip}}
\pagestyle{{fancy}}\fancyhf{{}}
\fancyfoot[L]{{\footnotesize\color{{gray}}{titulo_corto}}}
\fancyfoot[R]{{\footnotesize\color{{gray}}\thepage\ /\ \pageref{{LastPage}}}}
\renewcommand{{\headrulewidth}}{{0pt}}
\usepackage{{titlesec}}
\titleformat*{{\section}}{{\large\bfseries}}
\titleformat*{{\subsection}}{{\normalsize\bfseries}}
\titlespacing*{{\section}}{{0pt}}{{12pt}}{{4pt}}
\titlespacing*{{\subsection}}{{0pt}}{{8pt}}{{3pt}}
\begin{{document}}
"""
tex = pre + "\n".join(body) + "\n\\end{document}\n"
with open(os.path.join(BUILD, "informe.tex"), "w", encoding="utf-8") as f:
    f.write(tex)
for _ in range(3):
    r = subprocess.run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", "informe.tex"],
                       cwd=BUILD, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-3000:])
        sys.exit(f"xelatex falló; ver {BUILD}/informe.log")
shutil.copy(os.path.join(BUILD, "informe.pdf"), OUT)
print(f"PDF: {OUT}\n(build: {BUILD})")
