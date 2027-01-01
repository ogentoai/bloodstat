"""Asks for trends, funnels and retention, and works the same out in plain Python: python3 bench/insights.py ./bloodstat"""
import collections, datetime as dt, http.client, itertools, json, os, random, shutil, statistics, subprocess, sys, tempfile, time
BIN, PORT = sys.argv[1], int(os.environ.get('PORT', 7877)); D = tempfile.mkdtemp(); random.seed(int((sys.argv + ['7'])[2])); env = {**os.environ, 'TZ': 'UTC', 'BLOODSTAT_KEY': 'k'}
now = dt.datetime.now(dt.timezone.utc); today = now.replace(hour=0, minute=0, second=0, microsecond=0)
ev = []
for i in range(30000):
    t = now - dt.timedelta(seconds=random.expovariate(1 / (9 * 86400)))
    ev.append({'uuid': '01a1c93b-9888-731f-8b27-%012x' % i, 'event': random.choices(['view', 'add', 'pay', 'other'], [60, 20, 10, 10])[0], 'distinct_id': 'p%d' % int(random.triangular(0, 3000, 100)), 'timestamp': t.strftime('%Y-%m-%dT%H:%M:%S.') + '%03dZ' % (t.microsecond // 1000), 'properties': {'browser': random.choice(['Chrome', 'Safari', 'Firefox', None]), 'amount': random.randrange(1, 100), **({'page': '/%s' % 'abcdefghijkl'[min(int(random.expovariate(.35)), 11)]} if random.random() < .9 else {})}})
# Some things happen in the same millisecond, in any order.
for a in random.sample(ev, 3000): ev.append({**a, 'uuid': '01a1c93b-9888-731f-8b28-%012x' % len(ev), 'event': random.choice(['view', 'add', 'pay'])})
random.shuffle(ev)
# Two three-day periods around leap day. Include the millisecond on either side of every boundary.
orders = [
    ('02-25T23:59:59.999', 'old'), ('02-26T00:00:00.000', 'old'), ('02-28T23:59:59.999', 'shop'),
    ('02-29T00:00:00.000', 'shop'), ('02-29T00:00:00.001', 'shop'), ('03-02T23:59:59.999', 'shop'),
    ('03-03T00:00:00.000', 'shop'),
]
fixture = [{'event': 'order', 'timestamp': '2024-' + t + 'Z', 'distinct_id': 'buyer', 'properties': {'store': store, 'amount': i}}
           for i, (t, store) in enumerate(orders)]
# Two funnels with a shared store, one store unique to each period and one
# purchase across the boundary that must not complete the previous funnel.
for date, other, buyers in [('2024-02-26', 'closed', 1), ('2024-02-29', 'new', 3)]:
    for i in range(4):
        for step, name in enumerate(['enter', 'buy'] if i < buyers else ['enter']):
            fixture.append({'event': name, 'timestamp': f'{date}T00:0{step}:00.000Z', 'distinct_id': f'customer{i}',
                            'properties': {'store': 'shop' if i < 2 else other}})
for date, name in [('2024-02-28T23:59:59.999Z', 'enter'), ('2024-02-29T00:00:00.000Z', 'buy')]:
    fixture.append({'event': name, 'timestamp': date, 'distinct_id': 'late', 'properties': {'store': 'closed'}})
open(D + '/e', 'w').write('\n'.join(map(json.dumps, ev + fixture))); subprocess.run([BIN, 'import', D + '/e', '--data', D + '/d'], env=env, capture_output=True)
p = subprocess.Popen([BIN, '--data', D + '/d', '--port', str(PORT)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(.8)
def ask(q, more=False):
    c = http.client.HTTPConnection('127.0.0.1', PORT); t = time.time(); c.request('POST', '/api/projects/1/query/', json.dumps({'query': q}), {'Authorization': 'Bearer k'}); r = json.loads(c.getresponse().read())
    if 'results' not in r: print('ERROR', r)
    return (r.get('results'), r.get('hasMore')) if more else r.get('results')
T = lambda e: dt.datetime.strptime(e['timestamp'], '%Y-%m-%dT%H:%M:%S.%fZ').replace(tzinfo=dt.timezone.utc)
for e in ev: e['t'] = T(e)
failed = 0
def check(name, a, b): global failed; failed += a != b; print('ok  ' if a == b else 'FAIL', name, '' if a == b else f'\n   ours {str(a)[:400]}\n   want {str(b)[:400]}')
node = lambda e, **k: {'kind': 'EventsNode', 'event': e, 'name': e, **k}
# trends
start = today - dt.timedelta(days=14); inside = [e for e in ev if e['t'] >= start]
days = [(start + dt.timedelta(days=i)).strftime('%Y-%m-%d') for i in range(15)]
r = ask({'kind': 'InsightVizNode', 'source': {'kind': 'TrendsQuery', 'dateRange': {'date_from': '-14d'}, 'series': [node('view'), node('view', math='dau'), node('pay', math='sum', math_property='amount'), node('pay', math='median', math_property='amount', properties=[{'key': 'browser', 'value': ['Chrome'], 'operator': 'exact', 'type': 'event'}])]}})
by = collections.defaultdict(list)
for e in inside: by[e['t'].strftime('%Y-%m-%d')].append(e)
check('days', r[0]['days'], days); check('total', r[0]['data'], [sum(e['event'] == 'view' for e in by[d]) for d in days]); check('people', r[1]['data'], [len({e['distinct_id'] for e in by[d] if e['event'] == 'view'}) for d in days])
check('sum', r[2]['data'], [sum(e['properties']['amount'] for e in by[d] if e['event'] == 'pay') for d in days])
check('median', r[3]['data'], [statistics.median(x) if (x := [e['properties']['amount'] for e in by[d] if e['event'] == 'pay' and e['properties']['browser'] == 'Chrome']) else 0 for d in days])
r = ask({'kind': 'TrendsQuery', 'dateRange': {'date_from': '-14d'}, 'series': [node('view')], 'breakdownFilter': {'breakdown': 'browser', 'breakdown_type': 'event'}, 'interval': 'week'})
want = {b: sum(e['event'] == 'view' and e['properties']['browser'] == b for e in inside) for b in ['Chrome', 'Safari', 'Firefox', None]}
check('split', {(None if x['breakdown_value'].startswith('$$_') else x['breakdown_value']): x['count'] for x in r}, want)
many = lambda d, name: sum(e['event'] == name for e in by[d]); share = lambda a, b: a / b * 100 if b else 0
r = ask({'kind': 'TrendsQuery', 'dateRange': {'date_from': '-14d'}, 'series': [node('pay'), node('view')], 'trendsFilter': {'formula': 'A / B * 100'}}); check('formula', [round(x, 6) for x in r[0]['data']], [round(share(many(d, 'pay'), many(d, 'view')), 6) for d in days])
check('a formula of everything', round(r[0]['count'], 6), round(share(sum(many(d, 'pay') for d in days), sum(many(d, 'view') for d in days)), 6))
# What has no line of its own goes together in one, and every kind of sum has its own way to do that.
OTHER, NONE = '$$_posthog_breakdown_other_$$', '$$_posthog_breakdown_null_$$'
def split_lines(rows, value, count, fold, most, adds=False):
    cell = collections.defaultdict(list); part = lambda e: '' if value(e) is None else str(value(e))
    for e in rows: cell[part(e), e['t'].strftime('%Y-%m-%d')].append(e)
    if adds:
        first = {}
        for e in sorted(rows, key=lambda e: e['t']): first.setdefault((part(e), e['distinct_id']), e['t'].strftime('%Y-%m-%d'))
        line = {p: list(itertools.accumulate(sum(1 for (q, _), d in first.items() if q == p and d == x) for x in days)) for p in {part(e) for e in rows}}
    else: line = {p: [count(cell[p, d]) if (p, d) in cell else 0 for d in days] for p in {part(e) for e in rows}}
    size = lambda p: line[p][-1] if adds else sum(line[p])
    order = sorted(line, key=lambda p: (p == '', -round(size(p), 6), p)); out = [(p or NONE, line[p]) for p in order[:most]]
    if len(order) > most: out.append((OTHER, [fold([line[p][i] for p in order[most:] if adds or (p, d) in cell] or [0]) for i, d in enumerate(days)]))
    return out
views = [e for e in inside if e['event'] == 'view']; amount = lambda es: [e['properties']['amount'] for e in es]
for name, math, count, fold in [('events', {}, len, sum), ('people', {'math': 'dau'}, lambda es: len({e['distinct_id'] for e in es}), sum), ('sums', {'math': 'sum', 'math_property': 'amount'}, lambda es: sum(amount(es)), sum), ('largest', {'math': 'max', 'math_property': 'amount'}, lambda es: max(amount(es)), max), ('smallest', {'math': 'min', 'math_property': 'amount'}, lambda es: min(amount(es)), min), ('averages', {'math': 'avg', 'math_property': 'amount'}, lambda es: statistics.mean(amount(es)), sum), ('running total of people', {'math': 'dau'}, None, sum)]:
    for prop, value in [('page', lambda e: e['properties'].get('page')), ('browser', lambda e: e['properties']['browser'])]:
        adds = count is None; r, more = ask({'kind': 'TrendsQuery', 'dateRange': {'date_from': '-14d'}, 'series': [node('view', **math)], 'breakdownFilter': {'breakdown': prop, 'breakdown_limit': 6}, **({'trendsFilter': {'display': 'ActionsLineGraphCumulative'}} if adds else {})}, True)
        want = split_lines(views, value, count, fold, 6, adds); rounded = lambda x: [(p, [round(v, 6) for v in vs]) for p, vs in x]
        check(f'{name} by {prop}', (rounded((x['breakdown_value'], x['data']) for x in r), more), (rounded(want), want[-1][0] == OTHER))
        if adds: check(f'  the count of {name}', [x['count'] for x in r], [vs[-1] for _, vs in want])
# One number for everything, and people who are there on two days are one.
r, more = ask({'kind': 'TrendsQuery', 'dateRange': {'date_from': '-14d'}, 'series': [node('view', math='dau')], 'breakdownFilter': {'breakdown': 'page', 'breakdown_limit': 6}, 'trendsFilter': {'display': 'ActionsBarValue'}}, True)
who = collections.defaultdict(set)
for e in views: who[e['properties'].get('page') or ''].add(e['distinct_id'])
order = sorted(who, key=lambda p: (p == '', -len(who[p]), p)); check('whole numbers', ([(x['breakdown_value'], x['aggregated_value']) for x in r], more), ([(p, len(who[p])) for p in order[:6]] + [(OTHER, sum(len(who[p]) for p in order[6:]))], True))
# A formula for every value: the values with the most events of both series have a line.
r = ask({'kind': 'TrendsQuery', 'dateRange': {'date_from': '-14d'}, 'series': [node('pay'), node('view', math='dau')], 'breakdownFilter': {'breakdown': 'page', 'breakdown_limit': 4}, 'trendsFilter': {'formulaNodes': [{'formula': '(A + 1) / B', 'custom_name': 'Paid'}, {'formula': 'B'}]}})
both = [e for e in inside if e['event'] in ('pay', 'view')]; count = collections.Counter(e['properties'].get('page') or '' for e in both); tops = sorted(count, key=lambda p: (p == '', -count[p], p))[:4]
def of(p, d): rows = [e for e in by[d] if ((e['properties'].get('page') or '') == p if p != OTHER else (e['properties'].get('page') or '') not in tops)]; pay = sum(e['event'] == 'pay' for e in rows); return pay, len({(e['properties'].get('page'), e['distinct_id']) for e in rows if e['event'] == 'view'})
want = {p: [round((a + 1) / b, 6) if b else 0 for a, b in (of(p, d) for d in days)] for p in tops + [OTHER]}; size = {p: sum(v) for p, v in want.items()}
check('formula by page', [(x['breakdown_value'], [round(v, 6) for v in x['data']], x['label'], x['order']) for x in r if x['order'] == 0], [(p, want[p], 'Paid', 0) for p in sorted(want, key=lambda p: (p == OTHER, -size[p]))]); check('  the second one', {x['breakdown_value']: x['data'] for x in r if x['order'] == 1}, {p: [of(p, d)[1] for d in days] for p in tops + [OTHER]})
# Periods: a day goes on until its end, an hour is a whole one, and a full time means the day unless it is explicit.
at = lambda a, b: sum(a <= e['t'] < b for e in ev if e['event'] == 'view'); day = dt.timedelta(days=1); hour = now.replace(minute=0, second=0, microsecond=0)
for name, r, i, want in [('yesterday', {'date_from': '-1d', 'date_to': '-1d'}, 'day', at(today - day, today)), ('days by date', {'date_from': (today - 3 * day).strftime('%Y-%m-%d'), 'date_to': (today - 2 * day).strftime('%Y-%m-%d')}, 'day', at(today - 3 * day, today - day)), ('24 hours', {'date_from': '-24h'}, 'hour', at(hour - day, now)),
    ('until a time', {'date_from': '-3d', 'date_to': (today - 2 * day).strftime('%Y-%m-%dT06:00:00Z')}, 'day', at(today - 3 * day, today - day)), ('exactly', {'date_from': (today - 3 * day).strftime('%Y-%m-%dT03:00:00Z'), 'date_to': (today - 2 * day).strftime('%Y-%m-%dT06:00:00Z'), 'explicitDate': True}, 'day', at(today - 3 * day + dt.timedelta(hours=3), today - 2 * day + dt.timedelta(hours=6))), ('by the hour until a day', {'date_from': '-3d', 'date_to': (today - 2 * day).strftime('%Y-%m-%d')}, 'hour', at(today - 3 * day, today - 2 * day)), ('this year', {'date_from': 'yStart'}, 'month', at(today.replace(month=1, day=1), now)),
    *[(f'from a time, by {i}', {'date_from': (today - n * day).strftime('%Y-%m-%dT09:40:00Z')}, i, at(today - n * day + dt.timedelta(minutes=m), now)) for i, m, n in (('month', 0, 3), ('week', 0, 3), ('day', 0, 3), ('hour', 540, 3), ('minute', 580, 2))], ('exactly, by the hour', {'date_from': (today - 3 * day).strftime('%Y-%m-%dT09:40:00Z'), 'explicitDate': True}, 'hour', at(today - 3 * day + dt.timedelta(minutes=580), now)),
    ('exactly three days', {'date_from': '-3d', 'explicitDate': True}, 'day', at(now - 3 * day, now)), ('exactly 24 hours', {'date_from': '-24h', 'explicitDate': True}, 'hour', at(now - day, now)), ('24 hours by day', {'date_from': '-24h'}, 'day', at(hour - day, now)), ('24 hours by week', {'date_from': '-24h'}, 'week', at(today - day, now)), ('30 minutes by the hour', {'date_from': '-30M'}, 'hour', at((now - dt.timedelta(minutes=30)).replace(hour=0, minute=0, second=0, microsecond=0), now))]:
    check(name, ask({'kind': 'TrendsQuery', 'dateRange': r, 'interval': i, 'series': [node('view')]})[0]['count'], want)
for i in ('minute', 'hour', 'month'): check(f'one number, by {i}', ask({'kind': 'TrendsQuery', 'dateRange': {'date_from': (today - 2 * day).strftime('%Y-%m-%dT09:40:00Z')}, 'interval': i, 'series': [node('view')], 'trendsFilter': {'display': 'BoldNumber'}})[0]['aggregated_value'], at(today - 2 * day, now))
r = ask({'kind': 'TrendsQuery', 'dateRange': {'date_from': '-14d'}, 'series': [node('view')], 'trendsFilter': {'smoothingIntervals': 3}}); raw = [many(d, 'view') for d in days]; check('smooth', r[0]['data'], [sum(raw[max(0, i - 2):i + 1]) // len(raw[max(0, i - 2):i + 1]) for i in range(15)])
# A comparison should give both ordinary answers, each with its own dates, labels and top values.
def compare(q, previous, **offset):
    current, more = ask(q, True)
    before, more_before = ask({**q, 'dateRange': previous}, True)
    want = [{**row, 'compare': True, 'compare_label': label}
            for label, rows in [('current', current), ('previous', before)] for row in rows]
    got, has_more = ask({**q, 'compareFilter': {'compare': True, **offset}}, True)
    check('compare ' + q.get('interval', 'day'), (got, has_more), (want, more or more_before))
    return got

orders_query = {'kind': 'TrendsQuery', 'series': [node('order')], 'dateRange': {'date_from': '2024-02-29', 'date_to': '2024-03-02'}}
previous = {'date_from': '2024-02-26', 'date_to': '2024-02-28'}
rows = compare(orders_query, previous)
check('boundaries and gaps', [row['data'] for row in rows], [[2, 0, 1], [1, 0, 1]])
saved = {'name': 'Orders', 'query': {'kind': 'InsightVizNode', 'source': {**orders_query, 'compareFilter': {'compare': True}}}}
c = http.client.HTTPConnection('127.0.0.1', PORT)
c.request('POST', '/api/projects/1/insights/', json.dumps(saved), {'Authorization': 'Bearer k'})
check('saved comparison', json.loads(c.getresponse().read())['result'], rows)
for off in (None, {}, {'compare': False}, {'compare': None}):
    check('no comparison', ask({**orders_query, 'compareFilter': off}), ask(orders_query))
for interval in ('week', 'month'):
    compare({**orders_query, 'interval': interval}, previous)
compare({**orders_query, 'series': [node('absent')]}, previous)
compare({**orders_query, 'breakdownFilter': {'breakdown': 'store', 'breakdown_limit': 1, 'breakdown_hide_other_aggregation': True}}, previous)
filtered = {**orders_query, 'properties': [{'key': 'store', 'value': 'shop'}],
            'series': [node('order', properties=[{'key': 'amount', 'operator': 'gt', 'value': 3}]), node('order', math='dau')]}
check('filters in both periods', [r['count'] for r in compare(filtered, previous)], [2, 2, 0, 1])
for how in ({'formula': 'A + B'}, {'display': 'ActionsLineGraphCumulative'}, {'display': 'BoldNumber'}):
    compare({**filtered, 'trendsFilter': how}, previous)
for interval in ('minute', 'hour'):
    exact = {**orders_query, 'interval': interval, 'dateRange': {'date_from': '2024-02-29T00:00:00.000Z', 'date_to': '2024-02-29T00:00:00.000Z', 'explicitDate': True}}
    before = '2024-02-28T23:59:59.999Z'
    check('one millisecond', [r['count'] for r in compare(exact, {'date_from': before, 'date_to': before, 'explicitDate': True})], [1, 1])
compare({'kind': 'TrendsQuery', 'series': [node('view')], 'dateRange': {'date_from': '-7d'}}, {'date_from': '-15d', 'date_to': '-8d'})
# compare_to moves the start and keeps the span, including across month ends and leap day.
for offset, start, end in [('-3d', '2024-02-26', '2024-02-28'), ('-1w', '2024-02-22', '2024-02-24'),
                           ('-1y', '2023-02-28', '2023-03-02'), ('-24h', '2024-02-28', '2024-03-01')]:
    compare(filtered, {'date_from': start, 'date_to': end}, compare_to=offset)
compare({**orders_query, 'dateRange': {'date_from': '2024-03-31', 'date_to': '2024-04-02'}},
        orders_query['dateRange'], compare_to='-1m')
compare({**orders_query, 'breakdownFilter': {'breakdown': 'store'}}, previous, compare_to='-3d')
# funnels
buy = {'kind': 'FunnelsQuery', 'series': [node('enter'), node('buy')], 'dateRange': orders_query['dateRange'],
       'funnelsFilter': {'funnelWindowInterval': 30, 'funnelWindowIntervalUnit': 'minute'}}
paired = {**buy, 'compareFilter': {'compare': True}}
rows = ask(paired)
check('ordinary funnel', ask({**buy, 'compareFilter': {'compare': False}}), ask(buy))
check('paired steps', [{k: v for k, v in r.items() if k not in ('compare_label', 'conversion_rate', 'change_pp')} for r in rows],
      ask(buy) + ask({**buy, 'dateRange': previous}))
check('conversion from entry', [(r['compare_label'], r['count'], r['conversion_rate']) for r in rows],
      [('current', 4, 100), ('current', 3, 75), ('previous', 5, 100), ('previous', 1, 20)])
check('percentage points', [r['change_pp'] for r in rows[:2]], [0, 55])
empty = ask({**paired, 'compareFilter': {'compare': True, 'compare_to': '-4w'}})
check('no previous entrants', (empty[1]['change_pp'], empty[3]['conversion_rate'], empty[3]['count']), (None, None, 0))
shop = ask({**paired, 'properties': [{'key': 'store', 'value': 'shop'}]})
check('filtered conversion', shop[1]['change_pp'], 50)
groups = ask({**paired, 'breakdownFilter': {'breakdown': 'store'}})
names = [g[0]['breakdown_value'][0] for g in groups]
check('paired by store', names, ['shop', 'new', 'closed'] * 2)
check('absent groups', [(g[1]['count'], g[1].get('change_pp')) for g in groups],
      [(2, 50), (1, None), (0, None), (1, None), (0, None), (0, None)])
def furthest(events, steps, window):
    # What PostHog's funnel-udf/src/steps.rs does with steps in their order.
    ways = [None] * len(steps); best = []
    for t, g in itertools.groupby(events, key=lambda e: e['t']):
        g = list(g); fits = [[i for i, s in enumerate(steps) if s(e)] for e in g]; mixed = any(f != fits[0] for f in fits)
        for i, n in sorted((i, n) for n, f in enumerate(fits) for i in f) if mixed else [(i, n) for n, f in enumerate(fits) for i in reversed(f)]:
            before = ways[i - 1] if i else []
            if before is None or i and ((t - before[0][0]).total_seconds() > window or mixed and any(x[1] == g[n]['uuid'] for x in before)): continue
            start = before[0][0] if before else t
            if ways[i] and ways[i][0][0] == start: continue
            ways[i] = before + [(t, g[n]['uuid'])]
            if i >= len(best): best = ways[i]
        if ways[-1]: break
    return [x[0] for x in best]
def funnel(steps, window, events, part=None, last=False):
    people = collections.defaultdict(list)
    for e in sorted(events, key=lambda e: e['t']): people[e['distinct_id']].append(e)
    out = collections.defaultdict(lambda: [[] for _ in steps])
    for es in people.values():
        w = furthest(es, steps, window)
        if not w: continue
        k = None
        if part: k = next((e['properties'].get(part) for e in (reversed(es) if last else es) if any(s(e) for s in steps) and e['properties'].get(part) is not None), '')
        for i, t in enumerate(w): out[k][i].append((t - w[i - 1]).total_seconds() if i else 0)
    return out
steps = [lambda e: e['event'] == 'view', lambda e: e['event'] == 'add', lambda e: e['event'] == 'pay' and e['properties']['amount'] > 20]
q = {'kind': 'FunnelsQuery', 'dateRange': {'date_from': '-14d'}, 'series': [node('view'), node('add'), node('pay', properties=[{'key': 'amount', 'value': 20, 'operator': 'gt', 'type': 'event'}])], 'funnelsFilter': {'funnelWindowInterval': 3, 'funnelWindowIntervalUnit': 'day'}}
r = ask(q); want = funnel(steps, 3 * 86400, inside)[None]
check('funnel', [x['count'] for x in r], [len(x) for x in want]); check('funnel times', [(round(x['average_conversion_time'], 2), round(x['median_conversion_time'], 2)) for x in r[1:]], [(round(statistics.mean(y), 2), round(statistics.median(y), 2)) for x in want[1:] for y in [[v for v in x if v]]])
# A funnel begins at the time itself.
r = ask({**q, 'dateRange': {'date_from': (today - 3 * day).strftime('%Y-%m-%dT09:40:00Z')}}); check('funnel from a time', [x['count'] for x in r], [len(x) for x in funnel(steps, 3 * 86400, [e for e in ev if e['t'] >= today - 3 * day + dt.timedelta(minutes=580)])[None]])
r = ask({**q, 'dateRange': {'date_from': '-3d', 'explicitDate': True}}); check('funnel, three days', [x['count'] for x in r], [len(x) for x in funnel(steps, 3 * 86400, [e for e in ev if e['t'] >= today - 3 * day])[None]])
for touch in ('first_touch', 'last_touch'):
    r = ask({**q, 'breakdownFilter': {'breakdown': 'browser'}, 'funnelsFilter': {**q['funnelsFilter'], 'breakdownAttributionType': touch}}); want = funnel(steps, 3 * 86400, inside, 'browser', touch == 'last_touch')
    check(f'funnel split, {touch}', [(x[0]['breakdown_value'][0], [s['count'] for s in x]) for x in r], sorted(((k, [len(x) for x in v]) for k, v in want.items()), key=lambda x: ([-n for n in reversed(x[1])], x[0])))
r = ask({**q, 'breakdownFilter': {'breakdown': 'page', 'breakdown_limit': 3}}); all_ = sorted(((k, [len(x) for x in v]) for k, v in funnel(steps, 3 * 86400, inside, 'page').items()), key=lambda x: ([-n for n in reversed(x[1])], x[0])); rest = ('Other', [sum(x) for x in zip(*(c for _, c in all_[3:]))])
check('funnel split with a rest', [(x[0]['breakdown_value'][0], [s['count'] for s in x]) for x in r], sorted(all_[:3] + [rest], key=lambda x: ([-n for n in reversed(x[1])], x[0])))
# retention
big = lambda e: e['properties']['amount'] > 50
for kind, since, look, adds in [('retention_first_time', None, 8, False), ('retention_recurring', None, 8, False), (None, '-12d', 5, False), ('retention_recurring', '-20d', 6, True), ('retention_first_ever_occurrence', '-20d', 6, False), ('retention_first_time', '-9d', 12, False)]:
    ever = kind == 'retention_first_ever_occurrence'; target = {'id': 'view', 'type': 'events', **({'properties': [{'key': 'amount', 'value': 50, 'operator': 'gt', 'type': 'event'}]} if ever else {})}
    r = ask({'kind': 'RetentionQuery', **({'dateRange': {'date_from': since}} if since else {}), 'retentionFilter': {'period': 'Day', 'totalIntervals': look, 'targetEntity': target, 'returningEntity': {'id': 'pay', 'type': 'events'}, **({'retentionType': kind} if kind else {}), **({'cumulative': True} if adds else {})}})
    n = int(since[1:-1]) + 1 if since else look; ds = [(today - dt.timedelta(days=n - 1 - i)).date() for i in range(n)]; seen = collections.defaultdict(set); back = collections.defaultdict(set)
    for e in ev:
        if e['event'] == 'view': seen[e['distinct_id']].add(e['t'].date())
        if e['event'] == 'pay': back[e['distinct_id']].add(e['t'].date())
    if kind == 'retention_first_time': seen = {k: {min(v)} for k, v in seen.items()}
    if ever:
        first = {}
        for e in sorted(ev, key=lambda e: e['t']):
            if e['event'] == 'view': first.setdefault(e['distinct_id'], []).append(e)
        # Of two in the same millisecond, either may be the first.
        seen = {p: {es[0]['t'].date()} for p, es in first.items() if big(es[0])}; unsure = {p for p, es in first.items() if len(es) > 1 and es[1]['t'] == es[0]['t'] and big(es[0]) != big(es[1])}
        if unsure: print('     (the first moment of', len(unsure), 'people has two)')
    def came(p, i, k): return any(i + j < n and ds[i + j] in back[p] for j in (range(k, look) if adds else [k]))
    want = [[sum(d in v for v in seen.values())] + [sum(d in v and came(p, i, k) for p, v in seen.items()) for k in range(1, look)] for i, d in enumerate(ds)]; got = [[v['count'] for v in x['values']] for x in r]
    if ever and unsure: check(f'{kind} {since or ""}', all(abs(a - b) <= len(unsure) for x, y in zip(got, want) for a, b in zip(x, y)), True)
    else: check(f'{kind} {since or ""}{" cumulative" if adds else ""}', got, want)
    check('  its days', [x['date'][:10] for x in r], [str(d) for d in ds])
# What can't be done is refused, and not left out.
def refused(q):
    c = http.client.HTTPConnection('127.0.0.1', PORT); c.request('POST', '/api/projects/1/query/', json.dumps({'query': q}), {'Authorization': 'Bearer k'}); r = c.getresponse(); return r.status == 400 and bool(json.loads(r.read())['detail'])
T_, F_, R_ = {'kind': 'TrendsQuery', 'series': [node('view')]}, {'kind': 'FunnelsQuery', 'series': [node('view'), node('pay')]}, {'kind': 'RetentionQuery', 'retentionFilter': {}}
no = [*({**T_, 'compareFilter': x} for x in [[], {'compare': 'yes'}, {'comapre': True}, {'compare': True, 'compare_to': '-0d'}]),
    *({**T_, 'compareFilter': {'compare': True, 'compare_to': offset}} for offset in [1, {}, '', '1w', '-1', '-2x', '-d', '--1d', '-100001d']),
    {**T_, 'dateRange': {'date_from': '2024-02-29', 'date_to': '2024-02-27'}, 'compareFilter': {'compare': True, 'compare_to': '-1d'}},
    {**paired, 'funnelsFilter': {'funnelVizType': 'flow'}}, {**paired, 'dateRange': {'date_from': 'all'}},
    {**paired, 'breakdownFilter': {'breakdown': 'store', 'breakdown_limit': 1}}, {**paired, 'compareFilter': {'compare': 1}},
    {**R_, 'compareFilter': {'compare': True}},
    {**T_, 'dateRange': {'daysOfWeek': [1, 2]}}, {**T_, 'dateRange': {'excludeIncompletePeriods': True}}, {**T_, 'aggregation_group_type_index': 0}, {**T_, 'trendsFilter': {'display': 'BoxPlot'}}, {**T_, 'trendsFilter': {'formulas': ['A +']}}, {**T_, 'trendsFilter': {'formula': 'C'}}, {**T_, 'trendsFliter': {}}, {**T_, 'conversionGoal': {'actionId': 1}}, {**T_, 'interval': 'fortnight'}, {**T_, 'series': [node('view', math='weekly_active')]}, {**T_, 'series': [node('view', math='avg', math_property='$session_duration')]}, {**T_, 'breakdownFilter': {'breakdown': 'amount', 'breakdown_histogram_bin_count': 5}}, {**T_, 'breakdownFilter': {'breakdown': 'x', 'breakdown_type': 'session'}},
    *({**T_, 'dateRange': {'date_from': d}, 'compareFilter': {'compare': True, 'compare_to': '-1w'}} for d in ['2024-02-31', ' 2024-02-31', '2024/02/31']),
    *({**F_, 'funnelsFilter': x} for x in [{'exclusions': [{'event': 'add', 'funnelFromStep': 0, 'funnelToStep': 1}]}, {'funnelVizType': 'time_to_convert'}, {'funnelVizType': 'trends'}, {'funnelOrderType': 'strict'}, {'funnelAggregateByHogQL': 'properties.$session_id'}, {'funnelWindow': 5}]), {**F_, 'breakdownFilter': {'breakdown': 'browser'}, 'funnelsFilter': {'breakdownAttributionType': 'step', 'breakdownAttributionValue': 1}}, {**F_, 'series': [node('view'), node('pay', optionalInFunnel=True)]}, {**F_, 'series': [node('view', math='first_time_for_user'), node('pay')]},
    *({**R_, 'retentionFilter': x} for x in [{'minimumOccurrences': 2}, {'timeWindowMode': '24_hour_windows'}, {'retentionCustomBrackets': [1, 3]}, {'aggregationType': 'sum', 'aggregationProperty': 'amount'}, {'targetEntity': {'id': 5, 'type': 'actions'}}, {'period': 'Fortnight'}, {'retentionType': 'retention_sometimes'}]), {**R_, 'breakdownFilter': {'breakdown': 'browser'}}]
check('refused', [q for q in no if not refused(q)], [])
p.terminate(); p.wait(); shutil.rmtree(D); sys.exit(bool(failed))
