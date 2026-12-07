import unittest
from datetime import date
from unittest.mock import patch
from collector.fastbreak import daily_counts, search

RUNS = [{'id': 'nba', 'league': 'nba', 'mode': 'RUN_MODE_CLASSIC'},
        {'id': 'pro', 'league': 'nba', 'mode': 'RUN_MODE_PRO'}]

class FastbreakTests(unittest.TestCase):
    def test_game_day_counts_and_off_day(self):
        rows = daily_counts(RUNS, [dict(id='a', runId='nba', league='nba', locksAt='2026-12-03T03:30:00Z', totalEntries='1969', status='CONTEST_STATUS_FINAL'),
                                  dict(id='b', runId='pro', league='nba', locksAt='2026-12-03T03:30:00Z', totalEntries='900', status='CONTEST_STATUS_FINAL')], date(2026,12,1), date(2026,12,2))
        self.assertEqual(rows['2026-12-02']['lineups'], 1969)
        self.assertEqual(rows['2026-12-01']['status'], 'no-contest')
        self.assertEqual(rows['2026-12-01']['lineups'], 0)

    def test_unsettled_counts_are_recorded_as_pending(self):
        for status in ['CONTEST_STATUS_OPEN', 'CONTEST_STATUS_LOCKED']:
            with self.subTest(status=status):
                rows = daily_counts(RUNS, [dict(id='a', runId='nba', league='nba', locksAt='2026-12-05T02:30:00Z', totalEntries='1949', status=status)], date(2026,12,4), date(2026,12,4))
                self.assertEqual(rows['2026-12-04']['lineups'], 1949)
                self.assertEqual(rows['2026-12-04']['status'], 'pending')

    def test_mixed_contests_remain_pending_until_all_final(self):
        contests = [dict(id='a', runId='nba', league='nba', locksAt='2026-12-05T02:30:00Z', totalEntries='10', status='CONTEST_STATUS_FINAL'),
                    dict(id='b', runId='nba', league='nba', locksAt='2026-12-05T03:30:00Z', totalEntries='20', status='CONTEST_STATUS_OPEN'),
                    dict(id='future', runId='nba', league='nba', locksAt='2026-12-06T03:30:00Z', totalEntries='999', status='CONTEST_STATUS_OPEN')]
        row = daily_counts(RUNS, contests, date(2026,12,4), date(2026,12,4))['2026-12-04']
        self.assertEqual((row['lineups'], row['status']), (30, 'pending'))
        self.assertEqual(row['contestIds'], ['a', 'b'])
        contests[1].update(totalEntries='22', status='CONTEST_STATUS_FINAL')
        row = daily_counts(RUNS, contests, date(2026,12,4), date(2026,12,4))['2026-12-04']
        self.assertEqual((row['lineups'], row['status']), (32, 'final'))

    def test_empty_schedule_is_not_all_zero(self):
        with self.assertRaises(ValueError):
            daily_counts([], [], date(2026,12,1), date(2026,12,2))

    @patch('collector.fastbreak.request')
    def test_pagination(self, request):
        request.side_effect = [{'runs':[{'id':'a'}], 'pagination':{'hasMore':True,'totalCount':'2'}}, {'runs':[{'id':'b'}], 'pagination':{'hasMore':False,'totalCount':'2'}}]
        self.assertEqual(len(search('SearchRuns','runs')),2)
        self.assertEqual(request.call_args.args[1]['offset'],'1')

    @patch('collector.fastbreak.request')
    def test_incomplete_or_failed_page_is_not_zero(self, request):
        request.return_value = {'runs':[], 'pagination':{'hasMore':False,'totalCount':'2'}}
        with self.assertRaises(ValueError): search('SearchRuns','runs')
        request.side_effect = RuntimeError('offline')
        with self.assertRaises(RuntimeError): search('SearchRuns','runs')
