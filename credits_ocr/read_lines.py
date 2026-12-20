"""read_lines.py PORT DIR OUT.jsonl: read every line crop in DIR with the local llama-server.

Runs on the GPU node next to the OCR server (stdlib only). Keeps the text and, per token, the top alternatives with
their log-probabilities, so a doubtful digit shows up as doubtful. Resumes: skips ids already in OUT.
"""
import base64, glob, json, os, sys, time, urllib.request
port, d, out = sys.argv[1:4]
limit = int(sys.argv[4]) if sys.argv[4:] else 10**9   # stop after this many, so the server can be restarted
done = {json.loads(l)["id"] for l in open(out)} if os.path.exists(out) else set()
t0, n = time.time(), 0
with open(out, "a") as f:
    for p in sorted(glob.glob(d + "/*.png")):
        u = os.path.basename(p)[:-4]
        if u in done:
            continue
        if n >= limit:
            break
        while n % 25 == 0 and max(int(open(t).read()) for t in glob.glob("/sys/class/hwmon/hwmon*/temp*_input")) > 88000:
            time.sleep(20)
        img = base64.b64encode(open(p, "rb").read()).decode()
        body = {"messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64," + img}}]}],
                "temperature": 0, "max_tokens": 80, "logprobs": True, "top_logprobs": 8,
                "chat_template_kwargs": {"enable_thinking": False}}
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
                json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=300))["choices"][0]
        except Exception as e:
            print(u, repr(e), file=sys.stderr); sys.exit(2)   # server gone: the caller restarts it
        lp = [[t["token"], [[a["token"], round(a["logprob"], 3)] for a in t["top_logprobs"]]] for t in (r.get("logprobs") or {}).get("content") or []]
        f.write(json.dumps({"id": u, "text": r["message"]["content"], "tokens": lp}) + "\n"); f.flush(); n += 1
print(n, "read,", round((time.time() - t0) / max(n, 1), 2), "s each")
