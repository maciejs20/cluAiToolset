"""clu_log: reads the log stream of a Grenton controller (TCP port 23) for a while and saves it to a file.

Read only: the tool sends nothing to the controller. The controller sends log lines only when its TelnetLogLevel
feature is above 0 and keeps no history (only lines from the moment of connecting). It may serve only one reader
(unconfirmed, firmware dump): another log reader (for example a log server) may then be disconnected or lose lines.
Telnet negotiation bytes (0xFF + command [+ option]) are removed from the text. Ctrl+C ends the reading early and
keeps what was received.
Usage: python3 -I clu_log.py <controller address> <seconds> <out_file> [--port 23]
Prints the number of lines and the first and last line; exit 1 when the connection fails.
"""
import os
import socket
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pyver  # noqa: E402
pyver.require('clu_log.py')

DEFAULT_PORT = 23          # log stream port of CLU and Gate controllers
CONNECT_TIMEOUT_S = 5      # connection attempt limit
READ_TIMEOUT_S = 1         # socket read timeout; the loop ends at the requested duration


IAC = 0xFF                 # telnet "interpret as command" byte
SB, SE = 250, 240          # subnegotiation begin / end
OPTION_COMMANDS = (251, 252, 253, 254)   # WILL, WONT, DO, DONT: followed by one option byte


def strip_iac(data):
    """Bytes without telnet command sequences: IAC IAC is one literal 0xFF, IAC SB ... IAC SE is dropped, IAC
    WILL/WONT/DO/DONT <option> is dropped, any other IAC <command> is dropped; a sequence cut at the end is dropped."""
    out = bytearray()
    i, n = 0, len(data)
    while i < n:
        if data[i] != IAC:
            out.append(data[i])
            i += 1
        elif i + 1 < n and data[i + 1] == IAC:
            out.append(IAC)
            i += 2
        elif i + 1 < n and data[i + 1] == SB:
            end = data.find(bytes((IAC, SE)), i + 2)
            i = n if end < 0 else end + 2
        elif i + 1 < n and data[i + 1] in OPTION_COMMANDS:
            i += 3
        else:
            i += 2
    return bytes(out)


def read_log(host, seconds, port=DEFAULT_PORT):
    """List of text lines received from host:port during seconds (Ctrl+C ends early and keeps what was received);
    raises OSError when the connection fails."""
    data = bytearray()
    with socket.create_connection((host, port), timeout=CONNECT_TIMEOUT_S) as s:
        s.settimeout(READ_TIMEOUT_S)
        end = time.monotonic() + seconds
        try:
            while time.monotonic() < end:
                try:
                    chunk = s.recv(4096)
                except socket.timeout:
                    continue
                if not chunk:
                    break
                data += chunk
        except KeyboardInterrupt:
            print('clu_log: interrupted, saving what was received')
    text = strip_iac(bytes(data)).decode('utf-8', errors='replace').replace('\r', '')
    return [line for line in text.split('\n') if line.strip()]


def main(argv):
    """CLI: reads, writes the file, prints a summary."""
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    args = list(argv[1:])
    port = DEFAULT_PORT
    try:
        if '--port' in args:
            i = args.index('--port')
            port = int(args[i + 1])
            del args[i:i + 2]
        if len(args) != 3:
            raise ValueError('wrong number of arguments')
        host, seconds, out = args[0], float(args[1]), args[2]
    except (ValueError, IndexError) as e:
        print(f'clu_log: {e}')
        print(__doc__)
        return 2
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
