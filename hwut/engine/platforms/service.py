"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A SERVICE THAT RUNS hwut ELSEWHERE (spec/88 section 5; L-4, L-12,
         L-13): GitHub Actions, a Jenkins. ONE BASE CLASS says what every
         service is asked; each DIALECT asks it in its service's own way.

    token, fault  = ServiceGithub.token_of(os.environ)
    service       = ServiceGithub("<owner>/<name>", token)
    service.ref_of(commit)        what the service is told to check out
    service.start(ref, field_db)  a run begins there: CServiceRun
    service.state(run)            how far it is: CServiceState
    service.cancel(run)           it is to end
    service.fetch(run, path)      its whole report, as the file 'path'
    service.cancel_line(run)      how a person ends it, as a command line

    service_github.py    ServiceGithub     GH_TOKEN
    service_jenkins.py   ServiceJenkins    JENKINS_TOKEN: '<user>:<token>'

EVERY QUESTION ANSWERS A PAIR (value, fault); one of the two is None. A FAULT IS
A VALUE, NO EXCEPTION: a CServiceFault, whose kind says what the caller can do:

    NO_TOKEN     the variable of the token is not set, or holds none
    NO_ANSWER    nothing came back, or 'not now': ask again later
    REFUSED      the token may not do this
    NOT_THERE    the service does not know the workflow, the run, the file
    NO_REF       it cannot be told to check out this commit
    NOT_NOW      a run that cannot be cancelled at this instant: not yet, or
                 not any more => 'state' says which; then again
    ODD          an answer that hwut does not understand

WHO CALLS DECIDES how long a question is asked again and what a person is told.
Nothing here waits, prints, or asks twice. ONE CALL MAY NOT BE SENT AGAIN ON
'NO_ANSWER': 'start', for a run may have begun.

THE INTERFACE IS SPOKEN BY PYTHON'S OWN LIBRARY: no program of the service and no
package is needed (5.1).

THE TOKEN goes to the address of the service and nowhere else: a redirect is
never followed unasked -- GitHub hands a file out from another machine, which
refuses whoever shows the token there (measured, 5.3). It stands in no text that
this package answers.
______________________________________________________________________________
"""
import http.client
import json
import os
import ssl
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from enum        import Enum, auto

ANSWER_SEC = 30        # so long one question may take


class E_ServiceFault(Enum):
    """What a fault means to the one who asked: see the head of this file."""
    NO_TOKEN  = auto()
    NO_ANSWER = auto()
    REFUSED   = auto()
    NOT_THERE = auto()
    NO_REF    = auto()
    NOT_NOW   = auto()
    ODD       = auto()


class E_ServiceStage(Enum):
    """How far a run is: nobody works at it yet; it runs; it has ended, and
    nothing of it goes on."""
    WAITING = auto()
    RUNNING = auto()
    ENDED   = auto()


@dataclass(frozen=True)
class CServiceFault:
    """Why a question has no answer: 'kind', an E_ServiceFault; 'text', one
    line for a person, without the token."""
    kind: E_ServiceFault
    text: str


@dataclass(frozen=True)
class CServiceRun:
    """A run that was started: 'number', by which the service knows it, None,
    while it only waits in a queue; 'address', its page for a person; 'queue',
    its place in the queue of a service that has one, else None."""
    number:  int | None
    address: str
    queue:   int | None = None


@dataclass(frozen=True)
class CServiceState:
    """A run at one instant.
        run        CServiceRun, with its number as soon as there is one
        stage      E_ServiceStage
        done_set   the names of the hosts whose work has ended
        result     the service's own word for how it ended ('failure',
                   'ABORTED'); None, while it has not
        good_f     it ended green
        cancel_f   it ended because somebody stopped it
        revision   the commit it was checked out at; None, while unknown"""
    run:      CServiceRun
    stage:    E_ServiceStage
    done_set: frozenset = frozenset()
    result:   str | None = None
    good_f:   bool = False
    cancel_f: bool = False
    revision: str | None = None


@dataclass(frozen=True)
class CAnswer:
    """What came back: 'code', the HTTP status; 'location', where it points,
    None: nowhere; 'body', its bytes."""
    code:     int
    location: str | None
    body:     bytes

    def data(self):
        """RETURN: what the body says as JSON; None, where it is none."""
        try:
            return json.loads(self.body)
        except ValueError:
            return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Python's library follows a redirect and takes the token along; this
    one hands the redirect back to who asked."""

    def redirect_request(self, *_word_tuple):
        """RETURN: None: not followed."""
        return None


