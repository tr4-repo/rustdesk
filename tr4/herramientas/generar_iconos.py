"""Genera los iconos y el logo del cliente a partir de tr4/marca/TR4Logo.svg.

  tr4/res/          icono de todas las variantes (hexágono azul + insignia verde con auriculares) y logo.png
  tr4/res/android/  los mismos iconos en el formato de Android (mipmap-*)

Requiere:  pip install resvg-py pillow
Uso:       python tr4/herramientas/generar_iconos.py
"""
import io
import pathlib
import re

import resvg_py
from PIL import Image

tr4 = pathlib.Path(__file__).resolve().parent.parent   # carpeta tr4/ del fork
svg = (tr4 / "marca" / "TR4Logo.svg").read_text(encoding="utf-8")

VERDE, AZUL, BLANCO = "#16945F", "#1F6FD1", "#FFFFFF"

vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
vw, vh = vb[2], vb[3]


def render(svg_text, w, h):
    png = bytes(resvg_py.svg_to_bytes(svg_string=svg_text, width=w, height=h))
    return Image.open(io.BytesIO(png)).convert("RGBA")


# 1. Localizar el emblema (hexágono): primer bloque de columnas con contenido
Z = 8
full = render(svg, int(vw * Z), int(vh * Z))
alpha = full.split()[3]
cols = [x for x in range(full.width) if alpha.crop((x, 0, x + 1, full.height)).getbbox()]
fin = next(cols[i] for i in range(len(cols) - 1) if cols[i + 1] - cols[i] > Z * 3)
x0, y0, x1, y1 = full.crop((0, 0, fin + 1, full.height)).getbbox()
x0, y0, x1, y1 = (v / Z for v in (x0, y0, x1, y1))

# 2. SVG solo con el emblema, cuadrado y con margen; se rasteriza a cada tamaño (nítido)
lado = max(x1 - x0, y1 - y0) * 1.12
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
vx, vy = cx - lado / 2, cy - lado / 2
emblema = re.sub(r'viewBox="[^"]+"', f'viewBox="{vx:.3f} {vy:.3f} {lado:.3f} {lado:.3f}"', svg, count=1)
emblema = re.sub(r"<svg[^>]*>", lambda m: re.sub(r'\s(?:width|height)="[^"]*"', "", m.group(0)), emblema, count=1)


def insignia_auricular(fondo, figura, borde):
    """Círculo en la esquina inferior derecha con un auricular con micrófono."""
    r = lado * 0.25
    bx, by = vx + lado - r * 1.16, vy + lado - r * 1.16
    hx, hy, s = bx, by - r * .08, r * .13
    return f"""
<circle cx="{bx:.2f}" cy="{by:.2f}" r="{r*1.12:.2f}" fill="{borde}"/>
<circle cx="{bx:.2f}" cy="{by:.2f}" r="{r:.2f}" fill="{fondo}"/>
<path d="M {hx-.52*r:.2f} {hy+.12*r:.2f} A {.52*r:.2f} {.52*r:.2f} 0 0 1 {hx+.52*r:.2f} {hy+.12*r:.2f}"
      fill="none" stroke="{figura}" stroke-width="{s:.2f}" stroke-linecap="round"/>
<rect x="{hx-.66*r:.2f}" y="{hy+.02*r:.2f}" width="{.28*r:.2f}" height="{.46*r:.2f}" rx="{.1*r:.2f}" fill="{figura}"/>
<rect x="{hx+.38*r:.2f}" y="{hy+.02*r:.2f}" width="{.28*r:.2f}" height="{.46*r:.2f}" rx="{.1*r:.2f}" fill="{figura}"/>
<path d="M {hx+.52*r:.2f} {hy+.46*r:.2f} Q {hx+.5*r:.2f} {hy+.7*r:.2f} {hx+.12*r:.2f} {hy+.7*r:.2f}"
      fill="none" stroke="{figura}" stroke-width="{s*.8:.2f}" stroke-linecap="round"/>
<circle cx="{hx+.08*r:.2f}" cy="{hy+.7*r:.2f}" r="{.1*r:.2f}" fill="{figura}"/>
"""


