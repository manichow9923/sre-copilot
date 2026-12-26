# SRE Copilot

Investigate HTTP failures and Kafka backlog from a sanitized log export. Each finding links back to record numbers so a responder can challenge the diagnosis before sharing a handoff.

## Try it in a minute

[Download the project](https://github.com/websitedesignerMani/sre-copilot/archive/refs/heads/main.zip), unzip it and open **index.html** in a browser. No installation or credentials needed.

1. The synthetic checkout incident starts with 32 gateway timeouts in 120 requests.
2. Switch to **catalog**. Its 40 requests have no recorded errors. Switch back to **checkout** to isolate the failures.
3. Use **View report** to review the evidence and **Export Markdown** for an editable handoff.
4. Choose another scenario and click **Load demo**, or import sanitized data. Loading a demo clears the log input.

## Data contract

Accepts JSON arrays, JSON Lines, one-line key=value events, Splunk JSON results (including streamed result objects) and Datadog Logs API data arrays with nested attributes. No live account connection. Example input:

```text
service=checkout status=504 latency_ms=2320 time=10:17:20
service=catalog status=200 latency_ms=92 time=10:17:21
{"service":"orders","consumer_lag":1270,"timestamp":"2026-01-01T10:18:00Z"}
```

| Field | Meaning |
| --- | --- |
| service or app | Service filter. Missing names become unknown. |
| status, http_status, http.status_code or status_code | Integer HTTP 100–599. Each record with a valid code counts once. |
| latency_ms or duration_ms | Nonnegative milliseconds. Convert other units before importing. |
| lag or consumer_lag | Nonnegative message count. Include the consumer group in service when comparing groups. |
| message or error | Optional timeout and database pattern matching. |
| timestamp, time or _time | Optional display time. Input order is preserved. |

Limit 2 MB and 10,000 records. Rows without a valid measurement are skipped. Record IDs count nonblank input records starting at one. The evidence table previews the first 100 matches. Bars aggregate consecutive records, so widths do not measure elapsed time.

## How to interpret results

- The 5xx percentage uses HTTP records only. P95 uses nearest rank over provided latency values. An error-only export cannot measure overall availability.
- Each event contributes at most one signal. Lag of 1,000 or more takes precedence, then database or timeout patterns in 5xx errors, other 5xx and 4xx categories. The most frequent signal leads, with ties broken by first appearance. Lag is a demo threshold. Tune it for the workload.
- The runbook search ranks the first 200,000 characters by distinct matching words. It returns up to three excerpts. Review them before use.
- Findings are hypotheses. Verify timing, customer impact and dependencies independently. There is no background monitoring or automated remediation.

## Optional local AI handoff

Use Python 3.11+ and a locally installed Ollama instance with a local model. In the project directory on macOS or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
ollama pull llama3.2:3b
uvicorn server:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and choose **View report → Summarize with Ollama**. Set OLLAMA_MODEL before starting the server to use another installed local model. The model must be served on 127.0.0.1:11434. Check all generated text for errors.

Use only sanitized, authorized samples. The standalone page processes input in memory. The optional summary sends counts, P95, peak lag and a pattern label to the local server. Service names, raw messages and runbooks are excluded. Exported reports can contain service names. Do not expose the unauthenticated server publicly.

## Tests and contributions

After installing requirements in the virtual environment:

```sh
python -m pip install playwright
python -m playwright install chromium
python -m unittest -v
```

Tests exercise Chromium and a mocked Ollama endpoint. Set CHROMIUM_PATH to use an existing Chromium executable. For parser changes, include a synthetic fixture with expected counts. Never attach production logs to public issues.

Maintained by [Manikanta Ganipineni](https://github.com/websitedesignerMani). MIT licensed.
