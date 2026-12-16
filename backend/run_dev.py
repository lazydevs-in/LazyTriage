import os
import socket
import sys

BLOCKED = (
    "Port blocked. Run `netsh interface ipv4 show excludedportrange protocol=tcp` "
    "and pick a port outside those ranges."
)


def port_from_env() -> int:
    raw = os.environ.get("API_PORT", "").strip() or "8000"
    if not raw.isdigit() or not 1 <= int(raw) <= 65535:
        raise SystemExit("API_PORT must be a port from 1 to 65535")
    return int(raw)


def _forbidden(exc: BaseException) -> bool:
    return isinstance(exc, OSError) and getattr(exc, "winerror", None) == 10013


def _give_up(exc: BaseException) -> None:
    print(BLOCKED, file=sys.stderr)
    raise SystemExit(1) from exc


def choose_host(bind, host="127.0.0.1", port=8000, windows=None) -> str:
    if windows is None:
        windows = sys.platform == "win32"
    try:
        bind(host, port)
        return host
    except OSError as exc:
        if not windows or not _forbidden(exc):
            raise
        if host == "localhost":
            _give_up(exc)
    try:
        bind("localhost", port)
    except OSError as exc:
        if _forbidden(exc):
            _give_up(exc)
        raise
    return "localhost"


def probe_bind(host: str, port: int) -> None:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM)
    try:
        sock.bind((host, port))
    finally:
        sock.close()


def main() -> None:
    from dotenv import load_dotenv
    import uvicorn

    load_dotenv(".env")
    port = port_from_env()
    host = choose_host(probe_bind, port=port)
    uvicorn.run("app.main:app", host=host, port=port, reload=True, env_file=".env")


if __name__ == "__main__":
    main()