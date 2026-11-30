"""Tests of tools/clu_log.py against a loopback server on a random free port.
Run: python3 -I -m unittest discover -s tests -t ."""
import contextlib
import io
import socket
import threading
import unittest
from unittest import mock

from tests.support import fixture
import clu_log


class Server:
    """One-shot loopback server: accepts one client, sends the payloads, then closes or waits for close."""

    def __init__(self, payloads, hold=False):
        self.sock = socket.socket()
        self.sock.bind(('localhost', 0))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]
        self.payloads = payloads
        self.release = threading.Event()
        self.hold = hold
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def serve(self):
        conn, _ = self.sock.accept()
        with conn:
            for p in self.payloads:
                conn.sendall(p)
            if self.hold:
                self.release.wait(10)

    def close(self):
        self.release.set()
        self.thread.join(5)
        self.sock.close()


class StripIacTest(unittest.TestCase):
    def test_plain_text_unchanged(self):
        self.assertEqual(clu_log.strip_iac(b'abc\r\n'), b'abc\r\n')

    def test_option_negotiation_removed(self):
        self.assertEqual(clu_log.strip_iac(b'a\xff\xfb\x01b\xff\xfd\x03c'), b'abc')

    def test_doubled_iac_is_one_literal_byte(self):
        self.assertEqual(clu_log.strip_iac(b'a\xff\xffb'), b'a\xffb')

    def test_two_byte_command_removed(self):
        self.assertEqual(clu_log.strip_iac(b'a\xff\xf1b'), b'ab')

    def test_subnegotiation_removed(self):
        self.assertEqual(clu_log.strip_iac(b'a\xff\xfa\x18\x01\xff\xf0b'), b'ab')

    def test_sequence_cut_at_the_end_is_dropped(self):
        self.assertEqual(clu_log.strip_iac(b'ab\xff'), b'ab')
        self.assertEqual(clu_log.strip_iac(b'ab\xff\xfb'), b'ab')

    def test_empty(self):
        self.assertEqual(clu_log.strip_iac(b''), b'')


class ReadLogTest(unittest.TestCase):
    def read(self, payloads, seconds=5):
        server = Server(payloads)
        self.addCleanup(server.close)
        return clu_log.read_log('localhost', seconds, server.port)

    def test_lines_until_the_server_closes(self):
        self.assertEqual(self.read([b'one\r\ntwo\r\n', b'\r\nthree']), ['one', 'two', 'three'])

    def test_telnet_negotiation_is_not_in_the_text(self):
        self.assertEqual(self.read([b'\xff\xfb\x01first\n\xff\xfd\x03second\n']), ['first', 'second'])

    def test_invalid_utf8_is_replaced(self):
        self.assertEqual(self.read([b'a\xffb\xfe\n'.replace(b'\xff', b'\xc3')]), ['a�' + 'b�'])

    def test_large_input_is_complete(self):
        text = ''.join(f'line {i}\n' for i in range(20000))
        lines = self.read([text.encode()])
        self.assertEqual((len(lines), lines[-1]), (20000, 'line 19999'))

    def test_duration_limits_reading(self):
        server = Server([b'early\n'], hold=True)
        self.addCleanup(server.close)
        self.assertEqual(clu_log.read_log('localhost', 0.3, server.port), ['early'])

    def test_connection_refused_raises_oserror(self):
        s = socket.socket()
        s.bind(('localhost', 0))
        port = s.getsockname()[1]
        s.close()
        with self.assertRaises(OSError):
            clu_log.read_log('localhost', 1, port)

    def test_keyboard_interrupt_keeps_what_was_received(self):
        server = Server([b'kept\n'], hold=True)
        self.addCleanup(server.close)
        real_recv = socket.socket.recv
        calls = []

        def recv(sock, n):
            calls.append(1)
            if len(calls) > 1:
                raise KeyboardInterrupt
            return real_recv(sock, n)

        out = io.StringIO()
        with mock.patch.object(socket.socket, 'recv', recv), contextlib.redirect_stdout(out):
            lines = clu_log.read_log('localhost', 30, server.port)
        self.assertEqual(lines, ['kept'])
        self.assertIn('interrupted', out.getvalue())


class MainTest(unittest.TestCase):
    def test_writes_file_and_prints_summary(self):
        tmp = fixture.tempdir(self)
        server = Server([b'a\nb\n'])
        self.addCleanup(server.close)
        out_file = tmp + '/log.txt'
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = clu_log.main(['clu_log.py', 'localhost', '5', out_file, '--port', str(server.port)])
        self.assertEqual(code, 0)
        with open(out_file, encoding='utf-8') as f:
            self.assertEqual(f.read(), 'a\nb\n')
        self.assertEqual(buf.getvalue(), f'clu_log: lines=2 file={out_file}\nfirst: a\nlast:  b\n')

    def test_wrong_argument_count_returns_2(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(clu_log.main(['clu_log.py', 'x']), 2)

    def test_connection_failure_returns_1(self):
        s = socket.socket()
        s.bind(('localhost', 0))
        port = s.getsockname()[1]
        s.close()
        with contextlib.redirect_stdout(io.StringIO()):
            code = clu_log.main(['clu_log.py', 'localhost', '1', 'unused.txt', '--port', str(port)])
        self.assertEqual(code, 1)


if __name__ == '__main__':
    unittest.main()
