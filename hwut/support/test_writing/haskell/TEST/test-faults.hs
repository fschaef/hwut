-- @hwut {
--     title:      "HWUCON parser: faults"
--     build      { framework: "make", target: "%.exe" }
--     choices {
--         faults    { requirements: ["test_writing_support.haskell.hwucon_faults"] }
--         fuzz      { requirements: ["test_writing_support.haskell.hwucon_faults"] }
--         room      { requirements: ["test_writing_support.haskell.hwucon_faults"] }
--         refused   { requirements: ["test_writing_support.haskell.hwucon_faults"] }
--         unclosed  { requirements: ["test_writing_support.haskell.hwucon_faults"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The Haskell port of 'python/TEST/test-faults.py', choice for
--          choice, held against its GOOD files by '.link'. The fuzz draws the
--          deterministic stream exactly as Python does -- the mutation is one
--          pure 'Draw' -- so it parses the same 3000 headers and gives the
--          same counts; each parse is forced under a bound ('timeout').
-- _____________________________________________________________________________
module Main (main) where

import           Control.Exception   (SomeException, evaluate, try)
import           Control.Monad       (forM_, replicateM)
import           Control.Monad.State (runState)
import           Data.List           (foldl', intercalate)
import qualified Data.Map.Strict     as Map
import           System.Timeout      (timeout)
import           Text.Printf         (printf)

import           Hwut.DeterministicRandom
import           Hwucon
import           Hwut.Runner

-- | RETURN: IO (); a section heading printed.
banner :: String -> IO ()
banner label = putStrLn "" >> putStrLn ("--- " ++ label ++ " ---")

-- | RETURN: IO (); the annotated tree, positions included.
showTree :: Int -> Node -> IO ()
showTree indent n = case n of
    ObjectNode entries at -> do
        putStrLn (pad ++ "{ at " ++ show at)
        forM_ entries $ \e -> do
            putStrLn (pad ++ "  key '" ++ key e ++ "' at " ++ show (keyPosition e) ++ " ->")
            showTree (indent + 1) (node e)
        putStrLn (pad ++ "}")
    ListNode items at -> do
        putStrLn (pad ++ "[ at " ++ show at)
        mapM_ (showTree (indent + 1)) items
        putStrLn (pad ++ "]")
    ScalarNode v at -> putStrLn (pad ++ show v ++ " (" ++ typeName v ++ ") at " ++ show at)
  where pad = concat (replicate indent "    ")

-- | RETURN: IO (); 'text' parsed, its tree and faults printed.
run :: String -> String -> IO ()
run label t = do
    banner label
    let parsed = parse t "f.hocon" Nothing
    showTree 0 (document parsed)
    mapM_ (\f -> putStrLn ("FAULT " ++ show f)) (faultList parsed)

-- | RETURN: IO (); the three constructs that do not exist here, refused by name.
testRefused :: IO ()
testRefused = do
    run "refused, each by name"
        "include \"other.conf\"\n\"include\": \"a.conf\"\na: ${outside.value}\nb += appended\nd: survives\n"

-- | RETURN: IO (); faults accumulating while the parse completes, printed.
testFaults :: IO ()
testFaults = do
    run "faults accumulate"
        "a: 1\na: 2\nb: \"unterminated\n}\nc {\n    d: 3\n"
    run "a fault inside an object on one line: one fault each"
        "a { c++: 1 }\nb { c = 1 }\nd { e: 1 f: 2 }\ng { h: ${x} }\ni { j { k: 1 x } }\nl: [1, ${y}, 2]\nm: 1 }\nn: 2\n"
    run "one mistake, one fault: an unquoted string is one"
        "a: xx 1\nb: [1 zz, 2]\nc: [k: 1]\nd: =1\ne:\12\&1\nf: [1,\12\& 2]\ng: yes please\nh: 99999999999999999999 x\ni: [xx yy, 2]\nj: 3\n"

-- | RETURN: IO (); a list whose ']' was forgotten ENDS, and says so once.
testUnclosed :: IO ()
testUnclosed = do
    run "a list closed by the object's brace"
        "\"@hwut\" { title: \"B\", choices: [ }\nafter: 1\n"
    run "a stray character in a list"
        "a: [1, ; 2]\n"

-- | The valid headers the fuzz mutates.
fuzzSeedList :: [String]
fuzzSeedList =
    [ concat [ "\"@hwut\" {\n"
           , "    title:    \"T\"\n"
           , "    choices:  [\"a\", \"b\"]\n"
           , "    tolerance { eq_pattern: [\"x.*\"] }\n"
           , "    n:        -1.5e3\n"
           , "    f:        true\n"
           , "}\n" ]
    , concat [ "hwut {\n"
           , "    target     { clean: \"./c.sh\" }\n"
           , "    dependency { \"a.py\": [\"b.py one\"] }\n"
           , "    ignore:     [\"x\"]   // comment\n"
           , "    # comment\n"
           , "}\n" ] ]

-- | WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few it
--   refuses by name, and some ordinary ones.
fuzzAlphabet :: [String]
fuzzAlphabet = map (: []) "{}[]\",=:#/\\$ \n\t-+.eE0a" ++ ["\"\"\"", "${", "//", "+="]

-- | How many mutated headers the fuzz parses.
fuzzInputN :: Int
fuzzInputN = 3000

-- | The bound of one parse, in microseconds.
fuzzBoundUs :: Int
fuzzBoundUs = 60000000         -- no parse comes near it: it only ends one that never would

-- | RETURN: Draw String, 'text' edited by one to four random insertions,
--           deletions and duplications of a short stretch.
mutated :: String -> Draw String
mutated t0 = do
    n <- nextInt 1 4
    go n t0
  where
    go :: Int -> String -> Draw String
    go 0 t = return t
    go k t = do
        i  <- nextInt 0 (length t)
        op <- nextInt 0 2
        t' <- case op of
            0 -> (\piece -> take i t ++ piece ++ drop i t) <$> select fuzzAlphabet
            1 -> return (take i t ++ drop (i + 1) t)
            _ -> (\j -> take i t ++ take 5 (drop j t) ++ drop i t) <$> nextInt 0 (length t)
        go (k - 1) t'

-- | RETURN: Int, the nodes of the tree -- counting them forces all of it.
nodeCount :: Node -> Int
nodeCount (ObjectNode entries _) = 1 + sum [ length (key e) + nodeCount (node e) | e <- entries ]
nodeCount (ListNode items _)     = 1 + sum (map nodeCount items)
nodeCount (ScalarNode v _)       = length (show v)

-- | RETURN: IO (); the counts printed: every mutated header ends and answers
--           faults -- clean, with faults, hang (past the bound), exception.
testFuzz :: IO ()
testFuzz = do
    let inputs = fst (runState (replicateM fuzzInputN (select fuzzSeedList >>= mutated)) (deterministicStream 4711))
    (tally, example) <- foldlM' inputs (Map.empty, []) $ \(tally, example) t -> do
        outcome <- try $ timeout fuzzBoundUs $ evaluate $
            let Parsed { document = document, faultList = faultList } = parse t "f.hocon" Nothing
            in nodeCount document + sum (map (length . show) faultList) `seq` not (null faultList)
        return $ case outcome of
            Right (Just True)  -> (Map.insertWith (+) "with faults" 1 tally, example)
            Right (Just False) -> (Map.insertWith (+) "clean" 1 tally, example)
            Right Nothing      -> (Map.insertWith (+) "hang" 1 tally, firstOf "hang" t example)
            Left problem       -> (Map.insertWith (+) "exception" (1 :: Int) tally
                                  , firstOf "exception" (show (problem :: SomeException) ++ "\n" ++ t) example)
    banner (show fuzzInputN ++ " mutated headers")
    forM_ ["clean", "with faults", "hang", "exception"] $ \k ->
        printf "    %-12s %d\n" k (Map.findWithDefault 0 k tally)
    forM_ (reverse example) $ \(k, t) -> putStrLn ("FIRST " ++ upper k ++ ":\n" ++ t)
  where
    firstOf k t example = if any ((== k) . fst) example then example else (k, t) : example
    upper = map (\c -> if c >= 'a' && c <= 'z' then toEnum (fromEnum c - 32) else c)
    foldlM' xs z f = foldl' (\acc x -> acc >>= \a -> f a x) (return z) xs

-- | RETURN: IO (); the room for faults is the caller's to give: with none
--           given every fault is collected; with N the reading stops at the
--           N-th, and there is no document.
testRoom :: IO ()
testRoom = forM_ [Nothing, Just 1, Just 2, Just 3, Just 9] $ \room -> do
    banner (maybe "room for every fault" (\n -> "room for " ++ show n) room)
    let parsed = parse "a: 1\nb = 2\nc: yes\nd: [1, ${x}]\ne: 5\n" "f.hocon" (Just (Reading [] [] room))
    mapM_ (\f -> putStrLn ("FAULT " ++ show f)) (faultList parsed)
    putStrLn ("entries: " ++ (case document parsed of { ObjectNode entries _ -> show (length entries); _ -> "0" }))

main :: IO ()
main = hwutRunner "HWUCON parser: faults;"
    [ ("refused",   testRefused)
    , ("unclosed",  testUnclosed)
    , ("fuzz",      testFuzz)
    , ("faults",    testFaults)
    , ("room",      testRoom)
    ]
