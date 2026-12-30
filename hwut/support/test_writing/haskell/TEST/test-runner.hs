-- @hwut {
--     title:      "Hwut.Runner: a session starts a choice many times, and leaves nothing behind"
--     build      { framework: "make", target: "%.exe" }
--     choices {
--         session { requirements: ["test_writing_support.haskell.runner_session"] }
--         stray   { requirements: ["test_writing_support.haskell.runner_session"] }
--     }
--     execute:    "%( dev.execute ./%.exe %{choice} )"
-- }
--
-- SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
-- _____________________________________________________________________________
--
-- PURPOSE: The runner's interactive mode, driven as hwut drives it. The page
--          starts ITSELF with '--interactive' and speaks the wire:
--
--              DOWN   run files <sink-out> <sink-err>      START_N times
--                     quit
--              UP     done files <status>                  once per start
--                     bye
--
--          'files' is a choice of this program that no header names: it
--          writes and reads twenty files, as a test with files of its own
--          does, and lets the memory be collected while each is open: that
--          is when a handle nobody closed closes its descriptor.
--
-- session  EVERY START ENDS WITH STATUS 0, ITS OUTPUT IN ITS SINK, NOTHING ON
--          ITS ERROR SINK. MEASURED 2026-12-30, before 49024d52: the child of
--          a choice closed the control channel by its descriptor alone; the
--          handle closed that number again when it was collected -- by then
--          a file of the choice: 'Bad file descriptor' in 325 of 3000 starts.
--          MEASURED with this page: the runner before 49024d52 answers
--          'done files 1' to 100 of 100 starts; the one after, 0 of 100.
--
-- stray    THE SESSION LEAVES NO 'hwut_stray_*' FILE BEHIND: it ran with a
--          directory of temporary files of its own, and that is empty after.
--          MEASURED 2026-12-30: every session left one in '/tmp', 1070 on
--          the machine that looked.
--
-- A GOOD FILE HOLDS NO MACHINE FACT: counts and words, no path, no time.
-- _____________________________________________________________________________
module Main (main) where

import Control.Concurrent (yield)
import Control.Monad      (forM, forM_, unless, when)
import Data.List          (isPrefixOf, sort)
import System.Directory   (createDirectoryIfMissing, doesDirectoryExist, doesFileExist,
                           getCurrentDirectory, listDirectory, removeDirectoryRecursive,
                           removeFile)
import System.Environment (getEnvironment, getExecutablePath)
import System.IO
import System.Mem         (performMajorGC)
import System.Process     (CreateProcess (..), StdStream (..), createProcess, proc, waitForProcess)

import Hwut.Runner

-- | The number of starts of the choice 'files' in one session.
startN :: Int
startN = 100

-- | The number of files one start of 'files' writes and reads.
fileN :: Int
fileN = 20

-- | RETURN: IO (); twenty files written, read back and removed in the
--           directory the environment names by HWUT_PROBE_DIR; 'files ok'
--           printed where each read gave what was written.
runFiles :: IO ()
runFiles = do
    environment <- getEnvironment
    let directory = maybe "." id (lookup "HWUT_PROBE_DIR" environment)
    equal <- forM [1 .. fileN] $ \i -> do
        let path = directory ++ "/probe-" ++ show i ++ ".txt"
            text = "line " ++ show i ++ "\n"
        withFile path WriteMode $ \handle -> do
            performMajorGC >> yield
            hPutStr handle text
        got <- withFile path ReadMode $ \handle -> do
            content <- hGetContents handle
            length content `seq` return content
        removeFile path
        return (got == text)
    putStrLn (if and equal then "files ok" else "files DIFFER")

-- | RETURN: IO (FilePath), a directory of this page's own, empty, made anew
--           beside the program; 'name' tells one from another.
scratch :: String -> IO FilePath
scratch name = do
    here <- getCurrentDirectory
    let directory = here ++ "/build-test-runner/" ++ name
    existsF <- doesDirectoryExist directory
    when existsF (removeDirectoryRecursive directory)
    createDirectoryIfMissing True directory
    return directory

