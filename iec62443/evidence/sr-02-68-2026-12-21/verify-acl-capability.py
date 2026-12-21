#!/usr/bin/env python3
"""DUT-only T68.1-T68.6; run as root: python3 verify-acl-capability.py.

Fixture CLI changes are backed up and restored in finally. No private material
is printed. See README and paired review for scope and runtime side effects.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

EXT, CTL = 'sr68-ext', 'sr68-ctl'
EXIF, CTIF = 'sr68ext0', 'sr68ctl0'
CONFIG = Path('/nvram/zone_firewall.json')
OUT = {'id': 'SR-02-68', 'started': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
       'journal_since': time.strftime('%Y-%m-%d %H:%M:%S'),
       'operations': [], 'tests': [], 'cleanup': {}, 'passed': False}
zones, policies, namespaces = [], [], []
server = None
backup_dir = None
original = None
dirty = False
baseline_services = {}
baseline_policy = ''


def command(args, timeout=12, required=True, record=True):
    p = subprocess.run(args, text=True, capture_output=True, timeout=timeout)
    r = {'argv': args, 'exit': p.returncode, 'stdout': p.stdout, 'stderr': p.stderr}
    if record:
        OUT['operations'].append(r)
    if required and p.returncode:
        raise RuntimeError('command failed: ' + repr(args) + ' ' + p.stderr[-500:])
    return r


def dm(*args):
    # This DUT's dmcli returns 1 for successful operations too; require the
    # explicit execution result and later verify the effective nft/data path.
    r = command(['dmcli', 'eRT', *args], required=False)
    if 'Execution succeed' not in r['stdout'] or re.search(r'Execution fail', r['stdout'], re.I):
        raise RuntimeError('CLI rejected: ' + repr(args) + ' ' + r['stdout'][-700:])
    return r['stdout']


def add(table, collection):
    global dirty
    dirty = True
    text = dm('addtable', 'Device.X_WNC_Firewall.' + table + '.')
    m = re.search(r'instance\s+(?:number|num|id)\s*[:=]?\s*(\d+)', text, re.I)
    if not m:
        m = re.search(r'Device\.X_WNC_Firewall\.' + re.escape(table) + r'\.(\d+)\.\s+is added', text)
    if not m:
        raise RuntimeError('cannot parse added instance: ' + text)
    ident = int(m[1])
    collection.append(ident)
    return ident


def setval(table, ident, field, kind, value):
    dm('setv', 'Device.X_WNC_Firewall.%s.%d.%s' % (table, ident, field), kind, str(value))


def policy(action, priority, ports='', dest='198.18.69.0/29'):
    ident = add('InterZonePolicy', policies)
    setval('InterZonePolicy', ident, 'Enable', 'bool', 'false')
    fields = {'SourceZone': ('string', 'SR68_EXT'), 'DestZone': ('string', 'SR68_CTL'),
              'SourceIP': ('string', '198.18.68.2/32'), 'DestIP': ('string', dest),
              'Protocol': ('string', 'tcp'), 'DestPort': ('string', ports),
              'Action': ('string', action), 'Priority': ('uint', priority)}
    for field, (kind, value) in fields.items():
        setval('InterZonePolicy', ident, field, kind, value)
    setval('InterZonePolicy', ident, 'Enable', 'bool', 'true')
    return ident


def rules():
    return json.loads(command(['nft', '-j', 'list', 'chain', 'inet', 'zone_firewall',
                               'forward_zone_policy'], record=False)['stdout'])['nftables']


def rule(ident):
    return [x['rule'] for x in rules() if x.get('rule', {}).get('comment') == 'zone_policy_' + str(ident)]


def settle(ident, present=True):
    dm('setv', 'Device.X_WNC_Firewall.TriggerApply', 'bool', 'true')
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        found = rule(ident)
        if bool(found) == present:
            return found
        time.sleep(.3)
    raise RuntimeError('generated policy did not settle: ' + str(ident))


def packets(ident):
    return sum(e['counter']['packets'] for r in rule(ident) for e in r['expr'] if 'counter' in e)


def sessions(stage, blocked):
    cases = [('smtp', '198.18.69.2', 25), ('submission', '198.18.69.2', 587),
             ('messaging', '198.18.69.2', 5222), ('restricted_https', '198.18.69.2', 443),
             ('allowed_port', '198.18.69.2', 8443), ('allowed_ip_https', '198.18.69.3', 443)]
    start = 40000 + len(OUT['tests']) * 10
    program = '''import socket,json
cases=%r
out=[]
for i,(name,ip,port) in enumerate(cases):
 s=socket.socket();s.settimeout(1.2);s.bind(('198.18.68.2',%d+i))
 payload=('SR68:'+name).encode();ok=False;error=''
 try:
  s.connect((ip,port));s.sendall(payload);ok=(s.recv(128)==payload)
 except OSError as e:error=type(e).__name__+': '+str(e)
 finally:s.close()
 out.append({'case':name,'ip':ip,'port':port,'source_port':%d+i,'connected_and_echoed':ok,'error':error})
print(json.dumps(out))
''' % (cases, start, start)
    r = command(['ip', 'netns', 'exec', EXT, 'python3', '-c', program], timeout=18, record=False)
    rows = json.loads(r['stdout'])
    for i, row in enumerate(rows):
        expected = not (blocked and i < 4)
        row['stage'] = stage
        row['expected_connected'] = expected
        row['passed'] = row['connected_and_echoed'] == expected
        if not expected:
            row['passed'] = row['passed'] and 'TimeoutError' in row['error']
        OUT['tests'].append(row)
    if not all(x['passed'] for x in rows):
        raise RuntimeError('session expectation failed: ' + json.dumps(rows))


def interrupted(signum, frame):
    raise RuntimeError('bounded execution interrupted by signal ' + str(signum))


try:
    signal.signal(signal.SIGALRM, interrupted)
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    signal.alarm(210)
    assert os.geteuid() == 0, 'root required'
    for binary in ['ip', 'nft', 'dmcli', 'python3', 'systemctl']:
        assert shutil.which(binary), binary + ' missing'
    assert Path('/proc/sys/net/ipv4/ip_forward').read_text().strip() == '1', 'forwarding disabled'
    existing_ns = command(['ip', 'netns', 'list'])['stdout']
    assert EXT not in existing_ns and CTL not in existing_ns, 'fixture namespace exists'
    for interface in [EXIF, CTIF, 'sr68ep0', 'sr68cp0']:
        assert not Path('/sys/class/net', interface).exists(), 'fixture interface exists'
    routes = command(['ip', 'route', 'show', 'table', 'all'])['stdout']
    assert '198.18.68.' not in routes and '198.18.69.' not in routes, 'fixture route conflict'
    original = CONFIG.read_bytes()
    config = json.loads(original)
    assert not any(z.get('name') in ['SR68_EXT', 'SR68_CTL'] for z in config.get('zones', [])), 'fixture zone exists'
    OUT['configuration_before_sha256'] = hashlib.sha256(original).hexdigest()
    OUT['original_review_metadata'] = config.get('default_rules_review')
    baseline_policy = dm('getv', 'Device.X_WNC_Firewall.InterZonePolicy.')
    OUT['baseline_policy'] = baseline_policy
    for service in ['ccsp-zone-firewall.service', 'otit-zones.service', 'kms-cert-manager.service',
                    'kms-mqtt-trigger-idevid.service', 'CcspWebUI.service']:
        baseline_services[service] = command(['systemctl', 'is-active', service], required=False)['stdout'].strip()
    assert baseline_services['ccsp-zone-firewall.service'] == 'active', 'firewall inactive'
    OUT['baseline_services'] = baseline_services
    backup_dir = Path(tempfile.mkdtemp(prefix='sr68-', dir='/run'))
    shutil.copy2(CONFIG, backup_dir / 'original.json')
    for ns in [EXT, CTL]:
        command(['ip', 'netns', 'add', ns]); namespaces.append(ns)
        command(['ip', '-n', ns, 'link', 'set', 'lo', 'up'])
    for host, peer, ns, hostaddr, peeraddr in [
        (EXIF, 'sr68ep0', EXT, '198.18.68.1/30', '198.18.68.2/30'),
        (CTIF, 'sr68cp0', CTL, '198.18.69.1/29', '198.18.69.2/29')]:
        command(['ip', 'link', 'add', host, 'type', 'veth', 'peer', 'name', peer])
        command(['ip', 'link', 'set', peer, 'netns', ns])
        command(['ip', 'addr', 'add', hostaddr, 'dev', host])
        command(['ip', 'link', 'set', host, 'up'])
        command(['ip', '-n', ns, 'addr', 'add', peeraddr, 'dev', peer])
        command(['ip', '-n', ns, 'link', 'set', peer, 'up'])
        command(['ip', '-n', ns, 'route', 'add', 'default', 'via', hostaddr.split('/')[0]])
    command(['ip', '-n', CTL, 'addr', 'add', '198.18.69.3/29', 'dev', 'sr68cp0'])
    for name, iface in [('SR68_EXT', EXIF), ('SR68_CTL', CTIF)]:
        ident = add('Zone', zones)
        for field, kind, value in [('Name', 'string', name), ('Interfaces', 'string', iface),
                                   ('DefaultAction', 'string', 'DROP'), ('Enable', 'bool', 'true')]:
            setval('Zone', ident, field, kind, value)
    allow = policy('ACCEPT', 20)
    settle(allow)
    OUT['allow_rule'] = rule(allow)
    server_program = '''import socket,selectors,pathlib
sel=selectors.DefaultSelector()
for ip,ports in [('198.18.69.2',[25,587,5222,443,8443]),('198.18.69.3',[443])]:
 for port in ports:
  s=socket.socket();s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);s.bind((ip,port));s.listen(8);s.setblocking(False);sel.register(s,selectors.EVENT_READ)
pathlib.Path(%r).write_text('ready')
while True:
 for key,ev in sel.select(1):
  c,addr=key.fileobj.accept();c.settimeout(1)
  try:c.sendall(c.recv(128))
  except OSError:pass
  finally:c.close()
''' % str(backup_dir / 'ready')
    server = subprocess.Popen(['ip', 'netns', 'exec', CTL, 'python3', '-c', server_program],
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    for _ in range(30):
        if (backup_dir / 'ready').exists(): break
        if server.poll() is not None: raise RuntimeError('listener failed: ' + server.stderr.read())
        time.sleep(.1)
    assert (backup_dir / 'ready').exists(), 'listener not ready'
    sessions('baseline_allow', False)
    deny = policy('DROP', 10, '25,587,5222,443', '198.18.69.2/32')
    settled = settle(deny)
    OUT['drop_rule'] = settled
    assert any('drop' in x for r in settled for x in r['expr']), 'missing DROP verdict'
    before = packets(deny)
    sessions('restriction_enabled', True)
    after = packets(deny)
    OUT['drop_counter'] = {'before': before, 'after': after, 'delta': after-before}
    assert after-before >= 4, 'DROP rule counter did not match blocked sessions'
    # HitCount is cached and normally refreshed every 60 seconds. Request the
    # supported explicit refresh and wait for its asynchronous worker.
    dm('setv', 'Device.X_WNC_Firewall.RefreshHitCount', 'bool', 'true')
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        hit = dm('getv', 'Device.X_WNC_Firewall.InterZonePolicy.%d.HitCount' % deny)
        match = re.search(r'value:\s*(\d+)', hit)
        if match and int(match[1]) >= after: break
        time.sleep(.2)
    assert match and int(match[1]) >= after, 'CLI HitCount did not refresh to nft counter'
    OUT['cli_hitcount'] = hit
    OUT['cli_hitcount_matches_nft'] = int(match[1]) == after
    setval('InterZonePolicy', deny, 'Enable', 'bool', 'false')
    settle(deny, False)
    sessions('restriction_disabled', False)
    setval('InterZonePolicy', deny, 'Enable', 'bool', 'true')
    settle(deny)
    sessions('restriction_reenabled', True)
    OUT['passed'] = True
except Exception as exc:
    OUT['error'] = type(exc).__name__ + ': ' + str(exc)
finally:
    signal.alarm(0)
    for sig in [signal.SIGTERM, signal.SIGINT]: signal.signal(sig, signal.SIG_IGN)
    cleanup_errors = []
    if server:
        try:
            server.terminate(); server.wait(timeout=3)
        except Exception:
            server.kill(); server.wait(timeout=3)
    if dirty:
        for table, ids in [('InterZonePolicy', policies), ('Zone', zones)]:
            for ident in reversed(ids):
                try: dm('deltable', 'Device.X_WNC_Firewall.%s.%d.' % (table, ident))
                except Exception as exc: cleanup_errors.append(str(exc))
        try:
            assert backup_dir and original is not None
            cleaned = json.loads(CONFIG.read_bytes())
            expected = json.loads(original)
            cleaned.pop('default_rules_review', None)
            expected.pop('default_rules_review', None)
            if cleaned != expected:
                raise RuntimeError('concurrent or unexpected configuration change; original backup retained, current values preserved')
            temp = CONFIG.with_name('zone_firewall.sr68-restore.tmp')
            shutil.copy2(backup_dir / 'original.json', temp)
            os.replace(temp, CONFIG)
            command(['systemctl', 'restart', 'ccsp-zone-firewall.service'], timeout=30)
            for _ in range(40):
                r = command(['dmcli', 'eRT', 'getv', 'Device.X_WNC_Firewall.InterZonePolicy.'], required=False, record=False)
                if 'Execution succeed' in r['stdout']: break
                time.sleep(.25)
            OUT['cleanup']['config_semantically_restored'] = json.loads(CONFIG.read_bytes()) == json.loads(original)
            OUT['cleanup']['review_metadata_restored'] = json.loads(CONFIG.read_bytes()).get('default_rules_review') == json.loads(original).get('default_rules_review')
            OUT['policy_after_cleanup'] = r['stdout']
        except Exception as exc: cleanup_errors.append(str(exc))
    for interface in [EXIF, CTIF]:
        if Path('/sys/class/net', interface).exists():
            try: command(['ip', 'link', 'del', interface])
            except Exception as exc: cleanup_errors.append(str(exc))
    for ns in reversed(namespaces):
        try: command(['ip', 'netns', 'del', ns])
        except Exception as exc: cleanup_errors.append(str(exc))
    current_ns = command(['ip', 'netns', 'list'], required=False, record=False)['stdout']
    OUT['cleanup']['namespaces_removed'] = all(ns not in current_ns for ns in namespaces)
    OUT['cleanup']['interfaces_removed'] = all(not Path('/sys/class/net', x).exists() for x in [EXIF, CTIF])
    current_services = {s: command(['systemctl', 'is-active', s], required=False, record=False)['stdout'].strip() for s in baseline_services}
    OUT['services_after_cleanup'] = current_services
    OUT['cleanup']['services_restored'] = current_services == baseline_services
    try:
        chain = command(['nft', '-a', 'list', 'chain', 'inet', 'zone_firewall', 'forward_zone_policy'], record=False)['stdout']
        OUT['forward_policy_after_cleanup'] = chain
        OUT['cleanup']['test_policy_rules_removed'] = all('zone_policy_' + str(i) + '"' not in chain for i in policies)
        OUT['cleanup']['test_zone_names_removed'] = 'SR68_' not in command(['nft', 'list', 'table', 'inet', 'zone_firewall'], record=False)['stdout']
        OUT['journal'] = command(['journalctl', '-u', 'ccsp-zone-firewall.service', '--since', OUT['journal_since'], '-n', '80', '--no-pager'], required=False, record=False)['stdout']
        OUT['selinux_mode'] = command(['getenforce'], required=False, record=False)['stdout'].strip()
        kernel = command(['journalctl', '-k', '--since', OUT['journal_since'], '--no-pager', '-o', 'cat'], required=False, record=False)
        avcs = [line for line in kernel['stdout'].splitlines() if 'avc:' in line.lower() and 'denied' in line.lower()]
        OUT['avc_diagnostics'] = {'journal_exit': kernel['exit'], 'journal_error': kernel['stderr'],
                                  'denial_records': len(avcs), 'excluded_from_apply_status': True}
    except Exception as exc: cleanup_errors.append(str(exc))
    OUT['cleanup_errors'] = cleanup_errors
    if backup_dir and not cleanup_errors: shutil.rmtree(backup_dir)
    if cleanup_errors or not all(OUT['cleanup'].values()): OUT['passed'] = False
    OUT['finished'] = time.strftime('%Y-%m-%dT%H:%M:%S%z')
    print('SR68_RESULT=' + json.dumps(OUT, ensure_ascii=False), flush=True)
sys.exit(0 if OUT['passed'] else 1)
