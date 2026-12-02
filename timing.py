"""Read-only timing, timestamped car samples and race control for the pit wall."""
import math
import unicodedata
from datetime import timedelta

from providers import FeedError, cache, iso, live_configured, now, open_rows, request_json, timestamp
from raceweek import bundled, identity, meta, number, race_session, sample, sample_key, session_info, snapshot


def as_number(value, *, high=None):
    if isinstance(value, bool):
        return None
    try:
        n = float(value)
    except (ValueError, TypeError):
        return None
    if not math.isfinite(n) or n < 0 or (high is not None and n > high):
        return None
    return int(n) if n.is_integer() else n


def normal_name(name):
    text = unicodedata.normalize('NFKD', (name or '').casefold())
    return ''.join(c for c in text if c.isalnum() and not unicodedata.combining(c))


def driver_profile(name, code=None, year=None):
    catalog = bundled('portraits.json') or {}
    if code:
        for key, profile in catalog.items():
            if (profile.get('code') or '').upper() == code.upper() and normal_name(profile.get('name')) == normal_name(name):
                return identity(key, year=year)
    for key, profile in catalog.items():
        if normal_name(name) in (normal_name(profile.get('name')), normal_name(key)):
            return identity(key, year=year)
    return {'id':normal_name(name), 'name':name, 'number':None, 'code':code, 'photo':None, 'team':None}


def roster_person(record, year=None):
    name = record.get('full_name') or ' '.join(filter(None,(record.get('first_name'),record.get('last_name')))) or record.get('broadcast_name') or 'Driver'
    person = driver_profile(name, record.get('name_acronym'), year=year)
    image = record.get('headshot_url') or ''
    display_name = person.get('name') if person.get('photo') else ' '.join(part.title() if part.isupper() else part for part in name.split())
    person.update(name=display_name, number=number(record.get('driver_number')),
                  code=record.get('name_acronym') or person.get('code'), team=record.get('team_name'))
    if image.startswith('https://'):
        if (person.get('photo') or '').startswith('/portraits/'):
            person['alternate_photo'] = image
        elif person.get('photo') != image:
            person['alternate_photo'], person['photo'] = person.get('photo') or person.get('alternate_photo'), image
    return person


def source_rows(key, resource, params, *, excerpt=False, ttl=3600):
    pack = sample()
    seed = pack.get(resource,[]) if key == sample_key() else []
    if 'driver_number' in params:
        seed = [r for r in seed if number(r.get('driver_number')) == params['driver_number']]
    fallback = snapshot(seed, pack.get('as_of') or pack.get('session',{}).get('date_end')) if seed else None
    if excerpt:
        if key != sample_key():
            raise FeedError('unknown','This session is outside the recorded excerpt.')
        return fallback or snapshot([], pack.get('session',{}).get('date_end'))
    def fetch():
        records = open_rows(resource,session_key=key,**params)
        if not records and fallback:
            raise FeedError('unpublished','The full feed has not been published.')
        return records
    return cache.get((resource,key,*sorted(params.items())),fetch,ttl,fallback)


def roster(key, excerpt=False):
    reading = source_rows(key,'drivers',{},excerpt=excerpt)
    year = sample().get('year') if key == sample_key() else next(
        (s.get('year') or (s.get('date_start') or '')[:4] for s in (bundled('session_index.json') or [])
         if number(s.get('session_key')) == key), None)
    profiles = [roster_person(r, year) for r in reading.data if number(r.get('driver_number'))]
    return {'drivers':sorted(profiles,key=lambda p:p['number']), 'feed':meta(reading,'OpenF1')}


def fill_missing_photos(year, rnd, report):
    missing = [row['driver'] for row in report.get('rows', []) if not row['driver'].get('photo')]
    if not missing:
        return report
    try:
        session = race_session(year, rnd)
        drivers = roster(session['key'])['drivers']
    except FeedError:
        return report
    by_number = {person['number']: person for person in drivers}
    by_name = {normal_name(person['name']): person for person in drivers}
    by_code = {person['code']: person for person in drivers if person.get('code')}
    for person in missing:
        match = (by_number.get(person.get('number')) or by_name.get(normal_name(person['name']))
                 or by_code.get(person.get('code')))
        if not match and person.get('id'):
            # Jolpica sometimes uses only the surname as its identifier.
            surname = normal_name(person['id'])
            candidates = [driver for driver in drivers if normal_name(driver['name'].split()[-1]) == surname]
            match = candidates[0] if len(candidates) == 1 else None
        if match:
            person.update(photo=match.get('photo'), alternate_photo=match.get('alternate_photo'))
            if not person.get('number'):
                person['number'] = match['number']
            if not person.get('team'):
                person['team'] = match.get('team')
    return report


