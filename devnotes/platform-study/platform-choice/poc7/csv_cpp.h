// PoC 7 CPU reader. The staged product Data code fills memory instead of writing
// data.json and a directory of binaries. Shape and order come from the compiled plan.
#pragma once
#include <charconv>
#include <set>
#include <type_traits>
#include "table.h"

namespace dl {
inline std::vector<i64> point_ids(const Table& t) {
    std::set<i64> seen;
    std::vector<i64> ids;
    for (auto& raw : t.str("point_id")) {
        const auto text = trim(raw);
        i64 id;
        const char* end = text.data() + text.size();
        auto parsed = std::from_chars(text.data(), end, id);
        if (parsed.ec != std::errc{} || parsed.ptr != end || !seen.insert(id).second)
            throw std::runtime_error("invalid or duplicate point_id: " + text);
        ids.push_back(id);
    }
    return ids;
}

class Prepared {
    HostBook book;
public:
    Prepared() {
        book.arrs.resize(META_FIELDS_N);
        book.nrows = META_P;
    }
    template<class T> void put(const std::string& name, const Arr<T>& value) {
        for (int i = 0; i < META_FIELDS_N; ++i) {
            const auto& field = META_FIELDS[i];
            if (name != field.name) continue;
            auto& dst = book.arrs[i];
            if (!dst.empty() || value.shape != CSV_SHAPES.at(i) || field.is_single ||
                field.is_int != std::is_same_v<T, i64>)
                throw std::runtime_error("CSV field incompatible with compiled schema: " + name);
            if (name == "policy_count")
                for (auto n : value.v)
                    if (!std::isfinite(n) || n < 0) throw std::runtime_error("invalid policy_count");
            dst.resize(value.v.size() * sizeof(T));
            std::memcpy(dst.data(), value.v.data(), dst.size());
            return;
        }
        // Some Data columns are unused in a particular Projection.
    }
    void scalar(const std::string& name, i64 value) { put(name, I64({}, value)); }
    HostBook finish() {
        for (int i = 0; i < META_FIELDS_N; ++i) {
            if (book.arrs[i].empty())
                throw std::runtime_error(std::string("missing CSV field: ") + META_FIELDS[i].name);
            book.words.push_back((uintptr_t)book.arrs[i].data());
        }
        book.words.push_back(book.nrows);
        return std::move(book);
    }
};

inline std::string products_dir() {
    const char* root = std::getenv("POC7_CSV_ROOT");
    if (!root || !*root) throw std::runtime_error("CSV binary requires POC7_CSV_ROOT");
    return root;
}
}  // namespace dl
