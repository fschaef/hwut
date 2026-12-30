;; @hwut {
;;     title:      "HWUCON parser: structure"
;;     choices {
;;         comments  { requirements: ["test_writing_support.guile.hwucon_structure"] }
;;         named     { requirements: ["test_writing_support.guile.hwucon_structure"] }
;;         binding   { requirements: ["test_writing_support.guile.hwucon_structure"] }
;;         blanks    { requirements: ["test_writing_support.guile.hwucon_structure"] }
;;         paths     { requirements: ["test_writing_support.guile.hwucon_structure"] }
;;         oneline   { requirements: ["test_writing_support.guile.hwucon_structure"] }
;;         structure { requirements: ["test_writing_support.guile.hwucon_structure"] }
;;     }
;;     interactive: true
;; }
;;
;; SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
;; _____________________________________________________________________________
;;
;; PURPOSE: The Guile port of 'python/TEST/test-structure.py', choice for
;;          choice, held against its GOOD files by '.link'. The tree is an
;;          s-expression; 'show' takes it apart with '(ice-9 match)'.
;; _____________________________________________________________________________
(add-to-load-path (string-append (dirname (canonicalize-path (current-filename))) "/.."))
(use-modules (hwut runner) (hwut pytext) (hwucon) (hwut deterministic-random)
             (ice-9 match))

(define (banner label)
  "RETURN: unspecified. Section heading."
  (display (string-append "\n--- " label " ---\n")))

(define (say . text-list)
  "RETURN: unspecified. The texts, joined, and a newline."
  (display (string-concatenate text-list))
  (newline))