def juego_de_iconos(svg_icono, out):
    out.mkdir(parents=True, exist_ok=True)
    icono = lambda n: render(svg_icono, n, n)
    icono(1024).save(out / "icon.png")
    icono(1024).save(out / "mac-icon.png")
    for n, nombre in [(32, "32x32.png"), (64, "64x64.png"), (128, "128x128.png"), (256, "128x128@2x.png")]:
        icono(n).save(out / nombre)

    def ico(nombre, tamanos):
        imgs = [icono(n) for n in tamanos]
        imgs[-1].save(out / nombre, sizes=[(n, n) for n in tamanos], append_images=imgs[:-1])

    ico("icon.ico", [16, 24, 32, 48, 64, 128, 256])
    ico("app_icon.ico", [16, 24, 32, 48, 64, 128, 256])
    ico("tray-icon.ico", [16, 20, 24, 32, 48, 64])
    (out / "icon.svg").write_text(svg_icono, encoding="utf-8")


# Icono (opción C): hexágono azul + insignia verde con auricular blanco
icono_tr4 = emblema.replace(VERDE, AZUL).replace("</svg>", insignia_auricular(VERDE, BLANCO, BLANCO) + "</svg>")
juego_de_iconos(icono_tr4, tr4 / "res")

# Android: mismos nombres y tamaños que flutter/android/app/src/main/res/mipmap-*
#   ic_launcher / ic_launcher_round  icono clásico (48 dp)
#   ic_launcher_foreground           primer plano del icono adaptativo (108 dp; lo visible son
#                                    los 66 dp centrales, el fondo blanco lo pone el color
#                                    ic_launcher_background)
#   ic_stat_logo                     icono de notificación: silueta blanca del hexágono (24 dp)
def iconos_android(svg_icono, svg_silueta, out):
    for carpeta, f in (("mdpi", 1), ("hdpi", 1.5), ("xhdpi", 2), ("xxhdpi", 3), ("xxxhdpi", 4)):
        d = out / f"mipmap-{carpeta}"
        d.mkdir(parents=True, exist_ok=True)
        n = round(48 * f)
        render(svg_icono, n, n).save(d / "ic_launcher.png")
        redondo = Image.new("RGBA", (n * 4, n * 4), (0, 0, 0, 0))
        from PIL import ImageDraw
        ImageDraw.Draw(redondo).ellipse((0, 0, n * 4 - 1, n * 4 - 1), fill=(255, 255, 255, 255))
        dentro = round(n * 4 * 0.78)
        redondo.alpha_composite(render(svg_icono, dentro, dentro), ((n * 4 - dentro) // 2,) * 2)
        redondo.resize((n, n), Image.LANCZOS).save(d / "ic_launcher_round.png")
        lienzo = round(108 * f)
        dentro = round(66 * f)
        fg = Image.new("RGBA", (lienzo, lienzo), (0, 0, 0, 0))
        fg.alpha_composite(render(svg_icono, dentro, dentro), ((lienzo - dentro) // 2,) * 2)
        fg.save(d / "ic_launcher_foreground.png")
        s = round(24 * f)
        a = render(svg_silueta, s, s).split()[3]
        Image.merge("LA", (Image.new("L", (s, s), 255), a)).save(d / "ic_stat_logo.png")


iconos_android(icono_tr4, emblema, tr4 / "res" / "android")

# 3. Logo completo para la pantalla principal (común; máx. 300x60, se guarda a 2x)
k = min(600 / vw, 120 / vh)
render(svg, round(vw * k), round(vh * k)).save(tr4 / "res" / "logo.png")

print(f"emblema en viewBox: x {x0:.1f}-{x1:.1f}, y {y0:.1f}-{y1:.1f}")
for carpeta in ("res",):
    print(carpeta)
    for f in sorted((tr4 / carpeta).iterdir()):
        print(f"  {f.name:16} {f.stat().st_size:>8} bytes")
