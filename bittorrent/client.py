# bittorrent/client.py
import os
import random
import threading
import time
from .torrent import Torrent
from .tracker import contact_http_tracker
from .peer import PeerConnection

class TorrentClient:
    def __init__(self, torrent_path, out_dir='.', max_workers=8, port=6881):
        self.torrent = Torrent(torrent_path)
        self.out_dir = out_dir
        self.max_workers = max_workers
        self.port = port
        self.peer_id = b'-SB0001-' + bytes(f'{random.randrange(10**12):012d}', 'ascii')
        # shared structures
        self.pieces_queue = list(range(self.torrent.num_pieces))
        self.pieces_store = {}  # (index, begin) -> block OR ('piece', index) -> bytes
        self.lock = threading.Lock()
        self.have_set = set()
        self.workers = []

    def start(self):
        print(f"Starting download: {self.torrent.name} ({self.torrent.length} bytes, {self.torrent.num_pieces} pieces)")
        peers = contact_http_tracker(self.torrent, self.peer_id, port=self.port)
        print(f"Tracker returned {len(peers)} peers")
        # spawn workers
        spawn = min(self.max_workers, len(peers))
        for ip, port in peers[:spawn]:
            w = PeerConnection(ip, port, self.torrent, self.peer_id, self.pieces_queue, self.pieces_store, self.lock, self.have_set)
            w.start()
            self.workers.append(w)
        # monitor
        try:
            while True:
                time.sleep(1)
                with self.lock:
                    completed = len(self.have_set)
                print(f"Progress: {completed}/{self.torrent.num_pieces} pieces")
                if completed >= self.torrent.num_pieces:
                    break
                if not any(w.is_alive() for w in self.workers):
                    print("No active workers left. Exiting.")
                    break
            # assemble if complete
            if len(self.have_set) == self.torrent.num_pieces:
                self._assemble_file()
                print("Download complete.")
            else:
                print("Incomplete download.")
        except KeyboardInterrupt:
            print("Interrupted by user.")
        finally:
            for w in self.workers:
                try:
                    w.join(timeout=1)
                except Exception:
                    pass

    def _assemble_file(self):
        out_path = os.path.join(self.out_dir, self.torrent.name)
        with open(out_path, 'wb') as f:
            for i in range(self.torrent.num_pieces):
                with self.lock:
                    piece = self.pieces_store.get(('piece', i))
                if piece is None:
                    raise RuntimeError(f"Missing piece {i}")
                f.write(piece)
        print(f"Wrote file to {out_path}")
