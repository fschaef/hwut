-- @hwut {
--     title:      "HWUCON parser: access"
--     build      { framework: "make", target: "%.exe" }
--     choices {
--         positions { requirements: ["test_writing_support.haskell.hwucon_access"] }
--         symbol-tables     { requirements: ["test_writing_support.haskell.hwucon_access"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The Haskell port of 'python/TEST/test-access.py', choice for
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

-- | RETURN: IO (); the same text at its own place and at an offset, printed.
testPositions :: IO ()
testPositions = do
    let t = concat [ "hwut {\n"
                   , "    title: \"T\"\n"
                   , "}" ]
    run "plain: as its own file" t
    runWith "offset: same text, region begins at line 40, 3 columns stripped" 39 3 t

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

main :: IO ()
main = hwutRunner "HWUCON parser: access;"
    [ ("positions", testPositions)
    , ("symbol-tables",   testSymbolTables)
    ]
