#!/usr/bin/env python3
"""Generate original, synthetic public artwork. Dev dependency: Pillow."""
from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFont

DEST = Path(__file__).resolve().parents[1] / 'docs/media'
DEST.mkdir(parents=True, exist_ok=True)


def font(size):
    return ImageFont.truetype('DejaVuSans.ttf', size)


def icon(size):
    im = Image.new('RGB', (size, size), '#111d35')
    d = ImageDraw.Draw(im)
    def box(coords, radius, fill):
        d.rounded_rectangle(tuple(int(c * size / 512) for c in coords), radius=int(radius * size / 512), fill=fill)
    box((100, 80, 370, 413), 36, '#253d66')
    box((139, 112, 409, 445), 36, '#60dfc4')
    for y, end in [(185, 337), (232, 337), (279, 292)]:
        box((195, y, end, y + 16), 8, '#12243d')
    d.line([(int(x * size / 512), int(y * size / 512)) for x, y in [(250, 353), (279, 381), (343, 320)]], fill='#12243d', width=max(2, int(17 * size / 512)))
    return im


for size in [180, 192, 512]:
    icon(size).save(DEST / f'public-icon-{size}.png')
icon(64).save(DEST / 'public-favicon.webp', lossless=True)

# An illustrated workflow, never screenshots of the user's installation.
frames = []
labels = [('01', 'CLIENTI', 'Organizza i contatti'), ('02', 'PREVENTIVI', 'Prepara e stampa PDF'),
          ('03', 'PROGETTI', 'Dai forma al lavoro'), ('04', 'TASK + GIT', 'Segui ogni progresso')]
for frame in range(48):
    im = Image.new('RGB', (960, 400), '#111d35')
    d = ImageDraw.Draw(im)
    d.text((42, 29), 'QUOTYMAP', font=font(37), fill='#f0f6ff')
    d.text((44, 81), 'Dal primo contatto al prossimo passo.', font=font(21), fill='#a9bbd7')
    active = frame // 12
    for n, (num, title, subtitle) in enumerate(labels):
        x = 40 + n * 230
        lift = int(4 * math.sin((frame % 12) / 12 * math.pi)) if n == active else 0
        y = 143 - lift
        accent = '#60dfc4' if n == active else '#3b547a'
        d.rounded_rectangle((x, y, x + 215, y + 163), radius=18, fill='#1c2e4c', outline=accent, width=2)
        d.text((x + 18, y + 15), num, font=font(26), fill=accent)
        d.text((x + 18, y + 65), title, font=font(19), fill='#f0f6ff')
        d.text((x + 18, y + 101), subtitle, font=font(13), fill='#a9bbd7')
        for k in range(3):
            d.rounded_rectangle((x + 18 + k * 55, y + 136, x + 63 + k * 55, y + 141), radius=2, fill=accent if k <= active else '#2c4163')
    d.text((43, 344), 'PHP + MariaDB  /  Self-hosted  /  Interfaccia italiana', font=font(17), fill='#a9bbd7')
    frames.append(im)
frames[0].save(DEST / 'overview.gif', save_all=True, append_images=frames[1:], duration=100, loop=0, optimize=True)
# Static alternative for reduced motion and viewers without animation.
frames[0].save(DEST / 'overview.png')
print('Media pubblici sintetici generati, senza dati o immagini personali.')
