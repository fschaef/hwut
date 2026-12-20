;; @hwut {
;;     title:      "HOCON parser: subset (A), annotated tree"
;;     choices {
;;         comments  { features: ["test_writing_support.guile.hocon"] }
;;         own-keys  { features: ["test_writing_support.guile.hocon"] }
;;         named     { features: ["test_writing_support.guile.hocon"] }
;;         binding   { features: ["test_writing_support.guile.hocon"] }
;;         paths     { features: ["test_writing_support.guile.hocon"] }
;;         derived   { features: ["test_writing_support.guile.hocon"] }
;;         escapes   { features: ["test_writing_support.guile.hocon"] }
;;         operators { features: ["test_writing_support.guile.hocon"] }
;;         range     { features: ["test_writing_support.guile.hocon"] }
;;         template  { features: ["test_writing_support.guile.hocon"] }
;;         faults    { features: ["test_writing_support.guile.hocon"] }
;;         fuzz      { features: ["test_writing_support.guile.hocon"] }
;;         numbers   { features: ["test_writing_support.guile.hocon"] }
;;         oneline   { features: ["test_writing_support.guile.hocon"] }
;;         positions { features: ["test_writing_support.guile.hocon"] }
;;         quoting   { features: ["test_writing_support.guile.hocon"] }
;;         refused   { features: ["test_writing_support.guile.hocon"] }
;;         scalars   { features: ["test_writing_support.guile.hocon"] }
;;         structure { features: ["test_writing_support.guile.hocon"] }
;;         triple    { features: ["test_writing_support.guile.hocon"] }
;;         unclosed  { features: ["test_writing_support.guile.hocon"] }
;;     }
;;     interactive: true
;; }
;;
;; SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
;; _____________________________________________________________________________
;;
;; PURPOSE: The Guile port of 'python/TEST/test-hwut_hocon.py', choice for
;;          choice, held against its GOOD files by '.link'. The tree is an
;;          s-expression; 'show' takes it apart with '(ice-9 match)'.
;; _____________________________________________________________________________
(add-to-load-path (string-append (dirname (canonicalize-path (current-filename))) "/.."))
(use-modules (hwut runner) (hwut pytext) (hwut hocon) (hwut deterministic-random)
             (ice-9 match))

(define (banner label)
  "RETURN: unspecified. Section heading."
  (display (string-append "\n--- " label " ---\n")))

(define (say . text-list)
  "RETURN: unspecified. The texts, joined, and a newline."
  (display (string-concatenate text-list))
  (newline))

