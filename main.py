import os
import shutil

# Entry for "Astral Age Sprint: One Minute of Star Magic".
# The graded artefact is keyframes.jpg: the 8-still sheet of video.mp4,
# made with the kit's exact ffmpeg commands. This program only hands it in:
# it verifies the sheet fits the gate, then copies it to /output/entry.png
# byte for byte, so what is judged is exactly the sheet shipped here.
GATE_BYTES = 1_048_576  # the kit's 1 MiB cap for the keyframe sheet
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
os.makedirs(OUT, exist_ok=True)
out = os.path.join(OUT, "entry.png")
src = os.path.join(HERE, "keyframes.jpg")
assert os.path.getsize(src) <= GATE_BYTES, "keyframes.jpg over the 1 MiB gate"
shutil.copyfile(src, out)
print(out)
