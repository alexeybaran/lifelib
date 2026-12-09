import sys
import lib_e3

res = lib_e3.run(sys.argv[1] if len(sys.argv) > 1 else 'user/e3/r1.toml')