(define* (lines text #:optional (line-offset 0) (column-offset 0))
  "RETURN: list of source lines, 'text' split at '\\n', offsets applied
uniformly."
  (let loop ((rest (string-split text #\newline)) (i 1) (result '()))
    (if (null? rest)
        (reverse result)
        (loop (cdr rest) (+ i 1)
              (cons (make-source-line (car rest) (+ i line-offset) column-offset) result)))))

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
        (at  hocon-position->string))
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

(define* (run label text #:optional (line-offset 0) (column-offset 0))
  "RETURN: unspecified. Parses 'text' and prints tree and faults."
  (banner label)
  (call-with-values (lambda () (hocon-parse (lines text line-offset column-offset) "f.hocon"))
    (lambda (document fault-list)
      (show document)
      (for-each (lambda (f) (say "FAULT " (hocon-fault->string f))) fault-list))))

(define (test-scalars)
  "RETURN: unspecified. Every scalar shape."
  (run "scalars"
       (string-append "a: bare\n"
                      "b: \"quoted \\\"x\\\" and \\n\"\n"
                      "c: 42\n"
                      "d: -3.14\n"
                      "e: 1e-6\n"
                      "f: true\n"
                      "g: no\n"
                      "h: make %.exe\n"
                      "i: \"colon-bound\"\n"
                      "j: null\n"
                      "k: nihil\n"
                      "l: \n")))

(define (test-numbers)
  "RETURN: unspecified. Every radix, the helper, and the split sign."
  (run "decimal, with sign and exponent"
       (string-append "a: 42\n"
                      "b: -0.12\n"
                      "c: +7e212\n"
                      "d: 6.02e23\n"
                      "e: .5\n"))
  (run "the visual helper enters no value"
       (string-append "a: 1_000\n"
                      "b: 7_000.5_5\n"))
  (run "hexadecimal, binary, octal"
       (string-append "a: 0xDEAD_BEEF\n"
                      "b: 0b0111_11_01\n"
                      "c: 0o3124\n"
                      "d: 0XFF\n"
                      "e: -0b1010\n"))
  (run "roman"
       (string-append "a: 0rIV\n"
                      "b: 0rMCMLXXXIV\n"
                      "c: -0rX\n"))
  (run "a sign standing apart from its digits"
       (string-append "a: - 0.12\n"
                      "b: + 7\n"
                      "c: - 0xFF\n"
                      "d: - -1.5e3\n"))
  (run "what spells no number is a string, and carries quotes"
       (string-append "a: 1.2.3\n"
                      "b: 0x\n"
                      "c: 0b012\n"
                      "d: 1__0\n"
                      "e: 0rIIII\n"
                      "f: 0rVX\n"))
  (run "no arithmetic: this language computes nothing"
       "a: 5 - 1\n"))

(define (test-quoting)
  "RETURN: unspecified. The quoted string, and the unquoted word."
  (run "quoted: blanks, comment markers and binders are content"
       (string-append "a: \"make %.exe\"\n"
                      "b: \"not # a comment\"\n"
                      "c: \"x = y\"\n"
                      "d: \"yes\"\n"))
  (run "unquoted: refused, and shown in the quotes it wants"
       (string-append "a: make\n"
                      "b: strip.pype\n"
                      "c: [one, two]\n"
                      "d: 1\n")))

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
                      "empty:    []\n")))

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

(define (test-refused)
  "RETURN: unspecified. The three constructs that do not exist here."
  (run "refused, each by name"
       (string-append "include \"other.conf\"\n"
                      "\"include\": \"a.conf\"\n"
                      "a: ${outside.value}\n"
                      "b += appended\n"
                      "d: survives\n")))

(define (test-triple)
  "RETURN: unspecified. The text of several lines."
  (run "several lines: indentation and blank ends go"
       (string-append "doc: \"\"\"\n"
                      "    First line.\n"
                      "\n"
                      "      indented more\n"
                      "    last line\n"
                      "    \"\"\"\n"
                      "after: 1\n"))
  (run "on one line; beside another entry; in a list"
       (string-append "a: \"\"\"one line\"\"\", b: 2\n"
                      "c: [\"\"\"x\"\"\", \"y\"]\n"))
  (run "as written: a quote, a backslash-n, a comment marker"
       "a: \"\"\"says \"no\" \\n # not a comment\"\"\"\n")
  (run "never closed: a fault, at its beginning"
       (string-append "a: 1\n"
                      "b: \"\"\"open\n"
                      "c: 2\n")))

(define (test-faults)
  "RETURN: unspecified. Faults accumulate; the parse completes."
  (run "faults accumulate"
       (string-append "a: 1\n"
                      "a: 2\n"
                      "b: \"unterminated\n"
                      "}\n"
                      "c {\n"
                      "    d: 3\n"))
  (run "a fault inside an object on one line: one fault each"
       (string-append "a { c++: 1 }\n"
                      "b { c = 1 }\n"
                      "d { e: 1 f: 2 }\n"
                      "g { h: ${x} }\n"
                      "i { j { k: 1 x } }\n"
                      "l: [1, ${y}, 2]\n"
                      "m: 1 }\n"
                      "n: 2\n")))

(define (test-unclosed)
  "RETURN: unspecified. A list whose ']' was forgotten ENDS."
  (run "a list closed by the object's brace"
       (string-append "\"@hwut\" { title: \"B\", choices: [ }\n"
                      "after: 1\n"))
  (run "a stray character in a list"
       "a: [1, ; 2]\n"))

(define FUZZ-SEED-VECTOR
  (vector
   (string-append "\"@hwut\" {\n"
                  "    title:    \"T\"\n"
                  "    choices:  [\"a\", \"b\"]\n"
                  "    tolerance { eq_pattern: [\"x.*\"] }\n"
                  "    n:        -1.5e3\n"
                  "    f:        true\n"
                  "}\n")
   (string-append "hwut {\n"
                  "    target     { clean: \"./c.sh\" }\n"
                  "    dependency { \"a.py\": [\"b.py one\"] }\n"
                  "    ignore:     [\"x\"]   // comment\n"
                  "    # comment\n"
                  "}\n")))
;;  WHAT A TYPO IS MADE OF: the characters HOCON gives meaning to, a few
;;  that it refuses by name, and some ordinary ones.
(define FUZZ-ALPHABET
  (list->vector (append (map string (string->list "{}[]\",=:#/\\$ \n\t-+.eE0a"))
                        '("\"\"\"" "${" "//" "+="))))
(define FUZZ-INPUT-N 3000)
(define FUZZ-BOUND-US 500000)            ; one parse takes well under a millisecond

(define (slice text i j)
  "RETURN: string, Python's 'text[i:j]' for 0 <= i, j: clamped to the text."
  (let ((n (string-length text)))
    (substring text (min i n) (max (min i n) (min j n)))))

(define (mutated stream text)
  "RETURN: string, 'text' edited by one to four random insertions,
deletions and duplications of a short stretch -- the stream consumed as the
Python test consumes it."
  (let loop ((k (stream-next-int stream 1 4)) (text text))
    (if (zero? k)
        text
        (let* ((n (string-length text))
               (i (stream-next-int stream 0 n)))
          (loop (- k 1)
                (case (stream-next-int stream 0 2)
                  ((0) (string-append (slice text 0 i) (stream-select stream FUZZ-ALPHABET)
                                      (slice text i n)))
                  ((1) (string-append (slice text 0 i) (slice text (+ i 1) n)))
                  (else
                   (let ((j (stream-next-int stream 0 n)))
                     (string-append (slice text 0 i) (slice text j (+ j 5))
                                    (slice text i n))))))))))

(define (test-fuzz)
  "RETURN: unspecified. Every mutated header ends and answers faults: a
parse past FUZZ-BOUND-US is cut by SIGALRM and counted a hang."
  (sigaction SIGALRM (lambda (signal) (throw 'hang)))
  (let ((stream (make-deterministic-stream 4711))
        (tally  (list (cons "clean" 0) (cons "with faults" 0) (cons "hang" 0) (cons "exception" 0)))
        (example '()))
    (define (count! key) "RETURN: unspecified; the tally of 'key' one higher." (let ((p (assoc key tally))) (set-cdr! p (+ (cdr p) 1))))
    (do ((k 0 (+ k 1))) ((= k FUZZ-INPUT-N))
      (let ((text (mutated stream (stream-select stream FUZZ-SEED-VECTOR))))
        (catch #t
          (lambda ()
            (setitimer ITIMER_REAL 0 0 0 FUZZ-BOUND-US)
            (call-with-values (lambda () (hocon-parse (lines text) "f.hocon"))
              (lambda (document fault-list)
                (setitimer ITIMER_REAL 0 0 0 0)
                (count! (if (null? fault-list) "clean" "with faults")))))
          (lambda (key . args)
            (setitimer ITIMER_REAL 0 0 0 0)
            (if (eq? key 'hang)
                (begin (count! "hang")
                       (unless (assoc "hang" example)
                         (set! example (append example (list (cons "hang" text))))))
                (begin (count! "exception")
                       (unless (assoc "exception" example)
                         (set! example (append example
                                               (list (cons "exception"
                                                           (string-append (symbol->string key)
                                                                          ": " (object->string args)
                                                                          "\n" text))))))))))))
    (sigaction SIGALRM SIG_DFL)
    (banner (string-append (number->string FUZZ-INPUT-N) " mutated headers"))
    (for-each (lambda (p) (say "    " (py-ljust (car p) 12) " " (number->string (cdr p)))) tally)
    (for-each (lambda (p) (say "FIRST " (string-upcase (car p)) ":\n" (cdr p))) example)))

(define (test-positions)
  "RETURN: unspecified. Offsets carried: the same text reported at its place
in a larger file, as an unwrapped header would be."
  (let ((text (string-append "hwut {\n"
                            "    title: \"T\"\n"
                            "}")))
    (run "plain: as its own file" text)
    (run "offset: same text, region begins at line 40, 3 columns stripped" text 39 3)))

(define (test-range)
  "RETURN: unspecified. The choice 'range' of the Python test."
  (run "decimal: the ends of 64-bit signed, and one beyond each"
       (string-append "a: 9223372036854775807\n"
                      "b: -9223372036854775808\n"
                      "c: - 9223372036854775808\n"
                      "d: 9223372036854775808\n"
                      "e: -9223372036854775809\n"))
  (run "hexadecimal, binary, octal: a 64-bit pattern, two's complement"
       (string-append "a: 0xFFFF_FFFF_FFFF_FFFF\n"
                      "b: 0x8000_0000_0000_0000\n"
                      "c: 0x7FFF_FFFF_FFFF_FFFF\n"
                      "d: - 0xFFFF_FFFF_FFFF_FFFF\n"
                      "e: 0b1111111111111111111111111111111111111111111111111111111111111111\n"
                      "f: 0o1777777777777777777777\n"
                      "g: 0x1_0000_0000_0000_0000\n"
                      "h: 0o2000000000000000000000\n"
                      "i: -0x8000_0000_0000_0000\n"))
  (run "float: beyond a double is a fault, never inf"
       (string-append "a: 1.7976931348623157e308\n"
                      "b: 1e999\n"
                      "c: -1e999\n"
                      "d: 1e-999\n"))
  (banner "the unsigned reading")
  (call-with-values (lambda () (hocon-parse (lines (string-append "a: -1\n"
                                                 "b: 0x8000_0000_0000_0000\n"
                                                 "c: 42\n"
                                                 "d: 0\n"
                                                 "e: 9223372036854775807\n"
                                                 "f: 1.5\n"
                                                 "g: true\n"
                                                 "h: \"7\"\n")) "f.hocon"))
    (lambda (document fault-list)
      (for-each (lambda (entry)
                  (let* ((value (hocon-scalar-value (hocon-entry-node entry)))
                         (u     (hocon-as-unsigned64 value)))
                    (say "    " (hocon-entry-key entry) "  " (py-repr value) " -> "
                         (if u (number->string u) "None"))))
                (hocon-object-entries document)))))

(define (test-escapes)
  "RETURN: unspecified. The choice 'escapes' of the Python test."
  (run "the four escapes"
       (string-append "a: \"tab\\there\"\n"
                      "b: \"line\\nbreak\"\n"
                      "c: \"say \\\"so\\\"\"\n"
                      "d: \"back\\\\slash\"\n"
                      "e: \"C:\\\\temp\"\n"))
  (run "no escape: a fault at the backslash, the string refused"
       (string-append "a: \"C:\\data\"\n"
                      "b: \"x\\qy\"\n"
                      "c: \"\\u00e9\"\n"
                      "d: \"two \\a and \\b\"\n"
                      "e: \"survives\"\n"))
  (run "in a key"
       (string-append "\"a\\qb\": 1\n"
                      "c: 2\n")))

(define (test-operators)
  "RETURN: unspecified. The choice 'operators' of the Python test."
  (run "operator signs are no key"
       (string-append "a: 5 - 1\n"
                      "b: 5 - = 1\n"
                      "c: 2 * 3\n"
                      "+: 1\n"
                      "--: 1\n"
                      "d: 4\n"))
  (run "a delimiter where a key stands"
       (string-append ": 1\n"
                      "= 2\n"
                      "e: 5\n"))
  (run "a key may hold such signs among others"
       (string-append "a-b: 1\n"
                      "\"x+\": 2\n"
                      "\"-\": 3\n")))

(define (test-template)
  "RETURN: unspecified. The choice 'template' of the Python test."
  (run "names filled in, from the enclosing object outwards"
       (string-append "root: \"/opt/gateway\"\n"
                      "caps {\n"
                      "    log:  $\"{root}/log\"\n"
                      "    deep: $\"{log}/deep\"\n"
                      "}\n"
                      "plain: \"{root} stays as written\"\n"
                      "brace: $\"{{root}} and }}\"\n"
                      "esc:   $\"\\t{root}\\n\"\n"
                      "list:  [$\"{root}/a\", \"{root}\"]\n"))
  (run "several lines: laid out first, then filled in"
       (string-append "two: \"x\\ny\"\n"
                      "doc: $\"\"\"\n"
                      "    head {two}\n"
                      "      tail {{ok}}\n"
                      "    \"\"\"\n"))
  (run "faults: each at its place"
       (string-append "port: 8080\n"
                      "a: $\"{a}\"\n"
                      "b: $\"{nowhere}\"\n"
                      "c: $\"port {port}\"\n"
                      "d: $\"lone } brace\"\n"
                      "e: $\"{ root }\"\n"
                      "f: $\"{open\"\n"
                      "g: $\"{}\"\n"
                      "h: $\"{-}\"\n"
                      "$\"k\": 1\n"
                      "later: \"L\"\n"
                      "i: $\"{caps}\"\n"
                      "caps { x: 1 }\n"
                      "j: $\"{caps}\"\n")))

(define (test-derived)
  "RETURN: unspecified. The choice 'derived' of the Python test."
  (run "computed from keys above"
       (string-append "vga_base:  0x4000_1000\n"
                      "adr_hsync: !\"{vga_base} + 0x10\"\n"
                      "adr_vsync: !\"{vga_base} + 0x14\"\n"
                      "stride:    !\"{vga_base} + 4 * (2 + 1)\"\n"
                      "seconds:   !\"5 * 60 * 60\"\n"
                      "negative:  !\"-(1 + 2) * - 0rIII\"\n"
                      "pattern:   !\"0xFFFF_FFFF_FFFF_FFFF + 2\"\n"
                      "list:      [!\"1 + 1\", !\"{adr_vsync} - {adr_hsync}\"]\n"))
  (run "the ends of 64-bit signed: reached, and left"
       (string-append "max:  9223372036854775807\n"
                      "a: !\"{max}\"\n"
                      "b: !\"{max} + 1\"\n"
                      "c: !\"- {max} - 1\"\n"
                      "d: !\"- {max} - 2\"\n"
                      "e: !\"{max} * 2\"\n"
                      "f: !\"- 0x8000_0000_0000_0000\"\n"))
  (run "faults: each at its place"
       (string-append "text: \"x\"\n"
                      "flag: true\n"
                      "a: !\"10 / 2\"\n"
                      "b: !\"1.5 + 1\"\n"
                      "c: !\"{text} + 1\"\n"
                      "d: !\"{flag} + 1\"\n"
                      "e: !\"{nowhere}\"\n"
                      "f: !\"\"\n"
                      "g: !\"1 +\"\n"
                      "h: !\"(1 + 2\"\n"
                      "i: !\"1 2\"\n"
                      "j: !\"0x\"\n"
                      "k: !\"1 + 1\n"
                      "l: 1\n")))


(define (test-ownkeys)
  "RETURN: unspecified. The choice 'ownkeys' of the Python test."
  (run "named below; no entry of the object"
       (string-append "private {\n"
                      "    root: \"/opt/rig\"\n"
                      "    base: 0x4000_0000\n"
                      "    log:  $\"{root}/log\"\n"
                      "}\n"
                      "title: $\"{root} probe\"\n"
                      "hsync: !\"{base} + 0x10\"\n"
                      "caps { deep: $\"{log}/deep\" }\n"))
  (run "an entry of the object stands before its private key"
       (string-append "private { x: \"private\" }\n"
                      "x: \"entry\"\n"
                      "y: $\"{x}\"\n"))
  (run "seen from inside the object only; stated above only"
       (string-append "a: $\"{later}\"\n"
                      "private { later: \"now\" }\n"
                      "inner { private { own: \"mine\" } }\n"
                      "b: $\"{own}\"\n"))
  (run "no braces: a fault; a second block describes further keys"
       (string-append "private: 5\n"
                      "private { a: \"1\" }\n"
                      "private { b: \"2\" }\n"
                      "c: $\"{a}\"\n"
                      "d: $\"{b}\"\n")))

(define (test-named)
  "RETURN: unspecified. The choice 'named' of the Python test."
  (run "in quotes: template, text of several lines, expression"
       (string-append "\"shop.sh report\": \"red\"\n"
                      "\"base addr\": 0x20\n"
                      "base: 0x10\n"
                      "a: $\"{\"shop.sh report\"} failed\"\n"
                      "b: !\"{\"base addr\"} + {base}\"\n"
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
                      "b: !\"{caps.deep.n} * 2\"\n"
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
                      "h: !\"{\"k\"} + 1\"\n"
                      "i: $\"{\"k}\"\n"
                      "j: !\"{\"k} + 1\"\n")))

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
  (run "private: a second block and a path describe further keys"
       (string-append "private { r: \"R\" }\n"
                      "private { s: \"S\" }\n"
                      "private.t: \"T\"\n"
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


(hwut-runner-run
 (make-hwut-runner (command-line) "HOCON parser: subset (A), annotated tree;"
                   `(("scalars"   . ,test-scalars)
                     ("numbers"   . ,test-numbers)
                     ("quoting"   . ,test-quoting)
                     ("structure" . ,test-structure)
                     ("oneline"   . ,test-oneline)
                     ("comments"  . ,test-comments)
                     ("refused"   . ,test-refused)
                     ("triple"    . ,test-triple)
                     ("unclosed"  . ,test-unclosed)
                     ("fuzz"      . ,test-fuzz)
                     ("faults"    . ,test-faults)
                     ("positions" . ,test-positions)
                     ("range"     . ,test-range)
                     ("escapes"   . ,test-escapes)
                     ("operators" . ,test-operators)
                     ("template"  . ,test-template)
                     ("own-keys"  . ,test-ownkeys)
                     ("named"     . ,test-named)
                     ("binding"   . ,test-binding)
                     ("paths"     . ,test-paths)
                     ("derived"   . ,test-derived))))
