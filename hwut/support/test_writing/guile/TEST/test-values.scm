;; @hwut {
;;     title:      "HWUCON parser: values"
;;     choices {
;;         escapes   { requirements: ["test_writing_support.guile.hwucon_values"] }
;;         operators { requirements: ["test_writing_support.guile.hwucon_values"] }
;;         range     { requirements: ["test_writing_support.guile.hwucon_values"] }
;;         numbers   { requirements: ["test_writing_support.guile.hwucon_values"] }
;;         quoting   { requirements: ["test_writing_support.guile.hwucon_values"] }
;;         scalars   { requirements: ["test_writing_support.guile.hwucon_values"] }
;;         triple    { requirements: ["test_writing_support.guile.hwucon_values"] }
;;     }
;;     interactive: true
;; }
;;
;; SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
;; _____________________________________________________________________________
;;
;; PURPOSE: The Guile port of 'python/TEST/test-values.py', choice for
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

(define* (run label text #:optional (line-offset 0) (column-offset 0))
  "RETURN: unspecified. Parses 'text' and prints tree and faults."
  (banner label)
  (call-with-values (lambda () (hwucon-parse (lines text line-offset column-offset) "f.hocon"))
    (lambda (document fault-list)
      (show document)
      (for-each (lambda (f) (say "FAULT " (hwucon-fault->string f))) fault-list))))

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
                      "k: nihil\nm: True\nn: NULL\n"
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
                      "c: -0rX\nd: 0rMMMCMXCIX\n"))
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
                      "f: 0rVX\ng: 0rMMMM\n"))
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
  (call-with-values (lambda () (hwucon-parse (lines (string-append "a: -1\n"
                                                 "b: 0x8000_0000_0000_0000\n"
                                                 "c: 42\n"
                                                 "d: 0\n"
                                                 "e: 9223372036854775807\n"
                                                 "f: 1.5\n"
                                                 "g: true\n"
                                                 "h: \"7\"\n")) "f.hocon"))
    (lambda (document fault-list)
      (for-each (lambda (entry)
                  (let* ((value (hwucon-scalar-value (hwucon-entry-node entry)))
                         (u     (hwucon-as-unsigned64 value)))
                    (say "    " (hwucon-entry-key entry) "  " (py-repr value) " -> "
                         (if u (number->string u) "None"))))
                (hwucon-object-entries document)))))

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

(define (joined name-list none)
  "RETURN: string, the names, ', ' between them; 'none' where there are none."
  (if (null? name-list) none (string-join name-list ", ")))

(hwut-runner-run
 (make-hwut-runner (command-line) "HWUCON parser: values;"
                   `(("scalars"   . ,test-scalars)
                     ("numbers"   . ,test-numbers)
                     ("quoting"   . ,test-quoting)
                     ("triple"    . ,test-triple)
                     ("range"     . ,test-range)
                     ("escapes"   . ,test-escapes)
                     ("operators" . ,test-operators))))
