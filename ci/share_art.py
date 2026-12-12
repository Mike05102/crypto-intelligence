"""Compose existing character art with dated, attributed price observations."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from ci.briefing import JST, instant, signed
from ci.sources import PUBLIC_NEWS_INDEX

POST_ART_DIR = 'market-post-art'
POST_ART_LIMIT = 96 * 1024
POST_ART_KEEP = 8


def paste_portrait(image, original, box):
    x, y, width, height = box
    with Image.open(original) as source:
        art = ImageOps.contain(source.convert('RGBA'), (width, height))
    image.paste(art, (x + (width - art.width)//2, y + (height - art.height)//2), art)


def save_top3_image(folder, posts):
    items = posts['items']
    if not items:
        return None
    image = Image.new('RGB', (1200, 630), '#101b29')
    draw = ImageDraw.Draw(image)
    bg, frame, light, muted, positive = '#142236', '#344963', '#eff7ff', '#bfd0e3', '#62dfb6'
    draw.text((40, 22), 'Crypto Intelligence', font=ImageFont.load_default(size=26), fill=muted)
    draw.text((40, 58), 'Top 3 · 24h USD gainers', font=ImageFont.load_default(size=42), fill=light)
    for slot in range(3):
        x = 40 + slot * 378
        draw.rounded_rectangle((x, 120, x+364, 542), radius=14, fill=bg, outline=frame, width=2)
        if slot >= len(items):
            draw.text((x+18, 140), f'#{slot+1}  Awaiting data', font=ImageFont.load_default(size=25), fill=muted)
            continue
        row = items[slot]
        original = Path('web/art') / f'{row["symbol"].lower()}.webp'
        if original.is_file():
            paste_portrait(image, original, (x+12, 176, 340, 313))
        draw.text((x+17, 137), f'#{row["rank"]}  {row["symbol"]}', font=ImageFont.load_default(size=27), fill=light)
        draw.text((x+347, 135), signed(row['change_24h']), font=ImageFont.load_default(size=31), fill=positive, anchor='rt')
        observed = instant(row['observed_at']).astimezone(JST)
        draw.text((x+18, 503), f'{observed:%Y-%m-%d %H:%M} JST', font=ImageFont.load_default(size=23), fill=muted)
    draw.text((40, 565), 'Source: Alternative.me · Japan retail spot universe', font=ImageFont.load_default(size=22), fill=muted)
    draw.text((40, 596), 'crypto-intelligence.pages.dev', font=ImageFont.load_default(size=19), fill=muted)

    for colors in (128, 64, 32):
        buffer = BytesIO()
        image.quantize(colors=colors).save(buffer, format='PNG', optimize=True)
        content = buffer.getvalue()
        if len(content) <= POST_ART_LIMIT:
            break
    else:
        return None

    digest = sha256(content).hexdigest()
    latest = max(int(instant(row['observed_at']).timestamp()) for row in items)
    filename = f'top3-{latest}-{digest[:16]}.png'
    folder.mkdir(parents=True, exist_ok=True)
    current = folder / filename
    if not current.exists():
        current.write_bytes(content)
    previous = sorted((path for path in folder.glob('top3-*.png') if path != current), reverse=True)
    for old in previous[POST_ART_KEEP-1:]:
        old.unlink()
    path = f'{POST_ART_DIR}/{filename}'
    moves = ' · '.join(f'{row["symbol"]} {signed(row["change_24h"])}' for row in items)
    return dict(path=path, url=PUBLIC_NEWS_INDEX.removesuffix('official-news.json')+path,
                media_type='image/png', sha256=digest, bytes=len(content), width=image.width, height=image.height,
                observation_ids=[row['observation_id'] for row in items],
                expires_at=min(row['expires_at'] for row in items),
                alt={'ja':f'24時間USD上昇率。{moves}。出典 Alternative.me',
                     'en':f'24h USD gainers. {moves}. Source: Alternative.me'})
