-- @hwut {
--     title:      "HWUCON parser: annotated tree"
--     build      { framework: "make", target: "%.exe" }
--     choices {
--         comments  { requirements: ["test_writing_support.haskell.hwucon"] }
--         own-keys  { requirements: ["test_writing_support.haskell.hwucon"] }
--         named     { requirements: ["test_writing_support.haskell.hwucon"] }
--         binding   { requirements: ["test_writing_support.haskell.hwucon"] }
--         blanks    { requirements: ["test_writing_support.haskell.hwucon"] }
--         paths     { requirements: ["test_writing_support.haskell.hwucon"] }
--         derived   { requirements: ["test_writing_support.haskell.hwucon"] }
--         escapes   { requirements: ["test_writing_support.haskell.hwucon"] }
--         operators { requirements: ["test_writing_support.haskell.hwucon"] }
--         range     { requirements: ["test_writing_support.haskell.hwucon"] }
--         template  { requirements: ["test_writing_support.haskell.hwucon"] }
--         faults    { requirements: ["test_writing_support.haskell.hwucon"] }
--         fuzz      { requirements: ["test_writing_support.haskell.hwucon"] }
--         numbers   { requirements: ["test_writing_support.haskell.hwucon"] }
--         oneline   { requirements: ["test_writing_support.haskell.hwucon"] }
--         positions { requirements: ["test_writing_support.haskell.hwucon"] }
--         quoting   { requirements: ["test_writing_support.haskell.hwucon"] }
--         refused   { requirements: ["test_writing_support.haskell.hwucon"] }
--         scalars   { requirements: ["test_writing_support.haskell.hwucon"] }
--         structure { requirements: ["test_writing_support.haskell.hwucon"] }
--         triple    { requirements: ["test_writing_support.haskell.hwucon"] }
--         unclosed  { requirements: ["test_writing_support.haskell.hwucon"] }
--         relations         { requirements: ["test_writing_support.haskell.hwucon"] }
--         relation-faults   { requirements: ["test_writing_support.haskell.hwucon"] }
--         symbol-tables     { requirements: ["test_writing_support.haskell.hwucon"] }
--         "variants"        { requirements: ["test_writing_support.haskell.hwucon"] }
--         variant-faults    { requirements: ["test_writing_support.haskell.hwucon"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The Haskell port of 'python/TEST/test-hwucon.py', choice for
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

-- | RETURN: [SourceLine], 'text' split at every '\n' (as Python's 'split'),
--           the offsets applied to every line.
sourceLines :: Int -> Int -> String -> [SourceLine]
sourceLines lineOffset columnOffset t =
    [ SourceLine l (i + lineOffset) columnOffset | (i, l) <- zip [1 ..] (splitNewline t) ]
  where
    splitNewline s = case break (== '\n') s of
        (a, [])    -> [a]
        (a, _ : b) -> a : splitNewline b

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
runWith :: String -> Int -> Int -> String -> IO ()
runWith label lineOffset columnOffset t = do
    banner label
    let (document, faultList) = parse (sourceLines lineOffset columnOffset t) "f.hocon"
    showTree 0 document
    mapM_ (\f -> putStrLn ("FAULT " ++ show f)) faultList

-- | RETURN: IO (); 'runWith' without offsets.
run :: String -> String -> IO ()
run label = runWith label 0 0

-- | RETURN: IO (); every scalar shape parsed and printed.
testScalars :: IO ()
testScalars = do
    run "scalars"
        "a: bare\nb: \"quoted \\\"x\\\" and \\n\"\nc: 42\nd: -3.14\ne: 1e-6\nf: true\ng: no\nh: make %.exe\ni: \"colon-bound\"\nj: null\nk: nihil\nm: True\nn: NULL\nl: \n"

-- | RETURN: IO (); every radix, the helper and the split sign parsed and printed.
testNumbers :: IO ()
testNumbers = do
    run "decimal, with sign and exponent"
        "a: 42\nb: -0.12\nc: +7e212\nd: 6.02e23\ne: .5\n"
    run "the visual helper enters no value"
        "a: 1_000\nb: 7_000.5_5\n"
    run "hexadecimal, binary, octal"
        "a: 0xDEAD_BEEF\nb: 0b0111_11_01\nc: 0o3124\nd: 0XFF\ne: -0b1010\n"
    run "roman"
        "a: 0rIV\nb: 0rMCMLXXXIV\nc: -0rX\nd: 0rMMMCMXCIX\n"
    run "a sign standing apart from its digits"
        "a: - 0.12\nb: + 7\nc: - 0xFF\nd: - -1.5e3\n"
    run "what spells no number is a string, and carries quotes"
        "a: 1.2.3\nb: 0x\nc: 0b012\nd: 1__0\ne: 0rIIII\nf: 0rVX\ng: 0rMMMM\n"
    run "no arithmetic: this language computes nothing"
        "a: 5 - 1\n"

-- | RETURN: IO (); the quoted string and the unquoted word parsed and printed.
testQuoting :: IO ()
testQuoting = do
    run "quoted: blanks, comment markers and binders are content"
        "a: \"make %.exe\"\nb: \"not # a comment\"\nc: \"x = y\"\nd: \"yes\"\n"
    run "unquoted: refused, and shown in the quotes it wants"
        "a: make\nb: strip.pype\nc: [one, two]\nd: 1\n"

-- | RETURN: IO (); objects, lists, nesting parsed and printed.
testStructure :: IO ()
testStructure = do
    run "nesting and key-brace"
        "outer {\n    inner: { deep: 1 }\n    braced { x: 2 }\n}\n"
    run "lists"
        "commas:   [one, two, three]\nnewlines: [\n    1\n    2\n]\nobjects:  [ { a: 1 }, { a: 2 } ]\nempty:    []\n"
    run "1000 nested objects and lists, 1000 brackets"
        "given {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\ngiven {\nl: [\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n}\ngiven {\nm: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n1\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n]\n}\ne: !{ ((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((1)))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))) }\nf: !{ ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------1 }\n"
    run "a fault 1000 levels deep: one fault, the rest read"
        "given {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\nx: yes\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\nafter: 1\n"
    run "a byte order mark before the text"
        "\65279\&bom: 1\n"

-- | RETURN: IO (); entries sharing a line, without commas, parsed and printed.
testOneline :: IO ()
testOneline = do
    run "two entries, one line, no comma"
        "caps { timeout_sec: 30, network: false }\n"
    run "a quoted value with blanks, beside a following key"
        "a { build: \"make %.exe\", timeout_sec: 5 }\n"
    run "three entries, one line"
        "x { a: 1, b: \"two\", c: { d: 3 } }\n"

-- | RETURN: IO (); both comment forms, whole-line and trailing, parsed and printed.
testComments :: IO ()
testComments = do
    run "comments"
        "# whole line\na: 1   # trailing\n// slashes too\nb: 2   // trailing slashes\nc: bare value # comment cut\n"

-- | RETURN: IO (); the three constructs that do not exist here, refused by name.
testRefused :: IO ()
testRefused = do
    run "refused, each by name"
        "include \"other.conf\"\n\"include\": \"a.conf\"\na: ${outside.value}\nb += appended\nd: survives\n"

-- | RETURN: IO (); the text of several lines parsed and printed.
testTriple :: IO ()
testTriple = do
    run "several lines: indentation and blank ends go"
        "doc: \"\"\"\n    First line.\n\n      indented more\n    last line\n    \"\"\"\nafter: 1\n"
    run "on one line; beside another entry; in a list"
        "a: \"\"\"one line\"\"\", b: 2\nc: [\"\"\"x\"\"\", \"y\"]\n"
    run "as written: a quote, a backslash-n, a comment marker"
        "a: \"\"\"says \"no\" \\n # not a comment\"\"\"\n"
    run "never closed: a fault, at its beginning"
        "a: 1\nb: \"\"\"open\nc: 2\n"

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
fuzzBoundUs = 500000           -- one parse takes well under a millisecond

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
            let (document, faultList) = parse (sourceLines 0 0 t) "f.hocon"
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

-- | RETURN: IO (); the same text at its own place and at an offset, printed.
testPositions :: IO ()
testPositions = do
    let t = concat [ "hwut {\n"
                   , "    title: \"T\"\n"
                   , "}" ]
    run "plain: as its own file" t
    runWith "offset: same text, region begins at line 40, 3 columns stripped" 39 3 t

-- | RETURN: IO (); the mode the command line selects has run.
testRange :: IO ()
testRange = do
    run "decimal: the ends of 64-bit signed, and one beyond each"
        "a: 9223372036854775807\nb: -9223372036854775808\nc: - 9223372036854775808\nd: 9223372036854775808\ne: -9223372036854775809\n"
    run "hexadecimal, binary, octal: a 64-bit pattern, two's complement"
        "a: 0xFFFF_FFFF_FFFF_FFFF\nb: 0x8000_0000_0000_0000\nc: 0x7FFF_FFFF_FFFF_FFFF\nd: - 0xFFFF_FFFF_FFFF_FFFF\ne: 0b1111111111111111111111111111111111111111111111111111111111111111\nf: 0o1777777777777777777777\ng: 0x1_0000_0000_0000_0000\nh: 0o2000000000000000000000\ni: -0x8000_0000_0000_0000\n"
    run "float: beyond a double is a fault, never inf"
        "a: 1.7976931348623157e308\nb: 1e999\nc: -1e999\nd: 1e-999\n"
    banner "the unsigned reading"
    let (document, _) = parse (sourceLines 0 0 "a: -1\nb: 0x8000_0000_0000_0000\nc: 42\nd: 0\ne: 9223372036854775807\nf: 1.5\ng: true\nh: \"7\"\n") "f.hocon"
    forM_ (entryList document) $ \e -> do
        let v = value (node e)
        putStrLn ("    " ++ key e ++ "  " ++ show v ++ " -> " ++ maybe "None" show (asUnsigned64 v))

testEscapes :: IO ()
testEscapes = do
    run "the four escapes"
        "a: \"tab\\there\"\nb: \"line\\nbreak\"\nc: \"say \\\"so\\\"\"\nd: \"back\\\\slash\"\ne: \"C:\\\\temp\"\n"
    run "no escape: a fault at the backslash, the string refused"
        "a: \"C:\\data\"\nb: \"x\\qy\"\nc: \"\\u00e9\"\nd: \"two \\a and \\b\"\ne: \"survives\"\n"
    run "in a key"
        "\"a\\qb\": 1\nc: 2\n"

testOperators :: IO ()
testOperators = do
    run "operator signs are no key"
        "a: 5 - 1\nb: 5 - = 1\nc: 2 * 3\n+: 1\n--: 1\nd: 4\n"
    run "a delimiter where a key stands"
        ": 1\n= 2\ne: 5\n"
    run "a key may hold such signs among others"
        "a-b: 1\n\"x+\": 2\n\"-\": 3\n"

testTemplate :: IO ()
testTemplate = do
    run "names filled in, from the enclosing object outwards"
        "root: \"/opt/gateway\"\ncaps {\n    log:  $\"{root}/log\"\n    deep: $\"{log}/deep\"\n}\nplain: \"{root} stays as written\"\nbrace: $\"{{root}} and }}\"\nesc:   $\"\\t{root}\\n\"\nlist:  [$\"{root}/a\", \"{root}\"]\n"
    run "several lines: laid out first, then filled in"
        "two: \"x\\ny\"\ndoc: $\"\"\"\n    head {two}\n      tail {{ok}}\n    \"\"\"\n"
    run "faults: each at its place"
        "port: 8080\na: $\"{a}\"\nb: $\"{nowhere}\"\nc: $\"port {port}\"\nd: $\"lone } brace\"\ne: $\"{ root }\"\nf: $\"{open\"\ng: $\"{}\"\nh: $\"{-}\"\n$\"k\": 1\nlater: \"L\"\ni: $\"{caps}\"\ncaps { x: 1 }\nj: $\"{caps}\"\n"

testDerived :: IO ()
testDerived = do
    run "computed from keys above"
        "vga_base:  0x4000_1000\nadr_hsync: !{ {vga_base} + 0x10 }\nadr_vsync: !{ {vga_base} + 0x14 }\nstride:    !{ {vga_base} + 4 * (2 + 1) }\nseconds:   !{ 5 * 60 * 60 }\nnegative:  !{ -(1 + 2) * - 0rIII }\npattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }\nlist:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]\n"
    run "over several lines: a line end is a blank"
        "base: 0x4000_0000\nadr:  !{\n          {base}\n        + 4 * ( 2\n              + 1 ) }\nnext: !{ {\"adr\"} + 1 }, last: 1\n"
    run "the ends of 64-bit signed: reached, and left"
        "max:  9223372036854775807\na: !{ {max} }\nb: !{ {max} + 1 }\nc: !{ - {max} - 1 }\nd: !{ - {max} - 2 }\ne: !{ {max} * 2 }\nf: !{ - 0x8000_0000_0000_0000 }\n"
    run "faults: each at its place"
        "text: \"x\"\nflag: true\na: !{ 10 / 2 }\nb: !{ 1.5 + 1 }\nc: !{ {text} + 1 }\nd: !{ {flag} + 1 }\ne: !{ {nowhere} }\nf: !{}\ng: !{ 1 + }\nh: !{ (1 + 2 }\ni: !{ 1 2 }\nj: !{ 0x }\nk: !\"1 + 1\"\nl: !{ 1 + 1\nl: 1\n"


testOwnkeys :: IO ()
testOwnkeys = do
    run "named below; no entry of the object"
        "given {\n    root: \"/opt/rig\"\n    base: 0x4000_0000\n    log:  $\"{root}/log\"\n}\ntitle: $\"{root} probe\"\nhsync: !{ {base} + 0x10 }\ncaps { deep: $\"{log}/deep\" }\n"
    run "an entry of the object stands before its given key"
        "given { x: \"given\" }\nx: \"entry\"\ny: $\"{x}\"\n"
    run "seen from inside the object only; stated above only"
        "a: $\"{later}\"\ngiven { later: \"now\" }\ninner { given { own: \"mine\" } }\nb: $\"{own}\"\n"
    run "no braces: a fault; a second block describes further keys"
        "given: 5\ngiven { a: \"1\" }\ngiven { b: \"2\" }\nc: $\"{a}\"\nd: $\"{b}\"\n"

-- | RETURN: IO (); the choice 'named' of the Python test.
testNamed :: IO ()
testNamed = do
    run "in quotes: template, text of several lines, expression"
        "\"shop.sh report\": \"red\"\n\"base addr\": 0x20\nbase: 0x10\na: $\"{\"shop.sh report\"} failed\"\nb: !{ {\"base addr\"} + {base} }\nc: $\"\"\"\n    {\"shop.sh report\"} twice\n    \"\"\"\n"
    run "a key is its text however written; an escape in the name"
        "root: \"/opt\"\n\"say \\\"hi\\\"\": \"hello\"\na: $\"{\"root\"}/x\"\nb: $\"{\"say \\\"hi\\\"\"} there\"\n"
    run "by path"
        "caps.log: \"/var\"\ncaps.deep.n: 3\n\"caps.log\": \"one key\"\na: $\"{caps.log}/x\"\nb: !{ {caps.deep.n} * 2 }\nc: $\"{\"caps.log\"}\"\n"
    run "faults"
        "k: \"v\"\nn: 3\na: $\"{\"nope\"}\"\nb: $\"{\"n\"}\"\nc: $\"{\"k\" }\"\nd: $\"{\"\"}\"\ne: $\"{\"a\\qb\"}\"\nf: $\"{k.x}\"\ng: $\"{k..x}\"\nh: !{ {\"k\"} + 1 }\ni: $\"{\"k}\"\nj: !{ {\"k} + 1 }\n"

-- | RETURN: IO (); the choice 'blanks' of the Python test.
testBlanks :: IO ()
testBlanks = do
    run "a no-break space, in a key and in a value"
        "k\160\&: 1\nk\160\&2: 2\n\160\&k3: 3\ncaps\160\&{\n    log: 1\n}\nv1:\160\&1\nv2: 2\160\&\nv3: tr\160\&ue\nv4: [1,\160\&2 ]\nok: 3\n"
    run "the first and the last character of every range of the list"
        "k1\1\&: 1\nk2\8\&: 1\nk3\11\&: 1\nk4\12\&: 1\nk5\14\&: 1\nk6\28\&: 1\nk7\31\&: 1\nk8\127\&: 1\nk9\159\&: 1\nk10\173\&: 1\nk11\1564\&: 1\nk12\5760\&: 1\nk13\8192\&: 1\nk14\8203\&: 1\nk15\8206\&: 1\nk16\8207\&: 1\nk17\8232\&: 1\nk18\8239\&: 1\nk19\8287\&: 1\nk20\8288\&: 1\nk21\8294\&: 1\nk22\8297\&: 1\nk23\12288\&: 1\nk24\65279\&: 1\nok: 3\n"
    run "their neighbours: a blank, and letters of a key"
        "k1\9\&: 1\nk2\161\&: 1\nk3\172\&: 1\nk4\174\&: 1\nk5\8204\&: 1\nk6\8205\&: 1\nk7\8208\&: 1\nk8\8231\&: 1\nk9\8240\&: 1\nk10\8286\&: 1\nk11\12289\&: 1\n"
    run "no line end but LF, CR LF and CR"
        "a: 1\11\&\nb: 1\12\&\nc: 1\133\&\nd: 1\8232\&\ne: 1\8233\&\nf: 1\ng: x\n"
    run "quotes and comments keep it"
        "# a\160\&comment\n\"k\160\&\": 1    #\160\&and one behind a value\ngiven { \"n\160\&\": \"v\", s: \"in\160\&side\" }\nt: $\"{\"n\160\&\"}\"    //\160\&and another\n"
    run "a name in braces is written as a key is"
        "given { n: 1, s: \"x\", l: [1] }\na: !{ {n\160\&} + 1 }\nb: !{ 1 +\160\&1 }\nc: $\"y{\160\&s}\"\nd: ~[ {l\160\&} ]\nok: 3\n"
    run "variants"
        "variants\160\&[ @OS [ LINUX,\160\&BSD ] ]\na: 1\n@\160\&OS.LINUX { a: 2 }\n@OS.BSD\160\&: @OS.LINUX { a: 3 }\n"
    run "a column counts characters, not bytes"
        "\"\252\& \8364\& \128512\&\": 1, z: 1\nb { \"\252\& \8364\& \128512\&\": 1 } c\nd: $\"\252\& \8364\& \128512\& {nowhere}\"\ne: !{ {\"\252\& \8364\& \128512\&\"} }\nf: [{ \"\252\& \8364\& \128512\&\": 1 }, \"\252\& \8364\& \128512\&\", x]\nk\252\& \8364\& \128512\&\160\&: 1\n"

-- | RETURN: IO (); the choice 'binding' of the Python test.
testBinding :: IO ()
testBinding = do
    run "':' binds, a brace binds; '=' and '+=' are refused"
        "a: 1\nb = 2\nc { x: 1 }\nd: { y: 2 }\nf += 1\n"
    run "',' and the line's end separate, a blank never does"
        "a: 1, b: 2\nc: 3  d: 4\ne { x: 1 } f: 2\nl: [1, 2\n    3]\nm: [1 2]\nn: true # comment\no: 1 // comment\n"
    run "the retired words, a binder without value"
        "a: yes\nb: no\nc: nil\nd: none\ne: nihil\nf: null\ng: [null, true, false]\nh:\ni: # comment\nj { k: }\n"
    run "a bare key: blanks inside belong to it; '+' wants quotes"
        "a b c: \"abc\"\nobjective-c: 1\nc++: 2\n\"c++\": 3\nk: $\"{a b c}!\"\n"

-- | RETURN: IO (); the choice 'paths' of the Python test.
testPaths :: IO ()
testPaths = do
    run "a dot parts a path; a key in quotes is one key"
        "caps.timeout_sec: 30\ncaps.log: \"/var\"\n\"delivery.json\": 1\na.b.c: true\n"
    run "further members: by a path, by a second brace, mixed"
        "caps { deep.x: 1 }\ncaps.deep.y: 2\ncaps { log: \"/var\" }\ncaps { deep { z: 3 } }\n"
    run "a member stands once"
        "a: 12\na: 13\nb.x: 1\nb.x: 2\nb { x: 3 }\nb: 4\n"
    run "what stands above is seen from a later brace of the object"
        "a { q: \"Q\" }\na { y: $\"{q}\" }\nb.r: \"R\"\nb.s: $\"{r}\"\n"
    run "given: a second block and a path describe further keys"
        "given { r: \"R\" }\ngiven { s: \"S\" }\ngiven.t: \"T\"\nu: $\"{r}{s}{t}\"\n"
    run "faults: no object there, a name missing, three quotes, empty"
        "a: 12\na.z: 1\nc..d: 1\n.e: 1\nf.: 1\n\"\"\"k\"\"\": 1\n\"\": 2\nok: 3\n"

-- | RETURN: String, the text 'VARIANT_TEXT' of the Python test.
variantText :: String
variantText = unlines
    [ "variants ["
    , "    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],"
    , "                 LINUX, MACOS, BSD, QNX ]"
    , "    @TRANSPORT [ TCP, UDP, CAN, MOST ]"
    , "]"
    , "# general first, the sections of an object at its end"
    , "env { PYTHON:  \"python3\""
    , "      path:    [\"adm/tools\"]"
    , "      command: $\"{PYTHON} -m hwut\""
    , "      @OS.WINDOWS { PYTHON: \"python\""
    , "                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: \"py -3.9\" }"
    , "                                     @OS.WINDOWS.10.DESKTOP { PYTHON: \"py\" } } }"
    , "      @OS.LINUX   { path: [\"/usr/local/bin\"] } }"
    , "# an object in a section adapts the members it names, no more"
    , "greeting { x: \"Hi\", y: \"world\" }"
    , "@OS.WINDOWS { greeting { x: \"Hallo\" } }"
    , "line: $\"{greeting.x} {greeting.y}\""
    , "# a section above the key it overrides"
    , "@OS.BSD { tmp: \"/var/tmp\" }"
    , "tmp: \"/tmp\""
    , "log: $\"{tmp}/hwut.log\""
    , "link { port: 5000, retries: 0"
    , "       @OS.BSD { @TRANSPORT.TCP { port: 7000 }"
    , "                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }"
    , "# an object in a list; a given block"
    , "step: [ { run: \"make\", @OS.WINDOWS { run: \"nmake\" } }, { run: \"test\" } ]"
    , "given { root: \"/opt\""
    , "        @OS.WINDOWS { root: \"C:/hwut\" } }"
    , "bin: $\"{root}/bin\""
    ]

-- | RETURN: String, the text 'VARIANT_FAULT_TEXT' of the Python test.
variantFaultText :: String
variantFaultText = unlines
    [ "variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]"
    , "a: 1"
    , "@OS.WINDOWS.12 { a: 2 }"
    , "@WINDOWS { a: 2 }"
    , "@OS.WINDOWS a: 2"
    , "b { x: 0, @TRANSPORT.TCP { x: 1 }"
    , "          @OS.WINDOWS    { x: 2 } }"
    , "c { x: 0, @OS.LINUX { x: 1 }"
    , "          @OS.LINUX { x: 2 } }"
    , "d { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }"
    , "e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }"
    , "                @OS.LINUX { given { p: 1 } } }"
    , "# a variant adapts what stands: no new key, an object as an object"
    , "g { x: 1, h { y: 2 } }"
    , "@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }"
    , "variants [ @X [ Y ] ]"
    , "f { variants [ @X [ Y ] ] }"
    , "variants: 5"
    ]

-- | RETURN: String, the text 'DECLARATION_FAULT_TEXT' of the Python test.
declarationFaultText :: String
declarationFaultText = unlines
    [ "variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]"
    ]

-- | RETURN: String, the text 'RELATION_TEXT' of the Python test.
relationText :: String
relationText = unlines
    [ "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]"
    , "base:  [\"-Wall\"]"
    , "extra: [\"-g\", \"-O0\"]"
    , "all:   ~[ {base}, \"-O2\", {extra} ]"
    , "none:  ~[]"
    , "tool {"
    , "    flags: ~[ {base}, \"-c\" ]"
    , "    exe:   \"hwut\""
    , "    @OS.WINDOWS { flags: ~[ {flags}, \"/utf-8\" ], exe: $\"{exe}.exe\" }"
    , "    license: \"free\""
    , "    shell:   \"sh\""
    , "    retries: 1"
    , "    port:    !{ {retries} * 2 }"
    , "    @OS.BSD   { shell: \"csh\", retries: 3, port: !{ {port} + 1 } }"
    , "    @OS.LINUX : @OS.BSD { }"
    , "    @OS.MACOS : @OS.LINUX { license: \"commercial\" }"
    , "}"
    , "env { PATH: \"/bin\" }"
    , "@OS.WINDOWS { env { PATH: $\"{PATH};C:/rig\" } }"
    ]

-- | RETURN: String, the text 'RELATION_FAULT_TEXT' of the Python test.
relationFaultText :: String
relationFaultText = unlines
    [ "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]"
    , "n: 3"
    , "a: ~[ {n} ]"
    , "b: ~[ {nowhere} ]"
    , "c: ~[ \"x\" \"y\" ]"
    , "d: ~[ {d} ]"
    , "t { k: 1"
    , "    @OS.LINUX : @OS.BSD { k: 2 }"
    , "    @OS.BSD { k: 3 }"
    , "    @OS.WINDOWS : @CPU.ARM { k: 4 }"
    , "    @OS.MACOS : { k: 5 }"
    , "    @OS.SOLARIS { k: $\"{k}\", j: $\"{j}\" }"
    , "    j: \"late\" }"
    ]

-- | RETURN: String, the text 'SHARED_TEXT' of the Python test.
sharedText :: String
sharedText = unlines
    [ "variants [ @OS [ WINDOWS, LINUX ] ]"
    , "given { root: \"/opt/rig\""
    , "        base: 0x4000_0000"
    , "        @OS.WINDOWS { root: \"C:/rig\" } }"
    , "title: \"shared\""
    ]

-- | RETURN: String, the text 'USING_TEXT' of the Python test.
usingText :: String
usingText = unlines
    [ "log:   $\"{root}/log\""
    , "hsync: !{ {base} + 0x10 }"
    , "run:   $\"{test} {choice}\""
    , "given { base: 7 }"
    , "own:   !{ {base} }"
    , "shell: \"sh\""
    , "@OS.WINDOWS { shell: \"pwsh\" }"
    , "lost:  $\"{nowhere}\""
    ]

-- | RETURN: String, the names, ', ' between them; 'none' where there are none.
joined :: [String] -> String -> String
joined names none = if null names then none else intercalate ", " names

-- | RETURN: IO [String], the variants that triggered -- [] where the reading was
--           refused; 't' is read for 'reading' and printed as 'run' prints it.
runFor :: String -> String -> Reading -> IO [String]
runFor label t reading = do
    banner (label ++ joined (variantSet reading) "no variant")
    case parseFor reading (sourceLines 0 0 t) "f.hocon" of
        Left refused -> putStrLn ("ValueError: " ++ refused) >> return []
        Right parsed -> do
            showTree 0 (document parsed)
            mapM_ (\f -> putStrLn ("FAULT " ++ show f)) (faultList parsed)
            return (triggered parsed)

-- | RETURN: Parsed, 't' read for 'names', which it may be.
parsedFor :: [String] -> String -> String -> Parsed
parsedFor names t name = either error id (parseFor (Reading names []) (sourceLines 0 0 t) name)

-- | RETURN: IO (); one text read for no variant and three sets.
testVariants :: IO ()
testVariants =
    forM_ [[], ["OS.WINDOWS"], ["OS.WINDOWS", "OS.WINDOWS.10", "OS.WINDOWS.10.SERVER"], ["OS.BSD", "TRANSPORT.UDP"]] $ \names -> do
        found <- runFor "read for " variantText (Reading names [])
        putStrLn ("triggered: " ++ joined found "none")

-- | RETURN: IO (); the faults of sections and declarations, the sets refused.
testVariantFaults :: IO ()
testVariantFaults = do
    forM_ [[], ["OS.LINUX"]] $ \names -> runFor "faults, read for " variantFaultText (Reading names [])
    run "faults of a declaration" declarationFaultText
    forM_ [["OS.LINUX", "OS.WINDOWS"], ["OS.WINDOWS.12"], ["WINDOWS"]] $ \names ->
        runFor "handed in: " variantFaultText (Reading names [])
    banner "a text that declares nothing, read for OS.WINDOWS"
    let parsed = parsedFor ["OS.WINDOWS"] "a: 1\n" "f.hocon"
    showTree 0 (document parsed)
    putStrLn ("faults: " ++ show (length (faultList parsed)) ++ "; triggered: " ++ joined (triggered parsed) "none")

-- | RETURN: IO (); a text's givens extracted and handed to another parse.
testSymbolTables :: IO ()
testSymbolTables = do
    run "the shared text" sharedText
    forM_ [[], ["OS.WINDOWS"]] $ \names -> do
        let table = maybe (error "no givens") id (givens (parsedFor names sharedText "shared.conf"))
        banner ("its givens, read for " ++ joined names "no variant")
        showTree 0 (tableObject table)
        putStrLn ("variants declared: " ++ joined (tableVariants table) "none")
        runFor "handed in, with {test, choice}, read for " usingText
               (Reading names [table, symbolTable [("test", Str "test-a.py"), ("choice", Str "fast")]])
    run "nothing handed in" usingText
    banner "a text without givens"
    putStrLn (maybe "None" (const "a table") (givens (parsedFor [] "a: 1\n" "f.hocon")))

-- | RETURN: IO (); list and variant relations, read for no variant and each one.
testRelations :: IO ()
testRelations = forM_ [[], ["OS.WINDOWS"], ["OS.BSD"], ["OS.LINUX"], ["OS.MACOS"]] $ \names ->
    runFor "read for " relationText (Reading names [])

-- | RETURN: IO (); the faults of relations, the same for every reading.
testRelationFaults :: IO ()
testRelationFaults = forM_ [[], ["OS.LINUX"], ["OS.WINDOWS"], ["OS.SOLARIS"]] $ \names ->
    runFor "faults, read for " relationFaultText (Reading names [])


main :: IO ()
main = hwutRunner "HWUCON parser: annotated tree;"
    [ ("scalars",   testScalars)
    , ("numbers",   testNumbers)
    , ("quoting",   testQuoting)
    , ("structure", testStructure)
    , ("oneline",   testOneline)
    , ("comments",  testComments)
    , ("refused",   testRefused)
    , ("triple",    testTriple)
    , ("unclosed",  testUnclosed)
    , ("fuzz",      testFuzz)
    , ("faults",    testFaults)
    , ("positions", testPositions)
    , ("range",    testRange)
    , ("escapes",  testEscapes)
    , ("operators",testOperators)
    , ("template", testTemplate)
    , ("derived",  testDerived)
    , ("own-keys", testOwnkeys)
    , ("named",   testNamed)
    , ("binding", testBinding)
    , ("blanks", testBlanks)
    , ("paths",   testPaths)
    , ("variants",        testVariants)
    , ("variant-faults",  testVariantFaults)
    , ("symbol-tables",   testSymbolTables)
    , ("relations",       testRelations)
    , ("relation-faults", testRelationFaults)
    ]
