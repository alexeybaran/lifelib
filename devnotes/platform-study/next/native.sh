set -eu
cd "$(dirname "$0")"
source env.sh
script=$PWD/discriminate.py
d=$(mktemp -d ../verified/build/nativeXXXXXX)
mkdir "$d/verified"
cp -r ../verified/{roslyn,julia} "$d/verified/"
cp -r ../native-study "$d/"
ln -s "$(realpath ../round2)" "$d/round2"
cd "$d/verified/$1"
if [[ $# == 2 ]]; then python "$script" "$1"; fi
if [[ $1 == roslyn ]]; then dotnet run -c Release; else
julia --startup-file=no semantic.jl >actual
diff -u semantic.json actual
julia --startup-file=no reject.jl
python run.py
fi
