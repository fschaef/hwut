# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# THE DEMONSTRATION'S PROGRAMS: 'x.exe' from 'x.hs', compiled by 'ghc --make'
# with the support modules it imports. hwut builds a test where this
# Makefile stands (services E-210), several tests at once: NOTHING IS SHARED
# BETWEEN TWO TARGETS -- each compiles its own copy of every module it
# imports into 'build-<stem>/' ('-outputdir').
#
#     demo.exe chamber.exe door.exe garage.exe build.exe shop.exe
#                       the tests -- hwut builds each by its header's 'build'
#     fixture.exe producer.exe
#                       helpers -- 'on_entry' in 'hwut.conf' builds them,
#                       and 'shop.exe', which 'delivery.json' is executed by
#
# WHERE THE HASKELL TEST SUPPORT STANDS is said on the ONE line below: GHC
# has no variable of the environment for a source directory to import from,
# so the variable HWUT_SUPPORT_HASKELL says it, where the environment sets it
# ('?=': the environment wins); the port beside this demonstration else.
#
# '-dynamic' links GHC's shared boot libraries (an executable of some 300 KB,
# not 14 MB: below a run's default file cap); '-package-env -': no
# environment file of the user's changes the packages; '-threaded' where a
# program runs threads of its own.
#______________________________________________________________________________
HWUT_SUPPORT_HASKELL ?= ../../../test_writing/haskell    # HWUT-SUPPORT-PATH
GHC      ?= ghc
GHCFLAGS ?= -O0 -v0
SUPPORT   = $(strip $(HWUT_SUPPORT_HASKELL))
#  The HWUCON parser, from the package 'hwucon': beside the support, not in it.
HWUCON    = ../../../hwucon/haskell
LIBRARY   = $(wildcard $(SUPPORT)/Hwut/*.hs)
GHC_ALL   = $(GHCFLAGS) -dynamic -package-env - -i$(SUPPORT) -outputdir build-$* -o $@

%.exe: %.hs
	$(GHC) $(GHC_ALL) $<

#  Threads of their own: the threaded runtime.
build.exe producer.exe: %.exe: %.hs ClockRandom.hs
	$(GHC) $(GHC_ALL) -threaded $<

#  'demo.exe' takes the stream of 'clusters' from the support.
demo.exe: %.exe: %.hs ClockRandom.hs $(LIBRARY)
	$(GHC) $(GHC_ALL) -threaded $<

chamber.exe: %.exe: %.hs ClockRandom.hs $(LIBRARY)
	$(GHC) $(GHC_ALL) $<

garage.exe: %.exe: %.hs $(LIBRARY) $(HWUCON)/Hwucon.hs
	$(GHC) $(GHC_ALL) -i$(HWUCON) $<

#  SQLite, by the C library ('Sqlite.hs' binds it).
shop.exe fixture.exe: %.exe: %.hs Sqlite.hs
	$(GHC) $(GHC_ALL) -threaded $< -lsqlite3

all: demo.exe chamber.exe door.exe garage.exe build.exe shop.exe \
     fixture.exe producer.exe

clean:
	rm -rf *.exe build-*

.PHONY: all clean
