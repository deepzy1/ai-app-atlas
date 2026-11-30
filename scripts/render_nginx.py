"""Render reviewed templates locally; installing them is a separate explicit step."""
import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--domain', required=True)
    parser.add_argument('--port', type=int, default=8008)
    parser.add_argument('--tls', action='store_true')
    parser.add_argument('--output', type=Path, default=ROOT / 'deploy/generated')
    args = parser.parse_args()
    if (not re.fullmatch(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}', args.domain)
            or not 1024 <= args.port <= 65535):
        parser.error('Use a lowercase DNS hostname and port 1024..65535')
    args.output.mkdir(parents=True, exist_ok=True)
    for source, destination in [('https.conf' if args.tls else 'http.conf', 'atlas.conf'), ('proxy.conf', 'atlas-proxy.conf')]:
        content = (ROOT / 'deploy/nginx' / source).read_text().replace('__DOMAIN__', args.domain).replace('__PORT__', str(args.port))
        (args.output / destination).write_text(content)
    print(f'Rendered configuration in {args.output}; review and run nginx -t before reload')

if __name__ == '__main__':
    main()
