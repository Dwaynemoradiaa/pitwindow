import unittest
from datetime import datetime, timedelta, timezone
from threading import Event
from unittest.mock import patch

import pit_api
import providers
import raceweek
import timing


class TimingTests(unittest.TestCase):
    def test_packaged_onboard_laps_and_driver_identity(self):
        capture = timing.feature()
        self.assertEqual(capture['recorded_laps'], {1: [41], 3: [57]})
        key = capture['session']['key']
        roster = {d['number']: d for d in timing.roster(key, True)['drivers']}
        for number, lap, count, top_speed in ((1,41,659,330), (3,57,654,341)):
            with self.subTest(driver=number):
                trace = timing.trace(key, number, lap, excerpt=True)
                self.assertEqual(trace['state'], 'recorded')
                self.assertEqual(len(trace['samples']), count)
                self.assertEqual(roster[number]['photo'], raceweek.bundled('portraits.json')[roster[number]['id']]['season_photos']['2026'])
                self.assertEqual(round(max(row['speed'] for row in trace['samples'])), top_speed)
                self.assertEqual(trace['samples'][-1]['t'], trace['end'])
        with self.assertRaises(providers.FeedError):
            timing.trace(key, 3, 41, excerpt=True)

    def test_live_requires_verified_active_session(self):
        with patch.object(timing,'current_session',return_value={'state':'off_track','session':None}):
            with self.assertRaises(providers.FeedError) as error:
                timing.trace(11428,1,live=True)
        self.assertEqual(error.exception.kind,'off_track')

    def test_live_fresh_delayed_empty_and_zero_speed(self):
        now = datetime(2026,11,29,17,0,50,tzinfo=timezone.utc)
        current = {'state':'session_window','session':{'key':11428}}
        for age, expected in ((12,'live'),(40,'delayed'),(100,'awaiting_samples')):
            point = {'date':providers.iso(now-timedelta(seconds=age)), 'speed':0, 'n_gear':0}
            with self.subTest(age=age), patch.object(timing,'current_session',return_value=current), patch.object(timing,'now',return_value=now), patch.object(timing,'source_rows',return_value=providers.Reading([point],providers.iso(now))):
                reading=timing.trace(11428,1,live=True)
                self.assertEqual(reading['state'],expected)
                if reading['samples']:
                    self.assertEqual(reading['samples'][0]['speed'],0)

    def test_invalid_values_and_boundary_in_recording(self):
        a = providers.timestamp('2026-11-29T17:00:00Z')
        b = a+timedelta(seconds=1)
        one = {'date':providers.iso(a),'speed':0,'lap_number':1}
        other = {'date':providers.iso(b),'speed':300,'lap_number':2}
        garbage = {'date':providers.iso(a),'speed':float('nan')}
        self.assertEqual(len(timing.sample_points([one,other,garbage],a,b)),1)
        self.assertEqual(len(timing.sample_points([one,other],a,b,1)),1)

    def test_public_schedule_fallback_does_not_claim_live_positions(self):
        now = providers.timestamp('2026-12-06T13:05:00Z')
        with patch.object(timing,'now',return_value=now):
            view = timing.schedule_board('unavailable')
        self.assertEqual(view['state'],'timing_unavailable')
        self.assertEqual(view['event'],'Abu Dhabi Grand Prix')
        self.assertFalse(view['rows'])
        self.assertEqual(view['feed']['origin'],'snapshot')

    def test_calendar_web_and_ical_use_published_start_times(self):
        a = raceweek.bundled('seasons/2026.json')['races']
        b = raceweek.bundled('seasons/2027.json')['races']
        self.assertTrue(any(r['name']=='Qatar Grand Prix' for r in a))
        self.assertTrue(any(r['start'] is None for r in b))
        for race, expected in ((a[-1],'DTSTART:20261206T130000Z'),(b[0],'DTSTART;VALUE=DATE:')):
            with patch.object(raceweek,'weekend',return_value=race):
                event=pit_api.calendar_file(int(race['date'][:4]),race['round']).body.decode()
                self.assertIn(expected,event)
                self.assertEqual(event.count('BEGIN:VEVENT'),len(race['sessions']))

    def test_cached_provider_outage_and_shared_background_refresh(self):
        c=providers.SharedCache(limit=3)
        ready,release=Event(),Event()
        called=[]
        def fetch():
            called.append(True)
            ready.set()
            release.wait(3)
            raise providers.FeedError('rate_limited','Try later')
        fallback=raceweek.snapshot(['saved'],'2026-12-02')
        try:
            first=c.get('calendar',fetch,60,fallback)
            self.assertTrue(ready.wait(2))
            second=c.get('calendar',fetch,60,fallback)
            self.assertEqual(first.data,second.data)
            release.set()
            after=c.get('calendar',fetch,60,fallback,background=False)
            self.assertEqual(after.issue,'rate_limited')
            self.assertEqual(len(called),1)
        finally:
            release.set()
            c.pool.shutdown()


if __name__ == '__main__':
    unittest.main()
