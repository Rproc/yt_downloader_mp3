from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw


def generate_icon(out_path: Path) -> None:
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Fundo arredondado escuro no mesmo estilo do Audio Trimmer
    margin = 10
    draw.rounded_rectangle(
        [margin, margin, size - margin, size - margin],
        radius=48,
        fill=(11, 17, 32, 255),
        outline=(30, 41, 59, 255),
        width=6,
    )

    # Halo suave atrás do botão de play/download
    draw.ellipse([54, 46, 202, 194], fill=(2, 132, 199, 38))

    # Triângulo Play estilizado (vermelho/coral suave remetendo a vídeo)
    draw.rounded_rectangle(
        [62, 54, 194, 140],
        radius=24,
        fill=(225, 29, 72, 255),
    )
    draw.polygon(
        [(114, 74), (114, 120), (154, 97)],
        fill=(248, 250, 252, 255),
    )

    # Seta de extração/download para baixo (azul sky)
    draw.rounded_rectangle([118, 134, 138, 184], radius=6, fill=(56, 189, 248, 255))
    draw.polygon(
        [(98, 172), (158, 172), (128, 208)],
        fill=(56, 189, 248, 255),
    )

    # Barras de áudio / base verde (qualidade)
    draw.rounded_rectangle([68, 212, 188, 224], radius=6, fill=(34, 197, 94, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(
        out_path,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
    )


if __name__ == "__main__":
    generate_icon(Path(__file__).parent / "app_icon.ico")
    print("Icon generated.")
