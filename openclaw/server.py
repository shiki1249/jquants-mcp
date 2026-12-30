"""Read-only J-Quants v2 stdio entrypoint. Python 3.11+, no dependencies."""
import datetime
import json
import os
from pathlib import Path
import re
import sys
import tomllib
import urllib.error
import urllib.parse
import urllib.request

TOOLS = {
    "get_equities_master": ("銘柄情報", "equities/master", "code date"),
    "get_equities_bars_daily": ("株価日足", "equities/bars/daily", "code from to"),
    "get_fins_summary": ("決算サマリー", "fins/summary", "code date"),
    "get_fins_dividend": ("配当情報", "fins/dividend", "code from to"),
    "get_topix_daily": ("TOPIX日足", "indices/bars/daily/topix", "from to"),
    "get_markets_calendar": ("取引カレンダー", "markets/calendar", "from to"),
}
VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def key():
    if os.getenv("JQUANTS_API_KEY"):
        return os.environ["JQUANTS_API_KEY"]
    path = Path.home() / ".jquants-api/jquants-api.toml"
    if path.is_file():
        with path.open("rb") as f:
            return tomllib.load(f).get("jquants-api-client", {}).get("api_key")
    return None


def schema(name):
    title, _, fields = TOOLS[name]
    props = {f: {"type": "string", "description": "証券コード" if f == "code" else "YYYY-MM-DD"}
             for f in fields.split()}
    props["pagination_key"] = {"type": "string"}
    props["limit"] = {"type": "integer", "minimum": 1, "maximum": 100}
    props["offset"] = {"type": "integer", "minimum": 0}
    return {"name": name, "description": title + "。続きは同じ条件でnext_offsetを指定。ページ末尾ではnext_pagination_keyをpagination_keyに指定しoffsetを0に戻す。",
            "annotations": {"readOnlyHint": True},
            "inputSchema": {"type": "object", "properties": props, "additionalProperties": False,
                            "required": ["code"] if "code" in props else []}}


def fetch(name, args):
    spec = schema(name)["inputSchema"]
    if not isinstance(args, dict) or args.keys() - spec["properties"].keys() or not set(spec["required"]) <= args.keys():
        raise ValueError
    q = dict(args)
    limit, offset = q.pop("limit", 30), q.pop("offset", 0)
    if type(limit) != int or not 1 <= limit <= 100 or type(offset) != int or offset < 0:
        raise ValueError
    for field, value in q.items():
        if not isinstance(value, str) or not 1 <= len(value) <= 4096:
            raise ValueError
        if field == "code" and not re.fullmatch("[0-9A-Z]{4,5}", value):
            raise ValueError
        if field in ("date", "from", "to"):
            q[field] = datetime.date.fromisoformat(value).isoformat()
    if q.get("from", "") > q.get("to", "9999-12-31"):
        raise ValueError
    token = key()
    if not token:
        return "JQUANTS_API_KEY not configured"
    url = "https://api.jquants.com/v2/" + TOOLS[name][1] + "?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"x-api-key": token})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=20) as response:
        data = json.load(response)
    rows = data["data"]
    if not isinstance(rows, list):
        raise TypeError
    end = offset + limit
    return {"data": rows[offset:end], "page_rows": len(rows),
            "next_offset": end if end < len(rows) else None,
            "next_pagination_key": data.get("pagination_key") if end >= len(rows) else None}


def dispatch(msg):
    if not isinstance(msg, dict) or not isinstance(msg.get("method"), str):
        return {"error": {"code": -32600, "message": "Invalid request"}}
    if "id" not in msg:
        return None
    method, p = msg["method"], msg.get("params") or {}
    if not isinstance(p, dict):
        return {"error": {"code": -32602, "message": "Invalid params"}}
    if method == "initialize":
        v = p.get("protocolVersion")
        result = {"protocolVersion": v if v in VERSIONS else VERSIONS[0],
                  "capabilities": {"tools": {}}, "serverInfo": {"name": "jquants-local", "version": "0.1.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [schema(n) for n in TOOLS]}
    elif method == "tools/call":
        try:
            data = fetch(p["name"], p.get("arguments", {}))
        except urllib.error.HTTPError as exc:
            data = f"J-Quants HTTP {exc.code}"
        except ValueError:
            data = "Invalid arguments, configuration or JSON"
        except Exception:
            data = "Check tool name, network, configuration and API response"
        result = {"isError": isinstance(data, str), "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}]}
    else:
        return {"error": {"code": -32601, "message": "Method not found"}}
    return {"result": result}


if __name__ == "__main__":
    for line in sys.stdin:
        try:
            message = json.loads(line)
            reply = dispatch(message)
        except ValueError:
            message = {}
            reply = {"error": {"code": -32700, "message": "Parse error"}}
        if reply:
            print(json.dumps({"jsonrpc": "2.0", "id": message.get("id") if isinstance(message, dict) else None, **reply}), flush=True)
