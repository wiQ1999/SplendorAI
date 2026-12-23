import argparse
import logging
import socket
import sys

import uvicorn

from splendor_server.app import WEB_DIR, create_app
from splendor_server.settings import SettingsError, load_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Splendor AI web app")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--lan", action="store_true", help="allow other devices in the home network"
    )
    args = parser.parse_args()
    port: int = args.port
    lan: bool = args.lan

    try:
        settings = load_settings()
    except SettingsError as error:
        sys.exit(str(error))
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(message)s")
    logging.getLogger("splendor_server").setLevel(logging.INFO)

    if not WEB_DIR.is_dir():
        print("The web app is not built. Run: npm --prefix web run build")
    address = _lan_address() if lan else "localhost"
    print(f"Open http://{address}:{port}", flush=True)
    host = "0.0.0.0" if lan else "127.0.0.1"
    app = create_app(settings=settings)
    # `visitor_of` recognises visitors, so uvicorn must not replace their addresses.
    uvicorn.run(app, host=host, port=port, log_level="warning", proxy_headers=False)


def _lan_address() -> str:
    """The address of the interface used for outgoing traffic; sends nothing."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
        except OSError:
            return socket.gethostname()
        address: str = probe.getsockname()[0]
        return address


if __name__ == "__main__":
    main()
