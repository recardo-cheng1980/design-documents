#!/usr/bin/env python3
"""DUT read-only SFP check; temporary synthetic session for HTTPS GET only.

Run as root via debug-iq9-remote: python3 verify-web-cli.py.
Does not insert modules, write I2C registers or alter service configuration.
"""
import datetime
import json
import os
import pathlib
import re
import secrets
import ssl
import subprocess
import time
import urllib.error
import urllib.request

out = {'time': datetime.datetime.now().astimezone().isoformat(),
       'scope': 'DUT HTTPS GET with synthetic session and real CLI; no module present',
       'checks': [], 'operations': []}
token = secrets.token_hex(16)
session = pathlib.Path('/tmp/jst_sess_' + token)
gone = pathlib.Path('/tmp/jst_gone_' + token)
opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({}),
    urllib.request.HTTPSHandler(context=ssl._create_unverified_context()))


def request(authenticated):
    headers = {'X-Requested-With': 'XMLHttpRequest'}
    if authenticated:
        headers['Cookie'] = 'JSTTOKEN=' + token
    req = urllib.request.Request('https://127.0.0.1/jstapi/sfp_status.jst', headers=headers)
    try:
        response = opener.open(req, timeout=12)
    except urllib.error.HTTPError as exc:
        response = exc
    with response:
        return {'http': response.status, 'body': json.loads(response.read())}


try:
    out['unauthenticated'] = request(False)
    now = int(time.time())
    fd = os.open(session, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump({'loginuser': 'sr0254_readonly_review', 'userrole': 'admin',
                   '_ts': now, 'login_time': now, 'must_change_password': 0}, stream)
    out['authenticated_fixture'] = request(True)
    p = subprocess.run(['dmcli', 'eRT', 'getv', 'Device.X_WNC_SFP.'],
                       text=True, capture_output=True, timeout=15)
    out['operations'].append({'argv': ['dmcli', 'eRT', 'getv', 'Device.X_WNC_SFP.'],
                              'exit': p.returncode, 'stdout': p.stdout, 'stderr': p.stderr})
    assert 'Execution succeed' in p.stdout, 'CLI failed'
    plain = re.sub(r'\x1b\[[0-9;]*m', '', p.stdout)
    values = dict(re.findall(r'name:\s*(Device\.X_WNC_SFP\.[^\s]+)\s+type:\s*\w+,\s*value:([^\n]*)', plain))
    values = {key: value.strip() for key, value in values.items()}
    data = out['authenticated_fixture']['body'].get('data', {})
    pairs = {'interface': 'Interface.NetDev', 'vendor': 'Vendor', 'model': 'PartNumber',
             'serial': 'SerialNumber', 'temperature': 'DDM.Temperature',
             'voltage': 'DDM.Voltage', 'tx_power': 'DDM.TxPower',
             'rx_power': 'DDM.RxPower', 'speed': 'LinkSpeed'}
    for field, suffix in pairs.items():
        expected = values.get('Device.X_WNC_SFP.' + suffix)
        out['checks'].append({'field': field, 'cli': expected, 'web': data.get(field),
                              'matched': expected is not None and expected == data.get(field)})
    for field, suffix in [('present', 'ModulePresent'), ('ddm_supported', 'DDM.Supported')]:
        expected = values.get('Device.X_WNC_SFP.' + suffix) == 'true'
        out['checks'].append({'field': field, 'cli': expected, 'web': data.get(field),
                              'matched': expected == data.get(field)})
    out['cli_status'] = values.get('Device.X_WNC_SFP.Status')
    out['authentication_rejection_pass'] = out['unauthenticated']['http'] == 401
    out['web_cli_parity_pass'] = out['authenticated_fixture']['http'] == 200 and all(x['matched'] for x in out['checks'])
    out['live_ddmi_readings_verified'] = bool(data.get('present') and data.get('ddm_supported'))
    out['limits'] = ['Synthetic session does not test real account login or LAN path',
                    'Loopback HTTPS uses a verification-disabled TLS context; endpoint trust is not tested',
                    'Zero readings with absent/unsupported module are placeholders, not valid diagnostics']
except Exception as exc:
    out['error'] = type(exc).__name__ + ': ' + str(exc)
finally:
    session.unlink(missing_ok=True)
    gone.unlink(missing_ok=True)
    out['temporary_session_removed'] = not session.exists() and not gone.exists()
    p = subprocess.run(['systemctl', 'is-active', 'ccsp-sfp-agent.service', 'CcspWebUI.service'],
                       capture_output=True, text=True, timeout=12)
    out['services_after'] = p.stdout.splitlines()
print(json.dumps(out))
