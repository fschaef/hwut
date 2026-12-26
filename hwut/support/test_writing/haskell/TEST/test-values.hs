-- @hwut {
--     title:      "HWUCON parser: values"
--     build      { framework: "make", target: "%.exe" }
--     choices {
--         escapes   { requirements: ["test_writing_support.haskell.hwucon_values"] }
--         operators { requirements: ["test_writing_support.haskell.hwucon_values"] }
--         range     { requirements: ["test_writing_support.haskell.hwucon_values"] }
--         numbers   { requirements: ["test_writing_support.haskell.hwucon_values"] }
--         quoting   { requirements: ["test_writing_support.haskell.hwucon_values"] }
--         scalars   { requirements: ["test_writing_support.haskell.hwucon_values"] }
--         triple    { requirements: ["test_writing_support.haskell.hwucon_values"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The Haskell port of 'python/TEST/test-values.py', choice for
--          choice, held against its GOOD files by '.link'.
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

main :: IO ()
main = hwutRunner "HWUCON parser: values;"
    [ ("scalars",   testScalars)
    , ("numbers",   testNumbers)
    , ("quoting",   testQuoting)
    , ("triple",    testTriple)
    , ("range",    testRange)
    , ("escapes",  testEscapes)
    , ("operators",testOperators)
    ]
