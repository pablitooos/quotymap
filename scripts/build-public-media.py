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

# A synthetic roadmap-to-dashboard illustration, not an application screenshot.
W, H = 1200, 690
BG, PANEL, EDGE = '#0b1120', '#121e32', '#26354f'
INK, MUTED, MINT, BLUE, GOLD = '#f0f5ff', '#9daec9', '#6ee7c5', '#8faeff', '#f6c978'

def face(size, bold=False, mono=False):
    name = 'DejaVuSansMono' if mono else 'DejaVuSans'
    return ImageFont.truetype(name + ('-Bold' if bold else '') + '.ttf', size)


def rounded(d, xy, fill=PANEL, outline=EDGE, radius=18, width=1):
    d.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def text(d, xy, label, size=18, color=INK, bold=False, mono=False):
    d.text(xy, label, font=face(size, bold, mono), fill=color)


def pill(d, xy, label, color=MINT):
    x, y = xy
    width = int(d.textlength(label, font=face(13, True))) + 22
    rounded(d, (x, y, x + width, y + 26), '#1c3040', None, 12)
    text(d, (x + 11, y + 4), label, 13, color, True)


def draw_frame(t):
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    # Subtle technical grid with a restrained accent along the top.
    for x in range(0, W, 40):
        d.line((x, 0, x, H), fill='#101a2b')
    for y in range(0, H, 40):
        d.line((0, y, W, y), fill='#101a2b')
    d.rectangle((0, 0, W, 3), fill=MINT)
    im.paste(icon(50), (38, 29))
    text(d, (100, 32), 'QUOTYMAP', 24, INK, True)
    pill(d, (954, 36), 'ROADMAP → OVERVIEW', BLUE)
    text(d, (40, 108), 'Il codice avanza.', 44, INK, True)
    text(d, (40, 163), 'Tu sai sempre a che punto sei.', 40, MINT, True)
    text(d, (42, 224), 'Le roadmap degli agenti AI diventano una visione chiara dei tuoi progetti.', 21, MUTED)

    # Left: the structured roadmap maintained in the coding repository.
    rounded(d, (40, 282, 440, 587))
    for n, c in enumerate(['#ff8491', GOLD, MINT]):
        d.ellipse((58 + n * 19, 300, 67 + n * 19, 309), fill=c)
    text(d, (136, 294), 'roadmap.md', 17, MUTED, mono=True)
    d.line((41, 328, 439, 328), fill=EDGE)
    pill(d, (59, 346), 'AGENTE AI DI CODING', BLUE)
    text(d, (60, 390), '# Progetto demo', 20, INK, True, mono=True)
    done = t >= 0.24
    rows = [('[x]', 'T01', 'Accesso', MINT),
            ('[x]' if done else '[ ]', 'T02', 'Dashboard', MINT if done else GOLD),
            ('[ ]', 'T03', 'Ricerca', GOLD if done else MUTED),
            ('[ ]', 'T04', 'Rilascio', MUTED)]
    for n, (check, task, label, color) in enumerate(rows):
        y = 430 + n * 31
        if n == 1:
            rounded(d, (53, y - 3, 423, y + 25), '#1a3040', None, 5)
        text(d, (63, y), check, 17, color, mono=True)
        text(d, (111, y), task + '  ' + label, 17, color, mono=True)

    # Centre: bounded sync, then automatic import. No claim of live monitoring.
    cx, cy = 568, 419
    pulse = (math.sin(t * math.pi * 4) + 1) / 2
    radius = 47 + int(pulse * 4)
    d.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill='#142b36', outline='#305d60', width=1)
    d.arc((cx - 26, cy - 26, cx + 26, cy + 26), 20 + int(t * 360), 292 + int(t * 360), fill=MINT, width=4)
    text(d, (cx - 15, cy - 15), '↻', 29, MINT)
    for x1, x2 in [(441, 512), (623, 696)]:
        d.line((x1, cy, x2, cy), fill='#36586b', width=2)
        offset = ((t * 2) % 1)
        px = int(x1 + (x2 - x1) * offset)
        d.ellipse((px - 4, cy - 4, px + 4, cy + 4), fill=MINT)
    text(d, (506, 490), 'SYNC GIT', 18, INK, True)
    text(d, (487, 520), 'Un clic per importare', 14, MUTED)
    text(d, (495, 543), 'il riepilogo si aggiorna', 13, MINT)

    # Right: a clear overview of progress and next actions.
    rounded(d, (697, 282, 1160, 587))
    text(d, (719, 300), 'I tuoi progetti, a colpo d’occhio', 19, INK, True)
    d.line((698, 339, 1159, 339), fill=EDGE)
    synced = t >= 0.55
    pill(d, (719, 357), 'SINCRONIZZATO' if synced else 'IN ATTESA DEL SYNC', MINT if synced else GOLD)
    text(d, (721, 405), 'Progetto demo', 23, INK, True)
    percent = 50 if synced else 25
    text(d, (1044, 402), str(percent) + '%', 25, MINT, True)
    rounded(d, (721, 449, 1137, 459), '#243249', None, 5)
    progress = 0.25 + 0.25 * max(0, min(1, (t - 0.48) / 0.12))
    rounded(d, (721, 449, 721 + int(416 * progress), 459), MINT, None, 5)
    text(d, (721, 476), ('2' if synced else '1') + ' completati   /   4 task', 17, MUTED)
    text(d, (721, 519), 'PROSSIMO PASSO', 12, BLUE, True)
    text(d, (721, 542), 'T03  Ricerca' if synced else 'T02  Dashboard', 19, INK, True)
    d.line((40, 617, 1160, 617), fill=EDGE)
    text(d, (41, 639), 'SUL TUO SERVER', 13, MINT, True)
    text(d, (253, 638), 'Roadmap + task + clienti + preventivi', 16, MUTED)
    text(d, (933, 640), 'DATI DIMOSTRATIVI', 12, MUTED)
    return im


