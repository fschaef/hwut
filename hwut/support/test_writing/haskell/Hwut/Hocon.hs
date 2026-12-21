-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The HOCON subset of the specification language, parsed into the
--          ANNOTATED TREE -- the port of 'python/hwut_hocon.py' (see
--          '../python/README-hwut_hocon.txt'). Every key, value and block
--          carries its file-relative position.
--
--     import Hwut.Hocon
--
--     let (document, faultList) = parse [SourceLine "a: 1" 1 0] "f.hocon"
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
module Hwut.Hocon
    ( E_ParseFault (..)
    , Position (..)
    , ParseFault (..)
    , SourceLine (..)
    , Value (..)
    , Node (..)
    , Entry (..)
    , parse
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
import           Data.Char           (isSpace, digitToInt, isAlphaNum)
import           Data.List           (find, isInfixOf, isPrefixOf, foldl', dropWhileEnd, intercalate)
import qualified Data.Map.Strict     as Map
import           Data.Ratio          ((%))

import           Hwut.PyText         (floatRepr, strRepr, pyBool)

-- | What a fault is.
data E_ParseFault = SYNTAX      -- ^ the text does not parse
                  | REFUSED     -- ^ a construct that does not exist here, by name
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
    show f = file f ++ ":" ++ show (position f) ++ ": " ++ show (kind f) ++ ": " ++ message f

-- | One line as the parser reads it; 'columnOffset' counts what was removed
--   before 'text' begins.
data SourceLine = SourceLine { text :: String, lineNumber :: Int, columnOffset :: Int }

-- | A scalar: Python's None, bool, int, float or str.
data Value = Null | Bool Bool | Int Integer | Float Double | Str String
    deriving Eq

instance Show Value where
    -- | Python's 'repr' of the value.
    show Null      = "None"
    show (Bool b)  = pyBool b
    show (Int n)   = show n
    show (Float x) = floatRepr x
    show (Str s)   = strRepr s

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
    , faultsR   :: [ParseFault]     -- reversed
    , fileName  :: String
    , arena     :: Map.Map Int Builder
                                    -- every object WHILE IT IS READ, by id:
                                    -- a later line describes further members
                                    -- of one that stands (intend/61 o-10)
    , nextId    :: Int
    , scopeR    :: [Int]            -- the objects around, innermost first:
                                    -- where '$"..."' and '!{ ... }' look up
    }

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

-- | RETURN: P a, 'action' run with the objects 'ids' (innermost first) in
--           front of the scope.
withScope :: [Int] -> P a -> P a
withScope ids action = do
    modify (\s -> s { scopeR = ids ++ scopeR s })
    r <- action
    modify (\s -> s { scopeR = drop (length ids) (scopeR s) })
    return r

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

-- | RETURN: P String, the token from column 'i': the run of 'tokenChar's.
tokenAt :: Int -> P String
tokenAt i = spanFrom i tokenChar

-- ---------------------------------------------------------------- the parse

-- | RETURN: (Node, [ParseFault]), the document -- an ObjectNode of every
--           entry of the outermost level, possibly empty -- and every fault
--           found, in order; [] on a clean parse. 'name' names the file in
--           the faults.
parse :: [SourceLine] -> String -> (Node, [ParseFault])
parse sourceLines0 name = (finished (arena final) (PObj document), reverse (faultsR final))
  where
    --  A BYTE ORDER MARK before the first line's text is no part of it
    --  (python hwut_hocon, ruled 2026-12-20).
    sourceLines = case sourceLines0 of
        (l : ls) | take 1 (text l) == "\xFEFF" -> l { text = drop 1 (text l) } : ls
        ls                                      -> ls
    n     = length sourceLines
    start = PState
        { lineArray = listArray (0, n - 1) [ U.listArray (0, length (text l) - 1) (text l) | l <- sourceLines ]
        , infoArray = listArray (0, n - 1) sourceLines
        , lineN = n, iLine = 0, iCol = 0, faultsR = [], fileName = name
        , arena = Map.empty, nextId = 0, scopeR = [] }
    (document, final) = runState (parseBody Nothing) start

-- | RETURN: P Int, the id of a new object of the entries up to 'terminator'
--           ('}', or Nothing for the end of the text); its position is where
--           its first entry may begin.
parseBody :: Maybe Char -> P Int
parseBody terminator = here >>= newObject >>= parseBodyInto terminator

-- | RETURN: P Int, 'into', holding the entries up to 'terminator' -- a new
--           object, or one that stands: the body then DESCRIBES FURTHER
--           MEMBERS of it (intend/61 o-10, ruled 2026-12-19).
parseBodyInto :: Maybe Char -> Int -> P Int
parseBodyInto terminator into = withScope [into] loop >> return into
  where
    loop = do
        skipBlank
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
                        loop
                    _ -> do
                        lineBefore <- gets iLine
                        parseEntry into
                        moved <- gets (\s -> iCol s == 0 && iLine s > lineBefore)
                        endF' <- atEnd
                        unless (moved || endF') $ do
                            --  A '}' BEHIND A VALUE is no separator's business: it
                            --  closes this object, or the body says "unmatched '}'".
                            found <- restOfLineFree (Just '}')
                            forM_' found $ \x -> separatorFault "a value" x >> skipEntry "}"
                        loop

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
--           character, a '//' or the end, blanks at its end dropped.
bareKey :: String -> String
bareKey = dropWhileEnd (`elem` " \t") . go
  where go ('/' : '/' : _)          = []
        go (c : r) | not (keyStop c) = c : go r
        go _                        = []

-- | RETURN: P (), one 'key: value' pair read into the object 'into'; a
--           fault recovers at the next line.
parseEntry :: Int -> P ()
parseEntry into = do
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
            --  the key without one.
            gets iCol >>= blankEnd >>= \j -> modify (\s -> s { iCol = j })
            c  <- peek 0
            c1 <- peek 1
            p  <- here
            case c of
                Just ':' -> do
                    skip 1
                    t <- currentText
                    j <- gets iCol >>= blankEnd
                    let n = size t
                    if j >= n || t U.! j `elem` "#,}]" || (t U.! j == '/' && j + 1 < n && t U.! (j + 1) == '/')
                        then do
                            --  A BINDER WITH NO VALUE (intend/61 o-10).
                            here >>= \q -> fault SYNTAX q "a value is missing after ':'; nothing is written 'null'"
                            if j < n && t U.! j `elem` ",}]" then modify (\s -> s { iCol = j }) else skipEntry "}"
                        else skipSpace >> entryPath into k keyAt quotedF
                Just '{' -> entryPath into k keyAt quotedF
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
  where strip = dropWhileEnd pySpace . dropWhile pySpace

-- | RETURN: P (), the member the key states read into 'into' -- A DOT IN A
--           BARE KEY IS A PATH, as in HOCON (intend/61 o-10); a key in
--           quotes is one key, dots and all.
entryPath :: Int -> String -> Position -> Bool -> P ()
entryPath into k keyAt quotedF
    | any null path = do
        fault SYNTAX keyAt ("'" ++ k ++ "' is no path: a name is missing beside a dot")
        skipEntry "}"
    | otherwise = walk into path []
  where
    path = if quotedF || '.' `notElem` k then [k] else splitDots k
    walk b [name] inner = withScope inner (finalMember b name k keyAt quotedF)
    walk b (name : rest) inner = do
        child <- memberObject b name
        case child of
            Just c  -> walk c rest (c : inner)
            Nothing -> skipEntry "}"
    walk _ [] _ = return ()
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

-- | RETURN: P (), the member 'name' of the object 'b' read: the private
--           block, further members of an object that stands, or the value
--           of a new key.
finalMember :: Int -> String -> String -> Position -> Bool -> P ()
finalMember b name k keyAt quotedF
    | name == "given" && not quotedF = do
        --  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
        --  expressions below, part of no result.
        c <- peek 0
        if c == Just '{'
            then do
                own <- privateOf b keyAt
                skip 1
                _ <- parseBodyInto (Just '}') own
                return ()
            else do
                _ <- parseValue False
                fault SYNTAX keyAt ("'given' holds the keys that templates and expressions "
                                    ++ "name; it is written 'given { ... }'")
    | otherwise = do
        entries <- bEntries <$> builder b
        c <- peek 0
        let standing = [ n | (k', _, n) <- entries, k' == name ]
        case (c, standing) of
            --  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
            (Just '{', PObj o : _) -> skip 1 >> parseBodyInto (Just '}') o >> return ()
            _ -> do
                parsed <- parseValue False
                case parsed of
                    Nothing -> return ()
                    Just v
                        | not (null standing) ->
                            fault SYNTAX keyAt ("duplicate key '" ++ k ++ "'; the first stands, this one is refused")
                        | otherwise -> addEntry b (name, keyAt, v)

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
parseValue :: Bool -> P (Maybe PNode)
parseValue inListF = do
    skipSpace
    at <- here
    c  <- peek 0
    c1 <- peek 1
    c2 <- peek 2
    case c of
        Just '{' -> skip 1 >> Just . PObj <$> parseBody (Just '}')
        Just '[' -> skip 1 >> Just <$> parseList at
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
parseList :: Position -> P PNode
parseList at = loop []
  where
    loop items = do
        skipBlank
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
                        item   <- parseValue True
                        after  <- gets (\s -> (iLine s, iCol s))
                        --  NO VALUE AND NOTHING CONSUMED: step over it, or the
                        --  loop never ends.
                        case item of
                            Just x  -> do
                                endF' <- atEnd
                                unless endF' $ do
                                    found <- restOfLineFree (Just ']')
                                    case found of
                                        --  THE JUNK IS ONE FAULT: stepped over to the next
                                        --  ',', closer or line end (python hwut_hocon, 2026-12-20).
                                        Just f | f /= "}" -> separatorFault "an item" f
                                                             >> (gets iCol >>= blankEnd >>= \j -> modify (\s -> s { iCol = j }))
                                                             >> skipUnquoted
                                        _                 -> return ()
                                loop (x : items)
                            Nothing -> when (before == after) (skip 1) >> loop items
    done items = return (PList (reverse items) at)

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
                        --  empty value is no 'null' (python hwut_hocon, 2026-12-20).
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
                            let shown = dropWhileEnd (`elem` " \t") [ t U.! k | k <- [i .. e - 1] ]
                            fault SYNTAX at ("a string is written in double quotes: \"" ++ shown ++ "\"")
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
        look []      = Nothing
        look (k : r) = case [ n | i <- scope, Just n <- [memberOf a i k] ] of
                           (n : _) -> follow n r
                           []      -> Nothing
    return look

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

-- | RETURN: Either (Int, String) (String, [String], Int), Right the name
--           between '{' at 'i' and its '}' as written, the keys it names,
--           and the index behind the '}'; Left (index behind, fault) where
--           none stands there -- the text's end where it never closes.
nameAt :: String -> Int -> Either (Int, String) (String, [String], Int)
nameAt t i = case referenceEnd (t !!) (length t) i of
    Nothing -> Left (length t, "'{' opens no name: '}' missing; a brace is written '{{'")
    Just end ->
        let shown = take (end - i - 1) (drop (i + 1) t)
        in case namePath shown of
            Nothing   -> Left (end + 1, "'{" ++ shown ++ "}' names no key: between the braces stands a key and nothing else")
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
                        Left (next, m) -> go next acc ((i, m) : bad)
                        Right (name, path, next) -> case look path of
                            Nothing -> go next acc ((i, "'{" ++ name ++ "}': no key '" ++ pathText path ++ "' stands above, in this file") : bad)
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
                        a    <- gets arena
                        case evalDerived look (kindText a) t of
                            Right v     -> return (Just (PScalar (Int v) at))
                            Left (i, m) -> fault SYNTAX (placeOf i) m >> return Nothing

-- | RETURN: Either (Int, String) Integer, the value of the expression text,
--           or its first fault with the index it stands at.
--
--     expression = term   { ("+" | "-") term }
--     term       = factor { "*" factor }
--     factor     = ("+" | "-") factor | "(" expression ")" | "{" name "}" | integer
evalDerived :: ([String] -> Maybe PNode) -> (PNode -> String) -> String -> Either (Int, String) Integer
evalDerived look kindOf t = do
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
            Left (_, m) -> Left (i, m)
            Right (name, path, next) -> case look path of
                Nothing -> Left (i, "'{" ++ name ++ "}': no key '" ++ pathText path ++ "' stands above, in this file")
                Just (PScalar (Int v) _) -> Right (v, next)
                Just other -> Left (i, "'{" ++ name ++ "}' holds " ++ kindOf other ++ "; an expression computes with integers only")
        | otherwise =
            let raw = takeWhile (\c -> isAlphaNum c || c `elem` "_.") (drop i t)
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
