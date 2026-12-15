# Catch misdirected PDF links in CI after adding a cover sheet

Your build adds one page to the front of a report. The table of contents still says **Methods / page 1**. The link points to a real page, and the number printed at the bottom of that page is **1**. Would you ship it?

In the example below, that page is **Results**.

A useful regression test starts with a promise you can state before the PDF exists. The Methods entry should take the reader to the start of Methods, where decimal numbering begins at 1. Once the build finishes, read the exported bytes and check that promise. You can do this in Python without opening a desktop viewer.

## Reproduce the failure

Download [experiment.py](./experiment.py) into an empty directory and open a terminal there. The script builds three small PDFs in memory. It uses a preface inserted after the contents page as the extra sheet. That keeps the link on the first page while moving its target, so we can isolate one variable.

On macOS or Linux, run

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install pypdf==7.3.1
.venv/bin/python experiment.py
```

On Windows, use PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install pypdf==7.3.1
.\.venv\Scripts\python.exe experiment.py
```

The script checks both versions at startup. With Python 3.12 and pypdf 7.3.1, expect these lines.

```text
baseline | i,1,2 | index 1 | Methods | label 1 | footer 1
expanded | i,ii,1,2 | index 2 | Methods | label 1 | footer 1
miswired | i,ii,1,2 | index 3 | Results | label 2 | footer 1
```

The last row is a deliberate failure case. The script exits successfully when it observes all three expected outcomes, including the bad link. A CI job that runs only this command tests the experiment. We'll add a separate check for the file you ship.

## Read the destination the way the test does

The fixture writes a link annotation on the contents page. In the expanded document, the interesting part looks like this.

```text
/Subtype /Link
/Dest [9 0 R /Fit]
```

Here, `9 0 R` refers to object 9, generation 0, in this PDF. That object is the Methods page. The second element, `/Fit`, specifies how to display the destination. The miswired document substitutes `11 0 R`, the Results page. All the page text stays the same.

Four values are worth keeping separate.

| Value | Where to look | What happens when the preface is added |
| --- | --- | --- |
| Page reference | First element of the link's `/Dest` array | The fixture gives Methods a new reference, from `7 0 R` to `9 0 R`. |
| Physical index | Position in `doc.pages`, counting from zero | Methods moves from index 1 to 2. |
| Logical page label | `doc.page_labels[index]` | Methods keeps label `1`. The catalog's `/PageLabels` rules restart decimal numbering after the Roman numerals. |
| Printed footer | Text drawn on the page | Both body pages say `1`. The fixture deliberately gives Results a stale footer. |

The generator assigns object numbers in page order. Other exporters can assign them differently. Resolve each reference inside its own document before comparing builds. Using yesterday's physical index is risky too. Try `inspect(2, 1)` from the experiment module and you'll get Preface, with label `ii`. That's a different bug from the Results example, where the wrong destination happens to have a convincing footer.

## Make the release job fail

Save this as `check_methods.py` beside the experiment. It accepts two files in the fixture's layout. The first is a known good navigation baseline and the second is the candidate. The function also accepts the in-memory streams returned by `fixture()`, which lets us test the check itself.

```python
import sys

from pypdf import PdfReader


def landing(source):
    doc = PdfReader(source, strict=True)
    link = doc.pages[0]["/Annots"][0].get_object()
    ref, view = link["/Dest"]
    caption = doc.pages[0].extract_text().strip().splitlines()[1]
    if (link["/Subtype"], view, caption) != (
        "/Link", "/Fit", "Methods  /  page 1"
    ):
        raise ValueError("Unexpected contents entry")

    [index] = [
        i for i, page in enumerate(doc.pages)
        if page.indirect_reference == ref
    ]
    lines = doc.pages[index].extract_text().strip().splitlines()
    return index, lines[0], doc.page_labels[index], lines[-1]


def check(before, after):
    old = landing(before)
    new = landing(after)
    print(f"before={old} after={new}")
    for name, record in (("baseline", old), ("candidate", new)):
        if record[1:] != ("Methods", "1", "1"):
            raise SystemExit(f"{name} has the wrong landing: {record}")
    if new[0] != old[0] + 1:
        raise SystemExit("Expected one extra page before Methods")


if __name__ == "__main__":
    check(sys.argv[1], sys.argv[2])
```

The single-element unpacking requires exactly one matching page. A missing match stops the job. Checking both files against the promised heading and numbers also catches two builds that agree on the same wrong destination.

With the virtual environment's Python executable substituted for `python`, run these commands individually in either shell.

```sh
python -c "from experiment import fixture as f; from check_methods import check; check(f(1,1), f(2,2))"
python -c "from experiment import fixture as f; from check_methods import check; check(f(1,1), f(2,3))"
```

The first should exit zero. The second should exit nonzero and identify the candidate tuple `(3, 'Results', '2', '1')`. Keep that intentional failure out of the release step. After your exporter writes the candidate, run the following command in CI with the pinned environment active.

```sh
python check_methods.py baseline.pdf candidate.pdf
```

Supply both files from your build or test assets. The experiment leaves no PDFs on disk.

## Adapt the check to your report

If the cover goes **before** the contents page, the source moves too. Locate the contents page by a unique heading in each build, then identify the intended annotation by its rectangle relative to the entry. The example assumes the first annotation on page zero and checks the caption separately. It never verifies that the clickable area covers the text.

Keep the one-page shift check only when the build guarantees exactly one insertion before Methods. For variable front matter, derive the expected shift from the build inputs or check section identity and numbering alone.

Finally, the fixture writes the heading first and the footer last. Real PDFs can store text in a different order. Use layout-aware extraction or rendered-page checks for those documents. Named destinations, action dictionaries and viewer interaction need separate tests.

Even the passing example leaves a typesetting error on Results. Point the link at Methods, correct the Results footer to 2, and check every body page if footer accuracy is a release requirement.
