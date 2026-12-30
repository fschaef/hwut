-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: HWUCON, the specification language, parsed into the
--          ANNOTATED TREE -- the port of 'python/hwucon.py' (see
--          '../python/README-hwucon.txt'). Every key, value and block
--          carries its file-relative position.
--
--     import Hwucon
--
--     let parsed = parse "a: 1\n" "f.hocon" Nothing
--     ... document parsed, faultList parsed ...
--
--     parsed <- withBinaryFile "rig.conf" ReadMode (\h -> parseStream h "rig.conf" Nothing)
--
-- VARIANTS AND SYMBOL TABLES (README of 'hwut/hwucon/', sections 5 and 16):
--
--     let reading = Reading ["OS.WINDOWS"] [table, symbolTable [("test", Str "a")]] Nothing
--     let parsed  = parse text "f.hocon" (Just reading)
--     ... document parsed, triggered parsed, givens parsed ...
--
-- NOTHING IS REFUSED BUT BY A FAULT: a reading that cannot be is one fault of
-- the kind READING, at no place; bytes that are no text are one fault
-- (README H-84). Then, and where the room for faults is full, the document is
-- empty.
--
-- THE SUBSET: nested objects, lists, numbers in every radix ('_' between
-- digits a visual helper), true and false, null, '#' and '//' comments, ':'
-- before a value (or a brace directly after a key; '=' is refused), a dot in
-- a bare key a path.
-- A STRING VALUE IS WRITTEN IN DOUBLE QUOTES; a text of several lines in
-- triple quotes, laid out as Python's 'inspect.cleandoc' lays it out.
-- 'include', '${...}' and '+=' are refused by name.
--
-- A PURE FUNCTION. 'parse' takes lines and gives the tree AND the faults: it
-- never raises, it accumulates faults and recovers at the next line. Inside,
-- the parser is a small hand-written combinator over the State monad 'P' --
-- the cursor and the faults so far are its state; 'fault' records one,
-- 'skipLine' recovers. Parsec ships with GHC, but its model (consume or
-- fail, one error) is not this parser's (record and go on, many faults, the
-- recovery at the next line): the Python parser's every step, recovery
-- included, is what the 3000-input fuzz holds the port to.
-- _____________________________________________________________________________
module Hwucon
    ( E_ParseFault (..)
    , Position (..)
    , ParseFault (..)
    , Value (..)
    , Node (..)
    , Entry (..)
    , parse
    , parseStream
    , Reading (..)
    , Parsed (..)
    , SymbolTable
    , symbolTable
    , tableObject
    , tableVariants
    , get
    , keys
    , typeName
    , cleandoc
    , asUnsigned64
    ) where

