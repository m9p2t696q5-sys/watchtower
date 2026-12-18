"""Scheduled entry: actual Beijing clock, pre-generation dedupe, no late-night catch-up."""
import os
from datetime import datetime
from zoneinfo import ZoneInfo
from watchtower.utils import REPO_ROOT, load_env
from watchtower.bark_push import already_pushed, push
from watchtower.main import run
from watchtower.feed import collect_reports, build_feed


def due_slot(now):
    minute = now.hour * 60 + now.minute
    if 510 <= minute < 690:  # 08:30–11:30
        return 'morning'
    if 1200 <= minute < 1380:  # 20:00–23:00
        return 'evening'
    return None


def main():
    load_env()
    now = datetime.now(ZoneInfo('Asia/Shanghai'))
    date = now.strftime('%Y-%m-%d')
    slot = os.environ.get('DISPATCH_SLOT') if os.environ.get('MANUAL_RUN') == 'true' else due_slot(now)
    if slot not in ('morning', 'evening'):
        print(f'[schedule] {now.isoformat()} outside delivery window; skip')
        return
    if already_pushed(f'{date}-{slot}'):
        print(f'[schedule] {date}-{slot} already delivered; skip before LLM')
        return
    if run(date, slot=slot):
        raise SystemExit(1)
    path = REPO_ROOT / 'reports' / f'{date}-{slot}.md'
    text = path.read_text(encoding='utf-8')
    push(date, text, slot=slot)
    (REPO_ROOT / 'feed.xml').write_text(build_feed(collect_reports(REPO_ROOT / 'reports')), encoding='utf-8')


if __name__ == '__main__':
    main()
