"""Small bounded HTTP cache shared by visitors to the timing desk."""
import json
import os
from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import Lock
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def now():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


def timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return parsed.astimezone(timezone.utc) if parsed.tzinfo else None
    except (ValueError, OverflowError):
        return None


class FeedError(Exception):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind


def request_json(url, *, token=None, form=None):
    headers = {'User-Agent': 'PitWindow/2.0 (F1 timing dashboard)', 'Accept': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    data = None
    if form is not None:
        headers['Content-Type'] = 'application/x-www-form-urlencoded'
        data = urlencode(form).encode()
    try:
        with urlopen(Request(url, data=data, headers=headers), timeout=5) as reply:
            body = reply.read(6_000_001)
        if len(body) > 6_000_000:
            raise FeedError('unavailable', 'The provider returned an oversized response.')
        return json.loads(body)
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise FeedError('access_required', 'The provider requires an active live-data subscription for this session.') from exc
        if exc.code == 429:
            raise FeedError('rate_limited', 'The provider is rate limiting requests. Try again shortly.') from exc
        if exc.code == 404:
            raise FeedError('unpublished', 'The provider has not published this data.') from exc
        raise FeedError('unavailable', 'The provider is temporarily unavailable.') from exc
    except (OSError, URLError, ValueError) as exc:
        raise FeedError('unavailable', 'The provider could not be reached or returned unreadable data.') from exc


@dataclass(frozen=True)
class Reading:
    data: object
    as_of: str
    source: str = 'network'
    issue: str | None = None


class SharedCache:
    """Coalesce concurrent requests; serve seeded/stale data during revalidation."""
    def __init__(self, limit=256):
        self.limit = limit
        self.lock = Lock()
        self.entries = OrderedDict()
        self.pending = {}
        self.pool = ThreadPoolExecutor(max_workers=5, thread_name_prefix='race-feed')

    def _update(self, key, fetch, ttl, fallback):
        try:
            result = Reading(fetch(), iso(now()))
            next_check = monotonic() + ttl
        except FeedError as error:
            if fallback is None:
                result = error
            else:
                result = Reading(fallback.data, fallback.as_of,
                                 'cached' if fallback.source == 'network' else fallback.source, error.kind)
            next_check = monotonic() + (60 if error.kind == 'rate_limited' else min(30, ttl))
        with self.lock:
            self.entries[key] = (result, next_check)
            self.entries.move_to_end(key)
            while len(self.entries) > self.limit:
                self.entries.popitem(last=False)
        return result

    def get(self, key, fetch, ttl, fallback=None, background=True):
        with self.lock:
            item = self.entries.get(key)
            if item:
                result, valid_until = item
                self.entries.move_to_end(key)
                if valid_until > monotonic():
                    if isinstance(result, FeedError):
                        raise result
                    return result
                if isinstance(result, Reading):
                    fallback = result
            future = self.pending.get(key)
            if future is None:
                if len(self.pending) >= 24:
                    if fallback is not None:
                        return fallback
                    raise FeedError('busy', 'The feed is busy. Try again in a moment.')
                future = self.pool.submit(self._update, key, fetch, ttl, fallback)
                self.pending[key] = future
                owner = True
            else:
                owner = False
        # Register outside the lock; a completed Future invokes its callback immediately.
        if owner:
            def clear(done):
                with self.lock:
                    if self.pending.get(key) is done:
                        del self.pending[key]
            future.add_done_callback(clear)
        if fallback is not None and background and not future.done():
            return Reading(fallback.data, fallback.as_of,
                           'cached' if fallback.source == 'network' else fallback.source, fallback.issue)
        result = future.result()
        if isinstance(result, FeedError):
            raise result
        return result


cache = SharedCache()
_token_lock = Lock()
_access_token = None
_expires = 0


def live_configured():
    return bool(os.getenv('OPENF1_ACCESS_TOKEN') or (os.getenv('OPENF1_USERNAME') and os.getenv('OPENF1_PASSWORD')))


def access_token(rejected=None):
    fixed = os.getenv('OPENF1_ACCESS_TOKEN')
    if fixed:
        return fixed
    username, password = os.getenv('OPENF1_USERNAME'), os.getenv('OPENF1_PASSWORD')
    if not (username and password):
        return None
    global _access_token, _expires
    with _token_lock:
        if _access_token and _access_token != rejected and monotonic() < _expires:
            return _access_token
        obj = request_json('https://api.openf1.org/token', form={'username':username, 'password':password})
        if not isinstance(obj, dict) or not isinstance(obj.get('access_token'), str) or not obj['access_token']:
            raise FeedError('access_required', 'OpenF1 did not issue an access token.')
        _access_token = obj['access_token']
        try:
            lifetime = int(obj.get('expires_in', 3600))
        except (TypeError, ValueError):
            lifetime = 3600
        _expires = monotonic() + max(1, lifetime - 60)
        return _access_token


def open_rows(resource, **filters):
    query = urlencode(filters, safe=':,-')
    url = f'https://api.openf1.org/v1/{resource}?{query}'
    token = access_token()
    try:
        result = request_json(url, token=token)
    except FeedError as exc:
        if exc.kind != 'access_required' or not token or os.getenv('OPENF1_ACCESS_TOKEN'):
            raise
        result = request_json(url, token=access_token(rejected=token))
    if not isinstance(result, list):
        raise FeedError('unavailable', 'OpenF1 returned an unexpected response.')
    return [row for row in result if isinstance(row, dict)]


def jolpica(path):
    doc = request_json('https://api.jolpi.ca/ergast/f1/' + path.strip('/') + '/?limit=100')
    try:
        rows = doc['MRData']['RaceTable']['Races']
        if not isinstance(rows,list):
            raise TypeError()
    except (TypeError, KeyError) as exc:
        raise FeedError('unavailable', 'Jolpica returned an unexpected response.') from exc
    return rows
