"""Desenho da fazenda e do Phipo, o hipopótamo."""

from __future__ import annotations

import math
from functools import lru_cache

from PIL import Image, ImageDraw

WIDTH = 1920
HEIGHT = 1080

SKY = (135, 206, 235)
GRASS = (96, 184, 78)
GRASS_DARK = (72, 154, 58)
SUN = (255, 214, 74)
BARN = (198, 78, 68)
BARN_DARK = (150, 52, 48)
ROOF = (120, 42, 40)
WOOD = (244, 226, 190)
WOOD_DARK = (210, 176, 130)
BROWN = (166, 112, 68)
BROWN_DARK = (122, 78, 46)
PELE = (168, 188, 206)
PELE_LILAS = (186, 174, 208)
BELLY = (226, 234, 240)
SNOUT = (138, 162, 184)
SHIRT = (255, 214, 80)
DENIM = (58, 112, 178)
DENIM_DARK = (40, 78, 140)
HAT = (232, 196, 96)
HAT_BAND = (58, 150, 78)
BOOT = (122, 78, 46)
IRIS = (110, 72, 42)
BLUSH = (232, 140, 140, 150)
INK = (48, 36, 32)


@lru_cache(maxsize=1)
def background() -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT), SKY)
    draw = ImageDraw.Draw(image)
    draw.ellipse((1560, 40, 1760, 240), fill=SUN)
    draw.ellipse((1585, 65, 1710, 190), fill=(255, 236, 150))
    draw.polygon([(70, 430), (250, 250), (430, 430)], fill=ROOF)
    draw.rectangle((110, 430, 390, 700), fill=BARN)
    draw.rectangle((210, 520, 300, 700), fill=BARN_DARK)
    draw.rectangle((150, 470, 210, 530), fill=(255, 236, 190))
    draw.polygon([(1480, 520), (1680, 360), (1880, 520)], fill=ROOF)
    draw.rectangle((1520, 520, 1840, 760), fill=(186, 92, 70))
    draw.ellipse((-80, 780, 900, 1400), fill=GRASS_DARK)
    draw.ellipse((700, 740, 2100, 1400), fill=GRASS)
    draw.rectangle((0, 860, WIDTH, HEIGHT), fill=GRASS_DARK)
    for x in range(40, WIDTH, 150):
        draw.rectangle((x, 760, x + 18, 860), fill=WOOD)
        draw.rectangle((x, 780, x + 130, 798), fill=WOOD_DARK)
    return image


def _eye(draw: ImageDraw.ImageDraw, x: int, y: int, look: int) -> None:
    draw.ellipse((x - 28, y - 32, x + 28, y + 32), fill=(255, 255, 255))
    draw.ellipse((x - 14 + look, y - 14, x + 12 + look, y + 16), fill=IRIS)
    draw.ellipse((x - 6 + look, y - 6, x + 6 + look, y + 8), fill=INK)
    draw.ellipse((x - 4 + look, y - 10, x + 4 + look, y - 2), fill=(255, 255, 255))


