;; @hwut {
;;     title:      "HWUCON parser: variants"
;;     choices {
;;         "variants"        { requirements: ["test_writing_support.guile.hwucon_variants"] }
;;         variant-faults    { requirements: ["test_writing_support.guile.hwucon_variants"] }
;;     }
;;     interactive: true
;; }
;;
;; SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
;; _____________________________________________________________________________
;;
;; PURPOSE: The Guile port of 'python/TEST/test-variants.py', choice for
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

(define variant-text
  (string-append
   "variants [\n"
   "    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],\n"
   "                 LINUX, MACOS, BSD, QNX ]\n"
   "    @TRANSPORT [ TCP, UDP, CAN, MOST ]\n"
   "]\n"
   "# general first, the sections of an object at its end\n"
   "env { PYTHON:  \"python3\"\n"
   "      path:    [\"adm/tools\"]\n"
   "      command: $\"{PYTHON} -m hwut\"\n"
   "      @OS.WINDOWS { PYTHON: \"python\"\n"
   "                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: \"py -3.9\" }\n"
   "                                     @OS.WINDOWS.10.DESKTOP { PYTHON: \"py\" } } }\n"
   "      @OS.LINUX   { path: [\"/usr/local/bin\"] } }\n"
   "# an object in a section adapts the members it names, no more\n"
   "greeting { x: \"Hi\", y: \"world\" }\n"
   "@OS.WINDOWS { greeting { x: \"Hallo\" } }\n"
   "line: $\"{greeting.x} {greeting.y}\"\n"
   "# a section above the key it overrides\n"
   "@OS.BSD { tmp: \"/var/tmp\" }\n"
   "tmp: \"/tmp\"\n"
   "log: $\"{tmp}/hwut.log\"\n"
   "link { port: 5000, retries: 0\n"
   "       @OS.BSD { @TRANSPORT.TCP { port: 7000 }\n"
   "                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }\n"
   "# an object in a list; a given block\n"
   "step: [ { run: \"make\", @OS.WINDOWS { run: \"nmake\" } }, { run: \"test\" } ]\n"
   "given { root: \"/opt\"\n"
   "        @OS.WINDOWS { root: \"C:/hwut\" } }\n"
   "bin: $\"{root}/bin\"\n"))

(define variant-fault-text
  (string-append
   "variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]\n"
   "a: 1\n"
   "@OS.WINDOWS.12 { a: 2 }\n"
   "@WINDOWS { a: 2 }\n"
   "@OS.WINDOWS a: 2\n"
   "b { x: 0, @TRANSPORT.TCP { x: 1 }\n"
   "          @OS.WINDOWS    { x: 2 } }\n"
   "c { x: 0, @OS.LINUX { x: 1 }\n"
   "          @OS.LINUX { x: 2 } }\n"
   "d { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }\n"
   "e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }\n"
   "                @OS.LINUX { given { p: 1 } } }\n"
   "# a variant adapts what stands: no new key, an object as an object\n"
   "g { x: 1, h { y: 2 } }\n"
   "@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }\n"
   "variants [ @X [ Y ] ]\n"
   "f { variants [ @X [ Y ] ] }\n"
   "variants: 5\n"))

(define declaration-fault-text
  (string-append
   "variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]\n"))

(define (joined name-list none)
  "RETURN: string, the names, ', ' between them; 'none' where there are none."
  (if (null? name-list) none (string-join name-list ", ")))

(define* (run-for label text name-list #:optional (given '()))
  "RETURN: reading, filled in: 'text' was read for the variants 'name-list' and
with the tables 'given', and printed as 'run' prints it."
  (let ((reading (make-hwucon-reading name-list given)))
    (banner (string-append label (joined name-list "no variant")))
    (catch 'hwucon-refused
      (lambda ()
        (call-with-values (lambda () (hwucon-parse-for (lines text) "f.hocon" reading))
          (lambda (document fault-list)
            (show document)
            (for-each (lambda (f) (say "FAULT " (hwucon-fault->string f))) fault-list))))
      (lambda (key message) (say "ValueError: " message)))
    reading))

(define (test-variants)
  "RETURN: unspecified. One text read for no variant and three sets."
  (for-each (lambda (name-list)
              (say "triggered: "
                   (joined (hwucon-reading-triggered (run-for "read for " variant-text name-list)) "none")))
            '(() ("OS.WINDOWS") ("OS.WINDOWS" "OS.WINDOWS.10" "OS.WINDOWS.10.SERVER") ("OS.BSD" "TRANSPORT.UDP"))))

(define (test-variant-faults)
  "RETURN: unspecified. The faults of sections and declarations; the sets
refused."
  (for-each (lambda (name-list) (run-for "faults, read for " variant-fault-text name-list)) '(() ("OS.LINUX")))
  (run "faults of a declaration" declaration-fault-text)
  (for-each (lambda (name-list) (run-for "handed in: " variant-fault-text name-list))
            '(("OS.LINUX" "OS.WINDOWS") ("OS.WINDOWS.12") ("WINDOWS")))
  (banner "a text that declares nothing, read for OS.WINDOWS")
  (let ((reading (make-hwucon-reading '("OS.WINDOWS") '())))
    (call-with-values (lambda () (hwucon-parse-for (lines "a: 1\n") "f.hocon" reading))
      (lambda (document fault-list)
        (show document)
        (say "faults: " (number->string (length fault-list))
             "; triggered: " (joined (hwucon-reading-triggered reading) "none"))))))

(hwut-runner-run
 (make-hwut-runner (command-line) "HWUCON parser: variants;"
                   `(("variants"        . ,test-variants)
                     ("variant-faults"  . ,test-variant-faults))))
