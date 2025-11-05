# bittorrent/peer.py
import socket
import struct
import hashlib
import threading
import time

# Message ids
CHOKE = 0
UNCHOKE = 1
INTERESTED = 2
HAVE = 4
BITFIELD = 5
REQUEST = 6
PIECE = 7

class PeerConnection(threading.Thread):
    def __init__(self, ip, port, torrent, peer_id, pieces_queue, pieces_store, lock, have_set):
        super().__init__(daemon=True)
        self.ip = ip
        self.port = port
        self.torrent = torrent
        self.peer_id = peer_id
        self.pieces_queue = pieces_queue
        self.pieces_store = pieces_store
        self.lock = lock
        self.have_set = have_set
        self.sock = None
        self.peer_choked = True

    def run(self):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(8)
            self.sock.connect((self.ip, self.port))
        except Exception:
            return
        try:
            if not self._handshake():
                self.sock.close()
                return
            self._send_interested()
            while True:
                msg = self._recv_msg()
                if msg is None:
                    break
                mid, payload = msg
                if mid == CHOKE:
                    self.peer_choked = True
                elif mid == UNCHOKE:
                    self.peer_choked = False
                elif mid == HAVE:
                    pass
                elif mid == BITFIELD:
                    pass
                elif mid == PIECE:
                    index = struct.unpack('!I', payload[:4])[0]
                    begin = struct.unpack('!I', payload[4:8])[0]
                    block = payload[8:]
                    with self.lock:
                        self.pieces_store[(index, begin)] = block
                # try to request pieces if not choked
                if not self.peer_choked:
                    try:
                        piece_idx = None
                        with self.lock:
                            while self.pieces_queue:
                                cand = self.pieces_queue.pop(0)
                                if cand not in self.have_set:
                                    piece_idx = cand
                                    break
                        if piece_idx is None:
                            time.sleep(0.1)
                            continue
                    except IndexError:
                        time.sleep(0.1)
                        continue
                    # request piece in blocks
                    piece_len = self.torrent.piece_length if piece_idx < self.torrent.num_pieces - 1 else (self.torrent.length - self.torrent.piece_length*(self.torrent.num_pieces-1))
                    block_size = 16384
                    offset = 0
                    collected = bytearray(piece_len)
                    while offset < piece_len:
                        bs = min(block_size, piece_len - offset)
                        self._send_request(piece_idx, offset, bs)
                        # wait for the block
                        waited = 0
                        while True:
                            with self.lock:
                                if (piece_idx, offset) in self.pieces_store:
                                    blk = self.pieces_store.pop((piece_idx, offset))
                                    collected[offset:offset+len(blk)] = blk
                                    break
                            time.sleep(0.05)
                            waited += 0.05
                            if waited > 10:
                                # timeout -> requeue piece
                                with self.lock:
                                    self.pieces_queue.append(piece_idx)
                                raise RuntimeError("block timeout")
                        offset += bs
                    # verify
                    if hashlib.sha1(collected).digest() == self.torrent.pieces[piece_idx]:
                        with self.lock:
                            self.pieces_store[('piece', piece_idx)] = bytes(collected)
                            self.have_set.add(piece_idx)
                    else:
                        with self.lock:
                            if piece_idx in self.have_set:
                                self.have_set.remove(piece_idx)
                            self.pieces_queue.append(piece_idx)
                else:
                    time.sleep(0.1)
        except Exception:
            pass
        finally:
            try:
                self.sock.close()
            except Exception:
                pass

    def _handshake(self):
        pstr = b'BitTorrent protocol'
        payload = struct.pack('!B', len(pstr)) + pstr + (b'\x00'*8) + self.torrent.info_hash + self.peer_id
        try:
            self.sock.sendall(payload)
            h = self.sock.recv(1)
            if not h:
                return False
            plen = h[0]
            rest = self.sock.recv(plen + 48)
            if len(rest) < plen + 48:
                return False
            received_info = rest[plen+8:plen+8+20]
            return received_info == self.torrent.info_hash
        except Exception:
            return False

    def _send_interested(self):
        self.sock.sendall(struct.pack('!I', 1) + b'\x02')

    def _send_request(self, index, begin, length):
        msg = struct.pack('!I', 13) + b'\x06' + struct.pack('!III', index, begin, length)
        self.sock.sendall(msg)

    def _recv_msg(self):
        try:
            raw = self._recvn(4)
            if not raw:
                return None
            length = struct.unpack('!I', raw)[0]
            if length == 0:
                return None
            payload = self._recvn(length)
            if not payload:
                return None
            mid = payload[0]
            return mid, payload[1:]
        except Exception:
            return None

    def _recvn(self, n):
        buf = b''
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                return None
            buf += chunk
        return buf