import           Data.Bits           ((.&.))
import           Control.Monad       (unless, when)
import           Control.Monad.State (State, runState, gets, modify)
import           Data.Array          (Array, listArray, (!))
import           Data.Array.Unboxed  (UArray, bounds)
import qualified Data.Array.Unboxed  as U
import           Data.Char           (isAscii, isSpace, isPrint, digitToInt, isAlphaNum, ord, toUpper)
import           Data.List           (find, isInfixOf, isPrefixOf, isSuffixOf, foldl', dropWhileEnd, intercalate, nub, sort, sortOn)
import qualified Data.Map.Strict     as Map
import           Data.Maybe          (fromMaybe, isJust, isNothing, listToMaybe)
import           Data.Ratio          ((%))
import qualified Data.Set            as Set
import           Numeric             (showHex)
import           System.IO           (Handle, hGetChar, hIsEOF, hSetBinaryMode)

-- | What a fault is.
data E_ParseFault = SYNTAX      -- ^ the text does not parse
                  | REFUSED     -- ^ a construct that does not exist here, by name
                  | READING     -- ^ what the text was to be read for cannot be; at no place
    deriving (Eq, Show)

-- | One place in one file; 1-based, as an editor counts.
data Position = Position { line :: Int, column :: Int }
    deriving Eq

instance Show Position where
    show (Position l c) = show l ++ ":" ++ show c

-- | One fault of the parse, where it stands and what it is.
data ParseFault = ParseFault
    { kind     :: E_ParseFault
    , file     :: String
    , position :: Position
    , message  :: String
    }

instance Show ParseFault where
    show f | kind f == READING = file f ++ ": READING: " ++ message f
           | otherwise         = file f ++ ":" ++ show (position f) ++ ": " ++ show (kind f) ++ ": " ++ message f

-- | One line as the parser reads it; 'columnOffset' counts what was removed
--   before 'text' begins.
data SourceLine = SourceLine { text :: String, lineNumber :: Int, columnOffset :: Int }

-- | A scalar: Python's None, bool, int, float or str.
data Value = Null | Bool Bool | Int Integer | Float Double | Str String
    deriving Eq

instance Show Value where
    -- | Python's 'repr' of the value.
    show Null      = "None"
    show (Bool b)  = if b then "True" else "False"
    show (Int n)   = show n
    show (Float x) = floatRepr x
    show (Str s)   = strRepr s

-- TEXT AS PYTHON PRINTS IT, what 'show' of a 'Value' needs of it: the parser
-- stands alone and imports nothing of hwut's support.

-- | RETURN: String, 'x' as Python's 'repr(float)' writes it -- the shortest
--           correctly rounded decimal that reads back to the same double
--           ('shortestDigits'), fixed notation where the decimal point falls
--           in (-4, 16], exponential '1e-05' / '1e+16' else.
floatRepr :: Double -> String
floatRepr x
    | isNaN x                   = "nan"
    | isInfinite x              = if x < 0 then "-inf" else "inf"
    | x == 0                    = if isNegativeZero x then "-0.0" else "0.0"
    | point > -4 && point <= 16 = sign ++ fixed
    | otherwise                 = sign ++ scientific
  where
    sign            = if x < 0 then "-" else ""
    (text, point)   = shortestDigits (abs x)    -- value = 0.<text> * 10^point
    n               = length text
    fixed
        | point <= 0 = "0." ++ replicate (negate point) '0' ++ text
        | point >= n = text ++ replicate (point - n) '0' ++ ".0"
        | otherwise  = take point text ++ "." ++ drop point text
    e               = point - 1
    scientific      = take 1 text ++ (if n > 1 then "." ++ drop 1 text else "")
                      ++ "e" ++ (if e < 0 then "-" else "+") ++ pad2 (show (abs e))
    pad2 s          = if length s < 2 then '0' : s else s

-- | RETURN: (String, Int), the fewest decimal digits 'd' -- and the point
--           'p', the value being 0.d * 10^p -- such that 'd' is 'x' rounded
--           correctly (half to even) to that many digits and reads back as
--           'x'; 'x' is finite and above 0.
--
-- NOT 'floatToDigits': MEASURED against Python's 'repr' on 300000 doubles,
-- 140 differ -- it is shortest, but not always the CORRECTLY ROUNDED one of
-- that length ('245010723912258.13' where Python says '.12'). This is what
-- 'c/hwut_pytext.c' does with '%.*e' and 'strtod': exact, in Rational.
shortestDigits :: Double -> (String, Int)
shortestDigits x = head [ found | p <- [1 .. 17], Just found <- [attempt p] ]
  where
    r   = toRational x
    e10 = exponentOf r
    attempt :: Int -> Maybe (String, Int)
    attempt p =
        let shift      = e10 - p + 1
            m0         = round (r / power shift) :: Integer
            (m, e')    = if m0 >= 10 ^ p then (m0 `div` 10, e10 + 1) else (m0, e10)
            shift'     = e' - p + 1
            candidate  = fromRational (fromInteger m * power shift') :: Double
            text       = dropTrailingZeros (show m)
        in if candidate == x then Just (text, e' + 1) else Nothing
    power k             = if k >= 0 then fromInteger (10 ^ k) else 1 / fromInteger (10 ^ negate k)
    dropTrailingZeros t = case reverse (dropWhile (== '0') (reverse t)) of
                              "" -> "0"
                              u  -> u
    exponentOf q = adjust (floor (logBase 10 (fromRational q :: Double)) :: Int)
      where adjust k | power k > q        = adjust (k - 1)
                     | power (k + 1) <= q = adjust (k + 1)
                     | otherwise          = k

-- | RETURN: Char, the quote Python's repr chooses for a text holding these
--           characters: '"' where it holds a single quote and no double
--           one, '\'' else.
quoteOf :: String -> Char
quoteOf s = if '\'' `elem` s && '"' `notElem` s then '"' else '\''

-- | RETURN: String, the text as Python's 'repr(str)' writes it: the quote
--           it chooses, the backslash, that quote, '\n' '\t' '\r' escaped,
--           what does not print as '\xhh', '\uhhhh' or '\Uhhhhhhhh'.
strRepr :: String -> String
strRepr s = [q] ++ concatMap escape s ++ [q]
  where
    q = quoteOf s
    escape c
        | c == '\\'                = "\\\\"
        | c == q                   = ['\\', q]
        | c == '\n'                = "\\n"
        | c == '\t'                = "\\t"
        | c == '\r'                = "\\r"
        | ord c < 0x20 || c == '\DEL' = hexEscape 'x' 2 (ord c)
        | ord c < 0x7f             = [c]
        | isPrint c                = [c]
        | ord c < 0x100            = hexEscape 'x' 2 (ord c)
        | ord c < 0x10000          = hexEscape 'u' 4 (ord c)
        | otherwise                = hexEscape 'U' 8 (ord c)

-- | RETURN: String, '\<letter>' and 'n' as 'width' lower-case hex digits.
hexEscape :: Char -> Int -> Int -> String
hexEscape letter width n = '\\' : letter : replicate (width - length h) '0' ++ h
  where h = showHex n ""

-- | RETURN: String, the name of the value's Python type.
-- | RETURN: Maybe Integer, the UNSIGNED reading of a 64-bit integer -- its
--           two's complement pattern, -1 reads 18446744073709551615
--           (intend/61 o-6); Nothing where the value is no integer.
asUnsigned64 :: Value -> Maybe Integer
asUnsigned64 (Int n) = Just (n .&. (2 ^ (64 :: Int) - 1))
asUnsigned64 _       = Nothing

-- | EVERY INTEGER IS 64-BIT SIGNED (intend/61): a decimal is a VALUE in the
--   range; hexadecimal, binary and octal are 64-BIT PATTERNS in two's
--   complement (0xFFFF_FFFF_FFFF_FFFF is -1); a float beyond a double is a
--   fault, never Infinity.
int64Min, int64Max :: Integer
int64Min = negate (2 ^ (63 :: Int))
int64Max = 2 ^ (63 :: Int) - 1

rangeText :: String
rangeText = "(" ++ show int64Min ++ " .. " ++ show int64Max ++ ")"

operatorSet, delimiterSet :: String
operatorSet  = "+-*/!%&|^~<>="
delimiterSet = ",:;[]{}()"

-- | RETURN: Bool, the text is not empty and every character is in 'set'.
allIn :: String -> String -> Bool
allIn t set = not (null t) && all (`elem` set) t

-- | RETURN: String, 'text' named as what it is where a key was expected.
whatItIs :: String -> String
whatItIs "$" = "the template sign '$'"
whatItIs t
    | allIn t operatorSet  = "the operator '" ++ t ++ "'"
    | allIn t delimiterSet = "the delimiter '" ++ t ++ "'"
    | otherwise            = "'" ++ t ++ "'"

-- | RETURN: Either String Value, 'n' as an Int where it lies in 64-bit
--           signed; Left the fault's message else.
signed :: String -> Integer -> Either String Value
signed raw n
    | n >= int64Min && n <= int64Max = Right (Int n)
    | otherwise = Left ("'" ++ raw ++ "' lies beyond the 64-bit signed integers " ++ rangeText)

typeName :: Value -> String
typeName Null      = "NoneType"
typeName (Bool _)  = "bool"
typeName (Int _)   = "int"
typeName (Float _) = "float"
typeName (Str _)   = "str"

-- | A node of the tree.
data Node = ScalarNode { value :: Value, nodePosition :: Position }
          | ListNode   { itemList :: [Node], nodePosition :: Position }
          | ObjectNode { entryList :: [Entry], nodePosition :: Position }

-- | One key with its value inside an object.
data Entry = Entry { key :: String, keyPosition :: Position, node :: Node }

-- | RETURN: Maybe Entry, the entry named 'k' of the object; Nothing where
--           there is none, or the node is no object.
get :: String -> Node -> Maybe Entry
get k (ObjectNode entries _) = find ((== k) . key) entries
get _ _                      = Nothing

-- | RETURN: [String], the object's keys in written order.
keys :: Node -> [String]
keys (ObjectNode entries _) = map key entries
keys _                      = []

-- ---------------------------------------------------------------- the cursor

-- | The parser's state: the lines, where it stands, the faults so far.
data PState = PState
    { lineArray :: Array Int (UArray Int Char)
    , infoArray :: Array Int SourceLine
    , lineN     :: Int
    , iLine     :: Int
    , iCol      :: Int
    , foreignLine :: Int            -- the line whose foreign character the entry
                                    -- read has named (H-83); -1, none
    , faultsR   :: [ParseFault]     -- reversed
    , fileName  :: String
    , arena     :: Map.Map Int Builder
                                    -- every object WHILE IT IS READ, by id:
                                    -- a later line describes further members
                                    -- of one that stands (intend/61 o-10)
    , nextId    :: Int
    , scopeR    :: [Seen]           -- what is around, innermost first: where
                                    -- '$"..."', '!{ ... }' and '~[ ... ]' look up
    --  WHAT ONE READING OF A TEXT KNOWS about variants (README section 16).
    , vNames       :: [String]      -- the variants the text is read for
    , vApplyF      :: Bool          -- the second reading: the picks stand
    , vPicks       :: Map.Map Int Pick
                                    -- for every member that a section applying
                                    -- states a value of, the entry of the deepest
    , vApplied     :: Set.Set Int   -- the members whose pick stands
    , vSeen        :: Set.Set String
    , vTriggered   :: Set.Set String
    , vDeclared    :: [String]      -- newest first: by the tables, then by the text
    , vOwnDeclared :: Set.Set String
    , vDeclaredF   :: Bool          -- the text declared its own
    , vDiscard     :: Int           -- > 0: a statement read into nothing
    , vMute        :: Int           -- > 0: a section's text read a second time
    , vGeneralKind :: Map.Map Int Bool
                                    -- what the objects state GENERALLY -- what a
                                    -- variant may adapt (H-73): member path ->
                                    -- True for an object, False for a value
    , vPending     :: [(Int, String, Bool, Position)]
                                    -- every key a section states, newest first:
                                    -- owner's path, key, an object, its place
    , vPaths       :: Map.Map (Int, String) Int
                                    -- AN OBJECT'S PATH IS A NUMBER; a member's
                                    -- name begins with what it is: 'k' a key, 'i'
                                    -- a list's index, 'g' the 'given' block, '@'
                                    -- a section
    , vAround      :: [(String, Bool)]
                                    -- THE SECTIONS AROUND, innermost first: the
                                    -- variant, and whether it applies
    , vSelfValue   :: Maybe (String, Maybe PNode)
                                    -- the general value of the key an entry is
                                    -- read in the place of
    , vTables      :: Int           -- the folded tables read
    , vRowsSeen    :: Set.Set (Int, Int)
                                    -- table and member path of every row read: a
                                    -- row stands once
    }

-- | A FOLDED TABLE (README H-85): its rows. A cell per column, Nothing for a
--   column whose name is a fault: key, and whether it stood in quotes.
--   'rowsFaultF': the head holds a fault, no row is held to its count.
--   'rowsListF': the rows stand in a list, without names.
data Rows = Rows { rowsId :: Int, rowsCells :: [Maybe (String, Bool)], rowsFaultF :: Bool, rowsListF :: Bool }

-- | What the entries of a body ARE -- the rows of a table -- or what ONE entry is:
--   a cell, which begins with its value, its key standing in the table's head.
data Form = NoForm | CellForm String Bool | RowsForm Rows

-- | What a name may be looked up in: an object of the text; the entry of a
--   section read for a key, which names its general value (Nothing: none stands
--   above); a symbol table handed in.
data Seen = InObject Int | General String (Maybe PNode) | Handed Int

-- | A place of the text: line index, column index.
type Place = (Int, Int)

-- | Where the entry of a section that applies stands.
--   'pickCell': the cell it is, 'NoForm' where it is none.
data Pick = Pick { pickPlace :: Place, pickBodyPath :: Int, pickDepth :: Double, pickContext :: [(String, Bool)]
                 , pickCell :: Form }

-- | A section being read -- or an object inside one, which adapts the members of
--   the general object of its name. 'secRecordF': its entries are picked.
data Section = Section
    { secOwnerPath :: Int
    , secBody      :: Int
    , secBodyPath  :: Int
    , secDepth     :: Double
    , secContext   :: [(String, Bool)]
    , secRecordF   :: Bool
    }

-- | Whose sections stand at a place: the object -- Nothing, an object in a
--   section -- and its path.
type Owner = (Maybe Int, Int)

-- | THE SECTIONS OF ONE LEVEL (README H-71), newest first: the variant, the place
--   and path of its body, the section it relates to.
type Level = [(String, (Place, Int, Maybe String))]

type P = State PState

-- | A node while it is read: an object stands in the arena, by id.
data PNode = PScalar Value Position | PList [PNode] Position | PObj Int

-- | An object while it is read: its entries newest first, and the id of its
--   'given { }' block (intend/61 o-7): named below, no entries of it.
data Builder = Builder
    { bPosition :: Position
    , bEntries  :: [(String, Position, PNode)]
    , bPrivate  :: Maybe Int
    }

-- | RETURN: Node, 'n' as the tree holds it: every object of the arena made
--           an ObjectNode of its entries in written order.
finished :: Map.Map Int Builder -> PNode -> Node
finished _ (PScalar v at)  = ScalarNode v at
finished a (PList xs at)   = ListNode (map (finished a) xs) at
finished a (PObj i)        = let b = a Map.! i
                             in ObjectNode [ Entry k kAt (finished a n) | (k, kAt, n) <- reverse (bEntries b) ] (bPosition b)

-- | RETURN: P Int, the id of a new, empty object at 'at'.
newObject :: Position -> P Int
newObject at = do
    i <- gets nextId
    modify (\s -> s { nextId = i + 1, arena = Map.insert i (Builder at [] Nothing) (arena s) })
    return i

-- | RETURN: P Builder, the object 'i'.
builder :: Int -> P Builder
builder i = gets ((Map.! i) . arena)

-- | RETURN: P (); the entry the newest of the object 'i'.
addEntry :: Int -> (String, Position, PNode) -> P ()
addEntry i e = modify (\s -> s { arena = Map.adjust (\b -> b { bEntries = e : bEntries b }) i (arena s) })

-- | RETURN: Maybe PNode, the member 'k' of the object 'b' in the arena 'a':
--           an entry first, then a key of its 'given { }'; Nothing,
--           neither.
memberOf :: Map.Map Int Builder -> Int -> String -> Maybe PNode
memberOf a i k = case own i of
    Just n  -> Just n
    Nothing -> bPrivate (a Map.! i) >>= own
  where own j = case [ n | (k', _, n) <- bEntries (a Map.! j), k' == k ] of
                    (n : _) -> Just n
                    []      -> Nothing

-- | RETURN: P Int, the id of the 'given { }' block of the object 'i',
--           made where none stands.
privateOf :: Int -> Position -> P Int
privateOf i at = do
    b <- builder i
    case bPrivate b of
        Just j  -> return j
        Nothing -> do
            j <- newObject at
            modify (\s -> s { arena = Map.adjust (\b' -> b' { bPrivate = Just j }) i (arena s) })
            return j

-- | RETURN: P a, 'action' run with 'ids' (innermost first) in
--           front of the scope.
withScope :: [Seen] -> P a -> P a
withScope ids action = gets scopeR >>= \outer -> inScope (ids ++ outer) action

-- | RETURN: P a, 'action' run in the scope 'scope'.
inScope :: [Seen] -> P a -> P a
inScope scope action = do
    outer <- gets scopeR
    modify (\s -> s { scopeR = scope })
    r <- action
    modify (\s -> s { scopeR = outer })
    return r

-- | RETURN: P a, 'action' run without a word: its faults are dropped, and what it
--           reads is no general statement.
inSilence :: P a -> P a
inSilence action = do
    loud <- gets faultsR
    modify (\s -> s { vMute = vMute s + 1 })
    r <- action
    modify (\s -> s { vMute = vMute s - 1, faultsR = loud })
    return r

-- | RETURN: P Int, the path of the member 'name' of the object at 'path'.
childPath :: Int -> String -> P Int
childPath path name = do
    paths <- gets vPaths
    case Map.lookup (path, name) paths of
        Just i  -> return i
        Nothing -> do
            let i = Map.size paths + 1
            modify (\s -> s { vPaths = Map.insert (path, name) i paths })
            return i

-- | RETURN: P Place, the cursor's; P (), the cursor at 'place'; P (), it behind
--           the blanks here.
place :: P Place
place = gets (\s -> (iLine s, iCol s))

goTo :: Place -> P ()
goTo (l, c) = modify (\s -> s { iLine = l, iCol = c })

skipBlanks :: P ()
skipBlanks = gets iCol >>= blankEnd >>= \j -> modify (\s -> s { iCol = j })

-- | RETURN: P (UArray Int Char), the current line's text; empty beyond the
--           last line.
currentText :: P (UArray Int Char)
currentText = do
    s <- gets id
    return (if iLine s < lineN s then lineArray s ! iLine s else emptyText)

-- | The text of no line: beyond the last one.
emptyText :: UArray Int Char
emptyText = U.listArray (0, -1) []

-- | RETURN: Int, the number of characters of 'a'.
size :: UArray Int Char -> Int
size a = let (lo, hi) = bounds a in hi - lo + 1

-- | RETURN: P Bool, True where no character remains.
atEnd :: P Bool
atEnd = gets (\s -> iLine s >= lineN s)

-- | RETURN: P (Maybe Char), the character 'ahead' places from here on this
--           line; '\n' at the line's end; Nothing beyond the last line.
peek :: Int -> P (Maybe Char)
peek ahead = do
    endF <- atEnd
    if endF then return Nothing else do
        t <- currentText
        i <- gets ((+ ahead) . iCol)
        return (Just (if i < size t then t U.! i else '\n'))

-- | RETURN: P (); 'n' characters stepped WITHIN the line.
skip :: Int -> P ()
skip n = modify (\s -> s { iCol = iCol s + n })

-- | RETURN: P (); the cursor at the beginning of the next line.
skipLine :: P ()
skipLine = modify (\s -> s { iLine = iLine s + 1, iCol = 0 })

-- | RETURN: P (); what is left of a faulty entry or value stepped over:
--           to the beginning of the next line -- or, where it stands on
--           this line, to the closer of 'closerSet' that closes what was
--           open before the fault, outside a string. A fault in
--           'a { c++: 1 }' so leaves the brace to its object (reported
--           2026-12-20). An entry stops at '}' alone, which a body always
--           takes; a value at ']' too, which its list takes.
-- | RETURN: P (); the rest of a bare value that is no value stepped over --
--           to the ',', the closer, the comment or the line's end that ends
--           what HOCON would read as ONE unquoted string: 'a: xx 1' and the
--           item '[1 zz]' say one fault, not two (2026-12-20).
skipUnquoted :: P ()
skipUnquoted = do
    t <- currentText
    i <- gets iCol
    let n = size t
        str k | k >= n        = k + 1
              | t U.! k == '"'  = k + 1
              | t U.! k == '\\' = str (k + 2)
              | otherwise     = str (k + 1)
        go k depth
            | k >= n = n
            | c == '"' = go (str (k + 1)) depth
            | c == '#' || (c == '/' && k + 1 < n && t U.! (k + 1) == '/') = k
            | c `elem` "{[" = go (k + 1) (depth + 1)
            | c `elem` "}]" = if depth == (0 :: Int) then k else go (k + 1) (depth - 1)
            | c == ',' && depth == 0 = k
            | otherwise = go (k + 1) depth
          where c = t U.! k
    modify (\s -> s { iCol = min (go i 0) n })

skipEntry :: String -> P ()
skipEntry closerSet = do
    t <- currentText
    i <- gets iCol
    let n = size t
        str k | k >= n        = k + 1
              | t U.! k == '"'  = k + 1
              | t U.! k == '\\' = str (k + 2)
              | otherwise     = str (k + 1)
        go k depth
            | k >= n = Nothing
            | c == '"' = go (str (k + 1)) depth
            | c == '#' || (c == '/' && k + 1 < n && t U.! (k + 1) == '/') = Nothing
            | c `elem` "{[" = go (k + 1) (depth + 1)
            | c `elem` "}]" = if depth == (0 :: Int) && c `elem` closerSet then Just k else go (k + 1) (depth - 1)
            | otherwise = go (k + 1) depth
          where c = t U.! k
    case go i 0 of
        Just k  -> modify (\s -> s { iCol = k })
        Nothing -> skipLine

-- | RETURN: P Position, file-relative, of the character at the cursor;
--           beyond the last line, one past the last line's end.
here :: P Position
here = do
    s <- gets id
    return $ if iLine s >= lineN s
        then if lineN s == 0 then Position 1 1
             else let lastLine = infoArray s ! (lineN s - 1)
                  in Position (lineNumber lastLine) (columnOffset lastLine + length (text lastLine) + 1)
        else let current = infoArray s ! iLine s
             in Position (lineNumber current) (columnOffset current + iCol s + 1)

-- | RETURN: P (); the fault recorded.
fault :: E_ParseFault -> Position -> String -> P ()
fault k at m = modify (\s -> s { faultsR = ParseFault k (fileName s) at m : faultsR s })

-- | RETURN: P String, the characters of the current line from 'i' on (none
--           where 'i' is past its end) while 'keep' holds.
spanFrom :: Int -> (Char -> Bool) -> P String
spanFrom i keep = do
    t <- currentText
    return (takeWhile keep [ t U.! j | j <- [i .. size t - 1] ])

-- | RETURN: Bool, True for what Python's '\s' and 'str.isspace' take as blank.
pySpace :: Char -> Bool
pySpace c = isSpace c || (c >= '\x1c' && c <= '\x1f') || c == '\x85'

-- | RETURN: Bool, True for a character a TOKEN may hold: none that binds,
--           opens, closes, separates, or is blank.
tokenChar :: Char -> Bool
tokenChar c = c `notElem` " \t{}[]=,:\"#"      -- A BLANK IS ' ' OR TAB (2026-12-20)
              && not (foreignF c)

-- | A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE OF THEM (README
--   H-83, ruled 2026-12-22): it ends a token and is a fault where it stands. One
--   fixed list, the same in every parser, never 'isSpace'.
foreignRanges :: [(Char, Char)]
foreignRanges =
    [ ('\x0001', '\x0008'), ('\x000B', '\x000C'), ('\x000E', '\x001F'), ('\x007F', '\x00A0'),
      ('\x00AD', '\x00AD'), ('\x061C', '\x061C'), ('\x1680', '\x1680'), ('\x2000', '\x200B'),
      ('\x200E', '\x200F'), ('\x2028', '\x202F'), ('\x205F', '\x2060'), ('\x2066', '\x2069'),
      ('\x3000', '\x3000'), ('\xFEFF', '\xFEFF') ]

-- | RETURN: Bool, 'c' is foreign: no blank, though it looks like one or like
--           nothing.
foreignF :: Char -> Bool
foreignF c = (c < ' ' || c > '~') && any (\(a, b) -> c >= a && c <= b) foreignRanges

-- | RETURN: String, the fault's message for the foreign character 'c'.
foreignText :: Char -> String
foreignText c = "U+" ++ replicate (4 - length code) '0' ++ code
                ++ " cannot stand outside quotes and comments: a blank is a space or a tab"
  where code = map toUpper (showHex (ord c) "")

-- | RETURN: Maybe Int, the index of the first foreign character of 's' that
--           stands in no double quotes, counted from 'k'; Nothing, none does.
foreignIndex :: Int -> String -> Maybe Int
foreignIndex _ "" = Nothing
foreignIndex k (c : rest)
    | foreignF c = Just k
    | c == '"'   = quoted (k + 1) rest
    | otherwise  = foreignIndex (k + 1) rest
  where quoted _ ""              = Nothing
        quoted j ('"' : s)       = foreignIndex (j + 1) s
        quoted j ('\\' : s)      = quoted (j + 2) (drop 1 s)
        quoted j (_ : s)         = quoted (j + 1) s

-- | RETURN: P Int, the first column at or after 'i' that is neither a blank nor
--           foreign.
gapEnd :: Int -> P Int
gapEnd i = do
    t <- currentText
    let go j | j < size t && (t U.! j == ' ' || t U.! j == '\t' || foreignF (t U.! j)) = go (j + 1)
             | otherwise = j
    return (go i)

-- | RETURN: P (); the foreign character at column 'i' of the line is a fault at
--           its own place -- where the entry being read has named none on this
--           line yet (README H-83).
sayForeign :: Int -> P ()
sayForeign i = do
    s <- gets id
    unless (foreignLine s == iLine s) $ do
        t <- currentText
        let current = infoArray s ! iLine s
        when (vMute s == 0) (modify (\s' -> s' { foreignLine = iLine s }))
        fault SYNTAX (Position (lineNumber current) (columnOffset current + i + 1)) (foreignText (t U.! i))

-- | RETURN: P Bool, True where a foreign character stood at the cursor, blanks
--           before it passed over: it is named, and the cursor stands behind it,
--           further ones and the blanks among them. Where none did, the cursor
--           stays.
stepForeign :: P Bool
stepForeign = do
    t <- currentText
    k <- gets iCol >>= blankEnd
    if k < size t && foreignF (t U.! k)
        then do
            sayForeign k
            j <- gapEnd k
            modify (\s -> s { iCol = j })
            return True
        else return False

-- | RETURN: P String, the token from column 'i': the run of 'tokenChar's.
tokenAt :: Int -> P String
tokenAt i = spanFrom i tokenChar

-- ---------------------------------------------------------------- the parse

-- | WHAT A TEXT IS READ FOR (README sections 5 and 16): the variants, without
--   '@', at most one per namespace; the symbol tables handed in, the first looked
--   at first.
--   'faultMax' IS THE ROOM FOR FAULTS: Nothing, every fault is collected; Just
--   n, the reading gives the first n faults and no document where the text
--   has that many.
data Reading = Reading { variantSet :: [String], given :: [SymbolTable], faultMax :: Maybe Int }

-- | What a reading gives: the document and the faults; the variants read for
--   whose section applied, and every variant the text holds a section for, both
--   sorted; the SYMBOL TABLE of the text (README H-75) -- the keys of its
--   outermost 'given { }' block and the variants it declares --, Nothing where it
--   states neither.
data Parsed = Parsed
    { document  :: Node
    , faultList :: [ParseFault]
    , triggered :: [String]
    , seen      :: [String]
    , givens    :: Maybe SymbolTable
    }

-- | Keys a parse may name as keys stated before its text: objects by id, the
--   outermost one's, and the variants declared, in that order.
data SymbolTable = SymbolTable (Map.Map Int Builder) Int [String]

-- | RETURN: SymbolTable of plain values, every node at 1:1.
symbolTable :: [(String, Value)] -> SymbolTable
symbolTable values = SymbolTable (Map.singleton 0 (Builder at (reverse [ (k, at, PScalar v at) | (k, v) <- values ]) Nothing)) 0 []
  where at = Position 1 1

-- | RETURN: Node, the table's keys and values, as an ObjectNode.
tableObject :: SymbolTable -> Node
tableObject (SymbolTable objects root _) = finished objects (PObj root)

-- | RETURN: [String], the variants the table declares: "OS", "OS.WINDOWS".
tableVariants :: SymbolTable -> [String]
tableVariants (SymbolTable _ _ variants) = variants

-- | RETURN: (Map, Int), 'objects' with every id counted on by the size of the
--           arena 'a', beside those of 'a'; and the id 'root' has there.
takenIn :: Map.Map Int Builder -> SymbolTable -> (Map.Map Int Builder, Int)
takenIn a (SymbolTable objects root _) = (Map.union a (Map.fromList [ (i + offset, moved b) | (i, b) <- Map.toList objects ]), root + offset)
  where
    offset = maybe 0 ((+ 1) . fst) (Map.lookupMax a)
    moved b = b { bEntries = [ (k, at, movedNode n) | (k, at, n) <- bEntries b ], bPrivate = (+ offset) <$> bPrivate b }
    movedNode (PObj i)     = PObj (i + offset)
    movedNode (PList xs p) = PList (map movedNode xs) p
    movedNode n            = n

-- | RETURN: Parsed -- the document, an ObjectNode of every entry of the
--           outermost level, possibly empty; every fault found, in order, []
--           on a clean parse; and what came of the reading. 'name' names the
--           file in the faults; nothing is opened by it. The text is read for
--           'reading'; Nothing: for no variant, no symbol table handed in,
--           every fault collected.
--           THE DOCUMENT IS EMPTY where the reading did not reach the text's
--           end: 'reading' names no variant, two of one namespace, or one
--           that neither the text nor a symbol table handed in declares (one
--           fault of the kind READING, at no place); or the room for faults
--           is full. A text that declares nothing reads as it stands,
--           whatever is named.
--
-- 'source' IS THE TEXT (README H-67): characters. A line ends by LF, CR LF or
-- CR. The bytes of a file are read by 'parseStream'.
parse :: String -> String -> Maybe Reading -> Parsed
parse source name maybeReading = inRoom (faultMax reading) (either refused id (parseLines reading (sourceLinesOf source) name))
  where
    reading = fromMaybe (Reading [] [] Nothing) maybeReading
    refused why = nothingRead (ParseFault READING name (Position 0 0) why)

-- | RETURN: IO Parsed, as 'parse': of the bytes 'stream' holds from where it
--           stands to its end -- UTF-8, with or without its mark, or UTF-16
--           behind its mark; it is not closed. BYTES THAT ARE NO TEXT are one
--           fault, and the document is empty (README H-84).
parseStream :: Handle -> String -> Maybe Reading -> IO Parsed
parseStream stream name maybeReading = do
    hSetBinaryMode stream True
    bytes <- readAll
    return $ case decoded (map ord bytes) of
        Right source           -> parse source name maybeReading
        Left (what, before) ->
            let ls = map text (sourceLinesOf before)
            in  nothingRead (ParseFault SYNTAX name (Position (length ls) (length (last ls) + 1)) ("no " ++ what ++ " stands here"))
  where
    readAll = do
        end <- hIsEOF stream
        if end then return [] else do
            c    <- hGetChar stream
            rest <- readAll
            return (c : rest)

-- | RETURN: Right the text the bytes hold, read as their byte order mark says:
--           UTF-16 of either order behind its mark, else UTF-8, its mark
--           dropped; Left (what they are not, the text before the first byte
--           that does not fit).
decoded :: [Int] -> Either (String, String) String
decoded (0xFF : 0xFE : rest)        = utf16 False rest []
decoded (0xFE : 0xFF : rest)        = utf16 True rest []
decoded (0xEF : 0xBB : 0xBF : rest) = utf8 rest []
decoded bytes                       = utf8 bytes []

utf8 :: [Int] -> String -> Either (String, String) String
utf8 [] out = Right (reverse out)
utf8 (b : rest) out
    | b < 0x80           = utf8 rest (toEnum b : out)
    | b .&. 0xE0 == 0xC0 = follow 1 (b .&. 0x1F) 0x80
    | b .&. 0xF0 == 0xE0 = follow 2 (b .&. 0x0F) 0x800
    | b .&. 0xF8 == 0xF0 = follow 3 (b .&. 0x07) 0x10000
    | otherwise          = bad
  where
    bad = Left ("UTF-8", reverse out)
    follow n lead least
        | length tailBytes < n || any (\c -> c .&. 0xC0 /= 0x80) tailBytes = bad
        | code < least || code > 0x10FFFF || (code >= 0xD800 && code <= 0xDFFF) = bad
        | otherwise = utf8 (drop n rest) (toEnum code : out)
      where
        tailBytes = take n rest
        code      = foldl' (\a c -> a * 64 + (c .&. 0x3F)) lead tailBytes

utf16 :: Bool -> [Int] -> String -> Either (String, String) String
utf16 _ [] out = Right (reverse out)
utf16 bigF bytes out = case bytes of
    (a : b : rest)
        | high < 0xD800 || high > 0xDFFF -> utf16 bigF rest (toEnum high : out)
        | high <= 0xDBFF, (c : d : rest') <- rest, let low = unit c d, low >= 0xDC00, low <= 0xDFFF
                                         -> utf16 bigF rest' (toEnum (0x10000 + (high - 0xD800) * 1024 + (low - 0xDC00)) : out)
      where high = unit a b
    _ -> Left ("UTF-16", reverse out)
  where unit a b = if bigF then a * 256 + b else b * 256 + a

-- | RETURN: [SourceLine], the lines of the text, numbered from 1: every line
--           end is one -- CR LF, CR, LF (ruled 2026-12-20).
sourceLinesOf :: String -> [SourceLine]
sourceLinesOf source = [ SourceLine l i 0 | (i, l) <- zip [1 ..] (split source) ]
  where
    split s = case break (\c -> c == '\n' || c == '\r') s of
        (a, [])                 -> [a]
        (a, '\r' : '\n' : rest) -> a : split rest
        (a, _ : rest)           -> a : split rest

-- | RETURN: Parsed, the empty document and the one fault that says why
--           nothing was read.
nothingRead :: ParseFault -> Parsed
nothingRead fault = Parsed (ObjectNode [] (Position 1 1)) [fault] [] [] Nothing

-- | RETURN: Parsed. THE ROOM FOR FAULTS (intend/67 o-17): where 'parsed' holds
--           'room' faults or more, the first 'room' of them and the empty
--           document -- what a reading leaves that stopped at the 'room'-th.
--           HASKELL READS LAZILY TO THE END AND THEN CUTS: the faults are a
--           state threaded through the reading.
inRoom :: Maybe Int -> Parsed -> Parsed
inRoom (Just room) parsed
    | length (take n (faultList parsed)) >= n = parsed { document = ObjectNode [] (Position 1 1), faultList = take n (faultList parsed) }
  where n = max 1 room
inRoom _ parsed = parsed

-- | RETURN: Right Parsed, the lines read for 'reading'; Left why not: it names
--           no variant, two of one namespace, or one that neither the text
--           nor a symbol table handed in declares.
parseLines :: Reading -> [SourceLine] -> String -> Either String Parsed
parseLines reading sourceLines0 name = do
    checkNames [] names
    let (firstRoot, first) = readFor start
        known   = reverse (vDeclared first)
        --  A VARIANT ADAPTS WHAT STANDS (H-73): an entry picked for a key that the
        --  object does not state as a value is a fault, and applies nowhere.
        picks   = Map.filterWithKey (\path _ -> Map.lookup path (vGeneralKind first) == Just False) (vPicks first)
        --  TWO READINGS (README H-73): the first finds where the sections that
        --  apply stand; where none does, it is the answer. The second puts each
        --  section's entry where the general one stands, so that every relation
        --  below it reads the variant's value.
        (root, final)
            | Map.null picks = (firstRoot, first)
            | otherwise      = readFor start { vApplyF = True, vPicks = picks, vPaths = vPaths first }
        own     = bPrivate (arena final Map.! root)
    case filter (`notElem` known) names of
        (lacking : _) | not (null known) ->
            Left ("'" ++ lacking ++ "' is not declared by the text or a symbol table handed in; declared: "
                  ++ intercalate ", " [ '@' : v | v <- known, '.' `elem` v ])
        _ -> return ()
    return Parsed
        { document  = finished (arena final) (PObj root)
        , faultList = reverse (faultsR final)
        , triggered = Set.toList (vTriggered first)
        , seen      = Set.toList (vSeen first)
        , givens    = case own of
            Just i  -> Just (SymbolTable (arena final) i known)
            Nothing | null known -> Nothing
                    | otherwise  -> Just (SymbolTable (Map.singleton 0 (Builder (bPosition (arena final Map.! root)) [] Nothing)) 0 known)
        }
  where
    names = nub (sort (variantSet reading))
    checkNames _ [] = Right ()
    checkNames before (x : rest)
        | namespaceOf x == x || variantPath x /= x =
            Left ("'" ++ x ++ "' names no variant: a variant is '<NAMESPACE>.<NAME>', without '@'")
        | (other : _) <- [ o | o <- before, namespaceOf o == namespaceOf x ] =
            Left ("'" ++ other ++ "' and '" ++ x ++ "' lie in one namespace, '" ++ namespaceOf x
                  ++ "': a reading selects one variant of a namespace")
        | otherwise = checkNames (x : before) rest
    --  A BYTE ORDER MARK before the first line's text is no part of it
    --  (python hwucon, ruled 2026-12-20).
    sourceLines = case sourceLines0 of
        (l : ls) | take 1 (text l) == "\xFEFF" -> l { text = drop 1 (text l) } : ls
        ls                                      -> ls
    n = length sourceLines
    (tables, handed) = foldl' (\(a, roots) table -> let (a', root) = takenIn a table in (a', roots ++ [root]))
                              (Map.empty, []) (given reading)
    start = PState
        { lineArray = listArray (0, n - 1) [ U.listArray (0, length (text l) - 1) (text l) | l <- sourceLines ]
        , infoArray = listArray (0, n - 1) sourceLines
        , lineN = n, iLine = 0, iCol = 0, foreignLine = -1, faultsR = [], fileName = name
        , arena = tables, nextId = maybe 0 ((+ 1) . fst) (Map.lookupMax tables)
        , scopeR = [ Handed i | i <- handed, let b = tables Map.! i
                              , not (null (bEntries b)) || isJust (bPrivate b) ]   -- else a declaration of variants alone
        , vNames = names, vApplyF = False, vPicks = Map.empty, vApplied = Set.empty, vSeen = Set.empty, vTriggered = Set.empty
        , vDeclared = reverse (nub (concatMap tableVariants (given reading))), vOwnDeclared = Set.empty, vDeclaredF = False
        , vDiscard = 0, vMute = 0, vGeneralKind = Map.empty, vPending = [], vPaths = Map.empty, vAround = [], vSelfValue = Nothing
        , vTables = 0, vRowsSeen = Set.empty }
    readFor = runState (parseBody Nothing 0 <* checkAdapted)

-- | RETURN: P Int, the id of a new object of the entries up to 'terminator'
--           ('}', or Nothing for the end of the text), named by 'path' from the
--           document; its position is where its first entry may begin.
parseBody :: Maybe Char -> Int -> P Int
parseBody terminator path = here >>= newObject >>= \i -> parseBodyInto terminator path i

-- | RETURN: P Int, 'into', holding the entries up to 'terminator' -- a new
--           object, or one that stands: the body then DESCRIBES FURTHER
--           MEMBERS of it (intend/61 o-10, ruled 2026-12-19).
parseBodyInto :: Maybe Char -> Int -> Int -> P Int
parseBodyInto terminator path into = parseBodyOf terminator path into (Just into, path) Nothing

-- | RETURN: P Int, as 'parseBodyInto', where 'owner' says whose sections stand
--           here, and 'section' the section the body is of.
parseBodyOf :: Maybe Char -> Int -> Int -> Owner -> Maybe Section -> P Int
parseBodyOf = parseBodyAs NoForm

-- | RETURN: P Int, as 'parseBodyOf', where 'form' says what the entries are: the
--           rows of a folded table, or entries as written.
parseBodyAs :: Form -> Maybe Char -> Int -> Int -> Owner -> Maybe Section -> P Int
parseBodyAs form terminator path into owner section = withScope [InObject into] (loop []) >> return into
  where
    loop level = do
        skipBlank
        foreignSaidF <- stepForeign
        if foreignSaidF then loop level else loopOn level
    loopOn level = do
        endF <- atEnd
        if endF
            then forM_' terminator $ \t -> do
                p <- here
                fault SYNTAX p ("unterminated object: '" ++ [t] ++ "' missing")
            else do
                c <- peek 0
                case c of
                    Just x | Just x == terminator -> skip 1
                    Just '}' -> do
                        p <- here
                        fault SYNTAX p "unmatched '}'"
                        skip 1
                        loop level
                    _ -> do
                        lineBefore <- gets iLine
                        level' <- case (c, section, form) of
                            (Just '@', _, RowsForm rows) -> tableSectionRefused rows >> return level
                            (Just '@', _, _)   -> parseSection owner path level
                            (_, Nothing, _)    -> parseEntryAs form into path Nothing owner >> return level
                            (_, Just inner, _) -> sectionEntryAs form inner path owner >> return level
                        moved <- gets (\s -> iCol s == 0 && iLine s > lineBefore)
                        endF' <- atEnd
                        unless (moved || endF') $ do
                            --  A '}' BEHIND A VALUE is no separator's business: it
                            --  closes this object, or the body says "unmatched '}'".
                            found <- restOfLineFree (Just '}')
                            foreignSaidF <- stepForeign
                            if foreignSaidF
                                then restOfLineFree (Just '}') >>= \rest -> forM_' rest (const (skipEntry "}"))
                                else forM_' found $ \x -> separatorFault "a value" x >> skipEntry "}"
                            modify (\s -> if vMute s == 0 then s { foreignLine = -1 } else s)
                        loop level'

-- | RETURN: P (), one entry of 'section' read into its body, and its key noted, to
--           be checked against what the object states ('checkAdapted'). ITS FAULTS
--           ARE SAID HERE, in every reading. In the first, a value of a section
--           that applies is PICKED for its key where no deeper section picks one.
--           'form': what the entry is -- a cell, a row of a table, none of both.
sectionEntryAs :: Form -> Section -> Int -> Owner -> P ()
sectionEntryAs form section path owner = do
    begin  <- place
    at     <- here
    bareF0 <- (/= Just '"') <$> peek 0
    muteF  <- gets ((> 0) . vMute)
    before <- bEntries <$> builder (secBody section)
    peeked <- case form of
        CellForm k quotedF -> (\c -> Just (k, c == Just '{', not quotedF)) <$> peek 0
        RowsForm _         -> fmap (\(k, _) -> (k, True, bareF0)) <$> peekedKey False
        NoForm             -> fmap (\(k, objectF) -> (k, objectF, bareF0)) <$> peekedKey False
    forM_' peeked $ \(k, objectF0, bareF) ->
        --  ONE MISTAKE, ONE FAULT: a key stated twice in the section, a path
        --  ('a.b') or 'given' -- refused as written -- is not checked too.
        unless (muteF || any (\(k', _, _) -> k' == k) before || (bareF && ('.' `elem` k || k == "given"))) $ do
            objectF <- case form of
                NoForm -> maybe objectF0 snd <$> peekedKey True
                _      -> return objectF0
            modify (\s -> s { vPending = (secOwnerPath section, k, objectF, at) : vPending s })
    parseEntryAs form (secBody section) path (Just section) owner
    entries <- bEntries <$> builder (secBody section)
    case entries of
        ((k, _, stated) : _) | secRecordF section && length entries > length before && not (objectNode stated) -> do
            member <- childPath (secOwnerPath section) ('k' : k)
            modify (\s -> s { vPicks = Map.insertWith (\new old -> if pickDepth old < pickDepth new then new else old) member
                                           (Pick begin (secBodyPath section) (secDepth section) (secContext section)
                                                 (case form of { CellForm _ _ -> form; _ -> NoForm })) (vPicks s) })
        _ -> return ()

-- | RETURN: Bool, 'n' is an object.
objectNode :: PNode -> Bool
objectNode (PObj _) = True
objectNode _        = False

-- | RETURN: P (Maybe (String, Bool)), the key that begins at the cursor, and
--           whether its entry holds an object ('k { }', 'k: { }'); Nothing, no key
--           begins there. The cursor stays, no fault is said. 'headF': the columns
--           of a table behind the key are passed over.
peekedKey :: Bool -> P (Maybe (String, Bool))
peekedKey headF = do
    begin <- place
    found <- inSilence parseKey
    behind <- gets iCol >>= blankEnd
    skipGap
    c0 <- peek 0
    --  A key that a foreign character parts from no binder is none: the entry says
    --  that alone (H-83).
    lostF <- gets (\s -> iCol s /= behind && c0 /= Just ':' && c0 /= Just '{')
    when (headF && isJust found && not lostF && c0 == Just '[') $ do
        loud   <- gets faultsR
        tables <- gets vTables
        _ <- parseHead ""
        modify (\s -> s { faultsR = loud, vTables = tables })
    c <- peek 0
    when (c == Just ':') (skip 1 >> skipGap)
    objectF <- (== Just '{') <$> peek 0
    goTo begin
    return (if lostF then Nothing else fmap (\k -> (k, objectF)) found)
  where skipGap = gets iCol >>= gapEnd >>= \j -> modify (\s -> s { iCol = j })

-- | RETURN: P (). A VARIANT ADAPTS WHAT STANDS (ruled 2026-12-21, README H-73):
--           every key a section states must be stated by its object generally, an
--           object as an object and a value as a value; a fault each, else -- the
--           same in every reading.
checkAdapted :: P ()
checkAdapted = gets vPending >>= go Set.empty . sortOn (\(_, _, _, p) -> (line p, column p)) . reverse
  where
    go _ [] = return ()
    go refused ((path, k, objectF, at) : rest) = do       -- refused: no second fault below it
        member <- childPath path ('k' : k)
        kindOf <- gets (Map.lookup member . vGeneralKind)
        let underF = Set.member path refused
            say    = unless underF . fault SYNTAX at
        case (kindOf, objectF) of
            (Nothing, _)        -> say ("'" ++ k ++ "': the object states no '" ++ k ++ "'; a variant adapts what stands")
            (Just True, False)  -> say ("'" ++ k ++ "' is an object; a variant adapts its members: '" ++ k ++ " { ... }'")
            (Just False, True)  -> say ("'" ++ k ++ "' is a value, not an object; a variant replaces it as a value")
            _                   -> return ()
        go (if objectF && (underF || kindOf /= Just True) then Set.insert member refused else refused) rest

-- | RETURN: P (), 'action' run on the value, where there is one.
forM_' :: Maybe a -> (a -> P ()) -> P ()
forM_' Nothing  _      = return ()
forM_' (Just x) action = action x

-- | RETURN: P (Maybe String), Nothing where what follows a value on its line
--           is a ',', the line's end, a comment, or 'closer'; else what
--           stands there. A BLANK NEVER SEPARATES (intend/61 o-10, ruled
--           2026-12-19).
restOfLineFree :: Maybe Char -> P (Maybe String)
restOfLineFree closer = do
    t <- currentText
    k <- gets iCol >>= blankEnd
    let n = size t
    return $ if k >= n || t U.! k `elem` "#," || (t U.! k == '/' && k + 1 < n && t U.! (k + 1) == '/')
                    || Just (t U.! k) == closer
             then Nothing else Just [t U.! k]

-- | RETURN: P (); "after <what> stands ',' or the line's end, not ..."
--           recorded where the stray text begins.
separatorFault :: String -> String -> P ()
separatorFault what found = do
    p <- here
    i <- gets iCol
    k <- blankEnd i
    fault SYNTAX p { column = column p + k - i }
          ("after " ++ what ++ " stands ',' or the line's end, not " ++ whatItIs found)

-- | RETURN: Bool, True for a character that ends a bare key -- A BARE KEY
--           FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10, ruled
--           2026-12-19); a blank INSIDE it is part of the key.
keyStop :: Char -> Bool
keyStop c = c `elem` "$\"{}[]:=,+#`^?!@*&\\"

-- | RETURN: String, the bare key 'cs' begins with: up to the first stop
--           character, a foreign one, a '//' or the end, blanks at its end
--           dropped.
bareKey :: String -> String
bareKey = dropWhileEnd (`elem` " \t") . go
  where go ('/' : '/' : _)          = []
        go (c : r) | not (keyStop c || foreignF c) = c : go r
        go _                        = []

-- | RETURN: P (), one 'key: value' pair -- or the declaration 'variants [ ... ]'
--           -- read into the object 'into', whose path is 'path'; a fault
--           recovers at the next line. 'section' is the one the entry stands in
--           directly, 'owner' whose sections stand here.
--           'form' says what the entry is: A CELL of a folded table -- its key
--           stands in the table's head, its value here; all else about it is an
--           entry's affair (README H-86) -- a row of one, or an entry as written.
parseEntryAs :: Form -> Int -> Int -> Maybe Section -> Owner -> P ()
parseEntryAs form@(CellForm k quotedF) into path section owner = do
    begin <- place
    keyAt <- here
    entryPath form Nothing into k keyAt quotedF path section owner begin
parseEntryAs form into path section owner = do
    begin   <- place
    keyAt   <- here
    quotedF <- (== Just '"') <$> peek 0
    keyCol  <- gets iCol
    found   <- parseKey
    case found of
        Nothing -> skipEntry "}"
        Just "include" | not quotedF -> do
            --  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
            fault REFUSED keyAt "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: \"include\""
            skipEntry "}"
        Just k -> do
            --  Blanks only: a comment between a key and its binder leaves
            --  the key without one. A FOREIGN CHARACTER IS NAMED AND STEPPED
            --  OVER: where the binder stands behind it, the entry is read on
            --  (README H-83).
            skipBlanks
            foreignSaidF <- stepForeign
            c            <- peek 0
            if foreignSaidF && c /= Just ':' && c /= Just '{' && not (c == Just '[' && (quotedF || k /= "given"))
                then skipEntry "}"
                else bound begin keyAt quotedF keyCol k
  where
    strip = dropWhileEnd (`elem` " \t") . dropWhile (`elem` " \t")
    bound begin keyAt quotedF keyCol key' = case key' of
        "variants" | not quotedF -> do
            topF <- gets (\s -> null (vAround s) && vDiscard s == 0)
            declaration keyAt (topF && path == 0 && isNothing section)
        k -> do
            c <- peek 0
            let go rows = entryPath form rows into k keyAt quotedF path section owner begin
            case form of
                --  A ROW OF A TABLE is written '<name>: [ ... ]'.
                RowsForm _
                    | c == Just ':' -> binder k keyCol $ do
                        c' <- peek 0
                        if c' == Just '[' then go Nothing else do
                            p <- here
                            fault SYNTAX p "a row of a table is written '[ ... ]', a cell per column"
                            skipBlock "}"
                    | otherwise -> do
                        p <- here
                        fault SYNTAX p ("a row of a table is written '" ++ (if quotedF then "\"" ++ k ++ "\"" else k) ++ ": [ ... ]'")
                        skipBlock "}"
                --  THE COLUMNS OF A FOLDED TABLE behind the key (README H-85).
                _ | c == Just '[' && (quotedF || k /= "given") -> do
                        found <- parseHead k
                        case found of
                            Nothing   -> skipEntry "}"
                            Just rows -> binder k keyCol (go (Just rows))
                  | otherwise -> binder k keyCol (go Nothing)
    --  THE BINDER behind the key 'k', then 'bound': what reads its value.
    binder k keyCol bound' = do
            c  <- peek 0
            c1 <- peek 1
            p  <- here
            case c of
                Just ':' -> do
                    skip 1
                    foreignSaidF <- stepForeign
                    t <- currentText
                    j <- gets iCol >>= blankEnd
                    let n = size t
                    if j >= n || t U.! j `elem` "#,}]" || (t U.! j == '/' && j + 1 < n && t U.! (j + 1) == '/')
                        then do
                            --  A BINDER WITH NO VALUE (intend/61 o-10).
                            unless foreignSaidF $
                                here >>= \q -> fault SYNTAX q "a value is missing after ':'; nothing is written 'null'"
                            if j < n && t U.! j `elem` ",}]" then modify (\s -> s { iCol = j }) else skipEntry "}"
                        else skipSpace >> bound'
                Just '{' -> bound' 
                Just '+' | c1 == Just '=' -> fault REFUSED p "'+=' does not exist here" >> skipEntry "}"
                --  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
                Just '=' -> fault REFUSED p "'=' does not exist here: a key is bound with ':'" >> skipEntry "}"
                Just x | keyStop x && x `notElem` ",}]#" -> do
                    rest <- spanFrom keyCol (const True)
                    let written = strip (takeWhile (`notElem` ":{=") rest)
                    fault SYNTAX p ("'" ++ [x] ++ "' cannot stand in a bare key: a key with it carries quotes: \""
                                    ++ written ++ "\"")
                    skipEntry "}"
                _ -> do
                    fault SYNTAX p ("expected ':' or '{' after key '" ++ k ++ "'")
                    skipEntry "}"

-- | RETURN: P (), the member the key states read into 'into' -- A DOT IN A
--           BARE KEY IS A PATH, as in HOCON (intend/61 o-10); a key in
--           quotes is one key, dots and all. The entry began at 'begin'.
--           'form': what the entry is; 'rows': those of the table it opens.
entryPath :: Form -> Maybe Rows -> Int -> String -> Position -> Bool -> Int -> Maybe Section -> Owner -> Place -> P ()
entryPath form rows into k keyAt quotedF path0 section owner begin
    | any null path = do
        fault SYNTAX keyAt ("'" ++ k ++ "' is no path: a name is missing beside a dot")
        skipEntry "}"
    | isJust section && (length path > 1 || (k == "given" && not quotedF)) = do
        --  A SECTION ADAPTS ITS OBJECT MEMBER BY MEMBER, an object in it the
        --  members of the object of that name: written as the object is.
        fault SYNTAX keyAt $ if length path == 1 then "'given' stands in no variant section"
            else "a variant section states keys as its object does, not '" ++ k ++ "': '" ++ intercalate " { " path
                 ++ ": ... }'" ++ concat (replicate (length path - 2) " }")
        skipEntry "}"
    | otherwise = do
        generalF <- gets (\s -> isNothing section && vMute s == 0)
        applyF   <- gets (\s -> isNothing section && vApplyF s && vDiscard s == 0)
        scope    <- gets scopeR
        walk generalF applyF scope into path [] path0 []
  where
    path = if quotedF || '.' `notElem` k then [k] else splitDots k
    walk _ _ _ _ [] _ _ _ = return ()
    walk generalF applyF scope b (name : rest) inner at followed = do
        let givenF = name == "given" && not quotedF
        member <- childPath at (if givenF then "g" else 'k' : name)
        when (generalF && not givenF && not (null rest)) (generalKind member True)
        pick <- gets (Map.lookup member . vPicks)
        case pick of
            Just picked | applyF && not givenF ->
                overridden form picked member begin path0 b at (map InObject inner ++ scope) (reverse (name : followed))
            _ | null rest -> withScope (map InObject inner)
                                       (finalMember form rows b name k keyAt quotedF member section owner generalF)
              | otherwise -> do
                child <- memberObject b name
                case child of
                    Just c  -> walk generalF applyF scope c rest (c : inner) member (name : followed)
                    Nothing -> skipEntry "}"
    memberObject b name
        | name == "given" && not quotedF = Just <$> privateOf b keyAt
        | otherwise = do
            entries <- bEntries <$> builder b
            case [ n | (k', _, n) <- entries, k' == name ] of
                [] -> do
                    c <- newObject keyAt
                    addEntry b (name, keyAt, PObj c)
                    return (Just c)
                (PObj c : _) -> return (Just c)
                (n : _) -> do
                    a <- gets arena
                    fault SYNTAX keyAt ("'" ++ name ++ "' holds " ++ kindText a n ++ "; '" ++ k
                                        ++ "' cannot describe a member of it")
                    return Nothing

-- | RETURN: [String], 'k' cut at every dot.
splitDots :: String -> [String]
splitDots k = case break (== '.') k of
    (a, [])      -> [a]
    (a, _ : r)   -> a : splitDots r

-- | RETURN: P (); what an object states generally at 'member' is noted.
generalKind :: Int -> Bool -> P ()
generalKind member objectF = modify (\s -> s { vGeneralKind = Map.insert member objectF (vGeneralKind s) })

-- | RETURN: P (), the member 'name' of the object 'b', whose path is 'member',
--           read: the 'given' block, an object of a section, further members of
--           an object that stands, or a value.
finalMember :: Form -> Maybe Rows -> Int -> String -> String -> Position -> Bool -> Int -> Maybe Section -> Owner -> Bool -> P ()
finalMember form rows b name k keyAt quotedF member section owner generalF
    | name == "given" && not quotedF = do
        --  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
        --  expressions below, part of no result.
        c <- peek 0
        if c == Just '{'
            then do
                own <- privateOf b keyAt
                skip 1
                _ <- parseBodyInto (Just '}') member own
                return ()
            else do
                _ <- parseValue False 0
                fault SYNTAX keyAt ("'given' holds the keys that templates and expressions "
                                    ++ "name; it is written 'given { ... }'")
    | otherwise = do
        self     <- traverse (const (General name <$> generalValue name owner)) section
        when (isJust section) (modify (\s -> s { vSelfValue = Nothing }))
        standing <- statedValue name b
        braceF0  <- (== Just '{') <$> peek 0
        twiceF   <- rowStated form member
        let stands   = case standing of { Just (PObj o) -> Just o; _ -> Nothing }
            row'     = case form of { RowsForm x -> Just x; _ -> Nothing }
            cellF    = case form of { CellForm _ _ -> True; _ -> False }
            --  AN OBJECT, HOWEVER IT IS WRITTEN: '{ }', a table of named rows, a row.
            braceF   = braceF0 || isJust row'
            refused  = fault SYNTAX keyAt ("duplicate key '" ++ k ++ "'; the first stands, this one is refused")
            enter v
                | isJust standing = refused
                | otherwise       = addEntry b (name, keyAt, v)
            --  THE OBJECT THAT BEGINS AT THE CURSOR, read by the form it is written
            --  in, into 'into'.
            open into owner' section' = case row' of
                Just x  -> readRow x into member owner' section'
                Nothing -> parseBodyAs (maybe NoForm RowsForm rows) (Just '}') member into owner' section' >> return ()
            opened = do
                skip 1
                into <- here >>= newObject
                open into (Just into, member) Nothing
                return (Just (PObj into))
        withScope (maybe [] (: []) self) $ case (section, stands) of
            --  ONE MISTAKE, ONE FAULT: a row stated twice is refused whole.
            _ | twiceF -> refused >> skipBlock "}"
            (Just outer, _) | braceF -> do
                --  AN OBJECT IN A SECTION ADAPTS THE MEMBERS of the general object
                --  of its name (ruled 2026-12-21): read as a section of that object.
                skip 1
                into      <- maybe (newObject keyAt) return stands
                ownerPath <- childPath (secOwnerPath outer) ('k' : name)
                open into (Nothing, ownerPath) (Just outer { secOwnerPath = ownerPath, secBody = into, secBodyPath = member })
                when (isNothing stands) (enter (PObj into))
            (_, Just o) | braceF -> do
                --  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
                when generalF (generalKind member True)
                skip 1
                open o (Just o, member) Nothing
            _ -> do
                when generalF (generalKind member (braceF || isJust stands))
                parsed <- case rows of
                    Just x | not braceF     -> Just <$> rowList x member
                    _ | isJust rows || isJust row' -> opened
                      | otherwise           -> parseValue cellF member
                forM_' parsed $ \v -> when generalF (generalKind member (objectNode v)) >> enter v

-- ------------------------------------------------------------ folded tables

-- | RETURN: P Bool, True where the member at 'member' was read as a row of the
--           table of 'form' before; False, it was not, and is noted -- or the
--           entry is no row, or is read into nothing.
rowStated :: Form -> Int -> P Bool
rowStated (RowsForm rows) member = do
    s <- gets id
    let row = (rowsId rows, member)
    if vDiscard s /= 0 then return False
        else if Set.member row (vRowsSeen s) then return True
        else modify (\s' -> s' { vRowsSeen = Set.insert row (vRowsSeen s') }) >> return False
rowStated _ _ = return False

-- | RETURN: P (Maybe Rows), the columns of the folded table 'key', the cursor on
--           the '{' or ':' that opens its rows; Nothing, no table stands here
--           (fault recorded). A column is a key, written as a key. A COLUMN THAT
--           IS NONE is a fault, and the rows are read all the same: one mistake,
--           one fault. Its faults are said only where rows follow: '[ 1, 2 ]'
--           behind a key is a list whose ':' was forgotten.
parseHead :: String -> P (Maybe Rows)
parseHead key = do
    said <- gets faultsR
    modify (\s -> s { faultsR = [] })
    skip 1
    loop said [] []
  where
    refuse said p message = modify (\s -> s { faultsR = said }) >> fault SYNTAX p message >> return Nothing
    loop said cells columns = do
        skipBlank
        foreignSaidF <- stepForeign
        if foreignSaidF then loop said cells columns else loopOn said cells columns
    loopOn said cells columns = do
        endF <- atEnd
        c    <- peek 0
        p    <- here
        case c of
            _ | endF -> refuse said p ("unterminated columns of '" ++ key ++ "': ']' missing")
            Just ']' -> skip 1 >> headEnd said (reverse cells)
            _ -> do
                let quotedF = c == Just '"'
                found <- parseKey
                case found of
                    Nothing   -> skipEntry "]" >> loop said (Nothing : cells) columns
                    Just name -> do
                        afterCell "a column" False
                        let path = if quotedF then [name] else splitDots name
                        case columnRefused name path quotedF columns of
                            Nothing      -> loop said (Just (name, quotedF) : cells) (columns ++ [(name, path)])
                            Just message -> fault SYNTAX p message >> loop said (Nothing : cells) columns
    headEnd said cells = do
        t  <- currentText
        k0 <- gets iCol >>= blankEnd
        modify (\s -> s { iCol = k0 })
        p  <- here
        let n = size t
            at i = if i < n then Just (t U.! i) else Nothing
            blank j | j < n && (t U.! j == ' ' || t U.! j == '\t') = blank (j + 1)
                    | otherwise = j
            k = case at k0 of { Just ':' -> blank (k0 + 1); Just '[' -> n; _ -> k0 }
        case at k of
            Just opener | opener == '{' || opener == '[' -> do
                when (null cells) (fault SYNTAX p "a table has a column")
                found <- gets faultsR
                i     <- gets ((+ 1) . vTables)
                modify (\s -> s { vTables = i, faultsR = found ++ said })
                return (Just (Rows i cells (not (null found)) (opener == '[')))
            _ -> refuse said p ("behind the columns of '" ++ key ++ "' stand its rows, '{' or ': ['; a list is written '"
                                ++ key ++ ": [ ... ]'")

-- | RETURN: Maybe String, why the key 'name', the path 'path', is no column beside
--           'columns' -- name and path each, in the order written; Nothing, it is
--           one.
columnRefused :: String -> [String] -> Bool -> [(String, [String])] -> Maybe String
columnRefused name path quotedF columns
    | not quotedF && take 1 path `elem` [["given"], ["variants"], ["include"]] =
        Just ("'" ++ name ++ "' is no column; a key of that name carries quotes: \"" ++ name ++ "\"")
    | any null path                 = Just ("'" ++ name ++ "' is no path: a name is missing beside a dot")
    | any ((== path) . snd) columns = Just ("column '" ++ name ++ "' stands twice")
    --  THE FIRST COLUMN THAT LEADS THROUGH ITS PATH -- or, where none does, the
    --  one whose path is the shortest beginning of it.
    | ((other, _) : _) <- leading   = same other
    | ((_, other) : _) <- shorter   = same other
    | otherwise                     = Nothing
  where
    leading = [ column | column@(_, p) <- columns, path `isPrefixOf` p ]
    shorter = sortOn fst [ (length p, other) | (other, p) <- columns, p `isPrefixOf` path ]
    same other = Just ("column '" ++ name ++ "' and column '" ++ other ++ "' state the same member")

-- | RETURN: P (); the cursor past what follows a cell -- or a column, a row:
--           'what' -- on its line: a fault where something stands there that is
--           no ',', comment or ']', the junk stepped over. 'braceF': a '}' may
--           stand there, it is its owner's.
afterCell :: String -> Bool -> P ()
afterCell what braceF = do
    found        <- restOfLineFree (Just ']')
    foreignSaidF <- stepForeign
    let free x = isNothing x || (braceF && x == Just "}")
    if foreignSaidF
        then restOfLineFree (Just ']') >>= \rest -> unless (free rest) skipUnquoted
        else unless (free found) $ forM_' found $ \x -> separatorFault what x >> skipBlanks >> skipUnquoted

-- | RETURN: P PNode, the rows of the folded table 'rows' up to ']', an object
--           each. The cursor stands on the '['.
rowList :: Rows -> Int -> P PNode
rowList rows path = do
    at <- here
    skip 1
    loop at []
  where
    loop at items = do
        skipBlank
        foreignSaidF <- stepForeign
        if foreignSaidF then loop at items else loopOn at items
    loopOn at items = do
        endF <- atEnd
        c    <- peek 0
        p    <- here
        let done = return (PList (reverse items) at)
        case c of
            _ | endF -> fault SYNTAX p "unterminated table: ']' missing" >> done
            Just '}' -> fault SYNTAX p "unterminated table: ']' missing before '}'" >> done
            Just ']' -> skip 1 >> done
            Just '@' -> tableSectionRefused rows >> loop at items
            Just '[' -> do
                lineBefore <- gets iLine
                skip 1
                member <- childPath path ('i' : show (length items))
                o      <- here >>= newObject
                readRow rows o member (Just o, member) Nothing
                endF' <- atEnd
                moved <- gets (\s -> iCol s == 0 && iLine s > lineBefore)
                unless (endF' || moved) $ do
                    found <- restOfLineFree (Just ']')
                    t     <- currentText
                    k     <- gets iCol >>= blankEnd
                    case found of
                        Just x | x /= "}" && not (k < size t && foreignF (t U.! k)) ->
                            separatorFault "a row" x >> skipBlanks >> skipUnquoted
                        _ -> return ()
                loop at (PObj o : items)
            _ -> do
                fault SYNTAX p "a row of a table is written '[ ... ]', a cell per column"
                skipBlock "]"
                loop at items

-- | RETURN: P (), the object 'into' with the cells up to ']' as the members the
--           columns name. The cursor stands behind the '['. A CELL IS READ BY
--           'parseEntryAs', its column as the key: only so does a variant reach
--           it (README H-86). 'path', 'owner', 'section': where the row stands,
--           as a body's.
readRow :: Rows -> Int -> Int -> Owner -> Maybe Section -> P ()
readRow rows into path owner section = do
    p    <- here
    line <- gets iLine
    withScope [InObject into] (loop p { column = column p - 1 } 0 (rowsFaultF rows) line)
  where
    cells = rowsCells rows
    --  'n' cells are read; 'faultF': the count is not held against the row;
    --  'line': the line of the cell read last.
    loop begin n faultF line = do
        skipBlank
        foreignSaidF <- stepForeign
        if foreignSaidF then loop begin n faultF line else loopOn begin n faultF line
    ended begin n faultF =
        when (n < length cells && not faultF) $
            fault SYNTAX begin ("the row lacks " ++ intercalate ", " [ "'" ++ k ++ "'" | Just (k, _) <- drop n cells ]
                                ++ "; a cell that holds nothing is written 'null'")
    loopOn begin n faultF line = do
        c <- peek 0
        if c == Just ']' then skip 1 >> ended begin n faultF else do
            endF  <- atEnd
            il    <- gets iLine
            lostF <- if il > line then rowBegins (faultF || n >= length cells) else return False
            if endF || c == Just '}' || lostF
                then do
                    --  THE NEXT ROW, or what holds the table, begins: the ']' is
                    --  missing -- said once, and never where a fault ate it.
                    unless (lostF && faultF && not (rowsFaultF rows)) (fault SYNTAX begin "unterminated row: ']' missing")
                    when lostF (modify (\s -> s { iCol = 0 }))
                else do
                    before  <- place
                    faults0 <- gets (length . faultsR)
                    cell n faultF c
                    after   <- place
                    faults1 <- gets (length . faultsR)
                    if after == before then skip 1
                        else when (faults1 == faults0) (atEnd >>= \e -> unless e (afterCell "a cell" True))
                    faults2 <- gets (length . faultsR)
                    loop begin (n + 1) (faultF || faults2 /= faults0) il
    cell n faultF c = case (c, if n < length cells then cells !! n else Nothing) of
        (Just '@', _) -> tableSectionRefused rows
        (_, Nothing)  -> do
            when (n >= length cells && not faultF) $ do
                p <- here
                fault SYNTAX p ("the row has more cells than the table columns (" ++ show (length cells) ++ ")")
            --  What stands in no column is read into nothing, without a word.
            kept <- gets faultsR
            _    <- parseValue True 0
            modify (\s -> s { faultsR = kept })
        (_, Just (k, quotedF)) -> case section of
            Nothing    -> parseEntryAs (CellForm k quotedF) into path Nothing owner
            Just inner -> sectionEntryAs (CellForm k quotedF) inner path owner

-- | RETURN: P Bool, True where what begins at the cursor is the table's next row
--           and no cell: 'key: [' -- or a bare '[' where 'bareF' says that no
--           cell is due: behind a fault, behind the last column; False, else.
rowBegins :: Bool -> P Bool
rowBegins bareF = do
    c <- peek 0
    case c of
        Just '['  -> return bareF
        Nothing   -> return False
        Just x | x `elem` "\n]}@$!~{" -> return False
        _ -> do
            begin <- place
            found <- inSilence parseKey
            t     <- currentText
            k     <- gets iCol >>= blankEnd
            goTo begin
            let n = size t
                blank i | i < n && (t U.! i == ' ' || t U.! i == '\t') = blank (i + 1)
                        | otherwise = i
                j = blank (k + 1)
            return (isJust found && k < n && t U.! k == ':' && j < n && t U.! j == '[')

-- | RETURN: P (); the cursor past a variant section that stands inside the folded
--           table 'rows': a fault that names the form that adapts it (README
--           H-86).
tableSectionRefused :: Rows -> P ()
tableSectionRefused rows = do
    p     <- here
    i     <- gets iCol
    named <- spanFrom (i + 1) (\c -> (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '.')
    fault SYNTAX p $ if rowsListF rows
        then "a table holds rows only; a variant adapts the list of rows from outside, as a whole: '@" ++ named
             ++ " { <table> [ ... ]: [ ... ] }'"
        else "a table holds rows only; a variant adapts a cell from outside: '@" ++ named
             ++ " { <table> { <row> { <column>: ... } } }'"
    skipBlock "}]"

-- | RETURN: P (); what is left of a faulty entry stepped over as 'skipEntry'
--           steps -- and the '{ }' and '[ ]' it opens, over as many lines as they
--           take, texts and comments passed over.
skipBlock :: String -> P ()
skipBlock closerSet = loop (0 :: Int)
  where
    loop depth = do
        endF <- atEnd
        unless endF $ do
            t <- currentText
            i <- gets iCol
            let n = size t
                str k | k >= n          = k + 1
                      | t U.! k == '"'  = k + 1
                      | t U.! k == '\\' = str (k + 2)
                      | otherwise       = str (k + 1)
                go k d
                    | k >= n = Left d
                    | c == '"' = go (str (k + 1)) d
                    | c == '#' || (c == '/' && k + 1 < n && t U.! (k + 1) == '/') = Left d
                    | c `elem` "{[" = go (k + 1) (d + 1)
                    | c `elem` "}]" = if d == 0 && c `elem` closerSet then Right k else go (k + 1) (d - 1)
                    | c == ',' && d <= 0 = Right k
                    | otherwise = go (k + 1) d
                  where c = t U.! k
            case go i depth of
                Right k         -> modify (\s -> s { iCol = k })
                Left d | d <= 0 -> skipLine
                       | otherwise -> skipLine >> loop d

-- | RETURN: P (Maybe PNode), the value the object 'b' states for 'name'.
statedValue :: String -> Int -> P (Maybe PNode)
statedValue name b = do
    entries <- bEntries <$> builder b
    return (listToMaybe [ n | (k, _, n) <- entries, k == name ])

-- | RETURN: P (Maybe PNode), the value that '{name}' names in the section's entry
--           for 'name' (ruled 2026-12-21): what the object states generally ABOVE
--           the section (H-23) -- or, where the entry is read in the general key's
--           place, the value standing there; Nothing, none.
generalValue :: String -> Owner -> P (Maybe PNode)
generalValue name (owner, _) = do
    held  <- gets vSelfValue
    scope <- gets scopeR
    case held of
        Just (k, v) | k == name -> return v
        --  An object in a section: its general object is the value the enclosing
        --  entry names, the innermost in scope.
        _ -> maybe (return Nothing) (statedValue name) $ case (owner, [ v | General _ v <- scope ]) of
            (Just o, _)                 -> Just o
            (_, Just (PObj o) : _)      -> Just o
            _                           -> Nothing

-- | RETURN: P (). The entry beginning at 'begin' states the member 'member' of the
--           object 'b', at 'path', that a section applying overrides: the
--           statement is read into nothing -- its faults remain faults -- and,
--           where the member is stated the first time, THE ENTRY OF THE DEEPEST
--           SECTION THAT APPLIES IS READ HERE, with the scope of this place,
--           'scope': every relation below sees the variant's value (README H-73).
--           Its faults were said where the section stands; here it is read without
--           a word, '{name}' standing for the general value.
overridden :: Form -> Pick -> Int -> Place -> Int -> Int -> Int -> [Seen] -> [String] -> P ()
overridden form pick member begin entryPlace b path scope followed = do
    goTo begin
    general <- here >>= newObject
    modify (\s -> s { vDiscard = vDiscard s + 1 })
    parseEntryAs form general entryPlace Nothing (Just general, entryPlace)
    modify (\s -> s { vDiscard = vDiscard s - 1 })
    appliedF <- gets (Set.member member . vApplied)
    unless appliedF $ do
        --  THE GENERAL VALUE: the statement just read into nothing holds it,
        --  perhaps down a path.
        let follow (Just (PObj o)) name = statedValue name o
            follow _               _    = return Nothing
        held   <- foldl' (\v name -> v >>= \v' -> follow v' name) (return (Just (PObj general))) followed
        after  <- place
        around <- gets vAround
        modify (\s -> s { vApplied = Set.insert member (vApplied s), vAround = pickContext pick
                        , vSelfValue = Just (last followed, held) })
        goTo (pickPlace pick)
        inScope scope $ inSilence $
            parseEntryAs (pickCell pick) b (pickBodyPath pick)
                         (Just (Section path b (pickBodyPath pick) (pickDepth pick) (pickContext pick) False)) (Just b, path)
        modify (\s -> s { vAround = around, vSelfValue = Nothing })
        goTo after

-- | RETURN: String, the namespace of the variant 'name': what stands before its
--           last dot; all of it, where it has none.
namespaceOf :: String -> String
namespaceOf name = case break (== '.') (reverse name) of
    (_, _ : before) -> reverse before
    _               -> name

-- | RETURN: String, the letters, digits and '_' that begin the text.
variantName :: String -> String
variantName = takeWhile (\c -> isDigitOrLetter c || c == '_')
  where isDigitOrLetter c = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9')

-- | RETURN: String, the names parted by dots that begin the text -- "OS.WINDOWS" of
--           "OS.WINDOWS {"; "" where none does.
variantPath :: String -> String
variantPath t = case (first, drop (length first) t) of
    (_ : _, '.' : rest) | further@(_ : _) <- variantPath rest -> first ++ "." ++ further
    _                                                        -> first
  where first = variantName t

-- | RETURN: P String, the variant named at the cursor, which stands behind its
--           '@'; "" where none is; it is stepped over, and the blanks behind it.
sectionWord :: P String
sectionWord = do
    word <- variantPath <$> (gets iCol >>= \i -> spanFrom i (const True))
    skip (length word)
    skipBlanks
    return word

-- | RETURN: Maybe String, what is wrong with a section for the variant 'word' at
--           this place; Nothing, nothing.
sectionWrong :: String -> Level -> PState -> Maybe String
sectionWrong word level s
    | null word = Just "'@' alone names no variant: a section is '@<NAMESPACE>.<VARIANT> { ... }'"
    | namespace == word = Just (at word ++ " names no variant: a section names a variant with its namespace, "
        ++ case [ at v | v <- declared, ('.' : word) `isSuffixOf` v ] of
               []   -> "'@<NAMESPACE>." ++ word ++ "'"
               full -> intercalate " or " full)
    | word `notElem` declared = Just (at word ++ " is not declared"
        ++ case [ '@' : v | v <- declared, '.' `elem` v, namespaceOf v == namespace ] of
               []      -> ": 'variants [ ... ]' above declares no namespace '" ++ namespace ++ "'"
               sisters -> "; '" ++ namespace ++ "' has " ++ intercalate ", " sisters)
    | not (null level) && namespaceOf first /= namespace =
        Just (at word ++ " stands beside " ++ at first ++ ": the sections of one level select within one namespace")
    | isJust (lookup word level) = Just (at word ++ " stands twice at this level")
    | (outer : _) <- [ o | (o, _) <- vAround s, root o == root word ]
    , not ((outer ++ ".") `isPrefixOf` word) = Just (at word ++ " inside " ++ at outer ++ " can never apply")
    | otherwise = Nothing
  where
    namespace = namespaceOf word
    declared  = reverse (vDeclared s)
    first     = fst (last level)
    root      = takeWhile (/= '.')
    at v      = "'@" ++ v ++ "'"

-- | RETURN: Maybe String, what is wrong with the relation of a section for 'word'
--           to 'base'; Nothing, nothing.
relationWrong :: String -> Level -> String -> Maybe String
relationWrong word level base
    | null base = Just ("'@" ++ word ++ " :' relates to a section: '@" ++ word ++ " : @<NAMESPACE>.<VARIANT> { ... }'")
    | namespaceOf base /= namespaceOf word =
        Just ("'@" ++ base ++ "' lies in another namespace than '@" ++ word ++ "': a variant relates to one of its own namespace")
    | isNothing (lookup base level) =
        Just ("'@" ++ word ++ " : @" ++ base ++ "': no section '@" ++ base
              ++ "' stands above at this level; a variant relates to one stated before it")
    | otherwise = Nothing

-- | RETURN: P Level, the sections of this level with the variant section
--           '@NAMESPACE.NAME { ... }' at the cursor, which is read; its entries
--           belong to 'owner'. It applies where its variant is read for and every
--           section around it applies; every section is read for its faults in
--           every reading (README H-70 .. H-74).
parseSection :: Owner -> Int -> Level -> P Level
parseSection owner path level = do
    at   <- here
    skip 1
    foreignF1 <- stepForeign
    word      <- sectionWord
    foreignF2 <- stepForeign
    c         <- peek 0
    --  A VARIANT RELATION (ruled 2026-12-21): '@OS.MACOS : @OS.BSD { ... }' -- here
    --  MACOS reads as BSD does, and as its own entries say.
    when (c == Just ':') (skip 1 >> skipBlanks)
    foreignF3 <- if c == Just ':' then stepForeign else return False
    baseAt <- here
    named  <- if c /= Just ':' then return Nothing else do
        c' <- peek 0
        Just <$> if c' == Just '@' then skip 1 >> sectionWord else return ""
    foreignF4 <- if c == Just ':' then stepForeign else return False
    braceF <- (== Just '{') <$> peek 0
    if not braceF
        then do
            p <- here
            unless (or [foreignF1, foreignF2, foreignF3, foreignF4]) $
                fault SYNTAX p ("a variant section is written '@" ++ (if null word then "<NAMESPACE>.<VARIANT>" else word) ++ " { ... }'")
            skipEntry "}"
            return level
        else do
            skip 1
            begin <- place
            wrong <- gets (sectionWrong word level)
            forM_' wrong (fault SYNTAX at)
            let faulty = if isJust wrong then Nothing else named >>= relationWrong word level
                base   = if isJust wrong || isJust faulty then Nothing else named
            forM_' faulty (fault SYNTAX baseAt)
            bodyPath <- childPath path ('@' : word)
            around   <- gets vAround
            appliesF <- gets (\s -> isNothing wrong && vDiscard s == 0 && word `elem` vNames s && all snd (take 1 around))
            recordF  <- gets (\s -> appliesF && not (vApplyF s))
            let context = (word, appliesF) : around
                depth   = fromIntegral (length context) :: Double
                level'  = if isJust wrong then level else (word, (begin, bodyPath, base)) : level
                bodyOf i into p d r = parseBodyOf (Just '}') p into owner (Just (Section (snd owner) i p d context r))
                --  THE SECTIONS IT RELATES TO apply here as well, beneath it: read
                --  again in silence, picking, each a step shallower than the one
                --  that names it.
                related _ Nothing = return ()
                related i (Just b) = forM_' (lookup b level) $ \(further, furtherPath, next) -> do
                    goTo further
                    into <- newObject at
                    body <- newObject at
                    _ <- bodyOf body into furtherPath (depth - i / 1000) True
                    related (i + 1) next
            modify (\s -> s { vAround    = context
                            , vSeen      = if isJust wrong then vSeen s else Set.insert word (vSeen s)
                            , vTriggered = if appliesF then Set.insert word (vTriggered s) else vTriggered s })
            when recordF (inSilence (related (1 :: Double) base))
            goTo begin
            body <- newObject at
            _ <- bodyOf body body bodyPath depth recordF
            modify (\s -> s { vAround = around })
            return level'

-- | What a name of a declaration was: the path it declares; refused, or missing --
--   and so is what its '[' holds.
data Named = Named String | Refused

-- | RETURN: P (); 'variants [ ... ]' read at the cursor (behind the key) -- a tree
--           of names, '@' before each namespace -- into the declared variants where
--           it is the text's one declaration at its outermost level ('topF'); read
--           for its faults alone, else (README H-70).
declaration :: Position -> Bool -> P ()
declaration keyAt topF = do
    colon <- peek 0
    when (colon == Just ':') (skip 1 >> skipBlanks >> stepForeign >> return ())
    c         <- peek 0
    declaredF <- gets vDeclaredF
    if c /= Just '['
        then do
            fault SYNTAX keyAt "'variants' declares the variants of a text: 'variants [ @OS [ WINDOWS, LINUX ] ]'"
            skipEntry "}"
        else do
            when (not topF) (fault SYNTAX keyAt "'variants' is declared at the outermost level of a text")
            when (topF && declaredF) (fault SYNTAX keyAt "'variants' is declared once in a text")
            let keepF = topF && not declaredF
            when keepF (modify (\s -> s { vDeclaredF = True }))
            skip 1
            names keepF [Named ""] Nothing Nothing
  where
    --  'open' are THE LISTS OPEN, innermost first: what they declare members of;
    --  'lastName' the name just read; 'bare' a namespace whose '[' has not come yet.
    names keepF open lastName bare = do
        skipBlank
        foreignSaidF <- stepForeign
        if foreignSaidF then names keepF open lastName bare else namesOn keepF open lastName bare
    namesOn keepF open lastName bare = do
        c  <- peek 0
        at <- here
        when (c /= Nothing && c /= Just '[') $ forM_' bare $ \(name, nameAt') ->
            fault SYNTAX nameAt' ("'@" ++ name ++ "' declares no variant: '@" ++ name ++ " [ <NAME>, ... ]'")
        case c of
            Nothing  -> fault SYNTAX at "unterminated declaration: ']' missing"
            Just ']' -> skip 1 >> unless (length open == 1) (names keepF (drop 1 open) Nothing Nothing)
            Just '[' -> do
                skip 1
                when (isNothing lastName) (fault SYNTAX at "'[' follows a name: '<NAME> [ ... ]'")
                names keepF (fromMaybe Refused lastName : open) Nothing Nothing
            _ -> do
                let atF = c == Just '@'
                when atF (skip 1 >> stepForeign >> return ())
                word <- variantName <$> (gets iCol >>= \i -> spanFrom i (const True))
                if null word
                    then do
                        c' <- peek 0
                        fault SYNTAX at (whatItIs (stripped c') ++ " cannot stand in 'variants [ ... ]'")
                        skip 1
                        names keepF open Nothing Nothing
                    else do
                        skip (length word)
                        named <- case take 1 open of
                            [Named prefix]
                                | any (`elem` ['a' .. 'z']) word -> refused at ("'" ++ word ++ "': a variant is written in capitals, digits and '_'")
                                | null prefix && not atF -> refused at ("'" ++ word ++ "': a namespace is written '@" ++ word ++ "'")
                                | null prefix            -> declare keepF at word
                                | atF                    -> refused at ("'@" ++ word ++ "': a member is written without '@'")
                                | otherwise              -> declare keepF at (prefix ++ "." ++ word)
                            _ -> return Refused                  -- inside a list already refused
                        behindName at
                        names keepF open (Just named) $ case (named, open) of
                            (Named _, [_]) -> Just (word, at)
                            _              -> Nothing
    refused at message = fault SYNTAX at message >> return Refused
    declare keepF at path = do
        ownF <- gets (Set.member path . vOwnDeclared)
        when (keepF && ownF) (fault SYNTAX at ("'@" ++ path ++ "' is declared twice"))
        --  A NAME A TABLE HANDED IN DECLARES TOO is the same name: the declarations
        --  meet, they do not collide.
        when (keepF && not ownF) $ modify (\s -> s
            { vOwnDeclared = Set.insert path (vOwnDeclared s)
            , vDeclared    = if path `elem` vDeclared s then vDeclared s else path : vDeclared s })
        return (Named path)
    behindName at = do
        begin <- gets iCol
        skipBlanks
        c  <- peek 0
        c1 <- peek 1
        case c of
            Just x | x `notElem` ",[]#\n" && not (foreignF x) && not (x == '/' && c1 == Just '/') -> do
                fault SYNTAX at ("after a name stands ',', '[', ']' or the line's end, not " ++ whatItIs [x])
                skipUnquoted
            _ -> modify (\s -> s { iCol = begin })

-- | RETURN: P (Maybe String), the key here -- quoted, or HOCON's unquoted
--           text; Nothing where none stands (fault recorded).
parseKey :: P (Maybe String)
parseKey = do
    c  <- peek 0
    c1 <- peek 1
    c2 <- peek 2
    at <- here
    if c == Just '"'
        then if c1 == Just '"' && c2 == Just '"'
            then do
                fault SYNTAX at "a text of several lines is no key: a key stands in one pair of double quotes"
                return Nothing
            else do
                k <- parseQuoted False
                case k of
                    Just "" -> fault SYNTAX at "a key is not empty" >> return Nothing
                    _       -> return k
        else do
            token <- bareKey <$> (gets iCol >>= \i -> spanFrom i (const True))
            if null token || token == "$" || allIn token operatorSet
                then do
                    fault SYNTAX at ("expected a key, found " ++ whatItIs (if null token then stripped c else token))
                    return Nothing
                else skip (length token) >> return (Just token)

-- | RETURN: String, the peeked character as Python's 'peek().strip()': ''
--           for a blank, the line's end, or the end of the text.
stripped :: Maybe Char -> String
stripped (Just c) | not (pySpace c) = [c]
stripped _                          = ""

-- | RETURN: P (Maybe PNode), the value here; Nothing where nothing usable
--           stands (fault recorded). 'inListF': an empty value is a fault,
--           not null -- inside a list there is no key it could belong to.
--           'path' names the value from the document.
parseValue :: Bool -> Int -> P (Maybe PNode)
parseValue inListF path = do
    skipSpace
    at <- here
    c  <- peek 0
    c1 <- peek 1
    c2 <- peek 2
    case c of
        Just '{' -> skip 1 >> Just . PObj <$> parseBody (Just '}') path
        Just '[' -> skip 1 >> Just <$> parseList at path
        Just '~' | c1 == Just '[' -> skip 2 >> parseJoined at path
        Just '$' | c1 == Just '"' -> parseTemplate at
        Just '!' | c1 == Just '{' -> parseDerived at
        Just '!' | c1 == Just '"' -> refusedQuotedExpression at
        Just '"' | c1 == Just '"' && c2 == Just '"' -> fmap (\s -> PScalar (Str s) at) <$> parseTripleQuoted
        Just '"' -> fmap (\s -> PScalar (Str s) at) <$> parseQuoted False
        Just '$' | c1 == Just '{' -> do
            fault REFUSED at "substitutions '${...}' do not exist here: a specification refers to nothing outside its file"
            skipEntry "}]"
            return Nothing
        _ -> parseBare at inListF

-- | RETURN: P PNode, the list of the items up to ']'; a '}' ends it too,
--           the ']' said missing, the brace left to its object.
parseList :: Position -> Int -> P PNode
parseList at path = loop []
  where
    loop items = do
        skipBlank
        foreignSaidF <- stepForeign
        if foreignSaidF then loop items else loopOn items
    loopOn items = do
        endF <- atEnd
        if endF
            then do
                p <- here
                fault SYNTAX p "unterminated list: ']' missing"
                done items
            else do
                c <- peek 0
                case c of
                    Just ']' -> skip 1 >> done items
                    Just ',' -> skip 1 >> loop items
                    Just '}' -> do
                        p <- here
                        fault SYNTAX p "unterminated list: ']' missing before '}'"
                        done items
                    _ -> do
                        before <- gets (\s -> (iLine s, iCol s))
                        item   <- childPath path ('i' : show (length items)) >>= parseValue True
                        after  <- gets (\s -> (iLine s, iCol s))
                        --  NO VALUE AND NOTHING CONSUMED: step over it, or the
                        --  loop never ends.
                        case item of
                            Just x  -> do
                                _ <- itemEndF
                                loop (x : items)
                            Nothing -> when (before == after) (skip 1) >> loop items
    done items = return (PList (reverse items) at)

-- | RETURN: P Bool, True where what follows an item on its line may; False, not:
--           one fault, the junk stepped over to the next ',', closer or line end
--           (python hwucon, 2026-12-20).
itemEndF :: P Bool
itemEndF = do
    endF  <- atEnd
    found <- if endF then return Nothing else restOfLineFree (Just ']')
    foreignSaidF <- if endF then return False else stepForeign
    rest <- if foreignSaidF then restOfLineFree (Just ']') else return Nothing
    case found of
        _ | foreignSaidF  -> when (rest `notElem` [Nothing, Just "}"]) skipUnquoted >> return False
        Just f | f /= "}" -> separatorFault "an item" f >> skipBlanks >> skipUnquoted >> return False
        _                 -> return True

-- | RETURN: P (Maybe PNode), the LIST RELATION '~[ ... ]' (ruled 2026-12-21): the
--           items in the order written, every '{name}' replaced by the items of
--           the LIST the key 'name' holds above this place; Nothing, it is faulty
--           (faults recorded). It joins, and nothing else.
parseJoined :: Position -> Int -> P (Maybe PNode)
parseJoined at path = loop [] False
  where
    loop items faultyF = do
        skipBlank
        foreignSaidF <- stepForeign
        if foreignSaidF then loop items True else loopOn items faultyF
    loopOn items faultyF = do
        c <- peek 0
        p <- here
        case c of
            Nothing  -> fault SYNTAX p "unterminated list: ']' missing" >> return Nothing
            Just '}' -> fault SYNTAX p "unterminated list: ']' missing before '}'" >> return Nothing
            Just ',' -> skip 1 >> loop items faultyF
            Just ']' -> skip 1 >> return (if faultyF then Nothing else Just (PList (reverse items) at))
            Just '{' -> do
                i    <- gets iCol
                t    <- spanFrom 0 (const True)
                look <- lookupP
                a    <- gets arena
                notFound <- notFoundP
                more <- case nameAt t i of
                    Left (next, k, message) -> fault SYNTAX p { column = column p + k - i } message >> modify (\s -> s { iCol = next }) >> return Nothing
                    Right (shown, names, next) -> do
                        modify (\s -> s { iCol = next })
                        case look names of
                            Just (PList xs _) -> return (Just xs)
                            Nothing -> fault SYNTAX p (notFound shown names) >> return Nothing
                            Just n  -> do
                                fault SYNTAX p ("'{" ++ shown ++ "}' holds " ++ kindText a n ++ "; a list relation joins lists only")
                                return Nothing
                okF <- itemEndF
                loop (reverse (fromMaybe [] more) ++ items) (faultyF || isNothing more || not okF)
            _ -> do
                before <- place
                item   <- childPath path ('i' : show (length items)) >>= parseValue True
                after  <- place
                case item of
                    Just x  -> itemEndF >>= \okF -> loop (x : items) (faultyF || not okF)
                    Nothing -> when (before == after) (skip 1) >> loop items True

-- | RETURN: P (Maybe String), the text from three double quotes to the next
--           three, over as many lines as it takes, AS WRITTEN, laid out by
--           'cleandoc'; Nothing where no closing quotes stand (fault
--           recorded at the opening ones).
parseTripleQuoted :: P (Maybe String)
parseTripleQuoted = do
    begin <- here
    skip 3
    let loop pieces = do
            endF <- atEnd
            if endF
                then do
                    fault SYNTAX begin "unterminated triple-quoted string: closing '\"\"\"' missing"
                    return Nothing
                else do
                    i <- gets iCol
                    rest <- spanFrom i (const True)
                    case findTriple rest of
                        Just k  -> do
                            skip (k + 3)
                            return (Just (cleandoc (joinLines (reverse (take k rest : pieces)))))
                        Nothing -> skipLine >> loop (rest : pieces)
    loop []
  where
    findTriple s = go 0 s
      where go k t | "\"\"\"" `isPrefixOf` t = Just k
                   | null t                    = Nothing
                   | otherwise                 = go (k + 1) (tail t)
    joinLines = foldr1' (\a b -> a ++ "\n" ++ b)
    foldr1' _ [] = ""
    foldr1' f xs = foldr1 f xs

-- | RETURN: P (Maybe String), the quoted string here, escapes resolved
--           ('\n' '\t' '\"' '\\'; any other escaped character stands for
--           itself); Nothing where it is unterminated at its line's end
--           (fault recorded at its opening quote).
parseQuoted :: Bool -> P (Maybe String)
parseQuoted referenceF = do
    begin <- here
    t <- currentText
    i0 <- gets ((+ 1) . iCol)
    lineAt <- gets (\s -> infoArray s ! iLine s)
    let n = size t
        at j = t U.! j
        go i acc bad
            | i >= n = Left (i, bad)
            | referenceF && at i == '{' = if i + 1 < n && at (i + 1) == '{'
                then go (i + 2) ('{' : '{' : acc) bad
                else case referenceEnd at n i of
                    Just end -> go (end + 1) (reverse [ at j | j <- [i .. end] ] ++ acc) bad
                    Nothing  -> Left (-1 - i, bad)
            | otherwise = case at i of
                '"'  -> Right (i + 1, reverse acc, bad)
                '\\' | i + 1 >= n -> go (i + 2) acc bad
                     | at (i + 1) `elem` "nt\"\\" -> go (i + 2) (resolve (at (i + 1)) : acc) bad
                     | otherwise -> go (i + 2) acc ((i, at (i + 1)) : bad)
                c    -> go (i + 1) (c : acc) bad
        resolve 'n' = '\n'
        resolve 't' = '\t'
        resolve e   = e
        --  NO ESCAPE: '\q', '\u00e9', 'C:\data' (intend/61 #1).
        report bad = mapM_ (\(i, e) -> fault SYNTAX (Position (lineNumber lineAt) (columnOffset lineAt + i + 1))
                                         ("'\\" ++ [e] ++ "' is no escape; a backslash is written '\\\\'"))
                           (reverse bad)
    case go i0 [] [] of
        Right (end, s, bad) -> do
            report bad
            modify (\st -> st { iCol = end })
            return (if null bad then Just s else Nothing)
        Left (end, bad)
            | end < 0 -> do
                --  NOTHING BEHIND IT CAN BE TOLD from the string any more:
                --  said once, and the line is left.
                report bad
                fault SYNTAX (Position (lineNumber lineAt) (columnOffset lineAt + (-1 - end) + 1))
                      "'{' opens no name: '}' missing; a brace is written '{{'"
                modify (\st -> st { iCol = n })
                return Nothing
            | otherwise -> do
                report bad
                fault SYNTAX begin "unterminated string"
                modify (\st -> st { iCol = end })
                return Nothing

-- | RETURN: P (Maybe PNode), the bare token here as a scalar -- a
--           boolean, a number, a spelling of nothing, or null where the
--           value is empty (a fault inside a list); Nothing where it is none
--           of those (fault recorded): a string carries quotes.
parseBare :: Position -> Bool -> P (Maybe PNode)
parseBare at inListF = do
    i   <- gets iCol
    raw <- tokenAt i
    joined <- if raw /= "+" && raw /= "-" then return Nothing else do
        --  A SIGN STANDING APART from its digits; the two must make ONE
        --  number ('- -1.5e3' does not).
        afterAt <- blankEnd (i + 1)
        after   <- tokenAt afterAt
        case (number after, number (raw ++ after)) of
            (Just _, Just x) | not (null after) -> do
                modify (\s -> s { iCol = afterAt + length after })
                return (Just x)
            _ -> return Nothing
    case joined of
        Just (Left m)  -> fault SYNTAX at m >> return Nothing
        Just (Right x) -> return (Just (PScalar x at))
        Nothing
            | "${" `isPrefixOf` raw -> do
                p <- here
                fault REFUSED p "substitutions '${...}' do not exist here"
                skipEntry "}]"
                return Nothing
            | otherwise -> do
                let cut = cutComment raw
                skip (length cut)
                c <- peek 0
                let _ = inListF
                if null cut
                    then do
                        --  NO VALUE STANDS HERE, in a list or behind a key: an
                        --  empty value is no 'null' (python hwucon, 2026-12-20).
                        fault SYNTAX at ("expected a value, found " ++ whatItIs (maybe "" (: []) c))
                        skipUnquoted
                        return Nothing
                    else case (lookup cut retired, interpret cut) of
                        --  WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10,
                        --  ruled 2026-12-19): 'yes' and 'no' -- the Norway
                        --  problem -- and the other spellings of nothing.
                        (Just w, _) -> do
                            fault SYNTAX at ("'" ++ cut ++ "' is no value here: write " ++ w)
                            skipUnquoted
                            return Nothing
                        (_, Just (Right x)) -> return (Just (PScalar x at))
                        (_, Just (Left m))  -> fault SYNTAX at m >> skipUnquoted >> return Nothing
                        (_, Nothing) -> do
                            --  WHAT HOCON READS AS ONE UNQUOTED STRING is one
                            --  fault, named whole.
                            skipUnquoted
                            t <- currentText
                            e <- gets iCol
                            let run   = [ t U.! k | k <- [i .. e - 1] ]
                                shown = dropWhileEnd (`elem` " \t") run
                            case foreignIndex i run of
                              Just k  -> sayForeign k
                              Nothing -> fault SYNTAX at ("a string is written in double quotes: \"" ++ shown ++ "\"")
                            return Nothing
  where
    retired = [("yes", "true"), ("no", "false"), ("nil", "null"), ("none", "null"), ("nihil", "null")]
    cutComment s = case findSub "//" s of
        Just k  -> take k s
        Nothing -> s
    findSub needle s = go 0 s
      where go k t | needle `isPrefixOf` t = Just k
                   | null t                = Nothing
                   | otherwise             = go (k + 1) (tail t)

-- | RETURN: P Int, the first column at or after 'i' that is no blank.
blankEnd :: Int -> P Int
blankEnd i = do
    t <- currentText
    let go j | j < size t && (t U.! j == ' ' || t U.! j == '\t') = go (j + 1)
             | otherwise = j
    return (go i)

-- | RETURN: P (); blanks and a comment skipped on the current line.
skipSpace :: P ()
skipSpace = do
    i <- gets iCol
    j <- blankEnd i
    modify (\s -> s { iCol = j })
    t <- currentText
    when (j < size t && (t U.! j == '#' || (t U.! j == '/' && j + 1 < size t && t U.! (j + 1) == '/'))) skipLine

-- | RETURN: P (); blanks, line ends, commas and comments skipped.
skipBlank :: P ()
skipBlank = do
    endF <- atEnd
    unless endF $ do
        t <- currentText
        i <- gets iCol
        let n = size t
            go j | j < n && t U.! j `elem` " \t," = go (j + 1)
                 | otherwise = j
            j' = go i
        if j' >= n then skipLine >> skipBlank else do
            modify (\s -> s { iCol = j' })
            let c = t U.! j'
            when (c == '#' || (c == '/' && j' + 1 < n && t U.! (j' + 1) == '/')) (skipLine >> skipBlank)

-- ---------------------------------------------------------------- the values

-- | RETURN: Maybe Value, what the bare text says -- Null for the spellings
--           of nothing, a Bool, a number; Nothing where it is an unquoted
--           string, which this language has not.
interpret :: String -> Maybe (Either String Value)
interpret raw
    | raw == "null"  = Just (Right Null)
    | raw == "true"  = Just (Right (Bool True))
    | raw == "false" = Just (Right (Bool False))
    | otherwise                                   = number raw

-- | RETURN: Maybe (Either String Value), Right the Int or Float the text
--           spells in whatever radix -- '0x' '0b' '0o' '0r' (roman), or
--           decimal -- '_' between digits entering no value; Left the
--           fault's message where no value holds it (intend/61); Nothing
--           where it spells no number.
number :: String -> Maybe (Either String Value)
number raw = case take 2 body of
    p | p `elem` ["0r", "0R"] -> (\v -> Right (Int (sign * v))) <$> roman (drop 2 body)
    p | Just radix <- lookup p radixList -> do
        digits <- withoutHelper (drop 2 body) (digitsOf radix)
        let pattern = foldl' (\acc c -> acc * radix + fromIntegral (digitToInt c)) 0 digits
            top     = 2 ^ (64 :: Int)
        return $ if pattern >= top then Left ("'" ++ raw ++ "' has more than 64 bits")
                 else signed raw (sign * (if pattern > int64Max then pattern - top else pattern))
    _ | decimalF raw -> Just (case decimal (filter (/= '_') raw) of
                                 Float x | isInfinite x -> Left ("'" ++ raw ++ "' lies beyond the range of a float")
                                 Int n                  -> signed raw n
                                 v                      -> Right v)
      | otherwise    -> Nothing
  where
    (sign, body) = case raw of
        ('-' : rest) -> (-1, rest)
        ('+' : rest) -> (1, rest)
        _            -> (1, raw)
    radixList = [("0x", 16), ("0X", 16), ("0b", 2), ("0B", 2), ("0o", 8), ("0O", 8)]
    digitsOf :: Integer -> String
    digitsOf 16 = "0123456789abcdefABCDEF"
    digitsOf 2  = "01"
    digitsOf _  = "01234567"

-- | RETURN: Maybe String, the digits with every '_' removed; Nothing where
--           there is no digit, a character that is no digit of the radix,
--           or an '_' that separates nothing.
withoutHelper :: String -> String -> Maybe String
withoutHelper t digitSet
    | null t || head t == '_' || last t == '_' = Nothing
    | "__" `isInfixOf` t                       = Nothing
    | null s                                   = Nothing
    | any (`notElem` digitSet) s               = Nothing
    | otherwise                                = Just s
  where s = filter (/= '_') t

-- | RETURN: Bool, True where the text is a decimal number: sign, digits
--           with '_' between them, a point, an exponent -- Python's
--           '_DECIMAL_RE', written out.
decimalF :: String -> Bool
decimalF s0 = case mantissa (optionalSign s0) of
    Just rest -> exponentPart rest == Just ""
    Nothing   -> False
  where
    optionalSign (c : cs) | c `elem` "+-" = cs
    optionalSign cs                       = cs
    digitRun (c : cs) | isDigit' c = Just (more cs)
    digitRun _                     = Nothing
    more ('_' : c : cs) | isDigit' c = more cs
    more (c : cs) | isDigit' c       = more cs
    more cs                          = cs
    mantissa s@(c : _) | isDigit' c = do
        rest <- digitRun s
        case rest of
            ('.' : afterPoint) -> Just (maybe afterPoint id (digitRun afterPoint))
            _                  -> Just rest
    mantissa ('.' : s) = digitRun s
    mantissa _         = Nothing
    exponentPart (e : s) | e `elem` "eE" = digitRun (optionalSign s)
    exponentPart s                       = Just s
    isDigit' c = c >= '0' && c <= '9'

-- | RETURN: Value, the decimal text (no '_' left) as Python reads it: a
--           Float where it holds '.', 'e' or 'E' -- correctly rounded, as
--           Python's 'float' -- an Int else.
decimal :: String -> Value
decimal t
    | any (`elem` ".eE") t = Float (applySign (toDouble mantissaDigits (exponent' - fractionN)))
    | otherwise            = Int (signValue * read (dropSign t))
  where
    negativeF  = take 1 t == "-"
    signValue  = if negativeF then -1 else 1
    applySign x = if negativeF then negate x else x
    dropSign s = case s of { (c : cs) | c `elem` "+-" -> cs; _ -> s }
    unsigned   = dropSign t
    (mantissaText, exponentText) = break (`elem` "eE") unsigned
    (whole, fraction) = case break (== '.') mantissaText of
        (w, '.' : f) -> (w, f)
        (w, _)       -> (w, "")
    fractionN      = length fraction
    mantissaDigits = read ('0' : whole ++ fraction) :: Integer
    exponent'      = case exponentText of
        (_ : '-' : ds) -> negate (read ds)
        (_ : '+' : ds) -> read ds
        (_ : ds)       -> read ds
        _              -> 0
    --  BOUNDED: past 10^400 every double is infinity, below 10^-400 zero --
    --  an exponent typed long is no reason to compute a huge power.
    toDouble :: Integer -> Int -> Double
    toDouble 0 _ = 0
    toDouble m e
        | e + digitN > 400    = 1 / 0
        | e + digitN < -400   = 0
        | e >= 0              = fromRational (fromInteger (m * 10 ^ e))
        | otherwise           = fromRational (m % (10 ^ negate e))
      where digitN = length (show m)

-- ----------------------------------------- '$"..."' and '!{ ... }' (intend/61)

-- | RETURN: P ([String] -> Maybe PNode), the value of the key the names
--           'path' stand for, stated ABOVE this place, looked up from the
--           innermost object outwards -- THE FIRST NAME decides where the
--           path begins.
lookupP :: P ([String] -> Maybe PNode)
lookupP = do
    a     <- gets arena
    scope <- gets scopeR
    let follow n []             = Just n
        follow (PObj i) (k : r) = memberOf a i k >>= \n -> follow n r
        follow _ _              = Nothing
        look []         = Nothing
        look path       = search scope path
        search (InObject i : outer) path@(k : r) = maybe (search outer path) (`follow` r) (memberOf a i k)
        search (Handed i : outer)   path@(k : r) = maybe (search outer path) (`follow` r) (memberOf a i k)
        --  In a section's entry '{key}' of its own key: the GENERAL value.
        search (General k v : outer) path        = if path == [k] then v else search outer path
        search _                    _            = Nothing
    return look

-- | RETURN: P (String -> [String] -> String), the fault for a name as written that
--           no key answers, and the path it states -- naming the symbol tables
--           handed in where the parse has any.
notFoundP :: P (String -> [String] -> String)
notFoundP = do
    handedF <- gets (\s -> or [ True | Handed _ <- scopeR s ])
    return (\shown path -> "'{" ++ shown ++ "}': no key '" ++ pathText path ++ "' stands above, in this file"
                           ++ (if handedF then ", nor in the symbol tables handed in" else ""))

-- | RETURN: String, what a node holds, as a fault names it.
kindText :: Map.Map Int Builder -> PNode -> String
kindText _ (PObj _)               = "an object"
kindText _ (PList _ _)            = "a list"
kindText _ (PScalar Null _)       = "nothing"
kindText _ (PScalar (Bool _) _)   = "a boolean"
kindText _ (PScalar (Int _) _)    = "an integer"
kindText _ (PScalar (Float _) _)  = "a float"
kindText _ _                      = "a string"

-- | RETURN: Maybe Int, the index of the '}' that closes the '{' at 'i' of
--           the 'n' characters 'at' gives -- inside the braces a double
--           quote opens a KEY in quotes, which runs to its own closing
--           quote; Nothing, it never closes.
referenceEnd :: (Int -> Char) -> Int -> Int -> Maybe Int
referenceEnd at n i = start (i + 1) >>= close
  where
    start k | k < n && at k == '"' = quoted (k + 1)
            | otherwise            = Just k
    quoted k | k >= n       = Nothing
             | at k == '"'  = Just (k + 1)
             | at k == '\\' = quoted (k + 2)
             | otherwise    = quoted (k + 1)
    close k | k >= n       = Nothing
            | at k == '}'  = Just k
            | at k == '"'  = Nothing
            | otherwise    = close (k + 1)

-- | RETURN: Maybe String, 't' with a string's escapes resolved; Nothing, it
--           holds a backslash that is no escape, or a double quote.
unescaped :: String -> Maybe String
unescaped []              = Just []
unescaped ('"' : _)       = Nothing
unescaped ('\\' : e : r)  = case e of
    'n'  -> ('\n' :) <$> unescaped r
    't'  -> ('\t' :) <$> unescaped r
    '"'  -> ('"' :)  <$> unescaped r
    '\\' -> ('\\' :) <$> unescaped r
    _    -> Nothing
unescaped ['\\']          = Nothing
unescaped (c : r)         = (c :) <$> unescaped r

-- | RETURN: Maybe [String], the keys the name 'shown' states; Nothing, it
--           names no key. A NAME IS A KEY, WRITTEN AS A KEY IS WRITTEN
--           (intend/61, ruled 2026-12-19): bare -- a blank inside belongs to
--           it, a dot parts a path -- or in double quotes, with a string's
--           escapes.
namePath :: String -> Maybe [String]
namePath shown
    | length shown >= 2 && head shown == '"' && last shown == '"' =
        case unescaped (init (tail shown)) of
            Just k | not (null k) -> Just [k]
            _                     -> Nothing
    | null shown || head shown `elem` " \t" = Nothing
    | bareKey shown == shown && not (allIn shown operatorSet) =
        let path = splitDots shown in if any null path then Nothing else Just path
    | otherwise = Nothing

-- | RETURN: Either (Int, Int, String) (String, [String], Int), Right the name
--           between '{' at 'i' and its '}' as written, the keys it names,
--           and the index behind the '}'; Left (index behind, the fault's
--           index, the fault) where
--           none stands there -- the text's end where it never closes.
nameAt :: String -> Int -> Either (Int, Int, String) (String, [String], Int)
nameAt t i = case referenceEnd (t !!) (length t) i of
    Nothing -> Left (length t, i, "'{' opens no name: '}' missing; a brace is written '{{'")
    Just end ->
        let shown = take (end - i - 1) (drop (i + 1) t)
        in case foreignIndex (i + 1) shown of
          Just k  -> Left (end + 1, k, foreignText (t !! k))
          Nothing -> case namePath shown of
            Nothing   -> Left (end + 1, i, "'{" ++ shown ++ "}' names no key: between the braces stands a key and nothing else")
            Just path -> Right (shown, path, end + 1)

-- | RETURN: String, the key a path names, as a fault says it.
pathText :: [String] -> String
pathText = intercalate "."

-- | RETURN: P (Maybe PNode), the string '$"..."' or '$"""..."""' spells,
--           every '{name}' replaced by the STRING the key 'name' holds
--           above; Nothing where faulty (fault recorded). '{{' and '}}'
--           are one brace.
parseTemplate :: Position -> P (Maybe PNode)
parseTemplate at = do
    beginLine <- gets iLine
    beginCol  <- gets iCol
    lineAt    <- gets (\s -> infoArray s ! beginLine)
    before    <- gets (length . faultsR)
    skip 1
    c1 <- peek 1
    c2 <- peek 2
    let tripleF = c1 == Just '"' && c2 == Just '"'
    read' <- if tripleF then parseTripleQuoted else parseQuoted True
    case read' of
        Nothing -> return Nothing
        Just t -> do
            after  <- gets (length . faultsR)
            sameF  <- gets (\s -> iLine s == beginLine && iCol s - beginCol - 3 == length t)
            look   <- lookupP
            notFound <- notFoundP
            a      <- gets arena
            let rawF = not tripleF && after == before && sameF
                placeOf i = if rawF then Position (lineNumber lineAt) (columnOffset lineAt + beginCol + 3 + i) else at
                go i acc bad
                    | i >= length t = (reverse acc, reverse bad)
                    | "{{" `isPrefixOf` rest = go (i + 2) ('{' : acc) bad
                    | "}}" `isPrefixOf` rest = go (i + 2) ('}' : acc) bad
                    | head rest == '}' = go (i + 1) acc ((i, "a lone '}': a brace is written '}}'") : bad)
                    | head rest /= '{' = go (i + 1) (head rest : acc) bad
                    | otherwise = case nameAt t i of
                        Left (next, k, m) -> go next acc ((k, m) : bad)
                        Right (name, path, next) -> case look path of
                            Nothing -> go next acc ((i, notFound name path) : bad)
                            Just (PScalar (Str s) _) -> go next (reverse s ++ acc) bad
                            Just other -> go next acc ((i, "'{" ++ name ++ "}' holds " ++ kindText a other ++ "; a template fills in strings only") : bad)
                  where rest = drop i t
                (out, bad) = go 0 [] []
            mapM_ (\(i, m) -> fault SYNTAX (placeOf i) m) bad
            return (if null bad then Just (PScalar (Str out) at) else Nothing)

-- | RETURN: P (Maybe PNode), Nothing: '!"..."', the expression's former
--           spelling, is refused, naming the one it has now (ruled
--           2026-12-21); the cursor steps over it.
refusedQuotedExpression :: Position -> P (Maybe PNode)
refusedQuotedExpression at = do
    beginCol <- gets iCol
    rest     <- spanFrom (beginCol + 2) (const True)
    let n = length rest
        scan k | k >= n          = n
               | rest !! k == '"' = k
               | rest !! k == '{' = case referenceEnd (rest !!) n k of
                                        Just close -> scan (close + 1)
                                        Nothing    -> n
               | otherwise       = scan (k + 1)
        end = scan 0
    fault SYNTAX at "an expression is written '!{ ... }', not '!\"...\"'"
    skip (2 + (if end < n then end + 1 else n))
    return Nothing

-- | RETURN: P (Maybe PNode), the INTEGER '!{ ... }' computes -- '+', '-',
--           '*' and parentheses over integer literals of any radix and
--           '{name}' of integer keys above, 64-bit signed at every step;
--           Nothing where faulty (fault recorded). There is no division.
--           THE BRACES BOUND IT (ruled 2026-12-21): it closes at the first
--           '}' that closes no name, on this line or a later one; a line end
--           inside is a blank.
parseDerived :: Position -> P (Maybe PNode)
parseDerived at = do
    beginCol <- gets iCol
    skip 2
    collect beginCol (beginCol + 2) [] []
  where
    --  'acc' the text so far, reversed by line; 'pieces' (at, line, column),
    --  last first.
    collect _ start acc pieces = do
        end_f <- atEnd
        if end_f
            then fault SYNTAX at "unterminated expression: '}' missing" >> return Nothing
            else do
                lineAt <- gets (\s -> infoArray s ! iLine s)
                rest   <- spanFrom start (const True)
                let n = length rest
                    soFar = sum (map length acc)
                    piece = (soFar, lineNumber lineAt, columnOffset lineAt + start + 1)
                    scan k | k >= n          = Nothing
                           | rest !! k == '}' = Just (Right k)
                           | rest !! k == '{' = case referenceEnd (rest !!) n k of
                                                    Just close -> scan (close + 1)
                                                    Nothing    -> Just (Left k)
                           | otherwise       = scan (k + 1)
                case scan 0 of
                    Just (Left k) -> do
                        fault SYNTAX (Position (lineNumber lineAt) (columnOffset lineAt + start + k + 1))
                              "'{' opens no name: '}' missing"
                        skipLine
                        return Nothing
                    Nothing -> do
                        skipLine
                        collect 0 0 ((rest ++ "\n") : acc) (piece : pieces)
                    Just (Right end) -> do
                        skip (end + 1)
                        let t       = concat (reverse (take end rest : acc))
                            pieces' = piece : pieces
                            placeOf i = case find (\(a, _, _) -> a <= i) pieces' of
                                            Just (a, l, c) -> Position l (c + i - a)
                                            Nothing        -> at
                        look <- lookupP
                        notFound <- notFoundP
                        a    <- gets arena
                        case evalDerived look notFound (kindText a) t of
                            Right v     -> return (Just (PScalar (Int v) at))
                            --  Where a foreign character stands at 'i', that is the
                            --  fault (README H-83).
                            Left (i, m) -> do
                                let foreignAt = take 1 (filter foreignF (take 1 (drop i t)))
                                fault SYNTAX (placeOf i) (if null foreignAt then m else foreignText (head foreignAt))
                                return Nothing

-- | RETURN: Either (Int, String) Integer, the value of the expression text,
--           or its first fault with the index it stands at.
--
--     expression = term   { ("+" | "-") term }
--     term       = factor { "*" factor }
--     factor     = ("+" | "-") factor | "(" expression ")" | "{" name "}" | integer
evalDerived :: ([String] -> Maybe PNode) -> (String -> [String] -> String) -> (PNode -> String) -> String -> Either (Int, String) Integer
evalDerived look notFound kindOf t = do
    let i0 = blank 0
    when (i0 >= n) (Left (i0, "an expression is empty"))
    (v, i1) <- expression i0
    let i2 = blank i1
    when (i2 < n) (Left (unexpected i2))
    return v
  where
    n = length t
    at i = t !! i
    blank i | i < n && at i `elem` " \t\n" = blank (i + 1)
            | otherwise                  = i
    unexpected i
        | i >= n      = (i, "the expression ends too early")
        | at i == '/' = (i, "'/' does not exist here: there is no division")
        | otherwise   = (i, "'" ++ [at i] ++ "' has no place in an expression")
    checked i v | v >= int64Min && v <= int64Max = Right v
                | otherwise = Left (i, "the expression leaves the 64-bit signed integers " ++ rangeText)
    expression i = term i >>= uncurry sumOn
    sumOn v i0 = let i = blank i0 in
        if i < n && at i `elem` "+-"
            then do (r, i1) <- term (i + 1)
                    v1 <- checked i (if at i == '+' then v + r else v - r)
                    sumOn v1 i1
            else Right (v, i)
    term i = factor i >>= uncurry productOn
    productOn v i0 = let i = blank i0 in
        if i < n && at i == '*'
            then do (r, i1) <- factor (i + 1)
                    v1 <- checked i (v * r)
                    productOn v1 i1
            else Right (v, i)
    factor i0
        | i >= n = Left (unexpected i)
        | at i `elem` "+-" = do
            (v, i1) <- factor (i + 1)
            if at i == '+' then Right (v, i1) else (\w -> (w, i1)) <$> checked i (negate v)
        | at i == '(' = do
            (v, i1) <- expression (i + 1)
            let i2 = blank i1
            if i2 < n && at i2 == ')' then Right (v, i2 + 1) else Left (i2, "'(' is not closed: ')' missing")
        | at i == '{' = case nameAt t i of
            Left (_, k, m) -> Left (k, m)
            Right (name, path, next) -> case look path of
                Nothing -> Left (i, notFound name path)
                Just (PScalar (Int v) _) -> Right (v, next)
                Just other -> Left (i, "'{" ++ name ++ "}' holds " ++ kindOf other ++ "; an expression computes with integers only")
        | otherwise =
            let raw = takeWhile (\c -> isAscii c && isAlphaNum c || c `elem` "_.") (drop i t)
            in if null raw then Left (unexpected i) else case number raw of
                Nothing                -> Left (i, "'" ++ raw ++ "' is no integer")
                Just (Left m)          -> Left (i, m)
                Just (Right (Int v))   -> Right (v, i + length raw)
                Just (Right _)         -> Left (i, "'" ++ raw ++ "' is a float; an expression computes with integers only")
      where i = blank i0

-- | RETURN: Maybe Integer, the number the strict roman numeral spells
--           (1 to 3999: 'IIII' and 'VX' spell none); Nothing else.
roman :: String -> Maybe Integer
roman t = Map.lookup t romanDb

-- | Every strict roman numeral, by its text -- what Python's '_ROMAN_RE'
--   accepts, except the empty one.
romanDb :: Map.Map String Integer
romanDb = Map.fromList [ (spell n, n) | n <- [1 .. 3999] ]
  where
    spell n = concat [ replicate (fromIntegral (n `div` 1000)) 'M'
                     , digit 'C' 'D' 'M' ((n `div` 100) `mod` 10)
                     , digit 'X' 'L' 'C' ((n `div` 10) `mod` 10)
                     , digit 'I' 'V' 'X' (n `mod` 10) ]
    digit one five ten d = case d of
        4 -> [one, five]
        9 -> [one, ten]
        _ -> (if d >= 5 then [five] else []) ++ replicate (fromIntegral (d `mod` 5)) one

-- | RETURN: String, the text laid out as Python 3.13's 'inspect.cleandoc':
--           tabs expanded, the blank indentation common to the lines after
--           the first removed, the first line's leading blanks removed, empty
--           lines at both ends dropped.
cleandoc :: String -> String
cleandoc doc = joinWith (trimEnds (firstLine : map (drop margin) rest))
  where
    allLines        = splitLines (expandTabs doc)
    (firstRaw, rest) = case allLines of
        (f : r) -> (f, r)
        []      -> ("", [])
    firstLine = dropWhile (== ' ') firstRaw
    indents   = [ length l - length content | l <- rest, let content = dropWhile (== ' ') l, not (null content) ]
    margin    = if null indents then 0 else minimum indents
    trimEnds  = dropWhile null . reverse . dropWhile null . reverse
    joinWith []       = ""
    joinWith (x : xs) = x ++ concatMap ('\n' :) xs
    splitLines s = case break (== '\n') s of
        (a, [])      -> [a]
        (a, _ : b)   -> a : splitLines b
    expandTabs = go 0
      where go _ [] = []
            go col (c : cs)
                | c == '\t'              = let k = 8 - col `mod` 8 in replicate k ' ' ++ go (col + k) cs
                | c == '\n' || c == '\r' = c : go 0 cs
                | otherwise              = c : go (col + 1) cs
