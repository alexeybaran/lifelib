set -eu
cd "$(dirname "$0")"
source env.sh
d=$(mktemp -d ../verified/build/changeXXXXXX)
mkdir "$d/verified"
cp -r ../verified/roslyn "$d/verified/"
cp -r ../native-study "$d/"
ln -s "$(realpath ../round2)" "$d/round2"
cd "$d/verified/roslyn"
# Edit the supplied model expression and the independent analytic delta only.
# Leave the Roslyn lowerer unchanged.
sed -i '/^string Edit(/s/0.01/0.02/; /double addition =/s/0.01/0.02/' Program.cs
dotnet run -c Release
