"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A SERVICE THAT STANDS IN FOR GITHUB OR JENKINS, for the pages of their
         dialects: a small HTTP server on this machine. It answers what the page
         has laid down for a question, each time the next one, the last for
         ever; what it was asked is shown, and whether the token came along.

    with StandIn(key_list) as service:
        service.url                      its address
        service.lay("GET", "/a", (200, {...}), (404, {...}))
        service.shown()                  what was asked since, printed
______________________________________________________________________________
"""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

#  No proxy of the machine stands between the page and its own server.
import os
for name in list(os.environ):
    if name.lower().endswith("_proxy"): del os.environ[name]


class StandIn:
    """The server; 'secret_list', the texts by which it knows the token."""

    def __init__(self, *secret_list):
        self._secret_list = secret_list
        self._answer_db   = {}
        self._asked_list  = []
        handler = type("Handler", (_Handler,), {"stand_in": self})
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.url     = "http://127.0.0.1:%i" % self._server.server_port

    def __enter__(self):
        """RETURN: StandIn, which answers from now on."""
        threading.Thread(target=self._server.serve_forever,
                         daemon=True).start()
        return self

    def __exit__(self, *_word_tuple):
        """RETURN: None. It answers no more."""
        self._server.shutdown()
        self._server.server_close()

    def lay(self, method, path, *answer_tuple):
        """RETURN: None. The question 'method' 'path' gets the answers
        (status, body[, headers]) in turn; a body that is no bytes goes out as
        JSON."""
        self._answer_db[(method, path)] = list(answer_tuple)

    def answer(self, method, path, header_db, body):
        """RETURN: (int, dict, bytes), the status, the headers and the body for
        a question, which is noted; 418, where nothing was laid down."""
        token = header_db.get("Authorization")
        self._asked_list.append("%s %s%s%s" % (
            method, path,
            "" if token is None else
            "  [token]" if any(secret in token
                               for secret in self._secret_list) else
            "  [another token]",
            "" if not body else "\n        %s" % body.decode()))
        found = self._answer_db.get((method, path))
        if not found: return 418, {}, b""
        answer = found[0] if len(found) == 1 else found.pop(0)
        status, content = answer[:2]
        return status, answer[2] if len(answer) > 2 else {}, \
               content if isinstance(content, bytes) \
               else json.dumps(content).encode()

    def shown(self):
        """RETURN: None. What it was asked since is printed."""
        for line in self._asked_list: print("    asked: %s" % self.masked(line))
        self._asked_list = []

    def taken(self):
        """RETURN: list of str, what it was asked since, as it came."""
        found, self._asked_list = self._asked_list, []
        return found

    def masked(self, text):
        """RETURN: str, 'text' without what differs from run to run."""
        text = str(text).replace(self.url, "<url>") \
                        .replace(self.url.partition("//")[2], "<host>")
        return re.sub(r"START_WORD=[0-9a-f]{32}", "START_WORD=<word>", text)


class _Handler(BaseHTTPRequestHandler):
    """One question to the StandIn 'stand_in'."""
    stand_in = None

    def _answered(self):
        """RETURN: None. The question is answered."""
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        status, header_db, content = self.stand_in.answer(
                                self.command, self.path, self.headers, body)
        self.send_response(status)
        for name, value in header_db.items(): self.send_header(name, value)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        try:
            self.wfile.write(content)
        except ConnectionError:
            pass                            # who asked has left (Ctrl-C)

    do_GET = do_POST = _answered

    def log_message(self, *_word_tuple):
        """RETURN: None. It keeps no log."""


def said(service, title, pair):
    """RETURN: what the question answered. 'title', the answer, a fault by kind
    and text, and what the StandIn 'service' was asked for it, are printed."""
    value, fault = pair
    print("%s:" % title)
    service.shown()
    if fault is not None:
        print("    %s: %s" % (fault.kind.name, service.masked(fault.text)))
    elif hasattr(value, "stage"):
        print("    %s, number %s, hosts done %s, result %s%s%s, revision %s"
              % (value.stage.name, value.run.number, sorted(value.done_set),
                 value.result, ", good" if value.good_f else "",
                 ", cancelled" if value.cancel_f else "", value.revision))
    else:
        print("    %s" % service.masked(value))
    return value
