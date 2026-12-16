SDK=${SDK:-/workspace/sdk}
export PATH="$SDK/dn:$SDK/jl/bin:$SDK/rs/bin:$SDK/bin:$PATH"
export DOTNET_CLI_HOME="$SDK/home" JULIA_DEPOT_PATH="$SDK/depot" DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1
export HOME="$SDK/home" TMPDIR="$SDK/home" DOTNET_EnableDiagnostics=0
export PATH="$SDK/mojo/bin:$SDK/codon/bin:$PATH" MODULAR_HOME="$SDK/mojo/modular"
export PYTHONPATH="$SDK/mojo:${PYTHONPATH:-}"
