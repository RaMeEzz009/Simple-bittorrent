# bittorrent/torrent.py
import hashlib
import os

# Minimal bencode decoder (supports int, bytes, list, dict)
def bdecode(data: bytes):
    # returns Python types (bytes for raw blobs)
    def parse(i):
        if data[i:i+1] == b'i':
            i += 1
            j = data.index(b'e', i)
            val = int(data[i:j])
            return val, j + 1
        if data[i:i+1] == b'l':
            i += 1
            res = []
            while data[i:i+1] != b'e':
                v, i = parse(i)
                res.append(v)
            return res, i+1
        if data[i:i+1] == b'd':
            i += 1
            res = {}
            while data[i:i+1] != b'e':
                k, i = parse(i)
                v, i = parse(i)
                res[k] = v
            return res, i+1
        # string
        j = data.index(b':', i)
        l = int(data[i:j])
        start = j + 1
        return data[start:start+l], start + l
    val, _ = parse(0)
    return val

class Torrent:
    def __init__(self, path):
        with open(path, 'rb') as f:
            raw = f.read()
        self.raw = raw
        meta = bdecode(raw)
        # keys are bytes in our bdecode
        if b'info' not in meta:
            raise ValueError("Invalid torrent: missing info")
        self.info = meta[b'info']
        # extract raw info dict bytes to compute info_hash
        self.info_raw = self._extract_info_blob(raw)
        self.info_hash = hashlib.sha1(self.info_raw).digest()
        # metadata fields
        self.name = self._as_str(self.info.get(b'name', b'unnamed'))
        self.piece_length = int(self.info[b'piece length'])
        self.pieces = self._split_pieces(self.info[b'pieces'])
        self.length = int(self.info.get(b'length', 0))
        if self.length == 0:
            raise ValueError("Only single-file torrents supported (no 'length')")
        self.num_pieces = len(self.pieces)

    def _as_str(self, b):
        return b.decode() if isinstance(b, bytes) else str(b)

    def _split_pieces(self, blob):
        if isinstance(blob, str):
            blob = blob.encode()
        return [blob[i:i+20] for i in range(0, len(blob), 20)]

    def _extract_info_blob(self, raw_bytes):
        # Find "4:info" marker then parse bencoded dict starting after it.
        marker = b'4:info'
        idx = raw_bytes.find(marker)
        if idx == -1:
            raise ValueError("Couldn't find info in torrent raw")
        start = idx + len(marker)
        # crude balanced parser for bencoded dict end
        def find_end(i):
            depth = 0
            j = i
            while j < len(raw_bytes):
                c = raw_bytes[j:j+1]
                if c == b'd' or c == b'l':
                    depth += 1
                    j += 1
                elif c == b'i':
                    j = raw_bytes.index(b'e', j) + 1
                elif c.isdigit():
                    k = raw_bytes.index(b':', j)
                    length = int(raw_bytes[j:k])
                    j = k + 1 + length
                elif c == b'e':
                    depth -= 1
                    j += 1
                    if depth == 0:
                        return j
                else:
                    j += 1
            raise ValueError("malformed bencode")
        end = find_end(start)
        return raw_bytes[start:end]
