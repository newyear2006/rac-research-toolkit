"""Shared indexed representation of original EAD date fields."""
import json

import date_inventory as inventory

DATE_SCHEMA = '''
CREATE TABLE archival_date_fields (
 node_id INTEGER NOT NULL REFERENCES nodes(id), ordinal INTEGER NOT NULL,
 classification TEXT NOT NULL, lower_bound TEXT, upper_bound TEXT,
 start_precision TEXT, end_precision TEXT, certainty TEXT, date_type TEXT,
 PRIMARY KEY(node_id,ordinal),
 CHECK((lower_bound IS NULL AND upper_bound IS NULL AND start_precision IS NULL AND end_precision IS NULL)
    OR (lower_bound IS NOT NULL AND upper_bound IS NOT NULL AND lower_bound <= upper_bound
        AND start_precision IN ('year','month','day') AND end_precision IN ('year','month','day')))
) WITHOUT ROWID;
'''


def one(db, sql, params=()):
    return db.execute(sql, params).fetchone()[0]


def date_rows(db):
    for node, raw in db.execute('SELECT id,raw_fields FROM nodes ORDER BY id'):
        dates = json.loads(raw)['dates']
        if not isinstance(dates, list):
            raise ValueError(f'Invalid dates array: {node}')
        for ordinal, item in enumerate(dates):
            attrs = item['attributes']
            if not isinstance(item['value'], str) or not isinstance(attrs, dict) or not all(
                    isinstance(k, str) and isinstance(v, str) for k, v in attrs.items()):
                raise ValueError(f'Invalid unitdate: {node}/{ordinal}')
            cls, a, b = inventory.classify(attrs.get('normal'))
            yield (node, ordinal, cls, a[0].isoformat() if a else None,
                   b[1].isoformat() if b else None, a[2] if a else None,
                   b[2] if b else None, attrs.get('certainty'), attrs.get('type'))


def build_dates(db):
    db.executescript(DATE_SCHEMA)
    db.executemany('INSERT INTO archival_date_fields VALUES (?,?,?,?,?,?,?,?,?)', date_rows(db))
    db.execute('CREATE INDEX archival_date_lower ON archival_date_fields(lower_bound,upper_bound,node_id) WHERE lower_bound IS NOT NULL')
    db.execute('CREATE INDEX archival_date_upper ON archival_date_fields(upper_bound,lower_bound,node_id) WHERE upper_bound IS NOT NULL')
    db.commit()
    return date_counts(db)


def date_counts(db):
    return {key: one(db, sql) for key, sql in {
        'fields': 'SELECT count(*) FROM archival_date_fields',
        'valid_fields': 'SELECT count(*) FROM archival_date_fields WHERE lower_bound IS NOT NULL',
        'valid_nodes': 'SELECT count(DISTINCT node_id) FROM archival_date_fields WHERE lower_bound IS NOT NULL',
        'single_day_fields': "SELECT count(*) FROM archival_date_fields WHERE lower_bound=upper_bound AND start_precision='day' AND end_precision='day'",
        'single_day_nodes': "SELECT count(DISTINCT node_id) FROM archival_date_fields WHERE lower_bound=upper_bound AND start_precision='day' AND end_precision='day'",
        'unresolved_fields': 'SELECT count(*) FROM archival_date_fields WHERE lower_bound IS NULL',
        'nodes_with_unresolved_fields': 'SELECT count(DISTINCT node_id) FROM archival_date_fields WHERE lower_bound IS NULL',
        'single_day_fields_with_certainty_attribute': "SELECT count(*) FROM archival_date_fields WHERE lower_bound=upper_bound AND start_precision='day' AND end_precision='day' AND certainty IS NOT NULL",
        'nodes_without_own_dates': 'SELECT count(*) FROM nodes n WHERE NOT EXISTS (SELECT 1 FROM archival_date_fields d WHERE d.node_id=n.id)',
        'nodes_without_valid_dates': 'SELECT count(*) FROM nodes n WHERE NOT EXISTS (SELECT 1 FROM archival_date_fields d WHERE d.node_id=n.id AND d.lower_bound IS NOT NULL)',
    }.items()}


def date_filter(db, args):
    """Own valid EAD intervals only. Exact = single-day field within the window."""
    import datetime
    import re
    day, low, high = (getattr(args, k, None) for k in ('date','date_from','date_to'))
    mode = getattr(args, 'date_match', 'overlap')
    if mode not in ('overlap','contained','exact'):
        raise ValueError('Invalid date match mode')
    if day is None and low is None and high is None:
        if mode != 'overlap': raise ValueError('Date match requires date bounds')
        return '', []
    if day is not None:
        if low is not None or high is not None: raise ValueError('Use date or date-from/date-to, not both')
        low = high = day
    if args.year_from is not None or args.year_to is not None:
        raise ValueError('Use date bounds or year bounds, not both')
    for value in (low, high):
        if value is not None:
            if not isinstance(value,str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',value):
                raise ValueError('Date must be YYYY-MM-DD')
            datetime.date.fromisoformat(value)
    if low is not None and high is not None and low > high:
        raise ValueError('Invalid date range')
    if one(db,"SELECT value FROM meta WHERE key='schema'") != '2':
        raise ValueError('Historical date search requires catalogue schema 2')
    filters=['d.lower_bound IS NOT NULL']; bind=[]
    if mode == 'exact': filters.append("d.lower_bound=d.upper_bound AND d.start_precision='day' AND d.end_precision='day'")
    if low is not None:
        filters.append(('d.upper_bound' if mode=='overlap' else 'd.lower_bound')+'>=?'); bind.append(low)
    if high is not None:
        filters.append(('d.lower_bound' if mode=='overlap' else 'd.upper_bound')+'<=?'); bind.append(high)
    condition='n.id IN (SELECT d.node_id FROM archival_date_fields d WHERE '+' AND '.join(filters)+')'
    if args.include_unknown_dates:
        condition+=' OR NOT EXISTS (SELECT 1 FROM archival_date_fields d WHERE d.node_id=n.id AND d.lower_bound IS NOT NULL)'
    return '('+condition+')', bind


def read_node_dates(db, node_id, raw_fields):
    """ISO bounds are search bounds, not fabricated exact historical dates."""
    result=[]
    for row in db.execute('SELECT * FROM archival_date_fields WHERE node_id=? ORDER BY ordinal',(node_id,)):
        item=dict(row); original=raw_fields['dates'][item['ordinal']]
        item['original_text']=original['value']; item['original_attributes']=original['attributes']
        result.append(item)
    return result
