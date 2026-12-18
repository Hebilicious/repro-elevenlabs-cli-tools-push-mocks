# Reproduction: `elevenlabs tools push` deletes `response_mocks`

Minimal reproduction for `elevenlabs/cli#221` on `@elevenlabs/cli` `1.20.0`.

## Problem

`elevenlabs tools push` updates an existing tool with `PATCH /v1/convai/tools/{tool_id}` and sends only `{"tool_config": ...}`. The ElevenLabs API treats an omitted `response_mocks` field as `null`, so `tools push` deletes all `response_mocks` saved on the server while reporting success (`exit 0`).

## Run the reproduction

Requires Python 3 and Node.js (`npx`). No ElevenLabs API key is necessary.

```sh
python3 repro.py
```

The script starts a local HTTP mock server that mirrors `GET /v1/convai/tools/{tool_id}` and `PATCH /v1/convai/tools/{tool_id}` (where omitting `response_mocks` sets it to `null`), then runs `@elevenlabs/cli@1.20.0` `tools push --tool tool_1`.

### Actual result (`1.20.0`)

`tools push` exits `0` and sends only `keys=['tool_config']`. `response_mocks` becomes `null`, and `repro.py` exits `1`:

```text
Requests received by mock server:
  PATCH /v1/convai/tools/tool_1 keys=['tool_config']

Server response_mocks before push: [{"mock_result": "{\"status\": \"ok\"}", "is_error": false, "parameter_conditions": []}]
Server response_mocks after push:  null

BUG REPRODUCED: tools push cleared response_mocks on the server.
```

### Expected result

`tools push` fetches the existing tool before the update and includes its `response_mocks` in the `PATCH` body, so `response_mocks` stays unchanged and `repro.py` exits `0`.

To test a local binary:

```sh
ELEVENLABS_BIN=/path/to/elevenlabs python3 repro.py
```

## Links

- Issue (fork): https://github.com/Hebilicious/elevenlabs-cli/issues/1
- Fix PR (fork): https://github.com/Hebilicious/elevenlabs-cli/pull/2
