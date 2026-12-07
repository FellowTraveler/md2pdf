# Chooses the Python interpreter for ~/.md2pdf-venv. Sourced by install.sh.
#
# We can't just use whatever `python3` is: faster-whisper's PyAV dependency lags
# new Python releases (no 3.15 wheels as of 2026-11, and the source build fails),
# and Homebrew deletes old versions on upgrade or autoremove, leaving a venv with
# a dangling interpreter. Prefer uv-managed standalone Pythons (isolated from
# Homebrew), then fall back to known-good versions on PATH.
# Override with e.g. MD2PDF_PYTHON_VERSIONS="3.12 3.13".

PYTHON_VERSIONS="${MD2PDF_PYTHON_VERSIONS:-3.13 3.12 3.14}"

find_uv_python() {  # prints path of first uv-managed standalone python3.X from PYTHON_VERSIONS
    command -v uv >/dev/null 2>&1 || return 1
    local version path
    for version in $PYTHON_VERSIONS; do
        path="$(uv python find --managed-python --no-project --system "$version" 2>/dev/null)" && [[ -n "$path" ]] && {
            echo "$path"
            return 0
        }
    done
    return 1
}

find_venv_python() {  # prefers uv-managed standalone Python, then PATH
    find_uv_python && return 0
    local version
    for version in $PYTHON_VERSIONS; do
        command -v "python$version" && return 0
    done
    return 1
}
