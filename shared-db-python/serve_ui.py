"""Run the Django-backed DONE academy on localhost."""

import argparse
import errno
import sys
from pathlib import Path


DEFAULT_PORT = 8765
BIND_ERRORS = {errno.EACCES, errno.EADDRINUSE, 10013, 10048}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, help=f"Local port (defaults to {DEFAULT_PORT}; 0 picks a free port).")
    args = parser.parse_args()
    port = DEFAULT_PORT if args.port is None else args.port
    if not 0 <= port <= 65535:
        parser.error("--port must be between 0 and 65535.")

    try:
        from django.contrib.staticfiles.handlers import StaticFilesHandler
        from django.core.servers.basehttp import ThreadedWSGIServer, WSGIRequestHandler
    except ModuleNotFoundError as error:
        if error.name != "django":
            raise
        parser.exit(1, "Run this script with the parent project's Django environment.\n")

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from config.wsgi import application

    try:
        server = ThreadedWSGIServer(("127.0.0.1", port), WSGIRequestHandler)
    except OSError as error:
        if error.errno not in BIND_ERRORS:
            raise
        if args.port is not None:
            parser.exit(1, f"Cannot listen on port {port}. Try --port 0 to pick a free port.\n")
        print(f"Port {port} is unavailable. Picking a free port.", flush=True)
        server = ThreadedWSGIServer(("127.0.0.1", 0), WSGIRequestHandler)

    with server:
        server.set_app(StaticFilesHandler(application))
        print(f"DONE UI at http://127.0.0.1:{server.server_port}/app/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
