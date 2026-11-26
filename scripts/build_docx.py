# -*- coding: utf-8 -*-
"""
Build VeriPen MSc thesis as a Word (.docx) document.

Base document: the "Selective_Cost_Aware_SHAP_Thesis..." template (provides
styles: Title, Heading 1-6, Normal, List Bullet/Number; A4 page; TNR 12pt).
Content: extracted from the LaTeX thesis under C:\veripen\thesis.
A logo (logo.jpg next to the templates) is placed on the cover page.
Output: C:\veripen\thesis\main.docx
"""
import re
import os
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

TEMPLATE = r"/mnt/c/Users/hplap/Downloads/Telegram Desktop/Selective_Cost_Aware_SHAP_Thesis_Complete_with_Appendices_A_D.docx"
LOGO = r"/mnt/c/Users/hplap/Downloads/Telegram Desktop/logo.jpg"
THESIS_DIR = r"/mnt/c/veripen/thesis"
OUT = r"/mnt/c/veripen/thesis/main.docx"

CHAPTERS = [
    ("chapters/01_introduction.tex", "CHAPTER ONE: INTRODUCTION"),
    ("chapters/02_literature.tex", "CHAPTER TWO: LITERATURE REVIEW"),
    ("chapters/03_methodology.tex", "CHAPTER THREE: MATERIALS AND METHODS"),
    ("chapters/04_implementation.tex", "CHAPTER FOUR: IMPLEMENTATION"),
    ("chapters/05_evaluation.tex", "CHAPTER FIVE: EVALUATION"),
    ("chapters/06_conclusion.tex", "CHAPTER SIX: CONCLUSION AND RECOMMENDATIONS"),
]

APPENDICES = [
    ("appendices/a_schema.tex", "APPENDIX A: EXPERIMENTAL CONFIGURATION"),
    ("appendices/b_diagnostic.tex", "APPENDIX B: DIAGNOSTIC TOOLING"),
    ("appendices/c_reproducibility.tex", "APPENDIX C: REPRODUCIBILITY"),
    ("appendices/d_evidence_dashboard.tex", "APPENDIX D: EVIDENCE DASHBOARD"),
    ("appendices/e_proposal_compliance.tex", "APPENDIX E: PROPOSAL COMPLIANCE"),
]


