"""Exercise the viewer's byte transport, without a radio or a chart download."""

import concurrent.futures
import http.client
import pathlib
import socket
import subprocess
import sys
import tempfile
import time

HOST = '127.0.0.1'
URL = '/pmtiles/0.pmtiles'
DATA = b'PMTiles\x03' + bytes(range(256)) * 1024
OFFSET = 2**32 + 123


def exercise(port):
    def request(byte_range=None, *, method='GET', url=URL, validator=None, status=206):
        headers = {'Accept-Encoding': 'gzip'}
        if byte_range:
            headers['Range'] = byte_range
        if validator:
            headers['If-Range'] = validator
        client = http.client.HTTPConnection(HOST, port, timeout=5)
        try:
            client.request(method, url, headers=headers)
            response = client.getresponse()
            assert response.status == status, (url, byte_range, response.status)
            if status in (200, 206):
                assert response.getheader('Content-Encoding') is None
                assert response.getheader('Accept-Ranges') == 'bytes'
            return response.headers, response.read()
        finally:
            client.close()

    head, body = request('bytes=0-7', method='HEAD', status=200)
    assert not body and int(head['Content-Length']) == len(DATA)
    assert 'Content-Range' not in head and head['ETag']
    assert request(status=200)[1] == DATA
    assert request('bytes=0-7', validator='"old"', status=200)[1] == DATA
    headers, body = request('bytes=0-7', validator=head['ETag'])
    assert headers['Content-Range'] == f'bytes 0-7/{len(DATA)}' and body == DATA[:8]
    assert request('bytes=-40')[1] == DATA[-40:]
    assert request('bytes=100-')[1] == DATA[100:]
    assert request('bytes=100-999999')[1] == DATA[100:]
    for r in ('-0', '3-2', '0-1,4-6', '18446744073709551616-', 'x-', f'{len(DATA)}-'):
        headers, body = request('bytes=' + r, status=416)
        assert not body and headers['Content-Range'] == f'bytes */{len(DATA)}'
    for name in ('1.pmtiles', '3.pmtiles', 'a.pmtiles', '0.pmtiles.extra'):
        request(url='/pmtiles/' + name, status=404)
    assert request(f'bytes={OFFSET}-', url='/pmtiles/2.pmtiles')[1] == b'end'

    def check(i):
        assert request(f'bytes={i}-{i+150000}')[1] == DATA[i:i+150001]

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        list(pool.map(check, range(0, 100000, 3073)))


def main():
    binary = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'build/AIS-catcher').resolve()
    with tempfile.TemporaryDirectory() as folder:
        root = pathlib.Path(folder)
        (root / 'a.pmtiles').write_bytes(DATA)
        (root / 'bad.pmtiles').write_bytes(bytes(128))
        with (root / 'large.pmtiles').open('wb') as f:
            f.write(DATA[:127])
            f.seek(OFFSET)
            f.write(b'end')
        with socket.socket() as sock:
            sock.bind((HOST, 0))
            port = sock.getsockname()[1]
        args = [binary, '-X', 'off', '-o', '0', '-t', 'txt', HOST, '1',
                '-N', str(port), 'BIND', HOST, 'PMTILES', 'a.pmtiles,bad.pmtiles,large.pmtiles']
        with subprocess.Popen(args, cwd=root) as viewer:
            try:
                for _ in range(100):
                    if viewer.poll() is not None:
                        raise RuntimeError('Viewer exited')
                    try:
                        socket.create_connection((HOST, port), timeout=1).close()
                        break
                    except OSError:
                        time.sleep(.05)
                exercise(port)
            finally:
                viewer.terminate()
                try:
                    viewer.wait(5)
                except subprocess.TimeoutExpired:
                    viewer.kill()
    print('PMTiles transport checks passed')


if __name__ == '__main__':
    main()
