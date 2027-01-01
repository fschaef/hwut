#!/usr/bin/env -S guile --no-auto-compile -s
!#
;; _____________________________________________________________________________
;; THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.
;;
;;     fixture.scm open           a fresh 'TMP/stock.txt', stocked as below,
;;                                an empty 'TMP/journal.txt' and an empty
;;                                'TMP/frame.log' ('on_entry', and
;;                                'hwut.execute fixture open')
;;     fixture.scm close          the three removed ('on_exit')
;;     fixture.scm check <when> <app> [<choice>]
;;                                 'when' is 'before' or 'after': whether the
;;                                 stock adds up around the test run '<app>
;;                                 <choice>', appended to 'TMP/frame.log'
;;                                 ('on_before_test', 'on_after_test')
;;
;; 'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
;; which hwut sets for the run the check stands around; a test without
;; choices has none. 'check' concerns the shop's tests alone. The stock
;; ADDS UP where every item's quantity is its opening quantity plus every
;; movement of the journal. 'check' needs no lock:
;; hwut runs it inside the test run it stands around, and 'collision'
;; keeps the shop's two writers apart.
;; _____________________________________________________________________________
(use-modules (ice-9 rdelim) (srfi srfi-1))

(define HERE          (dirname (canonicalize-path (current-filename))))
(define STOCK-PATH    (string-append HERE "/TMP/stock.txt"))      ; 'item quantity'
(define JOURNAL-PATH  (string-append HERE "/TMP/journal.txt"))    ; 'item change source'
(define LOG-PATH      (string-append HERE "/TMP/frame.log"))
(define OPENING-LIST  '(("apple" . 10) ("pear" . 5) ("plum" . 5)))
(define SHOP-TEST-SET '("delivery.json" "shop.scm"))

(define (remove-if-there path)
  "RETURN: unspecified. 'path' is gone, whether it stood or not."
  (when (file-exists? path) (delete-file path)))

(define (written path . text-list)
  "RETURN: unspecified. The file 'path' holds the texts, and nothing else."
  (call-with-output-file path
    (lambda (port) (display (string-concatenate text-list) port))))

(define (open-shop)
  "RETURN: unspecified. Writes the opening stock, an empty journal and an
empty log."
  (unless (file-exists? (dirname STOCK-PATH)) (mkdir (dirname STOCK-PATH)))
  (apply written STOCK-PATH
         (map (lambda (entry) (string-append (car entry) " " (number->string (cdr entry)) "\n"))
              OPENING-LIST))
  (written JOURNAL-PATH)
  (written LOG-PATH))

(define (close-shop)
  "RETURN: unspecified. Removes stock, journal and log."
  (for-each remove-if-there (list STOCK-PATH JOURNAL-PATH LOG-PATH)))

(define (summed path item)
  "RETURN: number, the sum of the second words of the lines of 'item' in the
file 'path'; 0 where it has none."
  (call-with-input-file path
    (lambda (port)
      (let loop ((sum 0))
        (let ((line (read-line port)))
          (if (eof-object? line)
              sum
              (let ((word (string-split line #\space)))
                (loop (if (string=? (car word) item) (+ sum (string->number (cadr word))) sum)))))))))

(define (adds-up?)
  "RETURN: #t, if every item's stock is its opening quantity plus its
journal's movements; #f, else."
  (every (lambda (entry)
           (= (summed STOCK-PATH (car entry))
              (+ (cdr entry) (summed JOURNAL-PATH (car entry)))))
         OPENING-LIST))

(define* (check moment test #:optional (choice ""))
  "RETURN: unspecified. Appends one line to the log for a shop test run."
  (when (member test SHOP-TEST-SET)
    (let ((run  (string-trim-both (string-append test " " choice)))
          (port (open-file LOG-PATH "a")))
      (display (string-append (string-pad-right moment (max 6 (string-length moment))) " "
                              (string-pad-right run (max 15 (string-length run))) " "
                              (if (adds-up?) "stock adds up" "STOCK BROKEN") "\n")
               port)
      (close-port port))))

(let* ((argv    (cdr (command-line)))
       (command (if (pair? argv) (car argv) "")))
  (cond ((string=? command "open")  (open-shop))
        ((string=? command "close") (close-shop))
        ((and (string=? command "check") (<= 3 (length argv) 4))
         (apply check (cdr argv)))
        (else
         (display "usage: fixture.scm open | close | check before|after <app> <choice>\n"
                  (current-error-port))
         (exit 2))))