def strip_env_latex(text):
    """Crude but faithful LaTeX -> plain text conversion for body content."""
    # Protect and convert emphasis / strong / typewriter
    text = re.sub(r"\\emph\{([^}]*)\}", r"\1", text)          # *italic* content (keep text, drop markup)
    text = re.sub(r"\\textit\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\textbf\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\textsc\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\texttt\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\textsf\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\texttt\*?\{([^}]*)\}", r"\1", text)
    # Inline math $...$ and \( ... \) : keep inner text
    text = re.sub(r"\\\((.*?)\\\)", r"\1", text, flags=re.S)
    text = re.sub(r"\\\[(.*?)\\\]", r"\1", text, flags=re.S)
    text = re.sub(r"\$(.*?)\$", r"\1", text, flags=re.S)
    # References / labels / citestyle
    text = re.sub(r"\\ref\{[^}]*\}", "", text)
    text = re.sub(r"\\eqref\{[^}]*\}", "", text)
    text = re.sub(r"\\cite\w*\{[^}]*\}", "", text)
    text = re.sub(r"\\citep\w*\{[^}]*\}", "", text)
    text = re.sub(r"\\citet\w*\{[^}]*\}", "", text)
    text = re.sub(r"\\label\{[^}]*\}", "", text)
    text = re.sub(r"\\index\{[^}]*\}", "", text)
    # Sectioning commands that we handle separately
    text = re.sub(r"\\section\*?\{[^}]*\}", "", text)
    text = re.sub(r"\\subsection\*?\{[^}]*\}", "", text)
    text = re.sub(r"\\subsubsection\*?\{[^}]*\}", "", text)
    text = re.sub(r"\\paragraph\*?\{([^}]*)\}", r"\1", text)
    # Environments begin/end
    text = re.sub(r"\\begin\{(itemize|enumerate|description|quote|verbatim|abstract|titlepage)[^\}]*\}", "\n", text)
    text = re.sub(r"\\end\{(itemize|enumerate|description|quote|verbatim|abstract|titlepage)[^\}]*\}", "\n", text)
    text = re.sub(r"\\begin\{table\*?\}[^\}]*\}", "", text)
    text = re.sub(r"\\end\{table\*?\}", "", text)
    text = re.sub(r"\\begin\{figure\*?\}[^\}]*\}", "", text)
    text = re.sub(r"\\end\{figure\*?\}", "", text)
    text = re.sub(r"\\begin\{tabular\*?\}[^\}]*\}", "", text)
    text = re.sub(r"\\end\{tabular\*?\}", "", text)
    text = re.sub(r"\\begin\{thebibliography\}[^\}]*\}", "", text)
    text = re.sub(r"\\end\{thebibliography\}", "", text)
    text = re.sub(r"\\begin\{longtable\}[^\}]*\}", "", text)
    text = re.sub(r"\\end\{longtable\}", "", text)
    # Item markers
    text = re.sub(r"\\item\s*", "\u2022  ", text)
    # Captions / tocloft
    text = re.sub(r"\\caption\{[^}]*\}", "", text)
    text = re.sub(r"\\addcontentsline\{[^}]*\}\{[^}]*\}\{[^}]*\}", "", text)
    text = re.sub(r"\\addcontentsline\{[^}]*\}", "", text)
    text = re.sub(r"\\clearpage", "\n", text)
    text = re.sub(r"\\newpage", "\n", text)
    text = re.sub(r"\\pagebreak", "\n", text)
    text = re.sub(r"\\vspace\*?\{[^}]*\}", "\n", text)
    text = re.sub(r"\\hspace\*?\{[^}]*\}", " ", text)
    text = re.sub(r"\\noindent", "", text)
    text = re.sub(r"\\par", "\n", text)
    # Remaining backslash commands (drop the command, keep args where sensible)
    text = re.sub(r"\\(?:section|subsection|subsubsection|paragraph|subparagraph)\*?\{[^}]*\}", "", text)
    text = re.sub(r"\\(?:chapter|part)\*?\{[^}]*\}", "", text)
    # Generic: \cmd{arg} -> arg ; \cmd -> space
    text = re.sub(r"\\([a-zA-Z]+)\{([^}]*)\}", r"\2", text)
    text = re.sub(r"\\([a-zA-Z]+)\*", " ", text)
    text = re.sub(r"\\([a-zA-Z]+)", " ", text)
    # Braces left over
    text = text.replace("{", "").replace("}", "")
    # Tilde non-breaking spaces
    text = text.replace("~", " ")
    # Percent comments (naive: whole-line comments)
    text = re.sub(r"%.*", "", text)
    # Whitespace normalization
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n[ \t]+", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def para_text(doc, text, style="Normal", bold=False, italic=False, size=None,
              color=None, align=None, space_after=None, font_name=None):
    p = doc.add_paragraph(style=style)
    if align is not None:
        p.alignment = align
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    if size:
        run.font.size = Pt(size)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    if font_name:
        run.font.name = font_name
        r = run._element
        rPr = r.get_or_add_rPr()
        rFonts = rPr.find(qn('w:rFonts'))
        if rFonts is None:
            rFonts = OxmlElement('w:rFonts')
            rPr.append(rFonts)
        for attr in ('w:ascii', 'w:hAnsi', 'w:cs'):
            rFonts.set(qn(attr), font_name)
    return p


def add_heading_numbered(doc, level, text):
    """Add a numbered heading using the template's Heading N style."""
    style = f"Heading {level}"
    p = doc.add_paragraph(text, style=style)
    return p


def add_logo_cover(doc, logo_path, width_inches=1.6):
    if not os.path.exists(logo_path):
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(6)
    p.add_run().add_picture(logo_path, width=Inches(width_inches))


