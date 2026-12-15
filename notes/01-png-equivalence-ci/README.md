# A white preview missed a broken PNG. A byte check rejected a good one.

Imagine handing off a transparent icon. The designer approves it on white, the build system rejects it because the file changed, and a dark theme reveals a faded edge. Which check should decide the release?

Two pixels are enough to reproduce all three signals. Start with opaque white beside fully transparent black. Change the white pixel's alpha from 255 to 128. White over white stays white. Over black, the same pixel drops from 255 to 128 in every color channel in this experiment.

Now leave the pixels alone and add the six-letter comment `review`. The file grows by 26 bytes. The keyword and its separator take eight bytes, the comment takes six, and the PNG chunk framing takes twelve. A file comparison flags the change even though all eight decoded channel values survive intact.

## Run the experiment

Use Python 3.12 with Pillow pinned in a disposable environment. Run these commands beside [experiment.py](experiment.py).

```sh
python -m pip install Pillow==13.0.0
python experiment.py
```

Python's standard library builds the PNGs in memory. Pillow decodes each one. The script checks dimensions, mode and every sample against the intended input before testing equality. A failed expectation stops the run. No source images or output files are required.

Here is the run with Python 3.12.10, Pillow 13.0.0 and zlib 1.3.1. Each Y means an exact match against the control in that column. Size is in bytes and may vary with the compressor. The last column shows the first composited pixel as hexadecimal RGBA.

```text
case         size  file  RGBA  white  black  pixel 0 over black
control        71  Y     Y     Y      Y      ffffffff
comment        97  N     Y     Y      Y      ffffffff
level 0        77  N     Y     Y      Y      ffffffff
alpha          73  N     N     Y      N      808080ff
hidden red     71  N     N     Y      Y      ffffffff
```

The level 0 row changes only the compression setting, from 6 to 0. Even a file stripped of comments can have multiple encodings of the same samples.

The last row is the trap for a team that responds to the alpha bug by adding a dark preview. The second pixel changes from transparent black to transparent red. At zero alpha its color contributes nothing on either background. Both previews pass. A downstream tool that sets alpha to 255 would expose the red. Even the file size matches the control.

## Choose the acceptance rule before export

- **Archive copy.** Compare complete files byte for byte. A new comment alone fails the requirement.
- **Editable RGBA8 asset.** Compare dimensions and every decoded channel, including RGB at zero alpha. For a useful failure report, give the coordinate, channel and values, such as `(0, 0) A 255 → 128`.
- **Rendered preview.** Compare composites in the target application at the intended scale on each supported background. Record the renderer and the allowed error. The two previews here use exact equality at native size in Pillow.

These fixtures contain no color profile or orientation tag. A managed renderer can interpret the same RGB numbers differently under different ICC profiles. A viewer that applies Exif orientation can also rearrange the pixels. Define how the target handles both before treating a sample match as evidence of appearance. The [PNG specification](https://www.w3.org/TR/png-3/) describes the iCCP and eXIf chunks. This experiment covers single-frame, 8-bit RGBA only.

For an icon that ships on light and dark themes and goes back to an editor, keep the sample comparison and both previews. If a compressor changes the file, the report can then say exactly which requirement failed.
