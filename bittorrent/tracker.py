# bittorrent/tracker.py
import socket
import struct
from urllib.request import urlopen, Request
from urllib.parse import quote_plus
from .torrent import bdecode

def contact_http_tracker(torrent, peer_id: bytes, port=6881, timeout=15):
    """
    Contact an HTTP tracker and return a list of (ip, port) peers.
    torrent: Torrent object
    peer_id: 20-byte peer id bytes
    """
    tracker_url = torrent.raw  # placeholder
    tracker_url = None
    # we need announce URL from the top-level meta; parse quickly
    meta = bdecode(torrent.raw)
    announce = meta.get(b'announce')
    if isinstance(announce, bytes):
        tracker_url = announce.decode()
    elif isinstance(announce, str):
        tracker_url = announce
    else:
        raise ValueError("No announce URL in torrent")
    # build GET query manually to encode raw bytes
    params = {
        'info_hash': torrent.info_hash,
        'peer_id': peer_id,
        'port': port,
        'uploaded': 0,
        'downloaded': 0,
        'left': torrent.length,
        'compact': 1,
        'event': 'started'
    }
    # percent-encode bytes properly
    q = []
    for k, v in params.items():
        if isinstance(v, (bytes, bytearray)):
            q.append(f"{k}={quote_plus(v)}")
        else:
            q.append(f"{k}={v}")
    url = tracker_url + '?' + '&'.join(q)
    req = Request(url, headers={'User-Agent': 'SimpleBT/0.1'})
    with urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    tracker_resp = bdecode(data)
    if b'failure reason' in tracker_resp:
        raise RuntimeError("Tracker failed: " + tracker_resp[b'failure reason'].decode())
    peers = tracker_resp.get(b'peers')
    peer_list = []
    if isinstance(peers, bytes):
        # compact mode: 6 bytes per peer
        for i in range(0, len(peers), 6):
            ip = socket.inet_ntoa(peers[i:i+4])
            port = struct.unpack('!H', peers[i+4:i+6])[0]
            peer_list.append((ip, port))
    else:
        for p in peers:
            ip = p.get(b'ip').decode() if isinstance(p.get(b'ip'), bytes) else p.get(b'ip')
            port = int(p.get(b'port'))
            peer_list.append((ip, port))
    return peer_list
