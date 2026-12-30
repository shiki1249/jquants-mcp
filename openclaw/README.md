# OpenClaw 向け軽量 stdio MCP

Python 3.11+ の標準ライブラリだけで動く独立エントリーポイントです。上流の全機能版とは別で、銘柄・日足・決算・配当・TOPIX・営業日の6機能のみ。キャッシュなし、API呼び出しごとに通信します。利用可能な期間は契約プランに依存します。

Gateway 実行ユーザーの ~/.jquants-api/jquants-api.toml の [jquants-api-client] セクションに api_key を設定（権限600）。環境変数 JQUANTS_API_KEY があれば優先。キーはリポジトリやチャットに書かないでください。信頼できる利用者だけに公開してください。

リポジトリ直下から実行:
```sh
python3 openclaw/test_stdio.py
openclaw mcp add jquants_local --command "$(command -v python3)" --arg "$PWD/openclaw/server.py" --timeout 30 --no-probe
openclaw mcp reload
```
