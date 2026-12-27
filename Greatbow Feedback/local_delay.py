"""Timing harness for local_pair.py only. No external destinations or payload logs.

Write one line to relay.txt per guest, e.g. '2 70 180' for 70 ms UDP,
180 ms TCP each way, or '3 cut' to sever the third hunter's connection.
An optional fourth field sets a minimum delay for chunks carrying a complete
Greatbow contact message. Never rewrite the stream. A split message receives
ordinary delay. A fifth field is a UDP loss rate in basis points (300 = 3%).
Optional fields six and seven set UDP blackout length and period in ms.
Create stop-relay to finish. Use the game's GREATBOW_PAIR_TRIAL.
"""
import heapq
import itertools
import random
import selectors
import socket
import struct
import time
from local_pair import study, party_size

LOOP = '127.0.0.1'
HOST = LOOP, 39731
clock = time.perf_counter
poll = selectors.DefaultSelector()
serial = itertools.count()
pending = []


def log(*fields):
    print(round(clock(), 5), *fields, flush=True)


class Link:
    def __init__(self, guest):
        self.guest = guest
        self.delay = dict(udp=0, tcp=0)
        self.dead = False
        self.contact_ms = 0
        self.loss_bp = 0
        self.blackout = self.period = self.epoch = 0
        self.rng = {way: random.Random(39731 + 2*guest + n)
                    for n,way in enumerate(('up','down'))}
        self.last = {}
        self.client = None
        self.streams = set()
        self.ended = set()
        self.port = 39830 + guest
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.listener = socket.socket()
        for sock in (self.udp, self.listener):
            sock.bind((LOOP, self.port))
        self.listener.listen()
        poll.register(self.listener, selectors.EVENT_READ, self.connect)
        poll.register(self.udp, selectors.EVENT_READ, self.datagram)
        log(guest, 'ready', self.port)

    def connect(self, sock):
        peer, addr = sock.accept()
        if addr[0] != LOOP:
            peer.close()
            return
        try:
            upstream = socket.create_connection(HOST, timeout=1)
        except OSError:
            peer.close()
            return
        log(self.guest, 'connected')
        for src, dst, direction in ((peer, upstream, 'up'), (upstream, peer, 'down')):
            self.streams.add(src)
            src.settimeout(1)
            src.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            poll.register(src, selectors.EVENT_READ,
                          lambda s, d=dst, way=direction: self.stream(s, d, way))

    def close(self, *sockets):
        for s in sockets:
            if s in self.streams:
                self.streams.remove(s)
                self.ended.discard(s)
                if s in poll.get_map():
                    poll.unregister(s)
                s.close()

    def cut(self):
        if self.dead:
            return
        self.dead = True
        log(self.guest, 'cut')
        self.close(*self.streams)
        for s in (self.listener, self.udp):
            poll.unregister(s)
            s.close()

    def datagram(self, sock):
        try:
            data, addr = sock.recvfrom(65535)
        except ConnectionResetError:
            return
        if addr == HOST:
            if self.client:
                self.queue('udp', 'down', sock, data, self.client)
        elif addr[0] == LOOP:
            if self.client != addr:
                log(self.guest, 'UDP endpoint', addr[1])
            self.client = addr
            self.queue('udp', 'up', sock, data, HOST)

    def stream(self, src, dst, way):
        try:
            data = src.recv(65536)
        except OSError:
            data = b''
        if data:
            self.queue('tcp', way, dst, data, None)
        else:
            # A hub search can end directly after its response. Flush any
            # queued response before forwarding the end of that stream.
            poll.unregister(src)
            self.queue('tcp', way, dst, b'', src)

    def queue(self, proto, way, sock, data, addr):
        now = clock()
        if proto == 'udp' and self.period and (now-self.epoch) % self.period < self.blackout:
            log(self.guest, 'burst_drop', proto, way, int((now-self.epoch)//self.period), len(data))
            return
        if proto == 'udp' and self.loss_bp and self.rng[way].randrange(10000) < self.loss_bp:
            log(self.guest, 'dropped', proto, way, self.loss_bp, len(data))
            return
        delay = self.delay[proto]
        # shot_link.h, ShotMessage. Only log timing and the shot identity.
        # Holding the whole chunk preserves the original transport ordering.
        if self.contact_ms:
            pos = data.find(b'\xedGB\x01')
            while pos != -1 and pos + 40 <= len(data):
                if data[pos+22] == 2 and data[pos+20] < 4:
                    delay = max(delay, self.contact_ms)
                    number = struct.unpack_from('<I', data, pos+16)[0]
                    log(self.guest, 'contact', proto, way, data[pos+20], number, delay)
                pos = data.find(b'\xedGB\x01', pos+1)
        key = proto, way, sock.fileno()
        due = max(now + delay / 1000, self.last.get(key, 0))
        self.last[key] = due
        heapq.heappush(pending, (due, next(serial), self, proto, way, sock,
                                 data, addr, now, delay))


def main():
    links = {i: Link(i) for i in range(2, party_size + 1)}
    config = study/'relay.txt'
    previous = ''
    with (study/'timings.csv').open('x', buffering=1) as out:
        print('start,guest,protocol,direction,requested_ms,actual_ms,bytes', file=out)
        while not (study/'stop-relay').exists():
            # Windows can deny a read briefly while the controller replaces the
            # file. Keep forwarding at the last good settings until it succeeds.
            try:
                settings = config.read_text()
            except OSError:
                settings = previous
            if settings and settings != previous:
                for line in settings.splitlines():
                    parts = line.split()
                    if not parts or parts[0] not in ('2','3','4'):
                        continue
                    link = links.get(int(parts[0]))
                    if not link:
                        continue
                    if parts[1:] == ['cut']:
                        link.cut()
                    elif len(parts) in (3, 4, 5, 7) and all(s.isdecimal() for s in parts[1:]):
                        udp, tcp = map(int, parts[1:3])
                        contact = int(parts[3]) if len(parts)>=4 else 0
                        loss = int(parts[4]) if len(parts)>=5 else 0
                        burst, period = map(int, parts[5:]) if len(parts)==7 else (0,0)
                        if (max(udp, tcp, contact) <= 1000 and loss <= 10000 and
                                (not burst and not period or 0 < burst < period <= 60000)):
                            link.delay.update(udp=udp, tcp=tcp)
                            link.contact_ms = contact
                            link.loss_bp = loss
                            link.epoch = clock()
                            link.blackout, link.period = burst/1000, period/1000
                            log(link.guest, 'burst_ms', burst, period)
                            log(link.guest, 'loss_bp', loss)
                            log(link.guest, 'delay', udp, tcp, contact)
                previous = settings
            while pending and pending[0][0] <= clock():
                _, _, link, proto, way, sock, data, addr, start, delay = heapq.heappop(pending)
                if link.dead or sock.fileno() < 0:
                    continue
                if proto == 'tcp' and not data:
                    try:
                        sock.shutdown(socket.SHUT_WR)
                    except OSError:
                        pass
                    link.ended.add(sock)
                    if addr in link.ended:
                        link.close(sock, addr)
                    log(link.guest, 'stream ended', way)
                    continue
                try:
                    if addr:
                        sock.sendto(data, addr)
                    else:
                        sock.sendall(data)
                except OSError as exc:
                    log(link.guest, 'send failed', proto, way, exc)
                    continue
                print(f'{start:.6f},{link.guest},{proto},{way},{delay},'
                      f'{(clock()-start)*1000:.3f},{len(data)}', file=out)
            timeout = min(.04, max(0, pending[0][0]-clock())) if pending else .04
            if not poll.get_map():
                break
            for key, _ in poll.select(timeout):
                if key.fileobj.fileno() >= 0:
                    key.data(key.fileobj)
    for link in links.values():
        link.cut()


if __name__ == '__main__':
    main()
