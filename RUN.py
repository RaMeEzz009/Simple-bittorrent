#!/usr/bin/env python3
"""
Entry point for the simple BitTorrent client.
Usage: python3 run.py <torrent-file> [output-dir]
"""
import sys
from bittorrent.client import TorrentClient

def main():
    if len(sys.argv) < 2:
        print("Usage: python3 run.py <torrent-file> [output-dir]")
        return
    torrent_path = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else '.'
    client = TorrentClient(torrent_path, out_dir=out_dir, max_workers=8)
    client.start()

if __name__ == "__main__":
    main()