class Service:
    """The service at the address 'url'; 'token', what its variable holds. The
    questions of the head of this file; each dialect answers them."""
    KIND           = None      # its word: 'hwut.run.indirect <KIND>'
    TOKEN_VARIABLE = None
    TOKEN_FORM     = "<token>"

    def __init__(self, url, token):
        self._url   = url.rstrip("/")
        self._token = token

    @classmethod
    def token_of(cls, environ):
        """
        RETURN: (str, None), the token that the variable of this dialect holds
                      in 'environ';
                (None, CServiceFault), where it is not set or holds none.
        """
        token = environ.get(cls.TOKEN_VARIABLE, "").strip()
        if not token:
            said = "is not set"
        elif not (token.isascii() and token.isprintable()
                  and " " not in token and cls._token_form_f(token)):
            said = "does not hold what it should"
        else:
            return token, None
        return None, CServiceFault(E_ServiceFault.NO_TOKEN,
                                   "%s %s => export %s=%s"
                                   % (cls.TOKEN_VARIABLE, said,
                                      cls.TOKEN_VARIABLE, cls.TOKEN_FORM))

    @staticmethod
    def _token_form_f(_token):
        """RETURN: bool, True where the token has the form of this dialect."""
        return True

    def ref_of(self, commit):
        """RETURN: (str, None), the word by which the service checks out
        'commit'; (None, CServiceFault), NO_REF where it has none for it."""
        raise NotImplementedError

    def start(self, ref, field_db):
        """RETURN: (CServiceRun, None), a run on 'ref' that gets the fields
        'field_db' (str -> str); (None, CServiceFault): none is known to have
        begun, and on NO_ANSWER one may have."""
        raise NotImplementedError

    def state(self, run):
        """RETURN: (CServiceState, None), the run 'run' now;
        (None, CServiceFault)."""
        raise NotImplementedError

    def cancel(self, run):
        """RETURN: (True, None), the service has taken the word that 'run' is
        to end -- 'state' says when it has; (None, CServiceFault), NOT_NOW where
        it did not take it."""
        raise NotImplementedError

    def fetch(self, run, path):
        """RETURN: (path, None), the file 'path' holds the whole report of
        'run', which has ended; (None, CServiceFault), NOT_THERE where the run
        left none."""
        raise NotImplementedError

    def cancel_line(self, run):
        """RETURN: str, the command line by which a person ends 'run'; the
        token stands in it by the name of its variable."""
        raise NotImplementedError

    def _authorization(self):
        """RETURN: str, the header by which the service knows who asks."""
        raise NotImplementedError

    def _asked(self, path, data=None, header_db=None, post_f=False):
        """
        RETURN: (CAnswer, None), whatever status it bears, but for those that
                      mean 'not now';
                (None, CServiceFault), NO_ANSWER.
        'path': below the address of the service. 'data': bytes that are sent;
        with them, or where 'post_f', it is a POST.
        """
        return self._sent("%s%s" % (self._url, path), data,
                          {**(header_db or {}),
                           "Authorization": self._authorization()},
                          post_f or data is not None)

    def _asked_elsewhere(self, url):
        """RETURN: as '_asked', of the address 'url' on another machine, which
        does NOT get the token."""
        return self._sent(url, None, {}, False)

    def _sent(self, url, data, header_db, post_f):
        """RETURN: as '_asked'. The one place from which anything is sent."""
        where = urllib.parse.urlsplit(url).netloc
        try:
            request = urllib.request.Request(
                          url, data=(data or b"") if post_f else None,
                          headers={"User-Agent": "hwut", **header_db},
                          method="POST" if post_f else "GET")
            opener  = urllib.request.build_opener(_NoRedirect)
            try:
                answer = opener.open(request, timeout=ANSWER_SEC)
            except urllib.error.HTTPError as error:
                answer = error
            with answer:
                result = CAnswer(answer.status, answer.headers["Location"],
                                 answer.read())
        except (OSError, http.client.HTTPException, ssl.SSLError,
                ValueError) as error:
            reason = getattr(error, "reason", None) or error
            return None, self._fault(E_ServiceFault.NO_ANSWER,
                                     "%s does not answer: %s"
                                     % (where, reason))
        if self._not_now_f(result, answer.headers):
            return None, self._fault(E_ServiceFault.NO_ANSWER,
                                     "%s answers 'not now' (%i)"
                                     % (where, result.code))
        return result, None

    def _not_now_f(self, answer, _header_db):
        """RETURN: bool, True where 'answer' says that the service works, but
        not at this instant."""
        return answer.code in (429, 502, 503, 504)

    def _fault(self, kind, text):
        """RETURN: CServiceFault of 'kind'; its text in one line, and the token,
        should a service have said it back, not in it."""
        return CServiceFault(kind, " ".join(
                   str(text).replace(self._token, "<token>").split()))

    def _fault_of(self, answer, what):
        """RETURN: CServiceFault, what the status of 'answer' means, which was
        none of those expected when the service was asked for 'what'."""
        kind = {401: E_ServiceFault.REFUSED, 403: E_ServiceFault.REFUSED,
                404: E_ServiceFault.NOT_THERE}.get(answer.code,
                                                   E_ServiceFault.ODD)
        said = self._said_by(answer)
        return self._fault(kind, "%s: %s%s"
                                 % (what, {401: "the token in %s is not taken"
                                                % self.TOKEN_VARIABLE,
                                           403: "the token in %s may not"
                                                % self.TOKEN_VARIABLE,
                                           404: "not there"}.get(
                                               answer.code,
                                               "answered %i" % answer.code),
                                    " (%s)" % said if said else ""))

    def _said_by(self, answer):
        """RETURN: str, the service's own words in 'answer', cut; "" where it
        gave none that a line can hold."""
        data = answer.data()
        said = data.get("message") if isinstance(data, dict) else None
        return said[:200] if isinstance(said, str) else ""

    def _odd(self, what, answer):
        """RETURN: CServiceFault: 'answer' came as expected and does not say
        'what' in a form that hwut knows."""
        return self._fault(E_ServiceFault.ODD,
                           "the answer (%i) does not say %s"
                           % (answer.code, what))


def written_file(path, content):
    """RETURN: None. The file 'path' holds the bytes 'content'; it stands
    whole or not at all."""
    part = path + ".part"
    with open(part, "wb") as handle: handle.write(content)
    os.replace(part, path)