def pipo_sprite(pose: str, phase: float) -> Image.Image:
    image = Image.new("RGBA", (760, 860), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    pulo = abs(math.sin(phase * math.pi * 4))
    if pose == "fim":
        hop = int(pulo * 70)
    elif pose == "danca":
        hop = int(pulo * 56)
    elif pose in {"manha", "abertura"}:
        hop = int(pulo * 28)
    elif pose == "caminhada":
        hop = int(abs(math.sin(phase * math.pi * 8)) * 22)
    elif pose == "ovos":
        hop = -int(max(0, math.sin(phase * math.pi * 3)) * 50)
    else:
        hop = int(pulo * 16)

    cx, cy = 380, 470 - hop
    shadow = 1 - min(0.35, hop / 420)
    draw.ellipse(
        (
            int(cx - 150 * shadow),
            760 - hop // 5,
            int(cx + 150 * shadow),
            810 - hop // 5,
        ),
        fill=(60, 120, 48, 90),
    )

    draw.ellipse((cx - 170, cy - 40, cx + 170, cy + 250), fill=PELE)
    draw.rounded_rectangle((cx - 128, cy + 36, cx + 128, cy + 236), radius=30, fill=DENIM)
    draw.rectangle((cx - 86, cy + 4, cx - 52, cy + 86), fill=DENIM)
    draw.rectangle((cx + 52, cy + 4, cx + 86, cy + 86), fill=DENIM)
    draw.rounded_rectangle((cx - 58, cy + 18, cx + 58, cy + 104), radius=16, fill=SHIRT)
    draw.rounded_rectangle((cx + 16, cy + 128, cx + 78, cy + 180), radius=8, fill=DENIM_DARK)
    draw.polygon([(cx + 40, cy + 136), (cx + 58, cy + 136), (cx + 49, cy + 170)], fill=(232, 120, 40))
    draw.ellipse((cx + 38, cy + 126, cx + 60, cy + 144), fill=(70, 160, 60))
    draw.ellipse((cx - 70, cy + 230, cx - 10, cy + 330), fill=BOOT)
    draw.ellipse((cx + 10, cy + 230, cx + 70, cy + 330), fill=BOOT)

    draw.ellipse((cx - 145, cy - 230, cx + 145, cy + 40), fill=PELE)
    draw.ellipse((cx - 120, cy - 250, cx - 40, cy - 160), fill=PELE_LILAS)
    draw.ellipse((cx + 40, cy - 250, cx + 120, cy - 160), fill=PELE_LILAS)
    draw.ellipse((cx - 108, cy - 338, cx + 108, cy - 214), fill=HAT)
    draw.ellipse((cx - 186, cy - 262, cx + 186, cy - 186), fill=HAT)
    draw.rectangle((cx - 108, cy - 250, cx + 108, cy - 230), fill=HAT_BAND)
    look = -8 if pose in {"galinheiro", "ovos", "horta", "feno", "cerca", "agua", "comida"} else 0
    if pose in {"abertura", "fim", "danca"}:
        look = 0
    _eye(draw, cx - 58, cy - 90, look)
    _eye(draw, cx + 58, cy - 90, look)
    draw.ellipse((cx - 48, cy - 48, cx - 16, cy - 20), fill=BLUSH)
    draw.ellipse((cx + 16, cy - 48, cx + 48, cy - 20), fill=BLUSH)
    draw.ellipse((cx - 70, cy - 16, cx + 70, cy + 52), fill=SNOUT)
    draw.ellipse((cx - 28, cy - 4, cx - 8, cy + 16), fill=INK)
    draw.ellipse((cx + 8, cy - 4, cx + 28, cy + 16), fill=INK)
    smile = int(10 + 8 * math.sin(phase * math.pi * 2))
    draw.arc((cx - 28, cy + 8, cx + 28, cy + 18 + smile), 20, 160, fill=INK, width=5)
    draw.rectangle((cx - 12, cy + 22, cx - 4, cy + 34), fill=(255, 255, 255))
    draw.rectangle((cx + 4, cy + 22, cx + 12, cy + 34), fill=(255, 255, 255))

    _agir(draw, pose, cx, cy, phase)
    return image


def _agir(draw: ImageDraw.ImageDraw, pose: str, cx: int, cy: int, phase: float) -> None:
    giro = math.sin(phase * math.pi * 6)
    if pose == "galinheiro":
        _limb(draw, cx - 120, cy + 30, cx - 210, cy + 140)
        angulo = math.pi / 2 - (giro + 1) * 1.3
        _limb(draw, cx + 90, cy + 10, cx + 90 + int(math.cos(angulo) * 190), cy + 10 + int(math.sin(angulo) * 190))
    elif pose == "ovos":
        desce = int(max(0, giro) * 160)
        _limb(draw, cx - 80, cy + 40, cx - 150, cy + 180 + desce)
        _limb(draw, cx + 80, cy + 40, cx + 40, cy + 200 + desce)
    elif pose == "horta":
        _limb(draw, cx - 110, cy + 30, cx - 200, cy + 150)
        inclina = int((giro + 1) * 70)
        _limb(draw, cx + 70, cy + 20, cx + 160 + inclina, cy - 20 + inclina)
    elif pose == "feno":
        alto = int((giro + 1) * 90)
        _limb(draw, cx - 100, cy + 10, cx - 170, cy - 80 - alto)
        _limb(draw, cx + 100, cy + 10, cx + 170, cy - 80 - alto)
    elif pose == "trator":
        _limb(draw, cx - 90, cy + 20, cx - 40, cy + 90)
        _limb(draw, cx + 90, cy + 20, cx + 150, cy + 40)
    elif pose == "cerca":
        empurra = int((giro + 1) * 40)
        _limb(draw, cx - 80, cy + 20, cx - 200 - empurra, cy + 30)
        _limb(draw, cx + 80, cy + 40, cx + 20, cy + 170)
    elif pose in {"manha", "fim", "abertura"}:
        sobe = int((giro + 1) * 80)
        _limb(draw, cx - 110, cy + 10, cx - 190, cy - 40 - sobe)
        _limb(draw, cx + 110, cy + 10, cx + 190, cy - 40 - sobe)
    elif pose == "comida":
        _limb(draw, cx - 110, cy + 30, cx - 200, cy + 120)
        _limb(draw, cx + 90, cy + 20, cx + 40, cy + 150)
        draw.rounded_rectangle((cx - 250, cy + 90, cx - 150, cy + 200), radius=16, fill=(70, 150, 72))
    elif pose == "caminhada":
        passo = int(giro * 30)
        _limb(draw, cx - 110, cy + 20, cx - 190, cy + 130 + passo)
        _limb(draw, cx + 90, cy + 20, cx + 170, cy + 70 - passo)
        draw.rounded_rectangle((cx - 230, cy + 80, cx - 150, cy + 170), radius=14, fill=(70, 150, 72))
    elif pose == "agua":
        _limb(draw, cx - 110, cy + 30, cx - 190, cy + 140)
        inclina = int((giro + 1) * 70)
        _limb(draw, cx + 70, cy + 20, cx + 160 + inclina, cy - 10 + inclina)
    elif pose == "danca":
        asa = int(giro * 70)
        _limb(draw, cx - 110, cy + 10, cx - 210, cy - 20 + asa)
        _limb(draw, cx + 110, cy + 10, cx + 210, cy - 20 - asa)
    else:
        _limb(draw, cx - 120, cy + 30, cx - 210, cy + 150)
        _limb(draw, cx + 120, cy + 30, cx + 210, cy + 150)


def _limb(draw: ImageDraw.ImageDraw, x1: int, y1: int, x2: int, y2: int) -> None:
    draw.line((x1, y1, x2, y2), fill=PELE, width=46)
    draw.ellipse((x2 - 32, y2 - 32, x2 + 32, y2 + 32), fill=PELE_LILAS)


CENAS = (
    "abertura",
    "manha",
    "comida",
    "caminhada",
    "galinheiro",
    "agua",
    "ovos",
    "danca",
    "horta",
    "feno",
    "trator",
    "cerca",
    "fim",
)


def _galinha(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    phase: float,
    ordem: int,
    corpo: tuple[int, int, int] = (250, 248, 242),
    manchas: tuple[int, int, int] | None = None,
) -> None:
    y += int(math.sin(phase * math.pi * 4 + ordem) * 16)
    x += int(phase * 18)
    draw.ellipse((x, y, x + 86, y + 56), fill=corpo)
    if manchas:
        draw.ellipse((x + 16, y + 16, x + 32, y + 30), fill=manchas)
        draw.ellipse((x + 40, y + 28, x + 56, y + 42), fill=manchas)
    draw.polygon([(x + 74, y + 18), (x + 108, y + 28), (x + 74, y + 40)], fill=(232, 140, 50))
    draw.ellipse((x + 52, y - 16, x + 90, y + 22), fill=corpo)
    draw.ellipse((x + 62, y - 28, x + 84, y - 8), fill=(196, 48, 52))
    draw.ellipse((x + 70, y - 4, x + 80, y + 6), fill=INK)
    draw.line((x + 22, y + 52, x + 22, y + 70), fill=(196, 120, 50), width=3)
    draw.line((x + 48, y + 52, x + 48, y + 70), fill=(196, 120, 50), width=3)


def _pintinho(draw: ImageDraw.ImageDraw, x: int, y: int, phase: float, ordem: int) -> None:
    y += int(math.sin(phase * math.pi * 6 + ordem) * 8)
    draw.ellipse((x, y, x + 36, y + 30), fill=(255, 214, 74))
    draw.ellipse((x + 20, y - 4, x + 40, y + 16), fill=(255, 214, 74))
    draw.polygon([(x + 36, y + 4), (x + 50, y + 8), (x + 36, y + 14)], fill=(232, 140, 50))
    draw.ellipse((x + 30, y + 2, x + 36, y + 8), fill=INK)


def _cenario(cena: str, phase: float) -> Image.Image:
    frame = background().copy()
    draw = ImageDraw.Draw(frame)
    if cena == "galinheiro":
        draw.rounded_rectangle((140, 560, 560, 840), radius=18, fill=(214, 176, 96))
        draw.polygon([(120, 580), (350, 400), (580, 580)], fill=(70, 150, 78))
        _galinha(draw, 160, 680, phase, 0, (250, 248, 242))
        _galinha(draw, 280, 710, phase, 1, (196, 150, 96), (232, 190, 70))
        _galinha(draw, 410, 690, phase, 2, (48, 44, 52), (245, 245, 245))
        for indice, px in enumerate((180, 250, 320)):
            _pintinho(draw, px, 790, phase, indice)
        draw.ellipse((620, 760, 780, 830), fill=(196, 132, 64))
        for grão in range(640, 760, 18):
            draw.ellipse((grão, 778, grão + 12, 790), fill=(232, 196, 48))
    elif cena == "comida":
        draw.rounded_rectangle((160, 640, 520, 860), radius=18, fill=WOOD)
        draw.ellipse((220, 700, 420, 840), fill=(90, 160, 80))
        draw.rectangle((300, 620, 340, 760), fill=(232, 196, 48))
    elif cena == "caminhada":
        draw.polygon([(0, 900), (1920, 760), (1920, 980), (0, 1080)], fill=(176, 140, 90))
        for x in (180, 360, 540):
            draw.ellipse((x, 620, x + 50, 700), fill=(232, 176, 40))
            draw.rectangle((x + 20, 690, x + 30, 820), fill=(70, 130, 50))
        voo = int(math.sin(phase * math.pi * 4) * 30)
        draw.ellipse((900 + int(phase * 200), 280 + voo, 940 + int(phase * 200), 310 + voo), fill=(90, 160, 230))
    elif cena == "agua":
        draw.rounded_rectangle((180, 760, 620, 860), radius=20, fill=(90, 170, 220))
        draw.ellipse((200, 730, 600, 820), fill=(170, 220, 245))
        balanco = int(math.sin(phase * math.pi * 4) * 16)
        draw.rounded_rectangle((760, 600 + balanco, 880, 760 + balanco), radius=16, fill=(70, 140, 210))
    elif cena == "danca":
        _galinha(draw, 180, 760, phase, 0, (250, 248, 242))
        _galinha(draw, 300, 780, phase, 1, (196, 150, 96), (232, 190, 70))
        _galinha(draw, 430, 760, phase, 2, (48, 44, 52), (245, 245, 245))
        for indice, px in enumerate((200, 260, 320)):
            _pintinho(draw, px, 860, phase, indice)
    elif cena == "ovos":
        draw.ellipse((180, 700, 560, 860), fill=(214, 176, 90))
        sobe_ovo = int(max(0, math.sin(phase * math.pi * 3)) * 90)
        for indice, ovo in enumerate((250, 330, 410)):
            extra = sobe_ovo if indice == 1 else 0
            draw.ellipse((ovo, 690 - extra, ovo + 70, 760 - extra), fill=(255, 248, 230))
            draw.ellipse((ovo + 8, 700 - extra, ovo + 58, 748 - extra), fill=(255, 255, 255))
    elif cena == "horta":
        draw.rectangle((120, 700, 760, 860), fill=(122, 78, 42))
        for x in (180, 300, 420, 540, 660):
            draw.ellipse((x, 640, x + 70, 760), fill=(70, 150, 60))
            draw.rectangle((x + 30, 720, x + 40, 800), fill=(90, 120, 40))
        balanco = int(math.sin(phase * math.pi * 6) * 24)
        draw.rounded_rectangle((780, 620 + balanco, 900, 760 + balanco), radius=16, fill=(70, 150, 210))
        draw.polygon(
            [(880, 650 + balanco), (980, 720 + balanco), (860, 730 + balanco)],
            fill=(70, 150, 210),
        )
        for gota in range(4):
            queda = int(((phase * 4 + gota * 0.25) % 1) * 140)
            draw.ellipse((200 + gota * 120, 620 + queda, 214 + gota * 120, 640 + queda), fill=(90, 180, 230))
    elif cena == "feno":
        levanta = int(abs(math.sin(phase * math.pi * 3)) * 70)
        for i, x in enumerate((180, 340, 500)):
            extra = levanta if i == 2 else 0
            topo = 640 - i * 10 - extra
            draw.rounded_rectangle((x, topo, x + 150, 820 - extra), radius=12, fill=(214, 176, 48))
            draw.line((x + 20, topo + 50, x + 130, topo + 50), fill=(176, 132, 32), width=4)
    elif cena == "trator":
        anda = int(phase * 420)
        draw.rounded_rectangle((160 + anda, 620, 620 + anda, 780), radius=20, fill=(70, 140, 60))
        draw.rectangle((430 + anda, 540, 600 + anda, 680), fill=(236, 214, 90))
        giro_roda = phase * 18
        for roda in (180, 460):
            draw.ellipse((roda + anda, 700, roda + 160 + anda, 860), fill=INK)
            draw.ellipse((roda + 30 + anda, 730, roda + 130 + anda, 830), fill=(180, 180, 180))
            centro = roda + 80 + anda
            ponta_x = centro + int(math.cos(giro_roda) * 46)
            ponta_y = 780 + int(math.sin(giro_roda) * 46)
            draw.line((centro, 780, ponta_x, ponta_y), fill=INK, width=6)
    elif cena == "cerca":
        draw.rectangle((260, 520, 300, 860), fill=WOOD)
        draw.rectangle((620, 520, 660, 860), fill=WOOD)
        abre = int(math.sin(phase * math.pi) * 140)
        draw.polygon([(280, 560), (500 + abre, 700), (280, 820)], fill=(186, 120, 64))
    elif cena == "fim":
        draw.ellipse((1560, 80, 1760, 280), fill=(255, 176, 90))
    return frame


def compose(pose: str, phase: float, text: str) -> Image.Image:
    del text
    cena = pose if pose in CENAS else "manha"
    frame = _cenario(cena, phase)
    sprite = pipo_sprite(cena, phase)
    sprite = sprite.resize((int(sprite.width * 0.62), int(sprite.height * 0.62)), Image.Resampling.LANCZOS)
    if cena == "trator":
        x = 250 + int(phase * 420)
        y = 760 - sprite.height
    elif cena == "caminhada":
        x = int(220 + phase * 980)
        y = 980 - sprite.height
    elif cena in {"fim", "abertura", "danca"}:
        x = 760
        y = 900 - sprite.height
    else:
        chega = min(1, phase / 0.35)
        x = int(1180 - chega * 260)
        y = 980 - sprite.height
    frame.paste(sprite, (x, y), sprite)
    if cena == "galinheiro":
        extra = ImageDraw.Draw(frame)
        voo = (phase * 3) % 1
        extra.ellipse(
            (x + 80 - int(voo * 280), 430 + int(math.sin(voo * math.pi) * -80), x + 98 - int(voo * 280), 448 + int(math.sin(voo * math.pi) * -80)),
            fill=(232, 196, 48),
        )
    return frame
