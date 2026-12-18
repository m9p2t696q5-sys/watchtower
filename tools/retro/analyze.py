"""瞭望塔四个月数据复盘：量化分析 + 周报精华导出（供 LLM 综合）。

用法：
  python tools/retro/analyze.py
产出：
  tools/retro/out/summary.json     量化统计结果
  tools/retro/out/weekly_trends.md 17 份周报的趋势精华（喂 LLM 用）
"""

import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import jieba

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from watchtower.utils import REPO_ROOT  # noqa: E402

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)

# 需要保护的专有名词（避免被 jieba 切碎）
EXTRA_WORDS = [
    "宇树", "人形机器人", "机器人", "大模型", "智能体", "DeepSeek", "ChatGPT", "GPT",
    "Claude", "OpenAI", "Anthropic", "英伟达", "特斯拉", "马斯克", "苹果", "华为",
    "小米", "微信", "抖音", "B站", "小红书", "黑神话", "复联", "金价", "黄金",
    "台风", "考研", "高考", "房价", "就业", "裁员", "双十一", "充电宝", "特朗普",
    "美联储", "诺贝尔", "新能源", "自动驾驶", "AI眼镜", "芯片", "算力", "显卡",
    "比亚迪", "问界", "蔚来", "理想汽车", "朱雀三号", "火箭", "SpaceX", "国乒",
    "世界杯", "亚运会", "高考作文", "个人所得税", "房地产", "医保", "社保", "养老金",
    "延迟退休", "免签", "旅游", "黄金周", "春节", "国庆", "羽绒服", "减肥", "糖尿病",
]
for w in EXTRA_WORDS:
    jieba.add_word(w)

STOP = set("""
如何看待 为什么 什么 怎么 如何 哪些 哪个 是否 有没有 能不能 会不会 可以 可能 应该
今天 今日 网友 的热议 热议 回应 宣布 发布 表示 称 中国 美国 日本 韩国 全球 世界
一个 一种 已经 现在 目前 今年 明年 去年 最新 官方 记者 消息 报道 视频 热搜 热榜
问题 讨论 解答 解释 原因 影响 意味着 意味着什么 是什么 有哪些 怎么办 为什么说
这个 那个 这样 那样 我们 他们 自己 时候 时间 一部 一次 两个 很多 更多 非常
真的 感觉 网友热议 冲上热搜 引发热议 引发 话题 今日热榜 知乎 热榜 抖音 微博
第一 第二 第三 第四 第五 第六 第七 第八 第九 第十 回答 提问 如何评价 如何看待
早报 晚报 极客 知道 看待 评价 推出 正式 支持 上市 系列 时代 万元 记得 我们
in the of to and for on with is at by from new app vs how why what you your
it this that an as are be or will can has have was were not more than also its
""".split())

# 话题阵营（用子串匹配统计每月标题覆盖率，不依赖分词）
TOPIC_GROUPS = {
    "AI/大模型/算力": ["AI", "人工智能", "大模型", "智能体", "Agent", "DeepSeek", "OpenAI",
                    "ChatGPT", "GPT", "Claude", "Anthropic", "英伟达", "黄仁勋", "芯片",
                    "算力", "机器人", "宇树", "具身智能", "Seedance", "Gemini"],
    "消费电子/硬件": ["苹果", "iPhone", "华为", "小米", "手机", "发布会", "折叠", "MacBook",
                   "平板", "手表", "耳机", "鸿蒙", "安卓", "realme", "OPPO", "vivo"],
    "汽车/出行": ["汽车", "特斯拉", "比亚迪", "问界", "蔚来", "理想汽车", "智驾", "自动驾驶",
               "车展", "新能源", "电动车", "车型", "SUV", "FSD"],
    "游戏/娱乐": ["游戏", "原神", "王者荣耀", "黑神话", "复联", "电影", "演唱会", "综艺",
               "豆瓣", "票房", "动漫", "电竞", "KPL", "主播", "明星"],
    "体育/赛事": ["比赛", "夺冠", "国乒", "世界杯", "亚运会", "冠军", "球队", "球员",
               "赛季", "联赛", "NBA", "CBA", "奥运", "世锦赛", "欧冠"],
    "社会/民生": ["房价", "就业", "裁员", "医保", "社保", "养老金", "延迟退休", "考研",
               "高考", "开学", "中秋", "国庆", "春节", "台风", "天气", "消费", "税",
               "工资", "买房", "租房", "公积金", "教育", "医疗", "法院", "警方"],
    "国际/地缘": ["特朗普", "美国", "日本", "韩国", "欧盟", "以色列", "俄乌", "中东",
               "关税", "外交", "总统", "首相", "袭击", "战争", "制裁"],
    "财经/市场": ["金价", "黄金", "股价", "融资", "财报", "人民币", "汇率", "美联储",
               "比特币", "IPO", "市值", "A股", "港股", "美股", "经济"],
}


