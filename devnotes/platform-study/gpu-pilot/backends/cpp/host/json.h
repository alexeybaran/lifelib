// A minimal JSON reader (objects, arrays, strings, numbers, true/false/null), enough for the prepared inputs'
// data.json. Standard library only.
#pragma once
#include <cstdlib>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

struct JVal {
    enum Kind { NUL, BOOL, NUM, STR, ARR, OBJ } kind = NUL;
    double num = 0;
    bool is_int = false;
    long long inum = 0;
    bool b = false;
    std::string str;
    std::vector<JVal> arr;
    std::map<std::string, JVal> obj;
    const JVal& operator[](const std::string& k) const {
        auto it = obj.find(k);
        if (it == obj.end()) throw std::runtime_error("json: no key " + k);
        return it->second;
    }
    bool has(const std::string& k) const { return obj.count(k) > 0; }
};

class JParser {
    const std::string& s;
    size_t i = 0;
    void ws() { while (i < s.size() && (s[i] == ' ' || s[i] == '\n' || s[i] == '\r' || s[i] == '\t')) ++i; }
    [[noreturn]] void fail(const char* m) { throw std::runtime_error(std::string("json: ") + m + " at " + std::to_string(i)); }
    std::string str() {
        std::string r;
        ++i;
        while (i < s.size() && s[i] != '"') {
            char c = s[i++];
            if (c == '\\') {
                char e = s[i++];
                switch (e) {
                    case 'n': r += '\n'; break;
                    case 't': r += '\t'; break;
                    case 'r': r += '\r'; break;
                    case 'b': r += '\b'; break;
                    case 'f': r += '\f'; break;
                    case 'u': r += '?'; i += 4; break;      // not needed for the inputs' metadata
                    default: r += e;
                }
            } else r += c;
        }
        if (i >= s.size()) fail("unterminated string");
        ++i;
        return r;
    }
public:
    explicit JParser(const std::string& text) : s(text) {}
    JVal value() {
        ws();
        if (i >= s.size()) fail("end of input");
        JVal v;
        char c = s[i];
        if (c == '{') {
            v.kind = JVal::OBJ; ++i; ws();
            if (s[i] == '}') { ++i; return v; }
            for (;;) {
                ws(); if (s[i] != '"') fail("key");
                std::string k = str(); ws();
                if (s[i++] != ':') fail(":");
                v.obj[k] = value(); ws();
                if (s[i] == ',') { ++i; continue; }
                if (s[i] == '}') { ++i; return v; }
                fail("object");
            }
        }
        if (c == '[') {
            v.kind = JVal::ARR; ++i; ws();
            if (s[i] == ']') { ++i; return v; }
            for (;;) {
                v.arr.push_back(value()); ws();
                if (s[i] == ',') { ++i; continue; }
                if (s[i] == ']') { ++i; return v; }
                fail("array");
            }
        }
        if (c == '"') { v.kind = JVal::STR; v.str = str(); return v; }
        if (s.compare(i, 4, "true") == 0) { v.kind = JVal::BOOL; v.b = true; i += 4; return v; }
        if (s.compare(i, 5, "false") == 0) { v.kind = JVal::BOOL; i += 5; return v; }
        if (s.compare(i, 4, "null") == 0) { i += 4; return v; }
        size_t j = i;
        bool integral = true;
        while (j < s.size() && (isdigit((unsigned char)s[j]) || s[j] == '-' || s[j] == '+' || s[j] == '.' || s[j] == 'e' || s[j] == 'E')) {
            if (s[j] == '.' || s[j] == 'e' || s[j] == 'E') integral = false;
            ++j;
        }
        if (s.compare(i, 3, "NaN") == 0) { v.kind = JVal::NUM; v.num = std::strtod("nan", nullptr); i += 3; return v; }
        if (j == i) fail("value");
        std::string t = s.substr(i, j - i);
        v.kind = JVal::NUM;
        v.num = std::strtod(t.c_str(), nullptr);
        v.is_int = integral;
        if (integral) v.inum = std::strtoll(t.c_str(), nullptr, 10);
        i = j;
        return v;
    }
};

inline JVal json_parse(const std::string& text) { JParser p(text); return p.value(); }
