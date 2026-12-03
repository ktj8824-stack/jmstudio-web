"""검수에서 틀린 곳에 번호 붙은 빨간 네모를 그린 그림을 만든다.

사용: python3 mark.py 원본.png 결과.png '[{"n":1,"box":[540,600,680,720]},{"n":3,"box":[100,80,260,240]}]'
box는 이미지 가로·세로를 각각 0~1000으로 본 [왼쪽, 위, 오른쪽, 아래].
"""
import json
import sys

from PIL import Image, ImageDraw, ImageFont


def mark(src, dst, items):
    im = Image.open(src).convert('RGB')
    W, H = im.size
    d = ImageDraw.Draw(im)
    lw = max(3, int(min(W, H) * 0.006))
    size = max(18, int(min(W, H) * 0.035))
    try:
        font = ImageFont.truetype('DejaVuSans-Bold.ttf', size)
    except Exception:
        font = ImageFont.load_default()
    for it in items:
        b = it.get('box')
        if not b or len(b) != 4:
            continue
        x0, y0, x1, y1 = [float(v) for v in b]
        if max(x0, y0, x1, y1) <= 1.5:  # 0~1 비율로 온 경우
            x0, y0, x1, y1 = x0 * 1000, y0 * 1000, x1 * 1000, y1 * 1000
        x0, x1 = sorted((x0 / 1000 * W, x1 / 1000 * W))
        y0, y1 = sorted((y0 / 1000 * H, y1 / 1000 * H))
        d.rectangle([x0, y0, x1, y1], outline=(255, 59, 48), width=lw)
        label = str(it.get('n', '?'))
        tw = d.textlength(label, font=font)
        bx, by = x0, max(0, y0 - size - 8)
        d.rectangle([bx, by, bx + tw + 12, by + size + 8], fill=(255, 59, 48))
        d.text((bx + 6, by + 3), label, fill=(255, 255, 255), font=font)
    im.save(dst)


if __name__ == '__main__':
    mark(sys.argv[1], sys.argv[2], json.loads(sys.argv[3]))
