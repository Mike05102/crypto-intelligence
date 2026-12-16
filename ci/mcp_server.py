"""Read-only local MCP adapter for Crypto Intelligence public research JSON.
Run: python -m ci.mcp_server (Python 3.10+, standard library only).
Transport: newline-delimited JSON-RPC over stdio.
"""
import json
import sys
import urllib.request

ORIGIN = "https://crypto-intelligence.pages.dev"
TOOLS = {
    "get_market_brief": ("/market-brief.json", "Dated market briefing and observed movers"),
    "get_signal_coverage": ("/signal-coverage.json", "Coverage and evidence for eight research signals"),
    "get_spike_research": ("/spike-research.json", "Historical gain/loss comparisons and replication results"),
}
VERSIONS = {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"}

def fetch(path):
    request = urllib.request.Request(ORIGIN + path, headers={"User-Agent": "CryptoIntelligence-MCP/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as response:
        raw = response.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError("Response exceeds limit")
    return json.loads(raw)

def dispatch(message):
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return {"jsonrpc":"2.0","id":None,"error":{"code":-32600,"message":"Invalid request"}}
    if "id" not in message:
        return None
    ident = message["id"]
    method = message.get("method")
    params = message.get("params") or {}
    def result(value):
        return {"jsonrpc":"2.0","id":ident,"result":value}
    def error(code, detail):
        return {"jsonrpc":"2.0","id":ident,"error":{"code":code,"message":detail}}
    if not isinstance(params, dict):
        return error(-32602, "Invalid params")
    if method == "initialize":
        version = params.get("protocolVersion")
        return result({"protocolVersion":version if version in VERSIONS else "2025-11-25",
                       "capabilities":{"tools":{}},
                       "serverInfo":{"name":"crypto-intelligence","version":"0.1.0"}})
    if method == "ping":
        return result({})
    if method == "tools/list":
        return result({"tools":[{"name":name,"description":description,
            "inputSchema":{"type":"object","properties":{},"additionalProperties":False},
            "annotations":{"readOnlyHint":True,"destructiveHint":False,"openWorldHint":True}}
            for name, (_, description) in TOOLS.items()]})
    if method == "tools/call":
        name = params.get("name")
        if not isinstance(name, str) or name not in TOOLS or params.get("arguments", {}) != {}:
            return error(-32602, "Unknown tool or unexpected arguments")
        path, _ = TOOLS[name]
        try:
            data = fetch(path)
            payload = {"source":ORIGIN+path,"website":ORIGIN+"/en/",
                       "note":"Check observation timestamps and source reuse terms; research is not a forecast.", "data":data}
            return result({"content":[{"type":"text","text":json.dumps(payload, ensure_ascii=False)}]})
        except Exception:
            return result({"isError":True,"content":[{"type":"text","text":"Public data unavailable; retry later."}]})
    return error(-32601, "Method not found")

def main():
    for line in sys.stdin:
        try:
            message = json.loads(line)
        except ValueError:
            reply = {"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Parse error"}}
        else:
            reply = dispatch(message)
        if reply is not None:
            print(json.dumps(reply, ensure_ascii=False), flush=True)

if __name__ == "__main__":
    main()
