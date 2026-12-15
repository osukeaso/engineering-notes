"""In-memory navigation regression test. Python 3.12, pypdf==7.3.1."""
from io import BytesIO
import sys

import pypdf


def fixture(front, target):
    """Write only the PDF objects needed for this controlled experiment."""
    titles = ["Contents", "Preface"][:front] + ["Methods", "Results"]
    footers = ["i", "ii"][:front] + ["1", "1"]  # Deliberately stale Results footer.
    kids = " ".join(f"{5 + i * 2} 0 R" for i in range(len(titles)))
    objects = [
        f"<< /Type /Catalog /Pages 2 0 R /PageLabels << /Nums [0 << /S /r >> {front} << /S /D /St 1 >>] >> >>",
        f"<< /Type /Pages /Count {len(titles)} /Kids [{kids}] >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Type /Annot /Subtype /Link /Rect [27 101 178 128] /Border [0 0 0] /Dest [{5 + target * 2} 0 R /Fit] >>",
    ]
    for i, (title, footer) in enumerate(zip(titles, footers, strict=True)):
        annots = "/Annots [4 0 R]" if i == 0 else ""
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 240] "
            "/Resources << /Font << /F 3 0 R >> >> "
            f"/Contents {6 + 2 * i} 0 R {annots} >>"
        )
        stream = (
            "0.05 0.14 0.24 rg 30 202 28 4 re f\n"
            f"BT /F 24 Tf 30 162 Td ({title}) Tj ET\n"
        )
        if i == 0:
            stream += "0 0.35 0.65 rg BT /F 14 Tf 30 110 Td (Methods  /  page 1) Tj ET\n"
        stream += f"0.3 g BT /F 12 Tf 30 23 Td ({footer}) Tj ET\n"
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}endstream")

    out = BytesIO(b"")
    out.write(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for n, obj in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(f"{n} 0 obj\n{obj}\nendobj\n".encode("ascii"))
    start = out.tell()
    size = len(objects) + 1
    out.write(f"xref\n0 {size}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        out.write(f"{offset:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode())
    out.seek(0)
    return out


def inspect(front, target):
    doc = pypdf.PdfReader(fixture(front, target), strict=True)
    labels = doc.page_labels
    rows = [page.extract_text().strip().splitlines() for page in doc.pages]
    link = doc.pages[0]["/Annots"][0].get_object()
    ref, view = link["/Dest"]
    if (link["/Subtype"], view, rows[0][1]) != ("/Link", "/Fit", "Methods  /  page 1"):
        raise AssertionError("Unexpected link or caption")
    [index] = [i for i, page in enumerate(doc.pages) if page.indirect_reference == ref]
    return tuple(labels), index, rows[index][0], labels[index], rows[index][-1]


def main():
    if sys.version_info[:2] != (3, 12) or pypdf.__version__ != "7.3.1":
        raise SystemExit("Use Python 3.12 and pypdf==7.3.1")
    for case, front, target, expected in [
        ("baseline", 1, 1, (("i", "1", "2"), 1, "Methods", "1", "1")),
        ("expanded", 2, 2, (("i", "ii", "1", "2"), 2, "Methods", "1", "1")),
        ("miswired", 2, 3, (("i", "ii", "1", "2"), 3, "Results", "2", "1")),
    ]:
        result = inspect(front, target)
        if result != expected:
            raise AssertionError((case, expected, result))
        labels, index, heading, label, footer = result
        print(f"{case} | {','.join(labels)} | index {index} | {heading} | label {label} | footer {footer}")


if __name__ == "__main__":
    main()
