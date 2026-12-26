;; @hwut {
;;     title:      "HWUCON parser: access"
;;     choices {
;;         positions { requirements: ["test_writing_support.guile.hwucon_access"] }
;;         symbol-tables     { requirements: ["test_writing_support.guile.hwucon_access"] }
;;     }
;;     interactive: true
;; }
;;
;; SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
;; _____________________________________________________________________________
;;
;; PURPOSE: The Guile port of 'python/TEST/test-access.py', choice for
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

(define (test-positions)
  "RETURN: unspecified. Offsets carried: the same text reported at its place
in a larger file, as an unwrapped header would be."
  (let ((text (string-append "hwut {\n"
                            "    title: \"T\"\n"
                            "}")))
    (run "plain: as its own file" text)
    (run "offset: same text, region begins at line 40, 3 columns stripped" text 39 3)))

(define shared-text
  (string-append
   "variants [ @OS [ WINDOWS, LINUX ] ]\n"
   "given { root: \"/opt/rig\"\n"
   "        base: 0x4000_0000\n"
   "        @OS.WINDOWS { root: \"C:/rig\" } }\n"
   "title: \"shared\"\n"))

(define using-text
  (string-append
   "log:   $\"{root}/log\"\n"
   "hsync: !{ {base} + 0x10 }\n"
   "run:   $\"{test} {choice}\"\n"
   "given { base: 7 }\n"
   "own:   !{ {base} }\n"
   "shell: \"sh\"\n"
   "@OS.WINDOWS { shell: \"pwsh\" }\n"
   "lost:  $\"{nowhere}\"\n"))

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

(define (table-of text name-list)
  "RETURN: the symbol table of 'text', read for the variants 'name-list'."
  (let ((reading (make-hwucon-reading name-list '())))
    (hwucon-parse-for (lines text) "shared.conf" reading)
    (hwucon-reading-table reading)))

(define (test-symbol-tables)
  "RETURN: unspecified. A text's givens extracted and handed to another parse."
  (run "the shared text" shared-text)
  (for-each (lambda (name-list)
              (let ((table (table-of shared-text name-list)))
                (banner (string-append "its givens, read for " (joined name-list "no variant")))
                (show (hwucon-table-object table))
                (say "variants declared: " (joined (hwucon-table-variants table) "none"))
                (run-for "handed in, with {test, choice}, read for " using-text name-list
                         (list table (hwucon-symbol-table '(("test" . "test-a.py") ("choice" . "fast")))))))
            '(() ("OS.WINDOWS")))
  (run "nothing handed in" using-text)
  (banner "a text without givens")
  (say (if (table-of "a: 1\n" '()) "a table" "None")))

(hwut-runner-run
 (make-hwut-runner (command-line) "HWUCON parser: access;"
                   `(("positions" . ,test-positions)
                     ("symbol-tables"   . ,test-symbol-tables))))
