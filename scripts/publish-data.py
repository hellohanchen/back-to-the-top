"""Publish only aggregated public-chain metrics, then verify the hosted snapshot."""
import json
import os
from pathlib import Path
import sys
import subprocess


def publish(config):
    origin = config['SITE_URL'].rstrip('/')
    if origin != 'https://back-to-the-top-han.han110656.chatgpt.site':
        raise ValueError('Unexpected publishing destination')
    body = Path('public/data/daily.json').read_bytes()
    data = json.loads(body)
    headers = {'Content-Type':'application/json','Authorization':'Bearer '+config['DATA_WRITE_KEY'],
               'OAI-Sites-Authorization':'Bearer '+config['SITES_SERVICE_TOKEN']}
    def request_json(url, method='GET', headers=None, body_path=None):
        # Keep credentials off process arguments and out of diagnostics.
        options = [f'url = {json.dumps(url)}', f'request = {json.dumps(method)}']
        for name, value in (headers or {}).items():
            options.append('header = ' + json.dumps(name + ': ' + value))
        if body_path:
            options.append('data-binary = ' + json.dumps('@' + body_path))
        result = subprocess.run(
            ['curl', '--silent', '--show-error', '--max-time', '60',
             '--write-out', '\n%{http_code}', '--config', '-'],
            input='\n'.join(options), text=True, capture_output=True, timeout=65)
        payload, _, status = result.stdout.rpartition('\n')
        if result.returncode or not status.startswith('2'):
            raise RuntimeError(f'Hosted request failed (curl={result.returncode}, HTTP={status})')
        return json.loads(payload)
    receipt = request_json(origin+'/api/data', 'POST', headers, 'public/data/daily.json')
    hosted = request_json(origin+'/data/daily.json?verify='+data['generatedAt'],
                          headers={'OAI-Sites-Authorization': headers['OAI-Sites-Authorization']})
    if hosted != data:
        raise RuntimeError('Hosted data differs from the published snapshot')
    print(f"Verified hosted data: {receipt['completedDays']} complete days through {receipt['throughDate']}")

if __name__=='__main__':
    if '--stdin-credentials' in sys.argv:
        import termios
        if sys.stdin.isatty():
            settings=termios.tcgetattr(sys.stdin);settings[3]&=~termios.ECHO;termios.tcsetattr(sys.stdin,termios.TCSANOW,settings)
        print('Ready for publishing credentials on stdin (hidden)',flush=True)
        config=json.loads(sys.stdin.readline())
    else:
        config={k:os.environ[k] for k in ('SITE_URL','DATA_WRITE_KEY','SITES_SERVICE_TOKEN')}
    publish(config)