def laps(key, driver, excerpt=False):
    reading = source_rows(key,'laps',{'driver_number':driver},excerpt=excerpt,ttl=120)
    rows = []
    for row in reading.data:
        n=number(row.get('lap_number'))
        if n is None: continue
        rows.append({'lap':n, 'start':row.get('date_start'), 'duration':as_number(row.get('lap_duration')),
                     'sectors':[as_number(row.get('duration_sector_'+str(i))) for i in range(1,4)],
                     'trap':as_number(row.get('st_speed')), 'pit_out':bool(row.get('is_pit_out_lap'))})
    provider = (sample().get('lap_provider') or sample().get('sample_provider') or 'OpenF1') if reading.source == 'snapshot' else 'OpenF1'
    return {'driver':driver,'laps':sorted(rows,key=lambda r:r['lap']), 'feed':meta(reading,provider)}


def sample_points(raw, start, end, checkpoint_lap=None):
    # Do not invent readings between samples, accept zero speed and avoid double-counting timestamps.
    points = {}
    for row in raw:
        dt = timestamp(row.get('date'))
        speed = as_number(row.get('speed'), high=500)
        if speed is None or dt is None:
            continue
        if checkpoint_lap is None:
            if not start <= dt < end: continue
        elif number(row.get('lap_number')) != checkpoint_lap or not start <= dt <= end:
            continue
        stamp=iso(dt)
        points[stamp]={'t':stamp,'speed':speed,'gear':as_number(row.get('n_gear'),high=9),
                       'rpm':as_number(row.get('rpm')),'throttle':as_number(row.get('throttle'),high=100),
                       'brake':as_number(row.get('brake'),high=100),'measurement':row.get('measurement')}
    return sorted(points.values(),key=lambda p:timestamp(p['t']))


def trace(key, driver, lap_no=None, live=False, excerpt=False):
    if live:
        current = current_session()
        if current['state'] != 'session_window' or current['session']['key'] != key:
            raise FeedError('off_track','There is no active OpenF1 session for this car.')
        clock=now()
        # Share one bounded query across clients polling within the same ten seconds.
        end=clock.replace(second=clock.second-clock.second%10,microsecond=0)
        start=end-timedelta(seconds=45)
        # Upper edge is exclusive. Fetch samples up to the snapped wall clock.
        lap=None
    else:
        report=laps(key,driver,excerpt)
        rows=report['laps']
        lap=next((row for row in rows if row['lap']==lap_no),None)
        start=timestamp(lap['start']) if lap else None
        if not start:
            raise FeedError('unpublished','The start timestamp for this lap is unavailable.')
        end=start+timedelta(seconds=lap['duration']) if lap['duration'] else None
        next_lap=next((row for row in rows if row['lap']==lap_no+1),None)
        next_start=timestamp(next_lap.get('start')) if next_lap else None
        if next_start and (end is None or next_start<end): end=next_start
        if end is None or end<=start:
            raise FeedError('unpublished','The provider has not closed this lap yet.')
        end=min(end,start+timedelta(minutes=3))
    params={'driver_number':driver,'date>':iso(start),'date<':iso(end)}
    reading=source_rows(key,'car_data',params,excerpt=excerpt,ttl=12 if live else 7200)
    is_capture=reading.source=='snapshot' and key==sample_key()
    kind=sample().get('sample_kind','telemetry') if is_capture else 'telemetry'
    points=sample_points(reading.data,start,end,lap_no if is_capture and not live else None)
    age=(now()-timestamp(points[-1]['t'])).total_seconds() if points else None
    state='recorded'
    if live:
        state='awaiting_samples' if age is None else 'live' if -2<=age<=35 else 'delayed'
    return {'state':state, 'unit':'km/h', 'driver':driver, 'lap':lap, 'start':iso(start),'end':iso(end),
            'samples':points,'kind':kind,'last_sample':points[-1]['t'] if points else None,
            'feed':meta(reading,(sample().get('sample_provider') or 'OpenF1') if is_capture else 'OpenF1')}


def control(key,excerpt=False):
    reading=source_rows(key,'race_control',{},excerpt=excerpt,ttl=45)
    messages = [{'time':r.get('date'),'lap':number(r.get('lap_number')),'number':number(r.get('driver_number')),
                 'flag':r.get('flag'),'message':r.get('message'),'category':r.get('category')}
                for r in reading.data if timestamp(r.get('date')) and r.get('message')]
    return {'messages':sorted(messages,key=lambda r:r['time'],reverse=True)[:150],'feed':meta(reading,'OpenF1')}


