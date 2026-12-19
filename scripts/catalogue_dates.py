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
