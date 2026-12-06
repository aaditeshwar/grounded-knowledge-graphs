# browser/: the KG browser

A single page (`index.html`, with `lib/cytoscape.min.js`) that reads the repository's data folders directly. Serve the repository root and open `/browser/`:

Graph tabs only (no Live chat API):

```powershell
python -m http.server 8000
# open http://127.0.0.1:8000/browser/
```

Graph tabs **and** Live chat (needed for `/api/ask`). `uvicorn` is not on PATH by itself; call it as a module:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install fastapi uvicorn
python examples/llm/serve.py
# open http://127.0.0.1:8080/browser/#live
```

Equivalent:

```powershell
python -m uvicorn server:app --app-dir examples/llm --host 127.0.0.1 --port 8080
```

Tabs: the MWS and waterbody graphs with filters by edge kind, concept kind and flag; **Rules and signals**, which shows every derived rule and signal traced into the KG (green links back, amber links indirectly, red does not), with a coverage table and an overlay of a rule's concepts and edges on the full MWS graph; indicators; instance records; a JSON browser for every file; and the changelog.

The same page is published as a Claude artifact, where the data sits under `data/`; the page detects which layout it is in.
