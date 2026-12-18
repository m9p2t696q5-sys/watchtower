"""四个月热词云：42,762 条标题 → 2160×2880 词云海报。

白名单制：只统计「实体 / 话题」词表里的词（公司、产品、人物、技术概念、
社会议题），从根上杜绝泛词（"发生/设计/最近/上线/新品"之类）混入。

用法：
  python tools/retro/make_wordcloud.py
输出：
  tools/retro/out/wordcloud_4months.png
"""

import sys
from collections import Counter
from pathlib import Path

import jieba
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

jieba.setLogLevel(60)

# ---------------------------------------------------------------------------
# 白名单：别名 → 展示词（小写匹配）
# ---------------------------------------------------------------------------
TOPIC_ALIASES = {}


def _alias(display, *keys):
    for k in keys:
        TOPIC_ALIASES[k.lower()] = display


# AI / 算力 / 科技
_alias("AI", "AI", "ai", "人工智能")
_alias("大模型", "大模型", "模型")
_alias("智能体", "智能体", "Agent", "agent")
_alias("机器人", "机器人", "人形机器人")
_alias("具身智能", "具身智能")
_alias("算力", "算力")
_alias("芯片", "芯片")
_alias("显卡", "显卡")
_alias("开源", "开源")
_alias("自动驾驶", "自动驾驶", "智驾")
_alias("AI眼镜", "AI眼镜", "AI 眼镜", "眼镜")
_alias("折叠屏", "折叠屏", "折叠")
_alias("充电宝", "充电宝")
_alias("无人机", "无人机")
_alias("火箭", "火箭", "朱雀三号")
_alias("卫星", "卫星")
_alias("量子", "量子")
_alias("半导体", "半导体")
_alias("内存", "内存")
_alias("电池", "电池")
_alias("屏幕", "屏幕")
_alias("显示器", "显示器")
_alias("相机", "相机")
_alias("耳机", "耳机")
_alias("笔记本", "笔记本")
_alias("手机", "手机")
_alias("平板", "平板")
_alias("手表", "手表")
_alias("鸿蒙", "鸿蒙")
_alias("iOS", "iOS", "ios")
_alias("安卓", "安卓", "Android", "android")
_alias("Windows", "Windows", "windows")
_alias("Linux", "Linux", "linux")
_alias("MacBook", "MacBook", "macbook")
_alias("iPhone", "iPhone", "iphone")
_alias("iPad", "iPad", "ipad")
_alias("Siri", "Siri", "siri")
_alias("隐私", "隐私")
_alias("数据库", "数据库")
_alias("云计算", "云计算")
_alias("3D", "3D", "3d")
_alias("元宇宙", "元宇宙")
_alias("VR/AR", "VR", "AR", "XR")
_alias("软件", "软件")
_alias("硬件", "硬件")
_alias("互联网", "互联网")
_alias("程序员", "程序员")
_alias("Token", "Token", "token")
_alias("提示词", "提示词")
_alias("插件", "插件")

# 公司与产品
_alias("OpenAI", "OpenAI", "openai")
_alias("ChatGPT", "ChatGPT", "chatgpt")
_alias("GPT", "GPT", "gpt")
_alias("Claude", "Claude", "claude")
_alias("Anthropic", "Anthropic", "anthropic")
_alias("DeepSeek", "DeepSeek", "deepseek")
_alias("Gemini", "Gemini", "gemini")
_alias("Grok", "Grok", "grok")
_alias("豆包", "豆包")
_alias("千问", "千问")
_alias("元宝", "元宝")
_alias("Kimi", "Kimi", "kimi")
_alias("文心", "文心")
_alias("苹果", "苹果", "Apple", "apple")
_alias("华为", "华为")
_alias("小米", "小米")
_alias("荣耀", "荣耀")
_alias("OPPO", "OPPO", "oppo")
_alias("vivo", "vivo")
_alias("三星", "三星")
_alias("联想", "联想")
_alias("一加", "一加")
_alias("红米", "红米")
_alias("realme", "realme")
_alias("魅族", "魅族")
_alias("微软", "微软", "Microsoft", "microsoft")
_alias("谷歌", "谷歌", "Google", "google")
_alias("Meta", "Meta", "meta")
_alias("SpaceX", "SpaceX", "spacex")
_alias("特斯拉", "特斯拉")
_alias("马斯克", "马斯克")
_alias("黄仁勋", "黄仁勋")
_alias("英伟达", "英伟达")
_alias("库克", "库克")
_alias("雷军", "雷军")
_alias("比亚迪", "比亚迪")
_alias("问界", "问界")
_alias("理想", "理想")
_alias("蔚来", "蔚来")
_alias("小鹏", "小鹏")
_alias("宁德时代", "宁德时代")
_alias("台积电", "台积电")
_alias("高通", "高通")
_alias("联发科", "联发科")
_alias("AMD", "AMD", "amd")
_alias("英特尔", "英特尔", "Intel", "intel")
_alias("腾讯", "腾讯")
_alias("阿里", "阿里", "阿里巴巴")
_alias("字节", "字节", "字节跳动")
_alias("百度", "百度")
_alias("京东", "京东")
_alias("美团", "美团")
_alias("拼多多", "拼多多")
_alias("网易", "网易")
_alias("微博", "微博")
_alias("抖音", "抖音")
_alias("快手", "快手")
_alias("B站", "B站", "b站", "哔哩哔哩")
_alias("小红书", "小红书")
_alias("知乎", "知乎")
_alias("微信", "微信")
_alias("视频号", "视频号")
_alias("公众号", "公众号")

