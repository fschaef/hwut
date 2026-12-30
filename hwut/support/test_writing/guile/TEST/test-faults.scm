;; @hwut {
;;     title:      "HWUCON parser: faults"
;;     choices {
;;         faults    { requirements: ["test_writing_support.guile.hwucon_faults"] }
;;         fuzz      { requirements: ["test_writing_support.guile.hwucon_faults"] }
;;         room      { requirements: ["test_writing_support.guile.hwucon_faults"] }
;;         refused   { requirements: ["test_writing_support.guile.hwucon_faults"] }
;;         unclosed  { requirements: ["test_writing_support.guile.hwucon_faults"] }
;;     }
;;     interactive: true
;; }
;;
;; SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
;; _____________________________________________________________________________
;;
;; PURPOSE: The Guile port of 'python/TEST/test-faults.py', choice for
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

(define (test-refused)
  "RETURN: unspecified. The three constructs that do not exist here."
  (run "refused, each by name"
       (string-append "include \"other.conf\"\n"
                      "\"include\": \"a.conf\"\n"
                      "a: ${outside.value}\n"
                      "b += appended\n"
                      "d: survives\n")))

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
                      "n: 2\n"))
  (run "one mistake, one fault: an unquoted string is one"
       (string-append "a: xx 1\n"
                      "b: [1 zz, 2]\n"
                      "c: [k: 1]\n"
                      "d: =1\n"
                      "e:1\n"
                      "f: [1, 2]\n"
                      "g: yes please\n"
                      "h: 99999999999999999999 x\n"
                      "i: [xx yy, 2]\n"
                      "j: 3\n")))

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
;;  WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few
;;  that it refuses by name, and some ordinary ones.
(define FUZZ-ALPHABET
  (list->vector (append (map string (string->list "{}[]\",=:#/\\$ \n\t-+.eE0a"))
                        '("\"\"\"" "${" "//" "+="))))
(define FUZZ-INPUT-N 3000)
(define FUZZ-BOUND-S 60)                 ; no parse comes near it: it only ends one that never would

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
parse past FUZZ-BOUND-S is cut by SIGALRM and counted a hang."
  (sigaction SIGALRM (lambda (signal) (throw 'hang)))
  (let ((stream (make-deterministic-stream 4711))
        (tally  (list (cons "clean" 0) (cons "with faults" 0) (cons "hang" 0) (cons "exception" 0)))
        (example '()))
    (define (count! key) "RETURN: unspecified; the tally of 'key' one higher." (let ((p (assoc key tally))) (set-cdr! p (+ (cdr p) 1))))
    (do ((k 0 (+ k 1))) ((= k FUZZ-INPUT-N))
      (let ((text (mutated stream (stream-select stream FUZZ-SEED-VECTOR))))
        (catch #t
          (lambda ()
            (setitimer ITIMER_REAL 0 0 FUZZ-BOUND-S 0)
            (call-with-values (lambda () (hwucon-parse text "f.hocon"))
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

(define (joined name-list none)
  "RETURN: string, the names, ', ' between them; 'none' where there are none."
  (if (null? name-list) none (string-join name-list ", ")))

(define (test-room)
  "RETURN: unspecified. The room for faults is the caller's to give: with none
given every fault is collected; with N the reading stops at the N-th, and
there is no document."
  (let ((text (string-append "a: 1\n" "b = 2\n" "c: yes\n" "d: [1, ${x}]\n" "e: 5\n")))
    (for-each (lambda (room)
                (banner (if room (string-append "room for " (number->string room)) "room for every fault"))
                (call-with-values (lambda () (hwucon-parse text "f.hocon" (make-hwucon-reading '() '() room)))
                  (lambda (document fault-list)
                    (for-each (lambda (f) (say "FAULT " (hwucon-fault->string f))) fault-list)
                    (say "entries: " (number->string (length (hwucon-object-entries document)))))))
              '(#f 1 2 3 9))))

(hwut-runner-run
 (make-hwut-runner (command-line) "HWUCON parser: faults;"
                   `(("refused"   . ,test-refused)
                     ("unclosed"  . ,test-unclosed)
                     ("fuzz"      . ,test-fuzz)
                     ("faults"    . ,test-faults)
                     ("room" . ,test-room))))
