#!/usr/bin/env -S guile --no-auto-compile -s
!#
;; @hwut {
;;     title:     "Demo: a shop's stock -- what the directory's hwut.conf arranges"
;;     tolerance { stderr_ignored: true }
;;     choices {
;;         sell   { requirements: ["$p.region.unordered_table", "$p.compare.stderr_ignored", "$p.conf.collision"] }
;;         report { requirements: ["$p.conf.output_file", "$p.region.keyed_table_separator", "$p.conf.dependency",
;;                              "$p.conf.frame_scripts", "$p.conf.test_scripts", "$p.compare.stderr_ignored"]
;;                  output:   ["<stdout>", "stock.csv"] }
;;     }
;; }
;;
;; _____________________________________________________________________________
;; SUBJECT  the stock of a small shop, kept in two text files in 'TMP/': a
;;          delivery comes in, three clerks sell at once, and the stock is
;;          reported.
;;              stock.txt     'item quantity', one line per item
;;              journal.txt   'item change source', one line per movement
;; REQUIREMENT  Every movement of the stock is journalled, so that the stock
;;              always ADDS UP: opening quantity plus the journal's movements.
;;
;; THE DIRECTORY ARRANGES WHAT NO SINGLE TEST CAN -- in 'hwut.conf' beside
;; this file, read it first: 'on_entry'/'on_exit' and 'on_before_test'/
;; 'on_after_test' call 'fixture.scm'; 'apps' makes 'delivery.json' a test
;; ('execute' calls 'shop.scm deliver delivery.json'); 'collision' keeps it
;; and 'shop.scm sell' apart; 'dependency' runs 'shop.scm report' after both.
;; '../../python/TEST/shop.py' says each at length.
;;
;; NOTHING BUT 'collision' keeps the delivery and the sale apart: both read
;; the stock, change it and write it back, and run at the same time one would
;; overwrite what the other wrote. The clerks' mutex holds within one process.
;;
;; STDERR  Every movement of the stock is logged on stderr, as a server would;
;; the header's 'stderr_ignored: true' says the words there are no error.
;;
;; CHOICES
;; sell     three clerks sell at once, each in a thread of its own; a mutex
;;          lets one at a time at the stock. The sales print as '##! table
;;          unordered sep={;}'.
;; report   the stock, as '##! table key=0 sep={;}', and the same rows written
;;          to 'stock.csv' ('output'); then the frame log of the shop's tests.
;; deliver  (no choice -- 'execute' of 'delivery.json' calls it) books a
;;          delivery note: every line on the stock and into the journal.
;; _____________________________________________________________________________
(use-modules (ice-9 threads) (ice-9 rdelim) (srfi srfi-1))

(define HERE         (dirname (canonicalize-path (current-filename))))
(define STOCK-PATH   (string-append HERE "/TMP/stock.txt"))
(define JOURNAL-PATH (string-append HERE "/TMP/journal.txt"))
(define LOG-PATH     (string-append HERE "/TMP/frame.log"))

;;  What each clerk sells, one item per sale.
(define CLERK-LIST '(("anna"  "apple" "apple" "pear")
                     ("ben"   "apple" "plum")
                     ("chloe" "apple")))

(define (say . text-list)
  "RETURN: unspecified. The texts, joined, and a newline, on stdout."
  (display (string-concatenate text-list))
  (newline))

(define (complain . text-list)
  "RETURN: unspecified. The texts, joined, and a newline, on stderr."
  (display (string-append (string-concatenate text-list) "\n") (current-error-port)))

