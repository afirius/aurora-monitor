"""Compact weekly quota indicators for the Luminous weather panel."""

from functools import lru_cache
from math import cos, radians, sin

from PIL import Image, ImageDraw

from resources import resource_path


_WIDTH, _HEIGHT = 159, 67
_ROWS = (('antigravity', 'limit-antigravity.png'), ('codex', 'limit-chatgpt.png'))


@lru_cache(maxsize=2)
def _glass(light):
    width, height = 2 * _WIDTH, 2 * _HEIGHT
    tile = Image.new('RGBA', (width, height))
    pen = ImageDraw.Draw(tile)
    tint = (232, 248, 255, 100) if light else (12, 21, 43, 104)
    rim = (242, 252, 255, 166) if light else (176, 191, 227, 84)
    for y in range(height):
        opacity = round(tint[3] * (1 - .32 * y / (height - 1)))
        pen.line((0, y, width, y), (*tint[:3], opacity))
    mask = Image.new('L', tile.size)
    bounds = (0, 0, width - 1, height - 1)
    ImageDraw.Draw(mask).rounded_rectangle(bounds, radius=21, fill=255)
    tile.putalpha(Image.composite(tile.getchannel('A'), Image.new('L', tile.size), mask))
    pen.rounded_rectangle(bounds, radius=21, outline=rim, width=1)
    return tile


@lru_cache(maxsize=2)
def _icon(filename):
    with Image.open(resource_path('assets', filename)) as file:
        icon = file.convert('RGBA')
    icon = icon.crop(icon.getchannel('A').getbbox())
    icon.thumbnail((33, 33), Image.Resampling.LANCZOS)
    return icon


def _ring(p, x, y, icon, percent, accent, track):
    radius, thickness = 12.75, 2
    bounds = tuple(round(coord * 2) for coord in (x - radius, y - radius, x + radius, y + radius))
    p.d.ellipse(bounds, outline=track, width=round(thickness * 2))
    if percent is not None and percent > 0:
        angle = -90 + percent * 3.6
        p.d.arc(bounds, -90, angle, fill=accent, width=round(thickness * 2))
        for end in (-90, angle):
            tip_x = x + (radius - thickness / 2) * cos(radians(end))
            tip_y = y + (radius - thickness / 2) * sin(radians(end))
            p.ellipse((tip_x - 1, tip_y - 1, tip_x + 1, tip_y + 1), accent)
    p.im.paste(icon, (round(2 * x - icon.width / 2), round(2 * y - icon.height / 2)), icon)


def _timer(p, left, baseline, seconds, text, muted):
    days, hours = divmod(int(seconds // 3600), 24)
    hour_digits = f'{hours:02d}' if seconds >= 3600 else '<1'
    p.text(left + 108, baseline, days, 16, text, True, 'rs')
    p.text(left + 118, baseline, 'д', 13, muted, anchor='rs')
    for column, digit in zip((133, 142), hour_digits, strict=True):
        p.text(left + column, baseline, digit, 16, text, True, 'rs')
    p.text(left + 151, baseline, 'ч', 13, muted, anchor='rs')


def draw_limits(p, left, top, limits, now, light):
    tile = _glass(light)
    p.im.paste(tile, (2 * left, 2 * top), tile)
    text, muted = (p.c['text'], p.c['muted']) if light else ('#FCFAF7', '#E0DEE4')
    accents = ('#345DA1', '#145F54') if light else ('#B8CAE9', '#9BEDD5')
    track, divider = ('#789FBD', '#A1BFDA') if light else ('#586989', '#4A6081')
    p.line(((left + 87, top + 9), (left + 87, top + 58)), divider, .5)
    limits = limits or {}
    for index, (provider, filename) in enumerate(_ROWS):
        limit = limits.get(provider)
        seconds = limit.resets_at.timestamp() - now.timestamp() if limit else 0
        percent = limit.remaining if seconds > 0 else None
        y = top + 19 + 30 * index
        baseline = y + 6
        _ring(p, left + 19, y, _icon(filename), percent, accents[index], track)
        if percent is None:
            p.text(left + 74, baseline, '—', 18, muted, True, 'rs')
            p.text(left + 151, baseline - 1, '—', 14, muted, anchor='rs')
            continue
        digits = '<1' if 0 < percent < 1 else f'{percent:.0f}'
        p.text(left + 77, baseline, '%', 12, muted, True, 'rs')
        p.text(left + 67, baseline, digits, 17 if len(digits) == 3 else 20, text, True, 'rs')
        _timer(p, left, baseline - 1, seconds, text, muted)
