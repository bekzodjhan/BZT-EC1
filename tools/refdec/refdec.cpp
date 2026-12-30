// Independent BZT-A21H v1.4 decoder — roadmap Phase 3.
//
// Written from `spec/a21h14.json` (the normative document), not from the Python engine and not
// from `csrc/`. Two deliberate differences from both existing implementations:
//
//   * integer only. Every finite value of this format is sig * 2^exp with sig < 2^51 and
//     -148 <= exp <= 106, so the decoder never touches a floating-point type. A double-based
//     decoder cannot distinguish a correct answer from a value that merely rounds to it.
//   * the grid geometry is recomputed from the level index, not looked up.
//
// Output, one code per line: `<sig> <exp>` for a finite value, `inf`, `-inf`, `nan` otherwise.
// The Python side turns `sig * 2^exp` into a Fraction and compares exactly.
//
// Build:  g++ -O2 -std=c++17 -o tools/refdec/refdec tools/refdec/refdec.cpp
// Use:    tools/refdec/refdec 0x00400000 ...        one code per argument
//         tools/refdec/refdec --stdin               codes from stdin, one per line
//         tools/refdec/refdec --sweep 0 1000000     a range of codes

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <string>
#include <iostream>

namespace {

// --- constants from spec/a21h14.json ----------------------------------------------------------
constexpr int kBits = 32;
constexpr int kClassShift = 29;         // class occupies bits 30..29
constexpr int kM = 21;                  // BODY significand bits
constexpr int kE = 8;                   // BODY exponent bits
constexpr int kBias = 127;
constexpr int kEmax = 255;              // reserved: infinity
constexpr int kF = 22;                  // fraction index bits of a ring payload
constexpr int kHullShift = 5;           // hull levels = 2^5
constexpr int kHullMantissa = kF - 1 - kHullShift;   // 16 bits inside a half cell

enum { CLASS_HULL = 0, CLASS_BODY = 1, CLASS_UNIFORM = 2, CLASS_NAN = 3 };

struct Value {
    bool finite = false;
    bool negative = false;
    bool nan = false;
    bool infinite = false;
    int64_t sig = 0;      // |value| = sig * 2^exp
    int exp = 0;
};

Value decode_body(bool negative, uint32_t payload) {
    const uint32_t e = payload >> kM;
    const uint32_t m = payload & ((1u << kM) - 1);
    Value v;
    v.negative = negative;
    if (e == kEmax) {                      // the reserved exponent is infinity, m canonical
        v.infinite = true;
        return v;
    }
    v.finite = true;
    if (e == 0) {                          // subnormal: m * 2^(1 - bias - M)
        v.sig = m;
        v.exp = 1 - kBias - kM;
    } else {                               // normal: (2^M + m) * 2^(e - bias - M)
        v.sig = (1 << kM) + m;
        v.exp = static_cast<int>(e) - kBias - kM;
    }
    return v;
}

Value decode_ring(bool negative, uint32_t payload, bool uniform) {
    const uint32_t n = payload >> kF;
    const uint32_t r = payload & ((1u << kF) - 1);
    Value v;
    v.negative = negative;
    v.finite = true;
    if (uniform) {                         // u = r / 2^F  ->  value = (n*2^F + r) / 2^F
        v.sig = (static_cast<int64_t>(n) << kF) + r;
        v.exp = -kF;
        return v;
    }
    // Hull grid. r = 0 is the exact-integer code by convention.
    if (r == 0) {                          // exact integer: value = n
        v.sig = n;
        v.exp = 0;
        return v;
    }
    const int half = 1 << (kF - 1);        // r >= half means "on the other side of the centre"
    const bool side = r >= half;
    const int j = side ? (half - 1) - static_cast<int>(r - half) : static_cast<int>(r);
    const int level = (1 << kHullShift) - 1 - (j >> kHullMantissa);
    const int m = j & ((1 << kHullMantissa) - 1);
    // d = (2^mantissa + m) * 2^-(level + 2 + mantissa), and u = d or 1 - d.
    const int denom = level + 2 + kHullMantissa;
    int64_t dnum = (static_cast<int64_t>(1) << kHullMantissa) + m;
    int64_t unum = side ? (static_cast<int64_t>(1) << denom) - dnum : dnum;
    // value = n + u = (n * 2^denom + unum) * 2^-denom
    v.sig = (static_cast<int64_t>(n) << denom) + unum;
    v.exp = -denom;
    return v;
}

Value decode(uint32_t code) {
    const bool negative = (code >> (kBits - 1)) != 0;
    const uint32_t cls = (code >> kClassShift) & 3u;
    const uint32_t payload = code & ((1u << kClassShift) - 1);
    switch (cls) {
        case CLASS_NAN: { Value v; v.nan = true; return v; }
        case CLASS_BODY: return decode_body(negative, payload);
        case CLASS_UNIFORM: return decode_ring(negative, payload, true);
        default: return decode_ring(negative, payload, false);
    }
}

void print(const Value& v) {
    if (v.nan) { std::fputs("nan\n", stdout); return; }
    if (v.infinite) { std::fputs(v.negative ? "-inf\n" : "inf\n", stdout); return; }
    // normalise: strip trailing zero bits so the Python comparison sees a canonical pair
    int64_t sig = v.sig;
    int exp = v.exp;
    if (sig == 0) { std::fputs("0 0\n", stdout); return; }
    while ((sig & 1) == 0) { sig >>= 1; ++exp; }
    std::printf("%s%lld %d\n", v.negative ? "-" : "", static_cast<long long>(sig), exp);
}

}  // namespace

int main(int argc, char** argv) {
    if (argc > 1 && std::strcmp(argv[1], "--sweep") == 0) {
        if (argc != 4) { std::fputs("usage: --sweep <from> <to>\n", stderr); return 2; }
        const uint64_t from = std::strtoull(argv[2], nullptr, 0);
        const uint64_t to = std::strtoull(argv[3], nullptr, 0);
        for (uint64_t c = from; c < to; ++c) print(decode(static_cast<uint32_t>(c)));
        return 0;
    }
    if (argc > 1 && std::strcmp(argv[1], "--stdin") == 0) {
        std::string line;
        while (std::getline(std::cin, line)) {
            if (line.empty()) continue;
            print(decode(static_cast<uint32_t>(std::strtoul(line.c_str(), nullptr, 0))));
        }
        return 0;
    }
    for (int i = 1; i < argc; ++i) {
        print(decode(static_cast<uint32_t>(std::strtoul(argv[i], nullptr, 0))));
    }
    return 0;
}
