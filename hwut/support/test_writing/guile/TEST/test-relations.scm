;; @hwut {
;;     title:      "HWUCON parser: relations"
;;     choices {
;;         own-keys  { requirements: ["test_writing_support.guile.hwucon_relations"] }
;;         derived   { requirements: ["test_writing_support.guile.hwucon_relations"] }
;;         template  { requirements: ["test_writing_support.guile.hwucon_relations"] }
;;         relations         { requirements: ["test_writing_support.guile.hwucon_relations"] }
;;         relation-faults   { requirements: ["test_writing_support.guile.hwucon_relations"] }
;;     }
;;     interactive: true
;; }
;;
;; SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
;; _____________________________________________________________________________
;;
;; PURPOSE: The Guile port of 'python/TEST/test-relations.py', choice for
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
                      "adr_hsync: !{ {vga_base} + 0x10 }\n"
                      "adr_vsync: !{ {vga_base} + 0x14 }\n"
                      "stride:    !{ {vga_base} + 4 * (2 + 1) }\n"
                      "seconds:   !{ 5 * 60 * 60 }\n"
                      "negative:  !{ -(1 + 2) * - 0rIII }\n"
                      "pattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }\n"
                      "list:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]\n"))
  (run "over several lines: a line end is a blank"
       (string-append "base: 0x4000_0000\n"
                      "adr:  !{\n"
                      "          {base}\n"
                      "        + 4 * ( 2\n"
                      "              + 1 ) }\n"
                      "next: !{ {\"adr\"} + 1 }, last: 1\n"))
  (run "the ends of 64-bit signed: reached, and left"
       (string-append "max:  9223372036854775807\n"
                      "a: !{ {max} }\n"
                      "b: !{ {max} + 1 }\n"
                      "c: !{ - {max} - 1 }\n"
                      "d: !{ - {max} - 2 }\n"
                      "e: !{ {max} * 2 }\n"
                      "f: !{ - 0x8000_0000_0000_0000 }\n"))
  (run "faults: each at its place"
       (string-append "text: \"x\"\n"
                      "flag: true\n"
                      "a: !{ 10 / 2 }\n"
                      "b: !{ 1.5 + 1 }\n"
                      "c: !{ {text} + 1 }\n"
                      "d: !{ {flag} + 1 }\n"
                      "e: !{ {nowhere} }\n"
                      "f: !{}\n"
                      "g: !{ 1 + }\n"
                      "h: !{ (1 + 2 }\n"
                      "i: !{ 1 2 }\n"
                      "j: !{ 0x }\n"
                      "k: !\"1 + 1\"\n"
                      "l: !{ 1 + 1\n"
                      "l: 1\n")))


(define (test-ownkeys)
  "RETURN: unspecified. The choice 'ownkeys' of the Python test."
  (run "named below; no entry of the object"
       (string-append "given {\n"
                      "    root: \"/opt/rig\"\n"
                      "    base: 0x4000_0000\n"
                      "    log:  $\"{root}/log\"\n"
                      "}\n"
                      "title: $\"{root} probe\"\n"
                      "hsync: !{ {base} + 0x10 }\n"
                      "caps { deep: $\"{log}/deep\" }\n"))
  (run "an entry of the object stands before its given key"
       (string-append "given { x: \"given\" }\n"
                      "x: \"entry\"\n"
                      "y: $\"{x}\"\n"))
  (run "seen from inside the object only; stated above only"
       (string-append "a: $\"{later}\"\n"
                      "given { later: \"now\" }\n"
                      "inner { given { own: \"mine\" } }\n"
                      "b: $\"{own}\"\n"))
  (run "no braces: a fault; a second block describes further keys"
       (string-append "given: 5\n"
                      "given { a: \"1\" }\n"
                      "given { b: \"2\" }\n"
                      "c: $\"{a}\"\n"
                      "d: $\"{b}\"\n")))

(define relation-text
  (string-append
   "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]\n"
   "base:  [\"-Wall\"]\n"
   "extra: [\"-g\", \"-O0\"]\n"
   "all:   ~[ {base}, \"-O2\", {extra} ]\n"
   "none:  ~[]\n"
   "tool {\n"
   "    flags: ~[ {base}, \"-c\" ]\n"
   "    exe:   \"hwut\"\n"
   "    @OS.WINDOWS { flags: ~[ {flags}, \"/utf-8\" ], exe: $\"{exe}.exe\" }\n"
   "    license: \"free\"\n"
   "    shell:   \"sh\"\n"
   "    retries: 1\n"
   "    port:    !{ {retries} * 2 }\n"
   "    @OS.BSD   { shell: \"csh\", retries: 3, port: !{ {port} + 1 } }\n"
   "    @OS.LINUX : @OS.BSD { }\n"
   "    @OS.MACOS : @OS.LINUX { license: \"commercial\" }\n"
   "}\n"
   "env { PATH: \"/bin\" }\n"
   "@OS.WINDOWS { env { PATH: $\"{PATH};C:/rig\" } }\n"))

(define relation-fault-text
  (string-append
   "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]\n"
   "n: 3\n"
   "a: ~[ {n} ]\n"
   "b: ~[ {nowhere} ]\n"
   "c: ~[ \"x\" \"y\" ]\n"
   "d: ~[ {d} ]\n"
   "t { k: 1\n"
   "    @OS.LINUX : @OS.BSD { k: 2 }\n"
   "    @OS.BSD { k: 3 }\n"
   "    @OS.WINDOWS : @CPU.ARM { k: 4 }\n"
   "    @OS.MACOS : { k: 5 }\n"
   "    @OS.SOLARIS { k: $\"{k}\", j: $\"{j}\" }\n"
   "    j: \"late\" }\n"))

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

(define (test-relations)
  "RETURN: unspecified. List and variant relations, read for none and each."
  (for-each (lambda (name-list) (run-for "read for " relation-text name-list))
            '(() ("OS.WINDOWS") ("OS.BSD") ("OS.LINUX") ("OS.MACOS"))))

(define (test-relation-faults)
  "RETURN: unspecified. The faults of relations, the same for every reading."
  (for-each (lambda (name-list) (run-for "faults, read for " relation-fault-text name-list))
            '(() ("OS.LINUX") ("OS.WINDOWS") ("OS.SOLARIS"))))


(hwut-runner-run
 (make-hwut-runner (command-line) "HWUCON parser: relations;"
                   `(("template"  . ,test-template)
                     ("own-keys"  . ,test-ownkeys)
                     ("relations"       . ,test-relations)
                     ("relation-faults" . ,test-relation-faults)
                     ("derived"   . ,test-derived))))
