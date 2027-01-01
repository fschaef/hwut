# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# THE DEMONSTRATION'S BUILDS. 'make x.exe' compiles 'x.cs' with the test
# support's sources into 'x.out/' -- ITS OWN directory: nothing is shared
# between two targets, so hwut may build several tests at once (services E-210:
# the build runs here, where this Makefile stands) -- and writes the launcher
# 'x.exe'. '$(SUPPORT)/csc.sh' does it with the compiler the .NET SDK holds: no
# project file, no NuGet, no network.
#
# WHERE THE SUPPORT STANDS is said on the ONE line marked below: the variable
# HWUT_SUPPORT_CSHARP, where the environment sets it, else the port in this
# tree.
#______________________________________________________________________________
HWUT_SUPPORT_CSHARP ?= ../../../test_writing/csharp# HWUT-SUPPORT-PATH
#  On Windows the variable holds '\'; make and sh read '/' there too.
SUPPORT = $(subst \,/,$(strip $(HWUT_SUPPORT_CSHARP)))

#  The HWUCON parser, from the package 'hwucon': beside the support, not in it.
HWUCON  = ../../../hwucon/csharp

%.exe: %.cs $(wildcard $(SUPPORT)/*.cs) $(SUPPORT)/csc.sh
	sh $(SUPPORT)/csc.sh $@ $(filter %.cs,$^)

all: $(patsubst %.cs,%.exe,$(wildcard *.cs))

#  The garage alone reads its cases with the HWUCON parser.
garage.exe: $(HWUCON)/Hwucon.cs

clean:
	rm -rf *.exe *.exe.tmp *.out

.PHONY: all clean
