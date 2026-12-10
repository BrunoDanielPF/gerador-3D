"""Download/cache the default model and execute a real local GPU refinement."""
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PIL import Image, ImageDraw
from app import gpu

folder = Path(__file__).resolve().parent.parent / "data" / "gpu-verification"
folder.mkdir(parents=True, exist_ok=True)
image = Image.new("RGBA", (64,64))
draw = ImageDraw.Draw(image)
draw.rectangle((20,12,43,30), fill="#aa88ee")
draw.rectangle((24,20,39,27), fill="#edc9a0")
draw.rectangle((34,20,36,22), fill="#292539")
draw.rectangle((20,31,43,46), fill="#665588")
draw.rectangle((20,47,27,54), fill="#292539")
draw.rectangle((36,47,43,54), fill="#292539")
image.save(folder/"reference.png")
print(gpu.hardware(), flush=True)
start = time.monotonic()
result = gpu.refine(image, "a purple armored knight, game character", 42, .25, 20, 32)
result.save(folder/"gpu-result.png")
assert result.size == image.size
assert result.getchannel("A").tobytes() == image.getchannel("A").tobytes()
print(f"GPU refinement completed in {time.monotonic()-start:.1f}s: {folder/'gpu-result.png'}", flush=True)
