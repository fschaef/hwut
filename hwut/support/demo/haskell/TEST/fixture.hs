-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.
--
--     fixture.exe open           a fresh 'TMP/stock.txt', stocked as below,
--                                an empty 'TMP/journal.txt' and an empty
--                                'TMP/frame.log' ('on_entry', and
--                                'hwut.execute fixture open')
--     fixture.exe close          the three removed ('on_exit')
--     fixture.exe check <when> <app> [<choice>]
--                                'when' is 'before' or 'after': whether the
--                                stock adds up around the test run '<app>
--                                <choice>', appended to 'TMP/frame.log'
--                                ('on_before_test', 'on_after_test')
--
-- 'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
-- which hwut sets for the run the check stands around; a test without
-- choices has none. 'check' concerns the shop's tests alone. The stock
-- ADDS UP where every item's quantity is its opening quantity plus every
-- movement of the journal. 'check' needs no lock:
-- hwut runs it inside the test run it stands around, and 'collision'
-- keeps the shop's two writers apart.
--
-- 'on_entry' builds this program before it runs it ('make fixture.exe').
-- _____________________________________________________________________________
module Main (main) where

import Control.Monad      (forM_, when)
import System.Directory   (createDirectoryIfMissing, doesFileExist, removeFile)
import System.Environment (getArgs, getExecutablePath)
import System.Exit        (ExitCode (..), exitWith)
import System.FilePath    (takeDirectory, (</>))
import System.IO          (hPutStrLn, stderr)
import Text.Printf        (printf)

openingList :: [(String, Int)]
openingList = [("apple", 10), ("pear", 5), ("plum", 5)]

shopTestList :: [String]
shopTestList = ["delivery.json", "shop.hs"]

-- | RETURN: IO FilePath, the file 'name' in 'TMP/' beside this program.
inTmp :: String -> IO FilePath
inTmp name = (\self -> takeDirectory self </> "TMP" </> name) <$> getExecutablePath

stockPath, journalPath, logPath :: IO FilePath
stockPath   = inTmp "stock.txt"      -- 'item quantity'
journalPath = inTmp "journal.txt"    -- 'item change source'
logPath     = inTmp "frame.log"

-- | RETURN: IO (); 'path' removed where it stands.
removeIfThere :: FilePath -> IO ()
removeIfThere path = doesFileExist path >>= \there -> when there (removeFile path)

-- | RETURN: IO (); the opening stock, an empty journal and an empty log written.
openShop :: IO ()
openShop = do
    stock <- stockPath
    createDirectoryIfMissing True (takeDirectory stock)
    writeFile stock (unlines [ item ++ " " ++ show qty | (item, qty) <- openingList ])
    forM_ [journalPath, logPath] (>>= \path -> writeFile path "")

-- | RETURN: IO (); stock, journal and log removed.
closeShop :: IO ()
closeShop = forM_ [stockPath, journalPath, logPath] (>>= removeIfThere)

-- | RETURN: IO [(String, Int)], the first two words of every line of 'path'.
rows :: FilePath -> IO [(String, Int)]
rows path = (\text -> [ (item, number n) | item : n : _ <- map words (lines text) ]) <$> readFile path
  where number n = read (dropWhile (== '+') n)

-- | RETURN: IO Bool, True if every item's stock is its opening quantity plus
--           its journal's movements; False, else.
addsUp :: IO Bool
addsUp = do
    stock   <- stockPath   >>= rows
    journal <- journalPath >>= rows
    return (and [ lookup item stock == Just (qty + sum [ n | (i, n) <- journal, i == item ])
                | (item, qty) <- openingList ])

-- | RETURN: IO (); one line appended to the log for a shop test run.
check :: String -> String -> String -> IO ()
check when' test choice = when (test `elem` shopTestList) $ do
    path <- logPath
    ok   <- addsUp
    let runName = unwords (words (test ++ " " ++ choice))
    appendFile path (printf "%-6s %-15s %s\n" when' runName
                            (if ok then "stock adds up" else "STOCK BROKEN" :: String))

-- | RETURN: IO (); the command the command line names, done; exit 2 where
--           none is named.
main :: IO ()
main = do
    arguments <- getArgs
    case arguments of
        ["open"]                  -> openShop
        ["close"]                 -> closeShop
        ["check", w, t]           -> check w t ""
        ["check", w, t, c]        -> check w t c
        _ -> do
            hPutStrLn stderr "usage: fixture.exe open | close | check before|after <app> <choice>"
            exitWith (ExitFailure 2)
