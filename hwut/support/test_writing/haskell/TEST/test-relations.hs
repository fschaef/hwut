-- @hwut {
--     title:      "HWUCON parser: relations"
--     build      { framework: "make", target: "%.exe" }
--     choices {
--         own-keys  { requirements: ["test_writing_support.haskell.hwucon_relations"] }
--         derived   { requirements: ["test_writing_support.haskell.hwucon_relations"] }
--         template  { requirements: ["test_writing_support.haskell.hwucon_relations"] }
--         relations         { requirements: ["test_writing_support.haskell.hwucon_relations"] }
--         relation-faults   { requirements: ["test_writing_support.haskell.hwucon_relations"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The Haskell port of 'python/TEST/test-relations.py', choice for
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

-- | RETURN: IO (); list and variant relations, read for no variant and each one.
testRelations :: IO ()
testRelations = forM_ [[], ["OS.WINDOWS"], ["OS.BSD"], ["OS.LINUX"], ["OS.MACOS"]] $ \names ->
    runFor "read for " relationText (Reading names [])

-- | RETURN: IO (); the faults of relations, the same for every reading.
testRelationFaults :: IO ()
testRelationFaults = forM_ [[], ["OS.LINUX"], ["OS.WINDOWS"], ["OS.SOLARIS"]] $ \names ->
    runFor "faults, read for " relationFaultText (Reading names [])


main :: IO ()
main = hwutRunner "HWUCON parser: relations;"
    [ ("template", testTemplate)
    , ("derived",  testDerived)
    , ("own-keys", testOwnkeys)
    , ("relations",       testRelations)
    , ("relation-faults", testRelationFaults)
    ]