def feature():
    data=sample()
    if not data.get('session'):
        raise FeedError('unpublished','The recorded telemetry excerpt is unavailable.')
    recorded = {}
    by_driver = {}
    for point in data.get('car_data', []):
        driver = number(point.get('driver_number'))
        dt = timestamp(point.get('date'))
        if driver is not None and dt and as_number(point.get('speed'), high=500) is not None:
            by_driver.setdefault(driver, []).append((dt, number(point.get('lap_number'))))
    for lap in data.get('laps', []):
        driver, lap_no = number(lap.get('driver_number')), number(lap.get('lap_number'))
        start, duration = timestamp(lap.get('date_start')), as_number(lap.get('lap_duration'))
        if not start or not duration or lap_no is None:
            continue
        end = start + timedelta(seconds=duration)
        if any(n == lap_no if n is not None else start <= dt < end for dt, n in by_driver.get(driver, [])):
            recorded.setdefault(driver, []).append(lap_no)
    return {'session':session_info(data['session']), 'year':data.get('year'), 'round':data.get('round'),
            'recorded_laps':{k:sorted(set(v)) for k,v in recorded.items()},'source':data.get('source'),
            'kind':data.get('sample_kind','telemetry'),'provider':data.get('sample_provider','OpenF1')}


def current_session():
    def fetch():
        records=open_rows('sessions',session_key='latest')
        if not records:
            raise FeedError('unpublished','No session has been published.')
        return max(records,key=lambda r:r.get('date_start',''))
    try:
        latest = cache.get(('current-session',), fetch, 45, background=False)
    except FeedError as exc:
        return {'session': None, 'state': 'unavailable', 'configured': live_configured(), 'issue': exc.kind}
    info = session_info(latest.data)
    start,end=timestamp(info['start']),timestamp(info['end'])
    clock=now()
    state='off_track'
    if start and clock<start: state='upcoming'
    elif start and end and start<=clock<=end: state='session_window' if latest.source == 'network' else 'unavailable'
    return {'session':info,'state':state,'configured':live_configured()}


def schedule_board(issue):
    """Keep the next published start visible while the public timing feed is offline."""
    clock = now()
    slots = []
    for year in (clock.year, clock.year + 1):
        saved = bundled(f'seasons/{year}.json') or {}
        for race in saved.get('races', []):
            for item in race['sessions']:
                dt = timestamp(item.get('start'))
                if dt and dt >= clock - timedelta(hours=4):
                    slots.append((dt, race['name'], item['name']))
    slots.sort()
    recent = [slot for slot in slots if slot[0] <= clock]
    upcoming = [slot for slot in slots if slot[0] > clock]
    slot = recent[-1] if recent else upcoming[0] if upcoming else None
    return {'state': 'timing_unavailable' if recent or not slot else 'scheduled',
            'event': slot[1] if slot else None, 'session': slot[2] if slot else None,
            'start': iso(slot[0]) if slot else None, 'lap': None, 'rows': [],
            'checked_at': iso(clock),
            'feed': {'provider': 'Published calendar', 'origin': 'snapshot', 'as_of': None, 'issue': issue}}


def public_board():
    def fetch():
        obj=request_json('https://site.api.espn.com/apis/site/v2/sports/racing/f1/scoreboard')
        if not isinstance(obj,dict) or not isinstance(obj.get('events'),list):
            raise FeedError('unavailable','The public timing board could not be read.')
        return obj['events']
    try:
        reading = cache.get(('scoreboard',), fetch, 30, background=False)
    except FeedError as exc:
        return schedule_board(exc.kind)
    clock=now()
    contests=[]
    for event in reading.data:
        for c in event.get('competitions',[]):
            dt=timestamp(c.get('date'))
            if dt: contests.append((event,c,dt))
    def state_of(item): return item[1].get('status',{}).get('type',{}).get('state')
    live=[i for i in contests if state_of(i)=='in' and abs((clock-i[2]).total_seconds())<12*3600]
    past=[i for i in contests if state_of(i)=='post' and i[2]<=clock]
    upcoming=[i for i in contests if state_of(i)=='pre' and i[2]>clock]
    selected=(max(live,key=lambda i:i[2]) if live else min(upcoming,key=lambda i:i[2]) if upcoming
              else max(past,key=lambda i:i[2]) if past else None)
    base={'state':'off_track','rows':[],'checked_at':reading.as_of,'feed':meta(reading,'ESPN scoreboard')}
    if not selected: return base
    event,c,dt=selected
    state='live' if live else 'scheduled' if upcoming else 'final'
    if reading.source!='network' and state=='live': state='delayed'
    status=c.get('status',{})
    kind=c.get('type',{}).get('abbreviation','Session')
    for record in c.get('competitors',[]):
        athlete=record.get('athlete',{})
        name=athlete.get('displayName') or athlete.get('fullName')
        pos=number(record.get('order'))
        if name and pos and pos>0 and state!='scheduled':
            base['rows'].append({'position':pos,'driver':driver_profile(name, year=dt.year)})
    base.update(state=state, event=event.get('name'), session=kind,start=iso(dt),
                lap=number(status.get('period')) if kind.lower() in ('race','sprint') and state!='scheduled' else None)
    base['rows'].sort(key=lambda r:r['position'])
    return base
