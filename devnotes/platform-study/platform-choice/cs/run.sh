#!/usr/bin/env bash
set -euo pipefail
id=$1 mode=$2 dest=$3
w=$(dirname "$dest")
root=${RUN:-/tmp/p6}
driver="$root/native/cs/driver"
mkdir -p "$w/driver/books"
cp "$driver"/*.cs "$driver"/*.json "$w/driver"
ln -s "$driver"/books/* "$w/driver/books/"
unset CS_BOOK CS_REUSE CS_CACHE
case $id in
 S-*) key=ulsg-base ;;
 V-current-fee*) key=current-2 ;;
 V-guard-year*) key=base-2 ;;
 V-elif-threshold*) key=regression-threshold-2 ;;
 V-elif) key=regression-guard-2 ;;
 M-*|U1) key=myga-base ;;
 V-*|U2) key=amount2-2 ;;
 *-alternate) key=${id%-alternate} ;;
 distinct-new1-3) key=new1-2 ;;
 new4-3) key=new4-2 ;;
 *) key=$id ;;
esac
name=$key
[[ $key == myga-* || $key == ulsg-* ]] || name=${key%-*}
if [[ $id == S-* || $id == V-elif* || $id == V-current-fee* || $id == V-guard-year* ]]; then
    src="$root/screen/C/$key/$mode/artifacts/Source.cs"
    dotnet run --file "$(dirname "$0")/../poc7/NativeEdits.cs" -- "$id" "$src" > "$w/driver/edit-$name.cs"
    if [[ -n ${P7_BOOK:-} ]]; then
        export CS_BOOK="$P7_BOOK"
        mkdir "$w/driver/books/override"
        cp -r "$CS_BOOK"/{data,data.json,refs.json,results.json} "$w/driver/books/override/"
        refs="$w/driver/books/override/refs.json"
        if [[ $id == S-grace ]]; then
            jq '.refs.grace_months.value=3' "$refs" > "$refs.new" && mv "$refs.new" "$refs"
        elif [[ $id == S-tax ]]; then
            jq '.refs.premium_tax_rate.value="0x1.0000000000000p-6"' "$refs" > "$refs.new" && mv "$refs.new" "$refs"
        fi
    fi
    if [[ -n ${P7_REUSE:-} ]]; then
        mkdir -p "$w/out/artifacts/$mode"
        cp -r "$root/screen/C/$P7_REUSE/$mode/artifacts" "$w/out/artifacts/$mode/$name"
        export CS_REUSE=1
    fi
elif [[ $id == *-alternate || $id == distinct-new1-3 || $id == new4-3 ]]; then
    case $id in
        regression-annual-*) book=annual-alternate ;;
        regression-threshold-*) book=threshold-alternate ;;
        distinct-*) book=distinct ;;
        new4-3) book=3 ;;
    esac
    export CS_BOOK="$root/books/$book"
    mkdir "$w/driver/books/override"
    cp -r "$CS_BOOK"/{data,data.json,refs.json} "$w/driver/books/override/"
    jq '{points,T,timing_policies,quantities,calls}' "$CS_BOOK/results.json" > "$w/driver/books/override/results.json"
    if [[ $id != distinct-* ]]; then
        mkdir -p "$w/out/artifacts/$mode"
        cp -r "$root/screen/C/$key/$mode/artifacts" "$w/out/artifacts/$mode/$name"
        export CS_REUSE=1
    fi
elif [[ $id != "$key" ]]; then
    if [[ $key == myga-base ]]; then src=$driver/myga.cs
    else src=$root/screen/C/amount2-2/recursive/artifacts/Source.cs; fi
    dotnet run --file "$(dirname "$0")/../poc7/NativeEdits.cs" -- "$id" "$src" > "$w/driver/edit-$name.cs"
fi
export CS_MODE=$mode CS_REPORT=full
dotnet "$driver/bin/Trial.dll" "$w/driver" "$w/out" "$name"
mv "$w/out/$mode/$key" "$dest"
mv "$w/out/artifacts/$mode/$name" "$w/artifacts"
