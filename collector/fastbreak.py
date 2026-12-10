"""Collect the public NBA Classic schedule; never turn a failed request into zero."""
import json
import time
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from collector.scan import START, EST, atomic_json, build_dataset

API = 'https://nbatopshot.com/api/atlas/public/atlas.v1.GameEngineService/'
SOURCE = 'https://nbatopshot.com/fastbreak?tab=stats'


def request(method, body):
    for attempt in range(3):
        try:
            result = subprocess.run(['curl', '--fail', '--silent', '--show-error', '--max-time', '30',
                                     API + method, '-H', 'Content-Type: application/json',
                                     '--data-binary', json.dumps(body)], check=True, capture_output=True, text=True)
            return json.loads(result.stdout)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def search(method, key, **filters):
    rows = []
    offset = 0
    while True:
        result = request(method, {'product': 'nba', 'limit': '100', 'offset': str(offset), **filters})
        page = result[key]
        pagination = result['pagination']
        rows.extend(page)
        if not pagination['hasMore']:
            if len(rows) != int(pagination['totalCount']):
                raise ValueError('Incomplete Fastbreak pagination')
            return rows
        if not page:
            raise ValueError('Empty Fastbreak page with more results')
        offset += len(page)


def daily_counts(runs, contests, start, end):
    classic = {r['id'] for r in runs if r['league'] == 'nba' and r['mode'] == 'RUN_MODE_CLASSIC'}
    if not classic:
        raise ValueError('No NBA Classic runs returned; refusing to infer off days')
    by_day = {}
    seen = set()
    for c in contests:
        if c['runId'] not in classic or c['league'] != 'nba':
            continue
        if c['id'] in seen:
            raise ValueError('Duplicate Fastbreak contest')
        seen.add(c['id'])
        day = datetime.fromisoformat(c['locksAt'].replace('Z', '+00:00')).astimezone(ZoneInfo('America/New_York')).date()
        if not start <= day <= end:
            continue
        count = int(c['totalEntries'])
        if count < 0:
            raise ValueError('Negative lineup count')
        by_day.setdefault(str(day), []).append((c['id'], count, c['status'] == 'CONTEST_STATUS_FINAL'))
    rows = {}
    for i in range((end - start).days + 1):
        day = str(start + timedelta(days=i))
        entries = by_day.get(day, [])
        final = all(c[2] for c in entries)
        rows[day] = {'lineups': sum(c[1] for c in entries) if entries else None,
                     'status': ('final' if entries else 'no-contest') if final else 'pending',
                     'contestIds': [c[0] for c in entries]}
    return rows


def collect(output=Path('public/data'), now=None):
    now = now or datetime.now(timezone.utc)
    end = now.astimezone(EST).date() - timedelta(days=1)
    runs = search('SearchRuns', 'runs')
    classic = [r for r in runs if r['league'] == 'nba' and r['mode'] == 'RUN_MODE_CLASSIC']
    contests = []
    for run in classic:
        page = search('SearchContests', 'contests', runId=run['id'])
        if not page or any(c['runId'] != run['id'] for c in page):
            raise ValueError('Missing or mismatched NBA Classic schedule')
        contests.extend(page)
    payload = {'version': 1, 'source': SOURCE, 'scope': 'NBA Classic',
               'dateBasis': 'Contest lock date in America/New_York (official game day)',
               'fetchedAt': now.isoformat(), 'throughDate': str(end),
               'days': daily_counts(runs, contests, START, end)}
    atomic_json(output / 'fastbreak.json', payload)
    build_dataset(output, now)
    return payload


if __name__ == '__main__':
    result = collect()
    print(f"Fastbreak NBA Classic: {len(result['days'])} days through {result['throughDate']}")
