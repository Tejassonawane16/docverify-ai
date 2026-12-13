"""Creates synthetic sample documents for tests and demos (no real personal data).

Run:  python samples/generate.py   (needs reportlab and pypdfium2: pip install reportlab pypdfium2)
"""

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = Path(__file__).parent

SAMPLES = {
    "degree_valid.pdf": (
        "SAVITRIBAI PHULE PUNE UNIVERSITY",
        "Degree Certificate",
        [
            "This is to certify that the degree of Bachelor of Engineering",
            "has been conferred on the candidate named below.",
            "",
            "Name: Arjun Sanjay Mehta",
            "Institution: Savitribai Phule Pune University",
            "Degree: Bachelor of Engineering",
            "Field of study: Computer Engineering",
            "Final grade: CGPA 8.1",
            "Country: India",
            "Date of award: 15 June 2023",
            "Certificate number: SPPU-BE-2023-048213",
            "",
            "Registrar                                   Seal of the University",
        ],
    ),
    "transcript_valid.pdf": (
        "SAVITRIBAI PHULE PUNE UNIVERSITY",
        "Transcript of Records",
        [
            "Name: Arjun Sanjay Mehta",
            "Date of birth: 14 February 2001",
            "Institution: Savitribai Phule Pune University",
            "Programme: Bachelor of Engineering (Computer Engineering)",
            "Enrolment date: 01 August 2019",
            "Completion date: 15 June 2023",
            "Country: India",
            "",
            "Semester 1  Engineering Mathematics I      5 credits   Grade A",
            "Semester 4  Data Structures                 4 credits   Grade O",
            "Semester 6  Database Management Systems     4 credits   Grade A+",
            "Semester 8  Machine Learning                4 credits   Grade A",
            "",
            "Total credits: 180",
            "Final grade: CGPA 8.1",
            "Grade scale maximum: 10",
            "Minimum passing grade: 5",
        ],
    ),
    "transcript_low_grade.pdf": (
        "UNIVERSITY OF MUMBAI",
        "Transcript of Records",
        [
            "Name: Priya Nair",
            "Date of birth: 03 March 2000",
            "Institution: University of Mumbai",
            "Programme: Bachelor of Science (Information Technology)",
            "Enrolment date: 01 July 2018",
            "Completion date: 30 May 2021",
            "Country: India",
            "Total credits: 180",
            "Final grade: CGPA 6.2",
            "Grade scale maximum: 10",
            "Minimum passing grade: 5",
        ],
    ),
    "transcript_name_mismatch.pdf": (
        "SAVITRIBAI PHULE PUNE UNIVERSITY",
        "Transcript of Records",
        [
            "Name: Mehta Arjun S.",
            "Institution: Savitribai Phule Pune University",
            "Programme: Bachelor of Engineering (Computer Engineering)",
            "Enrolment date: 01 August 2019",
            "Completion date: 15 June 2023",
            "Country: India",
            "Total credits: 180",
            "Final grade: CGPA 8.1",
            "Grade scale maximum: 10",
            "Minimum passing grade: 5",
        ],
    ),
    "degree_diploma_mill.pdf": (
        "GLOBAL ONLINE EXCELLENCE UNIVERSITY",
        "Diploma",
        [
            "The Board of Trustees confers the degree of Bachelor of Science",
            "Name: Daniel Brooks",
            "Institution: Global Online Excellence University",
            "Degree: Bachelor of Science",
            "Field of study: Computer Science",
            "Date of award: 02 January 2024",
            "Certificate number: GOEU-778812",
        ],
    ),
    "ielts_valid.pdf": (
        "IELTS",
        "Test Report Form - Academic",
        [
            "Candidate name: Arjun Sanjay Mehta",
            "Date of birth: 14/02/2001",
            "Test: IELTS Academic",
            "Test date: 20 September 2025",
            "Listening 7.5   Reading 7.0   Writing 6.5   Speaking 7.0",
            "Overall band score: 7.0",
            "Lowest band: 6.5",
            "CEFR level: C1",
            "TRF number: 25IN004512MEHA001A",
        ],
    ),
    "ielts_expired.pdf": (
        "IELTS",
        "Test Report Form - Academic",
        [
            "Candidate name: Arjun Sanjay Mehta",
            "Date of birth: 14/02/2001",
            "Test: IELTS Academic",
            "Test date: 10 May 2023",
            "Listening 7.0   Reading 6.5   Writing 6.0   Speaking 6.5",
            "Overall band score: 6.5",
            "Lowest band: 6.0",
            "CEFR level: B2",
            "TRF number: 23IN001877MEHA001A",
        ],
    ),
    "passport_valid.pdf": (
        "REPUBLIC OF INDIA",
        "Passport - data page",
        [
            "Name: Arjun Sanjay Mehta",
            "Nationality: Indian",
            "Date of birth: 14/02/2001",
            "Passport number: Z1234567",
            "Date of issue: 10/01/2022",
            "Date of expiry: 09/01/2032",
        ],
    ),
}


def make_pdf(path: Path, heading: str, subtitle: str, lines: list[str]) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setTitle(f"{heading} - {subtitle} (synthetic sample)")
    w, h = A4
    c.setFont("Helvetica-Bold", 18)
    c.drawCentredString(w / 2, h - 80, heading)
    c.setFont("Helvetica", 13)
    c.drawCentredString(w / 2, h - 102, subtitle)
    c.setFont("Helvetica", 11)
    y = h - 150
    for line in lines:
        c.drawString(70, y, line)
        y -= 20
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(70, 40, "SYNTHETIC SAMPLE FOR TESTING - NOT A REAL DOCUMENT")
    c.save()


def make_scan(pdf: Path, png: Path) -> None:
    """Renders a PDF to an image: a 'scan' without a text layer, which needs OCR."""
    import pypdfium2 as pdfium

    page = pdfium.PdfDocument(str(pdf))[0]
    page.render(scale=200 / 72).to_pil().convert("L").save(png)


if __name__ == "__main__":
    for name, (heading, subtitle, lines) in SAMPLES.items():
        make_pdf(OUT / name, heading, subtitle, lines)
    make_scan(OUT / "passport_valid.pdf", OUT / "passport_scan.png")
    print(f"Created {len(SAMPLES) + 1} samples in {OUT}")
