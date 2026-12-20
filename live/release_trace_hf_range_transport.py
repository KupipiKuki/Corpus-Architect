# Local transport workaround for the live trace environment only:
# repeated small HTTP range GETs with bounded retries bypasses intermittent
# large-range stalls in huggingface_hub/datasets streaming on this host.
try:
    import time
    import urllib.request
    from huggingface_hub.hf_file_system import HfFileSystemFile

    _CHUNK = 1024 * 1024

    def _get_range(url, headers, start, end):
        last = None
        for attempt in range(8):
            try:
                h = dict(headers)
                h["range"] = f"bytes={start}-{end - 1}"
                req = urllib.request.Request(url, headers=h, method="GET")
                with urllib.request.urlopen(req, timeout=8) as r:
                    chunks = []
                    while True:
                        chunk = r.read(256 * 1024)
                        if not chunk:
                            break
                        chunks.append(chunk)
                    data = b"".join(chunks)
                if len(data) != end - start:
                    raise IOError(f"short read {len(data)} != {end - start}")
                return data
            except Exception as exc:
                last = exc
                time.sleep(0.2)
        raise last

    def _fetch_range(self, start, end):
        base = self.fs._api._build_hf_headers()
        url = self.url()
        out = []
        pos = start
        while pos < end:
            stop = min(end, pos + _CHUNK)
            out.append(_get_range(url, base, pos, stop))
            pos = stop
        return b"".join(out)

    HfFileSystemFile._fetch_range = _fetch_range
except Exception:
    pass