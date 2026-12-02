"""Race-centre routes. The original replay and model APIs remain independently usable."""
from datetime import date
from fastapi import APIRouter, Query
from fastapi.responses import Response
from providers import FeedError, iso, now
import raceweek
import timing

router=APIRouter(prefix='/api/v2')


def check_round(year, rnd):
    if not 1950<=year<=now().year+1 or not 1<=rnd<=40:
        raise FeedError('unknown','Unknown season or round.')


@router.get('/seasons')
def seasons():
    year=now().year
    years={int(path.stem) for path in (raceweek.DATA/'seasons').glob('[0-9][0-9][0-9][0-9].json')}
    years.update(range(2019,year+2))
    return {'current':year,'years':sorted(years,reverse=True),'server_time':iso(now())}


@router.get('/calendar/{year}')
def calendar(year:int):
    check_round(year,1)
    return raceweek.calendar(year)


@router.get('/weekends/{year}/{rnd}')
def weekend(year:int,rnd:int):
    check_round(year,rnd)
    race=raceweek.weekend(year,rnd)
    example=raceweek.bundled(f'lap_samples/{year}-{rnd}.json') or []
    return {**race,'year':year,'phase':raceweek.race_phase(race),'bundled_laps':sorted(int(r['number']) for r in example)}


@router.get('/weekends/{year}/{rnd}/results')
def results(year:int,rnd:int):
    check_round(year,rnd)
    return timing.fill_missing_photos(year,rnd,raceweek.classification(year,rnd))


@router.get('/weekends/{year}/{rnd}/laps/{lap}')
def field(year:int,rnd:int,lap:int):
    check_round(year,rnd)
    if not 1<=lap<=250: raise FeedError('unknown','Invalid lap number.')
    return timing.fill_missing_photos(year,rnd,raceweek.lap_field(year,rnd,lap))


@router.get('/weekends/{year}/{rnd}/session')
def open_session(year:int,rnd:int):
    check_round(year,rnd)
    return raceweek.race_session(year,rnd)


def ics_text(value):
    return str(value).replace('\\','\\\\').replace('\r','').replace('\n','\\n').replace(',','\\,').replace(';','\\;')


@router.get('/weekends/{year}/{rnd}/calendar.ics')
def calendar_file(year:int,rnd:int):
    check_round(year,rnd)
    race=raceweek.weekend(year,rnd)
    lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//PitWindow//Race calendar//EN','CALSCALE:GREGORIAN']
    stamp=now().strftime('%Y%m%dT%H%M%SZ')
    for slot in race['sessions']:
        dt=timing.timestamp(slot['start'])
        begin='DTSTART:'+dt.strftime('%Y%m%dT%H%M%SZ') if dt else 'DTSTART;VALUE=DATE:'+slot['date'].replace('-','')
        lines.extend(['BEGIN:VEVENT',f'UID:{year}-{rnd}-{slot["name"].lower().replace(" ","-")}@pitwindow','DTSTAMP:'+stamp,
                      begin,'SUMMARY:'+ics_text(race['name']+' / '+slot['name']),'LOCATION:'+ics_text(race['circuit']),'END:VEVENT'])
    lines.append('END:VCALENDAR')
    return Response('\r\n'.join(lines)+'\r\n', media_type='text/calendar',
                    headers={'Content-Disposition':f'attachment; filename="pitwindow-{year}-r{rnd}.ics"'})


@router.get('/track')
def public_timing():
    return timing.public_board()


@router.get('/live')
def current():
    return timing.current_session()


@router.get('/feature')
def featured():
    return timing.feature()


@router.get('/sessions/{key}/drivers')
def drivers(key:int,exact:bool=False):
    return timing.roster(key,exact)


@router.get('/sessions/{key}/drivers/{driver}/laps')
def driver_laps(key:int,driver:int,exact:bool=False):
    return timing.laps(key,driver,exact)


@router.get('/sessions/{key}/drivers/{driver}/speed')
def speed(key:int,driver:int,lap:int|None=Query(None,ge=1,le=250),live:bool=False,exact:bool=False):
    if live and (exact or lap is not None) or not live and lap is None:
        raise FeedError('invalid','Select either a recorded lap or the live window.')
    return timing.trace(key,driver,lap,live,exact)


@router.get('/sessions/{key}/control')
def control(key:int,exact:bool=False):
    return timing.control(key,exact)
