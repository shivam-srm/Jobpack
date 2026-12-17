"""Restricted plain-text document markup, local pdfLaTeX and preview rendering."""

import base64
import io
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unicodedata
import zipfile
from pathlib import Path

import pypdfium2 as pdfium

TEX = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "#": r"\#",
    "$": r"\$",
    "%": r"\%",
    "&": r"\&",
    "_": r"\_",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    "<": r"\textless{}",
    ">": r"\textgreater{}",
    "|": r"\textbar{}",
    "•": r"\textbullet{}",
    "–": "--",
    "—": "---",
    "’": "'",
    "‘": "'",
    "“": "''",
    "”": "''",
    "−": "-",
    "→": r"$\rightarrow$",
    "\u200b": "",
    "\u00a0": " ",
    "…": r"\ldots{}",
    "≥": r"$\geq$",
    "≤": r"$\leq$",
}


def escape(text):
    return "".join(
        TEX.get(c, c)
        for c in unicodedata.normalize("NFC", text)
        if c.isprintable() or c in TEX
    )


def latex(content, kind, compact=False):
    is_cv = kind == "resume"
    margin = (
        ("15.8mm" if compact else "18mm") if is_cv else ("21mm" if compact else "24mm")
    )
    size = (
        ("10.5}{12.7" if compact else "11}{13.5")
        if is_cv
        else ("11}{15" if compact else "12}{17")
    )
    out = [
        r"""\documentclass[a4paper,11pt]{article}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\IfFileExists{xcolor.sty}{\usepackage{xcolor}\definecolor{ink}{HTML}{193656}\newcommand{\ink}{\color{ink}}}{\newcommand{\ink}{}}
\usepackage[margin="""
        + margin
        + r"""]{geometry}
\input{glyphtounicode}
\pdfgentounicode=1
\pagestyle{empty}
\setlength{\parindent}{0pt}
\setlength{\parskip}{1pt}
\renewcommand{\familydefault}{\sfdefault}
\begin{document}
\raggedright
\hyphenpenalty=10000
\fontsize{"""
        + size
        + r"}\selectfont"
    ]
    section = ""
    for index, raw in enumerate(content.strip().splitlines()):
        line = raw.strip()
        if not line:
            out.append(r"\vspace{9pt}" if not is_cv else r"\vspace{3pt}")
        elif index == 0:
            out.append(
                r"{\ink\fontsize{23}{26}\selectfont\bfseries "
                + escape(line)
                + r"\par}\vspace{3pt}"
            )
        elif line.startswith("Target role: ") or (
            not is_cv and line.startswith("Re: ")
        ):
            out.append(r"\vspace{3pt}{\ink\bfseries " + escape(line) + r"\par}")
        elif is_cv and line.startswith("## "):
            section = line[3:]
            out.append(
                r"\vspace{7pt}{\ink\large\bfseries "
                + escape(line[3:])
                + r"\par\vspace{1.5pt}\hrule height 0.45pt}\vspace{2pt}"
            )
        elif section == "Technical Skills" and ": " in line:
            label, values = line.split(": ", 1)
            out.append(r"\textbf{" + escape(label) + ":} " + escape(values) + r"\par")
        elif is_cv and line.startswith("** "):
            out.append(r"\vspace{4pt}\textbf{" + escape(line[3:]) + r"}\par")
        elif is_cv and line.startswith("- "):
            out.append(
                r"\hangindent=1.3em\hangafter=1\makebox[1.3em][l]{\textbullet}"
                + escape(line[2:])
                + r"\par"
            )
        else:
            out.append(escape(line) + r"\par")
    return "\n".join([*out, r"\end{document}", ""])


def stem(name, company, role):
    def slug(s):
        plain = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
        return (
            re.sub(
                "[^A-Za-z0-9]+",
                "_",
                plain.replace("++", " Plus Plus").replace("#", " Sharp"),
            )
            .strip("_")[:54]
            .rstrip("_")
            or "Job"
        )

    return "_".join(map(slug, (name, company, role)))


def b64(data):
    return base64.b64encode(data).decode("ascii")


compile_lock = threading.Lock()


def compile_pdf(tex):
    engine = shutil.which("pdflatex")
    if not engine:
        raise ValueError(
            "Install TeX Live with pdflatex, lmodern and geometry, then restart JobPack."
        )
    with tempfile.TemporaryDirectory(prefix="JobPack-") as folder:
        path = Path(folder)
        (path / "document.tex").write_text(tex, encoding="utf8")
        env = dict(os.environ, openin_any="p", openout_any="p", shell_escape="f")
        try:
            process = subprocess.run(
                [
                    engine,
                    "-no-shell-escape",
                    "-interaction=nonstopmode",
                    "-halt-on-error",
                    "-file-line-error",
                    "document.tex",
                ],
                check=False,
                cwd=folder,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=15,
            )
        except subprocess.TimeoutExpired:
            raise ValueError(
                "LaTeX exceeded the 15 second limit. Check the TeX installation and document length."
            ) from None
        log = process.stdout.decode("utf-8", "replace")
        if process.returncode or not (path / "document.pdf").exists():
            if "Unicode character" in log:
                raise ValueError(
                    "An unsupported character was found. Use English text and remove emoji or unusual symbols."
                )
            raise ValueError(
                "LaTeX could not compile. Check for unsupported symbols and install geometry and lmodern."
            )
        if re.search(r"Overfull \\hbox \((?:[1-9]\d+|[5-9])\.", log):
            raise ValueError(
                "A line extends past the margin. Add spaces to long links or words, then rebuild."
            )
        return (path / "document.pdf").read_bytes()


def render(content, kind):
    if not content.strip() or len(content) > 14000:
        raise ValueError("Enter document text up to 14,000 characters.")
    for compact in (False, True):
        tex = latex(content, kind, compact)
        data = compile_pdf(tex)
        doc = pdfium.PdfDocument(data)
        try:
            if len(doc) == 1 or compact:
                buffer = io.BytesIO()
                doc[0].render(scale=1.65).to_pil().save(buffer, format="PNG")
                text = "\n".join(
                    doc[n].get_textpage().get_text_bounded() for n in range(len(doc))
                )
                return {
                    "text": text,
                    "tex": tex,
                    "pdf": b64(data),
                    "pages": len(doc),
                    "preview": b64(buffer.getvalue()),
                }
        finally:
            doc.close()


def export(contents, name, company, role):
    base = stem(name, company, role)
    buf = io.BytesIO()
    result = {}
    with (
        compile_lock,
        zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as archive,
    ):
        for kind, label in [("resume", "Resume"), ("letter", "Cover_Letter")]:
            item = render(contents[kind], kind)
            item["filename"] = f"{base}_{label}"
            archive.writestr(item["filename"] + ".tex", item["tex"])
            archive.writestr(item["filename"] + ".pdf", base64.b64decode(item["pdf"]))
            result[kind] = item
    result["bundle"] = {"filename": base + "_JobPack.zip", "data": b64(buf.getvalue())}
    return result
