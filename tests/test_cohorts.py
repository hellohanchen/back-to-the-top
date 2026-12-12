import json
from datetime import datetime, timezone, date, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from collector.cohorts import classify, rebuild, main
from collector.scan import aggregate, atomic_json, SYSTEM

UTC=timezone.utc
class CohortTests(unittest.TestCase):
    def test_unknown_is_not_new(self):
        r=classify({'0xaa':['2026-10-01T05:00:00Z']*2},{},datetime(2026,10,1,tzinfo=UTC))
        self.assertEqual(r['counts']['unknown'],1)
        self.assertIsNone(r['new'])
        self.assertIsNone(r['returning180d'])

    def test_strict_180_boundary_and_once_per_day(self):
        previous={'0xaa':'2026-01-01T05:00:00Z','0xbb':'2026-01-01T04:59:59Z'}
        records={a:['2026-06-30T05:00:00Z','2026-06-30T23:00:00Z'] for a in previous}
        r=classify(records,previous,datetime(2026,1,1,tzinfo=UTC))
        self.assertEqual(r['counts'],dict(new=0,returning=1,other=1,unknown=0))
        self.assertEqual(r['shares']['returning'],50)
        self.assertEqual(previous['0xbb'],'2026-06-30T23:00:00Z')
        r=classify({'0xbb':['2026-07-01T05:00:00Z']*2},previous,datetime(2026,1,1,tzinfo=UTC))
        self.assertEqual(r['counts']['other'],1)

    def test_no_coverage_evidence_cannot_prove_return_but_recent_evidence_survives(self):
        r=classify({'0xaa':['2026-10-02T05:00:00Z']*2,'0xbb':['2026-10-02T05:00:00Z']*2},
                   {'0xaa':'2026-01-01T00:00:00Z','0xbb':'2026-10-01T05:00:00Z'},datetime(2026,10,2,tzinfo=UTC))
        self.assertEqual(r['counts']['unknown'],1)
        self.assertEqual(r['counts']['other'],1)

    def test_complete_lifetime_and_empty_day(self):
        r=classify({'0xaa':['2026-10-01T05:00:00Z']*2},{},datetime(2020,1,1,tzinfo=UTC),True)
        self.assertEqual(r['new'],1)
        r=classify({}, {}, datetime(2026,1,1,tzinfo=UTC))
        self.assertEqual(r['new'],0)
        self.assertIsNone(r['shares']['new'])

    def test_activity_uses_existing_union_system_exclusions_and_timestamps(self):
        def e(kind,index,addr,ts):
            return dict(kind=kind,index=index,tx=str(index),ts=ts,data={'id':'1','to':addr})
        records={}
        result=aggregate([e('moment_in',1,'0xAA','2026-10-01T06:00:00Z'),e('pack_in',2,'0xaa','2026-10-01T07:00:00Z'),e('moment_in',3,next(iter(SYSTEM)),'2026-10-01T08:00:00Z')],activity=records)
        self.assertEqual(result['active'],len(records))
        self.assertEqual(records,{'0xaa':['2026-10-01T06:00:00Z','2026-10-01T07:00:00Z']})

    def test_rebuild_is_idempotent_and_rejects_bad_journal(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            for day in ['2026-10-01','2026-10-02']:
                atomic_json(out/'days'/f'{day}.json',dict(date=day,status='complete',active=1))
                atomic_json(out/'activity'/f'{day}.json',dict(date=day,scope='monitored-topshot-events-v2',addresses={'0xaa':[day+'T05:00:00Z']*2}))
            a=rebuild(out);self.assertEqual(a,rebuild(out))
            self.assertEqual(a['days']['2026-10-02']['counts']['other'],1)
            p=out/'activity/2026-10-02.json';v=json.loads(p.read_text());v['addresses']['0xaa']=['2026-10-01T01:00:00Z']*2;atomic_json(p,v)
            with self.assertRaises(ValueError):rebuild(out)

    def test_long_missing_interval_leaves_return_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            for day in ['2026-01-01','2026-10-02']:
                atomic_json(out/'days'/f'{day}.json',dict(date=day,status='complete',active=1))
                atomic_json(out/'activity'/f'{day}.json',dict(date=day,scope='monitored-topshot-events-v2',addresses={'0xaa':[day+'T05:00:00Z']*2}))
            result=rebuild(out)['days']['2026-10-02']
            self.assertIsNone(result['returning180d'])
            self.assertEqual(result['counts']['unknown'],1)

    def test_daily_retry_does_not_create_timestamp_only_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            with patch('sys.argv',['cohorts','--output',tmp,'--flow-cache',str(out/'cache')]):
                main()
                before=(out/'daily.json').read_bytes()
                main()
                self.assertEqual((out/'daily.json').read_bytes(),before)
                day=aggregate([])
                day.update(date='2026-10-01',status='complete')
                atomic_json(out/'days/2026-10-01.json',day)
                atomic_json(out/'activity/2026-10-01.json',dict(date='2026-10-01',scope='monitored-topshot-events-v2',addresses={}))
                main()
                data=json.loads((out/'daily.json').read_text())
                self.assertEqual(data['completedDays'],1)
                self.assertEqual(data['days'][0]['cohorts']['new'],0)

    def test_seven_missing_days_are_estimated_eight_are_unknown(self):
        covered={date(2026,1,1)+timedelta(days=i) for i in range(201)}
        covered -= {date(2026,6,1)+timedelta(days=i) for i in range(7)}
        previous={'0xaa':'2026-01-01T05:00:00Z'}
        records={'0xaa':['2026-07-20T05:00:00Z']*2}
        r=classify(records,dict(previous),datetime(2026,6,9,tzinfo=UTC),covered_days=covered)
        self.assertEqual(r['returning180d'],1)
        self.assertEqual(r['estimatedReturning'],1)
        covered.remove(date(2026,6,8))
        r=classify(records,dict(previous),datetime(2026,6,9,tzinfo=UTC),covered_days=covered)
        self.assertIsNone(r['returning180d'])
        self.assertEqual(r['estimatedReturning'],0)
