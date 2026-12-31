# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# THE TERMINAL DEMONSTRATION'S PROGRAMS, each built WHOLE from its source and
# the support modules it needs (services E-210).
#
#     screen.exe        the test -- hwut builds it by its header's 'build'
#     viewer.exe        the program 'screen.exe' runs: built with it
#
# WHERE THE C TEST SUPPORT STANDS is said on the ONE line below: the variable
# HWUT_SUPPORT_C, where the environment sets it; the clone's port else.
#______________________________________________________________________________
HWUT_SUPPORT_C ?= ../../../test_writing/c    # HWUT-SUPPORT-PATH
CC      ?= cc
CFLAGS  ?= -std=c99 -O1 -Wall -Wextra -Wno-unused-parameter
SUPPORT  = $(strip $(HWUT_SUPPORT_C))
HEADER   = $(wildcard $(SUPPORT)/*.h)
COMPILE  = $(CC) $(CFLAGS) -I$(SUPPORT) -o $@

viewer.exe: viewer.c
	$(COMPILE) $<

screen.exe: screen.c viewer.exe $(SUPPORT)/hwut_vterm.c $(HEADER)
	$(COMPILE) $< $(SUPPORT)/hwut_vterm.c -lm -ldl -lutil

clean:
	rm -f *.exe

.PHONY: clean
