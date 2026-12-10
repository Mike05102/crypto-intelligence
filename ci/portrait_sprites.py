"""Extract companion and background layers from the approved WebPs (OpenCV, Pillow, NumPy)."""
import csv
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np
from PIL import Image


OUTPUT = Path('web/art/portrait-jumps')


def annotations(name):
    return {symbol: values for line in Path('data', f'portrait-{name}.txt').read_text().splitlines()
            if line.strip() and not line.startswith('#') for symbol, *values in [line.split()]}


def polygon(values, width, height):
    if len(values) == 4 and ',' not in values[0]:
        left, top, right, bottom = map(float, values)
        coords = [(left, top), (right, top), (right, bottom), (left, bottom)]
    else:
        coords = [tuple(map(float, value.split(','))) for value in values]
    return np.array([(round(x * width / 100), round(y * height / 100)) for x, y in coords], np.int32)


def background(image):
    height, width = image.shape[:2]
    y, x = np.mgrid[-1:1:complex(0, height), -1:1:complex(0, width)]
    basis = np.stack((np.ones_like(x), x, y, x*x, x*y, y*y, y*y*y), axis=-1)
    # Fit the low-detail backdrop from pixels near the sides. Reject edge
    # objects and remaining details before fitting the final backdrop.
    sample = (np.abs(x) > .8) & (np.arange(width)[None, :] % 3 == 0)
    rgb = image[sample]
    design = basis[sample]
    selected = rgb.max(axis=1) < np.percentile(rgb.max(axis=1), 73)
    for _ in range(3):
        fit = np.linalg.lstsq(design[selected], rgb[selected], rcond=None)[0]
        errors = np.linalg.norm(rgb - design @ fit, axis=1)
        selected = errors <= max(7, np.percentile(errors, 65))
    return np.uint8(np.clip(basis @ fit, 0, 255))


def isolate(image, area, target):
    bg = background(image)
    delta = np.linalg.norm(image.astype(np.float32) - bg, axis=-1)
    mask = np.full(area.shape, cv2.GC_BGD, np.uint8)
    mask[area] = cv2.GC_PR_BGD
    mask[area & (delta > 12)] = cv2.GC_PR_FGD
    inner = cv2.distanceTransform(area.astype(np.uint8), cv2.DIST_L2, 5)
    confident = area & (inner > 2) & (delta >= max(28, np.percentile(delta[area], 71)))
    mask[confident] = cv2.GC_FGD
    cv2.grabCut(image, mask, None, None, None, 2, cv2.GC_INIT_WITH_MASK)
    object_mask = np.uint8((mask & 1) != 0)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    object_mask = cv2.morphologyEx(object_mask, cv2.MORPH_CLOSE, kernel)
    count, components, stats, centers = cv2.connectedComponentsWithStats(object_mask)
    if count < 2:
        raise ValueError('No companion silhouette')
    chosen = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
    # Retain separate elements near the animal, e.g. whiskers and plumage.
    largest = components == chosen
    distance = cv2.distanceTransform(np.uint8(~largest), cv2.DIST_L2, 5)
    search_radius = image.shape[1] * .028
    for label in range(1, count):
        region = components == label
        if (stats[label, cv2.CC_STAT_AREA] >= 10 and distance[region].min() < search_radius and
                np.linalg.norm(centers[label] - target) < image.shape[1] * .44):
            largest |= region
    if largest.sum() < .005 * area.size:
        raise ValueError('Missing substantial companion mask')
    return largest, bg


