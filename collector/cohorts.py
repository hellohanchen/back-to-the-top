"""Replay daily address activity with explicit, conservative history coverage."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
from pathlib import Path

from .scan import Flow, EVENTS, aggregate, atomic_json, build_dataset, needs_signer, parse_time, day_bounds, EST

SCOPE = 'monitored-topshot-events-v2'
WINDOW = timedelta(days=180)


def classify(records, previous, continuous_from, lifetime_complete=False, covered_days=None):
    counts = dict(new=0, returning=0, other=0, unknown=0)
    estimated = 0
    for address, (first, last) in records.items():
        first, last = parse_time(first), parse_time(last)
        if last < first:
            raise ValueError('Activity interval is reversed')
        prior = previous.get(address)
        if prior is None:
            category = 'new' if lifetime_complete else 'unknown'
        else:
            prior = parse_time(prior)
            if prior >= first:
                raise ValueError('Activity replay is not chronological')
            if first - prior <= WINDOW:
                category = 'other'
            elif continuous_from <= prior:
                category = 'returning'
            elif covered_days is not None:
                day = prior.astimezone(EST).date() + timedelta(days=1)
                missing = 0
                while day < first.astimezone(EST).date():
                    missing += day not in covered_days
                    day += timedelta(days=1)
                category = 'returning' if missing <= 7 else 'unknown'
                estimated += category == 'returning'
            else:
                category = 'unknown'
        counts[category] += 1
    previous.update({address: times[1] for address, times in records.items()})
    total = len(records)
    return {'active': total, 'counts': counts, 'estimatedReturning': estimated,
            'new': counts['new'] if not counts['unknown'] else None,
            'returning180d': counts['returning'] if not counts['unknown'] else None,
            'shares': {key: value / total * 100 if total else None for key, value in counts.items()}}


def extract(day, flow):
    low, high = day['startHeight'], day['endHeight']
    jobs = [(kind, h, min(h + 249, high)) for kind in EVENTS for h in range(low, high + 1, 250)]
    with ThreadPoolExecutor(flow.workers) as pool:
        events = [e for batch in pool.map(flow.events, jobs) for e in batch]
    start, end = day_bounds(date.fromisoformat(day['date']))
    events = [e for e in events if start <= parse_time(e['ts']) < end]
    def auth(tx):
        return tx, ['0x' + a.removeprefix('0x') for a in flow.get('/transactions/' + tx).get('authorizers', [])]
    with ThreadPoolExecutor(flow.workers) as pool:
        authorizers = dict(pool.map(auth, sorted({e['tx'] for e in events if needs_signer(e)})))
    records = {}
    aggregate(events, authorizers, activity=records)
    if len(records) != day['active']:
        raise ValueError('Address journal differs from published activity: ' + day['date'])
    return {'date': day['date'], 'scope': SCOPE, 'addresses': records}


def rebuild(output):
    previous, results = {}, {}
    covered_days = set()
    continuous_from = None
    last_day = None
    first_day = None
    for path in sorted((output/'days').glob('*.json')):
        day = json.loads(path.read_text())
        journal_path = output/'activity'/path.name
        if day.get('status') != 'complete' or not journal_path.exists():
            continuous_from = None
            continue
        journal = json.loads(journal_path.read_text())
        current = date.fromisoformat(day['date'])
        start, end = day_bounds(current)
        if journal.get('scope') != SCOPE or journal.get('date') != day['date']:
            raise ValueError('Address journal scope/date mismatch')
        records = journal['addresses']
        if len(records) != day['active']:
            raise ValueError('Address journal count mismatch')
        for address, times in records.items():
            if not address.startswith('0x') or address != address.lower() or len(times) != 2:
                raise ValueError('Invalid address journal')
            if not start <= parse_time(times[0]) <= parse_time(times[1]) < end:
                raise ValueError('Activity lies outside its day')
        if continuous_from is None or last_day is None or current != last_day + timedelta(days=1):
            continuous_from = start
        # This source starts in October 2026, not at Top Shot genesis. Never infer lifetime newness.
        covered_days.add(current)
        results[day['date']] = classify(records, previous, continuous_from, covered_days=covered_days)
        last_day = current
        first_day = first_day or current
    payload = {'version': 1, 'coverage': {'scope': SCOPE, 'historyStart': str(first_day) if first_day else None,
        'historyThrough': str(last_day) if last_day else None, 'lifetimeComplete': False,
        'returningAfterDays': 180, 'maxMissingDaysForEstimatedReturn': 7, 'comparison': 'strictly-greater-than-180-times-24-hours',
        'completedDays': len(results),
        'limitations': ['Earlier Top Shot history is not indexed. Unseen addresses are unknown, not new.',
                       'Returning counts require observed previous activity; up to seven missing intervening days are tolerated and explicitly marked as estimated.',
                       'Addresses are not people. Gifts and other monitored transfers count as activity.']}, 'days': results}
    atomic_json(output/'cohorts.json', payload)
    return payload


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path('public/data'))
    parser.add_argument('--flow-cache', default='.cache/flow')
    parser.add_argument('--workers', type=int, default=12)
    args = parser.parse_args()
    flow = Flow(args.flow_cache, args.workers)
    for path in sorted((args.output/'days').glob('*.json')):
        day = json.loads(path.read_text())
        journal = args.output/'activity'/path.name
        if day.get('status') != 'complete' or journal.exists():
            continue
        atomic_json(journal, extract(day, flow))
        print(day['date'], 'address journal verified', flush=True)
    rebuild(args.output)
    daily_path = args.output/'daily.json'
    old = json.loads(daily_path.read_text()) if daily_path.exists() else None
    build_dataset(args.output)
    current = json.loads(daily_path.read_text())
    if old and {k: v for k, v in old.items() if k != 'generatedAt'} == {k: v for k, v in current.items() if k != 'generatedAt'}:
        atomic_json(daily_path, old)


if __name__ == '__main__':
    main()
