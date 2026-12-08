"""Dated location cores, claims and actual occupation history (nation tags)."""
import copy
import json
import re
from pathlib import Path


def dated_records(value):
    if not isinstance(value, dict):
        raise ValueError('Core/claim records must be a tag-keyed object')
    result = {}
    for tag, dates in value.items():
        if not re.fullmatch(r'[A-Z0-9]{4}', tag) or not isinstance(dates, dict):
            raise ValueError('Invalid core/claim nation tag')
        since, expires = dates.get('since_day', 1), dates.get('expires_day')
        if type(since) is not int or since < 1 or (expires is not None and
                (type(expires) is not int or expires <= since)):
            raise ValueError('Invalid core/claim dates')
        result[tag] = dict(since_day=since, expires_day=expires)
    return result


def read_location_titles(path):
    """Columns10-12: cores JSON, controller JSON, claims JSON; nine-field fallback."""
    result = {}
    section = False
    for raw in Path(path).read_text(encoding='utf-8-sig').splitlines():
        line = raw.strip()
        if line.startswith('['):
            section = line.lower() == '[territories]'
            continue
        if not section or not line or line.startswith((';', '#')):
            continue
        fields = [s.strip() for s in line.split('|')]
        province, owner = fields[0], fields[4]
        core = {owner:dict(since_day=1, expires_day=None)} if owner != 'Neutral' else {}
        controller = dict(tag=owner, since_day=1)
        claims = {}
        if len(fields) >= 12:
            core = dated_records(json.loads(fields[9]))
            controller = json.loads(fields[10])
            claims = dated_records(json.loads(fields[11]))
        if (not isinstance(controller, dict) or not isinstance(controller.get('tag'), str)
                or type(controller.get('since_day')) is not int or controller['since_day'] < 1):
            raise ValueError('Invalid starting controller record')
        if fields[1] in ('Sea Zone', 'Ocean') and (core or claims or controller['tag'] != 'Neutral'):
            raise ValueError('Water cannot have national titles or an occupying controller')
        result[province] = dict(cores=dated_records(core), claims=claims, controller=controller)
    return result


class LocationTitles:
    def __init__(self, records, owners, controllers, day=1):
        self.records = copy.deepcopy(records)
        self.occupations = {}
        for province in records:
            if controllers.get(province) != owners.get(province):
                self.occupations[province] = dict(tag=controllers[province],
                    since_day=min(day, records[province]['controller']['since_day']))

    def observe(self, province, owner, controller, day):
        if province not in self.records:
            return
        previous = self.occupations.get(province)
        if controller == owner:
            self.occupations.pop(province, None)
        elif previous is None or previous['tag'] != controller:
            self.occupations[province] = dict(tag=controller, since_day=day)

    def add(self, province, role, tag, since_day, expires_day=None):
        """Add one nation's title without replacing other nations' titles."""
        if role not in ('cores','claims'):
            raise ValueError('Invalid title role')
        record=dated_records({tag:dict(since_day=since_day,expires_day=expires_day)})
        self.records[province][role].update(record)

    def active(self, province, role, day):
        return {tag:dates for tag,dates in self.records.get(province,{}).get(role,{}).items()
                if dates['since_day'] <= day and (dates['expires_day'] is None or day < dates['expires_day'])}

    def to_payload(self):
        return copy.deepcopy(dict(schema=1, records=self.records, occupations=self.occupations))

    @classmethod
    def from_payload(cls, payload, provinces, tags):
        if not isinstance(payload, dict) or payload.get('schema') != 1:
            raise ValueError('Invalid location titles schema')
        records = payload.get('records')
        if not isinstance(records, dict) or set(records) != set(provinces):
            raise ValueError('Location title topology mismatch')
        for province, record in records.items():
            if not isinstance(record,dict):raise ValueError('Invalid location title record')
            for role in ('cores', 'claims'):
                if set(dated_records(record.get(role))) - tags:
                    raise ValueError('Unknown title nation')
            controller=record.get('controller')
            if (not isinstance(controller,dict) or controller.get('tag') not in tags|{'Neutral'}
                    or type(controller.get('since_day')) is not int or controller['since_day']<1):
                raise ValueError('Invalid initial controller')
        occupations = payload.get('occupations')
        if not isinstance(occupations, dict) or occupations.keys()-records.keys():
            raise ValueError('Invalid occupations')
        for value in occupations.values():
            if (not isinstance(value,dict) or value.get('tag') not in tags | {'Neutral'} or type(value.get('since_day')) is not int
                    or value['since_day'] < 1):
                raise ValueError('Invalid occupation history')
        obj = cls(records, {}, {})
        obj.occupations = copy.deepcopy(occupations)
        return obj
