#! /bin/sh
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# sh csc.sh <target.exe> <source.cs>...
#
# PURPOSE: BUILD A C# PROGRAM WITH THE .NET SDK ALONE -- no project file, no
#          NuGet, no network: 'dotnet build' asks for all three. The compiler
#          that every SDK holds ('csc.dll') is called as it stands, against the
#          SDK's own reference assemblies.
#
#              <target>.out/<name>.dll     the program
#              <target>.exe                a launcher: 'dotnet exec <that>'
#
#          Each target builds into a directory of its own, so several may be
#          built at once. The launcher is written last: it stands only where
#          the program does.
#
# EXIT:    0, both stand; 1, no SDK of .NET 10 or later; else the compiler's.
#
# 'DOTNET_EnableWriteXorExecute=0': .NET maps its code twice through a file of
# 2 TiB that takes no room, and hwut's cap on a file's size (10 MB) ends the
# program before it starts (powershell PS-1). The setting leaves that file out.
#______________________________________________________________________________
target=$1; shift
stem=${target%.exe}
name=$(basename "$stem")
export DOTNET_EnableWriteXorExecute=0 DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1

#  '10.0.116 [/usr/lib/dotnet/sdk]', one line per SDK, the newest last.
sdk=$(dotnet --list-sdks 2> /dev/null | sed -n 's|^\([0-9][0-9]*\)\([^ ]*\) \[\(.*\)\]$|\1 \3/\1\2|p' \
      | while read -r major path; do [ "$major" -ge 10 ] && echo "$path"; done | tail -n 1)
[ -n "$sdk" ] || { echo "csc.sh: no .NET SDK 10 or later -- 'dotnet --list-sdks' names none" >&2; exit 1; }
framework=$(basename "$sdk"); framework=net${framework%%.*}.0
reference=$(ls -d "$sdk"/../../packs/Microsoft.NETCore.App.Ref/*/ref/"$framework" 2> /dev/null | tail -n 1)
[ -n "$reference" ] || { echo "csc.sh: the SDK '$sdk' has no reference assemblies for $framework" >&2; exit 1; }

rm -rf "$stem.out" "$target"
mkdir -p "$stem.out" || exit 1
for each in "$reference"/*.dll; do echo "-r:\"$each\""; done > "$stem.out/reference.rsp"
dotnet exec "$sdk/Roslyn/bincore/csc.dll" -nologo -noconfig -nostdlib -utf8output -debug:embedded \
       -out:"$stem.out/$name.dll" @"$stem.out/reference.rsp" "$@" || exit $?
#  INVARIANT: no ICU library is wanted, and text compares and prints the same
#  under every locale.
cat > "$stem.out/$name.runtimeconfig.json" << END
{ "runtimeOptions": { "tfm": "$framework",
                      "framework": { "name": "Microsoft.NETCore.App", "version": "${framework#net}.0" },
                      "configProperties": { "System.Globalization.Invariant": true } } }
END
cat > "$target.tmp" << END
#!/bin/sh
# Made by 'csc.sh': runs $name.dll.
export DOTNET_EnableWriteXorExecute=0
exec dotnet exec "\$(dirname "\$0")/$name.out/$name.dll" "\$@"
END
chmod +x "$target.tmp" && mv "$target.tmp" "$target"
