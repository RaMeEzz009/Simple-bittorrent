
# Simple BitTorrent (Build-Your-Own-X style)

Educational BitTorrent client implemented in Python (inspired by "Build Your Own X" exercises).

**Features**
- Parses single-file `.torrent` (bencode)
- Contacts HTTP tracker and parses compact peer lists
- Performs BitTorrent handshake and basic messaging
- Concurrently downloads pieces from multiple peers using `threading`
- Verifies pieces with SHA-1 and assembles final file

**Limitations**
- Single-file torrents only
- HTTP trackers only (may work with HTTPS if system supports it)
- Compact peers (IPv4) support
- Minimal error handling and no DHT / uTP / seeding / IPv6
- Educational implementation — not production-grade

**Usage**
```bash
python3 run.py path/to/example.torrent [output-dir]
