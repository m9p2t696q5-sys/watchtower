"""四个月热词云：42,762 条标题 → 1080×1440（@2x）词云海报。

用法：
  python tools/retro/wordcloud.py
输出：
  tools/retro/out/wordcloud_4months.png
"""

import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from wordcloud import WordCloud

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze  # noqa: E402

OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
OUTFILE = OUT / "wordcloud_4months.png"

FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"

BG = (11, 18, 32)
AMBER = (245, 185, 66)
CREAM = (255, 217, 138)
TEXT = (233, 238, 248)
MUTED = (143, 163, 192)

# 海报尺寸（@2x）
W, H = 2160, 2880
TOP_RESERVE = 430     # 顶部标题区
BOTTOM_RESERVE = 210  # 底部信息区

# 额外过滤的词（无实义 / 高频泛词）
EXTRA_STOP = {
    "开始", "值得", "为何", "怎样", "没有", "公司", "体验", "支持", "正式", "推出",
    "上市", "不少", "成为", "需要", "之后", "以来", "此前", "首次", "第一", "第二",
    "这个", "那个", "我们", "你们", "可以", "能够", "进行", "通过", "关于", "以及",
    "发现", "认为", "由于", "因为", "所以", "但是", "如果", "虽然", "并且", "或者",
}


def load_freq():
    entries, files = analyze.load_entries()
    freq = Counter()
    for e in entries:
        seen = {t for t in analyze.tokenize(e["title"]) if t not in EXTRA_STOP}
        freq.update(seen)
    # 丢弃过于稀疏的词
    freq = Counter({w: c for w, c in freq.items() if c >= 3})
    print(f"[info] 条目 {len(entries)} / 不同词 {len(freq)}")
    return freq, entries, files


def color_func(rank_map, sizes):
    """按词频排名上色：头部琥珀金、中段奶白、尾部冷灰蓝。"""
    def _f(word, font_size, position, orientation, random_state=None, **kwargs):
        r = rank_map.get(word, 999)
        if r < 4:
            return AMBER
        if r < 14:
            return CREAM
        if r < 40:
            return TEXT
        return MUTED
    return _f


def main():
    freq, entries, files = load_freq()
    top = freq.most_common(160)
    rank_map = {w: i for i, (w, _) in enumerate(top)}
    print("[info] TOP10:", "、".join(f"{w}({c})" for w, c in top[:10]))

    # 遮罩：0 = 可排字；255 = 留白区（顶部标题、底部信息）
    mask = np.zeros((H, W), dtype=np.uint8)
    mask[:TOP_RESERVE, :] = 255
    mask[H - BOTTOM_RESERVE:, :] = 255

    wc = WordCloud(
        font_path=FONT_BOLD,
        width=W,
        height=H,
        mask=mask,
        background_color=BG,
        max_words=160,
        prefer_horizontal=0.92,
        relative_scaling=0.5,
        min_font_size=20,
        max_font_size=400,
        margin=10,
        collocations=False,
        random_state=7,
        color_func=color_func(rank_map, None),
    )
    wc.generate_from_frequencies(dict(top))
    img = wc.to_image().convert("RGB")

    # 标题区
    d = ImageDraw.Draw(img)
    f_title = ImageFont.truetype(FONT_BOLD, 118)
    f_sub = ImageFont.truetype(FONT_REG, 40)
    f_foot = ImageFont.truetype(FONT_REG, 30)
    d.text((104, 96), "瞭望塔 · 四个月热词云", font=f_title, fill=TEXT)
    d.text((108, 248), "2026-08-19 → 2026-12-18 ｜ 11 个平台 ｜ 42,762 条热榜标题", font=f_sub, fill=AMBER)
    # 细装饰线
    d.line([(108, 322), (W - 108, 322)], fill=(36, 51, 79), width=3)

    # 底部信息
    d.line([(108, H - 150), (W - 108, H - 150)], fill=(36, 51, 79), width=3)
    d.text((108, H - 118), "瞭望塔 · AI 每日观察", font=f_foot, fill=MUTED)
    foot_right = "243 次快照 · 11 信源 · 词频 = 标题出现次数"
    bbox = d.textbbox((0, 0), foot_right, font=f_foot)
    d.text((W - 108 - (bbox[2] - bbox[0]), H - 118), foot_right, font=f_foot, fill=MUTED)

    img.save(OUTFILE, optimize=True)
    kb = OUTFILE.stat().st_size // 1024
    print(f"[OK] {OUTFILE} ({W}x{H}, {kb} KB)")


if __name__ == "__main__":
    main()
