;; @hwut {
;;     title:      "HWUCON parser: access"
;;     choices {
;;         positions { requirements: ["test_writing_support.guile.hwucon_access"] }
;;         sources   { requirements: ["test_writing_support.guile.hwucon_access"] }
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
(use-modules (rnrs bytevectors) (ice-9 binary-ports) (srfi srfi-1) (hwut runner) (hwut pytext) (hwucon) (hwut deterministic-random)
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

(define (test-positions)
  "RETURN: unspecified. Offsets carried: the same text reported at its place
in a larger file, as an unwrapped header would be."
  (let ((text (string-append "hwut {\n"
                            "    title: \"T\"\n"
                            "}")))
    (run "plain: as its own file" text)))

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
    (call-with-values (lambda () (hwucon-parse text "f.hocon" reading))
          (lambda (document fault-list)
            (show document)
            (for-each (lambda (f) (say "FAULT " (hwucon-fault->string f))) fault-list)))
    reading))

(define (table-of text name-list)
  "RETURN: the symbol table of 'text', read for the variants 'name-list'."
  (let ((reading (make-hwucon-reading name-list '())))
    (hwucon-parse text "shared.conf" reading)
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

(define source-text
  (string-append "name: \"probe\"\n"
                 "city: \"K\u00f6ln \U01F600\"\n"
                 "port = 7\n"
                 "last: [1, 2]\n"))

(define (shown source)
  "RETURN: string, what reading 'source' gives: the tree and the faults, as
'run' prints them."
  (with-output-to-string
    (lambda ()
      (call-with-values (lambda () (hwucon-parse source "f.hocon"))
        (lambda (document fault-list)
          (show document)
          (for-each (lambda (f) (say "FAULT " (hwucon-fault->string f))) fault-list))))))

(define (utf16 text order)
  "RETURN: bytevector, 'text' as UTF-16 of the byte order 'order', behind its
mark."
  (string->utf16 (string-append (string #\xfeff) text) order))

(define (joined-bytes . part-list)
  "RETURN: bytevector, the bytevectors 'part-list' one behind the other."
  (u8-list->bytevector (append-map bytevector->u8-list part-list)))

(define (replaced text end)
  "RETURN: string, 'text' with 'end' for each of its newlines."
  (string-join (string-split text #\newline) end))

(define (padded text n)
  "RETURN: string, 'text' made 'n' characters wide with blanks behind it."
  (string-append text (make-string (max 0 (- n (string-length text))) #\space)))

(define (test-sources)
  "RETURN: unspecified. One text in eighteen forms reads alike; bytes that are
no text are one fault."
  (banner "the text, lines ended by LF, a string")
  (let ((first (shown source-text)))
    (display first)
    (banner "the same text in every form")
    (for-each
     (lambda (end)
       (let* ((text  (replaced source-text (cdr end)))
              (bytes (string->utf8 text)))
         (for-each
          (lambda (form)
            (let ((answer (shown (cdr form))))
              (say (padded (car end) 6) " " (padded (car form) 16) " "
                   (if (string=? answer first) "as the first" (string-append "DIFFERS:\n" answer)))))
          (list (cons "a string" text)
                (cons "UTF-8" bytes)
                (cons "UTF-8 with mark" (joined-bytes (u8-list->bytevector '(#xEF #xBB #xBF)) bytes))
                (cons "UTF-16 LE" (utf16 text (endianness little)))
                (cons "UTF-16 BE" (utf16 text (endianness big)))
                (cons "a stream" (open-bytevector-input-port bytes))))))
     '(("LF" . "\n") ("CR LF" . "\r\n") ("CR" . "\r"))))
  (banner "bytes that are no text")
  (for-each
   (lambda (data)
     (call-with-values (lambda () (hwucon-parse data "f.hocon"))
       (lambda (document fault-list)
         (for-each (lambda (f) (say "FAULT " (hwucon-fault->string f))) fault-list)
         (say "entries: " (number->string (length (hwucon-object-entries document)))))))
   (list (joined-bytes (string->utf8 "a: 1\nb: \"") (u8-list->bytevector '(#xFF)) (string->utf8 "\"\n"))
         (joined-bytes (utf16 "a: 1\nb" (endianness little)) (u8-list->bytevector (list #x00 #xD8 (char->integer #\c) 0))))))

(hwut-runner-run
 (make-hwut-runner (command-line) "HWUCON parser: access;"
                   `(("positions" . ,test-positions)
                     ("symbol-tables"   . ,test-symbol-tables)
                     ("sources" . ,test-sources))))