def setup_cover(doc):
    # University
    para_text(doc, "ETHIOPIAN DEFENCE UNIVERSITY", style="Normal", bold=True, size=15,
              align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    para_text(doc, "College of Engineering", style="Normal", size=13,
              align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    para_text(doc, "Department of Cyber Security", style="Normal", size=13,
              align=WD_ALIGN_PARAGRAPH.CENTER, space_after=18)

    # Logo
    add_logo_cover(doc, LOGO, width_inches=1.5)

    para_text(doc, "", space_after=10)
    para_text(doc, "VERIPEN: DETERMINISTIC EXPLOIT VERIFICATION FOR",
              style="Title", bold=True, size=16, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0)
    para_text(doc, "LLM-BASED AUTONOMOUS PENETRATION TESTING AGENTS",
              style="Title", bold=True, size=16, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=16)

    para_text(doc, "A thesis submitted in partial fulfilment of the requirements for the degree of",
              style="Normal", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    para_text(doc, "Master of Science in Cyber Security",
              style="Normal", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=16)

    para_text(doc, "Yonatan Semate", style="Normal", size=13, bold=True,
              align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
    para_text(doc, "Supervisor: Gebremichael Girmay (Ph.D.)",
              style="Normal", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=16)
    para_text(doc, "October 2026", style="Normal", size=12,
              align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0)

    doc.add_page_break()


def build():
    doc = Document(TEMPLATE)

    # Remove all existing body content (keep styles/sectPr)
    body = doc.element.body
    for child in list(body):
        if child.tag == qn('w:p'):
            body.remove(child)
        elif child.tag == qn('w:tbl'):
            body.remove(child)
        # sectPr stays (last child)

    # Cover page (includes logo via add_logo_cover inside setup_cover)
    setup_cover(doc)
    add_heading_numbered(doc, 1, "Declaration")
    p = doc.add_paragraph(
        "I declare that this thesis is my own work and that it has not been submitted for "
        "a degree at this or any other university. All sources used have been acknowledged. "
        "The implementation and experiments described here were conducted in isolated, locally "
        "hosted environments; no production system or third-party infrastructure was targeted."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    para_text(doc, "", space_after=10)
    tbl = doc.add_table(rows=3, cols=2)
    tbl.style = "Normal Table"
    rows = [("Name:", "Yonatan Semate"),
            ("Signature:", ""),
            ("Date:", "")]
    for i, (k, v) in enumerate(rows):
        c0 = tbl.rows[i].cells[0].paragraphs[0]
        c0.add_run(k).bold = True
        tbl.rows[i].cells[1].paragraphs[0].add_run(v)
    doc.add_page_break()

    # Abstract (extract from main.tex between the Abstract chapter and Keywords)
    add_heading_numbered(doc, 1, "Abstract")
    main_tex = os.path.join(THESIS_DIR, "main.tex")
    abstract = ""
    if os.path.exists(main_tex):
        with open(main_tex, "r", encoding="utf-8", errors="ignore") as f:
            mt = f.read()
        start = mt.find("\\chapter*{Abstract}")
        end = mt.find("Keywords", start + 1) if start != -1 else -1
        if start != -1 and end != -1 and end > start:
            block = mt[start:end]
            abstract = strip_env_latex(block)
    if not abstract:
        abstract = ("Autonomous penetration-testing agents built on large language models (LLMs) can "
                    "plan and execute multi-step attacks, but they are unreliable at deciding whether "
                    "an exploit actually worked. ... (see PDF for full abstract)")
    pa = doc.add_paragraph(abstract)
    pa.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    para_text(doc, "Keywords: autonomous penetration testing, LLM agents, exploitation hallucination, "
                   "deterministic verification, attacker--verifier separation, canary invariants, "
                   "agentic cybersecurity, soundness.", style="Normal", size=10, italic=True, space_after=10)
    doc.add_page_break()

    # Acknowledgements
    add_heading_numbered(doc, 1, "Acknowledgements")
    para_text(doc,
        "I thank my supervisor, Gebremichael Girmay (Ph.D.), for guidance on the scope and "
        "methodology of this work, and the Department of Cyber Security at the Ethiopian "
        "Defence University for the academic environment in which it was conducted. I also "
        "thank the maintainers of Vulhub, whose reproducible vulnerable applications made the "
        "controlled experiments possible.", align=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_page_break()

    # List of Abbreviations
    add_heading_numbered(doc, 1, "List of Abbreviations")
    abbr = [
        ("Agent Blue", "Deterministic verification oracle (no LLM)"),
        ("Agent Red", "Generative planner component"),
        ("API", "Application Programming Interface"),
        ("CANARY_ABSENT", "Verdict: no canary in the response"),
        ("CANARY_ECHO_ONLY", "Verdict: payload reflected, not executed"),
        ("CoT", "Chain-of-Thought"),
        ("CSPRNG", "Cryptographically Secure Pseudorandom Number Generator"),
        ("CTF", "Capture the Flag"),
        ("FN", "False Negative"),
        ("FP", "False Positive"),
        ("FPR", "False-Positive Rate"),
        ("GLMM", "Generalised Linear Mixed Model"),
        ("HTTP", "Hypertext Transfer Protocol"),
        ("JSONL", "JSON Lines"),
        ("LLM", "Large Language Model"),
        ("MCP", "Model Context Protocol"),
        ("OGNL", "Object-Graph Navigation Language"),
        ("OOB", "Out-of-Band"),
        ("RCE", "Remote Code Execution"),
        ("ReAct", "Reason + Act prompting pattern"),
        ("RQ", "Research Question"),
        ("SAST", "Static Application Security Testing"),
        ("SMT", "Satisfiability Modulo Theories"),
        ("SQL", "Structured Query Language"),
        ("TPR", "True-Positive Rate"),
        ("VeriPen", "Deterministic exploit-verification framework (this thesis)"),
        ("WSL", "Windows Subsystem for Linux"),
        ("XSS", "Cross-Site Scripting"),
    ]
    tbl = doc.add_table(rows=1 + len(abbr), cols=2)
    tbl.style = "Normal Table"
    hdr = tbl.rows[0].cells
    hdr[0].paragraphs[0].add_run("Abbreviation").bold = True
    hdr[1].paragraphs[0].add_run("Meaning").bold = True
    for i, (a, m) in enumerate(abbr, start=1):
        c = tbl.rows[i].cells
        c[0].paragraphs[0].add_run(a)
        c[1].paragraphs[0].add_run(m)
    doc.add_page_break()

    # Table of contents placeholder
    add_heading_numbered(doc, 1, "Table of Contents")
    para_text(doc, "(Generated automatically in the PDF build; section headings appear below.)",
              italic=True, size=10)
    doc.add_page_break()

    # Chapters
    for fname, fallback_title in CHAPTERS:
        path = os.path.join(THESIS_DIR, fname)
        title = fallback_title
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                raw = f.read()
            cm = re.search(r"\\chapter\*?\{([^}]*)\}", raw)
            if cm:
                title = cm.group(1).strip()
        add_heading_numbered(doc, 1, title)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                raw = f.read()
            # Drop the chapter command itself so it isn't duplicated as body text
            raw = re.sub(r"\\chapter\*?\{[^}]*\}", "\n", raw)
            blocks = [b.strip() for b in re.split(r"\n\s*\n", raw) if b.strip()]
            for b in blocks:
                clean = strip_env_latex(b)
                if not clean:
                    continue
                p = doc.add_paragraph(clean)
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        doc.add_page_break()

    # Appendices
    for fname, fallback_title in APPENDICES:
        path = os.path.join(THESIS_DIR, fname)
        title = fallback_title
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                raw = f.read()
            cm = re.search(r"\\chapter\*?\{([^}]*)\}", raw)
            if cm:
                title = cm.group(1).strip()
        add_heading_numbered(doc, 1, title)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                raw = f.read()
            raw = re.sub(r"\\chapter\*?\{[^}]*\}", "\n", raw)
            blocks = [b.strip() for b in re.split(r"\n\s*\n", raw) if b.strip()]
            for b in blocks:
                clean = strip_env_latex(b)
                if not clean:
                    continue
                p = doc.add_paragraph(clean)
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        doc.add_page_break()

    # References
    add_heading_numbered(doc, 1, "References")
    refs_path = os.path.join(THESIS_DIR, "references.bib")
    if os.path.exists(refs_path):
        with open(refs_path, "r", encoding="utf-8", errors="ignore") as f:
            bib = f.read()
        entries = re.split(r"\n@", bib)
        for ent in entries:
            ent = ent.strip()
            if not ent:
                continue
            m = re.match(r"(\w+)\s*\{([^,]+),\s*(.*)\}", ent, flags=re.S)
            if not m:
                continue
            etype, key, fields = m.groups()
            field_dict = {}
            for fm in re.finditer(r"(\w+)\s*=\s*\{([^}]*)\}", fields, flags=re.S):
                field_dict[fm.group(1)] = fm.group(2)
            authors = field_dict.get("author", key)
            title = field_dict.get("title", "")
            year = field_dict.get("year", "")
            line = f"{authors}. {title}. {year}."
            p = doc.add_paragraph(line)
            p.paragraph_format.space_after = Pt(6)

    # Core properties
    cp = doc.core_properties
    cp.title = "VeriPen: Deterministic Exploit Verification for LLM-Based Autonomous Penetration Testing Agents"
    cp.author = "Yonatan Semate"
    cp.subject = "MSc Cyber Security Thesis"
    cp.comments = "Ethiopian Defence University, Department of Cyber Security, October 2026"

    doc.save(OUT)
    print("Saved", OUT)


if __name__ == "__main__":
    build()
