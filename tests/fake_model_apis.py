"""A local stand-in for the Claude and OpenAI APIs, so that the run scripts can be tested for free.

It answers only what the scripts use, checks each request the way the real API would where that
matters here, and remembers what it was asked (`log`). Nothing leaves this computer.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RATINGS = ["overall", "claims_evidence", "methods", "advancing_knowledge", "logic_communication",
           "open_science", "global_relevance"]


def evaluation():
    metrics = {k: {"midpoint": 70, "lower_bound": 55, "upper_bound": 85} for k in RATINGS}
    metrics.update({k: {"score": 3.5, "ci_lower": 2.5, "ci_upper": 4.5} for k in ("tier_should", "tier_will")})
    return json.dumps({"assessment_summary": "A test answer.", "metrics": metrics})


def claude_message(number, model, stop_reason="end_turn", text=None):
    return {"id": f"msg_{number}", "type": "message", "role": "assistant", "model": model,
            "content": [{"type": "thinking", "thinking": "A summary.", "signature": "c2ln"},
                        {"type": "text", "text": evaluation() if text is None else text}],
            "stop_reason": stop_reason, "stop_sequence": None,
            "usage": {"input_tokens": 100000, "output_tokens": 5000}}


class FakeApis:
    """`with FakeApis() as api:` serves both APIs at api.url until the block ends."""

    def __init__(self, key="test-key-1234"):
        self.key, self.log, self.batches, self.files, self.responses = key, [], {}, set(), {}
        self.settings = []  # model and effort of every accepted Claude request
        self.batch_outcome = {}  # custom_id -> "refusal", "cut", "errored" or "broken"; one time each
        self.polls_until_done = 1
        self.sol_readings = 2.9  # how often GPT-6.2 Sol goes over a paper in Pro mode
        self.over_limit = 0  # so many accepted jobs fail because of too many tokens per minute

    def __enter__(self):
        api = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def send(self, data, status=200, kind="application/json"):
                body = data if isinstance(data, bytes) else json.dumps(data).encode()
                self.send_response(status)
                self.send_header("content-type", kind)
                self.send_header("content-length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def handle_one(self, method):
                body = self.rfile.read(int(self.headers.get("content-length") or 0))
                sent_key = self.headers.get("x-api-key") or (self.headers.get("authorization") or "")[7:]
                api.log.append((method, self.path, len(body)))
                if sent_key != api.key:
                    return self.send({"type": "error", "error": {"type": "authentication_error", "message": "wrong key"}}, 401)
                api.answer(self, method, self.path.split("?")[0], body)

            def do_GET(self):
                self.handle_one("GET")

            def do_POST(self):
                self.handle_one("POST")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *args):
        self.server.shutdown()
        self.server.server_close()

    def count(self, method, path):
        return sum(m == method and p.split("?")[0] == path for m, p, _ in self.log)

    # ----- what the real APIs would refuse

    def problem(self, request, streaming):
        if request.get("model") not in ("claude-opus-5-6", "claude-fable-5-2"):
            return "unknown model"
        if bool(request.get("stream")) != streaming:
            return "stream is only for direct calls"
        if request.get("thinking", {}).get("type") != "adaptive" or "temperature" in request or "fallbacks" in request:
            return "unsupported setting"
        out = request.get("output_config", {})
        if out.get("effort") not in ("high", "max") or out.get("format", {}).get("type") != "json_schema":
            return "effort or schema missing"
        if '"minimum"' in json.dumps(out) or '"maximum"' in json.dumps(out):
            return "number ranges are not supported"
        document = request["messages"][0]["content"][0]
        if document["type"] != "document" or not document["source"]["data"].startswith("JVBERi"):
            return "no PDF"
        self.settings.append((request["model"], out["effort"]))
        return None

    def answer(self, http, method, path, body):
        number = len(self.log)
        if path == "/v1/messages" and method == "POST":
            request = json.loads(body)
            if problem := self.problem(request, streaming=True):
                return http.send({"type": "error", "error": {"type": "invalid_request_error", "message": problem}}, 400)
            return http.send(self.stream(claude_message(number, request["model"])), kind="text/event-stream")
        if path == "/v1/messages/batches" and method == "POST":
            requests = json.loads(body)["requests"]
            for r in requests:
                if problem := self.problem(r["params"], streaming=False):
                    return http.send({"type": "error", "error": {"type": "invalid_request_error", "message": problem}}, 400)
            batch = {"id": f"msgbatch_{number}", "ids": {r["custom_id"]: r["params"]["model"] for r in requests}, "polls": 0}
            self.batches[batch["id"]] = batch
            return http.send(self.batch(batch))
        if path.startswith("/v1/messages/batches/") and path.endswith("/results"):
            return http.send(self.results(self.batches[path.split("/")[4]], number), kind="application/binary")
        if path.startswith("/v1/messages/batches/"):
            batch = self.batches[path.split("/")[4]]
            batch["polls"] += 1
            return http.send(self.batch(batch))
        if path == "/v1/files" and method == "POST":
            self.files.add(f"file-{number}")
            return http.send({"id": f"file-{number}", "object": "file", "bytes": len(body), "created_at": 0,
                              "filename": "x.pdf", "purpose": "assistants", "status": "processed"})
        if path == "/v1/responses" and method == "POST":
            request = json.loads(body)
            if request["input"][1]["content"][0]["file_id"] not in self.files:
                return http.send({"error": {"message": "No such file", "type": "invalid_request_error", "code": "not_found"}}, 404)
            sol = {"mode": "pro", "effort": "high", "summary": "auto"}
            if request["model"] == "gpt-6.2-sol" and (request["reasoning"] != sol or not request["background"] or "background_options" in request
                                                      or request["text"]["format"]["type"] != "json_schema"):
                return http.send({"error": {"message": "not Pro mode at normal speed", "type": "invalid_request_error", "code": "x"}}, 400)
            self.responses[f"resp_{number}"] = request
            return http.send(self.response(f"resp_{number}", "queued"))
        if path.startswith("/v1/responses/"):
            if self.over_limit:
                self.over_limit -= 1
                failed = {"status": "failed", "output": [], "usage": None, "error": {"code": "rate_limit_exceeded", "message": "tokens per min"}}
                return http.send(dict(self.response(path.split("/")[3], "completed"), **failed))
            return http.send(self.response(path.split("/")[3], "completed"))
        return http.send({"error": {"message": f"not part of the test server: {path}"}}, 404)

    def batch(self, batch):
        ended = batch["polls"] >= self.polls_until_done
        return {"id": batch["id"], "type": "message_batch", "processing_status": "ended" if ended else "in_progress",
                "request_counts": {"processing": 0 if ended else len(batch["ids"]), "succeeded": len(batch["ids"]) if ended else 0,
                                   "errored": 0, "canceled": 0, "expired": 0},
                "created_at": "2026-12-27T12:00:00Z", "expires_at": "2026-12-28T12:00:00Z", "ended_at": None,
                "archived_at": None, "cancel_initiated_at": None, "results_url": f"{self.url}/v1/messages/batches/{batch['id']}/results"}

    def results(self, batch, number):
        lines = []
        for i, custom_id in enumerate(reversed(batch["ids"])):  # the real API returns them in any order
            outcome = self.batch_outcome.pop(custom_id, None)
            if outcome == "errored":
                result = {"type": "errored", "error": {"type": "error", "request_id": None,
                                                       "error": {"type": "api_error", "message": "server trouble"}}}
            else:
                message = claude_message(f"{number}_{i}", batch["ids"][custom_id], {"refusal": "refusal", "cut": "max_tokens"}.get(outcome, "end_turn"),
                                         {"refusal": "", "cut": '{"assessment', "broken": "{}"}.get(outcome))
                result = {"type": "succeeded", "message": message}
            lines.append(json.dumps({"custom_id": custom_id, "result": result}))
        return "\n".join(lines).encode()

    @staticmethod
    def stream(message):
        start = dict(message, content=[], stop_reason=None, usage=dict(message["usage"], output_tokens=1))
        events = [{"type": "message_start", "message": start}]
        for i, block in enumerate(message["content"]):
            empty = dict(block, **{k: "" for k in ("thinking", "text", "signature") if k in block})
            events.append({"type": "content_block_start", "index": i, "content_block": empty})
            for key, delta in (("thinking", "thinking_delta"), ("signature", "signature_delta"), ("text", "text_delta")):
                if key in block:
                    events.append({"type": "content_block_delta", "index": i, "delta": {"type": delta, key: block[key]}})
            events.append({"type": "content_block_stop", "index": i})
        events.append({"type": "message_delta", "delta": {"stop_reason": message["stop_reason"], "stop_sequence": None},
                       "usage": {"output_tokens": message["usage"]["output_tokens"]}})
        events.append({"type": "message_stop"})
        return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()

    def response(self, response_id, status):
        request = self.responses[response_id]
        done = status == "completed"
        tokens_in = int(50000 * self.sol_readings) if request["model"] == "gpt-6.2-sol" else 50000
        return {"id": response_id, "object": "response", "created_at": 0, "status": status, "model": request["model"], "error": None,
                "incomplete_details": None, "instructions": None, "metadata": {}, "parallel_tool_calls": True, "temperature": 1.0,
                "tool_choice": "auto", "tools": [], "top_p": 1.0, "background": True, "reasoning": request.get("reasoning"),
                "output": [{"id": "msg_1", "type": "message", "role": "assistant", "status": "completed",
                            "content": [{"type": "output_text", "text": evaluation(), "annotations": []}]}] if done else [],
                "usage": {"input_tokens": tokens_in, "input_tokens_details": {"cached_tokens": 0}, "output_tokens": 2000,
                          "output_tokens_details": {"reasoning_tokens": 300}, "total_tokens": tokens_in + 2000} if done else None}