(define (type-name value)
  "RETURN: string, the name of the Python type the scalar 'value' stands for."
  (cond ((string? value)  "str")
        ((boolean? value) "bool")
        ((eq? value 'null) "NoneType")
        ((exact? value)   "int")
        (else             "float")))

(define* (show node #:optional (indent 0))
  "RETURN: unspecified. Prints the annotated tree, positions included."
  (let ((pad (make-string (* 4 indent) #\space))
        (at  hwucon-position->string))
    (match node
      (('object position entry ...)
       (say pad "{ at " (at position))
       (for-each (match-lambda
                   (('entry key key-position value)
                    (say pad "  key '" key "' at " (at key-position) " ->")
                    (show value (+ indent 1))))
                 entry)
       (say pad "}"))
      (('list position item ...)
       (say pad "[ at " (at position))
       (for-each (lambda (i) (show i (+ indent 1))) item)
       (say pad "]"))
      (('scalar position value)
       (say pad (py-repr value) " (" (type-name value) ") at " (at position))))))

(define (run label text)
  "RETURN: unspecified. Parses 'text' and prints tree and faults."
  (banner label)
  (call-with-values (lambda () (hwucon-parse text "f.hocon"))
    (lambda (document fault-list)
      (show document)
      (for-each (lambda (f) (say "FAULT " (hwucon-fault->string f))) fault-list))))

(define (test-structure)
  "RETURN: unspecified. Objects, lists, nesting."
  (run "nesting and key-brace"
       (string-append "outer {\n"
                      "    inner: { deep: 1 }\n"
                      "    braced { x: 2 }\n"
                      "}\n"))
  (run "lists"
       (string-append "commas:   [one, two, three]\n"
                      "newlines: [\n"
                      "    1\n"
                      "    2\n"
                      "]\n"
                      "objects:  [ { a: 1 }, { a: 2 } ]\n"
                      "empty:    []\n"))
  ;; NESTING AS DEEP AS MEMORY ALLOWS: the two texts are made by a loop, as the reference makes them (spec/67 S-5). One level a line.
  (let ((times (lambda (part) (string-concatenate (make-list 1000 part)))))
    (run "1000 nested objects and lists, 1000 brackets"
         (string-append "given {\n" (times "o {\n") (times "}\n") "}\n"
                        "given {\nl: " (times "[\n") (times "]\n") "}\n"
                        "given {\nm: [\n" (times "{ m: [\n") "1\n" (times "] }\n") "]\n}\n"
                        "e: !{ " (times "(") "1" (times ")") " }\n"
                        "f: !{ " (times "-") "1 }\n"))
    (run "a fault 1000 levels deep: one fault, the rest read"
         (string-append "given {\n" (times "o {\n") "x: yes\n" (times "}\n") "}\n"
                        "after: 1\n")))
  (run "a byte order mark before the text"
       "﻿bom: 1\n"))

(define (test-oneline)
  "RETURN: unspecified. Entries sharing a line, without commas."
  (run "two entries, one line, no comma"
       "caps { timeout_sec: 30, network: false }\n")
  (run "a quoted value with blanks, beside a following key"
       "a { build: \"make %.exe\", timeout_sec: 5 }\n")
  (run "three entries, one line"
       "x { a: 1, b: \"two\", c: { d: 3 } }\n"))

(define (test-comments)
  "RETURN: unspecified. Both comment forms, whole-line and trailing."
  (run "comments"
       (string-append "# whole line\n"
                      "a: 1   # trailing\n"
                      "// slashes too\n"
                      "b: 2   // trailing slashes\n"
                      "c: bare value # comment cut\n")))

(define (test-named)
  "RETURN: unspecified. The choice 'named' of the Python test."
  (run "in quotes: template, text of several lines, expression"
       (string-append "\"shop.sh report\": \"red\"\n"
                      "\"base addr\": 0x20\n"
                      "base: 0x10\n"
                      "a: $\"{\"shop.sh report\"} failed\"\n"
                      "b: !{ {\"base addr\"} + {base} }\n"
                      "c: $\"\"\"\n"
                      "    {\"shop.sh report\"} twice\n"
                      "    \"\"\"\n"))
  (run "a key is its text however written; an escape in the name"
       (string-append "root: \"/opt\"\n"
                      "\"say \\\"hi\\\"\": \"hello\"\n"
                      "a: $\"{\"root\"}/x\"\n"
                      "b: $\"{\"say \\\"hi\\\"\"} there\"\n"))
  (run "by path"
       (string-append "caps.log: \"/var\"\n"
                      "caps.deep.n: 3\n"
                      "\"caps.log\": \"one key\"\n"
                      "a: $\"{caps.log}/x\"\n"
                      "b: !{ {caps.deep.n} * 2 }\n"
                      "c: $\"{\"caps.log\"}\"\n"))
  (run "faults"
       (string-append "k: \"v\"\n"
                      "n: 3\n"
                      "a: $\"{\"nope\"}\"\n"
                      "b: $\"{\"n\"}\"\n"
                      "c: $\"{\"k\" }\"\n"
                      "d: $\"{\"\"}\"\n"
                      "e: $\"{\"a\\qb\"}\"\n"
                      "f: $\"{k.x}\"\n"
                      "g: $\"{k..x}\"\n"
                      "h: !{ {\"k\"} + 1 }\n"
                      "i: $\"{\"k}\"\n"
                      "j: !{ {\"k} + 1 }\n")))

(define (test-blanks)
  "RETURN: unspecified. The choice 'blanks' of the Python test."
  (run "a no-break space, in a key and in a value"
       (string-append "k\u00A0: 1\n"
                      "k\u00A02: 2\n"
                      "\u00A0k3: 3\n"
                      "caps\u00A0{\n"
                      "    log: 1\n"
                      "}\n"
                      "v1:\u00A01\n"
                      "v2: 2\u00A0\n"
                      "v3: tr\u00A0ue\n"
                      "v4: [1,\u00A02 ]\n"
                      "ok: 3\n"))
  (run "the first and the last character of every range of the list"
       (string-append "k1\u0001: 1\n"
                      "k2\u0008: 1\n"
                      "k3\u000B: 1\n"
                      "k4\u000C: 1\n"
                      "k5\u000E: 1\n"
                      "k6\u001C: 1\n"
                      "k7\u001F: 1\n"
                      "k8\u007F: 1\n"
                      "k9\u009F: 1\n"
                      "k10\u00AD: 1\n"
                      "k11\u061C: 1\n"
                      "k12\u1680: 1\n"
                      "k13\u2000: 1\n"
                      "k14\u200B: 1\n"
                      "k15\u200E: 1\n"
                      "k16\u200F: 1\n"
                      "k17\u2028: 1\n"
                      "k18\u202F: 1\n"
                      "k19\u205F: 1\n"
                      "k20\u2060: 1\n"
                      "k21\u2066: 1\n"
                      "k22\u2069: 1\n"
                      "k23\u3000: 1\n"
                      "k24\uFEFF: 1\n"
                      "ok: 3\n"))
  (run "their neighbours: a blank, and letters of a key"
       (string-append "k1\u0009: 1\n"
                      "k2\u00A1: 1\n"
                      "k3\u00AC: 1\n"
                      "k4\u00AE: 1\n"
                      "k5\u200C: 1\n"
                      "k6\u200D: 1\n"
                      "k7\u2010: 1\n"
                      "k8\u2027: 1\n"
                      "k9\u2030: 1\n"
                      "k10\u205E: 1\n"
                      "k11\u3001: 1\n"))
  (run "no line end but LF, CR LF and CR"
       (string-append "a: 1\u000B\n"
                      "b: 1\u000C\n"
                      "c: 1\u0085\n"
                      "d: 1\u2028\n"
                      "e: 1\u2029\n"
                      "f: 1\n"
                      "g: x\n"))
  (run "quotes and comments keep it"
       (string-append "# a\u00A0comment\n"
                      "\"k\u00A0\": 1    #\u00A0and one behind a value\n"
                      "given { \"n\u00A0\": \"v\", s: \"in\u00A0side\" }\n"
                      "t: $\"{\"n\u00A0\"}\"    //\u00A0and another\n"))
  (run "a name in braces is written as a key is"
       (string-append "given { n: 1, s: \"x\", l: [1] }\n"
                      "a: !{ {n\u00A0} + 1 }\n"
                      "b: !{ 1 +\u00A01 }\n"
                      "c: $\"y{\u00A0s}\"\n"
                      "d: ~[ {l\u00A0} ]\n"
                      "ok: 3\n"))
  (run "variants"
       (string-append "variants\u00A0[ @OS [ LINUX,\u00A0BSD ] ]\n"
                      "a: 1\n"
                      "@\u00A0OS.LINUX { a: 2 }\n"
                      "@OS.BSD\u00A0: @OS.LINUX { a: 3 }\n"))
  (run "a column counts characters, not bytes"
       (string-append "\"\u00FC \u20AC \U01F600\": 1, z: 1\n"
                      "b { \"\u00FC \u20AC \U01F600\": 1 } c\n"
                      "d: $\"\u00FC \u20AC \U01F600 {nowhere}\"\n"
                      "e: !{ {\"\u00FC \u20AC \U01F600\"} }\n"
                      "f: [{ \"\u00FC \u20AC \U01F600\": 1 }, \"\u00FC \u20AC \U01F600\", x]\n"
                      "k\u00FC \u20AC \U01F600\u00A0: 1\n")))

(define (test-binding)
  "RETURN: unspecified. The choice 'binding' of the Python test."
  (run "':' binds, a brace binds; '=' and '+=' are refused"
       (string-append "a: 1\n"
                      "b = 2\n"
                      "c { x: 1 }\n"
                      "d: { y: 2 }\n"
                      "f += 1\n"))
  (run "',' and the line's end separate, a blank never does"
       (string-append "a: 1, b: 2\n"
                      "c: 3  d: 4\n"
                      "e { x: 1 } f: 2\n"
                      "l: [1, 2\n"
                      "    3]\n"
                      "m: [1 2]\n"
                      "n: true # comment\n"
                      "o: 1 // comment\n"))
  (run "the retired words, a binder without value"
       (string-append "a: yes\n"
                      "b: no\n"
                      "c: nil\n"
                      "d: none\n"
                      "e: nihil\n"
                      "f: null\n"
                      "g: [null, true, false]\n"
                      "h:\n"
                      "i: # comment\n"
                      "j { k: }\n"))
  (run "a bare key: blanks inside belong to it; '+' wants quotes"
       (string-append "a b c: \"abc\"\n"
                      "objective-c: 1\n"
                      "c++: 2\n"
                      "\"c++\": 3\n"
                      "k: $\"{a b c}!\"\n")))

(define (test-paths)
  "RETURN: unspecified. The choice 'paths' of the Python test."
  (run "a dot parts a path; a key in quotes is one key"
       (string-append "caps.timeout_sec: 30\n"
                      "caps.log: \"/var\"\n"
                      "\"delivery.json\": 1\n"
                      "a.b.c: true\n"))
  (run "further members: by a path, by a second brace, mixed"
       (string-append "caps { deep.x: 1 }\n"
                      "caps.deep.y: 2\n"
                      "caps { log: \"/var\" }\n"
                      "caps { deep { z: 3 } }\n"))
  (run "a member stands once"
       (string-append "a: 12\n"
                      "a: 13\n"
                      "b.x: 1\n"
                      "b.x: 2\n"
                      "b { x: 3 }\n"
                      "b: 4\n"))
  (run "what stands above is seen from a later brace of the object"
       (string-append "a { q: \"Q\" }\n"
                      "a { y: $\"{q}\" }\n"
                      "b.r: \"R\"\n"
                      "b.s: $\"{r}\"\n"))
  (run "given: a second block and a path describe further keys"
       (string-append "given { r: \"R\" }\n"
                      "given { s: \"S\" }\n"
                      "given.t: \"T\"\n"
                      "u: $\"{r}{s}{t}\"\n"))
  (run "faults: no object there, a name missing, three quotes, empty"
       (string-append "a: 12\n"
                      "a.z: 1\n"
                      "c..d: 1\n"
                      ".e: 1\n"
                      "f.: 1\n"
                      "\"\"\"k\"\"\": 1\n"
                      "\"\": 2\n"
                      "ok: 3\n")))

(define (joined name-list none)
  "RETURN: string, the names, ', ' between them; 'none' where there are none."
  (if (null? name-list) none (string-join name-list ", ")))

(hwut-runner-run
 (make-hwut-runner (command-line) "HWUCON parser: structure;"
                   `(("structure" . ,test-structure)
                     ("oneline"   . ,test-oneline)
                     ("comments"  . ,test-comments)
                     ("named"     . ,test-named)
                     ("binding"   . ,test-binding)
                     ("blanks"    . ,test-blanks)
                     ("paths"     . ,test-paths))))
