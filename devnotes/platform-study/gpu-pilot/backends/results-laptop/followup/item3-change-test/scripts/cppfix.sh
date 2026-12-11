F=$(dirname "$(readlink -f "$0")")
cp $F/ct.py ~/ctest/tools/
cd ~/ctest/tools
mkdir -p ~/ctest/results/A/myga/stale && cp ~/ctest/results/A/myga/cpp-gb32.json ~/ctest/results/A/myga/cpp-gr32.json ~/ctest/results/A/myga/stale/
python3 ct.py A myga platform cpp lb32,gb32,gr32
