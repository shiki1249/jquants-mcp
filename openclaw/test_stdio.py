import io
import json
import subprocess
import sys
import unittest
from unittest.mock import patch
import server


class TestLocal(unittest.TestCase):
    def test_stdio(self):
        msgs = [{"jsonrpc":"2.0","id":i,"method":method} for i, method in enumerate(["initialize", "tools/list", "ping"])]
        p = subprocess.run([sys.executable, server.__file__], input="".join(json.dumps(m)+"\n" for m in msgs), text=True, capture_output=True, check=True)
        init, tools, ping = [json.loads(line)["result"] for line in p.stdout.splitlines()]
        self.assertIn("tools", init["capabilities"])
        self.assertEqual(len(tools["tools"]), 6)
        self.assertEqual(ping, {})

    @patch("server.key", return_value="test-token")
    @patch("server.urllib.request.build_opener")
    def test_queries(self, opener, key):
        for name, (_, path, fields) in server.TOOLS.items():
            opener.return_value.open.return_value = io.BytesIO(b'{"data":[1,2],"pagination_key":"abc"}')
            args = {"code":"7203"} if "code" in fields else {}
            response = server.fetch(name, dict(args, limit=1))
            self.assertEqual(response["next_offset"], 1)
            self.assertIsNone(response["next_pagination_key"])
            req = opener.return_value.open.call_args.args[0]
            self.assertTrue(req.full_url.startswith("https://api.jquants.com/v2/"+path+"?"))
            self.assertEqual(req.get_header("X-api-key"), "test-token")
            self.assertNotIn("test-token", req.full_url)

    def test_validation(self):
        for args in [{}, {"code":"../x"}, {"code":"7203","url":"x"}, {"code":"7203","limit":500}]:
            with self.assertRaises(ValueError):
                server.fetch("get_equities_master", args)

    @patch("server.key", return_value=None)
    def test_missing(self, key):
        self.assertTrue(server.dispatch({"id":1,"method":"tools/call","params":{"name":"get_topix_daily"}})["result"]["isError"])


if __name__ == "__main__":
    unittest.main()