def load_entries():
    """读取所有日数据文件，返回条目列表与文件清单。"""
    entries = []
    files = sorted(p for p in (REPO_ROOT / "data").glob("*.json")
                   if re.search(r"\d{4}-\d{2}-\d{2}", p.name))
    for f in files:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        date = d.get("date") or f.name[:10]
        slot = d.get("slot", "")
        for r in d.get("results", []):
            src = r["source"]
            res = r["result"]
            for it in (res.get("items") or []):
                entries.append({
                    "date": date,
                    "month": date[:7],
                    "slot": slot,
                    "source": src["id"],
                    "source_name": src["name"],
                    "title": it.get("title") or "",
                })
    return entries, files


def tokenize(title):
    """标题分词 + 过滤停用词，返回 token 列表。"""
    toks = []
    for t in jieba.cut(title):
        t = t.strip()
        if len(t) < 2:
            continue
        if re.fullmatch(r"[\d.%]+", t):
            continue
        if t in STOP:
            continue
        toks.append(t)
    return toks


def main():
    entries, files = load_entries()
    months = sorted({e["month"] for e in entries})
    print(f"[1] 载入 {len(files)} 个文件 / {len(entries)} 条条目 / {len(months)} 个月")

    # ---------------- 月度量 ----------------
    month_counts = Counter(e["month"] for e in entries)
    runs_by_month = Counter()
    for p in files:
        runs_by_month[p.name[:7]] += 1
    print("    每月条目:", dict(month_counts))
    print("    每月运行:", dict(sorted(runs_by_month.items())))

    # ---------------- 关键词按月频 ----------------
    token_month = defaultdict(Counter)   # month -> Counter(term)
    term_days = defaultdict(set)         # term -> set(date)
    term_months = defaultdict(set)
    token_total = Counter()
    for e in entries:
        seen = set()
        for t in tokenize(e["title"]):
            seen.add(t)
        for t in seen:
            token_month[e["month"]][t] += 1
            token_total[t] += 1
            term_days[t].add(e["date"])
            term_months[t].add(e["month"])

    top_by_month = {}
    for m in months:
        top_by_month[m] = token_month[m].most_common(18)

    # ---------------- 上升 / 下降词（后半 vs 前半，按条目数归一化） ----------------
    early_months = months[:2]
    late_months = months[-2:]
    early_n = sum(month_counts[m] for m in early_months) or 1
    late_n = sum(month_counts[m] for m in late_months) or 1

    def norm(counter, months_, n):
        agg = Counter()
        for m in months_:
            agg.update(token_month[m])
        return {t: v / n * 1000 for t, v in agg.items()}

    early_rate = norm(token_month, early_months, early_n)
    late_rate = norm(token_month, late_months, late_n)
    delta = []
    for t in set(early_rate) | set(late_rate):
        er, lr = early_rate.get(t, 0), late_rate.get(t, 0)
        if max(er, lr) < 0.8:   # 太小的词不参与排名
            continue
        delta.append({
            "term": t,
            "early": round(er, 2),
            "late": round(lr, 2),
            "delta": round(lr - er, 2),
            "ratio": round((lr + 0.1) / (er + 0.1), 2),
        })
    rising = sorted(delta, key=lambda x: x["delta"], reverse=True)[:20]
    falling = sorted(delta, key=lambda x: x["delta"])[:20]

    # ---------------- 长青词（跨天覆盖） ----------------
    persistent = sorted(
        ({"term": t, "days": len(term_days[t]), "count": token_total[t],
          "months": len(term_months[t])}
         for t in token_total if token_total[t] >= 20),
        key=lambda x: x["days"], reverse=True,
    )[:25]

    # ---------------- 信源健康 ----------------
    health = defaultdict(lambda: defaultdict(lambda: {"ok": 0, "fail": 0}))
    fail_first = {}
    for f in files:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        month = (d.get("date") or f.name[:10])[:7]
        for r in d.get("results", []):
            sid = r["source"]["id"]
            ok = bool(r["result"].get("ok"))
            health[sid][month]["ok" if ok else "fail"] += 1
            if not ok and sid not in fail_first:
                fail_first[sid] = (d.get("date") or f.name[:10], r["result"].get("error", "")[:80])

    source_health = {}
    for sid, months_h in health.items():
        source_health[sid] = {
            "months": {m: months_h[m] for m in months},
            "first_fail": fail_first.get(sid),
        }
    print("[2] 量化分析完成")

    # ---------------- 话题阵营覆盖率 ----------------
    group_month = defaultdict(Counter)
    for e in entries:
        low = e["title"].lower()
        for g, kws in TOPIC_GROUPS.items():
            if any(k.lower() in low for k in kws):
                group_month[g][e["month"]] += 1
    group_share = {
        g: {m: round(group_month[g][m] / (month_counts[m] or 1) * 100, 1) for m in months}
        for g in TOPIC_GROUPS
    }

    summary = {
        "meta": {
            "files": len(files),
            "entries": len(entries),
            "date_first": entries[0]["date"] if entries else "",
            "date_last": entries[-1]["date"] if entries else "",
            "months": months,
            "month_entries": dict(month_counts),
            "month_runs": dict(sorted(runs_by_month.items())),
        },
        "top_terms_by_month": top_by_month,
        "rising": rising,
        "falling": falling,
        "persistent": persistent,
        "source_health": source_health,
        "group_share": group_share,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------------- 打印摘要 ----------------
    print("\n=== 各月 TOP10 关键词 ===")
    for m in months:
        tops = "、".join(f"{t}({c})" for t, c in top_by_month[m][:10])
        print(f"{m}: {tops}")

    print("\n=== 上升最快词 ===")
    print("、".join(f"{x['term']}(+{x['delta']})" for x in rising[:15]))
    print("\n=== 下降最快词 ===")
    print("、".join(f"{x['term']}({x['delta']})" for x in falling[:15]))

    print("\n=== 长青词（跨天覆盖） ===")
    for x in persistent[:20]:
        print(f"{x['term']}: {x['days']}天 / {x['count']}次 / {x['months']}个月")

    print("\n=== 话题阵营覆盖率(%) ===")
    header = "阵营".ljust(12) + "".join(m[5:] + "月".ljust(4) for m in months)
    print(header)
    for g, shares in group_share.items():
        print(g.ljust(12) + "".join(f"{shares[m]:<6}" for m in months))

    print("\n=== 信源健康（失败数） ===")
    for sid, info in source_health.items():
        outs = {m: f"ok{months_h['ok']}/fail{months_h['fail']}"
                for m, months_h in info["months"].items() if months_h["fail"] > 0}
        print(f"{sid}: {outs or '全月正常'}" + (f" | 首次失败: {info['first_fail'][0]} {info['first_fail'][1]}" if info["first_fail"] else ""))

    # ---------------- 周报精华导出（喂 LLM） ----------------
    parts = []
    weekly_files = sorted((REPO_ROOT / "reports").glob("*-weekly.md"))
    for p in weekly_files:
        text = p.read_text(encoding="utf-8")

        def sec(name):
            mm = re.search(rf"^##\s*{re.escape(name)}\s*\n(.*?)(?=^##\s|\Z)", text, re.S | re.M)
            return mm.group(1).strip() if mm else ""

        core = sec("本周核心趋势")
        summary_sec = sec("本周社会观察小结")
        if core or summary_sec:
            parts.append(f"### {p.stem}\n{core[:900]}\n{('【小结】' + summary_sec[:400]) if summary_sec else ''}")
    (OUT / "weekly_trends.md").write_text("\n\n".join(parts), encoding="utf-8")
    print(f"\n[3] 周报精华已导出: {len(weekly_files)} 份周报 -> out/weekly_trends.md ({len(''.join(parts))} 字)")


if __name__ == "__main__":
    main()
