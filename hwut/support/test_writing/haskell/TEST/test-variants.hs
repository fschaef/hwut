-- @hwut {
--     title:      "HWUCON parser: variants"
--     build      { framework: "make", target: "%.exe" }
--     choices {
--         "variants"        { requirements: ["test_writing_support.haskell.hwucon_variants"] }
--         variant-faults    { requirements: ["test_writing_support.haskell.hwucon_variants"] }
--     }
--     interactive: true
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The Haskell port of 'python/TEST/test-variants.py', choice for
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

-- | RETURN: String, the names, ', ' between them; 'none' where there are none.
joined :: [String] -> String -> String
joined names none = if null names then none else intercalate ", " names

-- | RETURN: IO [String], the variants that triggered -- [] where the reading was
--           refused; 't' is read for 'reading' and printed as 'run' prints it.
runFor :: String -> String -> Reading -> IO [String]
runFor label t reading = do
    banner (label ++ joined (variantSet reading) "no variant")
    let parsed = parse t "f.hocon" (Just reading)
    do
            showTree 0 (document parsed)
            mapM_ (\f -> putStrLn ("FAULT " ++ show f)) (faultList parsed)
            return (triggered parsed)

-- | RETURN: Parsed, 't' read for 'names', which it may be.
parsedFor :: [String] -> String -> String -> Parsed
parsedFor names t name = parse t name (Just (Reading names [] Nothing))

-- | RETURN: IO (); one text read for no variant and three sets.
testVariants :: IO ()
testVariants =
    forM_ [[], ["OS.WINDOWS"], ["OS.WINDOWS", "OS.WINDOWS.10", "OS.WINDOWS.10.SERVER"], ["OS.BSD", "TRANSPORT.UDP"]] $ \names -> do
        found <- runFor "read for " variantText (Reading names [] Nothing)
        putStrLn ("triggered: " ++ joined found "none")

-- | RETURN: IO (); the faults of sections and declarations, the sets refused.
testVariantFaults :: IO ()
testVariantFaults = do
    forM_ [[], ["OS.LINUX"]] $ \names -> runFor "faults, read for " variantFaultText (Reading names [] Nothing)
    run "faults of a declaration" declarationFaultText
    forM_ [["OS.LINUX", "OS.WINDOWS"], ["OS.WINDOWS.12"], ["WINDOWS"]] $ \names ->
        do
            banner ("handed in: " ++ joined names "no variant")
            let parsed = parse variantFaultText "f.hocon" (Just (Reading names [] Nothing))
            mapM_ (\f -> putStrLn ("FAULT " ++ show f)) (faultList parsed)
            putStrLn ("entries: " ++ show (entryCount (document parsed)))
    banner "a text that declares nothing, read for OS.WINDOWS"
    let parsed = parsedFor ["OS.WINDOWS"] "a: 1\n" "f.hocon"
    showTree 0 (document parsed)
    putStrLn ("faults: " ++ show (length (faultList parsed)) ++ "; triggered: " ++ joined (triggered parsed) "none")

-- | RETURN: Int, the number of entries of an object; 0 for anything else.
entryCount :: Node -> Int
entryCount (ObjectNode entries _) = length entries
entryCount _                      = 0

main :: IO ()
main = hwutRunner "HWUCON parser: variants;"
    [ ("variants",        testVariants)
    , ("variant-faults",  testVariantFaults)
    ]