def layers(image, silhouette, bg):
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    removal = cv2.dilate(np.uint8(silhouette), kernel)
    yy, xx = removal.nonzero()
    left, top = max(0, xx.min() - 2), max(0, yy.min() - 2)
    right, bottom = min(image.shape[1], xx.max() + 3), min(image.shape[0], yy.max() + 3)
    region = np.s_[top:bottom, left:right]
    pet_alpha = cv2.GaussianBlur(np.uint8(silhouette) * 255, (3, 3), .48)
    ground_alpha = cv2.GaussianBlur(removal * 255, (3, 3), .58)
    # Extend existing adjacent colors a few pixels at the edge, then blend
    # toward the fitted backdrop over the interior of the exposed area.
    smaller = cv2.resize(image, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    small_mask = cv2.resize(removal, smaller.shape[1::-1], interpolation=cv2.INTER_NEAREST)
    repaired = cv2.resize(cv2.inpaint(smaller, small_mask, 3, cv2.INPAINT_NS), image.shape[1::-1])
    interior = np.clip(cv2.distanceTransform(removal, cv2.DIST_L2, 5) / 10, 0, 1)[..., None]
    plate = np.uint8(repaired * (1 - interior) + bg * interior)
    pet = np.dstack((image[region], pet_alpha[region]))
    ground = np.dstack((plate[region], ground_alpha[region]))
    top_silhouette = silhouette.nonzero()[0].min()
    # An animal that touches the top has room to return upward from a short dip.
    rise = min(round(image.shape[0] * .047), max(0, top_silhouette - 4))
    travel = -rise if rise >= image.shape[0] * .014 else round(image.shape[0] * .03)
    if travel > 0:
        travel = min(travel, image.shape[0] - 2 - silhouette.nonzero()[0].max())
    if abs(travel) < 2:
        raise ValueError('The companion has no room to hop')
    return np.hstack((ground, pet)), [int(v) for v in (left, top, right-left, bottom-top, travel)]


def eye_parameters(image, values):
    height, width = image.shape[:2]
    results = []
    for value in values:
        x, y, span = map(float, value.split(','))
        cx, cy, w = round(x*width/100), round(y*height/100), max(8, round(span*width/100))
        h = round(w * (.35 if height == width else .42))
        # Sample the adjoining skin rather than borrowing a different palette.
        upper = image[max(0,cy-h-2):max(1,cy-h//2),cx-w//4:cx+w//4].reshape(-1,3)
        lower = image[cy+h//2:cy+h+3,cx-w//4:cx+w//4].reshape(-1,3)
        tone = np.median(np.vstack((upper, lower)), axis=0).astype(int)
        skin = '#' + ''.join(f'{channel:02x}' for channel in tone)
        lash = '#' + ''.join(f'{round(channel*.40):02x}' for channel in tone)
        results.append((cx,cy,w,h,skin,lash))
    return results


def main():
    cv2.setNumThreads(1)
    cv2.setRNGSeed(1)
    eyes = annotations('eyes')
    companions = annotations('companions')
    rows = list(csv.DictReader(Path('data/character-production.csv').open()))
    code = ('import {regions} from "./data/portrait-motion-regions.mjs";'
            'process.stdout.write(JSON.stringify(regions));')
    prior = json.loads(subprocess.check_output(['node','--input-type=module','--eval',code]))
    assert set(eyes) == set(companions) == set(prior) == {row['symbol'] for row in rows}
    OUTPUT.mkdir(exist_ok=True)
    manifest = {}
    for row in rows:
        symbol, filename = row['symbol'], row['file']
        image = np.asarray(Image.open(Path('web/art', filename)).convert('RGB'))
        height,width = image.shape[:2]
        mask = np.zeros((height,width), np.uint8)
        cv2.fillPoly(mask,[polygon(companions[symbol],width,height)],1)
        x,y = prior[symbol][4:6]
        try:
            silhouette,bg = isolate(image, mask.astype(bool), np.array([width*x/100,height*y/100]))
            atlas, placement = layers(image,silhouette,bg)
        except (ValueError,cv2.error) as error:
            raise ValueError(f'{symbol}: {error}') from error
        target = OUTPUT / filename
        Image.fromarray(atlas).save(target,'WEBP',lossless=True,method=4)
        if target.stat().st_size > 280 * 1024:
            raise ValueError(f'{symbol} companion atlas exceeds its size budget')
        manifest[symbol] = [width,height,placement,eye_parameters(image,eyes[symbol])]
    entries = '\n'.join(f'  {json.dumps(symbol)}: {json.dumps(settings,separators=(",",":"))},'
                        for symbol,settings in manifest.items())
    Path('web/portrait-motion-layers.mjs').write_text(
        '// Generated by python -m ci.portrait_sprites from the original illustrations.\n'
        f'export const portraitLayers = {{\n{entries}\n}};\n',encoding='utf-8')


if __name__ == '__main__':
    main()
