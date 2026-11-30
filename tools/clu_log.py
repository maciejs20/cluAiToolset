"""clu_log: reads the log stream of a Grenton controller (TCP port 23) for a while and saves it to a file.

Read only: the tool sends nothing to the controller. The controller sends log lines only when its TelnetLogLevel
feature is above 0, keeps no history (only lines from the moment of connecting) and serves one reader: another
log reader (for example a log server) may be disconnected or may block this one.
Usage: python3 -I clu_log.py <controller address> <seconds> <out_file> [--port 23]
Prints the number of lines and the first and last line; exit 1 when the connection fails.
"""
import socket
import sys
import time

DEFAULT_PORT = 23          # log stream port of CLU and Gate controllers
CONNECT_TIMEOUT_S = 5      # connection attempt limit
READ_TIMEOUT_S = 1         # socket read timeout; the loop ends at the requested duration


def read_log(host, seconds, port=DEFAULT_PORT):
    """List of text lines received from host:port during seconds; raises OSError when the connection fails."""
    data = b''
    with socket.create_connection((host, port), timeout=CONNECT_TIMEOUT_S) as s:
        s.settimeout(READ_TIMEOUT_S)
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            try:
                chunk = s.recv(4096)
            except socket.timeout:
                continue
            if not chunk:
                break
            data += chunk
    text = data.decode('utf-8', errors='replace').replace('\r', '')
    return [line for line in text.split('\n') if line.strip()]


def main(argv):
    """CLI: reads, writes the file, prints a summary."""
    args = list(argv[1:])
    port = DEFAULT_PORT
    if '--port' in args:
        i = args.index('--port')
        port = int(args[i + 1])
        del args[i:i + 2]
    if len(args) != 3:
        print(__doc__)
        return 2
    host, seconds, out = args[0], float(args[1]), args[2]
    try:
        lines = read_log(host, seconds, port)
    except OSError as e:
        print(f'clu_log: cannot read {host}:{port}: {e}')
        return 1
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + ('\n' if lines else ''))
    print(f'clu_log: lines={len(lines)} file={out}')
    if lines:
        print('first:', lines[0])
        print('last: ', lines[-1])
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
