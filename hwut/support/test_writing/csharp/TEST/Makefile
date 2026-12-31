# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# The C# test applications. 'make test-x.exe' compiles 'test-x.cs' with the
# support's sources into 'test-x.out/' and writes the launcher 'test-x.exe'
# ('../csc.sh': the SDK's compiler, no project file, no NuGet). Every target has
# a directory of its own, so hwut may build several at once (services E-210).
#______________________________________________________________________________
SUPPORT = ..
SOURCE  = $(wildcard $(SUPPORT)/*.cs)

%.exe: %.cs $(SOURCE) $(SUPPORT)/csc.sh
	sh $(SUPPORT)/csc.sh $@ $< $(SOURCE)

all: $(patsubst %.cs,%.exe,$(wildcard test-*.cs))

clean:
	rm -rf *.exe *.exe.tmp *.out

.PHONY: all clean
