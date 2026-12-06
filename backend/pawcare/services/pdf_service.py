"""
PDF report generation with PyLaTeX + TeX Live.

English reports: PyLaTeX writes a `.tex` file and calls `pdflatex`.
Hindi reports:   same PyLaTeX code, compiled with `xelatex` (TeX Live) and the
                 Noto Sans Devanagari font, because pdflatex cannot render Hindi.
If a compiler is missing, PdfToolMissingError explains how to install it.
"""

import shutil
from pathlib import Path

from pylatex import Document, Figure, LongTable, NoEscape, Section, Tabular
from pylatex.utils import bold

from .report_labels import REPORT_LABELS


class PdfToolMissingError(Exception):
    """Raised when pdflatex / xelatex is not available on this computer."""


PDFLATEX_HELP = (
    "pdflatex (TeX Live) is not installed. Install it and restart the app: "
    "Ubuntu/Debian: sudo apt install texlive-latex-base texlive-latex-recommended texlive-latex-extra; "
    "Windows: install MiKTeX or TeX Live; macOS: install MacTeX."
)
XELATEX_HELP = (
    "Hindi PDF reports need xelatex and a Devanagari font. Ubuntu/Debian: "
    "sudo apt install texlive-xetex fonts-noto-core; Windows/macOS: TeX Live/MacTeX already include xelatex - "
    "also install the free 'Noto Sans Devanagari' font from Google Fonts."
)


def pdflatex_available():
    return shutil.which("pdflatex") is not None


def xelatex_available():
    return shutil.which("xelatex") is not None


def latex_safe(text, keep_unicode=False):
    """Clean text for LaTeX. For pdflatex, non-Latin characters are removed."""
    text = str(text or "-").replace("°", " deg ").replace("–", "-").replace("—", "-")
    if keep_unicode:
        return text
    return text.encode("latin-1", "ignore").decode("latin-1")


def build_report(prediction, user, output_dir, image_path=None, language="en", translations=None):
    """
    Create the PDF for one Prediction row and return the PDF file path.

    language="en" -> compiled with pdflatex.
    language="hi" -> Hindi labels + translated text, compiled with xelatex (also part of TeX Live)
                     because pdflatex cannot draw Devanagari letters.
    translations: {english_text: hindi_text} for disease names, symptoms and medicine text.
    """
    hindi = language == "hi"
    if hindi and not xelatex_available():
        raise PdfToolMissingError(XELATEX_HELP)
    if not hindi and not pdflatex_available():
        raise PdfToolMissingError(PDFLATEX_HELP)

    label = REPORT_LABELS[language]
    translations = translations or {}

    def tr(text):
        """Hindi text followed by the original English, e.g. 'रेबीज़ (Rabies)'."""
        if not hindi or not text or text not in translations:
            return text
        return f"{translations[text]} ({text})"

    def safe(text):
        return latex_safe(text, keep_unicode=hindi)

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    file_stem = output_dir / f"pawcare_report_{prediction.id}_{language}"

    if hindi:
        document = Document(geometry_options={"margin": "2cm"}, fontenc=None, inputenc=None, lmodern=False, textcomp=False)
        # FreeSans contains both Latin and Devanagari letters; XeTeX shapes Hindi with HarfBuzz
        document.preamble.append(NoEscape(r"\usepackage{fontspec}\setmainfont{FreeSans}[Script=Devanagari]"))
    else:
        document = Document(geometry_options={"margin": "2cm"}, fontenc="T1", inputenc="utf8", lmodern=True)
    document.preamble.append(NoEscape(r"\usepackage{xcolor}\usepackage{graphicx}\usepackage{longtable}"))

    def add_table(rows):
        with document.create(Tabular("p{4.5cm} p{11cm}")) as table:
            for row_label, value in rows:
                table.add_row([bold(row_label), safe(value)])

    document.append(NoEscape(r"\noindent{\color[HTML]{1E5F52}\huge\bfseries PawCare AI}\\[2pt]"))
    document.append(NoEscape(r"{\large "))
    document.append(label["title"])
    document.append(NoEscape(r"}\\[6pt]\hrule\vspace{10pt}"))

    with document.create(Section(label["details"], numbering=False)):
        rows = [
            (label["user"], user.full_name),
            (label["type"], label["type_form"] if prediction.prediction_type == "form" else label["type_image"]),
            (label["date"], prediction.created_at.strftime("%d-%m-%Y, %H:%M")),
            (label["species"], tr(prediction.species) or label["not_provided"]),
            (label["breed"], prediction.breed or label["not_provided"]),
        ]
        if prediction.pet:
            rows.append((label["pet_name"], prediction.pet.name))
        add_table(rows)

    with document.create(Section(label["input"], numbering=False)):
        details = prediction.input_details or {}
        if prediction.prediction_type == "form":
            add_table([
                (label["symptoms"], ", ".join(tr(s) for s in details.get("symptoms", []))),
                (label["age_gender_weight"], f"{details.get('age')} {label['years']} / {tr(details.get('gender'))} / {details.get('weight')} kg"),
                (label["duration"], f"{details.get('duration_days')} {label['days']}"),
                (label["temperature"], f"{details.get('body_temperature')} C"),
                (label["heart_rate"], f"{details.get('heart_rate')} {label['bpm']}"),
            ])
        else:
            add_table([(label["uploaded_image"], details.get("original_filename", "image"))])
            if image_path and Path(image_path).exists():
                with document.create(Figure(position="h!")) as figure:
                    figure.add_image(str(image_path), width=NoEscape(r"0.35\textwidth"))

    with document.create(Section(label["result"], numbering=False)):
        add_table([
            (label["predicted"], tr(prediction.predicted_disease)),
            (label["confidence"], f"{prediction.confidence:.2f}%" if prediction.confidence is not None else label["not_available"]),
        ])
        document.append(NoEscape(r"\vspace{8pt}"))
        with document.create(LongTable("p{12.5cm} r")) as table:
            table.add_hline()
            table.add_row([bold(label["possible"]), bold(label["probability"])])
            table.add_hline()
            for item in prediction.top_predictions or []:
                table.add_row([safe(tr(item["disease"])), f"{item['probability']:.2f}%"])
            table.add_hline()

    with document.create(Section(label["medicine"], numbering=False)):
        medicine = prediction.medicine_suggestion
        if not medicine:
            document.append(label["no_medicine"])
        elif hindi and medicine in translations:
            document.append(safe(translations[medicine]))
            document.append(NoEscape(r"\par\vspace{4pt}{\small "))
            document.append(safe(f"{label['original_english']}: {medicine}"))
            document.append(NoEscape("}"))
        else:
            document.append(safe(medicine))
        if hindi and translations:
            document.append(NoEscape(r"\par\vspace{4pt}{\footnotesize "))
            document.append(label["ai_translation_note"])
            document.append(NoEscape("}"))

    with document.create(Section(label["disclaimer_title"], numbering=False)):
        document.append(NoEscape(r"{\color[HTML]{D9383A}"))
        document.append(safe(label["disclaimer"]))
        document.append(NoEscape("}"))

    document.generate_pdf(str(file_stem), clean_tex=True, compiler="xelatex" if hindi else "pdflatex", silent=True)
    return Path(f"{file_stem}.pdf")
