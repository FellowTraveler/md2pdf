# macOS Keychain helpers for md2pdf secrets.
# Service lookup order: md2pdf:<NAME> (saved by install.sh), then apikey:<NAME>.

KEYCHAIN_SERVICE_PREFIXES="${MD2PDF_KEYCHAIN_PREFIXES:-md2pdf apikey}"
SECURITY_BIN="${MD2PDF_SECURITY_BIN-/usr/bin/security}"

keychain_get() {  # keychain_get NAME — prints secret to stdout if found
    local name="$1" prefix val
    [[ -n "$SECURITY_BIN" && -x "$SECURITY_BIN" ]] || return 1
    for prefix in $KEYCHAIN_SERVICE_PREFIXES; do
        val="$("$SECURITY_BIN" find-generic-password -a "$USER" -s "${prefix}:${name}" -w 2>/dev/null)" \
            && [[ -n "$val" ]] && { printf '%s\n' "$val"; return 0; }
    done
    return 1
}

keychain_has() {  # keychain_has NAME — exits 0 if secret exists in Keychain
    local name="$1" prefix
    [[ -n "$SECURITY_BIN" && -x "$SECURITY_BIN" ]] || return 1
    for prefix in $KEYCHAIN_SERVICE_PREFIXES; do
        "$SECURITY_BIN" find-generic-password -a "$USER" -s "${prefix}:${name}" >/dev/null 2>&1 && return 0
    done
    return 1
}

keychain_set() {  # keychain_set NAME VALUE — stores secret under md2pdf:<NAME> via stdin
    local name="$1" value="$2"
    local service="md2pdf:${name}" hex_val
    [[ -n "$SECURITY_BIN" && -x "$SECURITY_BIN" ]] || return 1
    hex_val="$(printf '%s' "$value" | /usr/bin/xxd -p | tr -d '\n')"
    printf 'add-generic-password -U -a %s -s %s -l %s -T /usr/bin/security -X %s\n' \
        "$USER" "$service" "$service" "$hex_val" | "$SECURITY_BIN" -i >/dev/null
}
