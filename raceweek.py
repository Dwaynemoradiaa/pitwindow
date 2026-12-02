"""Season schedules, weekend classifications, lap timing and OpenF1 session lookup."""
import json
import re
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from providers import FeedError, Reading, cache, iso, jolpica, now, open_rows, timestamp

DATA = Path(__file__).resolve().parent / 'data'
SESSION_NAMES = {'FirstPractice': 'FP1', 'SecondPractice': 'FP2', 'ThirdPractice': 'FP3',
                 'SprintQualifying': 'Sprint qualifying', 'SprintShootout': 'Sprint qualifying',
                 'Sprint': 'Sprint', 'Qualifying': 'Qualifying'}


@lru_cache(maxsize=192)
def bundled(relative):
    path = DATA / relative
    if path.is_file():
        return json.loads(path.read_text(encoding='utf-8'))
    return None


def snapshot(data, as_of=None):
    return Reading(data, as_of, 'snapshot')


def meta(reading, provider):
    return {'provider': provider, 'origin': reading.source, 'as_of': reading.as_of, 'issue': reading.issue}


def number(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def identity(driver_id, **fields):
    profile = (bundled('portraits.json') or {}).get(driver_id, {})
    name = fields.get('name') or profile.get('name') or driver_id.replace('_', ' ').title()
    return {'id': driver_id, 'name': name, 'number': fields.get('number') or profile.get('number'),
            'code': fields.get('code') or profile.get('code') or '', 'photo': profile.get('season_photos', {}).get(str(fields.get('year')), profile.get('photo')),
            'alternate_photo': profile.get('photo_fallback'), 'team': fields.get('team')}


def slot(name, item):
    day = item.get('date', '')
    try:
        date.fromisoformat(day)
    except (TypeError, ValueError):
        raise FeedError('unavailable', 'The published session date was unreadable.')
    dt = timestamp(f"{day}T{item.get('time')}")
    return {'name': name, 'date': day, 'start': iso(dt) if dt else None}


def normalize_calendar(rows):
    races = []
    for item in rows:
        circuit = item['Circuit']
        sessions = [slot(label, item[k]) for k, label in SESSION_NAMES.items() if item.get(k, {}).get('date')]
        race = slot('Race', item)
        sessions.append(race)
        sessions.sort(key=lambda s: s['start'] or s['date'])
        races.append({'round': int(item['round']), 'name': item['raceName'], 'circuit': circuit['circuitName'],
                      'city': circuit['Location']['locality'], 'country': circuit['Location']['country'],
                      'date': race['date'], 'start': race['start'], 'sessions': sessions})
    return sorted(races, key=lambda r: r['round'])


def calendar(year):
    saved = bundled(f'seasons/{year}.json')
    fallback = snapshot(saved['races'], saved['as_of']) if saved else None
    def fetch():
        try:
            races = normalize_calendar(jolpica(str(year)))
        except (KeyError, ValueError, TypeError) as exc:
            raise FeedError('unavailable','Could not read the published calendar.') from exc
        if not races:
            raise FeedError('unpublished', 'The calendar has not been published yet.')
        return races
    if fallback and year < now().year:
        reading = fallback
    else:
        reading = cache.get(('calendar',year), fetch, 900, fallback)
    return {'year':year, 'races':reading.data, 'feed':meta(reading,'Season calendar'),
            'source_url': saved['source'] if saved and reading.source == 'snapshot' else f'https://api.jolpi.ca/ergast/f1/{year}/'}


def weekend(year, rnd):
    season = calendar(year)
    race = next((r for r in season['races'] if r['round'] == rnd), None)
    if race is None:
        raise FeedError('unknown', 'No race is listed for that round.')
    return race


def race_phase(race):
    start = timestamp(race['start'])
    clock = now()
    if start:
        if clock < start: return 'scheduled'
        if clock <= start + timedelta(hours=4): return 'race_window'
        return 'past'
    day = clock.date().isoformat()
    if day < race['date']: return 'scheduled'
    return 'race_day' if day == race['date'] else 'past'


def classification(year, rnd):
    race = weekend(year,rnd)
    if race_phase(race) == 'scheduled':
        return {'rows': [], 'distance': None, 'state': 'scheduled', 'feed': None}
    raw = bundled(f'classifications/{year}-{rnd}.json')
    fallback = snapshot(raw, raw.get('as_of') or raw.get('date')) if raw else None
    def fetch():
        races = jolpica(f'{year}/{rnd}/results')
        if not races or not races[0].get('Results'):
            raise FeedError('unpublished','The classification has not been published yet.')
        return races[0]
    reading = cache.get(('results',year,rnd), fetch, 3600, fallback)
    rows = []
    for result in reading.data['Results']:
        d = result['Driver']
        p = identity(d['driverId'], year=year, name=f"{d['givenName']} {d['familyName']}", code=d.get('code'),
                     number=number(result.get('number') or d.get('permanentNumber')), team=result.get('Constructor',{}).get('name'))
        rows.append(dict(driver=p, position=number(result.get('position')), laps=number(result.get('laps')),
                         status=result.get('status'), time=result.get('Time',{}).get('time')))
    return {'rows':rows, 'distance':max((r['laps'] or 0 for r in rows), default=0) or None,
            'state':'classified', 'feed':meta(reading,'Race classification')}


def lap_field(year, rnd, lap):
    race = weekend(year, rnd)
    if race_phase(race) == 'scheduled':
        raise FeedError('scheduled', 'Lap timings will appear after the race starts.')
    saved = bundled(f'lap_samples/{year}-{rnd}.json') or []
    seed = next((r for r in saved if number(r['number']) == lap), None)
    def fetch():
        races = jolpica(f'{year}/{rnd}/laps/{lap}')
        if not races or not races[0].get('Laps'):
            raise FeedError('unpublished','No timings have been published for this lap.')
        return races[0]['Laps'][0]
    reading = cache.get(('field',year,rnd,lap), fetch, 3600, snapshot(seed,race['date']) if seed else None)
    rows = [{'position':number(row['position']), 'time':row.get('time'), 'driver':identity(row['driverId'], year=year)}
            for row in reading.data['Timings']]
    provider = 'FIA race history chart' if reading.source == 'snapshot' and (year,rnd) == (2026,22) else 'Jolpica lap timing'
    return {'lap':lap, 'rows':sorted(rows,key=lambda r:r['position'] or 999), 'feed':meta(reading,provider)}


def sample():
    return bundled('weekend_sample.json') or {}


def sample_key():
    return number(sample().get('session',{}).get('session_key'))


def session_index(year):
    seed = [r for r in (bundled('session_index.json') or []) if number(r.get('year') or str(r.get('date_start',''))[:4]) == year]
    featured = sample()
    if number(featured.get('year')) == year and sample_key() and all(number(r.get('session_key')) != sample_key() for r in seed):
        seed.append(featured['session'])
    return cache.get(('session-index',year), lambda: open_rows('sessions',year=year,session_name='Race'),
                     3600, snapshot(seed) if seed else None).data


def race_session(year,rnd):
    race=weekend(year,rnd)
    records=session_index(year)
    start=timestamp(race['start'])
    matches=[]
    for row in records:
        actual=timestamp(row.get('date_start'))
        if not actual or not row.get('session_key'): continue
        if start and abs((actual-start).total_seconds()) < 16*3600:
            matches.append((abs((actual-start).total_seconds()),row))
        elif not start and actual.date().isoformat()==race['date']:
            matches.append((0,row))
    if not matches:
        raise FeedError('unpublished','OpenF1 has not published a race session for this weekend.')
    return session_info(min(matches,key=lambda pair:pair[0])[1])


def session_info(row):
    return {'key':number(row.get('session_key')), 'name':row.get('session_name') or 'Race',
            'circuit':row.get('circuit_short_name') or row.get('location'), 'country':row.get('country_name'),
            'start':row.get('date_start'), 'end':row.get('date_end')}
