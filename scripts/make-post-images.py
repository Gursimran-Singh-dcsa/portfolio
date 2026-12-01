"""Main images (1200x630) for blog posts that don't use a chart: real screenshots in device frames, plus a results card.

Usage:  python3 scripts/make-post-images.py
Needs:  pip install pillow
Output: public/blog/covers/<slug>.png  (card image AND social-share image)
"""
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, S = 1200, 630, 2
NAVY, PRIMARY, SKY, SOFT = (11, 31, 58), (0, 76, 223), (110, 162, 255), (241, 245, 251)
OUT = "public/blog/covers/"


def font(size, bold=True):
    return ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", size * S, index=1 if bold else 0)


def backdrop():
    img = Image.new("RGB", (W * S, H * S), SOFT)
    d = ImageDraw.Draw(img)
    for y in range(H * S):  # soft blue wash, light at the top
        t = y / (H * S - 1)
        d.line([(0, y), (W * S, y)], fill=tuple(int(a * (1 - t * 0.55) + b * t * 0.55) for a, b in zip((214, 228, 252), SOFT)))
    return img


def shadow(img, box, radius):
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([box[0], box[1] + 14 * S, box[2], box[3] + 14 * S], radius, fill=(11, 31, 58, 70))
    sh = sh.filter(ImageFilter.GaussianBlur(18 * S))
    img.paste(sh, (0, 0), sh)


def framed(img, shot, x, y, w, chrome, radius):
    """Paste `shot` scaled to width w at (x, y) in a rounded frame that bleeds off the bottom edge."""
    x, y, w = x * S, y * S, w * S
    s = shot.convert("RGB").resize((w, round(shot.height * w / shot.width)), Image.LANCZOS)
    bar = chrome * S
    box = (x, y, x + w, H * S + 40 * S)
    shadow(img, box, radius * S)
    layer = Image.new("RGB", (w, box[3] - box[1]), NAVY)
    d = ImageDraw.Draw(layer)
    if chrome:
        for i, c in enumerate([(248, 113, 113), (250, 204, 21), (74, 222, 128)]):
            d.ellipse([14 * S + i * 18 * S, bar // 2 - 4 * S, 22 * S + i * 18 * S, bar // 2 + 4 * S], fill=c)
    layer.paste(s, (0, bar))
    m = Image.new("L", layer.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, layer.width, layer.height], radius * S, fill=255)
    img.paste(layer, (x, y), m)


def devices(slug, desk, mob):
    img = backdrop()
    framed(img, Image.open(desk), 105, 62, 760, 30, 14)
    framed(img, Image.open(mob), 835, 150, 236, 0, 26)
    img.resize((W, H), Image.LANCZOS).save(OUT + slug + ".png", optimize=True)


def stat_card(slug):
    img = backdrop()
    d = ImageDraw.Draw(img)
    d.text((80 * S, 70 * S), "Unit test coverage", font=font(30), fill=NAVY)
    d.text((80 * S, 112 * S), "After AI-assisted testing of a React app", font=font(22, False), fill=(100, 116, 139))
    tiles = [("Statements", "92.5%"), ("Branches", "85.4%"), ("Functions", "92.3%"), ("Lines", "95.5%")]
    tw, gap = 252, 16
    for i, (a, b) in enumerate(tiles):
        x = 80 + i * (tw + gap)
        box = (x * S, 170 * S, (x + tw) * S, 370 * S)
        shadow(img, box, 20 * S)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle(box, 20 * S, fill=NAVY)
        d.text(((x + 24) * S, 205 * S), a, font=font(22, False), fill=(170, 186, 214))
        d.text(((x + 24) * S, 262 * S), b, font=font(62), fill=SKY)
    d = ImageDraw.Draw(img)
    for i, (n, label) in enumerate([("1,676", "tests"), ("98", "test files"), ("0", "real API calls"), ("0", "app source changes")]):
        x = 80 + i * 266
        d.text((x * S, 440 * S), n, font=font(54), fill=PRIMARY)
        d.text((x * S, 512 * S), label, font=font(22, False), fill=NAVY)
    d.rounded_rectangle((80 * S, 566 * S, 1120 * S, 570 * S), 2 * S, fill=(200, 214, 240))
    img.resize((W, H), Image.LANCZOS).save(OUT + slug + ".png", optimize=True)


def crop_diagram(slug, src):
    im = Image.open(src).convert("RGB")
    t = (im.height - H) // 2
    im.crop((0, t, W, t + H)).save(OUT + slug + ".png", optimize=True)


if __name__ == "__main__":
    P = "public/projects/"
    devices("building-gadgetsimplify-with-claude-code", P + "gadgetsimplify-desktop.jpg", P + "gadgetsimplify-mobile.jpg")
    devices("hamilton-furniture-movers-seo-case-study", P + "movemate-desktop.jpg", P + "movemate-mobile.jpg")
    devices("google-adsense-rejected-thin-content-eeat-lessons", P + "pharmacistnotes-desktop.jpg", P + "pharmacistnotes-mobile.jpg")
    devices("instagram-style-likes-static-site-firebase", "public/blog/images/instagram-likes-gallery.jpg", "public/blog/images/instagram-likes-post-mobile.jpg")
    stat_card("unit-testing-react-app-with-ai-claude-code")
    crop_diagram("reduce-aws-kubernetes-cost-2400-to-800", "public/blog/images/aws-before-after.png")
    print("ok")