(define (read-lines path)
  "RETURN: list of strings, the lines of the file 'path', right-trimmed."
  (call-with-input-file path
    (lambda (port)
      (let loop ((result '()))
        (let ((line (read-line port)))
          (if (eof-object? line) (reverse result) (loop (cons (string-trim-right line) result))))))))

(define (stock-read)
  "RETURN: association list of item and quantity, the stock.
Exits 1 where there is none: 'on_entry' writes it."
  (unless (file-exists? STOCK-PATH)
    (complain "shop.scm: no " STOCK-PATH " -- 'on_entry' writes it; by hand: "
              "'hwut.execute fixture open'")
    (exit 1))
  (map (lambda (line)
         (let ((word (string-split line #\space)))
           (cons (car word) (string->number (cadr word)))))
       (read-lines STOCK-PATH)))

;;  ------------------------------------------------------------------- JSON
(define (json-read port)
  "RETURN: the JSON value read from 'port': an object as an association list
of key and value, an array as a list, a string, a number, #t, #f or 'null."
  (define (skip) (let ((c (peek-char port)))
                   (when (and (char? c) (char-whitespace? c)) (read-char port) (skip))))
  (define (expect text) (string-for-each (lambda (c) (unless (eqv? c (read-char port))
                                                       (error "json: expected" text)))
                                         text))
  (define (members close item)       ; RETURN: list of items up to 'close'
    (skip)
    (if (eqv? (peek-char port) close)
        (begin (read-char port) '())
        (let loop ((result (list (item))))
          (skip)
          (let ((c (read-char port)))
            (cond ((eqv? c #\,)   (loop (cons (item) result)))
                  ((eqv? c close) (reverse result))
                  (else           (error "json: unexpected" c)))))))
  (define (string-value)
    (read-char port)
    (let loop ((chars '()))
      (let ((c (read-char port)))
        (cond ((eqv? c #\") (list->string (reverse chars)))
              ((eqv? c #\\) (let ((e (read-char port)))
                              (loop (cons (case e ((#\n) #\newline) ((#\t) #\tab) (else e)) chars))))
              (else         (loop (cons c chars)))))))
  (define (value)
    (skip)
    (let ((c (peek-char port)))
      (cond ((eqv? c #\{) (read-char port)
                          (members #\} (lambda ()
                                         (skip)
                                         (let ((key (string-value)))
                                           (skip) (expect ":")
                                           (cons key (value))))))
            ((eqv? c #\[) (read-char port) (members #\] value))
            ((eqv? c #\") (string-value))
            ((eqv? c #\t) (expect "true")  #t)
            ((eqv? c #\f) (expect "false") #f)
            ((eqv? c #\n) (expect "null")  'null)
            (else (let loop ((chars '()))
                    (let ((c (peek-char port)))
                      (if (and (char? c) (string-index "+-0123456789.eE" c))
                          (loop (cons (read-char port) chars))
                          (string->number (list->string (reverse chars))))))))))
  (value))

;;  ------------------------------------------------------------- the choices
(define (move item delta source)
  "RETURN: unspecified. The stock of 'item' is changed by 'delta', the
movement journalled as from 'source' and logged on stderr. Throws where the
shop has no such item; nothing is changed then.

READ, CHANGE, WRITE BACK: who calls it sees to it that nobody else does so
meanwhile -- the clerks by their mutex, two test runs by 'collision'."
  (let* ((stock    (stock-read))
         (entry    (or (assoc item stock) (error "the shop has no" item)))
         (movement (string-append item " " (if (< delta 0) "" "+") (number->string delta) " " source)))
    (set-cdr! entry (+ (cdr entry) delta))
    (call-with-output-file STOCK-PATH
      (lambda (port)
        (for-each (lambda (row) (display (string-append (car row) " " (number->string (cdr row)) "\n") port))
                  stock)))
    (let ((port (open-file JOURNAL-PATH "a")))
      (display (string-append movement "\n") port)
      (close-port port))
    (complain "moved: " movement)))

(define (deliver path)
  "RETURN: unspecified. Books the delivery note in 'path' and prints it."
  (let* ((note      (call-with-input-file path json-read))
         (line-list (assoc-ref note "lines")))
    (for-each (lambda (line) (move (assoc-ref line "item") (assoc-ref line "qty") (assoc-ref note "note")))
              line-list)
    (say "delivery note " (assoc-ref note "note") " from " (assoc-ref note "supplier") ":")
    (for-each (lambda (line)
                (say "    " (string-pad-right (assoc-ref line "item") 6)
                     " +" (number->string (assoc-ref line "qty"))))
              line-list)))

(define (sell)
  "RETURN: unspecified. Three clerks sell at once; prints every sale."
  (let* ((lock       (make-mutex))
         (sale-list  '())
         (error-list '())
         (clerk      (lambda (name item-list)
                       (catch #t
                         (lambda ()
                           (for-each (lambda (item)
                                       (with-mutex lock
                                         (move item -1 name)
                                         (set! sale-list (cons (string-append item ";1") sale-list))))
                                     item-list))
                         (lambda (key . args)
                           (with-mutex lock
                             (set! error-list (cons (string-append name ": " (format #f "~a ~s" key args))
                                                    error-list))))))))
    (stock-read)                         ; exits here where there is no shop
    (for-each join-thread
              (map (lambda (entry) (call-with-new-thread (lambda () (clerk (car entry) (cdr entry)))))
                   CLERK-LIST))
    (unless (null? error-list)
      (complain "shop.scm: a sale failed -- " (string-join (reverse error-list) "; "))
      (exit 1))
    (say "sales, item;qty -- in the order the clerks booked them:")
    (say "##! table unordered sep={;}")
    (for-each say (reverse sale-list))
    (say "####")))

(define (report)
  "RETURN: unspecified. Prints the stock and the frame log; writes 'stock.csv'."
  (let* ((sorted   (sort (stock-read) (lambda (a b) (string<? (car a) (car b)))))
         (row-list (stable-sort sorted (lambda (a b) (< (cdr a) (cdr b)))))
         (row-text (lambda (row) (string-append (car row) ";" (number->string (cdr row))))))
    (call-with-output-file (string-append HERE "/stock.csv")
      (lambda (port)
        (display "item;qty\n" port)
        (for-each (lambda (row) (display (string-append (row-text row) "\n") port))
                  sorted)))
    (say "stock, item;qty (also written to stock.csv):")
    (say "##! table key=0 sep={;}")
    (for-each (lambda (row) (say (row-text row))) row-list)
    (say "####")
    (let* ((line-list (read-lines LOG-PATH))
           (own?      (lambda (line) (string-contains line "shop.scm report"))))
      (say "the frame, around the delivery and the sale:")
      (say "##! potpourri")
      (for-each say (remove own? line-list))
      (say "####")
      (for-each say (filter own? line-list)))))

(let* ((argv    (cdr (command-line)))
       (command (if (pair? argv) (car argv) "")))
  (cond ((and (string=? command "deliver") (= (length argv) 2)) (deliver (cadr argv)))
        ((string=? command "sell")    (sell))
        ((string=? command "report")  (report))
        (else (say "choices: sell, report")
              (exit 1)))
  (say "<hwut-end>"))
