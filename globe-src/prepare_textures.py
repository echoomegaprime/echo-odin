"""Rebuild the globe textures in public/globe/tex from the NASA imagery that
ships in the three-globe package (example/img). Requires Pillow."""
from pathlib import Path

from PIL import Image, ImageFilter

SRC = Path(__file__).resolve().parent / "node_modules" / "three-globe" / "example" / "img"
OUT = Path(__file__).resolve().parents[1] / "public" / "globe" / "tex"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    day = Image.open(SRC / "earth-blue-marble.jpg").convert("RGB")
    day.save(OUT / "earth-day-4k.jpg", quality=88, optimize=True, progressive=True)
    day.resize((2048, 1024), Image.LANCZOS).save(OUT / "earth-day-2k.jpg", quality=86, optimize=True, progressive=True)
    night = Image.open(SRC / "earth-night.jpg").convert("RGB")
    night.save(OUT / "earth-night-4k.jpg", quality=88, optimize=True, progressive=True)
    night.resize((2048, 1024), Image.LANCZOS).save(OUT / "earth-night-2k.jpg", quality=86, optimize=True, progressive=True)
    water = Image.open(SRC / "earth-water.png").convert("L").resize((2048, 1024), Image.LANCZOS)
    water.filter(ImageFilter.GaussianBlur(0.6)).save(OUT / "earth-water-2k.jpg", quality=82, optimize=True)
    Image.open(SRC / "earth-topology.png").convert("L").save(OUT / "earth-topo-2k.jpg", quality=84, optimize=True)


if __name__ == "__main__":
    main()
