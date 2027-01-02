"""Erases people while it gets killed again and again, until it says that it is done. Then no file may hold anything of them, as text or
as the bytes of a UUID, and everybody else must be as before:
python3 bench/erase.py ./bloodstat [people]"""
import http.client, json, os, random, re, shutil, signal, subprocess, sys, tempfile, time, uuid
port, folder, times = int(os.environ.get('PORT', 7874)), tempfile.mkdtemp(), int((sys.argv[2:] or [20])[0]); data = folder + '/data'; random.seed(7)
def call(method, path, body=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=60); c.request(method, path, body and json.dumps(body), {'Authorization': 'Bearer key_erase', 'Content-Type': 'application/json'})
    r = c.getresponse(); text = r.read()
    if r.status >= 300: sys.exit(f'{method} {path}: {r.status} {text[:300]}')
    return json.loads(text) if text[:1] in b'{[' else text
def start():
    p = subprocess.Popen([sys.argv[1], '--data', data, '--port', str(port)], stdout=open(folder + '/out', 'w'), stderr=subprocess.STDOUT, env={**os.environ, 'BLOODSTAT_KEY': 'key_erase'})
    while True:
        try: call('GET', '/health'); return p
        except OSError:
            if p.poll() is not None: sys.exit('It does not start: ' + open(folder + '/out').read())
            time.sleep(.02)
def erase(*args): return subprocess.run([sys.argv[1], 'erase', *args, '--data', data], capture_output=True, text=True)
def others(gone):
    r = subprocess.run([sys.argv[1], 'ask', 'SELECT distinct_id, person_id, count(), sum(properties.n), min(timestamp), max(timestamp), uniq($session_id) FROM events GROUP BY distinct_id, person_id LIMIT 1000000', '--json', '--data', data], capture_output=True, text=True)
    if r.returncode: sys.exit('ask: ' + r.stderr)
    return sorted(json.dumps(row) for row in json.loads(r.stdout) if row[0] not in gone)
def traces(person):
    words = [w.encode() for w in person] + [uuid.UUID(person[0]).bytes]
    return [os.path.join(at, f) for at, _, files in os.walk(data) for f in files if any(w in open(os.path.join(at, f), 'rb').read() for w in words)]

# Everybody comes as an anonymous UUID first and with an email address later. Some have a recording, a click and a place on a fixed list.
people = [(str(uuid.uuid4()), f'person{i}@customer.example', f'Name{i}x') for i in range(1500)]; now = time.time()
p = start(); token = re.search(r'phc_\w+', open(folder + '/out').read())[0]; events = []
def event(name, who, **properties): return {'uuid': str(uuid.uuid4()), 'event': name, 'distinct_id': who, 'timestamp': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(now - random.randrange(20 * 86400))), 'properties': properties}
for anon, mail, name in people:
    session = str(uuid.uuid4())
    events += [event('$pageview', anon, n=random.randrange(99), **{'$session_id': session}) for _ in range(60)] + [event('$identify', mail, **{'$anon_distinct_id': anon, '$set': {'email': mail, 'name': name}})]
    events += [event('bought', mail, n=random.randrange(99), text='x' * random.randrange(80), **{'$session_id': session}) for _ in range(60)]
for i in range(0, len(events), 2000): call('POST', '/batch/', {'api_key': token, 'batch': events[i:i + 2000]})
for anon, mail, _ in people[:times + 21]:
    call('POST', '/batch/', {'api_key': token, 'batch': [{'uuid': str(uuid.uuid4()), 'event': '$$heatmap', 'distinct_id': mail, 'properties': {'$viewport_width': 1600, '$viewport_height': 800, '$heatmap_data': {'https://a.example/': [{'x': 160, 'y': 16, 'target_fixed': False, 'type': 'click'}]}}}]})
    call('POST', '/s/', {'event': '$snapshot', 'api_key': token, 'properties': {'token': token, 'distinct_id': anon, '$session_id': str(uuid.uuid4()), '$snapshot_data': [{'type': 4, 'data': {'href': 'https://a.example/'}, 'timestamp': int(now * 1000)}]}})
call('POST', '/api/projects/1/cohorts/', {'name': 'Fixed', 'is_static': True, '_create_static_person_ids': [call('GET', '/api/projects/1/persons/?distinct_id=' + mail)['results'][0]['uuid'] for _, mail, _ in people[:times + 1]]})
time.sleep(1.5); refused = erase(people[0][1], '--yes').returncode == 1; p.terminate(); p.wait()

bad = [] if refused else ['It erased while the server ran.']
if not traces(people[0]): bad.append('The search finds nothing even before.')
# What a kill leaves while a file is written. It is rare to hit that moment, so here is one for sure.
for at in ('parts', 'lists'): name = os.listdir(f'{data}/{at}')[0]; shutil.copy(f'{data}/{at}/{name}', f'{data}/{at}/.{name}.blood-tmp-1')
first = people[times]; t = time.time(); erase(first[1], '--yes'); took = time.time() - t; gone, kills, pieces = set(first), 0, 0
if traces(first): bad.append(f'{first[1]} is still in {traces(first)}')
for person in people[:times]:
    gone |= set(person); before = others(gone)
    for attempt in range(7):
        q = subprocess.Popen([sys.argv[1], 'erase', person[1], '--yes', '--data', data], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try: q.wait(60 if attempt == 6 else random.uniform(0, took * 1.2)); break
        except subprocess.TimeoutExpired: q.send_signal(signal.SIGKILL); q.wait(); kills += 1; pieces += any('.blood-tmp-' in f for _, _, files in os.walk(data) for f in files)
    if traces(person): bad.append(f'{person[1]} is still in {traces(person)}')
    if others(()) != before: bad.append(f'Others changed with {person[1]}.')
p = start(); left = sum(r['count'] for r in call('GET', '/api/heatmap/?limit=0&date_from=-1d')['results']); p.terminate(); p.wait()
if left != 20: bad.append(f'{left} clicks are left, not 20.')
print(f'{len(events):,} events of {len(people):,} people. {times + 1} erased, {kills} kills on the way, {pieces} of them with a file half written, {took:.2f} s for one. ' + ('Nothing of them is left, and all others are as before.' if not bad else 'Wrong: ' + ' '.join(bad)))
shutil.rmtree(folder); sys.exit(bool(bad))
