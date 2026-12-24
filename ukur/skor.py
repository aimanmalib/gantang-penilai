# Seconds per text on the kit adapterexec server already listening on 127.0.0.1:8080.
# Usage: python skor.py <label>   (env KELUAR = result directory)
import json
import os
import sys
import time
import urllib.request as u

out = {}
for n in (150, 250, 512):
    body = json.dumps({"batch": [{"tokens": [1] + [(i * 37) % 9000 + 300 for i in range(n - 2)] + [2]}] * 2}).encode()
    a = time.time()
    r = json.load(u.urlopen(u.Request("http://127.0.0.1:8080/runnable", body, {"Content-Type": "application/json"}), timeout=600))
    out[n] = {"s_per_text": round((time.time() - a) / 2, 2), "same_bits": r["results"][0] == r["results"][1]}
    print(sys.argv[1], n, out[n], flush=True)
json.dump(out, open(f"{os.environ['KELUAR']}/skor-{sys.argv[1]}.json", "w"))