def draw_quote(t):
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    for x in range(0, W, 40):
        d.line((x, 0, x, H), fill='#101a2b')
    for y in range(0, H, 40):
        d.line((0, y, W, y), fill='#101a2b')
    d.rectangle((0, 0, W, 3), fill=MINT)
    im.paste(icon(50), (38, 29))
    text(d, (100, 32), 'QUOTYMAP', 24, INK, True)
    pill(d, (935, 36), 'PREVENTIVI, SEMPLICI.', MINT)
    text(d, (40, 108), 'Preventivi facili.', 44, INK, True)
    text(d, (40, 163), 'Pronti da condividere.', 44, MINT, True)
    text(d, (42, 224), 'Cliente, descrizione, prezzo. Senza fatturazione o moduli superflui.', 22, MUTED)
    rounded(d, (40, 282, 660, 587))
    text(d, (62, 300), 'Il tuo prossimo preventivo', 22, INK, True)
    pill(d, (511, 300), 'BOZZA', GOLD)
    d.line((41, 340, 659, 340), fill=EDGE)
    text(d, (62, 361), 'CLIENTE', 12, BLUE, True)
    text(d, (62, 383), 'Cliente demo', 20, INK, True)
    text(d, (62, 432), 'DESCRIZIONE', 12, MUTED, True)
    text(d, (444, 432), 'Q.TÀ', 12, MUTED, True)
    text(d, (535, 432), 'PREZZO', 12, MUTED, True)
    if t >= 0.12:
        rounded(d, (55, 458, 643, 494), '#1a3040', None, 6)
        text(d, (63, 465), 'Proposta grafica', 18)
        text(d, (450, 465), '2', 18)
        text(d, (536, 465), '150 €', 18, MINT)
    if t >= 0.32:
        text(d, (63, 507), 'Revisione contenuti', 18)
        text(d, (450, 507), '1', 18)
        text(d, (536, 507), '100 €', 18, MINT)
    text(d, (62, 554), 'Le voci già usate? Le ritrovi mentre scrivi.', 15, MUTED)
    # Flow into a synthetic printable document, with a short export highlight.
    d.line((662, 432, 730, 432), fill='#36586b', width=2)
    px = 666 + int(((t * 2) % 1) * 57)
    d.ellipse((px - 4, 428, px + 4, 436), fill=MINT)
    d.polygon([(730, 432), (720, 426), (720, 438)], fill=MINT)
    d.rounded_rectangle((750, 282, 1160, 587), radius=18, fill='#edf3fc')
    text(d, (776, 305), 'IL TUO STUDIO', 13, '#536581', True)
    text(d, (776, 337), 'PREVENTIVO', 25, '#14253c', True)
    text(d, (776, 378), 'Per: Cliente demo', 16, '#536581')
    d.line((776, 413, 1132, 413), fill='#c9d5e5')
    if t >= 0.52:
        text(d, (776, 432), 'Imponibile', 15, '#536581')
        text(d, (1050, 432), '400 €', 15, '#14253c')
        text(d, (776, 462), 'IVA 22%', 15, '#536581')
        text(d, (1060, 462), '88 €', 15, '#14253c')
        text(d, (776, 502), 'TOTALE', 15, '#14253c', True)
        text(d, (1024, 497), '488 €', 27, '#14253c', True)
    if t >= 0.65:
        rounded(d, (776, 546, 1131, 574), '#145a4e', None, 9)
        text(d, (841, 550), 'STAMPA / SALVA PDF', 14, '#ffffff', True)
    d.line((40, 617, 1160, 617), fill=EDGE)
    text(d, (41, 639), 'E POI? SEGUI IL PROGETTO.', 13, MINT, True)
    text(d, (347, 638), 'Task e roadmap AI, se ti servono.', 16, MUTED)
    text(d, (933, 640), 'DATI DIMOSTRATIVI', 12, MUTED)
    return im


for name, draw in [('overview', draw_quote), ('roadmaps', draw_frame)]:
    frames = [draw(n / 79) for n in range(80)]
    frames[0].save(DEST / (name + '.gif'), save_all=True, append_images=frames[1:],
                   duration=[90] * 79 + [1800], loop=0, optimize=True)
    draw(0.82).save(DEST / (name + '.png'))
print('Media pubblici sintetici generati, senza dati o immagini personali.')
