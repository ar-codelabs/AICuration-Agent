"""
sample_arts.json의 메타데이터(dominant_colors, style)를 기반으로
각 작품의 SVG 플레이스홀더 이미지를 생성합니다.
실제 이미지가 없을 때 웹UI에서 사용합니다.

Usage: python3 art-curation-ai/backend/batch/generate_art_images.py
"""
import json, os
from pathlib import Path

SAMPLE_DIR = Path(__file__).parent.parent.parent / "sample_data"
IMAGES_DIR = SAMPLE_DIR / "images"
IMAGES_DIR.mkdir(exist_ok=True)

arts = json.loads((SAMPLE_DIR / "sample_arts.json").read_text(encoding="utf-8"))


def make_svg(art: dict) -> str:
    meta = art["metadata"]
    colors = meta["visual"]["dominant_colors"]
    title = art["title"]
    style = meta["classification"]["style"]
    mood = meta["mood"]["primary"]
    c1, c2, c3 = colors[0], colors[1], colors[2]

    # 스타일별 패턴 선택
    if style in ("impressionism", "naturalism"):
        pattern = _impressionist_pattern(c1, c2, c3, title)
    elif style in ("abstract_expressionism", "geometric_abstraction", "digital_art"):
        pattern = _abstract_pattern(c1, c2, c3, title)
    elif style in ("fine_art_photography", "street_photography", "urban_photography",
                   "nature_photography", "landscape_photography"):
        pattern = _photo_pattern(c1, c2, c3, title)
    elif style == "pop_art":
        pattern = _popart_pattern(c1, c2, c3, title)
    elif style == "minimalism":
        pattern = _minimal_pattern(c1, c2, c3, title)
    else:
        pattern = _default_pattern(c1, c2, c3, title)

    return pattern


def _impressionist_pattern(c1, c2, c3, title):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300" viewBox="0 0 400 300">
  <defs>
    <filter id="blur"><feGaussianBlur stdDeviation="2"/></filter>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{c2}"/>
      <stop offset="60%" stop-color="{c1}"/>
      <stop offset="100%" stop-color="{c3}"/>
    </linearGradient>
  </defs>
  <rect width="400" height="300" fill="url(#sky)"/>
  <!-- 하늘 붓터치 -->
  <ellipse cx="80" cy="60" rx="60" ry="20" fill="{c2}" opacity="0.4" filter="url(#blur)"/>
  <ellipse cx="200" cy="40" rx="80" ry="25" fill="{c1}" opacity="0.3" filter="url(#blur)"/>
  <ellipse cx="320" cy="70" rx="50" ry="18" fill="{c3}" opacity="0.4" filter="url(#blur)"/>
  <!-- 땅 -->
  <rect x="0" y="200" width="400" height="100" fill="{c3}" opacity="0.7"/>
  <!-- 나무 실루엣 -->
  <ellipse cx="60" cy="190" rx="30" ry="40" fill="{c3}" opacity="0.8"/>
  <rect x="55" y="220" width="10" height="40" fill="{c3}" opacity="0.9"/>
  <ellipse cx="340" cy="185" rx="25" ry="35" fill="{c3}" opacity="0.7"/>
  <rect x="335" y="215" width="10" height="45" fill="{c3}" opacity="0.9"/>
  <!-- 붓터치 텍스처 -->
  <line x1="100" y1="210" x2="300" y2="215" stroke="{c1}" stroke-width="3" opacity="0.3"/>
  <line x1="80" y1="225" x2="320" y2="230" stroke="{c2}" stroke-width="2" opacity="0.2"/>
  <!-- 제목 -->
  <rect x="0" y="265" width="400" height="35" fill="rgba(0,0,0,0.45)"/>
  <text x="200" y="287" font-family="serif" font-size="14" fill="white" text-anchor="middle" font-style="italic">{title}</text>
</svg>"""


def _abstract_pattern(c1, c2, c3, title):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300" viewBox="0 0 400 300">
  <rect width="400" height="300" fill="#111"/>
  <!-- 기하학 도형들 -->
  <polygon points="200,30 350,200 50,200" fill="{c1}" opacity="0.7"/>
  <circle cx="280" cy="100" r="70" fill="{c2}" opacity="0.6"/>
  <rect x="30" y="80" width="120" height="120" fill="{c3}" opacity="0.5" transform="rotate(25,90,140)"/>
  <circle cx="120" cy="200" r="50" fill="{c1}" opacity="0.4"/>
  <polygon points="300,50 380,150 220,150" fill="{c3}" opacity="0.6"/>
  <!-- 선 -->
  <line x1="0" y1="150" x2="400" y2="150" stroke="{c2}" stroke-width="2" opacity="0.3"/>
  <line x1="200" y1="0" x2="200" y2="300" stroke="{c1}" stroke-width="2" opacity="0.3"/>
  <!-- 제목 -->
  <rect x="0" y="265" width="400" height="35" fill="rgba(0,0,0,0.6)"/>
  <text x="200" y="287" font-family="sans-serif" font-size="13" fill="white" text-anchor="middle" font-weight="bold">{title}</text>
</svg>"""


