// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer

//go:build windows

package hwutrunner

import (
	"os"
)

// strayStandardStreams
//
// RETURN: (*os.File, nil), the original stdout -- the UP channel -- where
// 'os.Stdout' and 'os.Stderr' now are a stray sink ('NUL'), so output of
// Go code outside a running choice never enters the protocol; (nil,
// error), else. WINDOWS HAS NO 'dup2' (intend/59 N-33): the variables are
// replaced, not the descriptors.
func strayStandardStreams() (*os.File, error) {
	control := os.Stdout
	stray, err := os.OpenFile(os.DevNull, os.O_WRONLY, 0)
	if err == nil {
		os.Stdout, os.Stderr = stray, stray
	}
	return control, nil
}
