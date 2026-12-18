#!/usr/bin/env python3
"""Minimal reproduction for elevenlabs/cli#221: `tools push` clears response_mocks."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import shlex
import subprocess
import sys
import tempfile
import threading

INITIAL_MOCKS = [
    {
        "mock_result": '{"status": "ok"}',
        "is_error": False,
        "parameter_conditions": [],
    }
]

TOOL_CONFIG = {
    "name": "lookup",
    "description": "Lookup tool",
    "type": "webhook",
    "api_schema": {
        "url": "https://api.example.com/webhook",
        "method": "POST",
    },
}


def main() -> int:
    state = {
        "tool_config": TOOL_CONFIG,
        "response_mocks": list(INITIAL_MOCKS),
        "requests": [],
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            state["requests"].append(("GET", self.path, None))
            if self.path != "/v1/convai/tools/tool_1":
                self.send_response(404)
                self.end_headers()
                return
            payload = {
                "id": "tool_1",
                "tool_config": state["tool_config"],
                "response_mocks": state["response_mocks"],
            }
            body = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_PATCH(self):
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            req_body = json.loads(raw) if raw else {}
            state["requests"].append(("PATCH", self.path, req_body))
            if self.path != "/v1/convai/tools/tool_1":
                self.send_response(404)
                self.end_headers()
                return
            state["tool_config"] = req_body.get("tool_config", state["tool_config"])
            # Matches ElevenLabs PATCH /v1/convai/tools/{tool_id}:
            # omitting `response_mocks` clears it to null on the server.
            state["response_mocks"] = req_body.get("response_mocks", None)
            payload = {
                "id": "tool_1",
                "tool_config": state["tool_config"],
                "response_mocks": state["response_mocks"],
            }
            body = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tool_configs"), exist_ok=True)
            with open(os.path.join(tmp, "tool_configs", "lookup.json"), "w") as f:
                json.dump(TOOL_CONFIG, f, indent=2)
            with open(os.path.join(tmp, "tools.json"), "w") as f:
                json.dump(
                    {
                        "tools": [
                            {
                                "type": "webhook",
                                "config": "tool_configs/lookup.json",
                                "id": "tool_1",
                            }
                        ]
                    },
                    f,
                    indent=2,
                )

            bin_env = os.environ.get("ELEVENLABS_BIN")
            if bin_env:
                cmd = shlex.split(bin_env)
            else:
                cmd = ["npx", "-y", "@elevenlabs/cli@1.20.0"]
            cmd += [
                "--base-url",
                f"http://127.0.0.1:{port}",
                "tools",
                "push",
                "--tool",
                "tool_1",
            ]

            env = os.environ.copy()
            env["HOME"] = tmp
            env["TMPDIR"] = tmp
            env.pop("XDG_CONFIG_HOME", None)
            env.pop("ELEVENLABS_BASE_URL", None)
            env.pop("ELEVENLABS_VIA", None)
            env.pop("ELEVENLABS_OUTPUT", None)
            env["NO_COLOR"] = "1"
            env["FERN_CLI_CREDENTIAL_STORE"] = "file"
            env["ELEVENLABS_API_KEY"] = "sk_0123456789abcdef0123456789abcdef01234567"
            env["ELEVENLABS_TELEMETRY"] = "0"

            proc = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True, text=True)
            print("CLI exit code:", proc.returncode)
            if proc.stdout.strip():
                print("CLI stdout:\n" + proc.stdout.strip())
            if proc.stderr.strip():
                print("CLI stderr:\n" + proc.stderr.strip())
    finally:
        server.shutdown()
        server.server_close()

    print("\nRequests received by mock server:")
    for method, path, body in state["requests"]:
        if body is None:
            print(f"  {method} {path}")
        else:
            print(f"  {method} {path} keys={sorted(body.keys())}")

    print("\nServer response_mocks before push:", json.dumps(INITIAL_MOCKS))
    print("Server response_mocks after push: ", json.dumps(state["response_mocks"]))

    if state["response_mocks"] != INITIAL_MOCKS:
        print("\nBUG REPRODUCED: tools push cleared response_mocks on the server.")
        return 1

    print("\nOK: tools push preserved response_mocks on the server.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
