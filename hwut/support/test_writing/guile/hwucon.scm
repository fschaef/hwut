;;; SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
;;;_____________________________________________________________________________
;;;
;;; PURPOSE: HWUCON, PARSED INTO THE ANNOTATED TREE -- the port of
;;;          'python/hwucon.py' (read '../python/README-hwucon.txt'):
;;;          every key, value and block carries its file-relative position;
;;;          the parser collects faults, recovers, and never raises.
;;;
;;;     (call-with-values
;;;         (lambda () (hwucon-parse "a: 1\n" "f.hocon"))
;;;       (lambda (document fault-list) ...))
;;;
;;; 'hwucon-parse' READS A STRING, A BYTEVECTOR OR A PORT (README H-67): bytes
;;; are those of a text file -- UTF-8, with or without its mark, or UTF-16
;;; behind its mark; a line ends by LF, CR LF or CR. NOTHING IS REFUSED BUT BY
;;; A FAULT: bytes that are no text are one fault (H-84); a reading that
;;; cannot be is one of the kind READING, at no place. Then, and where the
;;; room for faults is full, the document is empty.
;;;
;;; VARIANTS AND SYMBOL TABLES (README of 'hwut/hwucon/', sections 5 and 16):
;;;
;;;     (define reading (make-hwucon-reading '("OS.WINDOWS" "TRANSPORT.TCP")
;;;                                         (list table (hwucon-symbol-table '(("n" . 3))))))
;;;     (hwucon-parse text "f.hocon" reading)
;;;     (hwucon-reading-triggered reading)      ; the variants whose section applied
;;;     (hwucon-reading-table reading)          ; the text's own symbol table, or #f
;;;
;;; THE TREE IS AN S-EXPRESSION -- HWUCON is a tree of data, and so is a list:
;;;
;;;     (object (1 . 1)                         ; position: (line . column)
;;;       (entry "a" (1 . 1) (scalar (1 . 5) 1))
;;;       (entry "b" (2 . 1) (list (2 . 5) (scalar (2 . 6) "x") ...)))
;;;
;;; A scalar's value is a string, an exact integer (Python's int), an inexact
;;; real (Python's float), #t or #f, or the symbol 'null' -- HWUCON's word for
;;; nothing, Python's None. A fault is (fault SYNTAX|REFUSED|READING file
;;; position message) -- the position of a READING fault is #f; 'hwucon-fault->string' writes it as Python's 'str(ParseFault)'.
;;; The accessors below name the parts; '(ice-9 match)' takes the tree apart
;;; as well.
;;;
;;; WHERE THE PYTHON USES A REGULAR EXPRESSION, a scanner stands here (the
;;; token, the decimal number, the strict roman numeral): Guile's 'regexp' is
;;; the C library's and reads the text in the locale's encoding.
;;;_____________________________________________________________________________
(define-module (hwucon)
  #:use-module (srfi srfi-1)
  #:use-module (srfi srfi-9)
  #:use-module (ice-9 control)
  #:use-module (rnrs bytevectors)
  #:use-module ((ice-9 binary-ports) #:select (get-bytevector-all))
  #:export (hwucon-parse
            make-hwucon-reading hwucon-reading-fault-max hwucon-reading-triggered hwucon-reading-seen hwucon-reading-table
            hwucon-symbol-table hwucon-table-object hwucon-table-variants
            hwucon-object? hwucon-list? hwucon-scalar? hwucon-node-position
            hwucon-object-entries hwucon-object-get hwucon-object-keys
            hwucon-entry-key hwucon-entry-key-position hwucon-entry-node
            hwucon-list-items hwucon-scalar-value
            hwucon-fault-kind hwucon-fault-file hwucon-fault-position hwucon-fault-message
            hwucon-position->string hwucon-fault->string
            hwucon-cleandoc hwucon-as-unsigned64))

;;  EVERY INTEGER IS 64-BIT SIGNED (intend/61): a decimal is a VALUE in the
;;  range; hexadecimal, binary and octal are 64-BIT PATTERNS in two's
;;  complement (0xFFFF_FFFF_FFFF_FFFF is -1); a float beyond a double is a
;;  fault, never inf.
(define int64-min (- (expt 2 63)))
(define int64-max (- (expt 2 63) 1))
(define range-text "(-9223372036854775808 .. 9223372036854775807)")
(define operator-set "+-*/!%&|^~<>=")
(define delimiter-set ",:;[]{}()")

(define-record-type <out-of-range>
  (out-of-range message)
  out-of-range?
  (message out-of-range-message))

(define (hwucon-as-unsigned64 value)
  "RETURN: exact integer, the UNSIGNED reading of a 64-bit integer -- its
two's complement pattern, -1 reads 18446744073709551615 (intend/61 o-6);
#f where 'value' is no integer."
  (and (exact-integer? value) (logand value #xFFFFFFFFFFFFFFFF)))

(define (signed raw value)
  "RETURN: (value), where 'value' lies in 64-bit signed; an out-of-range
else."
  (if (<= int64-min value int64-max)
      (list value)
      (out-of-range (string-append "'" raw "' lies beyond the 64-bit signed integers " range-text))))

(define (all-in? text set)
  "RETURN: #t where 'text' is not empty and every character is in 'set'."
  (and (not (string-null? text)) (string-every (lambda (c) (string-index set c)) text)))

(define (what-it-is text)
  "RETURN: string, 'text' named as what it is where a key was expected."
  (cond ((string=? text "$")             "the template sign '$'")
        ((all-in? text operator-set)     (string-append "the operator '" text "'"))
        ((all-in? text delimiter-set)    (string-append "the delimiter '" text "'"))
        (else                            (string-append "'" text "'"))))

;;  --------------------------------------------------------------- the tree
(define-record-type <source-line>
  (make-source-line text line column-offset)
  source-line?
  (text          source-line-text)
  (line          source-line-line)
  (column-offset source-line-column-offset))

(define (hwucon-object? node)     "RETURN: #t where 'node' is an object."  (eq? (car node) 'object))
(define (hwucon-list? node)       "RETURN: #t where 'node' is a list."     (eq? (car node) 'list))
(define (hwucon-scalar? node)     "RETURN: #t where 'node' is a scalar."   (eq? (car node) 'scalar))
(define (hwucon-node-position node) "RETURN: (line . column), where 'node' begins." (cadr node))
(define (hwucon-object-entries node) "RETURN: list, the object's entries in written order." (cddr node))
(define (hwucon-list-items node)  "RETURN: list, the list's item nodes in order." (cddr node))
(define (hwucon-scalar-value node) "RETURN: the scalar's value (string, number, boolean, 'null)." (caddr node))
(define (hwucon-entry-key entry)  "RETURN: string, the entry's key."       (cadr entry))
(define (hwucon-entry-key-position entry) "RETURN: (line . column) of the entry's key." (caddr entry))
(define (hwucon-entry-node entry) "RETURN: node, the entry's value."      (cadddr entry))
(define (hwucon-fault-kind f)     "RETURN: symbol, SYNTAX or REFUSED."      (cadr f))
(define (hwucon-fault-file f)     "RETURN: string, the file the fault names." (caddr f))
(define (hwucon-fault-position f) "RETURN: (line . column) of the fault."   (cadddr f))
(define (hwucon-fault-message f)  "RETURN: string, what the fault is."     (list-ref f 4))

(define (hwucon-object-get node key)
  "RETURN: entry, the entry of the object 'node' named 'key';
#f, where no such entry stands."
  (find (lambda (e) (string=? (hwucon-entry-key e) key)) (hwucon-object-entries node)))

(define (hwucon-object-keys node)
  "RETURN: list of strings, the keys of the object 'node' in written order."
  (map hwucon-entry-key (hwucon-object-entries node)))

(define (hwucon-position->string position)
  "RETURN: string, 'line:column'."
  (string-append (number->string (car position)) ":" (number->string (cdr position))))

(define (hwucon-fault->string fault)
  "RETURN: string, 'file:line:column: KIND: message'; 'file: KIND: message' for
a fault at no place -- one of the kind READING."
  (if (hwucon-fault-position fault)
  (string-append (hwucon-fault-file fault) ":" (hwucon-position->string (hwucon-fault-position fault))
                 ": " (symbol->string (hwucon-fault-kind fault)) ": " (hwucon-fault-message fault))
  (string-append (hwucon-fault-file fault) ": " (symbol->string (hwucon-fault-kind fault)) ": "
                 (hwucon-fault-message fault))))

;;  ------------------------------------------------------------- the cursor
(define-record-type <cursor>
  (%make-cursor line-vector line-n i-line i-col text state foreign-line)
  cursor?
  (line-vector cursor-line-vector)
  (line-n      cursor-line-n)
  (i-line      cursor-i-line set-cursor-i-line!)
  (i-col       cursor-i-col  set-cursor-i-col!)
  (text        cursor-text   set-cursor-text!)
  (state       cursor-state)
  ;;  The line whose foreign character the entry read has named (H-83); #f, none.
  (foreign-line cursor-foreign-line set-cursor-foreign-line!))

;;  WHAT ONE READING OF A TEXT KNOWS about variants (README section 16).
(define-record-type <state>
  (make-state vary seen triggered declared own-declared declared? discard mute general-kind pending path-db around self-value
              tables rows-seen)
  state?
  (vary         state-vary)                             ; <variation>; #f, read for no variant
  (seen         state-seen         set-state-seen!)     ; the variants the text holds a section for
  (triggered    state-triggered    set-state-triggered!) ; those whose section applied
  (declared     state-declared     set-state-declared!) ; newest first: by the tables, then by the text
  (own-declared state-own-declared set-state-own-declared!)
  (declared?    state-declared?    set-state-declared?!) ; the text declared its own
  (discard      state-discard      set-state-discard!)  ; > 0: a statement read into nothing
  (mute         state-mute         set-state-mute!)     ; > 0: a section's text read a second time
  ;;  What the objects state GENERALLY -- what a variant may adapt (H-73):
  ;;  member path -> 'object or 'value.
  (general-kind state-general-kind)
  ;;  Every key a section states: (owner-path key object? position).
  (pending      state-pending      set-state-pending!)
  ;;  AN OBJECT'S PATH IS A NUMBER: (path . name) -> path, both readings'.
  (path-db      state-path-db)
  ;;  THE SECTIONS AROUND THE PLACE READ, innermost first: (variant . applies?).
  (around       state-around       set-state-around!)
  ;;  (key . node): the general value of the key an entry is read in the place
  ;;  of; #f, none is.
  (self-value   state-self-value   set-state-self-value!)
  (tables       state-tables       set-state-tables!)   ; the folded tables read
  ;;  (table . member path) of every row read: a row stands once.
  (rows-seen    state-rows-seen))

;;  A FOLDED TABLE (README H-85). What the entries of a body ARE: (rows id cells
;;  fault? list?), the rows of the table numbered 'id' -- a cell per column, #f
;;  for a column whose name is a fault; 'fault?', the head holds one: no row is
;;  held to its count; 'list?', the rows stand in a list, without names. What ONE
;;  entry is: (cell key quoted?), a cell, which begins with its value, its key
;;  standing in the table's head.
(define (form-rows? form) "RETURN: #t where 'form' is a table's rows." (and (pair? form) (eq? (car form) 'rows)))
(define (form-cell? form) "RETURN: #t where 'form' is a cell."         (and (pair? form) (eq? (car form) 'cell)))
(define (rows-id rows)     "RETURN: exact integer, the table's number." (cadr rows))
(define (rows-cells rows)  "RETURN: list, a cell or #f per column."     (caddr rows))
(define (rows-fault? rows) "RETURN: #t where the head holds a fault."   (cadddr rows))
(define (rows-list? rows)  "RETURN: #t where the rows stand in a list." (list-ref rows 4))

;;  What a parse for the variants 'name-list' knows: 'pick-db' holds for every
;;  member that a section applying states a value of the entry of the deepest --
;;  (place body-path depth context cell), 'cell' the cell it is, #f where none --, found in the first reading, standing in
;;  the second ('apply?').
(define-record-type <variation>
  (make-variation name-list apply? pick-db applied)
  variation?
  (name-list variation-name-list)
  (apply?    variation-apply?)
  (pick-db   variation-pick-db)
  (applied   variation-applied))

;;  A section being read -- or an object inside one, which adapts the members of
;;  the general object of its name. 'record?': its entries are picked.
(define-record-type <section>
  (make-section owner-path body body-path depth context record?)
  section?
  (owner-path section-owner-path)
  (body       section-body)
  (body-path  section-body-path)
  (depth      section-depth)
  (context    section-context)
  (record?    section-record?))

;;  Whose sections stand at a place: the builder -- #f, an object in a section --
;;  and its path; and THE SECTIONS OF THIS LEVEL (README H-71), newest first:
;;  (variant place body-path base).
(define-record-type <level>
  (make-level owner owner-path sections)
  level?
  (owner      level-owner)
  (owner-path level-owner-path)
  (sections   level-sections set-level-sections!))

(define (child-path cursor path name)
  "RETURN: exact integer, the path of the member 'name' of the object at
'path': a string, a key; an integer, a list's index; 'given, the 'given'
block; (@ . variant), a section."
  (let ((db (state-path-db (cursor-state cursor))) (id (cons path name)))
    (or (hash-ref db id)
        (let ((next (+ 1 (hash-ref db 'last 0))))
          (hash-set! db 'last next)
          (hash-set! db id next)
          next))))

(define (place c)
  "RETURN: (line index . column index), the cursor's place, for 'go-to!'."
  (cons (cursor-i-line c) (cursor-i-col c)))

(define (go-to! c place)
  "RETURN: unspecified. The cursor stands at 'place'."
  (set-cursor-i-line! c (car place))
  (set-cursor-i-col! c (cdr place))
  (set-cursor-text! c (if (at-end? c)
                          ""
                          (source-line-text (vector-ref (cursor-line-vector c) (car place))))))

(define (make-cursor line-list state)
  "RETURN: cursor at the first character of the source lines 'line-list'."
  (let ((v (list->vector line-list)))
    (%make-cursor v (vector-length v) 0 0
                  (if (null? line-list) "" (source-line-text (car line-list)))
                  state #f)))

(define (at-end? c)
  "RETURN: #t where no character remains."
  (or stopped? (>= (cursor-i-line c) (cursor-line-n c))))

(define* (peek c #:optional (ahead 0))
  "RETURN: char, the character 'ahead' places from here on this line;
#\\newline at the line's end; #f beyond the last line."
  (if (at-end? c)
      #f
      (let ((i (+ (cursor-i-col c) ahead)) (text (cursor-text c)))
        (if (< i (string-length text)) (string-ref text i) #\newline))))

(define (skip! c n)
  "RETURN: unspecified. Steps 'n' characters within the current line."
  (set-cursor-i-col! c (+ (cursor-i-col c) n)))

(define (skip-unquoted! c)
  "RETURN: unspecified. Steps over the rest of a bare value that is no
value -- to the ',', the closer, the comment or the line's end that ends
what HOCON would read as ONE unquoted string: 'a: xx 1' and the item
'[1 zz]' say one fault, not two (2026-12-20)."
  (let* ((text (cursor-text c)) (n (string-length text)))
    (let loop ((k (cursor-i-col c)) (depth 0))
      (define (stop) (set-cursor-i-col! c (min k n)))
      (if (>= k n)
          (stop)
          (let ((ch (string-ref text k)))
            (cond
             ((eqv? ch #\")
              (let skip-string ((k (+ k 1)))
                (cond ((>= k n)                          (loop (+ k 1) depth))
                      ((eqv? (string-ref text k) #\")    (loop (+ k 1) depth))
                      ((eqv? (string-ref text k) #\\)    (skip-string (+ k 2)))
                      (else                              (skip-string (+ k 1))))))
             ((or (eqv? ch #\#)
                  (and (eqv? ch #\/) (< (+ k 1) n) (eqv? (string-ref text (+ k 1)) #\/)))
              (stop))
             ((memv ch '(#\{ #\[)) (loop (+ k 1) (+ depth 1)))
             ((memv ch '(#\} #\]))
              (if (= depth 0) (stop) (loop (+ k 1) (- depth 1))))
             ((and (eqv? ch #\,) (= depth 0)) (stop))
             (else (loop (+ k 1) depth))))))))

(define (skip-entry! c closer-set)
  "RETURN: unspecified. Steps over what is left of a faulty entry or value:
to the beginning of the next line -- or, where it stands on this line, to
the closer of 'closer-set' that closes what was open before the fault,
outside a string. A fault in 'a { c++: 1 }' so leaves the brace to its
object (reported 2026-12-20). An entry stops at '}' alone, which a body
always takes; a value at ']' too, which its list takes."
  (let* ((text (cursor-text c)) (n (string-length text)))
    (let loop ((k (cursor-i-col c)) (depth 0))
      (if (>= k n)
          (skip-line! c)
          (let ((ch (string-ref text k)))
            (cond
             ((eqv? ch #\")
              (let skip-string ((k (+ k 1)))
                (cond ((>= k n)                          (loop (+ k 1) depth))
                      ((eqv? (string-ref text k) #\")    (loop (+ k 1) depth))
                      ((eqv? (string-ref text k) #\\)    (skip-string (+ k 2)))
                      (else                              (skip-string (+ k 1))))))
             ((or (eqv? ch #\#)
                  (and (eqv? ch #\/) (< (+ k 1) n) (eqv? (string-ref text (+ k 1)) #\/)))
              (skip-line! c))
             ((memv ch '(#\{ #\[)) (loop (+ k 1) (+ depth 1)))
             ((memv ch '(#\} #\]))
              (if (and (= depth 0) (string-index closer-set ch))
                  (set-cursor-i-col! c k)
                  (loop (+ k 1) (- depth 1))))
             (else (loop (+ k 1) depth))))))))

(define (skip-line! c)
  "RETURN: unspecified. Steps to the beginning of the next line."
  (set-cursor-i-line! c (+ (cursor-i-line c) 1))
  (set-cursor-i-col! c 0)
  (set-cursor-text! c (if (at-end? c)
                          ""
                          (source-line-text (vector-ref (cursor-line-vector c)
                                                        (cursor-i-line c))))))

(define (position c)
  "RETURN: (line . column), file-relative, of the character at the cursor;
past the end, the place after the last line's last character."
  (let ((v (cursor-line-vector c)))
    (cond ((not (at-end? c))
           (let ((line (vector-ref v (cursor-i-line c))))
             (cons (source-line-line line)
                   (+ (source-line-column-offset line) (cursor-i-col c) 1))))
          ((zero? (vector-length v)) (cons 1 1))
          (else
           (let ((last (vector-ref v (- (vector-length v) 1))))
             (cons (source-line-line last)
                   (+ (source-line-column-offset last)
                      (string-length (source-line-text last)) 1)))))))

;;  ------------------------------------------------------ characters, tokens
;;  Python's '\s' is 'str.isspace': Unicode's white space and 0x1c..0x1f.
(define space-set
  (char-set-union char-set:whitespace (ucs-range->char-set #x1c #x20)))

;;  A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE OF THEM (README
;;  H-83, ruled 2026-12-22): it ends a token and is a fault where it stands. One
;;  fixed list, the same in every parser, never 'char-whitespace?'.
(define foreign-set
  (apply char-set-union
         (map (lambda (range) (ucs-range->char-set (car range) (+ (cdr range) 1)))
              '((#x0001 . #x0008) (#x000B . #x000C) (#x000E . #x001F) (#x007F . #x00A0)
                (#x00AD . #x00AD) (#x061C . #x061C) (#x1680 . #x1680) (#x2000 . #x200B)
                (#x200E . #x200F) (#x2028 . #x202F) (#x205F . #x2060) (#x2066 . #x2069)
                (#x3000 . #x3000) (#xFEFF . #xFEFF)))))

;;  A BLANK IS ' ' OR TAB, as the grammar says (python hwucon, 2026-12-20).
(define token-stop-set
  (char-set-union (string->char-set " \t{}[]=,:\"#") foreign-set))

(define (token-at text i)
  "RETURN: string, the TOKEN at index 'i' of 'text' -- the run up to the
first blank, foreign character, or one that binds, opens, closes or separates; '' where
none stands there."
  (let ((n (string-length text)))
    (let loop ((j i))
      (if (and (< j n) (not (char-set-contains? token-stop-set (string-ref text j))))
          (loop (+ j 1))
          (substring text (min i n) (max (min i n) j))))))

;;  A BARE KEY FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10, ruled
;;  2026-12-19): none of these characters, no '//', no line end; a blank
;;  INSIDE it is part of the key.
(define key-stop-text "$\"{}[]:=,+#`^?!@*&\\")

(define (blank-end text i)
  "RETURN: exact integer, the index of the first character at or after 'i'
that is no blank (' ' or tab)."
  (if (and (< i (string-length text)) (memv (string-ref text i) '(#\space #\tab)))
      (blank-end text (+ i 1))
      i))

(define (foreign-at? text i)
  "RETURN: #t, the character at 'i' of 'text' is foreign: no blank, though it
looks like one or like nothing."
  (and (< i (string-length text)) (char-set-contains? foreign-set (string-ref text i))))

(define (foreign-text c)
  "RETURN: string, the fault's message for the foreign character 'c'."
  (string-append "U+" (string-pad (string-upcase (number->string (char->integer c) 16)) 4 #\0)
                 " cannot stand outside quotes and comments: a blank is a space or a tab"))

(define (gap-end text i)
  "RETURN: exact integer, the index of the first character at or after 'i'
that is neither a blank nor foreign."
  (let ((k (blank-end text i)))
    (if (foreign-at? text k) (gap-end text (+ k 1)) k)))

(define (foreign-index text i end)
  "RETURN: exact integer, the index of the first foreign character in ['i',
'end') that stands in no double quotes; #f, none does."
  (cond ((>= i end) #f)
        ((foreign-at? text i) i)
        ((char=? (string-ref text i) #\")
         (let loop ((k (+ i 1)))
           (cond ((>= k end) #f)
                 ((char=? (string-ref text k) #\") (foreign-index text (+ k 1) end))
                 (else (loop (+ k (if (char=? (string-ref text k) #\\) 2 1)))))))
        (else (foreign-index text (+ i 1) end))))

(define (say-foreign! cursor i file fault-box)
  "RETURN: unspecified. The foreign character at index 'i' of the line is a fault
at its own place -- where the entry being read has named none on this line yet
(README H-83)."
  (unless (eqv? (cursor-foreign-line cursor) (cursor-i-line cursor))
    (when (zero? (state-mute (cursor-state cursor)))
      (set-cursor-foreign-line! cursor (cursor-i-line cursor)))
    (let ((line (vector-ref (cursor-line-vector cursor) (cursor-i-line cursor))))
      (fault! fault-box 'SYNTAX file (cons (source-line-line line) (+ (source-line-column-offset line) i 1))
              (foreign-text (string-ref (cursor-text cursor) i))))))

(define (step-foreign! cursor file fault-box)
  "RETURN: #t, a foreign character stood at the cursor, blanks before it passed
over: it is named, and the cursor stands behind it, further ones and the blanks
among them; #f, none did, the cursor stays."
  (let* ((text (cursor-text cursor))
         (k    (blank-end text (cursor-i-col cursor))))
    (and (not (at-end? cursor)) (foreign-at? text k)
         (begin (say-foreign! cursor k file fault-box)
                (set-cursor-i-col! cursor (gap-end text k))
                #t))))

(define (fault! fault-box kind file position message)
  "RETURN: unspecified. One fault appended to the faults in 'fault-box'."
  (unless stopped?
    (set-car! fault-box (cons (list 'fault kind file position message) (car fault-box)))
    (room-checked! fault-box)))

(define (room-checked! fault-box)
  "RETURN: unspecified. Where the reading's own box has no room for a further
fault, the reading stops."
  (when (and fault-room (eq? fault-box loud-box) (>= (length (car fault-box)) fault-room))
    (set! stopped? #t)))

;;  ---------------------------------------------------------------- parsing
;;  THE OBJECT WHILE IT IS READ: a builder, so that a later line can describe
;;  further members of an object that stands and a path can reach into it
;;  (intend/61 o-10); the s-expression is made from it at the end. Its
;;  entries stand newest first, as (entry key key-position node).
(define-record-type <builder>
  (make-builder position entries private)
  builder?
  (position builder-position)
  (entries  builder-entries set-builder-entries!)
  (private  builder-private set-builder-private!))

;;  WHAT A TEXT IS READ FOR (README sections 5 and 16).
(define-record-type <reading>
  (%make-reading variant-set given triggered seen table fault-max)
  hwucon-reading?
  (variant-set reading-variant-set)
  (given       reading-given)
  (triggered   hwucon-reading-triggered set-reading-triggered!)
  (seen        hwucon-reading-seen     set-reading-seen!)
  (table       hwucon-reading-table    set-reading-table!)
  (fault-max   hwucon-reading-fault-max))

(define* (make-hwucon-reading variant-set given #:optional fault-max)
  "RETURN: reading, for the variants 'variant-set' -- strings without '@', at
most one per namespace -- and with the symbol tables 'given' handed in, the
first looked at first. 'hwucon-parse-for' fills in 'hwucon-reading-triggered',
the variants whose section applied, and 'hwucon-reading-seen', every variant
the text holds a section for, both sorted; and 'hwucon-reading-table', the
SYMBOL TABLE of the text (README H-75) -- the keys of its outermost
'given { }' block and the variants it declares --, #f where it states
neither. 'fault-max' IS THE ROOM FOR FAULTS: #f, every fault is collected; N,
the reading stops at the N-th -- 1, and below, at the first -- and the
document is empty."
  (%make-reading variant-set given '() '() #f fault-max))

;;  A symbol table: a builder, and the variants declared, in that order.
(define-record-type <table>
  (make-table builder variants)
  table?
  (builder  table-builder)
  (variants hwucon-table-variants))

(define (hwucon-table-object table)
  "RETURN: object node, the keys and values of the symbol table 'table'."
  (finished (table-builder table)))

(define (hwucon-symbol-table alist)
  "RETURN: symbol table of plain values, (key . value) each -- a value as a
scalar node holds it: a string, a number, a boolean, 'null --, every node at
1:1."
  (make-table (make-builder '(1 . 1)
                            (reverse (map (lambda (pair) (list 'entry (car pair) '(1 . 1) `(scalar (1 . 1) ,(cdr pair)))) alist))
                            #f)
              '()))

(define (word-end text i word-character?)
  "RETURN: exact integer, the index of the first character at or after 'i'
for which 'word-character?' does not hold."
  (or (string-skip text word-character? i) (string-length text)))

(define variant-character-set
  (string->char-set "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_"))

(define (variant-path text i)
  "RETURN: string, the names parted by dots that begin at 'i' of 'text' --
'OS.WINDOWS' of 'OS.WINDOWS {'; '' where none does."
  (let* ((n (string-length text)) (i (min i n)))
    (let loop ((end (word-end text i variant-character-set)))
      (let ((next (and (> end i) (< end n) (char=? (string-ref text end) #\.)
                       (word-end text (+ end 1) variant-character-set))))
        (if (and next (> next (+ end 1)))
            (loop next)
            (substring text i end))))))

(define (namespace-of name)
  "RETURN: string, the namespace of the variant 'name': what stands before its
last dot; all of it, where it has none."
  (let ((k (string-rindex name #\.))) (if k (substring name 0 k) name)))

(define (text-of . part-list) "RETURN: string, the parts joined." (string-concatenate part-list))

(define (refuse . part-list)
  "RETURN: nothing. Raises 'hwucon-refused' with the parts joined as its message."
  (throw 'hwucon-refused (string-concatenate part-list)))

(define (check-names name-list)
  "RETURN: unspecified. Raises where one of the sorted 'name-list' names no
variant, or two lie in one namespace."
  (let loop ((rest name-list) (before '()))
    (when (pair? rest)
      (let* ((name (car rest)) (namespace (namespace-of name)))
        (when (or (string-null? name) (string=? namespace name) (not (string=? (variant-path name 0) name)))
          (refuse "'" name "' names no variant: a variant is '<NAMESPACE>.<NAME>', without '@'"))
        (let ((other (find (lambda (o) (string=? (namespace-of o) namespace)) before)))
          (when other
            (refuse "'" other "' and '" name "' lie in one namespace, '" namespace
                    "': a reading selects one variant of a namespace")))
        (loop (cdr rest) (cons name before))))))

(define (first-no-utf8 data i)
  "RETURN: integer, the index of the first byte of the bytevector 'data' from
'i' on that is no UTF-8 -- a byte that begins no code point, a sequence cut
short, one longer than its value needs, half a surrogate pair, a value beyond
U+10FFFF; #f, every byte fits."
  (let ((n (bytevector-length data)))
    (let loop ((i i))
      (if (>= i n)
          #f
          (let* ((lead   (bytevector-u8-ref data i))
                 (length (cond ((< lead #x80) 1) ((= (logand lead #xE0) #xC0) 2) ((= (logand lead #xF0) #xE0) 3)
                               ((= (logand lead #xF8) #xF0) 4) (else 0))))
            (cond ((= length 1) (loop (+ i 1)))
                  ((or (zero? length) (> (+ i length) n)) i)
                  (else
                   (let follow ((k 1) (code (logand lead (ash #xFF (- (+ length 1))))))
                     (cond ((< k length)
                            (let ((b (bytevector-u8-ref data (+ i k))))
                              (if (= (logand b #xC0) #x80) (follow (+ k 1) (logior (ash code 6) (logand b #x3F))) i)))
                           ((or (< code (vector-ref #(0 0 #x80 #x800 #x10000) length)) (> code #x10FFFF)
                                (<= #xD800 code #xDFFF))
                            i)
                           (else (loop (+ i length))))))))))))

(define (utf16-text data i big?)
  "RETURN: (text . #f), the text of the UTF-16 in the bytevector 'data' from 'i'
on, of the byte order 'big?' says; (text-before . #t), a byte stands there that
is no UTF-16 -- half a unit, half a surrogate pair."
  (let ((n (bytevector-length data)))
    (define (unit k)
      (if big?
          (logior (ash (bytevector-u8-ref data k) 8) (bytevector-u8-ref data (+ k 1)))
          (logior (ash (bytevector-u8-ref data (+ k 1)) 8) (bytevector-u8-ref data k))))
    (let loop ((i i) (out '()))
      (define (done bad?) (cons (list->string (reverse out)) bad?))
      (cond ((>= i n) (done #f))
            ((> (+ i 2) n) (done #t))
            (else
             (let ((high (unit i)))
               (cond ((not (<= #xD800 high #xDFFF)) (loop (+ i 2) (cons (integer->char high) out)))
                     ((or (> high #xDBFF) (> (+ i 4) n)) (done #t))
                     (else
                      (let ((low (unit (+ i 2))))
                        (if (<= #xDC00 low #xDFFF)
                            (loop (+ i 4) (cons (integer->char (+ #x10000 (ash (- high #xD800) 10) (- low #xDC00))) out))
                            (done #t)))))))))))

(define (split-lines text)
  "RETURN: list of string, the lines of 'text': every line end is one -- CR LF,
CR, LF (ruled 2026-12-20)."
  (let ((n (string-length text)))
    (let loop ((i 0) (begin 0) (out '()))
      (cond ((>= i n) (reverse (cons (substring text begin n) out)))
            ((char=? (string-ref text i) #\newline) (loop (+ i 1) (+ i 1) (cons (substring text begin i) out)))
            ((char=? (string-ref text i) #\return)
             (let ((next (if (and (< (+ i 1) n) (char=? (string-ref text (+ i 1)) #\newline)) (+ i 2) (+ i 1))))
               (loop next next (cons (substring text begin i) out))))
            (else (loop (+ i 1) begin out))))))

(define (decoded data file)
  "RETURN: string, the text the bytevector 'data' holds, read as its byte order
mark says: UTF-16 of either order behind its mark, else UTF-8, its mark
dropped; a fault, they are no such text: 'no UTF-8 stands here' (or UTF-16),
at the first byte that does not fit."
  (define (starts? . byte-list)
    (and (>= (bytevector-length data) (length byte-list))
         (every (lambda (b k) (= (bytevector-u8-ref data k) b)) byte-list (iota (length byte-list)))))
  (define (no-text name before)
    (let* ((line-list (split-lines before)) (last-line (car (last-pair line-list))))
      (list 'fault 'SYNTAX file (cons (length line-list) (+ (string-length last-line) 1))
            (string-append "no " name " stands here"))))
  (define (part from to)
    (let ((out (make-bytevector (- to from))))
      (bytevector-copy! data from out 0 (- to from))
      (utf8->string out)))
  (cond ((or (starts? #xFF #xFE) (starts? #xFE #xFF))
         (let ((read (utf16-text data 2 (starts? #xFE #xFF))))
           (if (cdr read) (no-text "UTF-16" (car read)) (car read))))
        (else
         (let* ((from (if (starts? #xEF #xBB #xBF) 3 0))
                (bad  (first-no-utf8 data from)))
           (if bad (no-text "UTF-8" (part from bad)) (part from (bytevector-length data)))))))

;;  THE ROOM FOR FAULTS (intend/67 o-17), of the reading that runs: the box of
;;  its faults, how many it has room for (#f: for all), and whether it is full
;;  -- then the text has ended ('at-end?').
(define loud-box #f)
(define fault-room #f)
(define stopped? #f)

(define* (hwucon-parse source file #:optional (reading (make-hwucon-reading '() '())))
  "RETURN: (values document fault-list): 'document' the object node of every
entry of the outermost level, possibly empty; 'fault-list' every fault in
the order found, '() for a clean parse. 'file' names the file for the
faults; nothing is opened by it. The text is read for 'reading'
('make-hwucon-reading'), which is filled in. Never raises on any text.
THE DOCUMENT IS EMPTY where the reading did not reach the text's end: the
bytes are no text; 'reading' names no variant, two of one namespace, or one
that neither the text nor a symbol table handed in declares (one fault of
the kind READING, at no place); or the room for faults is full. A text that
declares nothing reads as it stands, whatever is named.

'source' IS WHAT IS READ (README H-67, H-84): a string, the text; a
bytevector, the bytes of a text file -- UTF-8, with or without its mark, or
UTF-16 behind its mark; a port, read as bytes from where it stands to its
end and not closed. A line ends by LF, CR LF or CR."
  (let* ((source (if (port? source) (let ((data (get-bytevector-all source))) (if (eof-object? data) (make-bytevector 0) data)) source))
         (text   (if (bytevector? source) (decoded source file) source))
         ;;  A BYTE ORDER MARK before the text is no part of it (ruled 2026-12-20).
         (text   (if (and (string? text) (string-prefix? (string #\xfeff) text)) (substring text 1) text)))
    (if (pair? text)                                           ; the bytes are no text
        (values '(object (1 . 1)) (list text))
        (let ((line-list (let loop ((rest (split-lines text)) (n 1) (out '()))
                           (if (null? rest) (reverse out) (loop (cdr rest) (+ n 1) (cons (make-source-line (car rest) n 0) out))))))
          (set! loud-box #f) (set! stopped? #f)
          (set! fault-room (and (hwucon-reading-fault-max reading) (max 1 (hwucon-reading-fault-max reading))))
          (call-with-values
              (lambda ()
                (catch 'hwucon-refused
                  (lambda () (parse-lines line-list file reading))
                  (lambda (key message) (values '(object (1 . 1)) (list (list 'fault 'READING file #f message))))))
            (lambda (document fault-list)
              (let ((full? stopped?))
                (set! loud-box #f) (set! stopped? #f) (set! fault-room #f)
                (if full?
                    ;;  THE ROOM FOR FAULTS IS FULL: what stands is of a text cut short.
                    (values '(object (1 . 1)) (list-head fault-list (min (length fault-list) (hwucon-reading-fault-max reading))))
                    (values document fault-list)))))))))

(define (parse-lines line-list file reading)
  "RETURN: (values document fault-list), the source lines 'line-list' read for
'reading', which is filled in.
RAISES: 'hwucon-refused message, inside the module alone: 'reading' names no
variant, two of one namespace, or one that neither the text nor a symbol
table handed in declares."
  (let* ((name-list (sort (delete-duplicates (reading-variant-set reading)) string<?))
         (given     (reading-given reading))
         (declared  (reverse (delete-duplicates (append-map hwucon-table-variants given))))
         (outer     (filter-map (lambda (table)            ; #f: a declaration of variants alone
                                  (let ((b (table-builder table)))
                                    (and (or (pair? (builder-entries b)) (builder-private b)) (list 'handed b))))
                                given))
         (path-db   (make-hash-table)))
    (define (read vary)
      "RETURN: (state document fault-list) of one reading."
      (let* ((state     (make-state vary '() '() declared '() #f 0 0 (make-hash-table) '() path-db '() #f
                                    0 (make-hash-table)))
             (cursor    (make-cursor line-list state))
             (fault-box (let ((box (list '()))) (set! loud-box box) box))
             (document  (parse-body cursor #f file fault-box outer 0)))
        (check-adapted! state cursor file fault-box)
        (list state document (reverse (car fault-box)))))
    (define (answer result)
      "RETURN: as the whole; 'reading' is filled in."
      (let* ((state (car result)) (document (cadr result)) (variants (reverse (state-declared state)))
             (own   (builder-private document)))
        (set-reading-triggered! reading (sort (state-triggered state) string<?))
        (set-reading-seen!      reading (sort (state-seen state) string<?))
        (set-reading-table!     reading (and (or own (pair? variants))
                                             (make-table (or own (make-builder (builder-position document) '() #f)) variants)))
        (values (finished document) (caddr result))))
    (check-names name-list)
    (if (null? name-list)
        (answer (read #f))
        ;;  TWO READINGS (README H-73): the first finds where the sections that
        ;;  apply stand; where none does, it is the answer. The second puts each
        ;;  section's entry where the general one stands, so that every relation
        ;;  below it reads the variant's value.
        (let* ((pick-db (make-hash-table))
               (result  (read (make-variation name-list #f pick-db (make-hash-table))))
               (state   (car result))
               (known   (reverse (state-declared state)))
               (lacking (and (pair? known) (find (lambda (name) (not (member name known))) name-list))))
          (when (and lacking (not stopped?))
            (refuse "'" lacking "' is not declared by the text or a symbol table handed in; declared: "
                    (string-join (filter-map (lambda (v) (and (string-index v #\.) (text-of "@" v))) known) ", ")))
          ;;  A VARIANT ADAPTS WHAT STANDS (H-73): an entry picked for a key that
          ;;  the object does not state as a value is a fault, and applies nowhere.
          (for-each (lambda (path)
                      (unless (eq? (hash-ref (state-general-kind state) path) 'value) (hash-remove! pick-db path)))
                    (hash-map->list (lambda (path pick) path) pick-db))
          (answer (if (or stopped? (zero? (hash-count (const #t) pick-db)))
                      result
                      (read (make-variation name-list #t pick-db (make-hash-table)))))))))

(define (finished node)
  "RETURN: node, 'node' as the tree holds it: a builder made an object node
of its entries in written order, a list's items made so too."
  (cond ((builder? node)
         `(object ,(builder-position node)
                  ,@(map (lambda (e) (list 'entry (cadr e) (caddr e) (finished (cadddr e))))
                         (reverse (builder-entries node)))))
        ((hwucon-list? node) `(list ,(cadr node) ,@(map finished (cddr node))))
        (else node)))

(define (builder-get b key)
  "RETURN: entry, the entry of the builder 'b' named 'key'; #f, none."
  (find (lambda (e) (string=? (cadr e) key)) (builder-entries b)))

(define (builder-add! b entry)
  "RETURN: unspecified. 'entry' is the newest entry of 'b'."
  (set-builder-entries! b (cons entry (builder-entries b))))

(define (member-of b key)
  "RETURN: entry, the member 'key' of the builder 'b': an entry of it
first, then a key of its 'given { }' block; #f, neither."
  (or (builder-get b key)
      (and (builder-private b) (builder-get (builder-private b) key))))

(define (private-of! b position)
  "RETURN: builder, the 'given { }' block of 'b', made where none stands."
  (or (builder-private b)
      (let ((own (make-builder position '() #f)))
        (set-builder-private! b own)
        own)))

(define (parse-body cursor terminator file fault-box outer path)
  "RETURN: builder, the entries up to 'terminator' (#\\} or #f for the end of
the text). 'outer' is what a name of '$\"...\"' or '!{ ... }' is looked up in
(intend/61), the innermost first: the builders around it; (self key node), the
entry of a section read for 'key', whose general value is 'node'; and
(handed builder), a symbol table handed in. 'path' names it from the document."
  (parse-body-into cursor terminator file fault-box outer
                   (make-builder (position cursor) '() #f) path))

(define* (parse-body-into cursor terminator file fault-box outer into path
                          #:optional (level (make-level into path '())) section form)
  "RETURN: builder 'into', holding the entries up to 'terminator' -- a new
one, or one that stands: the body then DESCRIBES FURTHER MEMBERS of it
(intend/61 o-10, ruled 2026-12-19). 'level' says whose sections stand here;
'section' is the section the body is of, #f for none; 'form' the rows of the
folded table the entries are, #f for entries as written."
  (let ((scope (cons into outer)))
    (let loop ()
      (skip-blank! cursor)
      (cond
       ((step-foreign! cursor file fault-box) (loop))
       ((at-end? cursor)
        (when terminator
          (fault! fault-box 'SYNTAX file (position cursor)
                  (string-append "unterminated object: '" (string terminator) "' missing")))
        into)
       ((and terminator (eqv? (peek cursor) terminator))
        (skip! cursor 1)
        into)
       ((eqv? (peek cursor) #\})
        (fault! fault-box 'SYNTAX file (position cursor) "unmatched '}'")
        (skip! cursor 1)
        (loop))
       (else
        (let ((line-before (cursor-i-line cursor)))
          (cond ((and form (eqv? (peek cursor) #\@)) (table-section-refused! cursor form file fault-box))
                (section (section-entry cursor section file fault-box scope path level form))
                (else    (parse-entry cursor into file fault-box scope path #f level form)))
          (unless (or (and (zero? (cursor-i-col cursor)) (> (cursor-i-line cursor) line-before))
                      (at-end? cursor))
            ;;  A '}' BEHIND A VALUE is no separator's business: it closes this
            ;;  object, or the body says "unmatched '}'" itself.
            (let ((found (rest-of-line-free cursor #\})))
              (cond ((step-foreign! cursor file fault-box)
                     (when (rest-of-line-free cursor #\}) (skip-entry! cursor "}")))
                    (found
                     (separator-fault! cursor file fault-box "a value" found)
                     (skip-entry! cursor "}"))))
            (when (zero? (state-mute (cursor-state cursor))) (set-cursor-foreign-line! cursor #f)))
          (loop)))))))

(define* (section-entry cursor section file fault-box scope path level #:optional form)
  "RETURN: unspecified. One entry of 'section' is read into its body, and its
key noted, to be checked against what the object states ('check-adapted!').
ITS FAULTS ARE SAID HERE, in every reading. In the first, a value of a section
that applies is PICKED for its key where no deeper section picks one. 'form':
what the entry is -- a cell, a row of a table, #f for none of both."
  (let* ((state  (cursor-state cursor))
         (begin  (place cursor))
         (body   (section-body section))
         (before (builder-entries body))
         (bare?  (if (form-cell? form) (not (caddr form)) (not (eqv? (peek cursor) #\"))))
         (peeked (cond ((form-cell? form) (cons (cadr form) (eqv? (peek cursor) #\{)))
                       ((form-rows? form) (let ((peeked (peeked-key cursor))) (and peeked (cons (car peeked) #t))))
                       (else              (peeked-key cursor)))))
    ;;  ONE MISTAKE, ONE FAULT: a key stated twice in the section, a path
    ;;  ('a.b') or 'given' -- refused as written -- is not checked too.
    (when (and peeked (zero? (state-mute state)) (not (builder-get body (car peeked)))
               (not (and bare? (or (string-index (car peeked) #\.) (string=? (car peeked) "given")))))
      ;;  The columns of a table behind the key are passed over.
      (let ((object? (if form (cdr peeked) (cdr (or (peeked-key cursor #t) peeked)))))
        (set-state-pending! state (cons (list (section-owner-path section) (car peeked) object? (position cursor))
                                        (state-pending state)))))
    (parse-entry cursor body file fault-box scope path section level form)
    (when (and (section-record? section) (not (eq? (builder-entries body) before)))
      (let ((entry (car (builder-entries body))))
        (unless (builder? (cadddr entry))
          (let* ((member   (child-path cursor (section-owner-path section) (cadr entry)))
                 (pick-db  (variation-pick-db (state-vary state)))
                 (standing (hash-ref pick-db member)))
            (when (or (not standing) (< (caddr standing) (section-depth section)))
              (hash-set! pick-db member (list begin (section-body-path section) (section-depth section)
                                              (section-context section) (and (form-cell? form) form))))))))))

(define* (peeked-key cursor #:optional head?)
  "RETURN: (key . object?), the key that begins at the cursor and whether its
entry holds an object ('k { }', 'k: { }'); #f, no key begins there. The cursor
stays, no fault is said. 'head?': the columns of a table behind the key are
passed over."
  (and (not (eqv? (peek cursor) #\@))
       (let* ((begin (place cursor))
              (key   (parse-key cursor "" (list '())))
              (blank (lambda () (set-cursor-i-col! cursor (gap-end (cursor-text cursor) (cursor-i-col cursor)))))
              (behind (blank-end (cursor-text cursor) (cursor-i-col cursor)))
              ;;  A key that a foreign character parts from no binder is none: the
              ;;  entry says that alone (H-83).
              (key   (let () (blank)
                            (and (or (= behind (cursor-i-col cursor)) (memv (peek cursor) '(#\: #\{))) key))))
         (when (and head? key (eqv? (peek cursor) #\[))
           (let* ((state (cursor-state cursor)) (tables (state-tables state)))
             (parse-head cursor "" "" (list '()))
             (set-state-tables! state tables)))
         (when (eqv? (peek cursor) #\:) (skip! cursor 1) (blank))
         (let ((object? (eqv? (peek cursor) #\{)))
           (go-to! cursor begin)
           (and key (cons key object?))))))

(define (check-adapted! state cursor file fault-box)
  "RETURN: unspecified. A VARIANT ADAPTS WHAT STANDS (ruled 2026-12-21, README
H-73): every key a section states must be stated by its object generally, an
object as an object and a value as a value; a fault each, else -- the same in
every reading."
  (let ((refused (make-hash-table)))        ; paths below a key refused: no second fault there
    (define (earlier? a b)
      (let ((a (cadddr a)) (b (cadddr b)))
        (or (< (car a) (car b)) (and (= (car a) (car b)) (< (cdr a) (cdr b))))))
    (for-each
     (lambda (pending)
       (let* ((path    (car pending))
              (key     (cadr pending))
              (object? (caddr pending))
              (member  (child-path cursor path key))
              (kind    (hash-ref (state-general-kind state) member))
              (say     (lambda part-list
                         (fault! fault-box 'SYNTAX file (cadddr pending) (string-concatenate part-list)))))
         (cond
          ((hash-ref refused path) (when object? (hash-set! refused member #t)))
          (else
           (when (and object? (not (eq? kind 'object))) (hash-set! refused member #t))
           (cond
            ((not kind) (say "'" key "': the object states no '" key "'; a variant adapts what stands"))
            ((and (eq? kind 'object) (not object?))
             (say "'" key "' is an object; a variant adapts its members: '" key " { ... }'"))
            ((and (eq? kind 'value) object?)
             (say "'" key "' is a value, not an object; a variant replaces it as a value")))))))
     (stable-sort (reverse (state-pending state)) earlier?))))

(define (rest-of-line-free cursor closer)
  "RETURN: #f, what follows a value on its line is a ',', the line's end, a
comment, or 'closer'; else what stands there (a string). A BLANK NEVER
SEPARATES (intend/61 o-10, ruled 2026-12-19)."
  (let* ((text (cursor-text cursor))
         (k    (blank-end text (cursor-i-col cursor))))
    (cond ((>= k (string-length text)) #f)
          ((memv (string-ref text k) '(#\# #\,)) #f)
          ((string-prefix? "//" text 0 2 k) #f)
          ((and closer (char=? (string-ref text k) closer)) #f)
          (else (string (string-ref text k))))))

(define (separator-fault! cursor file fault-box what found)
  "RETURN: unspecified. \"after <what> stands ',' or the line's end, not
...\" recorded where the stray text begins."
  (let ((at (position cursor)))
    (fault! fault-box 'SYNTAX file
            (cons (car at) (+ (cdr at) (- (blank-end (cursor-text cursor) (cursor-i-col cursor)) (cursor-i-col cursor))))
            (string-append "after " what " stands ',' or the line's end, not " (what-it-is found)))))

(define (value-missing? text i)
  "RETURN: #t, nothing but blanks, a comment, or a ',', '}' or ']' follows
'i' on the line: a binder stands without its value."
  (let ((k (blank-end text i)))
    (or (>= k (string-length text))
        (memv (string-ref text k) '(#\# #\, #\} #\]))
        (string-prefix? "//" text 0 2 k))))

(define (member-object b name quoted? key key-position file fault-box)
  "RETURN: builder, the object the member 'name' of 'b' holds -- made, and
empty, where none stands yet; #f, the member stands and holds no object:
the path 'key' cannot describe a member of it (fault recorded)."
  (if (and (string=? name "given") (not quoted?))
      (private-of! b key-position)
      (let ((standing (builder-get b name)))
        (cond ((not standing)
               (let ((child (make-builder key-position '() #f)))
                 (builder-add! b (list 'entry name key-position child))
                 child))
              ((builder? (cadddr standing)) (cadddr standing))
              (else
               (fault! fault-box 'SYNTAX file key-position
                       (string-append "'" name "' holds " (kind-text (cadddr standing))
                                      "; '" key "' cannot describe a member of it"))
               #f)))))

(define (key-stop? c)
  "RETURN: #t, 'c' ends a bare key."
  (and (char? c) (string-index key-stop-text c) #t))

(define* (parse-entry cursor b file fault-box scope path section level #:optional form)
  "RETURN: unspecified. One 'key: value' pair -- or a variant section, or the
declaration 'variants [ ... ]' -- is read into the builder 'b', whose path is
'path'; faults recover at the next line. 'section' is the one the entry stands
in directly, #f for none; 'level' says whose sections stand here. 'form' says
what the entry is: A CELL of a folded table -- its key stands in the table's
head, its value here; all else about it is an entry's affair (README H-86) -- a
row of one, or, #f, an entry as written."
  (cond ((form-cell? form)
         (entry-path cursor b (cadr form) (position cursor) (caddr form) file fault-box scope path section level
                     (place cursor) form #f))
        ((eqv? (peek cursor) #\@) (parse-section cursor level path file fault-box scope))
        (else (parse-key-entry cursor b file fault-box scope path section level form))))

(define (parse-key-entry cursor b file fault-box scope path section level form)
  "RETURN: unspecified. As 'parse-entry', where no section stands."
  (let* ((begin-place  (place cursor))
         (state        (cursor-state cursor))
         (row?         (form-rows? form))
         (go-on        (lambda (key key-position quoted? head)
                         (if (and row? (not (eqv? (peek cursor) #\[)))
                             (begin
                               (fault! fault-box 'SYNTAX file (position cursor)
                                       "a row of a table is written '[ ... ]', a cell per column")
                               (skip-block! cursor "}"))
                             (entry-path cursor b key key-position quoted? file fault-box scope path section level
                                         begin-place form head))))
         (key-position (position cursor))
         (quoted?      (eqv? (peek cursor) #\"))
         (key-col      (cursor-i-col cursor))
         (key          (parse-key cursor file fault-box)))
    (cond
     ((not key) (skip-entry! cursor "}"))
     ((and (not quoted?) (string=? key "include"))
      ;;  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
      (fault! fault-box 'REFUSED file key-position
              (string-append "'include' is not supported: a specification refers to "
                             "nothing outside its file; a key of that name carries "
                             "quotes: \"include\""))
      (skip-entry! cursor "}"))
     (else
      ;;  Blanks only: a comment between a key and its binder leaves the key
      ;;  without one.
      (set-cursor-i-col! cursor (blank-end (cursor-text cursor) (cursor-i-col cursor)))
      (let ((foreign? (step-foreign! cursor file fault-box)))
       (let binder ((c (peek cursor)) (head #f))
        (cond
         ;;  A FOREIGN CHARACTER IS NAMED AND STEPPED OVER: where the binder
         ;;  stands behind it, the entry is read on (README H-83).
         ((and foreign? (not (memv c '(#\: #\{)))
               (not (and (eqv? c #\[) (or quoted? (not (string=? key "given"))))))
          (skip-entry! cursor "}"))
         ((and (not quoted?) (string=? key "variants"))
          (declaration cursor key-position (and (eqv? path 0) (not section) (null? (state-around state))
                                                (zero? (state-discard state)))
                       file fault-box))
         ((and row? (not (eqv? c #\:)))
          ;;  A ROW OF A TABLE is written '<name>: [ ... ]'.
          (fault! fault-box 'SYNTAX file (position cursor)
                  (text-of "a row of a table is written '" (if quoted? (text-of "\"" key "\"") key) ": [ ... ]'"))
          (skip-block! cursor "}"))
         ((and (not row?) (eqv? c #\[) (or quoted? (not (string=? key "given"))))
          ;;  THE COLUMNS OF A FOLDED TABLE behind the key (README H-85).
          (let ((rows (parse-head cursor key file fault-box)))
            (if rows (binder (peek cursor) rows) (skip-entry! cursor "}"))))
         ((eqv? c #\:)
          (skip! cursor 1)
          (set! foreign? (step-foreign! cursor file fault-box))
          (if (value-missing? (cursor-text cursor) (cursor-i-col cursor))
              ;;  A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
              (let ((k (blank-end (cursor-text cursor) (cursor-i-col cursor))))
                (unless foreign?
                  (fault! fault-box 'SYNTAX file (position cursor)
                          "a value is missing after ':'; nothing is written 'null'"))
                (if (and (< k (string-length (cursor-text cursor)))
                         (memv (string-ref (cursor-text cursor) k) '(#\, #\} #\])))
                    (set-cursor-i-col! cursor k)
                    (skip-entry! cursor "}")))
              (begin (skip-space! cursor)
                     (go-on key key-position quoted? head))))
         ((eqv? c #\{) (go-on key key-position quoted? head))
         ((and (eqv? c #\+) (eqv? (peek cursor 1) #\=))
          (fault! fault-box 'REFUSED file (position cursor) "'+=' does not exist here")
          (skip-entry! cursor "}"))
         ((eqv? c #\=)
          ;;  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
          (fault! fault-box 'REFUSED file (position cursor) "'=' does not exist here: a key is bound with ':'")
          (skip-entry! cursor "}"))
         ((and (key-stop? c) (not (memv c '(#\, #\} #\] #\#))))
          (let* ((rest    (substring (cursor-text cursor) key-col))
                 (cut     (string-index rest (string->char-set ":{=")))
                 (written (string-trim-both (if cut (substring rest 0 cut) rest) (string->char-set " \t"))))
            (fault! fault-box 'SYNTAX file (position cursor)
                    (string-append "'" (string c) "' cannot stand in a bare key: a key with it carries quotes: \""
                                   written "\""))
            (skip-entry! cursor "}")))
         (else
          (fault! fault-box 'SYNTAX file (position cursor)
                  (string-append "expected ':' or '{' after key '" key "'"))
          (skip-entry! cursor "}")))))))))

(define (entry-path cursor b key key-position quoted? file fault-box scope path section level begin-place form head)
  "RETURN: unspecified. The member the key states read into 'b' -- A DOT IN
A BARE KEY IS A PATH, as in HOCON (intend/61 o-10); a key in quotes is one
key, dots and all. The entry began at 'begin-place'. 'form': what the entry is;
'head': the rows of the table it opens, #f for none."
  (let* ((name-list (if (or quoted? (not (string-index key #\.))) (list key) (string-split key #\.)))
         (state     (cursor-state cursor))
         (vary      (state-vary state))
         (general?  (and (not section) (zero? (state-mute state))))
         (apply?    (and vary (variation-apply? vary) (zero? (state-discard state)) (not section))))
    (cond
     ((member "" name-list)
      (fault! fault-box 'SYNTAX file key-position
              (string-append "'" key "' is no path: a name is missing beside a dot"))
      (skip-entry! cursor "}"))
     ((and section (or (pair? (cdr name-list)) (and (not quoted?) (string=? key "given"))))
      ;;  A SECTION ADAPTS ITS OBJECT MEMBER BY MEMBER, an object in it the
      ;;  members of the object of that name: written as the object is.
      (fault! fault-box 'SYNTAX file key-position
              (if (null? (cdr name-list))
                  "'given' stands in no variant section"
                  (text-of "a variant section states keys as its object does, not '" key "': '"
                           (string-join name-list " { ") ": ... }'"
                           (string-concatenate (make-list (- (length name-list) 2) " }")))))
      (skip-entry! cursor "}"))
     (else
      (let walk ((b b) (rest name-list) (inner scope) (at path) (followed '()))
        (let* ((name     (car rest))
               (last?    (null? (cdr rest)))
               (given?   (and (not quoted?) (string=? name "given")))
               (member   (child-path cursor at (if given? 'given name)))
               (followed (cons name followed)))
          (when (and general? (not given?) (not last?)) (hash-set! (state-general-kind state) member 'object))
          (cond
           ((and apply? (not given?) (hash-ref (variation-pick-db vary) member))
            => (lambda (pick)
                 (overridden cursor begin-place scope path b at member file fault-box inner (reverse followed) pick form)))
           (last?
            (final-member cursor b name key key-position quoted? file fault-box inner member section level general?
                          form head))
           ((member-object b name quoted? key key-position file fault-box)
            => (lambda (child) (walk child (cdr rest) (cons child inner) member followed)))
           (else (skip-entry! cursor "}")))))))))

(define (final-member cursor b name key key-position quoted? file fault-box scope member section level general? form head)
  "RETURN: unspecified. The member 'name' of 'b', whose path is 'member', read:
the 'given' block, an object of a section, further members of an object that
stands, or a value of a new key."
  (define state (cursor-state cursor))
  (define row? (form-rows? form))
  (define written-brace? (eqv? (peek cursor) #\{))
  ;;  AN OBJECT, HOWEVER IT IS WRITTEN: '{ }', a table of named rows, a row.
  (define brace? (or written-brace? row?))
  (define (refused!)
    (fault! fault-box 'SYNTAX file key-position
            (string-append "duplicate key '" key "'; the first stands, this one is refused")))
  (define (enter! standing node)
    "RETURN: unspecified. 'node' is the member's value -- or refused."
    (if standing
        (refused!)
        (builder-add! b (list 'entry name key-position node))))
  (define (open! scope into level section)
    "RETURN: unspecified. THE OBJECT THAT BEGINS AT THE CURSOR is read into 'into',
by the form it is written in."
    (if row?
        (read-row! cursor form file fault-box scope into member level section)
        (parse-body-into cursor #\} file fault-box scope into member level section head)))
  (define (general-kind! object?)
    (when general? (hash-set! (state-general-kind state) member (if object? 'object 'value))))
  (cond
   ((and (string=? name "given") (not quoted?))
    ;;  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
    ;;  expressions below, part of no result.
    (if written-brace?
        (let ((own (private-of! b key-position)))
          (skip! cursor 1)
          (parse-body-into cursor #\} file fault-box scope own member))
        (begin
          (parse-value cursor file fault-box #f scope 0)
          (fault! fault-box 'SYNTAX file key-position
                  (string-append "'given' holds the keys that templates and expressions name; "
                                 "it is written 'given { ... }'")))))
   (else
    (let* ((scope    (if section
                         (cons (list 'self name (general-value state name level scope)) scope)
                         scope))
           (standing (builder-get b name))
           (stands   (and standing (builder? (cadddr standing)) (cadddr standing))))
      (when section (set-state-self-value! state #f))
      (cond
       ((row-stated? state form member)
        ;;  ONE MISTAKE, ONE FAULT: a row stated twice is refused whole.
        (refused!)
        (skip-block! cursor "}"))
       ((and section brace?)
        ;;  AN OBJECT IN A SECTION ADAPTS THE MEMBERS of the general object of
        ;;  its name (ruled 2026-12-21): read as a section of that object.
        (skip! cursor 1)
        (let* ((into       (or stands (make-builder key-position '() #f)))
               (owner-path (child-path cursor (section-owner-path section) name))
               (inner      (make-section owner-path into member (section-depth section)
                                         (section-context section) (section-record? section))))
          (open! scope into (make-level #f owner-path '()) inner)
          (unless stands (enter! standing into))))
       ((and brace? stands)
        ;;  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
        (general-kind! #t)
        (skip! cursor 1)
        (open! scope stands (make-level stands member '()) #f))
       (else
        (general-kind! (or brace? stands))
        (let ((node (cond ((and head (not brace?)) (row-list cursor head file fault-box scope member))
                          ((or head row?)
                           (skip! cursor 1)
                           (let ((into (make-builder (position cursor) '() #f)))
                             (open! scope into (make-level into member '()) #f)
                             into))
                          (else (parse-value cursor file fault-box (form-cell? form) scope member)))))
          ;;  #f: the value parser has recovered already; a second skip would
          ;;  eat the NEXT line.
          (when node
            (general-kind! (builder? node))
            (enter! standing node)))))))))

;;  ---------------------------------------------------------- folded tables
(define (row-stated? state form member)
  "RETURN: #t, the member at 'member' was read as a row of the table of 'form'
before; #f, it was not, and is noted -- or the entry is no row, or is read into
nothing."
  (and (form-rows? form) (zero? (state-discard state))
       (let ((row (cons (rows-id form) member)) (seen (state-rows-seen state)))
         (or (hash-ref seen row)
             (begin (hash-set! seen row #t) #f)))))

(define (parse-head cursor key file fault-box)
  "RETURN: rows, the columns of the folded table 'key', the cursor on the '{' or
':' that opens its rows; #f, no table stands here (fault recorded). A column is
a key, written as a key. A COLUMN THAT IS NONE is a fault, and the rows are read
all the same: one mistake, one fault. Its faults are said only where rows
follow: '[ 1, 2 ]' behind a key is a list whose ':' was forgotten."
  (let ((said (car fault-box)) (state (cursor-state cursor)))
    (define (refuse! message)
      (set-car! fault-box said)
      (fault! fault-box 'SYNTAX file (position cursor) message)
      #f)
    (set-car! fault-box '())
    (skip! cursor 1)
    (let loop ((cells '()) (columns '()))
      (skip-blank! cursor)
      (cond
       ((step-foreign! cursor file fault-box) (loop cells columns))
       ((at-end? cursor) (refuse! (text-of "unterminated columns of '" key "': ']' missing")))
       ((eqv? (peek cursor) #\])
        (skip! cursor 1)
        (let* ((text   (cursor-text cursor))
               (n      (string-length text))
               (at     (lambda (i) (and (< i n) (string-ref text i))))
               (k0     (blank-end text (cursor-i-col cursor)))
               (k      (case (at k0) ((#\:) (blank-end text (+ k0 1))) ((#\[) n) (else k0)))
               (opener (at k)))
          (set-cursor-i-col! cursor k0)
          (cond
           ((memv opener '(#\{ #\[))
            (when (null? cells) (fault! fault-box 'SYNTAX file (position cursor) "a table has a column"))
            (let ((found (car fault-box)))
              (set-state-tables! state (+ 1 (state-tables state)))
              (set-car! fault-box (append found said))
              (list 'rows (state-tables state) (reverse cells) (pair? found) (eqv? opener #\[))))
           (else
            (refuse! (text-of "behind the columns of '" key "' stand its rows, '{' or ': ['; a list is written '"
                              key ": [ ... ]'"))))))
       (else
        (let* ((at      (position cursor))
               (quoted? (eqv? (peek cursor) #\"))
               (name    (parse-key cursor file fault-box)))
          (cond
           ((not name)
            (skip-entry! cursor "]")
            (loop (cons #f cells) columns))
           (else
            (after-cell! cursor file fault-box "a column" #f)
            (let* ((path    (if quoted? (list name) (string-split name #\.)))
                   (message (column-refused name path quoted? columns)))
              (cond (message
                     (fault! fault-box 'SYNTAX file at message)
                     (loop (cons #f cells) columns))
                    (else
                     (loop (cons (list 'cell name quoted?) cells) (append columns (list (cons name path)))))))))))))))

(define (column-refused name path quoted? columns)
  "RETURN: string, why the key 'name', the path 'path', is no column beside
'columns' -- (name . path) each, in the order written; #f, it is one."
  (define (begins? longer shorter)
    (let loop ((l longer) (s shorter))
      (cond ((null? s) #t)
            ((null? l) #f)
            ((string=? (car s) (car l)) (loop (cdr l) (cdr s)))
            (else #f))))
  (define (same other) (text-of "column '" name "' and column '" other "' state the same member"))
  (cond
   ((and (not quoted?) (member (car path) '("given" "variants" "include")))
    (text-of "'" name "' is no column; a key of that name carries quotes: \"" name "\""))
   ((member "" path) (text-of "'" name "' is no path: a name is missing beside a dot"))
   ((find (lambda (column) (equal? (cdr column) path)) columns) (text-of "column '" name "' stands twice"))
   ;;  THE FIRST COLUMN THAT LEADS THROUGH ITS PATH -- or, where none does, the
   ;;  one whose path is the shortest beginning of it.
   ((find (lambda (column) (begins? (cdr column) path)) columns) => (lambda (column) (same (car column))))
   (else
    (let ((shorter (stable-sort (filter (lambda (column) (begins? path (cdr column))) columns)
                                (lambda (a b) (< (length (cdr a)) (length (cdr b)))))))
      (and (pair? shorter) (same (car (car shorter))))))))

(define (after-cell! cursor file fault-box what brace?)
  "RETURN: unspecified. The cursor stands past what follows a cell -- or a column,
a row: 'what' -- on its line: a fault where something stands there that is no
',', comment or ']', the junk stepped over. 'brace?': a '}' may stand there, it
is its owner's."
  (define (free? found) (or (not found) (and brace? (string=? found "}"))))
  (let ((found (rest-of-line-free cursor #\])))
    (cond ((step-foreign! cursor file fault-box)
           (unless (free? (rest-of-line-free cursor #\])) (skip-unquoted! cursor)))
          ((free? found) #t)
          (else
           (separator-fault! cursor file fault-box what found)
           (set-cursor-i-col! cursor (blank-end (cursor-text cursor) (cursor-i-col cursor)))
           (skip-unquoted! cursor)))))

(define (row-list cursor rows file fault-box scope path)
  "RETURN: list node, the rows of the folded table 'rows' up to ']', an object
each. The cursor stands on the '['."
  (let ((start (position cursor)))
    (skip! cursor 1)
    (let loop ((items '()) (n 0))
      (define (done) `(list ,start ,@(reverse items)))
      (skip-blank! cursor)
      (cond
       ((step-foreign! cursor file fault-box) (loop items n))
       ((at-end? cursor)
        (fault! fault-box 'SYNTAX file (position cursor) "unterminated table: ']' missing")
        (done))
       ((eqv? (peek cursor) #\})
        (fault! fault-box 'SYNTAX file (position cursor) "unterminated table: ']' missing before '}'")
        (done))
       ((eqv? (peek cursor) #\]) (skip! cursor 1) (done))
       ((eqv? (peek cursor) #\@)
        (table-section-refused! cursor rows file fault-box)
        (loop items n))
       ((eqv? (peek cursor) #\[)
        (let ((line-before (cursor-i-line cursor)))
          (skip! cursor 1)
          (let* ((member (child-path cursor path n))
                 (into   (make-builder (position cursor) '() #f)))
            (read-row! cursor rows file fault-box scope into member (make-level into member '()) #f)
            (unless (or (at-end? cursor)
                        (and (zero? (cursor-i-col cursor)) (> (cursor-i-line cursor) line-before)))
              (let* ((found (rest-of-line-free cursor #\]))
                     (text  (cursor-text cursor))
                     (k     (blank-end text (cursor-i-col cursor))))
                (when (and found (not (string=? found "}")) (not (foreign-at? text k)))
                  (separator-fault! cursor file fault-box "a row" found)
                  (set-cursor-i-col! cursor k)
                  (skip-unquoted! cursor))))
            (loop (cons into items) (+ n 1)))))
       (else
        (fault! fault-box 'SYNTAX file (position cursor) "a row of a table is written '[ ... ]', a cell per column")
        (skip-block! cursor "]")
        (loop items n))))))

(define (read-row! cursor rows file fault-box outer into path level section)
  "RETURN: unspecified. The builder 'into' holds the cells up to ']' as the
members the columns name. The cursor stands behind the '['. A CELL IS READ BY
'parse-entry', its column as the key: only so does a variant reach it (README
H-86). 'path', 'level', 'section': where the row stands, as a body's."
  (let* ((cells    (rows-cells rows))
         (cell-n   (length cells))
         (scope    (cons into outer))
         (begin-at (let ((at (position cursor))) (cons (car at) (- (cdr at) 1)))))
    (define (ended! n fault?)
      (when (and (< n cell-n) (not fault?))
        (fault! fault-box 'SYNTAX file begin-at
                (text-of "the row lacks "
                         (string-join (filter-map (lambda (cell) (and cell (text-of "'" (cadr cell) "'")))
                                                  (list-tail cells n))
                                      ", ")
                         "; a cell that holds nothing is written 'null'"))))
    (define (cell! n fault?)
      (let ((cell (and (< n cell-n) (list-ref cells n))))
        (cond
         ((eqv? (peek cursor) #\@) (table-section-refused! cursor rows file fault-box))
         ((not cell)
          (when (and (>= n cell-n) (not fault?))
            (fault! fault-box 'SYNTAX file (position cursor)
                    (text-of "the row has more cells than the table columns (" (number->string cell-n) ")")))
          ;;  What stands in no column is read into nothing, without a word.
          (parse-value cursor file (list '()) #t scope 0))
         (section (section-entry cursor section file fault-box scope path level cell))
         (else    (parse-entry cursor into file fault-box scope path #f level cell)))))
    ;;  'n' cells are read; 'fault?': the count is not held against the row;
    ;;  'line': the line of the cell read last.
    (let loop ((n 0) (fault? (rows-fault? rows)) (line (cursor-i-line cursor)))
      (skip-blank! cursor)
      (cond
       ((step-foreign! cursor file fault-box) (loop n fault? line))
       ((eqv? (peek cursor) #\]) (skip! cursor 1) (ended! n fault?))
       (else
        (let* ((i-line (cursor-i-line cursor))
               (lost?  (and (> i-line line) (row-begins? cursor (or fault? (>= n cell-n))))))
          (cond
           ((or (at-end? cursor) (eqv? (peek cursor) #\}) lost?)
            ;;  THE NEXT ROW, or what holds the table, begins: the ']' is missing
            ;;  -- said once, and never where a fault ate it.
            (unless (and lost? fault? (not (rows-fault? rows)))
              (fault! fault-box 'SYNTAX file begin-at "unterminated row: ']' missing"))
            (when lost? (set-cursor-i-col! cursor 0)))
           (else
            (let ((before (place cursor)) (said (car fault-box)))
              (cell! n fault?)
              (cond ((equal? before (place cursor)) (skip! cursor 1))
                    ((eq? said (car fault-box))
                     (unless (at-end? cursor) (after-cell! cursor file fault-box "a cell" #t))))
              (loop (+ n 1) (or fault? (not (eq? said (car fault-box)))) i-line))))))))))

(define (row-begins? cursor bare?)
  "RETURN: #t, what begins at the cursor is the table's next row and no cell:
'key: [' -- or a bare '[' where 'bare?' says that no cell is due: behind a
fault, behind the last column; #f, else."
  (let ((c (peek cursor)))
    (cond
     ((eqv? c #\[) bare?)
     ((or (not c) (memv c '(#\newline #\] #\} #\@ #\$ #\! #\~ #\{))) #f)
     (else
      (let* ((back (place cursor))
             (key  (parse-key cursor "" (list '())))
             (text (cursor-text cursor))
             (n    (string-length text))
             (k    (blank-end text (cursor-i-col cursor))))
        (go-to! cursor back)
        (and key (< k n) (eqv? (string-ref text k) #\:)
             (let ((j (blank-end text (+ k 1))))
               (and (< j n) (eqv? (string-ref text j) #\[)))))))))

(define (table-section-refused! cursor rows file fault-box)
  "RETURN: unspecified. The cursor stands past a variant section that stands
inside the folded table 'rows': a fault that names the form that adapts it
(README H-86)."
  (let* ((text  (cursor-text cursor))
         (i     (+ 1 (cursor-i-col cursor)))
         (end   (let loop ((k i))
                  (if (and (< k (string-length text))
                           (let ((c (string-ref text k)))
                             (or (char<=? #\A c #\Z) (char<=? #\0 c #\9) (memv c '(#\_ #\.)))))
                      (loop (+ k 1))
                      k)))
         (named (text-of "@" (substring text i end))))
    (fault! fault-box 'SYNTAX file (position cursor)
            (if (rows-list? rows)
                (text-of "a table holds rows only; a variant adapts the list of rows from outside, as a whole: '"
                         named " { <table> [ ... ]: [ ... ] }'")
                (text-of "a table holds rows only; a variant adapts a cell from outside: '"
                         named " { <table> { <row> { <column>: ... } } }'")))
    (skip-block! cursor "}]")))

(define (skip-block! c closer-set)
  "RETURN: unspecified. Steps over what is left of a faulty entry as 'skip-entry!'
steps -- and over the '{ }' and '[ ]' it opens, over as many lines as they take,
texts and comments passed over."
  (let next-line ((depth 0))
    (unless (at-end? c)
      (let* ((text (cursor-text c)) (n (string-length text)))
        (let loop ((k (cursor-i-col c)) (depth depth))
          (define (line-ends)
            (skip-line! c)
            (when (> depth 0) (next-line depth)))
          (if (>= k n)
              (line-ends)
              (let ((ch (string-ref text k)))
                (cond
                 ((eqv? ch #\")
                  (let skip-string ((k (+ k 1)))
                    (cond ((>= k n)                          (loop (+ k 1) depth))
                          ((eqv? (string-ref text k) #\")    (loop (+ k 1) depth))
                          ((eqv? (string-ref text k) #\\)    (skip-string (+ k 2)))
                          (else                              (skip-string (+ k 1))))))
                 ((or (eqv? ch #\#)
                      (and (eqv? ch #\/) (< (+ k 1) n) (eqv? (string-ref text (+ k 1)) #\/)))
                  (line-ends))
                 ((memv ch '(#\{ #\[)) (loop (+ k 1) (+ depth 1)))
                 ((memv ch '(#\} #\]))
                  (if (and (= depth 0) (string-index closer-set ch))
                      (set-cursor-i-col! c k)
                      (loop (+ k 1) (- depth 1))))
                 ((and (eqv? ch #\,) (<= depth 0)) (set-cursor-i-col! c k))
                 (else (loop (+ k 1) depth))))))))))

(define (general-value state name level scope)
  "RETURN: node, the value that '{name}' names in the section's entry for
'name' (ruled 2026-12-21): what the object states generally ABOVE the section
(H-23) -- or, where the entry is read in the general key's place, the value
standing there; #f, none."
  (let ((held (state-self-value state)))
    (if (and held (string=? (car held) name))
        (cdr held)
        (let* ((stated (or (level-owner level)
                           ;;  An object in a section: its general object is the
                           ;;  value the enclosing entry names, the innermost in
                           ;;  scope.
                           (let ((self (find (lambda (at) (and (pair? at) (eq? (car at) 'self))) scope)))
                             (and self (builder? (caddr self)) (caddr self)))))
               (entry  (and stated (builder-get stated name))))
          (and entry (cadddr entry))))))

(define (overridden cursor begin-place entry-scope entry-path b path member file fault-box scope name-list pick form)
  "RETURN: unspecified. The entry beginning at 'begin-place' states the member
'member' of 'b', at 'path', that a section applying overrides: the statement is
read into nothing -- its faults remain faults -- and, where the member is
stated the first time, THE ENTRY OF THE DEEPEST SECTION THAT APPLIES, 'pick',
IS READ HERE, with the scope of this place: every relation below sees the
variant's value (README H-73). Its faults were said where the section stands;
here it is read without a word, '{name}' standing for the general value."
  (let* ((state   (cursor-state cursor))
         (applied (variation-applied (state-vary state)))
         (general (begin (go-to! cursor begin-place) (make-builder (position cursor) '() #f))))
    (set-state-discard! state (+ (state-discard state) 1))
    (parse-entry cursor general file fault-box entry-scope entry-path #f (make-level general entry-path '()) form)
    (set-state-discard! state (- (state-discard state) 1))
    (unless (hash-ref applied member)
      (hash-set! applied member #t)
      (let ((after  (place cursor))
            (around (state-around state))
            ;;  THE GENERAL VALUE: the statement just read into nothing holds it,
            ;;  perhaps down a path.
            (held   (fold (lambda (further node)
                            (let ((entry (and (builder? node) (builder-get node further)))) (and entry (cadddr entry))))
                          general name-list)))
        (go-to! cursor (car pick))
        (set-state-around! state (cadddr pick))
        (set-state-self-value! state (cons (last name-list) held))
        (set-state-mute! state (+ (state-mute state) 1))
        (parse-entry cursor b file (list '()) scope (cadr pick)
                     (make-section path #f (cadr pick) (caddr pick) (cadddr pick) #f) (make-level b path '())
                     (list-ref pick 4))
        (set-state-mute! state (- (state-mute state) 1))
        (set-state-self-value! state #f)
        (set-state-around! state around)
        (go-to! cursor after)))))

(define (section-word cursor)
  "RETURN: string, the variant named at the cursor, which stands behind its '@';
'' where none is; it is stepped over, and the blanks behind it."
  (let ((word (variant-path (cursor-text cursor) (cursor-i-col cursor))))
    (set-cursor-i-col! cursor (blank-end (cursor-text cursor) (+ (cursor-i-col cursor) (string-length word))))
    word))

(define (section-wrong state word level)
  "RETURN: string, what is wrong with a section for the variant 'word' at this
place; #f, nothing."
  (let ((namespace (namespace-of word))
        (declared  (reverse (state-declared state)))
        (root      (lambda (name) (car (string-split name #\.)))))
    (cond
     ((string-null? word) "'@' alone names no variant: a section is '@<NAMESPACE>.<VARIANT> { ... }'")
     ((string=? namespace word)
      (let ((full (filter-map (lambda (v) (and (string-suffix? (text-of "." word) v) (text-of "'@" v "'"))) declared)))
        (text-of "'@" word "' names no variant: a section names a variant with its namespace, "
                 (if (null? full) (text-of "'@<NAMESPACE>." word "'") (string-join full " or ")))))
     ((not (member word declared))
      (let ((sisters (filter-map (lambda (v) (and (string-index v #\.) (string=? (namespace-of v) namespace) (text-of "@" v)))
                                 declared)))
        (text-of "'@" word "' is not declared"
                 (if (null? sisters)
                     (text-of ": 'variants [ ... ]' above declares no namespace '" namespace "'")
                     (text-of "; '" namespace "' has " (string-join sisters ", "))))))
     ((and (pair? (level-sections level)) (not (string=? (namespace-of (car (last (level-sections level)))) namespace)))
      (text-of "'@" word "' stands beside '@" (car (last (level-sections level)))
               "': the sections of one level select within one namespace"))
     ((assoc word (level-sections level)) (text-of "'@" word "' stands twice at this level"))
     ((find (lambda (around) (string=? (root (car around)) (root word))) (state-around state))
      => (lambda (around)
           (and (not (string-prefix? (text-of (car around) ".") word))
                (text-of "'@" word "' inside '@" (car around) "' can never apply"))))
     (else #f))))

(define (relation-wrong word base level)
  "RETURN: string, what is wrong with the relation of a section for 'word' to
'base'; #f, nothing."
  (cond
   ((string-null? base)
    (text-of "'@" word " :' relates to a section: '@" word " : @<NAMESPACE>.<VARIANT> { ... }'"))
   ((not (string=? (namespace-of base) (namespace-of word)))
    (text-of "'@" base "' lies in another namespace than '@" word "': a variant relates to one of its own namespace"))
   ((not (assoc base (level-sections level)))
    (text-of "'@" word " : @" base "': no section '@" base
             "' stands above at this level; a variant relates to one stated before it"))
   (else #f)))

(define (parse-section cursor level path file fault-box scope)
  "RETURN: unspecified. The variant section '@NAMESPACE.NAME { ... }' at the
cursor is read, at the level 'level' of the body 'path'. It applies where its
variant is read for and every section around it applies; every section is read
for its faults in every reading (README H-70 .. H-74)."
  (let* ((state         (cursor-state cursor))
         (start         (position cursor))
         (foreign?      #f)
         (step!         (lambda () (when (step-foreign! cursor file fault-box) (set! foreign? #t))))
         (word          (begin (skip! cursor 1) (step!) (section-word cursor)))
         ;;  A VARIANT RELATION (ruled 2026-12-21): '@OS.MACOS : @OS.BSD { ... }'
         ;;  -- here MACOS reads as BSD does, and as its own entries say.
         (relates?      (begin (step!) (eqv? (peek cursor) #\:)))
         (base-position (begin
                          (when relates?
                            (set-cursor-i-col! cursor (blank-end (cursor-text cursor) (+ (cursor-i-col cursor) 1)))
                            (step!))
                          (position cursor)))
         (base          (and relates? (if (eqv? (peek cursor) #\@) (begin (skip! cursor 1) (section-word cursor)) ""))))
    (when relates? (step!))
    (if (not (eqv? (peek cursor) #\{))
        (begin
          (unless foreign? (fault! fault-box 'SYNTAX file (position cursor)
                  (text-of "a variant section is written '@" (if (string-null? word) "<NAMESPACE>.<VARIANT>" word) " { ... }'")))
          (skip-entry! cursor "}"))
        (let* ((begin-place (begin (skip! cursor 1) (place cursor)))
               (wrong       (section-wrong state word level))
               (relation    (and (not wrong) base (relation-wrong word base level)))
               (base        (and (not wrong) (not relation) base))
               (vary        (state-vary state))
               (body-path   (child-path cursor path (cons '@ word)))
               (around      (state-around state))
               (applies?    (and (not wrong) vary (zero? (state-discard state)) (member word (variation-name-list vary))
                                 (or (null? around) (cdar around)) #t))
               (record?     (and applies? (not (variation-apply? vary))))
               (context     (acons word applies? around))
               (depth       (length context))
               (read-body   (lambda (into body body-path fault-box depth record?)
                              (parse-body-into cursor #\} file fault-box scope into body-path
                                               (make-level (level-owner level) (level-owner-path level) '())
                                               (make-section (level-owner-path level) body body-path depth context record?)))))
          (when wrong    (fault! fault-box 'SYNTAX file start wrong))
          (when relation (fault! fault-box 'SYNTAX file base-position relation))
          (unless wrong
            (set-level-sections! level (cons (list word begin-place body-path base) (level-sections level)))
            (set-state-seen! state (lset-adjoin string=? (state-seen state) word)))
          (when applies? (set-state-triggered! state (lset-adjoin string=? (state-triggered state) word)))
          (set-state-around! state context)
          (when record?
            ;;  THE SECTIONS IT RELATES TO apply here as well, beneath it: read
            ;;  again in silence, picking, each a step shallower than the one that
            ;;  names it.
            (set-state-mute! state (+ (state-mute state) 1))
            (let loop ((base base) (k 1))
              (when base
                (let ((further (assoc base (level-sections level))))
                  (go-to! cursor (cadr further))
                  (read-body (make-builder start '() #f) (make-builder start '() #f) (caddr further) (list '())
                             (- depth (/ k 1000)) #t)
                  (loop (cadddr further) (+ k 1)))))
            (set-state-mute! state (- (state-mute state) 1))
            (go-to! cursor begin-place))
          (let ((body (make-builder start '() #f)))
            (read-body body body body-path fault-box depth record?))
          (set-state-around! state around)))))

(define (declaration cursor key-position top? file fault-box)
  "RETURN: unspecified. 'variants [ ... ]' is read at the cursor (behind the
key) -- a tree of names, '@' before each namespace -- into the declared
variants where it is the text's one declaration at its outermost level
('top?'); read for its faults alone, else (README H-70)."
  (define state (cursor-state cursor))
  (define (say position . part-list) (fault! fault-box 'SYNTAX file position (string-concatenate part-list)))
  (define (blank!) (set-cursor-i-col! cursor (blank-end (cursor-text cursor) (cursor-i-col cursor))))
  (define keep? (and top? (not (state-declared? state))))
  (define (declare! path position)
    (cond ((not keep?) #f)
          ((member path (state-own-declared state)) (say position "'@" path "' is declared twice"))
          (else
           ;;  A NAME A TABLE HANDED IN DECLARES TOO is the same name: the
           ;;  declarations meet, they do not collide.
           (set-state-own-declared! state (cons path (state-own-declared state)))
           (unless (member path (state-declared state))
             (set-state-declared! state (cons path (state-declared state)))))))
  (define (check-behind! position)
    "RETURN: unspecified. What follows a name on its line is checked."
    (let* ((text (cursor-text cursor)) (k (blank-end text (cursor-i-col cursor))))
      (unless (or (>= k (string-length text)) (memv (string-ref text k) '(#\, #\[ #\] #\#)) (string-prefix? "//" text 0 2 k)
                  (foreign-at? text k))
        (say position "after a name stands ',', '[', ']' or the line's end, not " (what-it-is (string (string-ref text k))))
        (set-cursor-i-col! cursor k)
        (skip-unquoted! cursor))))
  (when (eqv? (peek cursor) #\:) (skip! cursor 1) (blank!) (step-foreign! cursor file fault-box))
  (cond
   ((not (eqv? (peek cursor) #\[))
    (say key-position "'variants' declares the variants of a text: 'variants [ @OS [ WINDOWS, LINUX ] ]'")
    (skip-entry! cursor "}"))
   (else
    (cond ((not top?)               (say key-position "'variants' is declared at the outermost level of a text"))
          ((state-declared? state)  (say key-position "'variants' is declared once in a text")))
    (when keep? (set-state-declared?! state #t))
    (skip! cursor 1)
    ;;  THE LISTS OPEN, innermost first: the path they declare members of, "" the
    ;;  outermost. 'last' is the name just read, #f where none was; 'refused
    ;;  stands for one that was refused, or is missing. 'bare' is a namespace
    ;;  whose '[' has not come yet: (name . position).
    (let loop ((open '("")) (last #f) (bare #f))
      (skip-blank! cursor)
      (cond
       ((step-foreign! cursor file fault-box) (loop open last bare))
       ((at-end? cursor)
          (say (position cursor) "unterminated declaration: ']' missing"))
       (else
          (let ((c (peek cursor)) (start (position cursor)))
            (when (and bare (not (eqv? c #\[)))
              (say (cdr bare) "'@" (car bare) "' declares no variant: '@" (car bare) " [ <NAME>, ... ]'"))
            (cond
             ((eqv? c #\])
              (skip! cursor 1)
              (when (pair? (cdr open)) (loop (cdr open) #f #f)))
             ((eqv? c #\[)
              (skip! cursor 1)
              (unless last (say start "'[' follows a name: '<NAME> [ ... ]'"))
              (loop (cons (or last 'refused) open) #f #f))
             (else
              (let* ((at?    (eqv? c #\@))
                     (text   (cursor-text cursor))
                     (n      (string-length text))
                     (begin-col (begin (when at? (skip! cursor 1) (step-foreign! cursor file fault-box))
                                       (cursor-i-col cursor)))
                     (word   (substring text (min begin-col n)
                                        (word-end text (min begin-col n) variant-character-set)))
                     (prefix (car open)))
                (set-cursor-i-col! cursor begin-col)
                (cond
                 ((string-null? word)
                  (say start (what-it-is (string-trim-both (char->text (peek cursor)) space-set))
                       " cannot stand in 'variants [ ... ]'")
                  (skip! cursor 1)
                  (loop open #f #f))
                 (else
                  (skip! cursor (string-length word))
                  (let* ((wrong (cond
                                 ((eq? prefix 'refused) 'inside)
                                 ((string-any (char-set-intersection char-set:lower-case char-set:ascii) word)
                                  (text-of "'" word "': a variant is written in capitals, digits and '_'"))
                                 ((and (string-null? prefix) (not at?))
                                  (text-of "'" word "': a namespace is written '@" word "'"))
                                 ((and (not (string-null? prefix)) at?)
                                  (text-of "'@" word "': a member is written without '@'"))
                                 (else #f)))
                         (path  (cond (wrong 'refused) ((string-null? prefix) word) (else (text-of prefix "." word)))))
                    (if wrong
                        (when (string? wrong) (say start wrong))
                        (declare! path start))
                    (check-behind! start)
                    (loop open path (and (not wrong) (string-null? prefix) (cons word start))))))))))))))))

(define (bare-key text i)
  "RETURN: string, the bare key that begins at 'i' -- HOCON's unquoted text:
up to the first character of the stop set, a foreign one, a '//' or the line's end, blanks
at its end dropped; '' where none begins there."
  (let* ((n (string-length text)) (i (min i n)))
    (let loop ((k i))
      (if (and (< k n) (not (key-stop? (string-ref text k))) (not (foreign-at? text k)) (not (string-prefix? "//" text 0 2 k)))
          (loop (+ k 1))
          (string-trim-right (substring text i k) (char-set #\space #\tab))))))

(define (parse-key cursor file fault-box)
  "RETURN: string, the key here; #f, where no key stands (fault recorded).
A bare key is HOCON's unquoted text; a key in quotes is one key."
  (if (eqv? (peek cursor) #\")
      (let ((at (position cursor)))
        (if (and (eqv? (peek cursor 1) #\") (eqv? (peek cursor 2) #\"))
            (begin (fault! fault-box 'SYNTAX file at
                           "a text of several lines is no key: a key stands in one pair of double quotes")
                   #f)
            (let ((key (parse-quoted cursor file fault-box)))
              (if (and key (string-null? key))
                  (begin (fault! fault-box 'SYNTAX file at "a key is not empty") #f)
                  key))))
      (let ((text (bare-key (cursor-text cursor) (cursor-i-col cursor))))
        (if (or (string-null? text) (string=? text "$") (all-in? text operator-set))
            (begin
              (fault! fault-box 'SYNTAX file (position cursor)
                      (string-append "expected a key, found "
                                     (what-it-is (if (string-null? text)
                                                     (string-trim-both (char->text (peek cursor)) space-set)
                                                     text))))
              #f)
            (begin (skip! cursor (string-length text)) text)))))

(define (char->text c)
  "RETURN: string, the character 'c' as a text; '' for #f."
  (if c (string c) ""))

(define (parse-value cursor file fault-box in-list? scope path)
  "RETURN: node, the value here; #f, where nothing usable stands (fault
recorded). 'in-list?' makes an empty value a fault rather than null; 'path'
names it from the document."
  (skip-space! cursor)
  (let ((start (position cursor)) (c (peek cursor)))
    (cond
     ((eqv? c #\{) (skip! cursor 1) (parse-body cursor #\} file fault-box scope path))
     ((eqv? c #\[) (skip! cursor 1) (parse-list cursor start file fault-box scope path))
     ((and (eqv? c #\~) (eqv? (peek cursor 1) #\[)) (skip! cursor 2) (parse-joined cursor start file fault-box scope path))
     ((and (eqv? c #\$) (eqv? (peek cursor 1) #\")) (parse-template cursor start file fault-box scope))
     ((and (eqv? c #\!) (eqv? (peek cursor 1) #\{)) (parse-derived cursor start file fault-box scope))
     ((and (eqv? c #\!) (eqv? (peek cursor 1) #\")) (refused-quoted-expression cursor start file fault-box))
     ((and (eqv? c #\") (eqv? (peek cursor 1) #\") (eqv? (peek cursor 2) #\"))
      (let ((value (parse-triple-quoted cursor file fault-box)))
        (and value `(scalar ,start ,value))))
     ((eqv? c #\")
      (let ((value (parse-quoted cursor file fault-box)))
        (and value `(scalar ,start ,value))))
     ((and (eqv? c #\$) (eqv? (peek cursor 1) #\{))
      (fault! fault-box 'REFUSED file start
              (string-append "substitutions '${...}' do not exist here: a specification "
                             "refers to nothing outside its file"))
      (skip-entry! cursor "}]")
      #f)
     (else (parse-bare cursor start file fault-box in-list?)))))

(define (parse-list cursor start file fault-box scope path)
  "RETURN: list node, the items up to ']'."
  (let loop ((items '()) (n 0))
    (skip-blank! cursor)
    (cond
     ((step-foreign! cursor file fault-box) (loop items n))
     ((at-end? cursor)
      (fault! fault-box 'SYNTAX file (position cursor) "unterminated list: ']' missing")
      `(list ,start ,@(reverse items)))
     ((eqv? (peek cursor) #\]) (skip! cursor 1) `(list ,start ,@(reverse items)))
     ((eqv? (peek cursor) #\,) (skip! cursor 1) (loop items n))
     ((eqv? (peek cursor) #\})
      ;;  A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' was forgotten.
      ;;  Said once, the brace left to its owner.
      (fault! fault-box 'SYNTAX file (position cursor)
              "unterminated list: ']' missing before '}'")
      `(list ,start ,@(reverse items)))
     (else
      (let* ((before (cons (cursor-i-line cursor) (cursor-i-col cursor)))
             (item   (parse-value cursor file fault-box #t scope (child-path cursor path n))))
        ;;  NO VALUE READ AND NOTHING CONSUMED: step over the refused
        ;;  character, or the loop never ends.
        (when (and (not item)
                   (equal? before (cons (cursor-i-line cursor) (cursor-i-col cursor))))
          (skip! cursor 1))
        (when item (item-ends? cursor file fault-box))
        (if item (loop (cons item items) (+ n 1)) (loop items n)))))))

(define (item-ends? cursor file fault-box)
  "RETURN: #t, what follows an item on its line may; #f, not: one fault, the
junk stepped over to the next ',', closer or line end (python hwucon,
2026-12-20)."
  (let ((found (and (not (at-end? cursor)) (rest-of-line-free cursor #\]))))
    (cond ((step-foreign! cursor file fault-box)
           (unless (member (rest-of-line-free cursor #\]) '(#f "}")) (skip-unquoted! cursor))
           #f)
          ((or (not found) (string=? found "}")) #t)
          (else
           (separator-fault! cursor file fault-box "an item" found)
           (set-cursor-i-col! cursor (blank-end (cursor-text cursor) (cursor-i-col cursor)))
           (skip-unquoted! cursor)
           #f))))

(define (parse-joined cursor start file fault-box scope path)
  "RETURN: list node, the LIST RELATION '~[ ... ]' (ruled 2026-12-21): the
items in the order written, every '{name}' replaced by the items of the LIST
the key 'name' holds above this place; #f, it is faulty (faults recorded). It
joins, and nothing else."
  (let loop ((items '()) (n 0) (faulty? #f))
    (skip-blank! cursor)
    (cond
     ((step-foreign! cursor file fault-box) (loop items n #t))
     ((at-end? cursor)
      (fault! fault-box 'SYNTAX file (position cursor) "unterminated list: ']' missing")
      #f)
     ((eqv? (peek cursor) #\]) (skip! cursor 1) (and (not faulty?) `(list ,start ,@(reverse items))))
     ((eqv? (peek cursor) #\,) (skip! cursor 1) (loop items n faulty?))
     ((eqv? (peek cursor) #\})
      (fault! fault-box 'SYNTAX file (position cursor) "unterminated list: ']' missing before '}'")
      #f)
     ((eqv? (peek cursor) #\{)
      (let* ((at   (position cursor))
             (node (call-with-values
                       (lambda () (name-at (cursor-text cursor) (cursor-i-col cursor)
                                           (lambda (i) (cons (car at) (+ (cdr at) (- i (cursor-i-col cursor)))))
                                           fault-box file))
                     (lambda (shown path next)
                       (set-cursor-i-col! cursor next)
                       (let ((node (and path (lookup path scope))))
                         (cond
                          ((not path) #f)
                          ((not node) (fault! fault-box 'SYNTAX file at (not-found shown path scope)) #f)
                          ((and (pair? node) (hwucon-list? node)) node)
                          (else
                           (fault! fault-box 'SYNTAX file at
                                   (text-of "'{" shown "}' holds " (kind-text node) "; a list relation joins lists only"))
                           #f))))))
             (more (if node (hwucon-list-items node) '()))
             (ok?  (and (item-ends? cursor file fault-box) node)))
        (loop (append (reverse more) items) (+ n (length more)) (or faulty? (not ok?)))))
     (else
      (let* ((before (place cursor))
             (item   (parse-value cursor file fault-box #t scope (child-path cursor path n))))
        (cond
         (item (let ((ok? (item-ends? cursor file fault-box)))
                 (loop (cons item items) (+ n 1) (or faulty? (not ok?)))))
         (else (when (equal? before (place cursor)) (skip! cursor 1))
               (loop items n #t))))))))

(define (string-find text pattern start)
  "RETURN: exact integer, the index of the first 'pattern' in 'text' at or
after 'start'; #f where there is none."
  (string-contains text pattern (min start (string-length text))))

(define (parse-triple-quoted cursor file fault-box)
  "RETURN: string, the text between three double quotes and the next three,
over as many lines as it takes, AS WRITTEN (no escape resolved), laid out
as Python's 'inspect.cleandoc' lays out a docstring; #f, where no closing
three quotes stand before the text's end (fault recorded)."
  (let ((start (position cursor)))
    (skip! cursor 3)
    (let loop ((pieces '()))
      (if (at-end? cursor)
          (begin
            (fault! fault-box 'SYNTAX file start
                    "unterminated triple-quoted string: closing '\"\"\"' missing")
            #f)
          (let* ((text (cursor-text cursor))
                 (end  (string-find text "\"\"\"" (cursor-i-col cursor))))
            (if end
                (let ((piece (substring text (cursor-i-col cursor) end)))
                  (set-cursor-i-col! cursor (+ end 3))
                  (hwucon-cleandoc (string-join (reverse (cons piece pieces)) "\n")))
                (let ((piece (substring text (min (cursor-i-col cursor) (string-length text)))))
                  (skip-line! cursor)
                  (loop (cons piece pieces)))))))))

(define* (parse-quoted cursor file fault-box #:optional reference?)
  "RETURN: string, the quoted string's content, escapes ('\\n', '\\t', '\\\"',
'\\\\') resolved -- with 'reference?' (a template) what stands between '{'
and its '}' AS WRITTEN: there a double quote opens a key and ends no string
(intend/61, ruled 2026-12-19); #f, where it is unterminated at its line's end
(fault recorded)."
  (let* ((start (position cursor))
         (text  (cursor-text cursor))
         (n     (string-length text))
         (line  (vector-ref (cursor-line-vector cursor) (cursor-i-line cursor))))
    (let loop ((i (+ (cursor-i-col cursor) 1)) (pieces '()) (faulty? #f))
      (cond
       ((>= i n)
        (fault! fault-box 'SYNTAX file start "unterminated string")
        (set-cursor-i-col! cursor i)
        #f)
       ((char=? (string-ref text i) #\")
        (set-cursor-i-col! cursor (+ i 1))
        (and (not faulty?) (list->string (reverse pieces))))
       ((char=? (string-ref text i) #\\)
        (if (< (+ i 1) n)
            (let ((e (string-ref text (+ i 1))))
              (case e
                ((#\n) (loop (+ i 2) (cons #\newline pieces) faulty?))
                ((#\t) (loop (+ i 2) (cons #\tab pieces) faulty?))
                ((#\" #\\) (loop (+ i 2) (cons e pieces) faulty?))
                (else
                 ;;  NO ESCAPE: '\\q', '\\u00e9', 'C:\\data' (intend/61 #1).
                 (fault! fault-box 'SYNTAX file
                         (cons (source-line-line line) (+ (source-line-column-offset line) i 1))
                         (string-append "'\\" (string e) "' is no escape; a backslash is written '\\\\'"))
                 (loop (+ i 2) pieces #t))))
            (loop (+ i 2) pieces faulty?)))
       ((and reference? (char=? (string-ref text i) #\{))
        (cond
         ((and (< (+ i 1) n) (char=? (string-ref text (+ i 1)) #\{))
          (loop (+ i 2) (cons #\{ (cons #\{ pieces)) faulty?))
         ((reference-end text i)
          => (lambda (end) (loop (+ end 1) (append (reverse (string->list (substring text i (+ end 1)))) pieces) faulty?)))
         (else
          ;;  NOTHING BEHIND IT CAN BE TOLD from the string any more: said
          ;;  once, and the line is left.
          (fault! fault-box 'SYNTAX file
                  (cons (source-line-line line) (+ (source-line-column-offset line) i 1))
                  "'{' opens no name: '}' missing; a brace is written '{{'")
          (set-cursor-i-col! cursor n)
          #f)))
       (else (loop (+ i 1) (cons (string-ref text i) pieces) faulty?))))))

(define (parse-bare cursor start file fault-box in-list?)
  "RETURN: scalar node, the bare token here: a boolean, a number or a
spelling of nothing; #f, where it is none of those (fault recorded) -- a
string value is written in double quotes."
  (let ((node (parse-bare-token cursor start file fault-box in-list?)))
    (and (not (eq? node 'refused)) node)))

(define (parse-bare-token cursor start file fault-box in-list?)
  "RETURN: as 'parse-bare'; 'refused where a joined sign spells a number no
value holds (fault recorded)."
  (let* ((text (cursor-text cursor))
         (raw  (token-at text (cursor-i-col cursor))))
    (or
     ;;  A SIGN STANDING APART from its digits ('- 0.12'): joined to the
     ;;  next token where the two make ONE number ('- -1.5e3' does not).
     (and (member raw '("+" "-"))
          (let* ((at    (blank-end text (+ (cursor-i-col cursor) 1)))
                 (after (token-at text at)))
            (and (not (string-null? after)) (number-of after)
                 (let ((joined (number-of (string-append raw after))))
                   (and joined
                        (begin (set-cursor-i-col! cursor (+ at (string-length after)))
                               (if (out-of-range? joined)
                                   (begin (fault! fault-box 'SYNTAX file start (out-of-range-message joined))
                                          'refused)
                                   `(scalar ,start ,(car joined)))))))))
     (cond
      ((string-prefix? "${" raw)
       (fault! fault-box 'REFUSED file (position cursor) "substitutions '${...}' do not exist here")
       (skip-entry! cursor "}]")
       #f)
      (else
       (let ((raw (let ((i (string-contains raw "//"))) (if i (substring raw 0 i) raw))))
         (define begin-col (cursor-i-col cursor))
         (skip! cursor (string-length raw))
         (cond
          ((string-null? raw)
           ;;  NO VALUE STANDS HERE, in a list or behind a key: an empty value
           ;;  is no 'null' (python hwucon, 2026-12-20).
           (fault! fault-box 'SYNTAX file start
                   (string-append "expected a value, found " (what-it-is (char->text (peek cursor)))))
           (skip-unquoted! cursor)
           #f)
          ((assoc raw '(("yes" . "true") ("no" . "false") ("nil" . "null") ("none" . "null") ("nihil" . "null")))
           ;;  WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled
           ;;  2026-12-19): 'yes' and 'no' -- the Norway problem -- and the
           ;;  other spellings of nothing, each refused with its remedy.
           => (lambda (word)
                (fault! fault-box 'SYNTAX file start
                        (string-append "'" raw "' is no value here: write " (cdr word)))
                (skip-unquoted! cursor)
                #f))
          ((interpret raw)
           => (lambda (value)
                (if (out-of-range? value)
                    (begin (fault! fault-box 'SYNTAX file start (out-of-range-message value))
                           (skip-unquoted! cursor)
                           #f)
                    `(scalar ,start ,(car value)))))
          (else
           ;;  WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named whole.
           (skip-unquoted! cursor)
           (let ((k (foreign-index (cursor-text cursor) begin-col (cursor-i-col cursor))))
            (if k (say-foreign! cursor k file fault-box)
           (fault! fault-box 'SYNTAX file start
                   (string-append "a string is written in double quotes: \""
                                  (string-trim-right (substring (cursor-text cursor) begin-col (cursor-i-col cursor))
                                                     (string->char-set " \t"))
                                  "\""))))
           #f))))))))

;;  ----------------------------------- '$"..."' and '!{ ... }' (intend/61)
(define (lookup path scope)
  "RETURN: node, the value of the key the list of names 'path' stands for,
stated ABOVE this place, looked up from the innermost object outwards --
THE FIRST NAME decides where the path begins; #f where none stands above."
  (and (pair? scope)
       (let* ((at    (car scope))
              (self? (and (pair? at) (eq? (car at) 'self)))
              ;;  In a section's entry '{key}' of its own key: the GENERAL value.
              (own?  (and self? (null? (cdr path)) (string=? (car path) (cadr at))))
              (entry (cond (own?       (list 'entry (car path) #f (caddr at)))
                           (self?      #f)
                           ((pair? at) (member-of (cadr at) (car path)))   ; handed in
                           (else       (member-of at (car path))))))
         (if (not entry)
             (lookup path (cdr scope))
             (let follow ((node (cadddr entry)) (rest (cdr path)))
               (cond ((null? rest) node)
                     ((not (builder? node)) #f)
                     (else (let ((e (member-of node (car rest))))
                             (and e (follow (cadddr e) (cdr rest)))))))))))

(define (not-found shown path scope)
  "RETURN: string, the fault for the name 'shown' that no key answers, naming
the symbol tables handed in where the parse has any."
  (text-of "'{" shown "}': no key '" (path-text path) "' stands above, in this file"
           (if (any (lambda (at) (and (pair? at) (eq? (car at) 'handed))) scope)
               ", nor in the symbol tables handed in"
               "")))

(define (kind-text node)
  "RETURN: string, what a node holds, as a fault names it."
  (cond ((builder? node)      "an object")
        ((hwucon-object? node) "an object")
        ((hwucon-list? node)   "a list")
        (else (let ((v (hwucon-scalar-value node)))
                (cond ((eq? v 'null)       "nothing")
                      ((boolean? v)        "a boolean")
                      ((exact-integer? v)  "an integer")
                      ((number? v)         "a float")
                      (else                "a string"))))))

(define (scalar-node? node)
  "RETURN: #t, 'node' is a scalar."
  (and (pair? node) (hwucon-scalar? node)))

(define (reference-end text i)
  "RETURN: exact integer, the index of the '}' that closes the '{' at 'i' --
inside the braces a double quote opens a KEY in quotes, which runs to its
own closing quote; #f, it never closes."
  (let* ((n (string-length text))
         (k (+ i 1))
         (k (if (and (< k n) (char=? (string-ref text k) #\"))
                (let loop ((k (+ k 1)))
                  (cond ((>= k n) #f)
                        ((char=? (string-ref text k) #\") (+ k 1))
                        ((char=? (string-ref text k) #\\) (loop (+ k 2)))
                        (else (loop (+ k 1)))))
                k)))
    (and k
         (let loop ((k k))
           (cond ((>= k n) #f)
                 ((char=? (string-ref text k) #\}) k)
                 ((char=? (string-ref text k) #\") #f)
                 (else (loop (+ k 1))))))))

(define (unescaped text)
  "RETURN: string, 'text' with a string's escapes resolved; #f, it holds a
backslash that is no escape, or a double quote."
  (let ((n (string-length text)))
    (let loop ((k 0) (out '()))
      (cond ((>= k n) (list->string (reverse out)))
            ((char=? (string-ref text k) #\") #f)
            ((not (char=? (string-ref text k) #\\)) (loop (+ k 1) (cons (string-ref text k) out)))
            ((>= (+ k 1) n) #f)
            (else (case (string-ref text (+ k 1))
                    ((#\n) (loop (+ k 2) (cons #\newline out)))
                    ((#\t) (loop (+ k 2) (cons #\tab out)))
                    ((#\" #\\) (loop (+ k 2) (cons (string-ref text (+ k 1)) out)))
                    (else #f)))))))

(define (name-path shown)
  "RETURN: list of strings, the keys the name 'shown' states; #f, it names
no key. A NAME IS A KEY, WRITTEN AS A KEY IS WRITTEN (intend/61, ruled
2026-12-19): bare -- a blank inside belongs to it, a dot parts a path -- or
in double quotes, with a string's escapes."
  (let ((n (string-length shown)))
    (cond ((and (>= n 2) (char=? (string-ref shown 0) #\") (char=? (string-ref shown (- n 1)) #\"))
           (let ((key (unescaped (substring shown 1 (- n 1)))))
             (and key (not (string-null? key)) (list key))))
          ((or (zero? n) (memv (string-ref shown 0) '(#\space #\tab))) #f)
          ((and (string=? (bare-key shown 0) shown) (not (all-in? shown operator-set)))
           (let ((path (string-split shown #\.)))
             (and (not (member "" path)) path)))
          (else #f))))

(define (name-at text i place-of fault-box file)
  "RETURN: (values shown path next): the name between '{' at 'i' and its '}'
as written, the keys it names, and the index behind the '}'; shown #f where
none stands there (fault recorded), 'next' the text's end where it never
closes."
  (let ((end (reference-end text i)))
    (if (not end)
        (begin (fault! fault-box 'SYNTAX file (place-of i)
                       "'{' opens no name: '}' missing; a brace is written '{{'")
               (values #f #f (string-length text)))
        (let* ((shown (substring text (+ i 1) end))
               (k     (foreign-index text (+ i 1) end))
               (path  (and (not k) (name-path shown))))
          (if (not path)
              (if k
              (begin (fault! fault-box 'SYNTAX file (place-of k) (foreign-text (string-ref text k)))
                     (values #f #f (+ end 1)))
              (begin (fault! fault-box 'SYNTAX file (place-of i)
                             (string-append "'{" shown "}' names no key: between the braces stands a key and nothing else"))
                     (values #f #f (+ end 1))))
              (values shown path (+ end 1)))))))

(define (path-text path)
  "RETURN: string, the key a path names, as a fault says it."
  (string-join path "."))

(define (parse-template cursor start file fault-box scope)
  "RETURN: scalar node, the string '$\"...\"' or '$\"\"\"...\"\"\"' spells,
every '{name}' replaced by the STRING the key 'name' holds above; #f where
faulty (fault recorded). '{{' and '}}' are one brace."
  (let* ((begin-line (cursor-i-line cursor))
         (begin-col  (cursor-i-col cursor))
         (line       (vector-ref (cursor-line-vector cursor) begin-line))
         (before     (length (car fault-box))))
    (skip! cursor 1)
    (let* ((triple? (and (eqv? (peek cursor 1) #\") (eqv? (peek cursor 2) #\")))
           (text    (if triple? (parse-triple-quoted cursor file fault-box) (parse-quoted cursor file fault-box #t)))
           (raw?    (and text (not triple?) (= (length (car fault-box)) before)
                         (= (cursor-i-line cursor) begin-line)
                         (= (- (cursor-i-col cursor) begin-col 3) (string-length text))))
           (place-of (lambda (i)
                       (if raw?
                           (cons (source-line-line line) (+ (source-line-column-offset line) begin-col 3 i))
                           start))))
      (and text
           (let loop ((i 0) (out '()) (faulty? #f))
             (cond
              ((>= i (string-length text))
               (and (not faulty?) `(scalar ,start ,(string-concatenate (reverse out)))))
              ((string-prefix? "{{" (substring text i)) (loop (+ i 2) (cons "{" out) faulty?))
              ((string-prefix? "}}" (substring text i)) (loop (+ i 2) (cons "}" out) faulty?))
              ((char=? (string-ref text i) #\})
               (fault! fault-box 'SYNTAX file (place-of i) "a lone '}': a brace is written '}}'")
               (loop (+ i 1) out #t))
              ((not (char=? (string-ref text i) #\{))
               (loop (+ i 1) (cons (string (string-ref text i)) out) faulty?))
              (else
               (call-with-values (lambda () (name-at text i place-of fault-box file))
                 (lambda (name path next)
                   (if (not name)
                       (loop next out #t)
                       (let ((node (lookup path scope)))
                         (cond
                          ((not node)
                           (fault! fault-box 'SYNTAX file (place-of i)
                                   (not-found name path scope))
                           (loop next out #t))
                          ((and (scalar-node? node) (string? (hwucon-scalar-value node)))
                           (loop next (cons (hwucon-scalar-value node) out) faulty?))
                          (else
                           (fault! fault-box 'SYNTAX file (place-of i)
                                   (string-append "'{" name "}' holds " (kind-text node) "; a template fills in strings only"))
                           (loop next out #t))))))))))))))

(define (refused-quoted-expression cursor start file fault-box)
  "RETURN: #f. '!\"...\"', the expression's former spelling, is refused,
naming the one it has now (ruled 2026-12-21); the cursor steps over it."
  (let* ((text (cursor-text cursor))
         (n    (string-length text))
         (end  (let scan ((k (+ (cursor-i-col cursor) 2)))
                 (cond ((>= k n) n)
                       ((char=? (string-ref text k) #\") k)
                       ((char=? (string-ref text k) #\{)
                        (let ((close (reference-end text k)))
                          (if close (scan (+ close 1)) n)))
                       (else (scan (+ k 1)))))))
    (fault! fault-box 'SYNTAX file start "an expression is written '!{ ... }', not '!\"...\"'")
    (set-cursor-i-col! cursor (if (< end n) (+ end 1) n))
    #f))

(define (derived-scan cursor start file fault-box)
  "RETURN: (values text pieces), the text of '!{ ... }' from the cursor on --
its lines joined by newlines -- and a list of (at line column) per line,
last first; the cursor behind its '}'. (values #f #f) where it does not
close (fault recorded). THE BRACES BOUND IT (ruled 2026-12-21): it closes
at the first '}' that closes no name, on this line or a later one."
  (let line-loop ((k (+ (cursor-i-col cursor) 2)) (acc "") (pieces '()))
    (if (at-end? cursor)
        (begin (fault! fault-box 'SYNTAX file start "unterminated expression: '}' missing")
               (values #f #f))
        (let* ((text  (cursor-text cursor))
               (n     (string-length text))
               (line  (vector-ref (cursor-line-vector cursor) (cursor-i-line cursor)))
               (piece (list (string-length acc) (source-line-line line)
                            (+ (source-line-column-offset line) k 1)))
               (end   (let scan ((j k))
                        (cond ((>= j n) #f)
                              ((char=? (string-ref text j) #\}) j)
                              ((char=? (string-ref text j) #\{)
                               (let ((close (reference-end text j)))
                                 (if close (scan (+ close 1)) (cons 'open j))))
                              (else (scan (+ j 1)))))))
          (cond ((pair? end)
                 (fault! fault-box 'SYNTAX file
                         (cons (source-line-line line) (+ (source-line-column-offset line) (cdr end) 1))
                         "'{' opens no name: '}' missing")
                 (skip-line! cursor)
                 (values #f #f))
                (end
                 (set-cursor-i-col! cursor (+ end 1))
                 (values (string-append acc (substring text k end)) (cons piece pieces)))
                (else
                 (skip-line! cursor)
                 (line-loop 0 (string-append acc (substring text k) "\n") (cons piece pieces))))))))

(define (parse-derived cursor start file fault-box scope)
  "RETURN: scalar node, the INTEGER '!{ ... }' computes -- '+', '-', '*' and
parentheses over integer literals of any radix and '{name}' of integer keys
above, 64-bit signed at every step; #f where faulty (fault recorded).
There is no division. A line end inside is a blank."
  (call-with-values (lambda () (derived-scan cursor start file fault-box))
    (lambda (text pieces)
     (if (not text)
        #f
        (let* ((n        (string-length text))
               (place-of (lambda (i)
                           (let ((piece (or (find (lambda (p) (<= (car p) i)) pieces) (last pieces))))
                             (cons (cadr piece) (+ (caddr piece) (- i (car piece)))))))
               (i        0))
          (let/ec fail
           (let ()
            (define (fault-at! at message)
              ;;  Where a foreign character stands at 'at', that is the fault (H-83).
              (fault! fault-box 'SYNTAX file (place-of at)
                      (if (foreign-at? text at) (foreign-text (string-ref text at)) message))
              (fail #f))
            (define (blank!) (while (and (< i n) (memv (string-ref text i) '(#\space #\tab #\newline))) (set! i (+ i 1))))
            (define (unexpected!)
              (cond ((>= i n) (fault-at! i "the expression ends too early"))
                    ((char=? (string-ref text i) #\/) (fault-at! i "'/' does not exist here: there is no division"))
                    (else (fault-at! i (string-append "'" (string (string-ref text i)) "' has no place in an expression")))))
            (define (checked at value)
              (if (<= int64-min value int64-max)
                  value
                  (fault-at! at (string-append "the expression leaves the 64-bit signed integers " range-text))))
            (define (factor)
              (blank!)
              (when (>= i n) (unexpected!))
              (let ((at i) (c (string-ref text i)))
                (cond
                 ((memv c '(#\+ #\-))
                  (set! i (+ i 1))
                  (let ((value (factor))) (if (char=? c #\+) value (checked at (- value)))))
                 ((char=? c #\()
                  (set! i (+ i 1))
                  (let ((value (expression)))
                    (blank!)
                    (unless (and (< i n) (char=? (string-ref text i) #\)))
                      (fault-at! i "'(' is not closed: ')' missing"))
                    (set! i (+ i 1))
                    value))
                 ((char=? c #\{)
                  (call-with-values (lambda () (name-at text at place-of fault-box file))
                    (lambda (name path next)
                      (set! i next)
                      (unless name (fail #f))
                      (let ((node (lookup path scope)))
                        (cond
                         ((not node) (fault-at! at (not-found name path scope)))
                         ((and (scalar-node? node) (exact-integer? (hwucon-scalar-value node))) (hwucon-scalar-value node))
                         (else (fault-at! at (string-append "'{" name "}' holds " (kind-text node)
                                                            "; an expression computes with integers only"))))))))
                 (else
                  (let loop ((end at))
                    (if (and (< end n) (let ((d (string-ref text end))) (or (char-set-contains? variant-character-set d) (eqv? d #\.))))
                        (loop (+ end 1))
                        (begin
                          (when (= end at) (unexpected!))
                          (let* ((raw   (substring text at end))
                                 (value (number-of raw)))
                            (set! i end)
                            (cond ((not value) (fault-at! at (string-append "'" raw "' is no integer")))
                                  ((out-of-range? value) (fault-at! at (out-of-range-message value)))
                                  ((not (exact-integer? (car value)))
                                   (fault-at! at (string-append "'" raw "' is a float; an expression computes with integers only")))
                                  (else (car value)))))))))))
            (define (term)
              (let loop ((value (factor)))
                (blank!)
                (if (and (< i n) (char=? (string-ref text i) #\*))
                    (let ((at i)) (set! i (+ i 1)) (loop (checked at (* value (factor)))))
                    value)))
            (define (expression)
              (let loop ((value (term)))
                (blank!)
                (if (and (< i n) (memv (string-ref text i) '(#\+ #\-)))
                    (let ((at i) (sign (string-ref text i)))
                      (set! i (+ i 1))
                      (let ((right (term)))
                        (loop (checked at (if (char=? sign #\+) (+ value right) (- value right))))))
                    value)))
            (blank!)
            (when (>= i n) (fault-at! i "an expression is empty"))
            (let ((value (expression)))
              (blank!)
              (when (< i n) (unexpected!))
              `(scalar ,start ,value)))))))))

;;  -------------------------------------------------------------- the values

(define (interpret raw)
  "RETURN: (value), a one-element list of what the bare text says: 'null for
'null', #t/#f, a number; #f, where the text is no bare
token -- an unquoted string, which this language has not."
  (cond ((string=? raw "null")  (list 'null))
        ((string=? raw "true")  (list #t))
        ((string=? raw "false") (list #f))
        (else (number-of raw))))

(define (number-of raw)
  "RETURN: (number), a one-element list of the number 'raw' spells --
decimal, '0x' hexadecimal, '0b' binary, '0o' octal or '0r' strict roman,
'_' between digits entering no value; an out-of-range, a number no value
holds (intend/61); #f, where it spells none."
  (let* ((signed? (and (> (string-length raw) 0) (memv (string-ref raw 0) '(#\+ #\-))))
         (body    (if signed? (substring raw 1) raw))
         (sign    (if (and signed? (char=? (string-ref raw 0) #\-)) -1 1))
         (prefix  (if (>= (string-length body) 2) (substring body 0 2) "")))
    (cond
     ((member prefix '("0r" "0R"))
      (let ((value (roman (substring body 2))))
        (and value (list (* sign value)))))
     ((assoc prefix '(("0x" . 16) ("0X" . 16) ("0b" . 2) ("0B" . 2) ("0o" . 8) ("0O" . 8)))
      => (lambda (p)
           (let ((digits (without-helper (substring body 2) (cdr p))))
             (and digits
                  (let ((pattern (string->number digits (cdr p))))
                    (cond ((>= pattern (expt 2 64))
                           (out-of-range (string-append "'" raw "' has more than 64 bits")))
                          ;;  A 64-BIT PATTERN, two's complement.
                          ((> pattern int64-max) (signed raw (* sign (- pattern (expt 2 64)))))
                          (else                  (signed raw (* sign pattern)))))))))
     ((decimal? raw)
      (let ((text (string-delete #\_ raw)))
        (if (string-any (lambda (c) (memv c '(#\. #\e #\E))) text)
            (let ((value (decimal->float text)))
              (if (inf? value)
                  (out-of-range (string-append "'" raw "' lies beyond the range of a float"))
                  (list value)))
            (signed raw (string->number (if (string-prefix? "+" text) (substring text 1) text))))))
     (else #f))))

(define (without-helper text radix)
  "RETURN: string, 'text' with every '_' removed; #f, where it carries no
digit, a character that is no digit of 'radix', or an '_' that separates
nothing (leading, trailing, doubled)."
  (let ((digit-set (case radix ((16) "0123456789abcdefABCDEF") ((2) "01") (else "01234567"))))
    (and (not (string-null? text))
         (not (char=? (string-ref text 0) #\_))
         (not (char=? (string-ref text (- (string-length text) 1)) #\_))
         (not (string-contains text "__"))
         (let ((stripped (string-delete #\_ text)))
           (and (not (string-null? stripped))
                (string-every (lambda (c) (string-index digit-set c)) stripped)
                stripped)))))

(define (digits-end text i)
  "RETURN: exact integer, the index past a run 'D(_?D)*' of decimal digits
beginning at 'i' (an '_' only between two digits); #f where no digit
stands at 'i'."
  (let ((n (string-length text)))
    (define (digit? j) "RETURN: #t where a decimal digit stands at 'j'." (and (< j n) (char<=? #\0 (string-ref text j) #\9)))
    (and (digit? i)
         (let loop ((j (+ i 1)))
           (cond ((digit? j) (loop (+ j 1)))
                 ((and (< j n) (char=? (string-ref text j) #\_) (digit? (+ j 1))) (loop (+ j 2)))
                 (else j))))))

(define (decimal? raw)
  "RETURN: #t where the whole of 'raw' is a decimal number: a sign, digits
with an optional fraction or a fraction alone, an optional exponent --
Python's '_DECIMAL_RE'."
  (let* ((n (string-length raw))
         (i (if (and (> n 0) (memv (string-ref raw 0) '(#\+ #\-))) 1 0))
         (at (lambda (j c) (and (< j n) (char=? (string-ref raw j) c))))
         (mantissa-end
          (cond ((digits-end raw i)
                 => (lambda (j) (if (at j #\.) (or (digits-end raw (+ j 1)) (+ j 1)) j)))
                ((at i #\.) (digits-end raw (+ i 1)))
                (else #f))))
    (and mantissa-end
         (or (= mantissa-end n)
             (and (or (at mantissa-end #\e) (at mantissa-end #\E))
                  (let* ((k (+ mantissa-end 1))
                         (k (if (and (< k n) (memv (string-ref raw k) '(#\+ #\-))) (+ k 1) k)))
                    (eqv? (digits-end raw k) n)))))))

(define (decimal->float text)
  "RETURN: inexact real, the double nearest the decimal 'text' (no '_') --
Python's 'float(text)': 'inf' beyond the largest double, a signed zero
below the smallest; exact arithmetic, so the rounding is correct."
  (let* ((negative? (string-prefix? "-" text))
         (body      (if (memv (string-ref text 0) '(#\+ #\-)) (substring text 1) text))
         (e-index   (string-index body (char-set #\e #\E)))
         (mantissa  (if e-index (substring body 0 e-index) body))
         (exponent  (if e-index
                        (let ((e (substring body (+ e-index 1))))
                          (string->number (if (string-prefix? "+" e) (substring e 1) e)))
                        0))
         (dot       (string-index mantissa #\.))
         (fraction  (if dot (substring mantissa (+ dot 1)) ""))
         (digits    (string-append (if dot (substring mantissa 0 dot) mantissa) fraction))
         (integer   (if (string-null? digits) 0 (string->number digits 10)))
         (e10       (- exponent (string-length fraction)))
         (magnitude (if (zero? integer) 0
                        (+ (string-length (number->string integer)) e10)))
         (value     (cond ((zero? integer) 0.0)
                          ((> magnitude 400) +inf.0)
                          ((< magnitude -400) 0.0)
                          (else (exact->inexact (* integer (expt 10 e10)))))))
    (if negative? (- value) value)))

(define (roman-group text i one five ten)
  "RETURN: list of exact integers, every index where one roman digit group
-- 'one ten', 'one five', or 'five' optional then up to three 'one' --
beginning at 'i' of 'text' can end."
  (let* ((n (string-length text))
         (at (lambda (j c) (and c (< j n) (char=? (string-ref text j) c))))
         (pairs (append (if (and (at i one) (at (+ i 1) ten)) (list (+ i 2)) '())
                        (if (and (at i one) (at (+ i 1) five)) (list (+ i 2)) '())))
         (start (if (at i five) (list i (+ i 1)) (list i))))
    (append pairs
            (append-map (lambda (j)
                          (let loop ((k 0) (result (list j)))
                            (if (and (< k 3) (at (+ j k) one))
                                (loop (+ k 1) (cons (+ j k 1) result))
                                result)))
                        start))))

(define (roman text)
  "RETURN: exact integer, the number the roman numeral 'text' spells; #f,
where it is none in the strict form -- 'IIII' and 'VX' among them."
  (let ((n (string-length text)))
    (and (> n 0)
         (any (lambda (a)
                (any (lambda (b)
                       (any (lambda (c)
                              (any (lambda (d) (= d n))
                                   (roman-group text c #\I #\V #\X)))
                            (roman-group text b #\X #\L #\C)))
                     (roman-group text a #\C #\D #\M)))
              (roman-group text 0 #\M #f #f))
         (let loop ((rest (reverse (string->list text))) (total 0) (previous 0))
           (if (null? rest)
               total
               (let ((value (assv-ref '((#\I . 1) (#\V . 5) (#\X . 10) (#\L . 50)
                                        (#\C . 100) (#\D . 500) (#\M . 1000))
                                      (car rest))))
                 (loop (cdr rest)
                       (if (< value previous) (- total value) (+ total value))
                       (max previous value))))))))

;;  ---------------------------------------------------------- skipping blanks
(define (skip-space! cursor)
  "RETURN: unspecified. Skips blanks and tabs on the current line; a comment
('#', '//') skips the rest of the line."
  (let* ((text (cursor-text cursor))
         (i    (blank-end text (cursor-i-col cursor))))
    (set-cursor-i-col! cursor i)
    (when (and (< i (string-length text))
               (or (char=? (string-ref text i) #\#) (string-prefix? "//" text 0 2 i)))
      (skip-line! cursor))))

(define (skip-blank! cursor)
  "RETURN: unspecified. Skips blanks, tabs, commas, line ends and comments."
  (let loop ()
    (unless (at-end? cursor)
      (let* ((text (cursor-text cursor))
             (n    (string-length text))
             (i    (let skip ((i (cursor-i-col cursor)))
                     (if (and (< i n) (memv (string-ref text i) '(#\space #\tab #\,)))
                         (skip (+ i 1))
                         i))))
        (cond ((>= i n) (skip-line! cursor) (loop))
              (else
               (set-cursor-i-col! cursor i)
               (when (or (char=? (string-ref text i) #\#)
                         (and (char=? (string-ref text i) #\/) (string-prefix? "//" text 0 2 i)))
                 (skip-line! cursor)
                 (loop))))))))

;;  ---------------------------------------------------------------- cleandoc
(define (expand-tabs text)
  "RETURN: string, 'text' with every tab replaced by blanks to the next
column that is a multiple of 8, the column counted from the last line end
-- Python's 'str.expandtabs()'."
  (let loop ((chars (string->list text)) (column 0) (result '()))
    (cond ((null? chars) (list->string (reverse result)))
          ((char=? (car chars) #\tab)
           (let ((k (- 8 (modulo column 8))))
             (loop (cdr chars) (+ column k) (append (make-list k #\space) result))))
          ((memv (car chars) '(#\newline #\return))
           (loop (cdr chars) 0 (cons (car chars) result)))
          (else (loop (cdr chars) (+ column 1) (cons (car chars) result))))))

(define (hwucon-cleandoc doc)
  "RETURN: string, 'doc' as Python's 'inspect.cleandoc' lays it out: tabs
expanded, the first line's leading blanks removed, the indentation common
to the other non-blank lines removed from them, blank lines at both ends
dropped."
  (let* ((lines  (string-split (expand-tabs doc) #\newline))
         (indent (lambda (l) (- (string-length l) (string-length (string-trim l #\space)))))
         (margin (fold (lambda (l m)
                         (if (string-null? (string-trim l #\space)) m
                             (if m (min m (indent l)) (indent l))))
                       #f (cdr lines)))
         (lines  (cons (string-trim (car lines) #\space)
                       (map (lambda (l) (if margin (substring l (min margin (string-length l))) l))
                            (cdr lines))))
         (lines  (drop-while string-null? (reverse (drop-while string-null? (reverse lines))))))
    (string-join lines "\n")))
