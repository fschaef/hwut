-- @hwut {
--     title:      "HWUCON parser: access"
--     build      { framework: "make", target: "%.exe" }
--     choices {
--         positions { requirements: ["test_writing_support.haskell.hwucon_access"] }
--         sources   { requirements: ["test_writing_support.haskell.hwucon_access"] }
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
import           Data.Bits           (shiftR, (.&.))
import           Data.Char           (chr, ord)
import           System.Directory    (getTemporaryDirectory, removeFile)
import           System.IO           (IOMode (..), hClose, hPutStr, hSetBinaryMode, openTempFile, withBinaryFile)

import           Hwucon
import           Hwut.Runner

-- | RETURN: IO (); a section heading printed.
banner :: String -> IO ()
banner label = putStrLn "" >> putStrLn ("--- " ++ label ++ " ---")

-- | RETURN: IO (); the annotated tree, positions included.
showTree :: Int -> Node -> IO ()
showTree indent n = putStr (treeText indent n)

-- | RETURN: String, the annotated tree, positions included, a line each.
treeText :: Int -> Node -> String
treeText indent n = case n of
    ObjectNode entries at ->
        pad ++ "{ at " ++ show at ++ "\n"
        ++ concat [ pad ++ "  key '" ++ key e ++ "' at " ++ show (keyPosition e) ++ " ->\n" ++ treeText (indent + 1) (node e)
                  | e <- entries ]
        ++ pad ++ "}\n"
    ListNode items at -> pad ++ "[ at " ++ show at ++ "\n" ++ concatMap (treeText (indent + 1)) items ++ pad ++ "]\n"
    ScalarNode v at   -> pad ++ show v ++ " (" ++ typeName v ++ ") at " ++ show at ++ "\n"
  where pad = concat (replicate indent "    ")

-- | RETURN: IO (); 'text' parsed, its tree and faults printed.
run :: String -> String -> IO ()
run label t = do
    banner label
    let parsed = parse t "f.hocon" Nothing
    showTree 0 (document parsed)
    mapM_ (\f -> putStrLn ("FAULT " ++ show f)) (faultList parsed)

-- | RETURN: IO (); the same text at its own place and at an offset, printed.
testPositions :: IO ()
testPositions = do
    let t = concat [ "hwut {\n"
                   , "    title: \"T\"\n"
                   , "}" ]
    run "plain: as its own file" t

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
    let parsed = parse t "f.hocon" (Just reading)
    do
            showTree 0 (document parsed)
            mapM_ (\f -> putStrLn ("FAULT " ++ show f)) (faultList parsed)
            return (triggered parsed)

-- | RETURN: Parsed, 't' read for 'names', which it may be.
parsedFor :: [String] -> String -> String -> Parsed
parsedFor names t name = parse t name (Just (Reading names [] Nothing))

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
               (Reading names [table, symbolTable [("test", Str "test-a.py"), ("choice", Str "fast")]] Nothing)
    run "nothing handed in" usingText
    banner "a text without givens"
    putStrLn (maybe "None" (const "a table") (givens (parsedFor [] "a: 1\n" "f.hocon")))

sourceText :: String
sourceText = "name: \"probe\"\n" ++ "city: \"K\xf6ln \x1F600\"\n" ++ "port = 7\n" ++ "last: [1, 2]\n"

-- | RETURN: String, what a reading gave: the tree and the faults, as 'run'
--           prints them.
shown :: Parsed -> String
shown parsed = treeText 0 (document parsed) ++ concat [ "FAULT " ++ show f ++ "\n" | f <- faultList parsed ]

-- | RETURN: String, the bytes of 'text' in UTF-8, a character each.
utf8Bytes :: String -> String
utf8Bytes = concatMap (map chr . encode . ord)
  where
    encode c | c < 0x80    = [c]
             | c < 0x800   = [0xC0 + shiftR c 6, 0x80 + c .&. 0x3F]
             | c < 0x10000 = [0xE0 + shiftR c 12, 0x80 + shiftR c 6 .&. 0x3F, 0x80 + c .&. 0x3F]
             | otherwise   = [0xF0 + shiftR c 18, 0x80 + shiftR c 12 .&. 0x3F, 0x80 + shiftR c 6 .&. 0x3F, 0x80 + c .&. 0x3F]

-- | RETURN: String, the bytes of 'text' in UTF-16 of the byte order 'bigF'
--           says, behind its mark, a character each.
utf16Bytes :: Bool -> String -> String
utf16Bytes bigF text = concatMap (two . ord) ('\xFEFF' : text)
  where
    two c | c < 0x10000 = unit c
          | otherwise   = unit (0xD800 + shiftR (c - 0x10000) 10) ++ unit (0xDC00 + (c - 0x10000) .&. 0x3FF)
    unit u = map chr (if bigF then [shiftR u 8, u .&. 0xFF] else [u .&. 0xFF, shiftR u 8])

-- | RETURN: IO Parsed, the reading of the bytes 'bytes', a character each:
--           they are written to a file, and the file is read as a stream.
--           HASKELL'S 'String' IS CHARACTERS: bytes come by a stream alone.
parseBytes :: String -> IO Parsed
parseBytes bytes = do
    directory    <- getTemporaryDirectory
    (path, out)  <- openTempFile directory "hwucon-sources.tmp"
    hSetBinaryMode out True
    hPutStr out bytes
    hClose out
    parsed <- withBinaryFile path ReadMode (\stream -> parseStream stream "f.hocon" Nothing)
    removeFile path
    return parsed

-- | RETURN: IO (); one text in eighteen forms reads alike, and bytes that are
--           no text are one fault.
testSources :: IO ()
testSources = do
    banner "the text, lines ended by LF, a string"
    let first = shown (parse sourceText "f.hocon" Nothing)
    putStr first
    banner "the same text in every form"
    forM_ [("LF", "\n"), ("CR LF", "\r\n"), ("CR", "\r")] $ \(endName, end) -> do
        let t = concatMap (\c -> if c == '\n' then end else [c]) sourceText
        forms <- sequence
            [ return (parse t "f.hocon" Nothing)
            , parseBytes (utf8Bytes t)
            , parseBytes ("\xEF\xBB\xBF" ++ utf8Bytes t)
            , parseBytes (utf16Bytes False t)
            , parseBytes (utf16Bytes True t)
            , parseBytes (utf8Bytes t) ]
        forM_ (zip ["a string", "UTF-8", "UTF-8 with mark", "UTF-16 LE", "UTF-16 BE", "a stream"] forms) $ \(formName, parsed) ->
            putStrLn (padded 6 endName ++ " " ++ padded 16 formName ++ " "
                      ++ (if shown parsed == first then "as the first" else "DIFFERS:\n" ++ shown parsed))
    banner "bytes that are no text"
    forM_ ["a: 1\nb: \"\xff\"\n", utf16Bytes False "a: 1\nb" ++ "\x00\xd8" ++ "c\x00"] $ \bytes -> do
        parsed <- parseBytes bytes
        mapM_ (\f -> putStrLn ("FAULT " ++ show f)) (faultList parsed)
        putStrLn ("entries: " ++ (case document parsed of { ObjectNode entries _ -> show (length entries); _ -> "0" }))
  where padded n s = s ++ replicate (n - length s) ' '

main :: IO ()
main = hwutRunner "HWUCON parser: access;"
    [ ("positions", testPositions)
    , ("symbol-tables",   testSymbolTables)
    , ("sources",         testSources)
    ]
