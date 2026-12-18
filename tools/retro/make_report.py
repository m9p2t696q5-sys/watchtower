"""生成《瞭望塔四个月回望》报告：量化统计（代码） + 阶段叙事（DeepSeek）。

用法：
  python tools/retro/make_report.py
输出：
  reports/retrospective-2026-08-19_to_2026-12-18.md
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import requests  # noqa: E402

from watchtower.utils import REPO_ROOT, load_env  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
REPORT = REPO_ROOT / "reports" / "retrospective-2026-08-19_to_2026-12-18.md"

SYSTEM = """你是一位社会观察者兼数据分析师。下面给你一份「瞭望塔」系统四个月（2026-08-19 ~ 2026-12-18）的周报精华摘录，以及一些量化统计。

请写这份长时段复盘的核心叙事部分，读者是系统作者。用中文 Markdown 输出，不要开场白，不要结尾客套，只输出以下四节：

## 四个月的阶段划分
把这段时间分成 4 个阶段（给出日期区间和阶段名），每个阶段 2~3 句话，说清该阶段的主旋律和转折点。

## 贯穿四个月的主线
4~6 条主线，每条 2~3 句话：这条主线在四个月里怎么演变、有哪些具体事件佐证。优先选在材料中反复出现的。

## 值得回味的信号
挑 3~5 个早期出现、后来被验证、发展或反转的具体事件/趋势，每条说明「当时怎么看 → 后来怎么样了」。

## 这套数据库的启示
2~3 条方法论层面的观察：连续记录高频热点，能看见哪些平时看不见的东西。

硬性要求：
1. 只基于给定材料，不编造材料中没有的具体事件或数字。
2. 措辞克制、观察者口吻，不煽情、不给投资建议。
3. 事件名称尽量用材料中的原文表述。
"""


def build_stats_text(s):
    meta = s["meta"]
    lines = []
    lines.append("【量化统计】")
    lines.append(f"时间范围：{meta['date_first']} ~ {meta['date_last']}，"
                 f"{meta['files']} 次运行快照，{meta['entries']} 条原始热榜条目")
    lines.append("每月条目数：" + "，".join(f"{m}={v}" for m, v in meta["month_entries"].items()))
    lines.append("\n各月 TOP10 关键词：")
    for m in meta["months"]:
        tops = "、".join(f"{t}({c})" for t, c in s["top_terms_by_month"][m][:10])
        lines.append(f"- {m}: {tops}")
    lines.append("\n话题阵营覆盖率(%)：")
    for g, shares in s["group_share"].items():
        lines.append(f"- {g}: " + "，".join(f"{m[5:]}月 {shares[m]}%" for m in meta["months"]))
    lines.append("\n相比前两个月，后两个月上升最快的词：" +
                 "、".join(x["term"] for x in s["rising"][:12]))
    lines.append("下降最快的词：" + "、".join(x["term"] for x in s["falling"][:12]))
    lines.append("\n跨天长青词（出现在标题中的天数）：" +
                 "、".join(f"{x['term']}({x['days']}天)" for x in s["persistent"][:12]))
    return "\n".join(lines)


def main():
    load_env()
    key = os.environ.get("DEEPSEEK_API_KEY", "")
    if not key:
        print("[error] 未配置 DEEPSEEK_API_KEY", file=sys.stderr)
        sys.exit(1)

    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    weekly = (OUT / "weekly_trends.md").read_text(encoding="utf-8")

    user_prompt = (
        build_stats_text(summary)
        + "\n\n【周报趋势精华（按时间顺序）】\n"
        + weekly
    )

    print(f"[info] 调用 DeepSeek 生成叙事（输入 {len(user_prompt)} 字）...")
    r = requests.post(
        "https://api.deepseek.com/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": "deepseek-chat",
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.3,
            "max_tokens": 3000,
        },
        timeout=300,
    )
    r.raise_for_status()
    narrative = r.json()["choices"][0]["message"]["content"].strip()

    # 组装完整报告（量化部分由代码生成）
    meta = summary["meta"]
    months = meta["months"]
    L = []
    L.append("# 瞭望塔 · 四个月回望（2026-08-19 → 2026-12-18）")
    L.append("")
    L.append("> 数据来源：瞭望塔每日自动抓取的 11 个平台热榜 · 本文为阶段复盘，不是资讯汇总")
    L.append("")
    L.append("## 数据盘点")
    L.append("")
    L.append("| 指标 | 数值 |")
    L.append("| --- | --- |")
    L.append(f"| 时间跨度 | {meta['date_first']} ~ {meta['date_last']}（约 4 个月） |")
    L.append(f"| 运行快照 | {meta['files']} 次（每天早晚各一次） |")
    L.append(f"| 原始热榜条目 | {meta['entries']:,} 条 |")
    L.append("| 信源 | 11 个平台（知乎/抖音/B站×2/爱范儿/极客公园/少数派/IT之家/V2EX/HN/GitHub） |")
    L.append("| 每月运行次数 | " + "，".join(f"{m[5:]}月 {meta['month_runs'][m]} 次" for m in months) + " |")
    L.append("")
    L.append(narrative)
    L.append("")
    L.append("## 量化附录")
    L.append("")
    L.append("### 各月关键词 TOP10")
    L.append("")
    for m in months:
        tops = "、".join(f"{t}({c})" for t, c in summary["top_terms_by_month"][m][:10])
        L.append(f"- **{m}**：{tops}")
    L.append("")
    L.append("### 话题阵营覆盖率（标题命中率）")
    L.append("")
    L.append("| 阵营 | " + " | ".join(f"{m[5:]}月" for m in months) + " |")
    L.append("| --- | " + " | ".join("---" for _ in months) + " |")
    for g, shares in summary["group_share"].items():
        L.append(f"| {g} | " + " | ".join(f"{shares[m]}%" for m in months) + " |")
    L.append("")
    L.append("> 覆盖率 = 该月标题中含该阵营关键词的条目数 ÷ 该月总条目数，可横向比较各月注意力分配，"
             "但关键词表是人工设定的，仅供趋势参考。")
    L.append("")
    L.append("### 上升 / 下降最快的词（后两月 vs 前两月，按条目数归一化）")
    L.append("")
    L.append("- **上升**：" + "、".join(f"{x['term']}(+{x['delta']})" for x in summary["rising"][:15]))
    L.append("- **下降**：" + "、".join(f"{x['term']}({x['delta']})" for x in summary["falling"][:15]))
    L.append("")
    L.append("### 跨天长青词（出现在多少天的标题里）")
    L.append("")
    L.append("| 词 | 天数 | 出现次数 |")
    L.append("| --- | --- | --- |")
    for x in summary["persistent"][:15]:
        L.append(f"| {x['term']} | {x['days']} 天 | {x['count']} 次 |")
    L.append("")
    L.append("### 信源健康")
    L.append("")
    L.append("| 信源 | 首次失败 | 失败次数 |")
    L.append("| --- | --- | --- |")
    for sid, info in summary["source_health"].items():
        fails = sum(v["fail"] for v in info["months"].values())
        first = info["first_fail"]
        L.append(f"| {sid} | {first[0] if first else '—'} | {fails} |")
    L.append("")

    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"[OK] 报告已生成: {REPORT.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