def _photo_pattern(c1, c2, c3, title):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="grad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{c2}"/>
      <stop offset="50%" stop-color="{c1}"/>
      <stop offset="100%" stop-color="{c3}"/>
    </linearGradient>
    <filter id="grain">
      <feTurbulence type="fractalNoise" baseFrequency="0.65" numOctaves="3" stitchTiles="stitch"/>
      <feColorMatrix type="saturate" values="0"/>
      <feBlend in="SourceGraphic" mode="multiply" result="blend"/>
    </filter>
  </defs>
  <rect width="400" height="300" fill="url(#grad)"/>
  <!-- 수평선 -->
  <line x1="0" y1="160" x2="400" y2="160" stroke="white" stroke-width="1" opacity="0.3"/>
  <!-- 빛 반사 -->
  <ellipse cx="200" cy="160" rx="150" ry="30" fill="white" opacity="0.08"/>
  <ellipse cx="200" cy="155" rx="60" ry="10" fill="white" opacity="0.15"/>
  <!-- 실루엣 -->
  <rect x="0" y="220" width="400" height="80" fill="{c3}" opacity="0.6"/>
  <!-- 제목 -->
  <rect x="0" y="265" width="400" height="35" fill="rgba(0,0,0,0.5)"/>
  <text x="200" y="287" font-family="sans-serif" font-size="13" fill="white" text-anchor="middle">{title}</text>
</svg>"""


def _popart_pattern(c1, c2, c3, title):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300" viewBox="0 0 400 300">
  <rect width="400" height="300" fill="{c1}"/>
  <!-- 하프톤 패턴 -->
  {''.join(f'<circle cx="{x}" cy="{y}" r="8" fill="{c2}" opacity="0.5"/>'
           for x in range(20, 400, 40) for y in range(20, 300, 40))}
  <!-- 굵은 윤곽선 도형 -->
  <circle cx="200" cy="140" r="90" fill="{c3}" stroke="black" stroke-width="4"/>
  <circle cx="200" cy="120" r="35" fill="{c1}" stroke="black" stroke-width="3"/>
  <!-- 팝아트 선 -->
  <line x1="0" y1="0" x2="400" y2="300" stroke="black" stroke-width="3" opacity="0.2"/>
  <line x1="400" y1="0" x2="0" y2="300" stroke="black" stroke-width="3" opacity="0.2"/>
  <!-- 제목 -->
  <rect x="0" y="265" width="400" height="35" fill="black"/>
  <text x="200" y="287" font-family="Impact,sans-serif" font-size="15" fill="{c2}" text-anchor="middle">{title}</text>
</svg>"""


def _minimal_pattern(c1, c2, c3, title):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="mist" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{c1}" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="{c2}" stop-opacity="0.6"/>
    </linearGradient>
  </defs>
  <rect width="400" height="300" fill="url(#mist)"/>
  <!-- 안개 레이어 -->
  <rect x="0" y="120" width="400" height="60" fill="white" opacity="0.15"/>
  <rect x="0" y="140" width="400" height="40" fill="white" opacity="0.1"/>
  <!-- 수평선 하나 -->
  <line x1="40" y1="160" x2="360" y2="160" stroke="{c3}" stroke-width="1" opacity="0.4"/>
  <!-- 제목 -->
  <rect x="0" y="265" width="400" height="35" fill="rgba(0,0,0,0.3)"/>
  <text x="200" y="287" font-family="serif" font-size="13" fill="white" text-anchor="middle" font-style="italic">{title}</text>
</svg>"""


def _default_pattern(c1, c2, c3, title):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{c1}"/>
      <stop offset="50%" stop-color="{c2}"/>
      <stop offset="100%" stop-color="{c3}"/>
    </linearGradient>
  </defs>
  <rect width="400" height="300" fill="url(#bg)"/>
  <circle cx="200" cy="130" r="80" fill="white" opacity="0.1"/>
  <rect x="0" y="265" width="400" height="35" fill="rgba(0,0,0,0.4)"/>
  <text x="200" y="287" font-family="serif" font-size="14" fill="white" text-anchor="middle">{title}</text>
</svg>"""


if __name__ == "__main__":
    for art in arts:
        svg = make_svg(art)
        out = IMAGES_DIR / f"{art['art_id']}.svg"
        out.write_text(svg, encoding="utf-8")
        print(f"  ✓ {art['art_id']} — {art['title']}")

    print(f"\n✅ {len(arts)}개 SVG 이미지 생성 완료 → {IMAGES_DIR}")
