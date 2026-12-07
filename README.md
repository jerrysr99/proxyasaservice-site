# ProxyAsAService

Static product site for proxyasaservice.com. Generated HTML is committed at the repository root.

Rebuild after a copy or data change:

    python3 tools/build_site.py

`CONTACT_EMAIL` at the top of `tools/build_site.py` is `None` until an address is approved. Set that one name to a string and rebuild to turn mailtos back on.

`TRACKER_PATH` in the same file is the tracker data file (`data/tracker.json`). Replace that file and rebuild. The as-of line is read from the file.