-- | RETURN: IO ([String], FilePath, FilePath) -- the UP lines of a session of
--           this program that was told to start 'files' 'n' times and to
--           quit, in directories that are those of the choice 'who' alone
--           (two choices of this page may run at once); the directory of its sinks; the directory it had for
--           temporary files. Sink i is '<sinks>/out-<i>.txt', 'err-<i>.txt'.
session :: String -> Int -> IO ([String], FilePath, FilePath)
session who n = do
    program     <- getExecutablePath
    sinks       <- scratch (who ++ "-sinks")
    temporary   <- scratch (who ++ "-tmp")
    probe       <- scratch (who ++ "-probe")
    environment <- getEnvironment
    let kept = [ (k, v) | (k, v) <- environment, k `notElem` ["TMPDIR", "HWUT_PROBE_DIR"] ]
    (Just down, Just up, _, process) <- createProcess (proc program ["--interactive"])
        { std_in  = CreatePipe
        , std_out = CreatePipe
        , env     = Just (("TMPDIR", temporary) : ("HWUT_PROBE_DIR", probe) : kept)
        }
    forM_ [1 .. n] $ \i ->
        hPutStrLn down ("run files " ++ sinks ++ "/out-" ++ show i ++ ".txt "
                                     ++ sinks ++ "/err-" ++ show i ++ ".txt")
    hPutStrLn down "quit"
    hClose down
    answer <- hGetContents up
    length answer `seq` return ()
    _ <- waitForProcess process
    return (lines answer, sinks, temporary)

-- | RETURN: IO (); what a session of 'startN' starts answered, counted.
runSession :: IO ()
runSession = do
    (upLines, sinks, _) <- session "session" startN
    let done  = length (filter (== "done files 0") upLines)
        other = [ l | l <- upLines, l /= "done files 0", l /= "bye" ]
    outputs <- forM [1 .. startN] $ \i -> readSink (sinks ++ "/out-" ++ show i ++ ".txt")
    errors  <- forM [1 .. startN] $ \i -> readSink (sinks ++ "/err-" ++ show i ++ ".txt")
    putStrLn ("starts:                     " ++ show startN)
    putStrLn ("answered 'done files 0':    " ++ show done)
    putStrLn ("output sinks 'files ok':    " ++ show (length (filter (== "files ok\n<hwut-end>\n") outputs)))
    putStrLn ("error sinks that are empty: " ++ show (length (filter null errors)))
    putStrLn ("last word:                  " ++ (if null upLines then "(none)" else last upLines))
    unless (null other) $ do
        putStrLn "other answers:"
        forM_ (take 5 (sort other)) $ \l -> putStrLn ("    " ++ l)
    let said = filter (not . null) errors
    when (not (null said)) $
        putStrLn ("first word on an error sink: " ++ takeWhile (/= '\n') (head said))

-- | RETURN: IO (String), the text of the file 'path'; "(no file)" where
--           there is none.
readSink :: FilePath -> IO String
readSink path = do
    existsF <- doesFileExist path
    if not existsF then return "(no file)" else do
        text <- readFile path
        length text `seq` return text

-- | RETURN: IO (); what a session left in its directory of temporary files.
runStray :: IO ()
runStray = do
    (upLines, _, temporary) <- session "stray" 3
    left <- listDirectory temporary
    putStrLn ("last word:                  " ++ (if null upLines then "(none)" else last upLines))
    putStrLn ("'hwut_stray_*' left behind: " ++ show (length (filter ("hwut_stray_" `isPrefixOf`) left)))
    putStrLn ("anything else left behind:  " ++ show (length (filter (not . ("hwut_stray_" `isPrefixOf`)) left)))

-- | RETURN: IO (); the mode the command line selects has run.
main :: IO ()
main = hwutRunner "Hwut.Runner: a session starts a choice many times, and leaves nothing behind"
    [ ("session", runSession)
    , ("stray",   runStray)
    , ("files",   runFiles)
    ]
