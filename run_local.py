"""Start Mythos-Zero as a local live endpoint.

Usage:
    python3 run_local.py              # prints a fresh local key
    python3 run_local.py my-key       # use a local key you choose

The key is local only: it lives in this process, is printed so it can
be pasted into an API tester app as the X-Sovereign-Key header, and is
never written to a file. The endpoint binds loopback by default —
this device talking to itself — and prints its base URL at startup.
Set HOST=0.0.0.0 in the environment only to answer other devices on
the same local network.
"""
import os
import secrets
import sys

if len(sys.argv) > 1:
    os.environ['ACCESS_KEY'] = sys.argv[1]
elif not os.environ.get('ACCESS_KEY'):
    os.environ['ACCESS_KEY'] = secrets.token_hex(8)

os.environ.setdefault('MYTHOS_ENV', 'production')

from app import app  # noqa: E402

if __name__ == '__main__':
    host = os.environ.get('HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', 8000))
    print('Mythos-Zero local live endpoint')
    print(f'Base URL: http://{host}:{port}')
    print(f"X-Sovereign-Key: {os.environ['ACCESS_KEY']}")
    print('Leave this running. Stop with Ctrl-C.')
    app.run(host=host, port=port)
