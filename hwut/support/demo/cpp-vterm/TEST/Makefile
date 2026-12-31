# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# The terminal demonstration's C++ applications, each built WHOLE from its
# source and, where it uses hwut's test support, the C++ support sources it
# needs and the C modules they wrap. hwut runs this Makefile HERE (services E-210), one
# 'make <stem>.exe' per test, several at once: no file is shared between two
# targets -- a target's C objects go to '<target>.o.d', removed after the
# link.
#
# WHERE THE SUPPORT STANDS is said on the ONE line marked below: the variable
# HWUT_SUPPORT_CPP, where the environment sets it, else the port in this
# clone. The C modules stand beside it, in '../c' of it (the C++ port wraps
# them; README.txt, MAKE IT IMPORTABLE).
#______________________________________________________________________________
HWUT_SUPPORT_CPP ?= ../../../test_writing/cpp# HWUT-SUPPORT-PATH
#  '/' FOR '\': a Windows path from the environment reaches the shell of
#  'build' below, which takes a backslash for an escape (intend/59 N-33).
SUPPORT   = $(subst \,/,$(strip $(HWUT_SUPPORT_CPP)))
C_SUPPORT = $(SUPPORT)/../c

CXX      ?= g++
CC       ?= cc
CXXFLAGS ?= -std=c++17 -O1 -Wall -Wextra -Wno-unused-parameter
CFLAGS   ?= -std=c99 -O1 -Wall -Wextra -Wno-unused-parameter

# $(call build,<libraries>): the C sources among the prerequisites compiled
# as C into '$@.o.d', then linked with the C++ sources among them.
define build
	rm -rf $@.o.d && mkdir $@.o.d
	for c in $(filter %.c,$^); do \
	    $(CC) $(CFLAGS) -c $$c -o $@.o.d/$$(basename $$c .c).o || { rm -rf $@.o.d; exit 1; }; \
	done
	$(CXX) $(CXXFLAGS) -I$(SUPPORT) -o $@ $(filter %.cpp,$^) $$(ls $@.o.d/*.o 2>/dev/null) $(1) || { rm -rf $@.o.d; exit 1; }
	rm -rf $@.o.d
endef

#  NO SUPPORT: the application alone.
viewer.exe: %.exe: %.cpp
	$(call build,-pthread)

#  'viewer.exe' is the program the screen test runs: built with it, by it alone.
screen.exe: screen.cpp $(SUPPORT)/hwut_vterm.cpp $(C_SUPPORT)/hwut_vterm.c | viewer.exe
	$(call build,-lm -ldl -lutil)

clean:
	rm -rf *.exe *.o.d

.PHONY: clean