# 消费 / 文娱 / 汽车
_alias("汽车", "汽车")
_alias("新能源", "新能源")
_alias("电动车", "电动车", "电车")
_alias("SUV", "SUV", "suv")
_alias("车展", "车展")
_alias("纯电", "纯电")
_alias("混动", "混动")
_alias("油价", "油价")
_alias("游戏", "游戏")
_alias("黑神话", "黑神话")
_alias("原神", "原神")
_alias("王者荣耀", "王者荣耀")
_alias("英雄联盟", "英雄联盟")
_alias("电竞", "电竞")
_alias("短剧", "短剧")
_alias("电影", "电影")
_alias("综艺", "综艺")
_alias("电视剧", "电视剧")
_alias("音乐", "音乐")
_alias("演唱会", "演唱会")
_alias("动漫", "动漫")
_alias("二次元", "二次元")
_alias("影视", "影视")
_alias("票房", "票房")

# 体育
_alias("亚运会", "亚运会")
_alias("全运会", "全运会")
_alias("世界杯", "世界杯")
_alias("奥运会", "奥运会", "奥运")
_alias("国乒", "国乒")
_alias("国足", "国足")
_alias("中超", "中超")
_alias("NBA", "NBA", "nba")
_alias("CBA", "CBA", "cba")
_alias("欧冠", "欧冠")
_alias("英超", "英超")
_alias("总决赛", "总决赛")
_alias("郑钦文", "郑钦文")
_alias("孙颖莎", "孙颖莎")
_alias("王楚钦", "王楚钦")
_alias("全红婵", "全红婵")
_alias("樊振东", "樊振东")
_alias("詹姆斯", "詹姆斯")
_alias("库里", "库里")
_alias("梅西", "梅西")
_alias("C罗", "C罗")
_alias("BLG", "BLG", "blg")
_alias("TES", "TES", "tes")

# 社会 / 财经 / 国际
_alias("特朗普", "特朗普")
_alias("美国", "美国")
_alias("关税", "关税")
_alias("美联储", "美联储")
_alias("降息", "降息")
_alias("金价", "金价")
_alias("黄金", "黄金")
_alias("比特币", "比特币")
_alias("房价", "房价")
_alias("楼市", "楼市")
_alias("就业", "就业")
_alias("裁员", "裁员")
_alias("医保", "医保")
_alias("社保", "社保")
_alias("养老金", "养老金")
_alias("延迟退休", "延迟退休")
_alias("个税", "个税", "个人所得税")
_alias("消费税", "消费税")
_alias("双十一", "双十一")
_alias("国庆", "国庆")
_alias("中秋", "中秋")
_alias("春节", "春节")
_alias("台风", "台风")
_alias("地震", "地震")
_alias("高温", "高温")
_alias("寒潮", "寒潮")
_alias("高考", "高考")
_alias("考研", "考研")
_alias("考公", "考公")
_alias("诺贝尔", "诺贝尔")
_alias("欧盟", "欧盟")
_alias("日本", "日本")
_alias("韩国", "韩国")
_alias("俄乌", "俄乌")
_alias("以色列", "以色列")
_alias("中东", "中东")
_alias("医疗", "医疗")
_alias("教育", "教育")
_alias("房产", "房产")

# 只把「含中文」的实体词加入 jieba 词典（英文词不能加：ar/ai 这类会把 Harness 切碎）
for _w in set(TOPIC_ALIASES.values()) | set(TOPIC_ALIASES):
    if len(_w) >= 2 and any("\u4e00" <= ch <= "\u9fff" for ch in _w):
        jieba.add_word(_w)


def load_freq():
    entries, files = analyze.load_entries()
    freq = Counter()
    for e in entries:
        seen = set()
        for t in jieba.cut(e["title"]):
            disp = TOPIC_ALIASES.get(t.strip().lower())
            if disp:
                seen.add(disp)
        freq.update(seen)
    print(f"[info] 条目 {len(entries)} / 命中话题词 {len(freq)}")
    return freq, entries, files


def color_func(rank_map):
    """按词频排名上色：头部琥珀金、中段奶白、中后段亮蓝灰、尾部灰蓝。"""
    def _f(word, font_size, position, orientation, random_state=None, **kwargs):
        r = rank_map.get(word, 999)
        if r < 5:
            return AMBER
        if r < 16:
            return CREAM
        if r < 45:
            return TEXT
        return MUTED
    return _f


def main():
    freq, entries, files = load_freq()
    top = freq.most_common(160)
    rank_map = {w: i for i, (w, _) in enumerate(top)}
    print("[info] TOP15:", "、".join(f"{w}({c})" for w, c in top[:15]))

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
        max_font_size=420,
        margin=10,
        collocations=False,
        random_state=7,
        color_func=color_func(rank_map),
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
    d.line([(108, 322), (W - 108, 322)], fill=(36, 51, 79), width=3)

    # 底部信息
    d.line([(108, H - 150), (W - 108, H - 150)], fill=(36, 51, 79), width=3)
    d.text((108, H - 118), "瞭望塔 · AI 每日观察", font=f_foot, fill=MUTED)
    foot_right = "243 次快照 · 11 信源 · 仅统计实体/话题词"
    bbox = d.textbbox((0, 0), foot_right, font=f_foot)
    d.text((W - 108 - (bbox[2] - bbox[0]), H - 118), foot_right, font=f_foot, fill=MUTED)

    img.save(OUTFILE, optimize=True)
    kb = OUTFILE.stat().st_size // 1024
    print(f"[OK] {OUTFILE} ({W}x{H}, {kb} KB)")


if __name__ == "__main__":
    main()
