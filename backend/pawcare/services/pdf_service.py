"""
PDF report generation with PyLaTeX + pdflatex (TeX Live).

PyLaTeX writes a `.tex` file and calls `pdflatex` to compile it.
If `pdflatex` is not installed, PdfToolMissingError explains how to install it.
"""

import shutil
from pathlib import Path

from pylatex import Document, Figure, LongTable, NoEscape, Section, Tabular
from pylatex.utils import bold

from .dataset_info import MEDICAL_DISCLAIMER


class PdfToolMissingError(Exception):
    """Raised when pdflatex is not available on this computer."""


PDFLATEX_HELP = (
    "pdflatex (TeX Live) is not installed. Install it and restart the app: "
    "Ubuntu/Debian: sudo apt install texlive-latex-base texlive-latex-recommended texlive-latex-extra; "
    "Windows: install MiKTeX or TeX Live; macOS: install MacTeX."
)


def pdflatex_available():
    return shutil.which("pdflatex") is not None


def latex_safe(text):
    """Keep only characters pdflatex can print (e.g. Hindi is removed)."""
    text = str(text or "-").replace("°", " deg ").replace("–", "-").replace("—", "-")
    return text.encode("latin-1", "ignore").decode("latin-1")


def add_details_table(document, rows):
    """Two-column key/value table."""
    with document.create(Tabular("p{4.5cm} p{11cm}")) as table:
        for label, value in rows:
            table.add_row([bold(label), latex_safe(value)])


def build_report(prediction, user, output_dir, image_path=None):
    """
    Create the PDF for one Prediction row and return the PDF file path.
    """
    if not pdflatex_available():
        raise PdfToolMissingError(PDFLATEX_HELP)

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    file_stem = output_dir / f"pawcare_report_{prediction.id}"

    document = Document(geometry_options={"margin": "2cm"}, fontenc="T1", inputenc="utf8", lmodern=True)
    document.preamble.append(NoEscape(r"\usepackage{xcolor}\usepackage{graphicx}"))
    document.append(NoEscape(r"{\color[HTML]{1E5F52}\huge\bfseries PawCare AI}\\[2pt]"))
    document.append(NoEscape(r"{\large Animal Disease Prediction Report}\\[6pt]\hrule\vspace{10pt}"))

    with document.create(Section("Report details", numbering=False)):
        rows = [
            ("User", user.full_name),
            ("Prediction type", "Symptom form (ML model)" if prediction.prediction_type == "form" else "Image diagnosis (CNN)"),
            ("Date and time (UTC)", prediction.created_at.strftime("%d %b %Y, %H:%M")),
            ("Animal species", prediction.species or "Not provided"),
            ("Breed", prediction.breed or "Not provided"),
        ]
        if prediction.pet:
            rows.append(("Animal name", prediction.pet.name))
        add_details_table(document, rows)

    with document.create(Section("Input", numbering=False)):
        details = prediction.input_details or {}
        if prediction.prediction_type == "form":
            add_details_table(document, [
                ("Symptoms", ", ".join(details.get("symptoms", []))),
                ("Age / gender / weight", f"{details.get('age')} years / {details.get('gender')} / {details.get('weight')} kg"),
                ("Duration", f"{details.get('duration_days')} days"),
                ("Body temperature", f"{details.get('body_temperature')} C"),
                ("Heart rate", f"{details.get('heart_rate')} beats/min"),
            ])
        else:
            add_details_table(document, [("Uploaded image", details.get("original_filename", "image"))])
            if image_path and Path(image_path).exists():
                with document.create(Figure(position="h!")) as figure:
                    figure.add_image(str(image_path), width=NoEscape(r"0.35\textwidth"))

    with document.create(Section("Prediction result", numbering=False)):
        add_details_table(document, [
            ("Predicted disease", prediction.predicted_disease),
            ("Confidence", f"{prediction.confidence:.2f}%" if prediction.confidence is not None else "Not available"),
        ])
        document.append(NoEscape(r"\vspace{8pt}"))
        with document.create(LongTable("p{11cm} r")) as table:
            table.add_hline()
            table.add_row([bold("Possible disease"), bold("Probability")])
            table.add_hline()
            for item in prediction.top_predictions or []:
                table.add_row([latex_safe(item["disease"]), f"{item['probability']:.2f}%"])
            table.add_hline()

    with document.create(Section("Medicine guide (from dataset)", numbering=False)):
        document.append(latex_safe(prediction.medicine_suggestion or "No medicine suggestion is available in the dataset for this disease."))

    with document.create(Section("Veterinary disclaimer", numbering=False)):
        document.append(NoEscape(r"{\color[HTML]{D9383A}"))
        document.append(latex_safe(MEDICAL_DISCLAIMER))
        document.append(NoEscape("}"))

    document.generate_pdf(str(file_stem), clean_tex=True, compiler="pdflatex", silent=True)
    return Path(f"{file_stem}.pdf")
