// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer

//go:build unix

package hwutrunner

import (
	"os"
	"syscall"
)

// strayStandardStreams
//
// RETURN: (*os.File, nil), the original stdout -- the UP channel -- where
// fd 1 and fd 2 now point at a stray sink, so output outside a running
// choice never enters the protocol; (nil, error), else.
func strayStandardStreams() (*os.File, error) {
	controlFd, err := syscall.Dup(1)
	if err != nil {
		return nil, err
	}
	if stray, err := os.CreateTemp("", "hwut_stray_*.txt"); err == nil {
		// THE FILE HAS NO NAME ANY MORE once it is open: nobody reads it, and none is left behind, however the session ends.
		os.Remove(stray.Name())
		syscall.Dup3(int(stray.Fd()), 1, 0)
		syscall.Dup3(int(stray.Fd()), 2, 0)
		stray.Close()
	}
	return os.NewFile(uintptr(controlFd), "control"), nil
}
