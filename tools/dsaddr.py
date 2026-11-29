#!/usr/bin/env python3
"""
dsaddr.py -- rewrite a matched source's fixed DS addresses for the host.

A matched file reaches DS hardware and fixed RAM through casts of integer
literals to pointers (`*(vu16 *)0x04000208 = 1`).  On a host those are wild
pointers.  This tool copies a matched source into the build tree and turns
every cast of an integer literal whose value lies in a DS region
(0x02000000-0x07FFFFFF) into a call of sdk/dsmem.h's translator:

    (vu16 *)0x04000208            ->  ((vu16 *)bw_ds_ptr(0x04000208u))
    (volatile u32 *)(0x04000000)  ->  ((volatile u32 *)bw_ds_ptr(0x04000000u))
    (u8 *)(0x06000000 + off)      ->  ((u8 *)bw_ds_ptr(0x06000000 + off))

docs/boot.md, "Fixed addresses", is the design.  The rewrite is textual and
local: comments, strings, character constants and every literal that is not
the operand of a pointer cast are left byte for byte as they were, and the
line structure is kept, so a `#line` directive makes diagnostics and
__FILE__ name the original file and line.

A file with something to rewrite gets a three-line prelude: a comment, a
declaration of bw_ds_ptr and `#line 1 "<original path>"`.  The declaration
is spelled with `unsigned int` rather than by including sdk/dsmem.h,
because a matched translation unit carries its own u8/u16/u32 typedefs and
must not see a second set (sdk/types.h's header comment).  `unsigned int`
is the type uint32_t names on every target eidos builds for;
tests/test_dsaddr.py compiles the prelude next to sdk/dsmem.h to prove the
two declarations agree on the compiler in use.

The address rewrite leaves files without address uses unchanged. Generated
host copies also retain the DS widths of recovered u32/s32 typedefs and
shared RTC records, and adapt selected declarations at native pointer boundaries.

The same rewrite applies where a name provably stands for a DS address
(see "Names that stand for DS addresses" below): a file-local constant
used as the cast operand (`(vu32 *)REG_DMA0SAD_ADDR`), the parameter of a
file-local register macro whose every invocation passes a DS address
(`#define REG16(a) (*(vu16 *)(a))`), and the address parameter of a
function in the CALLEES table, which receives a DS address as an integer
and casts it itself.

What is deliberately not rewritten, and reported by --survey and --report
instead:

  - DS-range literals outside a pointer cast (arithmetic, comparisons,
    integer casts, arguments): the value is a number there, and whether
    it is used as an address is only known at run time;
  - casts to a function pointer type: bw_ds_ptr returns host data memory,
    and calling it would be no more correct than calling the DS address;
  - pointer casts in the initializer of a file-scope or `static` object,
    which C requires to be a constant expression; a call is not one;
  - a pointer cast of a DS literal that is by itself the address argument
    of a CALLEES function: the callee translates it, so it must receive
    the DS address.

--report classifies every literal left alone (resolved elsewhere,
harmless, in an asm body, or needing a port answer, each with its
reason) into docs/dsaddr-residue.md.

Usage:
    dsaddr.py IN.c -o OUT.c [--name PATH]   rewrite one file
    dsaddr.py --survey DIR [--json FILE]     report casts and residue
    dsaddr.py --report DIR [-o FILE]         the classified residue report
    dsaddr.py --check IN.c ...               exit 1 if any file would change

Standard library only.
"""

from __future__ import annotations

import argparse
import bisect
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict

DS_LO = 0x02000000
DS_HI = 0x07FFFFFF

REGIONS = (
    (0x02000000, 0x02FFFFFF, "main"),
    (0x03000000, 0x03FFFFFF, "wram"),
    (0x04000000, 0x04FFFFFF, "io"),
    (0x05000000, 0x05FFFFFF, "palette"),
    (0x06000000, 0x06FFFFFF, "vram"),
    (0x07000000, 0x07FFFFFF, "oam"),
)

PRELUDE_DECL = "void *bw_ds_ptr(unsigned int);"

QUALIFIERS = {"const", "volatile", "restrict", "__restrict", "__volatile__"}
# Identifiers that cannot end a type name; a parenthesised group made of
# them is an expression, not a cast.
NON_TYPE_WORDS = {"sizeof", "return", "case", "if", "while", "for", "switch",
                  "do", "else", "goto", "_Alignof", "defined"}

_INT_RE = re.compile(r"(?<![\w.])(0[xX][0-9a-fA-F]+|[0-9]+)([uUlL]*)(?![\w.])")
_IDENT_RE = re.compile(r"[A-Za-z_]\w*")
_PTR_TYPEDEF_RE = re.compile(
    r"\btypedef\b[^;{}()]*\*\s*(?:(?:const|volatile|restrict)\s+)*([A-Za-z_]\w*)\s*;")


def region_of(value: int) -> str | None:
    for lo, hi, name in REGIONS:
        if lo <= value <= hi:
            return name
    return None


def int_value(digits: str) -> int:
    if digits[:2] in ("0x", "0X"):
        return int(digits, 16)
    if len(digits) > 1 and digits[0] == "0":
        try:
            return int(digits, 8)
        except ValueError:
            return -1
    return int(digits, 10)


# ---------------------------------------------------------------------------
# Masking: comments and literal contents become blanks of the same length
# ---------------------------------------------------------------------------

def mask(src: str) -> str:
    """Return `src` with every comment replaced by spaces and the contents of
    every string and character literal replaced by 'x', newlines kept, so
    offsets into the mask are offsets into the source and nothing inside a
    comment or a literal can look like code."""
    out = list(src)
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = i
            while j < n and src[j] != "\n":
                if src[j] == "\\" and src.startswith("\n", j + 1):
                    j += 2
                    continue
                if src[j] == "\\" and src.startswith("\r\n", j + 1):
                    j += 3
                    continue
                j += 1
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
        elif c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and src[j] != c and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            for k in range(i + 1, min(j, n)):
                if out[k] != "\n":
                    out[k] = "x"
            i = j + 1
        else:
            i += 1
    return "".join(out)


def _spliced(m: str, nl: int) -> bool:
    """Whether the newline at `nl` ends a line with a backslash splice
    (LF or CRLF line endings)."""
    j = nl - 1
    if j >= 0 and m[j] == "\r":
        j -= 1
    return j >= 0 and m[j] == "\\"


def _skip_ws_back(m: str, i: int) -> int:
    """Index of the last non-blank character at or before i (blank includes a
    backslash-newline splice), or -1."""
    while i >= 0:
        c = m[i]
        if c in " \t\r\n\f\v":
            i -= 1
        elif c == "\\" and i + 1 < len(m) and m[i + 1] in "\r\n":
            i -= 1
        else:
            return i
    return -1


def _skip_ws_fwd(m: str, i: int) -> int:
    n = len(m)
    while i < n:
        c = m[i]
        if c in " \t\r\n\f\v":
            i += 1
        elif c == "\\" and i + 1 < n and m[i + 1] in "\r\n":
            i += 1
        else:
            return i
    return n


def _match_back(m: str, close: int) -> int:
    """Index of the '(' matching the ')' at `close`, or -1."""
    depth = 0
    i = close
    while i >= 0:
        c = m[i]
        if c == ")":
            depth += 1
        elif c == "(":
            depth -= 1
            if depth == 0:
                return i
        elif c in ";{}":
            return -1
        i -= 1
    return -1


def _match_fwd(m: str, open_: int) -> int:
    depth = 0
    i = open_
    n = len(m)
    while i < n:
        c = m[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        elif c in ";{}":
            return -1
        i += 1
    return -1


def classify_type(text: str, ptr_typedefs: set[str]) -> str:
    """What the contents of a parenthesised group before a literal are:
    'ptr' (an object pointer type name), 'funcptr', 'int' (a type name with
    no pointer), or 'expr' (not a type name at all)."""
    t = re.sub(r"\\\r?\n", " ", text).strip()
    if not t:
        return "expr"
    if "(" in t:
        # An abstract declarator in parentheses: `R (*)(A)` is a function
        # pointer, `R (**)(A)` a pointer to one (a data slot) and
        # `T (*)[N]` a pointer to an array; the last two are object
        # pointers and are rewritten like any other.
        d = re.search(r"\(\s*(\*[\s\w*]*)\)\s*(.)?", t)
        if not d:
            return "expr"
        if d.group(1).count("*") >= 2 or d.group(2) == "[":
            return "ptr"
        return "funcptr"
    if re.search(r"[^\w\s*]", t):
        return "expr"
    words = _IDENT_RE.findall(t)
    if not words or words[0] in NON_TYPE_WORDS or words[-1] in NON_TYPE_WORDS:
        return "expr"
    if "*" in t:
        # identifiers, then the pointer part: stars and qualifiers only
        head, _, tail = t.partition("*")
        if not _IDENT_RE.search(head):
            return "expr"
        if any(w not in QUALIFIERS for w in _IDENT_RE.findall(tail)):
            return "expr"
        return "ptr"
    base = [w for w in words if w not in QUALIFIERS]
    if base and base[-1] in ptr_typedefs:
        return "ptr"
    # Two identifiers in a row is only a type name (`unsigned int`); a
    # lone identifier is a type name or a macro parameter / variable.
    return "int"


_DEFINE_RE = re.compile(r"[ \t]*#[ \t]*define\b")
# Keywords after which a parenthesised group starts an expression (so may be
# a cast), where any other identifier would make it a call's argument list.
EXPR_KEYWORDS = {"return", "case", "else", "do", "sizeof", "goto"}


def _is_call_paren(m: str, open_: int, ptr_typedefs: set[str]) -> bool:
    """Whether the '(' at `open_` opens a call's argument list (or an
    `if`/`while` condition), so the group cannot be a cast."""
    before = _skip_ws_back(m, open_ - 1)
    if before < 0:
        return False
    c = m[before]
    if c.isalnum() or c == "_":
        s = before
        while s > 0 and (m[s - 1].isalnum() or m[s - 1] == "_"):
            s -= 1
        return m[s:before + 1] not in EXPR_KEYWORDS
    if c == "]":
        return True
    if c == ")":
        # `(u32)(u8 *)0x...` is a cast of a cast; `f(a)(...)` and
        # `if (x)(...)` are not
        o = _match_back(m, before)
        if o < 0 or _is_call_paren(m, o, ptr_typedefs):
            return True
        return classify_type(m[o + 1:before], ptr_typedefs) == "expr"
    return False


# ---------------------------------------------------------------------------
# Scope: is an offset at file scope (where an initializer must be constant)
# ---------------------------------------------------------------------------

def _scope_map(m: str):
    """For each '{' decide whether it opens a function body (or a block in
    one) or a brace initializer / struct body at file scope, and return a
    function telling whether an offset lies outside every function body.
    Preprocessor lines are skipped: a macro body is not at any scope."""
    events = []          # (offset, +1/-1 for function depth)
    stack = []           # True when the brace counts as function depth
    func_depth = 0
    line_start = True
    in_pp = False
    i, n = 0, len(m)
    while i < n:
        c = m[i]
        if c == "\n":
            if not _spliced(m, i):
                in_pp = False
            line_start = True
            i += 1
            continue
        if line_start and c == "#":
            in_pp = True
        if c not in " \t\r\f\v":
            line_start = False
        if in_pp:
            i += 1
            continue
        if c == "{":
            if func_depth > 0:
                is_func = True
            else:
                p = _skip_ws_back(m, i - 1)
                # `) {` is a function body; `= {`, `, {`, `{ {`, a struct
                # or enum tag is an initializer or a type body.
                is_func = p >= 0 and m[p] == ")"
            stack.append(is_func)
            if is_func:
                func_depth += 1
                events.append((i, func_depth))
        elif c == "}":
            if stack and stack.pop():
                func_depth -= 1
                events.append((i, func_depth))
        i += 1

    def at_file_scope(off: int) -> bool:
        depth = 0
        for pos, d in events:
            if pos > off:
                break
            depth = d
        return depth == 0
    return at_file_scope


def _in_static_init(m: str, off: int) -> bool:
    """Whether `off`, inside a function, lies in the initializer of a
    `static` local, which C also requires to be a constant expression."""
    braces = 0
    i = off - 1
    while i >= 0:
        c = m[i]
        if c == "}":
            braces += 1
        elif c == "{":
            if braces:
                braces -= 1
            else:
                p = _skip_ws_back(m, i - 1)
                if p < 0 or m[p] not in "=,{":
                    break           # a block: the statement starts here
        elif c == ";" and not braces:
            break
        i -= 1
    seg = m[i + 1:off]
    return bool(re.search(r"\bstatic\b", seg)) and "=" in seg


def _pp_line_bounds(m: str, off: int):
    """(start, is_preprocessor) of the logical line holding `off`."""
    s = off
    while True:
        s = m.rfind("\n", 0, s)
        if s <= 0 or not _spliced(m, s):
            break
    s = 0 if s < 0 else s + 1
    k = _skip_ws_fwd(m, s)
    return s, k < len(m) and m[k] == "#"


# ---------------------------------------------------------------------------
# The rewrite
# ---------------------------------------------------------------------------

class Site:
    __slots__ = ("kind", "line", "value", "region", "start", "end", "text",
                 "type", "form", "via", "call", "prev_op", "next_op", "asm",
                 "uses", "note")

    def __init__(self, kind, line, value, start, end, text, type_=None,
                 form=None, via=None):
        self.kind = kind          # 'rewrite' or a residue kind
        self.line = line
        self.value = value        # None: an address only known at run time
        self.region = region_of(value) if value is not None else "param"
        self.start = start
        self.end = end
        self.text = text
        self.type = type_
        self.form = form
        self.via = via            # how a non-literal operand was proven DS
        self.call = None          # (callee, argument index, leading) or None
        self.prev_op = ""
        self.next_op = ""
        self.asm = False
        self.uses = None          # 'define': where the constant is used
        self.note = None


# ---------------------------------------------------------------------------
# Names that stand for DS addresses
# ---------------------------------------------------------------------------
#
# Three places hold a DS address under a name instead of as a literal, and
# each gets the same rewrite as a literal operand, ((T)bw_ds_ptr(operand)),
# only where the tool can show the name always holds a DS address:
#
#   - an object-like `#define NAME 0x04000180` (or one whose expansion
#     starts with such a name or literal) used as a pointer-cast operand:
#     rewritten at the use site, `(vu32 *)NAME` -> `((vu32 *)bw_ds_ptr(NAME))`;
#   - a function-like macro defined in the file that casts its parameter,
#     `#define REG16(a) (*(vu16 *)(a))`: the cast in the macro body is
#     rewritten when every invocation in the file passes a DS address
#     (a literal or a DS constant leads the argument) and none is in a
#     constant initializer; otherwise the macro is left alone and its
#     DS arguments are reported as 'macro-arg-mixed';
#   - a function in CALLEES below, which receives a DS address as an
#     integer and casts it itself: casts of the listed parameters inside
#     its body are rewritten.

# Each entry: the function's name in the matched corpus, its parameters
# that carry a DS address (name: argument index), the names other matched
# files call it by, and the evidence.  The function receives the DS
# address as a u32 and casts it itself, so its casts of that parameter go
# through bw_ds_ptr, and a caller must hand it the DS address: a literal
# argument already is one, and a pointer cast of a DS literal standing as
# the whole argument (`(void *)0x04000050`, from callers whose prototype
# says pointer) is left alone at that position for the same reason.
# `dsaddr.py --report` lists every call of every entry with the argument
# it passes and marks the ones that are neither ("check"): those callers
# pass a host pointer and need a port answer before they enter the build.
CALLEES = {
    # G2x_SetBlendBrightness_ (libgx g2.o): `addr` is REG_BLDCNT or
    # REG_DB_BLDCNT; it stores BLDCNT at addr and BLDY at addr + 4.  Callers
    # pass 0x04000050 or 0x04001050, as a literal or a pointer cast of
    # one; eight pass a pointer reached otherwise (listed as "check").
    "func_0207D658": {"params": {"addr": 0},
                      "aliases": ("G2x_SetBlendBrightness_",)},
    # G2x_ChangeBlendBrightness_ (libgx g2.o): same register pair as
    # above; every caller passes a literal.
    "func_0207D6C0": {"params": {"addr": 0},
                      "aliases": ("G2x_ChangeBlendBrightness_",)},
    # G2x_SetBlendBrightnessExt_ (libgx g2.o): BLDCNT, BLDALPHA (addr + 2)
    # and BLDY (addr + 4) of either engine; every caller passes a literal.
    "func_0207D67C": {"params": {"addr": 0},
                      "aliases": ("G2x_SetBlendBrightnessExt_",)},
    # G2x_SetBGyAffine_ (libgx g2.o): `addr` is the BGxPA register of an
    # affine background (0x04000020/30, 0x04001020/30); four words stored.
    # Callers pass a literal or a pointer cast of one.
    "func_0207D59C": {"params": {"addr": 0},
                      "aliases": ("G2x_SetBGyAffine_",)},
}

CALLEE_NAMES = {}
for _n, _e in CALLEES.items():
    CALLEE_NAMES[_n] = _n
    for _a in _e["aliases"]:
        CALLEE_NAMES[_a] = _n
del _n, _e

INT_TYPE_WORDS = {"u8", "u16", "u32", "u64", "s8", "s16", "s32", "s64",
                  "int", "unsigned", "signed", "long", "short", "char",
                  "uintptr_t", "intptr_t", "size_t", "uint32_t", "int32_t"}

_DEFINE_LINE_RE = re.compile(
    r"^[ \t]*#[ \t]*define[ \t]+([A-Za-z_]\w*)(\(([^)]*)\))?([^\n]*)", re.M)


class Define:
    __slots__ = ("name", "params", "name_at", "body_start", "body_end", "body")

    def __init__(self, name, params, name_at, body_start, body_end, body):
        self.name = name
        self.body = body
        self.params = params      # None: object-like
        self.name_at = name_at
        self.body_start = body_start
        self.body_end = body_end


def _defines(m: str):
    """The file's #defines by name; a name defined more than once maps to
    None (which definition a use sees depends on where it is)."""
    flat = re.sub(r"\\\r?\n", lambda x: " " * len(x.group()), m)
    out = {}
    for d in _DEFINE_LINE_RE.finditer(flat):
        params = None
        if d.group(2) is not None:
            params = [p.strip() for p in d.group(3).split(",")]
            if params == [""]:
                params = []
        name = d.group(1)
        body_end = d.end(4)
        while body_end > d.start(4) and flat[body_end - 1] in " \t\r":
            body_end -= 1
        out[name] = None if name in out else Define(
            name, params, d.start(1), d.start(4), body_end,
            flat[d.start(4):body_end])
    return out


def _strip_outer(t: str) -> str:
    while t.startswith("("):
        close = _match_fwd(t, 0)
        if close == len(t) - 1:
            t = t[1:-1].strip()
            continue
        if close > 0:
            words = _IDENT_RE.findall(t[1:close])
            if (words and all(w in INT_TYPE_WORDS or w in QUALIFIERS for w in words)
                    and not re.search(r"[^\w\s]", t[1:close])):
                t = t[close + 1:].strip()      # a leading integer cast
                continue
        break
    return t


def ds_lead(text: str, defs, depth: int = 0):
    """The DS address an expression starts from, when its leading operand
    (through parentheses, integer casts and file-local constants) is a
    DS-range literal; None otherwise."""
    t = _strip_outer(text.strip())
    lit = re.match(r"(0[xX][0-9a-fA-F]+|[0-9]+)[uUlL]*(?![\w.])", t)
    if lit:
        v = int_value(lit.group(1))
        return v if DS_LO <= v <= DS_HI else None
    ident = _IDENT_RE.match(t)
    if ident and depth < 8:
        d = defs.get(ident.group(0))
        rest = t[ident.end():].lstrip()
        if d is not None and d.params is None and not rest.startswith("("):
            return ds_lead(d.body, defs, depth + 1)
    return None


def _postfix_after(m: str, i: int) -> bool:
    q = _skip_ws_fwd(m, i)
    return q < len(m) and (m[q] in "([." or m.startswith("->", q))


def _cast_at(m: str, ls: int, lend: int, ptr_typedefs, ident: bool):
    """Whether the operand starting at the token m[ls:lend] is the operand
    of a cast.  Returns (cast_kind, open_, close, a, b, form): the cast's
    parentheses at open_/close, the operand at a..b, its form ('literal',
    'paren' or 'expr'); cast_kind is None when no cast applies to it."""
    if ident and _postfix_after(m, lend):
        return None, -1, -1, ls, lend, "literal"
    a, b = ls, lend
    while True:
        p = _skip_ws_back(m, a - 1)
        q = _skip_ws_fwd(m, b)
        if p >= 0 and m[p] == "(" and q < len(m) and m[q] == ")":
            pp = _skip_ws_back(m, p - 1)
            # `f(0x..)`/`sizeof(0x..)`: a call's parentheses, not a wrapper
            if pp >= 0 and (m[pp].isalnum() or m[pp] == "_"):
                break
            a, b = p, q + 1
            continue
        break
    form = "literal" if (a, b) == (ls, lend) else "paren"
    p = _skip_ws_back(m, a - 1)
    # `(T *)(0x06000000 + off)`: the token opens a parenthesised operand
    # that is more than the token.
    if p >= 0 and m[p] == "(":
        pp = _skip_ws_back(m, p - 1)
        if pp >= 0 and m[pp] == ")":
            close = _match_fwd(m, p)
            if close > 0:
                a, b = p, close + 1
                form = "expr"
                p = pp
    if ident and form == "paren" and _postfix_after(m, b):
        return None, -1, -1, a, b, form
    if p >= 0 and m[p] == ")":
        open_ = _match_back(m, p)
        if open_ >= 0:
            if _is_call_paren(m, open_, ptr_typedefs):
                return "expr", open_, p, a, b, form
            return classify_type(m[open_ + 1:p], ptr_typedefs), open_, p, a, b, form
    return None, -1, -1, a, b, form


def _split_args(m: str, open_: int, close: int):
    """(start, end) of each top-level argument between the parentheses."""
    out, depth, s = [], 0, open_ + 1
    for i in range(open_ + 1, close):
        c = m[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "," and depth == 0:
            out.append((s, i))
            s = i + 1
    out.append((s, close))
    return out


def _match_brace(m: str, open_: int) -> int:
    depth = 0
    for i in range(open_, len(m)):
        if m[i] == "{":
            depth += 1
        elif m[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return len(m) - 1


def _enclosing_call(m: str, off: int):
    """(callee name, argument index, argument start) of the innermost call
    whose argument list holds `off`, or None."""
    i = off - 1
    while True:
        depth = 0
        while i >= 0:
            c = m[i]
            if c in ")]":
                depth += 1
            elif c in "([":
                if depth == 0:
                    break
                depth -= 1
            elif c in ";{}":
                return None
            i -= 1
        if i < 0 or m[i] == "[":
            return None
        open_ = i
        p = _skip_ws_back(m, open_ - 1)
        if p >= 0 and (m[p].isalnum() or m[p] == "_"):
            s = p
            while s > 0 and (m[s - 1].isalnum() or m[s - 1] == "_"):
                s -= 1
            name = m[s:p + 1]
            if name in NON_TYPE_WORDS or name in EXPR_KEYWORDS:
                return None
            close = _match_fwd(m, open_)
            if close < 0:
                return None
            for k, (a, b) in enumerate(_split_args(m, open_, close)):
                if a <= off < b:
                    return name, k, a, b
            return None
        i = open_ - 1


def _callee_address_arg(m: str, start: int, end: int) -> bool:
    """Whether m[start:end] is, by itself, the address argument of a call
    of a CALLEES function."""
    call = _enclosing_call(m, start)
    if not call or call[0] not in CALLEE_NAMES:
        return False
    name, argno, a, b = call
    if argno not in CALLEES[CALLEE_NAMES[name]]["params"].values():
        return False
    return _skip_ws_fwd(m, a) == start and _skip_ws_back(m, b - 1) == end - 1


_OPS2 = ("<<", ">>", "<=", ">=", "==", "!=", "&&", "||", "&=", "|=", "^=",
         "+=", "-=", "->", "*=", "/=")


def _op_after(m: str, i: int) -> str:
    q = _skip_ws_fwd(m, i)
    if q >= len(m):
        return ""
    if m[q:q + 3] in ("<<=", ">>="):
        return m[q:q + 3]
    if m[q:q + 2] in _OPS2:
        return m[q:q + 2]
    return m[q]


def _op_before(m: str, i: int) -> str:
    p = _skip_ws_back(m, i - 1)
    if p < 0:
        return ""
    if p >= 1 and m[p - 1:p + 1] in _OPS2:
        return m[p - 1:p + 1]
    return m[p]


_ASM_LINE_RE = re.compile(
    r"^[ \t]*(?:[A-Za-z_.]\w*:)?[ \t]*"
    r"(?:ldr|str|mov|mvn|dcd|dcw|dcb|orr|and|eor|bic|add|sub|rsb|cmp|cmn|"
    r"tst|teq|mul|mla|mcr|mrc|ldm|stm|adr)[a-z]{0,4}[ \t]+[^;\n]*$",
    re.I | re.M)


def _asm_lines(m: str):
    """Line starts of the lines that are instructions of an asm body, in a
    file that has one."""
    if not re.search(r"\b(?:asm|__asm|__asm__)\b", m):
        return set()
    return {a.start() for a in _ASM_LINE_RE.finditer(m)}


def analyse(src: str):
    """Find every DS-range integer literal in code, and every name that
    stands for one, and decide what to do with each.  Returns (rewrites,
    residue): rewrites are Sites with start/end/text to splice in,
    non-overlapping and sorted; residue are Sites left alone."""
    m = mask(src)
    ptr_typedefs = set(_PTR_TYPEDEF_RE.findall(m))
    defs = _defines(m)
    scope = []

    starts = [0] + [nl.end() for nl in re.finditer("\n", src)]

    def line_of(off):
        return bisect.bisect_right(starts, off)

    def const_context(off):
        if not scope:
            scope.append(_scope_map(m))
        return scope[0](off) or _in_static_init(m, off)

    cands, statics = [], []

    def cast_site(ls, cast, value, inner, via):
        """Record the rewrite (or the constant-initializer residue) of the
        pointer cast `cast` found for the operand at ls."""
        _, open_, p, a, b, form = cast
        pp_start, in_pp = _pp_line_bounds(m, ls)
        if not in_pp and const_context(open_):
            statics.append(Site("static-init", line_of(ls), value, open_, b,
                                None, src[open_ + 1:p].strip(), form, via))
            return
        type_text = src[open_ + 1:p].strip()
        if form == "expr":
            inner = src[a + 1:b - 1].strip()
        if in_pp:
            form += "-in-" + ("define" if _DEFINE_RE.match(m, pp_start)
                              else "directive")
        cands.append(Site("rewrite", line_of(ls), value, open_, b,
                          "((%s)bw_ds_ptr(%s))" % (type_text, inner),
                          type_text, form, via))

    # 1. Literals.
    pending = []
    for lit in _INT_RE.finditer(m):
        value = int_value(lit.group(1))
        if not (DS_LO <= value <= DS_HI):
            continue
        ls, lend = lit.start(), lit.end()
        cast = _cast_at(m, ls, lend, ptr_typedefs, False)
        if cast[0] == "ptr" and _callee_address_arg(m, cast[1], cast[4]):
            # `func_0207D658((void *)0x04000050, ...)`: the callee
            # translates its address parameter itself, so the caller must
            # hand it the DS address, not a host pointer.
            pending.append((ls, lend, value, (None,) + cast[1:], "callee-arg"))
        elif cast[0] == "ptr":
            cast_site(ls, cast, value, "0x%08Xu" % value, None)
        else:
            pending.append((ls, lend, value, cast, None))

    # 2. File-local constants.
    ds_defs = {}
    for name, d in defs.items():
        if d is not None and d.params is None:
            v = ds_lead(m[d.body_start:d.body_end], defs)
            if v is not None:
                ds_defs[name] = v
    for name, v in ds_defs.items():
        for u in re.finditer(r"\b%s\b" % re.escape(name), m):
            if u.start() == defs[name].name_at:
                continue
            cast = _cast_at(m, u.start(), u.end(), ptr_typedefs, True)
            if cast[0] == "ptr":
                cast_site(u.start(), cast, v, name, "define " + name)

    # 3. Function-like macros that cast a parameter.
    covered, mixed = [], []        # (start, end, macro or callee name)
    for name, d in defs.items():
        if d is None or not d.params:
            continue
        body_casts = []
        for k, prm in enumerate(d.params):
            if not _IDENT_RE.fullmatch(prm):
                continue
            for u in re.finditer(r"\b%s\b" % re.escape(prm),
                                 m[d.body_start:d.body_end]):
                s = d.body_start + u.start()
                if m[s - 1:s] == "#" or m[s + len(prm):s + len(prm) + 2] == "##":
                    continue
                cast = _cast_at(m, s, s + len(prm), ptr_typedefs, True)
                if cast[0] == "ptr" and cast[1] >= d.body_start:
                    body_casts.append((k, prm, s, cast))
        if not body_casts:
            continue
        idxs = sorted({k for k, _, _, _ in body_casts})
        ok, ds_args, any_inv = True, [], False
        for u in re.finditer(r"\b%s\b" % re.escape(name), m):
            if u.start() == d.name_at:
                continue
            q = _skip_ws_fwd(m, u.end())
            if q >= len(m) or m[q] != "(":
                pp_start, in_pp = _pp_line_bounds(m, u.start())
                if in_pp and not _DEFINE_RE.match(m, pp_start):
                    continue       # #ifdef / #undef
                ok = False
                continue
            close = _match_fwd(m, q)
            if close < 0:
                ok = False
                continue
            any_inv = True
            args = _split_args(m, q, close)
            if not _pp_line_bounds(m, u.start())[1] and const_context(u.start()):
                ok = False
            for k in idxs:
                if k >= len(args):
                    ok = False
                    continue
                a, b = args[k]
                if ds_lead(m[a:b], defs) is None:
                    ok = False
                else:
                    ds_args.append((a, b, name))
        if not any_inv:
            continue
        if ok:
            for k, prm, s, cast in body_casts:
                cast_site(s, cast, None, prm, "macro %s(%s)" % (name, prm))
            covered.extend(ds_args)
        else:
            mixed.extend(ds_args)

    # 4. Functions in CALLEES: casts of their address parameters.  A
    # definition may carry the entry's address name (src/matched) or one of
    # its aliases (aletheia's src/game names the SDK functions).
    named = [(n, e) for k, e in CALLEES.items() for n in (k,) + tuple(e["aliases"])]
    for name, ent in named:
        for u in re.finditer(r"\b%s\s*\(" % re.escape(name), m):
            open_ = u.end() - 1
            close = _match_fwd(m, open_)
            if close < 0:
                continue
            q = _skip_ws_fwd(m, close + 1)
            if q >= len(m) or m[q] != "{" or not const_context(u.start()):
                continue
            end = _match_brace(m, q)
            for prm in ent["params"]:
                for v in re.finditer(r"\b%s\b" % re.escape(prm), m[q:end]):
                    s = q + v.start()
                    cast = _cast_at(m, s, s + len(prm), ptr_typedefs, True)
                    if cast[0] == "ptr":
                        cast_site(s, cast, None, prm, "callee %s(%s)" % (name, prm))

    # Keep the outermost of overlapping candidates.
    cands.sort(key=lambda s: (s.start, -s.end))
    rewrites, last_end = [], -1
    for s in cands:
        if s.start >= last_end:
            rewrites.append(s)
            last_end = s.end
    taken = sorted([(s.start, s.end) for s in rewrites] +
                   [(s.start, s.end) for s in statics])

    def inside(off, spans):
        return any(sp[0] <= off < sp[1] for sp in spans)

    def in_taken(off):
        return inside(off, taken)

    asm_lines = _asm_lines(m)

    def on_asm_line(off):
        return (m.rfind("\n", 0, off) + 1) in asm_lines

    residue = list(statics)
    for ls, lend, value, cast, forced in pending:
        if in_taken(ls):
            continue
        if forced:
            site = Site(forced, line_of(ls), value, ls, lend, None,
                        src[cast[1] + 1:cast[2]].strip())
            call = _enclosing_call(m, cast[1])
            site.call = (call[0], call[1], True)
            site.note = CALLEE_NAMES[call[0]]
            residue.append(site)
            continue
        cast_kind, open_, p = cast[0], cast[1], cast[2]
        pp_start, in_pp = _pp_line_bounds(m, ls)
        is_define = in_pp and _DEFINE_RE.match(m, pp_start)
        kind = "bare"
        if cast_kind == "funcptr":
            kind = "funcptr-cast"
        elif cast_kind == "int":
            kind = "int-cast"
        elif in_pp and not is_define:
            kind = "directive"
        elif is_define:
            for def_name in ds_defs:
                d = defs[def_name]
                if d.body_start <= ls < d.body_end:
                    kind = "define"
                    break
        site = Site(kind, line_of(ls), value, ls, lend, None,
                    src[open_ + 1:p].strip() if cast_kind else None)
        a, b = cast[3], cast[4]
        site.prev_op = _op_before(m, a)
        site.next_op = _op_after(m, b)
        site.asm = on_asm_line(ls)
        call = None if in_pp and not is_define else _enclosing_call(m, ls)
        if call:
            callee, argno, ca, cb = call
            site.call = (callee, argno, ds_lead(m[ca:cb], defs) is not None)
        if kind == "define":
            uses = Counter()
            for u in re.finditer(r"\b%s\b" % re.escape(def_name), m):
                if u.start() == defs[def_name].name_at:
                    continue
                us = u.start()
                if in_taken(us):
                    uses["cast"] += 1
                elif inside(us, covered):
                    uses["covered"] += 1
                elif on_asm_line(us):
                    uses["asm"] += 1
                elif any(dd is not None and dd.name in ds_defs
                         and dd.body_start <= us < dd.body_end
                         for dd in defs.values()):
                    uses["nested"] += 1
                else:
                    uses["other"] += 1
            site.uses = dict(uses)
            site.note = def_name
            if uses and not (uses["other"] or uses["asm"]) and (uses["cast"] or uses["covered"]):
                site.kind = "define-resolved"
        elif kind == "bare":
            if inside(ls, covered):
                site.kind = "macro-arg"
            elif inside(ls, mixed):
                site.kind = "macro-arg-mixed"
                site.note = next(n for a, b, n in mixed if a <= ls < b)
            elif site.call and site.call[2]:
                target = CALLEE_NAMES.get(site.call[0])
                if target and site.call[1] in CALLEES[target]["params"].values():
                    site.kind = "callee-arg"
                    site.note = target
        residue.append(site)
    residue.sort(key=lambda s: s.start)
    return rewrites, residue


# aletheia's src/game/sdk_ioreg.h spells a register address
# IOREG_ADDR(0x04000280): the plain number on the DS, a pointer-sized
# integer on a host.  Here it is the number again, so the address is seen
# (and translated) like any other fixed address.
_IOREG_ADDR_RE = re.compile(r"\bIOREG_ADDR\(\s*(0[xX][0-9A-Fa-f]+[uUlL]*)\s*\)")


def rewrite(src: str, name: str):
    """The rewritten text of `src` (identical when there is nothing to
    rewrite) and the analysis behind it."""
    src = _IOREG_ADDR_RE.sub(r"\1", src)
    rewrites, residue = analyse(src)
    if not rewrites:
        return src, rewrites, residue
    parts, pos = [], 0
    for s in rewrites:
        parts.append(src[pos:s.start])
        parts.append(s.text)
        # A cast split over lines keeps its line count, so everything after
        # it keeps its line number (inside a macro body, as a splice).
        lost = src.count("\n", s.start, s.end) - s.text.count("\n")
        if lost > 0:
            parts.append(("\\\n" if "-in-" in s.form else "\n") * lost)
        pos = s.end
    parts.append(src[pos:])
    body = "".join(parts)
    shown = name.replace("\\", "/").replace('"', '\\"')
    prelude = ("/* tools/dsaddr.py: fixed DS addresses go through bw_ds_ptr */\n"
               "%s\n#line 1 \"%s\"\n" % (PRELUDE_DECL, shown))
    return prelude + body, rewrites, residue


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def _read(path: str) -> str:
    with open(path, "rb") as f:
        return f.read().decode("latin-1")


# --- calls through DS-bound function tables (LP64) -----------------------
#
# A name the data loader binds BW_DATA_BIND_DS is the raw DS bytes, and on
# LP64 bw_data_relocate leaves its code words as the DS wrote them: 4-byte
# addresses at a 4-byte stride (sdk/armdata.h).  A matched call
# `TABLE[i](...)` would read an 8-byte slot at the native stride and jump to
# junk.  Rewrite each such call to read the DS word and resolve it
# (sdk/overlay_image.c bw_ds_code_word), the convention the hand-converted
# sites (wipe.c, arc_util.c, intro_cmd.c) already follow.  Struct tables
# (`TABLE[i].fn(...)`) need the DS element layout and are not touched here.

_DS_BIND_RE = re.compile(r'\{\s*"(\w+)",\s*0x[0-9A-Fa-f]+u?,\s*&bw_dsref_\w+,\s*BW_DATA_BIND_DS\b')
# One level of nested subscripting is common in the index expression itself
# (`handlers[work->slots[i].kind](...)`).  The old flat expression matched
# `table[i](...)` but silently missed those calls, leaving a 32-bit DS code
# word to be read as an LP64 function pointer.
_DS_FN_INDEX = r"((?:[^\[\]]|\[[^\[\]]*\])+)"
_DS_FN_CALL_RE = re.compile(
    r"\b([A-Za-z_]\w*)\s*\[" + _DS_FN_INDEX + r"\](?:\s*\[" + _DS_FN_INDEX + r"\])?\s*(?=\()")
# DS-bound records retain ARM EABI strides and field offsets. The entries
# below come from compiler record layouts of their canonical declarations;
# they are deliberately separate from the native sizeof/offsetof values.
# Kinds: code = stored DS code address; data = stored DS data address;
# u8/u16/u32 = little-endian scalar. Only fields consumed in compiled LP64
# source are listed. Re-run detect_ds_fntable.py --record-accesses on changes.
_DS_RECORD_FIELDS = {
    "FieldLinkEventTable": (8, {"create": ("code", 0), "id": ("u32", 4)}),
    "IRC_COMPATIBLE_StepTable": (16, {"overlayId": ("u32", 0), "procData": ("data", 4),
                                      "createArgs": ("code", 8), "destroyArgs": ("code", 12)}),
    "d_021B8228": (8, {"a": ("code", 0), "b": ("code", 4)}),
    "d_021C1E80": (12, {"collect": ("code", 0), "wordIds": ("data", 4),
                         "wordCount": ("u32", 8)}),
    "d_021C7D68": (8, {"onFirst": ("code", 0), "onSecond": ("code", 4)}),
    "d_021C7D78": (12, {"start": ("code", 0)}),
    "d_021C7D7C": (12, {"onFinish": ("code", 0), "result": ("u32", 4)}),
    "d_021E37A8": (12, {"init": ("code", 0), "update": ("code", 4),
                         "finish": ("code", 8)}),
    "d_021EFA4C": (8, {"a": ("code", 0), "b": ("code", 4)}),
    "g3dSceneHandlers": (8, {"fn": ("code", 0)}),
    "g3dStateCallbacks": (8, {"call": ("code", 0)}),
    "gBagItemEffectTable": (8, {"itemId": ("u16", 0), "useMode": ("u8", 2),
                                "matchExactId": ("u8", 3), "effectFunc": ("code", 4)}),
    "gItemMenuUseRanges": (8, {"firstItemId": ("u16", 0), "itemCount": ("u16", 2),
                               "useHandler": ("code", 4)}),
    "g_021B7398": (8, {"init": ("code", 0), "update": ("code", 4)}),
    "sFieldGimmickBsubwayZoneHandlers": (12, {"init": ("code", 0),
                                                "update": ("code", 4),
                                                "exit": ("code", 8)}),
    "sUnionSubEventTable": (8, {"func": ("code", 0), "startStatus": ("u8", 4),
                                "endStatus": ("u8", 5)}),
}
_DS_RECORD_MEMBER_RE = re.compile(
    r"\b([A-Za-z_]\w*)\s*\[([^\[\]]+)\]\s*\.\s*([A-Za-z_]\w*)")
_WIDE_IF_RE = re.compile(r"__SIZEOF_POINTER__\s*>\s*4|UINTPTR_MAX\s*>\s*UINT32_MAX")
_NARROW_IF_RE = re.compile(r"__SIZEOF_POINTER__\s*(?:<=|==)\s*4|UINTPTR_MAX\s*<=\s*UINT32_MAX")


def _build_root(path: str):
    d = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.exists(os.path.join(d, "CMakeCache.txt")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def _ds_bound_names(output_path: str):
    """{region: set(names)} bound BW_DATA_BIND_DS; region 'arm9' or 'NNN'.
    Cached in <build>/lp64/ds_bound.json, rebuilt when a link table changes."""
    import glob, json
    root = _build_root(output_path)
    if root is None:
        return None
    files = (glob.glob(os.path.join(root, "ovl", "*", "ov[0-9][0-9][0-9]_link.c"))
             + glob.glob(os.path.join(root, "armdata", "*.c")))
    if not files:
        return None
    newest = max(os.path.getmtime(f) for f in files)
    cache = os.path.join(root, "lp64", "ds_bound.json")
    try:
        if os.path.getmtime(cache) >= newest:
            with open(cache, encoding="utf-8") as fh:
                return {k: set(v) for k, v in json.load(fh).items()}
    except (OSError, ValueError):
        pass
    regions = {}
    for f in files:
        m = re.search(r"ov(\d{3})_link\.c$", f)
        key = m.group(1) if m else "arm9"
        with open(f, encoding="utf-8", errors="replace") as fh:
            regions.setdefault(key, set()).update(_DS_BIND_RE.findall(fh.read()))
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    tmp = "%s.%d.tmp" % (cache, os.getpid())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({k: sorted(v) for k, v in regions.items()}, fh)
    os.replace(tmp, cache)
    return regions


def _code_spans(text: str):
    """Char ranges that are comments, string or char literals, or lines in a
    branch compiled only for 4-byte pointers: never rewritten."""
    spans, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            spans.append((i, j))
            i = j
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            spans.append((i, j))
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            spans.append((i, j + 1))
            i = j + 1
        else:
            i += 1
    stack, pos = [], 0
    for line in text.splitlines(True):
        s = line.strip()
        if s.startswith("#if"):
            stack.append("w" if _WIDE_IF_RE.search(s) else "n" if _NARROW_IF_RE.search(s) else "")
        elif s.startswith("#el") and stack:
            stack[-1] = {"w": "n", "n": "w"}.get(stack[-1], "")
        elif s.startswith("#endif") and stack:
            stack.pop()
        elif "n" in stack:
            spans.append((pos, pos + len(line)))
        pos += len(line)
    spans.sort()
    return spans


def _ds_fntable_rewrite(text: str, output_path: str, name: str):
    """Rewrite calls through DS-bound function tables.  Returns (text, n, skipped)."""
    regions = _ds_bound_names(output_path)
    if not regions:
        return text, 0, []
    m = re.search(r"/ov(\d{3})/", output_path.replace("\\", "/"))
    names = set(regions.get("arm9", ()))
    if m:
        names |= regions.get(m.group(1), set())
    if not names or not any(n in text for n in names):
        return text, 0, []
    spans = _code_spans(text)

    def in_span(p):
        lo, hi = 0, len(spans)
        while lo < hi:
            mid = (lo + hi) // 2
            if spans[mid][1] <= p:
                lo = mid + 1
            else:
                hi = mid
        return lo < len(spans) and spans[lo][0] <= p < spans[lo][1]

    out, last, count, skipped = [], 0, 0, []
    for mt in _DS_FN_CALL_RE.finditer(text):
        sym, i1, i2 = mt.group(1), mt.group(2), mt.group(3)
        if sym not in names or in_span(mt.start()):
            continue
        before = text[max(0, mt.start() - 2):mt.start()]
        if before.endswith(".") or before.endswith("->"):
            continue                    # a member that happens to share the name
        # The source must declare the name an array with exactly this many
        # dimensions: a 2D call through an array of row pointers, or a
        # pointer-typed name, is not contiguous code words.
        dims = r"\s*\[[^\]]*\]" * (2 if i2 else 1)
        if not re.search(r"(?:\bextern\b|\(\s*\*\s*(?:const\s+)?)[^;{}]*?\b%s%s(?!\s*\[)"
                         % (re.escape(sym), dims), text):
            skipped.append(sym)
            continue
        if i2:
            idx = ("(unsigned long)(%s) * (sizeof(%s[0]) / sizeof(%s[0][0])) + (unsigned long)(%s)"
                   % (i1, sym, sym, i2))
            elem = "%s[0][0]" % sym
        else:
            idx, elem = "(unsigned long)(%s)" % i1, "%s[0]" % sym
        out.append(text[last:mt.start()])
        out.append("((__typeof__(%s))bw_ds_code_word((const void *)%s, %s))" % (elem, sym, idx))
        last = mt.end()
        count += 1
    if not count:
        return text, 0, skipped
    out.append(text[last:])
    text = "".join(out)
    proto = ("/* tools/dsaddr.py: calls through DS-bound function tables */\n"
             "void (*bw_ds_code_word(const void *, unsigned long))(void);\n")
    if text.startswith("/* tools/dsaddr.py:"):
        text = proto + text           # the existing prelude carries #line 1
    else:
        text = proto + '#line 1 "%s"\n' % name.replace("\\", "/") + text
    return text, count, skipped


def _ds_record_rewrite(text: str, output_path: str, name: str):
    """Decode indexed DS records using their wire layout, never native stride."""
    regions = _ds_bound_names(output_path)
    if not regions:
        return text, 0
    m = re.search(r"/ov(\d{3})/", output_path.replace("\\", "/"))
    names = set(regions.get("arm9", ()))
    if m:
        names |= regions.get(m.group(1), set())
    names &= _DS_RECORD_FIELDS.keys()
    if not names or not any(sym in text for sym in names):
        return text, 0
    if "gBagItemEffectTable" in names and name.replace("\\", "/").endswith("/ov093/btl_server_flow.c"):
        # The bag handler uses a local row pointer in two loops. Normalize
        # both to indexed accesses before applying the same wire decoder as
        # the direct-access loop. The callback occupies one DS word.
        decl = text.index("  const BagItemEffectEntry *e;")
        end = text.index("\n}", decl)
        body = text[decl:end]
        body = _need(body, "  const BagItemEffectEntry *e;\n", "")
        body = _need(body, "      e = gBagItemEffectTable;\n      e = e + i;\n", "")
        body = _need(body, "    e = gBagItemEffectTable + i;\n", "")
        body = re.sub(r"\be->", "gBagItemEffectTable[i].", body)
        text = text[:decl] + body + text[end:]
    spans = _code_spans(text)

    def in_span(p):
        lo, hi = 0, len(spans)
        while lo < hi:
            mid = (lo + hi) // 2
            if spans[mid][1] <= p:
                lo = mid + 1
            else:
                hi = mid
        return lo < len(spans) and spans[lo][0] <= p < spans[lo][1]

    out, last, count = [], 0, 0
    for mt in _DS_RECORD_MEMBER_RE.finditer(text):
        sym, idx, member = mt.groups()
        if sym not in names or in_span(mt.start()):
            continue
        stride, fields = _DS_RECORD_FIELDS[sym]
        if member not in fields:
            raise SystemExit("DS record %s.%s has no verified wire layout (%s)" %
                             (sym, member, name))
        kind, offset = fields[member]
        byte = "((const u8 *)%s + (unsigned long)(%s) * %du + %du)" % (
            sym, idx, stride, offset)
        typ = "__typeof__(%s[0].%s)" % (sym, member)
        if kind == "code":
            assert stride % 4 == 0 and offset % 4 == 0
            val = "bw_ds_code_word((const void *)%s, (unsigned long)(%s) * %du + %du)" % (
                sym, idx, stride // 4, offset // 4)
        elif kind == "data":
            val = "bw_ds_try_ptr(bw_ds_wire_u32(%s))" % byte
        elif kind == "u8":
            val = "(*%s)" % byte
        elif kind in ("u16", "u32"):
            val = "bw_ds_wire_%s(%s)" % (kind, byte)
        else:
            raise AssertionError(kind)
        out.append(text[last:mt.start()])
        out.append("((%s)%s)" % (typ, val))
        last = mt.end()
        count += 1
    if not count:
        return text, 0
    out.append(text[last:])
    proto = ("/* tools/dsaddr.py: DS-bound record fields */\n"
             '#include "ds_record.h"\n')
    return proto + '#line 1 "%s"\n' % name.replace("\\", "/") + "".join(out), count


def _write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    data = text.encode("latin-1")
    try:
        with open(path, "rb") as f:
            if f.read() == data:
                # Ninja's restat records the completed generator. Preserve
                # identical outputs so changing the rewriter does not force
                # every game translation unit to compile again.
                return
    except OSError:
        pass
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def _normalise_context(src: str, site: Site) -> str:
    s = src.rfind("\n", 0, site.start) + 1
    e = src.find("\n", site.end)
    e = len(src) if e < 0 else e
    line = src[s:e].strip()
    line = re.sub(r"//.*$", "", line)
    line = re.sub(r"/\*.*?\*/", "", line).strip()
    line = re.sub(r"\b0[xX][0-9a-fA-F]+[uUlL]*\b", "N", line)
    line = re.sub(r"\b\d+[uUlL]*\b", "n", line)
    line = re.sub(r"\b(?:func|sub|unit|g|data|ov\d+_func|D)_[0-9A-Fa-f_]+\w*", "SYM", line)
    line = re.sub(r"\s+", " ", line)
    return line[:110]


def survey(root: str, json_out: str | None, show: int) -> int:
    files = []
    for d, _, names in os.walk(root):
        for nm in names:
            if nm.endswith(".c"):
                files.append(os.path.join(d, nm))
    files.sort()
    casts = Counter()
    cast_forms = Counter()
    cast_types = Counter()
    resid = Counter()
    resid_groups = defaultdict(list)
    changed = 0
    for path in files:
        src = _read(path)
        rel = os.path.relpath(path, root).replace("\\", "/")
        rewrites, residue = analyse(src)
        if rewrites:
            changed += 1
        for s in rewrites:
            casts[s.region] += 1
            cast_forms[s.form] += 1
            cast_types[re.sub(r"\s+", " ", s.type)] += 1
        for s in residue:
            resid[(s.kind, s.region)] += 1
            if s.kind == "int-cast" or s.kind == "funcptr-cast":
                key = (s.kind, s.region, "(%s)N" % re.sub(r"\s+", " ", s.type or ""))
            else:
                key = (s.kind, s.region, _normalise_context(src, s))
            resid_groups[key].append("%s:%d" % (rel, s.line))
    total = sum(casts.values())
    print("files scanned: %d, files rewritten: %d" % (len(files), changed))
    print("pointer casts rewritten: %d" % total)
    for r, c in sorted(casts.items(), key=lambda x: -x[1]):
        print("  %-8s %6d" % (r, c))
    print("  by form: " + ", ".join("%s %d" % kv for kv in cast_forms.most_common()))
    print("  types (top 25): " + ", ".join("%s %d" % kv for kv in cast_types.most_common(25)))
    print("residue (DS-range literals left alone), by kind and region:")
    for (k, r), c in sorted(resid.items(), key=lambda x: (x[0][0], -x[1])):
        print("  %-16s %-8s %6d" % (k, r, c))
    if show:
        print("residue groups (I/O and non-main regions, and every cast form):")
        for key, sites in sorted(resid_groups.items(), key=lambda kv: (kv[0][0], kv[0][1], -len(kv[1]))):
            kind, region, pat = key
            if region == "main" and kind in ("bare", "define", "directive"):
                continue
            ex = ", ".join(sites[:show]) + (" ..." if len(sites) > show else "")
            print("  [%s %s x%d] %s\n      %s" % (kind, region, len(sites), pat, ex))
    if json_out:
        data = {
            "files": len(files), "files_rewritten": changed,
            "casts": dict(casts), "forms": dict(cast_forms),
            "residue": [{"kind": k, "region": r, "pattern": p, "sites": s}
                        for (k, r, p), s in sorted(resid_groups.items())],
        }
        with open(json_out, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
    return 0


# ---------------------------------------------------------------------------
# The residue report (docs/dsaddr-residue.md)
# ---------------------------------------------------------------------------
#
# Every DS-range literal the rewrite leaves alone gets one category, decided
# by the rules in classify() from what the literal is next to; each category
# carries a verdict and the reason, which the report prints once above its
# sites.  The report is generated, never edited by hand:
#
#     python tools/dsaddr.py --report <aletheia>/src/matched -o docs/dsaddr-residue.md

# Main RAM below this holds the ARM9 static image and every overlay; a
# literal under it (and above the base) names game code or data.
IMAGE_HI = 0x02400000

BITWISE_OPS = {"&", "|", "^", "~", "<<", ">>", "&=", "|=", "^=", "<<=", ">>="}
COMPARE_OPS = {"<", "<=", ">", ">=", "==", "!="}
MD5_MACROS = {"FF", "GG", "HH", "II"}

RESOLVED, HARMLESS, ASM, PORT = "resolved", "harmless", "asm", "port"

# category: (verdict, title, reason)
CATEGORIES = {
    "macro-arg": (RESOLVED, "Register macro arguments",
        "The argument of a function-like macro defined in the same file whose "
        "pointer cast of that parameter now goes through bw_ds_ptr: every "
        "invocation in the file passes a DS address, so the macro body is "
        "rewritten and the literal reaches bw_ds_ptr through it."),
    "callee-arg": (RESOLVED, "Address arguments of translating callees",
        "The address argument of a function in CALLEES, whose own casts of "
        "that parameter go through bw_ds_ptr: a literal, or a pointer cast "
        "of a literal that the tool leaves alone at this position so the "
        "callee receives the DS address (see \"CALLEES and their callers\" "
        "below for the evidence)."),
    "define-resolved": (RESOLVED, "Constants used only as pointer-cast operands",
        "A file-local #define whose every use is the operand of a pointer "
        "cast (or the argument of a rewritten macro); each use is rewritten "
        "at the use site."),
    "asm": (ASM, "Operands in asm bodies",
        "An operand (or a constant used only as one) of an instruction in an "
        "mwcc asm function body.  Those files are transliterated by the "
        "asmsdk lane; the address is handled there."),
    "unused-define": (HARMLESS, "Constants nothing uses",
        "A file-local #define with no use in the file; the value never "
        "reaches the program."),
    "directive": (HARMLESS, "Preprocessor arithmetic",
        "Inside an #if or another directive; evaluated by the preprocessor "
        "and never part of the program."),
    "decimal": (HARMLESS, "Decimal numbers",
        "A decimal constant that happens to fall in the DS range (powers of "
        "ten for digit conversion); a number, not an address."),
    "md5": (HARMLESS, "MD5 round constants",
        "The additive constant of an MD5 round macro; a number, not an "
        "address."),
    "pxi": (HARMLESS, "PXI command words",
        "A word for the ARM7 (sent through PXI_SendWordByFifo or an SDK "
        "wrapper of it, or stored into a PXI send buffer): command and "
        "parameter bits that happen to fall in the DS range, not an "
        "address.  The port's ARM7 stand-in decodes the same word."),
    "mask": (HARMLESS, "Bit patterns",
        "An operand of a bitwise operator: a mask, a field of a control "
        "word (DISPCNT, MCCNT1, a DMA control word, a PXI command), not an "
        "address.  The value is the same on the host."),
    "range": (HARMLESS, "Range checks on DS address values",
        "A bound in a comparison whose other side is a DS address held as an "
        "integer (a ROM header field, an overlay's load address, a register "
        "value).  The comparison gives the same answer on the host as long "
        "as that value is still a DS address, which it is when it comes "
        "from game data."),
    "range-host": (PORT, "Range checks on converted pointers",
        "A bound in a comparison with an integer conversion of a pointer "
        "(`(u32)ptr`).  On the host the pointer is a host address, so the "
        "test answers differently (and on LP64 the conversion truncates); "
        "the function needs a port replacement or bw_ds_addr_of."),
    "macro-arg-mixed": (PORT, "Arguments of register macros left alone",
        "The argument of a file-local macro that casts its parameter to a "
        "pointer, where some other invocation passes a value the tool cannot "
        "show is a DS address; the macro is left alone and its DS "
        "invocations are wild pointers on the host."),
    "pointer-param": (PORT, "Integers passed where the callee takes a pointer",
        "The caller declares the parameter as an integer and passes a DS "
        "address; the matched definition takes a pointer and dereferences "
        "it.  On the host the two translation units disagree on the type "
        "(on LP64 the argument is not even the width of the parameter).  "
        "Port answer: a wrapper include for the caller that declares the "
        "callee with its pointer type, so the argument becomes a pointer "
        "cast this tool rewrites, or a port replacement of the callee that "
        "takes the integer and calls bw_ds_ptr."),
    "call-int": (PORT, "Hardware addresses passed to integer parameters",
        "A hardware address (I/O, VRAM, palette, OAM, WRAM) passed to a "
        "function whose matched definition takes an integer.  Before the "
        "function joins CALLEES its body must be checked: every cast of that "
        "parameter must be an address use, and every caller must pass a DS "
        "address."),
    "call-unknown": (PORT, "Hardware addresses passed to functions not in the corpus",
        "A hardware address passed to a function with no matched "
        "definition (or one under another name).  The answer depends on "
        "the callee: the port's implementation of it must translate the "
        "address, or the callee joins CALLEES once it is matched."),
    "call-image": (PORT, "Game code or data addresses passed as integers",
        "An address inside the ARM9 or an overlay (a callback, a data "
        "table, a heap or task descriptor) passed as an integer.  On the "
        "host the code and data live at host addresses; the port needs the "
        "symbol map (the address to the host object or function) wherever "
        "the callee uses it."),
    "call-main": (PORT, "Main RAM addresses passed as integers",
        "A main RAM address outside the game image (the shared work area, "
        "a region bound) passed as an integer.  The callee decides whether "
        "it is used as an address; listed so each is looked at when its "
        "callee enters the build."),
    "held-image": (PORT, "Game code or data addresses held as integers",
        "An address inside the ARM9 or an overlay stored, returned or cast "
        "to an integer type.  Needs the port's symbol map when the integer "
        "is used as an address."),
    "held-hw": (PORT, "Hardware addresses held as integers",
        "A DS hardware or work-area address stored in a variable, a field, "
        "an enum or a return value, to be cast to a pointer later.  The "
        "later cast is of a non-literal and is not rewritten, so it needs "
        "a port answer (a translating accessor, or a rewrite of that "
        "function)."),
    "arith": (PORT, "Address arithmetic outside a pointer cast",
        "A DS address in arithmetic whose result is used as an address "
        "(as an argument, or cast after the arithmetic with the literal "
        "not leading).  Needs a port answer where the result is used."),
    "define-other": (PORT, "Constants with uses other than pointer casts",
        "A file-local address #define with at least one use that is not a "
        "pointer-cast operand (an argument, arithmetic held in an "
        "integer); the uses that are casts are rewritten, the others need "
        "the answer their own category gives."),
    "static-init": (PORT, "Pointer casts in constant initializers",
        "A pointer cast in a static initializer, which C requires to be a "
        "constant expression; bw_ds_ptr is a call.  Needs the object to be "
        "initialised at run time by the port."),
    "funcptr": (PORT, "Function pointer casts",
        "A cast of a DS address to a function pointer type; needs the "
        "port's symbol map."),
}

ORDER = list(CATEGORIES)


_HOST_PTR_RE = re.compile(
    r"\(\s*(?:u32|unsigned(?:\s+int|\s+long)?|uintptr_t|int|s32)\s*\)\s*&?\s*[A-Za-z_]")

# Functions whose argument is a PXI word (the ARM7 FIFO protocol), by any
# name a matched file calls them; and the send buffers PXI words are built
# in.
PXI_CALLEES = {"PXI_SendWordByFifo", "func_02088610", "TPi_SendData"}
_PXI_STORE_RE = re.compile(r"\bsendData\s*\[[^]]*\]\s*=|#\s*define\s+\w*PXI\w*\s")

# Sites the rules above cannot decide, each with the evidence: (file,
# text on the line, category, why).
SITE_OVERRIDES = (
    ("arm9_sdk/func_0208270C.c", "addStart ==", "range-host",
     "addStart/addEnd are computed from `src`, a DMA source pointer the "
     "caller converted to u32"),
    ("arm9_sdk/func_0208270C.c", "addEnd ==", "range-host",
     "addStart/addEnd are computed from `src`, a DMA source pointer the "
     "caller converted to u32"),
    ("arm9_sdk/func_02086CBC.c", "p >= 0x05000000u", "range-host",
     "`p` is `(unsigned int)ptr`, a pointer converted two lines up"),
    ("ov/func_021CD9E0.c", "== 0x021CDC0D", "held-image",
     "compares a stored callback against a function's (Thumb) address; on "
     "the host the stored value is a host function pointer"),
)


def classify(site: Site, line_text: str, literal: str, fn_index,
             rel: str = "") -> str:
    """The report category of one residue site (see CATEGORIES)."""
    for f, text, cat, _ in SITE_OVERRIDES:
        if rel == f and text in line_text:
            return cat
    k = site.kind
    if k in ("macro-arg", "callee-arg", "define-resolved", "directive",
             "static-init", "macro-arg-mixed"):
        return k
    if k == "funcptr-cast":
        return "funcptr"
    if site.asm:
        return "asm"
    if _PXI_STORE_RE.search(line_text) or (site.call and site.call[0] in PXI_CALLEES):
        return "pxi"
    if k == "define":
        uses = site.uses or {}
        if not uses:
            return "unused-define"
        if uses.get("asm") and not uses.get("other"):
            return "asm"
        return "define-other"
    if not literal.lower().startswith("0x"):
        return "decimal"
    if site.call and site.call[0] in MD5_MACROS:
        return "md5"
    ops = {site.prev_op, site.next_op}
    if ops & BITWISE_OPS:
        return "mask"
    if ops & COMPARE_OPS:
        return "range-host" if _HOST_PTR_RE.search(line_text) else "range"
    image = site.region == "main" and DS_LO < site.value < IMAGE_HI
    if site.call and site.call[2]:
        callee, argno = site.call[0], site.call[1]
        if image:
            return "call-image"
        if site.region == "main":
            return "call-main"
        fn = fn_index.get(callee)
        if fn is None or argno >= len(fn[1]):
            return "call-unknown"
        return "pointer-param" if fn[1][argno] else "call-int"
    if image:
        return "held-image"
    if ops & {"+", "-", "*"}:
        return "arith"
    return "held-hw"


_HEADER_RE = re.compile(r"^\s*\*\s*(function|address|sdk):\s*(\S+)", re.M)


def function_index(files):
    """name -> (file, [is_pointer per parameter]) for every function a
    matched file defines, under its own name, its func_<address> name and
    its SDK name."""
    index = {}
    for rel, src in files:
        head = src[:3000]
        names = {}
        for mo in _HEADER_RE.finditer(head):
            names[mo.group(1)] = mo.group(2)
        fn = names.get("function")
        if not fn:
            continue
        d = re.search(r"\b%s\s*\(([^)]*)\)\s*\{" % re.escape(fn), src)
        if not d:
            continue
        params = [p.strip() for p in d.group(1).split(",")]
        if params in ([""], ["void"]):
            params = []
        ptr = ["*" in p or "[" in p for p in params]
        aliases = {fn}
        if names.get("address", "").startswith("0x"):
            aliases.add("func_" + names["address"][2:].upper())
        if names.get("sdk"):
            aliases.add(names["sdk"])
        for a in aliases:
            index.setdefault(a, (rel, ptr))
    return index


def callee_calls(files):
    """Every call of a CALLEES function: (target, file, line, argument)."""
    out = []
    pat = re.compile(r"\b(%s)\s*\(" % "|".join(sorted(map(re.escape, CALLEE_NAMES))))
    for rel, src in files:
        if not pat.search(src):
            continue
        m = mask(src)
        defs = _defines(m)
        for mo in pat.finditer(m):
            p = _skip_ws_back(m, mo.start() - 1)
            if p >= 0 and (m[p].isalnum() or m[p] == "_" or m[p] == "*"):
                s = p
                while s > 0 and (m[s - 1].isalnum() or m[s - 1] == "_"):
                    s -= 1
                if m[s:p + 1] != "return":
                    continue        # a declaration or a definition
            open_ = mo.end() - 1
            close = _match_fwd(m, open_)
            if close < 0:
                continue
            target = CALLEE_NAMES[mo.group(1)]
            args = _split_args(m, open_, close)
            for k in sorted(CALLEES[target]["params"].values()):
                if k < len(args):
                    a, b = args[k]
                    text = re.sub(r"\s+", " ", src[a:b].strip())
                    line = src.count("\n", 0, mo.start()) + 1
                    if ds_lead(m[a:b], defs) is not None:
                        how = "yes"
                    elif _DS_PTR_ARG_RE.match(m[a:b].strip()) and ds_lead(
                            m[a:b].strip().split(")", 1)[1], defs) is not None:
                        how = "yes (pointer cast kept)"
                    else:
                        how = "check"
                    out.append((target, rel, line, text, how))
    return out


# `(void *)0x04000050`: a pointer cast of a DS literal as a whole argument.
_DS_PTR_ARG_RE = re.compile(r"\(\s*[A-Za-z_][\w\s]*\*[\s*]*\)\s*\(?\s*0[xX]")


def _md_code(text: str) -> str:
    text = text.replace("`", "'").replace("|", "\\|")
    return "`%s`" % text if text else ""


def build_report(root: str) -> str:
    files = []
    for d, _, names in os.walk(root):
        for nm in names:
            if nm.endswith(".c"):
                path = os.path.join(d, nm)
                files.append((os.path.relpath(path, root).replace("\\", "/"),
                              _read(path)))
    files.sort()
    fn_index = function_index(files)
    by_cat = defaultdict(list)
    via = Counter()
    n_rewrites = 0
    macros = []
    for rel, src in files:
        rewrites, residue = analyse(src)
        n_rewrites += len(rewrites)
        lines = None
        seen_macros = set()
        for s in rewrites:
            if s.via:
                via[s.via.split()[0]] += 1
                if s.via.startswith("macro") and s.via not in seen_macros:
                    seen_macros.add(s.via)
                    macros.append((rel, s.line, s.via.split(None, 1)[1], s.type))
        for s in residue:
            if lines is None:
                lines = src.split("\n")
            text = lines[s.line - 1].strip()
            cat = classify(s, text, src[s.start:s.end], fn_index, rel)
            why = [o[3] for o in SITE_OVERRIDES if o[0] == rel and o[1] in text]
            if why:
                detail = why[0]
            elif s.kind in ("define", "define-resolved"):
                detail = s.note + (" (uses: %s)" % ", ".join(
                    "%s %d" % kv for kv in sorted((s.uses or {}).items()))
                    if s.uses else " (no uses)")
            elif s.call:
                detail = "argument %d of %s" % (s.call[1] + 1, s.call[0])
            elif s.kind == "macro-arg-mixed":
                detail = "macro " + (s.note or "")
            else:
                detail = ""
            by_cat[cat].append((rel, s.line, s.value, s.region, text, detail))
    calls = callee_calls(files)

    total = sum(len(v) for v in by_cat.values())
    verdicts = Counter()
    for cat, sites in by_cat.items():
        verdicts[CATEGORIES[cat][0]] += len(sites)
    out = []
    w = out.append
    w("# DS address residue")
    w("")
    w("Generated by `python tools/dsaddr.py --report <aletheia>/src/matched "
      "-o docs/dsaddr-residue.md`; do not edit by hand.  docs/boot.md, "
      "\"Fixed addresses\", is the design.")
    w("")
    w("`tools/dsaddr.py` rewrites every pointer cast of a DS address it can "
      "prove (a literal, a file-local constant, the parameter of a "
      "file-local register macro whose every invocation passes a DS "
      "address, or an address parameter of a function in its CALLEES "
      "table) into a call of `bw_ds_ptr`.  This file lists every DS-range "
      "literal it leaves alone, each with a category, the category's "
      "verdict and the reason.")
    w("")
    w("Corpus: %d matched files, %d pointer casts rewritten (%s)." % (
        len(files), n_rewrites,
        ", ".join("%d through a %s" % (via[k], k) for k in ("define", "macro", "callee")
                  if via[k])))
    w("")
    w("| verdict | sites | meaning |")
    w("|---|---:|---|")
    meaning = {
        RESOLVED: "reaches bw_ds_ptr through a rewrite elsewhere in the file or callee",
        HARMLESS: "a number, not an address; the same on the host",
        ASM: "inside an asm body; the asmsdk lane handles it",
        PORT: "needs a port answer when its file enters the build",
    }
    for v in (RESOLVED, HARMLESS, ASM, PORT):
        w("| %s | %d | %s |" % (v, verdicts[v], meaning[v]))
    w("| total | %d | |" % total)
    w("")
    w("| category | verdict | sites |")
    w("|---|---|---:|")
    for cat in ORDER:
        if by_cat.get(cat):
            w("| [%s](#%s) | %s | %d |" % (CATEGORIES[cat][1], cat,
                                           CATEGORIES[cat][0], len(by_cat[cat])))
    w("")
    for cat in ORDER:
        sites = by_cat.get(cat)
        if not sites:
            continue
        verdict, title, reason = CATEGORIES[cat]
        w('<a id="%s"></a>' % cat)
        w("")
        w("## %s (%s, %d)" % (title, verdict, len(sites)))
        w("")
        w(reason)
        w("")
        w("| site | value | context | detail |")
        w("|---|---|---|---|")
        for rel, line, value, region, text, detail in sorted(sites):
            w("| %s:%d | 0x%08X %s | %s | %s |" % (
                rel, line, value, region, _md_code(text[:100]), detail))
        w("")
    w("## CALLEES and their callers")
    w("")
    w("Every call of a function in the CALLEES table, with the address "
      "argument it passes.  The function translates that parameter itself, "
      "so a caller must pass the DS address: \"yes\" when a literal or a "
      "file-local DS constant leads the argument, \"yes (pointer cast "
      "kept)\" when the argument is a pointer cast of a DS literal, which "
      "the tool leaves alone at this position so the DS address is what "
      "arrives.  \"check\" is a caller that passes a pointer reached some "
      "other way (the address of a rewritten register macro, a local "
      "pointer variable): on the host that is a host address, which the "
      "callee's bw_ds_ptr rejects, so each one needs a port answer (a "
      "wrapper that hands the callee the DS address) before its file "
      "enters the build.  A caller whose prototype has a pointer parameter "
      "disagrees with the definition's u32 on LP64.  That mismatch is in "
      "the matched code and outside what C99 guarantees; in practice the "
      "address is the first argument, which every calling convention eidos "
      "targets passes in a register (or a 4-byte stack slot on 32-bit "
      "x86), so the callee reads the DS address from its low 32 bits.")
    w("")
    w("| callee | site | argument | DS |")
    w("|---|---|---|---|")
    for target, rel, line, text, how in sorted(calls):
        w("| %s | %s:%d | %s | %s |" % (target, rel, line, _md_code(text), how))
    w("")
    w("## Register macros rewritten")
    w("")
    w("| macro | defined at | cast to |")
    w("|---|---|---|")
    for rel, line, name, type_ in sorted(macros):
        w("| %s | %s:%d | %s |" % (_md_code(name), rel, line, _md_code(type_)))
    w("")
    return "\n".join(out)


def _need(source: str, old: str, new: str) -> str:
    """A patch of aletheia's text that must find that text.  Without it the
    copy keeps the DS layout silently, so a change in aletheia stops the
    build here instead."""
    if old not in source:
        raise SystemExit("dsaddr.py: the text to patch is gone; review the "
                         "patch against aletheia: %r" % old)
    return source.replace(old, new)


def _need_re(pattern, repl, source: str, flags: int = 0) -> str:
    """_need for a pattern."""
    out, count = re.subn(pattern, repl, source, flags=flags)
    if count == 0:
        raise SystemExit("dsaddr.py: the text to patch is gone; review the "
                         "patch against aletheia: %r" % pattern)
    return out


def _replace_body(source: str, signature: str, body: str) -> str:
    """Replace one C function body while preserving its checked signature."""
    # A translation unit may contain a forward declaration before the
    # definition. Match the opening brace after the signature so we never
    # mistake a later function body for the declaration's body.
    import re
    match = re.search(re.escape(signature) + r"\s*\{", source)
    if not match:
        raise SystemExit("dsaddr.py: function signature disappeared: %r" % signature)
    opening = source.find("{", match.start(), match.end())
    if opening < 0:
        raise SystemExit("dsaddr.py: function body disappeared: %r" % signature)
    depth = 0
    for pos in range(opening, len(source)):
        if source[pos] == "{":
            depth += 1
        elif source[pos] == "}":
            depth -= 1
            if depth == 0:
                return source[:opening] + "{\n" + body + "\n}" + source[pos + 1:]
    raise SystemExit("dsaddr.py: unterminated function body: %r" % signature)


def native_game_allocations(source: str, path: str) -> str:
    """Replace DS-sized native object allocations in generated game copies.

    Aletheia remains the byte-matching ARM input. Generated native copies
    allocate from their native declaration, not a historical DS byte count.
    """
    normalized = path.replace("\\", "/")
    if normalized.endswith("/src/game/ov009/gpibuddy.c"):
        # This mutable callback record is currently three 32-bit scalar
        # fields. A fixed 0x0c extent would silently overflow as soon as any
        # member becomes native-width, while sizeof preserves today's layout.
        source = _need(
            source,
            "anArg = (GPRecvBuddyStatusArg *)gsimalloc(0xc);",
            "anArg = (GPRecvBuddyStatusArg *)gsimalloc(sizeof(*anArg));",
        )
    return source


def native_arcutil_character_upload(source: str, path: str, pointer_width: int) -> str:
    """Keep graphics uploads inside the raw character payload on LP64."""
    normalized = path.replace("\\", "/")
    if pointer_width <= 4 or not normalized.endswith("/src/game/arm9/arc_util.c"):
        return source
    return _need(source,
        "        if (size == 0) {\n"
        "            size = res->size;\n"
        "        }\n"
        "        BG_SYS_LoadTileData((u8)bgId, (const void *)res->data, size, tileOffset);",
        "        if (size == 0) {\n"
        "            size = res->size;\n"
        "        }\n"
        "        /* The native block keeps its DS byte count and relative data\n"
        "         * offset. Never let an LP64 DMA read beyond that payload: on\n"
        "         * the DS adjacent heap bytes were mapped, while host blocks\n"
        "         * end at allocation boundaries. */\n"
        "        if (sizeof(void *) > 4 && size > res->size) {\n"
        "            size = res->size;\n"
        "        }\n"
        "        BG_SYS_LoadTileData((u8)bgId, (const void *)res->data, size, tileOffset);")


def native_nns_snd_sequence_extent(source: str, path: str, pointer_width: int) -> str:
    """Reject malformed SSEQ blocks before they become host command pointers."""
    normalized = path.replace("\\", "/")
    if pointer_width <= 4 or not normalized.endswith("/src/game/arm9/nns_snd_arcplayer.c"):
        return source
    source = _need(source,
        "struct SndArcPlayerEntry {\n"
        "    u32 seqOffset;      /* 0x0: FAT offset, 0xffffffff marks a free record */\n"
        "    u16 bankNo;         /* 0x4 */\n"
        "    u8  initialVolume;  /* 0x6 */\n"
        "    u8  pauseFlag;      /* 0x7 */\n"
        "    u8  priority;       /* 0x8 */\n"
        "    u8  playerNo;       /* 0x9 */\n"
        "    u8  padA[2];\n"
        "};",
        "struct SndArcPlayerEntry {\n"
        "    u32 seqOffset;      /* 0x0: FAT offset, 0xffffffff marks a free record */\n"
        "    u16 bankNo;         /* 0x4 */\n"
        "    u8  initialVolume;  /* 0x6 */\n"
        "    u8  pauseFlag;      /* 0x7 */\n"
        "    u8  priority;       /* 0x8 */\n"
        "    u8  playerNo;       /* 0x9 */\n"
        "    u8  padA[2];\n"
        "};\n\n"
        "static int bw_native_sseq_valid(const struct SndBlock *block)\n"
        "{\n"
        "    const u8 *p = (const u8 *)block;\n"
        "    u32 fileSize = *(const u32 *)(p + 8);\n"
        "    u32 dataOffset = *(const u32 *)(p + 0x18);\n"
        "    return p[0] == 'S' && p[1] == 'S' && p[2] == 'E' && p[3] == 'Q'\n"
        "        && fileSize >= 0x1c && dataOffset >= 0x1c\n"
        "        && dataOffset < fileSize;\n"
        "}")
    source = _need(source,
        "    if (NNSi_SndArcLoadSeq(seqNo, 1, heap, 0, (void **)(&block)) != 0) {\n"
        "        NNSi_SndPlayerFreeSeqPlayer(seqPlayer);\n"
        "        return 0;\n"
        "    }\n"
        "    NNSi_SndPlayerStartSeqPlayer(seqPlayer, (void *)((u8 *)block + block->dataOffset), 0, slot);",
        "    if (NNSi_SndArcLoadSeq(seqNo, 1, heap, 0, (void **)(&block)) != 0) {\n"
        "        NNSi_SndPlayerFreeSeqPlayer(seqPlayer);\n"
        "        return 0;\n"
        "    }\n"
        "    if (sizeof(void *) > 4 && !bw_native_sseq_valid(block)) {\n"
        "        NNSi_SndPlayerFreeSeqPlayer(seqPlayer);\n"
        "        return 0;\n"
        "    }\n"
        "    NNSi_SndPlayerStartSeqPlayer(seqPlayer, (void *)((u8 *)block + block->dataOffset), 0, slot);")
    return _need(source,
        "    NNSi_SndPlayerStartSeqPlayer(seqPlayer, (void *)((u8 *)block + block->dataOffset), entry->seqOffset, slot);",
        "    if (sizeof(void *) > 4 && !bw_native_sseq_valid(block)) {\n"
        "        NNSi_SndPlayerFreeSeqPlayer(seqPlayer);\n"
        "        return 0;\n"
        "    }\n"
        "    NNSi_SndPlayerStartSeqPlayer(seqPlayer, (void *)((u8 *)block + block->dataOffset), entry->seqOffset, slot);")


def native_mystery_palette_resource(source: str, path: str, pointer_width: int) -> str:
    """Resolve Mystery Gift's NCLR payload without widening its DS record."""
    normalized = path.replace("\\", "/")
    if pointer_width <= 4:
        return source
    if normalized.endswith("/src/game/ov121/mystery.c"):
        return _need(source,
            "    data=*(char * *)&((MysteryClactResource *)res)->data;",
            "    data = (char *)res + *(const u32 *)((const u8 *)res + 0x0c);")
    if normalized.endswith("/src/game/ov121/mystery_album.c"):
        return _need(source,
            "    data=((MysteryUtilResData *)res)->data;",
            "    data = (char *)res + *(const u32 *)((const u8 *)res + 0x0c);")
    return source


def native_mystery_util_layouts(source: str, path: str, pointer_width: int) -> str:
    """Size Mystery Gift's native menu-window record by its LP64 layout."""
    normalized = path.replace("\\", "/")
    if pointer_width <= 4 or not normalized.endswith("/src/game/ov121/mystery_util.c"):
        return source
    source = _need(source,
        "} MysteryUtilWindow;",
        "} MysteryUtilWindow;\n"
        "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
        "typedef char MysteryUtilWindow_VisibleOffsetCheck[\n"
        "    __builtin_offsetof(MysteryUtilWindow, visible) == 0x08 ? 1 : -1];\n"
        "typedef char MysteryUtilWindow_SizeCheck[\n"
        "    sizeof(MysteryUtilWindow) == 0x40 ? 1 : -1];\n"
        "#endif")
    source = _need(source,
        "} MysteryUtilMenuWindow;",
        "} MysteryUtilMenuWindow;\n"
        "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
        "typedef char MysteryUtilMenuWindow_KeyCursorOffsetCheck[\n"
        "    __builtin_offsetof(MysteryUtilMenuWindow, keyCursor) == 0x58 ? 1 : -1];\n"
        "typedef char MysteryUtilMenuWindow_SizeCheck[\n"
        "    sizeof(MysteryUtilMenuWindow) == 0x70 ? 1 : -1];\n"
        "#endif")
    source = _need(source,
        "} MysteryUtilWindowSlot;",
        "} MysteryUtilWindowSlot;\n"
        "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
        "typedef char MysteryUtilWindowList_ItemsOffsetCheck[\n"
        "    __builtin_offsetof(MysteryUtilWindowList, items) == 0x20 ? 1 : -1];\n"
        "typedef char MysteryUtilWindowSlot_WindowOffsetCheck[\n"
        "    __builtin_offsetof(MysteryUtilWindowSlot, window) == 0x10 ? 1 : -1];\n"
        "#endif")
    source = _need(source,
        "p = allocate(heap, 0x40, d_021DFBA0, PM_SRC_LINE(0x184, 0x182));",
        "p = allocate(heap, sizeof(MysteryUtilMenuWindow), d_021DFBA0, PM_SRC_LINE(0x184, 0x182));")
    source = _need(source,
        "p = GFL_HEAP_Alloc(heap, 0x40, 0, (char *)d_021DFBA0, PM_SRC_LINE(0x1ae, 0x1ac));",
        "p = GFL_HEAP_Alloc(heap, sizeof(MysteryUtilMenuWindow), 0, (char *)d_021DFBA0, PM_SRC_LINE(0x1ae, 0x1ac));")
    source = _need(source,
        "p = GFL_HEAP_Alloc(heap, 0x28, 0, (char *)d_021DFBA0, PM_SRC_LINE(0x55, 0x53));",
        "p = GFL_HEAP_Alloc(heap, sizeof(MysteryUtilWindow), 0, (char *)d_021DFBA0, PM_SRC_LINE(0x55, 0x53));")
    source = source.replace("MI_CpuFill8(p, 0, 0x40);",
                            "MI_CpuFill8(p, 0, sizeof(MysteryUtilMenuWindow));")
    source = source.replace("MI_CpuFill8(p, 0, 0x28);",
                            "MI_CpuFill8(p, 0, sizeof(MysteryUtilWindow));")
    source = source.replace("p[4]", "((MysteryUtilWindow *)p)->visible")
    source = _need(source,
        "MysteryUtilWindowSlot *slot=(MysteryUtilWindowSlot *)(out+i*4);",
        "MysteryUtilWindowSlot *slot=(MysteryUtilWindowSlot *)(out + "
        "__builtin_offsetof(MysteryUtilWindowList, items) - "
        "__builtin_offsetof(MysteryUtilWindowSlot, window) + i * sizeof(void *));")
    source = _need(source,
        "void *MYSTERY_UTIL_CreateWindowList(void *a,const char *desc,u32 n,u16 b,u8 c,struct PrintQueue *d,struct MsgBank *e,struct GfFont *f,u16 heap)\n{\n    u32 i;",
        "extern u32 bw_ds_addr_of(const void *);\n"
        "extern void *bw_ds_ptr(u32);\n"
        "\n"
        "void *MYSTERY_UTIL_CreateWindowList(void *a,const char *desc,u32 n,u16 b,u8 c,struct PrintQueue *d,struct MsgBank *e,struct GfFont *f,u16 heap)\n{\n"
        "    u32 i;\n    u32 descriptorStride;\n    int nativeEntries;\n    MysteryUtilMenuEntry entry;\n")
    source = _need(source,
        "    int size=n*sizeof(void *)+(sizeof(MysteryUtilWindowList)-sizeof(void *));",
        "    int size=n*sizeof(void *)+(sizeof(MysteryUtilWindowList)-sizeof(void *));\n"
        "    nativeEntries = bw_ds_addr_of(desc) == 0;\n"
        "    descriptorStride = nativeEntries ? sizeof(MysteryUtilMenuEntry) : 24;\n")
    source = _need(source,
        "        const char *v=desc+i*24;",
        "        const char *v=desc+i*descriptorStride;\n"
        "        if (nativeEntries) {\n"
        "            entry = *(const MysteryUtilMenuEntry *)v;\n"
        "        } else {\n"
        "            u32 stringAddress;\n"
        "            entry.u0.flags = *(const u32 *)v;\n"
        "            entry.messageId = *(const int *)(v + 4);\n"
        "            stringAddress = *(const u32 *)(v + 8);\n"
        "            entry.str.stringPtr = stringAddress >= 0x02000000u && stringAddress <= 0x07ffffffu\n"
        "                ? bw_ds_ptr(stringAddress) : (void *)(uptr)stringAddress;\n"
        "            entry.layoutMode = *(const int *)(v + 12);\n"
        "            entry.posX = *(const short *)(v + 16);\n"
        "            entry.posY = *(const short *)(v + 18);\n"
        "            entry.color = *(const unsigned short *)(v + 20);\n"
        "        }")
    for old, new in (
        ("((MysteryUtilMenuEntry *)v)->u0.bytes[0]", "entry.u0.bytes[0]"),
        ("((MysteryUtilMenuEntry *)v)->u0.bytes[1]", "entry.u0.bytes[1]"),
        ("((MysteryUtilMenuEntry *)v)->u0.bytes[2]", "entry.u0.bytes[2]"),
        ("((MysteryUtilMenuEntry *)v)->u0.bytes[3]", "entry.u0.bytes[3]"),
        ("((MysteryUtilMenuEntry *)v)->posX", "entry.posX"),
        ("((MysteryUtilMenuEntry *)v)->posY", "entry.posY"),
        ("((MysteryUtilMenuEntry *)v)->layoutMode", "entry.layoutMode"),
        ("((MysteryUtilMenuEntry *)v)->color", "entry.color"),
        ("((MysteryUtilMenuEntry *)v)->str.stringPtr", "entry.str.stringPtr"),
        ("((MysteryUtilMenuEntry *)v)->messageId", "entry.messageId"),
    ):
        source = _need(source, old, new)
    source = _need(source,
        "    t = d_021DF7C0;",
        "    if (sizeof(void *) == 4) {\n"
        "        t = d_021DF7C0;\n"
        "    } else {\n"
        "        for (i = 0; i < 4; i++) {\n"
        "            const u8 *record = (const u8 *)&d_021DF7C0 + i * 24;\n"
        "            MI_CpuCopy8(record, &t.r[i], 8);\n"
        "            MI_CpuCopy8(record + 12, t.r[i].rest, 12);\n"
        "        }\n"
        "    }")
    return source


def native_mystery_graphic_layouts(source: str, path: str, pointer_width: int) -> str:
    """Allocate Mystery Gift graphics work at its native camera-bearing extent."""
    normalized = path.replace("\\", "/")
    if pointer_width <= 4 or not normalized.endswith("/src/game/ov121/mystery_graphic.c"):
        return source
    source = _need(source,
        "#include \"mystery.h\"",
        "#include \"mystery.h\"\n"
        "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
        "typedef char MysteryGraphicWork_CameraOffsetCheck[\n"
        "    __builtin_offsetof(MysteryGraphicWork, camera) == 0x18 ? 1 : -1];\n"
        "typedef char MysteryGraphicWork_SizeCheck[\n"
        "    sizeof(MysteryGraphicWork) == 0x38 ? 1 : -1];\n"
        "#endif")
    source = _need(source,
        "p=GFL_HEAP_Alloc(heap,28,0,(char *)d_021DFB8C,448);",
        "p=GFL_HEAP_Alloc(heap,sizeof(MysteryGraphicWork),0,(char *)d_021DFB8C,448);")
    source = _need(source,
        "MI_CpuFill8(p,0,28);",
        "MI_CpuFill8(p,0,sizeof(MysteryGraphicWork));")
    return source


def native_mystery_album_descriptors(source: str, path: str, pointer_width: int) -> str:
    """Materialize static 24-byte album descriptors into native records."""
    normalized = path.replace("\\", "/")
    if pointer_width <= 4 or not normalized.endswith("/src/game/ov121/mystery_album.c"):
        return source
    source = _need(source,
        "    config=d_021DF99C;",
        "    {\n"
        "        u32 descriptorIndex;\n"
        "        for (descriptorIndex = 0; descriptorIndex < 5; descriptorIndex++) {\n"
        "            const u8 *record = (const u8 *)&d_021DF99C + descriptorIndex * 24;\n"
        "            u32 stringAddress;\n"
        "            MI_CpuCopy8(record, &config.e[descriptorIndex], 8);\n"
        "            stringAddress = *(const u32 *)(record + 8);\n"
        "            config.e[descriptorIndex].str.stringPtr =\n"
        "                stringAddress >= 0x02000000u && stringAddress <= 0x07ffffffu\n"
        "                    ? bw_ds_ptr(stringAddress) : (void *)(uptr)stringAddress;\n"
        "            MI_CpuCopy8(record + 12, (u8 *)&config.e[descriptorIndex] + 16, 12);\n"
        "        }\n"
        "    }")
    source = _need(source,
        "#include \"mystery_album_types.h\"",
        "#include \"mystery_album_types.h\"\nextern void *bw_ds_ptr(u32);")
    return source


def native_nns_cell_draw(source: str, path: str, pointer_width: int) -> str:
    """Read live NNS cell animations through their native LP64 type.

    The upstream renderer's CellDrawCmd is a DS-offset view into CellAnim.
    On LP64 its pointer-bearing AnimCtrl grows, so that view reads unrelated
    controller fields instead of the current cell and SRT state. Stage the
    read-only draw arguments from the canonical native object; its cell and
    resource ownership remain with the original animation.
    """
    if (not pointer_width or pointer_width <= 4 or not
            path.replace("\\", "/").endswith("/src/game/arm9/nns_g2d_renderer.c")):
        return source
    source = _need(source, '#include "nns_g2d_renderer_types.h"',
                   '#include "nns_g2d_renderer_types.h"\n'
                   '#include "nns_g2d_anim_types.h"')
    # The inputs are signed 16-bit SRT or hierarchy coordinates. Negating a
    # coordinate can produce +32768, so multiplication by FX32_ONE remains
    # in range while left-shifting a negative value would be undefined C.
    shift = "NNS_G2dTranslate(x << 12, y << 12, 0);"
    if source.count(shift) != 3:
        raise SystemExit("dsaddr.py: unexpected NNS translation sites")
    source = source.replace(shift, "NNS_G2dTranslate(x * 4096, y * 4096, 0);")
    source = _need(source, "NNS_G2dTranslate(x_ << 12, y_ << 12, 0);",
                   "NNS_G2dTranslate(x_ * 4096, y_ * 4096, 0);")
    return _need(source,
        "void NNSi_G2dRendererDrawCellTransformed(struct CellDrawCmd *c)\n"
        "{\n    void *a = c->handle;",
        "void NNSi_G2dRendererDrawCellTransformed(struct CellDrawCmd *c)\n"
        "{\n"
        "    const CellAnim *native = (const CellAnim *)(const void *)c;\n"
        "    struct CellDrawCmd view = {0};\n"
        "    view.handle = (void *)native->pCurrentCell;\n"
        "    view.drawFlag = native->transferStateHandle;\n"
        "    view.scaleX = native->srtCtrl.scaleX;\n"
        "    view.scaleY = native->srtCtrl.scaleY;\n"
        "    view.transX = native->srtCtrl.transX;\n"
        "    view.transY = native->srtCtrl.transY;\n"
        "    view.angle = native->srtCtrl.rotZ;\n"
        "    view.flags = native->srtCtrl.dirtyFlags;\n"
        "    c = &view;\n"
        "    void *a = c->handle;")


def native_nns_renderer_views(source: str, path: str, pointer_width: int) -> str:
    """Use native NNS renderer and cell fields at shared LP64 boundaries.

    These upstream views overlay DS offsets on live NNS objects. The native
    renderer owns the widened pointers, so both the callbacks and CLACT must
    address its actual members. Serialized cell bounds follow the native cell
    header constructed by CLACT_CreateNativeCellBankView.
    """
    if not pointer_width or pointer_width <= 4:
        return source
    path = path.replace("\\", "/")

    # Each file exclusively owns its live singleton pointer. The DS slots
    # are four bytes wide and abut unrelated globals, so even a NULL native
    # pointer store into the old binding would overwrite the next slot.
    for filename, ctype, name in (
        ("nns_g2d_renderer_core.c", "NNSG2dRndCoreInstance", "sRndCoreInstance"),
        ("clact.c", "struct ClactSys", "g_ClactSystem"),
    ):
        if path.endswith("/src/game/arm9/" + filename):
            declaration = f"{ctype} *{name};"
            source = _need(source, "extern " + declaration,
                           f"#undef {name}\nstatic {declaration}")
            break

    if path.endswith(("/src/game/arm9/nns_g2d_renderer.c",
                      "/src/game/arm9/nns_g2d_renderer_mtx_cache.c")):
        # The DS renderer uses interior symbols for members of one BSS
        # object. On LP64 the live renderer pointer widens, moving the matrix
        # stacks. Bind every view to its native member so reset, transform,
        # and affine-cache code operate on the same storage.
        owner = path.endswith("/nns_g2d_renderer.c")
        multicell = ("typedef struct MCRenderState {\n"
                     "    u16 currentCellAnimIdx;\n"
                     "    u16 pad16_;\n"
                     "    void *cellAnimMtxCacheTbl[256];\n"
                     "    BOOL bDrawMC;\n"
                     "} MCRenderState;")
        ownership = (
            "\n#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
            "#undef g_02147B88\n"
            "#undef g_02147B88_head\n"
            "#undef g_02147B98\n"
            "#undef g_02147C18\n"
            "#undef g_02147D18\n"
            "#undef g_02148018\n"
            "#undef g_02148718\n"
            + ("struct RendererBss bw_nns_renderer_state;\n"
               "MCRenderState bw_nns_multicell_state;\n"
               if owner else
               "extern struct RendererBss bw_nns_renderer_state;\n"
               "extern MCRenderState bw_nns_multicell_state;\n") +
            "#define g_02147B88 bw_nns_renderer_state\n"
            "#define g_02147B88_head bw_nns_renderer_state\n"
            "#define g_02147B98 bw_nns_renderer_state.fxZStack_\n"
            "#define g_02147C18 bw_nns_renderer_state.mtxStateStack_\n"
            "#define g_02147D18 bw_nns_renderer_state.mtxStack_\n"
            "#define g_02148018 bw_nns_renderer_state.mtxStackFor2DHW_\n"
            "#define g_02148718 bw_nns_multicell_state\n"
            "#endif")
        source = _need(source, multicell, multicell + ownership)
        declarations = (
            "extern struct RendererBss g_02147B88;\n",
            "extern fx32 g_02147B98[];\n",
            "extern MtxFx32 g_02147D18[];\n",
            "extern MtxFx32 g_02148018[];\n",
        )
        declarations += (
            "extern struct RendererBssHead g_02147B88_head;\n",
            "extern MCMMtxState g_02147C18[];\n",
            "extern MCRenderState g_02148718;\n",
        ) if owner else ("extern MCMMtxState g_02147C18[32];\n",)
        for declaration in declarations:
            source = _need(source, declaration, "")
        if owner:
            source = _need(source, "MIi_CpuClearFast(0, g_02147C18, 0x100);",
                           "MIi_CpuClearFast(0, g_02147C18, sizeof(g_02147C18));")
    if path.endswith("/src/game/arm9/nns_g2d_renderer_mtx_cache.c"):
        for value in (0, 1):
            source = _need(source, "pDrawState->cullResult = %d;" % value,
                           "((NNSG2dRndCoreInstance *)(void *)pDrawState)"
                           "->bDrawEnable = %d;" % value)
    elif path.endswith("/src/game/arm9/nns_g2d_renderer.c"):
        source = _need_re(r"typedef union \{\n    u32 attr01;.*?\} OamAttr;",
                          "typedef GXOamAttr OamAttr;", source, re.DOTALL)
        source = _need(source, "c->oam", "((NNSG2dRndCoreInstance *)"
                       "(void *)c)->currentOam")
    elif path.endswith("/src/game/arm9/clact.c"):
        source = _need_re(
            r"^struct Renderer \{\n.*?^\};",
            "struct Renderer {\n"
            "    NNSG2dRendererInstance native;\n"
            "    struct Surface *surfaces;\n"
            "    u32 n_surfaces;\n"
            "};", source, re.MULTILINE | re.DOTALL)
        for old, new in (
            ("cull_reset", "rendererCore.bDrawEnable"),
            ("active", "spriteZoffsetStep"),
            ("flags", "overwriteEnableFlag"),
            ("bg_priority", "overwritePriority"),
            ("obj_mode", "overwriteObjMode"),
            ("mosaic", "overwriteMosaicFlag"),
        ):
            source = _need(source, "renderer->" + old,
                           "renderer->native." + new)

        # On ARM the CLACT surface's cull slot aliases the NNS surface's
        # before-OAM callback. Its first argument is the renderer core, not
        # the surface. Adapt the original callback to the native signature.
        source = _need(source,
            "void CLACT_SetSurfaceCulling(struct Renderer *renderer, int enable)\n{",
            "static void CLACT_NativeCullOam(void *renderer, void *surface, "
            "void *cell, void *oam, MtxFx32 *mtx)\n"
            "{\n"
            "    (void)cell; (void)oam;\n"
            "    CLACT_CullOam((struct Surface *)renderer, "
            "(struct ViewRect *)surface, 0, 0, (struct Affine2D *)(void *)mtx);\n"
            "}\n\n"
            "void CLACT_SetSurfaceCulling(struct Renderer *renderer, int enable)\n{")
        source = _need(source, "renderer->surfaces[i].cull = cull_fn;",
            "((NNSG2dRenderSurface *)(void *)&renderer->surfaces[i])"
            "->pBeforeDrawOamBackFunc = cull_fn ? CLACT_NativeCullOam : 0;")
        cull_signature = ("void CLACT_CullOam(struct Surface *surface, "
                          "struct ViewRect *view, s32 unused_arg2, "
                          "s32 unused_arg3, struct Affine2D *affine)")
        source = _need(source, cull_signature +
            "\n{\n    s32 shape = surface->oam.attr01 & 0xC000C000;",
            cull_signature + "\n{\n"
            "    NNSG2dRndCoreInstance *native = (NNSG2dRndCoreInstance *)(void *)surface;\n"
            "    struct ViewRect view_copy;\n"
            "    struct Affine2D affine_copy;\n"
            "    memcpy(&view_copy, view, sizeof(view_copy));\n"
            "    memcpy(&affine_copy, affine, sizeof(affine_copy));\n"
            "    view = &view_copy;\n"
            "    affine = &affine_copy;\n"
            "    s32 shape = native->currentOam.attr01 & 0xC000C000;")
        for axis, size in (("x", "X"), ("y", "Y")):
            for suffix, extra in (("0", ""), ("1", " + Size%s(shape)" % size)):
                expr = "Repeat%s(surface->oam.%s)%s" % (size, axis, extra)
                native_expr = "Repeat%s(native->currentOam.%s)%s" % (size, axis, extra)
                if extra:
                    expr, native_expr = "(" + expr + ")", "(" + native_expr + ")"
                source = _need(source,
                    "s32 %s%s = %s << 12;" % (axis, suffix, expr),
                    "s32 %s%s = %s * 4096;" % (axis, suffix, native_expr))
        source = _need(source, "surface->visible = CLACT_IsRectInView(",
                       "native->bDrawEnable = CLACT_IsRectInView(")

        attr = "    u16 attr = cell->attr;"
        branch = "    if (((attr >> 11) & 1) == 1) {\n"
        if source.count(attr) != 2 or source.count(branch) != 2:
            raise SystemExit("dsaddr.py: unexpected CLACT cell culling sites")
        source = source.replace(attr,
            "    u16 attr;\n"
            "    memcpy(&attr, (const u8 *)cell + "
            "offsetof(NNSG2dCellData, cellAttr), sizeof(attr));")
        source = source.replace(branch, branch +
            "        s16 bounds[4];\n"
            "        memcpy(bounds, (const u8 *)cell + "
            "sizeof(NNSG2dCellData), sizeof(bounds));\n")
        for field, index in (("max_x", 0), ("max_y", 1),
                             ("min_x", 2), ("min_y", 3)):
            old = "cell->%s << 12" % field
            if source.count(old) != 2:
                raise SystemExit("dsaddr.py: unexpected CLACT cell bound: " + field)
            source = source.replace(old, "((s32)bounds[%d] * 4096)" % index)
        source = _need(source, "(-half_extent) << 12", "(-half_extent) * 4096")
        source = _need(source, "-half_extent << 12", "-half_extent * 4096")
    return source


def native_variadic_abi(source: str, path: str) -> str:
    """Promote narrow parameters immediately preceding native varargs.

    C requires va_start's last named parameter to be compatible with its
    default-promoted type. MWCC accepted u8/u16 here; Clang correctly reports
    undefined behavior. Native callers must see the promoted declaration too,
    so generated copies shadow just that declaration while including the
    original Aletheia header for every other API.
    """
    normalized = path.replace("\\", "/")
    if normalized.endswith("/src/game/arm9/wm_system.c"):
        source = _need(
            source,
            "WMErrCode WMi_SendCommand(WMApiid id, u16 paramNum, ...);",
            "WMErrCode WMi_SendCommand(WMApiid id, int paramNum, ...);",
        )
        source = _need(
            source,
            "WMErrCode WMi_SendCommand(WMApiid id, u16 paramNum, ...)\n{",
            "WMErrCode WMi_SendCommand(WMApiid id, int paramNum, ...)\n{",
        )
    elif '#include "wm_system.h"' in source:
        source = source.replace(
            '#include "wm_system.h"',
            '#define WMi_SendCommand WMi_SendCommand_DS_ABI\n'
            '#include "wm_system.h"\n'
            '#undef WMi_SendCommand\n'
            'WMErrCode WMi_SendCommand(WMApiid id, int paramNum, ...);',
        )
    elif '#include "../arm9/wm_system.h"' in source:
        source = source.replace(
            '#include "../arm9/wm_system.h"',
            '#define WMi_SendCommand WMi_SendCommand_DS_ABI\n'
            '#include "../arm9/wm_system.h"\n'
            '#undef WMi_SendCommand\n'
            'WMErrCode WMi_SendCommand(WMApiid id, int paramNum, ...);',
        )

    if normalized.endswith("/src/game/ov093/btl_server_cmd.c"):
        source = _need(
            source,
            '#include "btl_server_cmd_types.h"',
            '#undef BTL_SERVER_CMD_PushVariable\n'
            '#define BTL_SERVER_CMD_PushVariable BTL_SERVER_CMD_PushVariable_DS_ABI\n'
            '#include "btl_server_cmd_types.h"\n'
            '#undef BTL_SERVER_CMD_PushVariable\n'
            '#define BTL_SERVER_CMD_PushVariable ov093_BTL_SERVER_CMD_PushVariable',
        )
        source = _need(
            source,
            "void BTL_SERVER_CMD_PushVariable(BtlServerCmdQueue *queue, u8 id, ...)\n{",
            "void BTL_SERVER_CMD_PushVariable(BtlServerCmdQueue *queue, int id, ...)\n{",
        )
    elif '#include "btl_server_cmd.h"' in source:
        source = source.replace(
            '#include "btl_server_cmd.h"',
            '#undef BTL_SERVER_CMD_PushVariable\n'
            '#define BTL_SERVER_CMD_PushVariable BTL_SERVER_CMD_PushVariable_DS_ABI\n'
            '#include "btl_server_cmd.h"\n'
            '#undef BTL_SERVER_CMD_PushVariable\n'
            '#define BTL_SERVER_CMD_PushVariable ov093_BTL_SERVER_CMD_PushVariable\n'
            'void BTL_SERVER_CMD_PushVariable(BtlServerCmdQueue *queue, int id, ...);',
        )
    return source


def native_defined_locals(source: str, path: str) -> str:
    """Make selected native control-flow defaults explicit.

    Release builds use -ftrivial-auto-var-init=zero, but that is a diagnostic
    safety net rather than valid C semantics. These shared subsystems contain
    reads on paths without a language-level initializer. Give them defined
    native values, preserving semantic sentinels where the control flow has
    one.
    """
    normalized = path.replace("\\", "/")
    replacements = {
        "/src/game/arm9/nns_snd_waveout.c": (
            ("    int loopStartUnits;", "    int loopStartUnits = 0;"),
            ("    int loopLength;", "    int loopLength = 0;"),
        ),
        "/src/game/arm9/wm_system.c": (
            ("            u16 state, aid, myAid, reason;",
             "            u16 state = 0, aid, myAid, reason;"),
        ),
        "/src/game/ov093/btl_server_flow.c": (
            ("    int saved;\n    int ret;",
             "    int saved = 0;\n    int ret;"),
            # targetSlot 6 means no position: preserve mon == NULL and make
            # the state sentinel consumed by the item-command paths explicit.
            ("  mon = 0;\n  initial = 0;\n  if (targetSlot != 6)",
             "  mon = 0;\n  initial = 0;\n"
             "  monId = 0;\n  condition = 0;\n  state = 6;\n"
             "  if (targetSlot != 6)"),
        ),
        "/src/game/ov114/dwci_nd.c": (
            # HTTP request producers assign reasons 1, 2, or 3. A damaged or
            # partially initialized request must report the module's generic
            # connection failure instead of passing an indeterminate result
            # to the completion callback.
            ("                case 3:\n"
             "                    result = DWCi_Ndi_response_contents(res, hrq) ? 0 : 3;\n"
             "                    break;\n"
             "                }",
             "                case 3:\n"
             "                    result = DWCi_Ndi_response_contents(res, hrq) ? 0 : 3;\n"
             "                    break;\n"
             "                default:\n"
             "                    result = 3;\n"
             "                    break;\n"
             "                }"),
        ),
    }
    for suffix, edits in replacements.items():
        if normalized.endswith(suffix):
            for old, new in edits:
                source = _need(source, old, new)
            break
    return source


def native_musical_camera_target(source: str, path: str) -> str:
    """Only update the musical camera from an actor with a valid position.

    The recovered function deliberately checks whether the selected actor
    exists, but then consumes the position-derived target even when it does
    not. Preserve manual scrolling and the existing valid-actor mapping while
    skipping automatic tracking for an absent actor.
    """
    if not path.replace("\\", "/").endswith(
            "/src/game/ov132/sta_acting.c"):
        return source
    source = _need(
        source,
        "    signed short target;\n    u8 index;",
        "    signed short target;\n    int targetValid = 0;\n    u8 index;")
    source = _need(
        source,
        "                target = (float)v.x / 4096.0f - 128.0f;\n"
        "            }\n"
        "        } else {\n"
        "            STA_ACT_LIGHT_GetElemPos((void *)(((struct ActingScene *)p)->charSystem), (char *)(((struct ActingScene *)p)->charSlots[((struct ActingScene *)p)->highlightActor]), (StaActLightVec3 *)&v);\n"
        "            target = (float)v.x / 4096.0f - 128.0f;\n"
        "        }\n"
        "        if (target > 256) target = 256;\n"
        "        else if (target < 0) target = 0;\n"
        "        if (target != ((struct ActingScene *)p)->scrollX) ((struct ActingScene *)p)->scrollTargetX = target;",
        "                target = (float)v.x / 4096.0f - 128.0f;\n"
        "                targetValid = 1;\n"
        "            }\n"
        "        } else {\n"
        "            STA_ACT_LIGHT_GetElemPos((void *)(((struct ActingScene *)p)->charSystem), (char *)(((struct ActingScene *)p)->charSlots[((struct ActingScene *)p)->highlightActor]), (StaActLightVec3 *)&v);\n"
        "            target = (float)v.x / 4096.0f - 128.0f;\n"
        "            targetValid = 1;\n"
        "        }\n"
        "        if (targetValid) {\n"
        "            if (target > 256) target = 256;\n"
        "            else if (target < 0) target = 0;\n"
        "            if (target != ((struct ActingScene *)p)->scrollX) ((struct ActingScene *)p)->scrollTargetX = target;\n"
        "        }")
    return source


def native_lp64_pointer_arrays(source: str, path: str) -> str:
    """Use typed native pointer arrays in recovered overlay code.

    These DS expressions step through arrays of pointers with a four-byte
    stride.  The corresponding declarations are present in the overlay
    sources, so native builds must index those members instead.
    """
    normalized = path.replace("\\", "/")
    if normalized.endswith("/src/game/ov112/mus_shot_photo.c"):
        source = _need(
            source,
            "    for(i=0;i<4;i++) GFL_HEAP_Free(*(void **)(scene+i*4+8));",
            "    for (i = 0; i < 4; i++) GFL_HEAP_Free(((ShotScene *)scene)->objects[i]);")
    elif normalized.endswith("/src/game/ov132/sta_act_script.c"):
        source = _need(
            source,
            "    char **slot;\n    void *cur;",
            "    void *cur;")
        source = _need(
            source,
            "        slot = (char **)(p + i * 4);\n        if (slot[3] != 0) {\n"
            "            VM_End(((struct ScriptEntry *)(slot[3]))->vm);\n"
            "            VM_Delete(((struct ScriptEntry *)(slot[3]))->vm);\n"
            "            if (((struct ScriptEntry *)(slot[3]))->flags & 8) GFL_HEAP_Free(((struct ScriptEntry *)(slot[3]))->table);\n"
            "            GFL_HEAP_Free(slot[3]);\n            slot[3] = 0;",
            "        if (((struct ScriptSystem *)p)->scripts[i] != 0) {\n"
            "            VM_End(((struct ScriptEntry *)((struct ScriptSystem *)p)->scripts[i])->vm);\n"
            "            VM_Delete(((struct ScriptEntry *)((struct ScriptSystem *)p)->scripts[i])->vm);\n"
            "            if (((struct ScriptEntry *)((struct ScriptSystem *)p)->scripts[i])->flags & 8) GFL_HEAP_Free(((struct ScriptEntry *)((struct ScriptSystem *)p)->scripts[i])->table);\n"
            "            GFL_HEAP_Free(((struct ScriptSystem *)p)->scripts[i]);\n"
            "            ((struct ScriptSystem *)p)->scripts[i] = 0;")
        source = _need(source, "    char **slot;\n    u8 i;\n    int ready;",
                        "    u8 i;\n    int ready;")
        source = _need(
            source,
            "            slot = (char **)(p + i * 4);\n            if (slot[3] != 0) {\n"
            "                if (STA_ACT_SCRIPT_RunScript(p, slot[3]) == 1) {\n"
            "                    GFL_HEAP_Free(slot[3]);\n                    slot[3] = 0;\n"
            "                } else {\n                    if ((((struct ScriptEntry *)(slot[3]))->flags & 2) && !(((struct ScriptEntry *)(slot[3]))->flags & 4)) ready = 0;",
            "            if (((struct ScriptSystem *)p)->scripts[i] != 0) {\n"
            "                if (STA_ACT_SCRIPT_RunScript(p, ((struct ScriptSystem *)p)->scripts[i]) == 1) {\n"
            "                    GFL_HEAP_Free(((struct ScriptSystem *)p)->scripts[i]);\n"
            "                    ((struct ScriptSystem *)p)->scripts[i] = 0;\n"
            "                } else {\n"
            "                    if ((((struct ScriptEntry *)((struct ScriptSystem *)p)->scripts[i])->flags & 2) && !(((struct ScriptEntry *)((struct ScriptSystem *)p)->scripts[i])->flags & 4)) ready = 0;")
    elif normalized.endswith("/src/game/ov132/sta_acting.c"):
        source = _need(
            source,
            "unsigned char STA_ACTING_GetRecordScore(char *p, unsigned int player) { return *(unsigned short *)(((char **)(((char *)((struct ActingScene *)p)->input) + player * 4))[1] + 0x4A); }",
            "unsigned char STA_ACTING_GetRecordScore(char *p, unsigned int player) { return ((struct ActingScene *)p)->input->players[player]->score; }")
    elif normalized.endswith("/src/game/ov225/manual_list.c"):
        source = _need(
            source,
            "for(i=0;i<8;i++) if(*(u8 **)(work+i*4+12)) APP_TASKMENU_WIN_Delete((struct TaskMenuWin *)(*(u8 **)(work+i*4+12)));",
            "for (i = 0; i < 8; i++) if (((struct ManualListWork *)work)->win[i]) APP_TASKMENU_WIN_Delete(((struct ManualListWork *)work)->win[i]);")
    return source


def native_symbol_map_calls(source: str, path: str) -> str:
    """Match recovered symbol-map declarations to their actual consumers.

    The ARM source has K&R declarations that leave the signatures unspecified;
    one recovered helper also carries an unused fourth parameter, while its
    only caller supplies three. Another call passes four values to a two-
    argument grid lookup. Normalize only the LP64 generated copy so compiler
    diagnostics expose real signature disagreements elsewhere in the closure.
    """
    if not path.replace("\\", "/").endswith("/src/game/ov010/symbol_map.c"):
        return source
    source = _need(source, "u8 SYMBOL_MAP_FindGridIndex();",
                   "u8 SYMBOL_MAP_FindGridIndex(u8 *grid, int id);")
    source = _need(source, "int SYMBOL_MAP_GetNeighborCellId();",
                   "int SYMBOL_MAP_GetNeighborCellId(u8 *grid, int cellId, unsigned dir);")
    source = _need(
        source,
        "int SYMBOL_MAP_GetNeighborCellId(grid, cellId, dir, extra)\n"
        "u8 *grid;\nint cellId;\nunsigned dir;\nint extra;",
        "int SYMBOL_MAP_GetNeighborCellId(grid, cellId, dir)\n"
        "u8 *grid;\nint cellId;\nunsigned dir;")
    source = _need(
        source,
        "SYMBOL_MAP_FindGridIndex((u8 *)grid, cellId, dir, extra)",
        "SYMBOL_MAP_FindGridIndex((u8 *)grid, cellId)")
    return source


def native_particle_callback_view(source: str, path: str,
                                  pointer_width: int) -> str:
    """Keep the DS Obj3D callback contract at the native particle boundary.

    Native SPL emitters have widened list links and cannot be passed as the
    old Obj3D layout. Give each native emitter a persistent Obj3D-shaped view;
    public effect handles and callbacks use that view, while kill and update
    paths translate to or synchronize the actual SPL emitter.
    """
    if not pointer_width or pointer_width <= 4:
        return source
    path = path.replace("\\", "/")

    if path.endswith("/src/game/arm9/particle.c"):
        # The native handle bridge uses NULL in this translation unit; the
        # matched source's other headers do not guarantee that stddef is
        # included on every host compiler.
        source = _need(
            source,
            '#include "billboard_act_shared_types.h"',
            '#include <stddef.h>\n#include "billboard_act_shared_types.h"')
        obj3d = (
            "    void  (*callback)(void *, int);\n"
            "    void   *userData;\n"
            "};")
        source = _need(
            source, obj3d,
            "    void  (*callback)(void *, int);\n"
            "    void   *userData;\n"
            "    struct SPLEmitter *native;\n"
            "};\n"
            "typedef char eidos_obj3d_blk_offset[__builtin_offsetof(struct Obj3D, blk) == 0x40 ? 1 : -1];\n"
            "typedef char eidos_obj3d_emit_pos_offset[__builtin_offsetof(struct Obj3D, emitPos) == 0x4c ? 1 : -1];\n"
            "typedef char eidos_obj3d_pos_offset[__builtin_offsetof(struct Obj3D, pos) == 0x58 ? 1 : -1];\n"
            "typedef char eidos_obj3d_callback_offset[__builtin_offsetof(struct Obj3D, callback) == 0xb8 ? 1 : -1];\n\n"
            "typedef char eidos_obj3d_block_ents_offset[__builtin_offsetof(struct Blk, ents) == 0x30 ? 1 : -1];\n"
            "typedef char eidos_obj3d_inner_pos_offset[__builtin_offsetof(struct BlkInner, pos) == 4 ? 1 : -1];\n\n"
            "extern void SPL_EMITTER_SetGamePosition(struct SPLEmitter *, const Vec3 *);\n"
            "static struct SPLEmitter *PARTICLE_GetNativeEmitterHandle(struct SPLEmitter *effect)\n"
            "{\n"
            "    return ((struct Obj3D *)effect)->native;\n"
            "}")
        source = _need(
            source,
            "    e->emitPos.z = q->z + e->blk->inner->pos.z;\n"
            "}",
            "    e->emitPos.z = q->z + e->blk->inner->pos.z;\n"
            "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
            "    if (e->native != 0)\n"
            "        SPL_EMITTER_SetGamePosition(e->native, &e->emitPos);\n"
            "#endif\n"
            "}")
        source = _need(
            source,
            "void PARTICLE_KillEffect(struct ParticleSys *sys, struct SPLEmitter *effect)\n",
            "static struct SPLEmitter *PARTICLE_GetNativeEmitterHandle(struct SPLEmitter *effect);\n\n"
            "void PARTICLE_KillEffect(struct ParticleSys *sys, struct SPLEmitter *effect)\n")
        source = _need(
            source,
            "void PARTICLE_KillEffect(struct ParticleSys *sys, struct SPLEmitter *effect)\n"
            "{\n"
            "    SPL_EMITTER_FreeResource((char *)sys->engine, (char *)effect);",
            "void PARTICLE_KillEffect(struct ParticleSys *sys, struct SPLEmitter *effect)\n"
            "{\n"
            "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
            "    if (effect != NULL && effect != (struct SPLEmitter *)-1)\n"
            "        effect = PARTICLE_GetNativeEmitterHandle(effect);\n"
            "#endif\n"
            "    SPL_EMITTER_FreeResource((char *)sys->engine, (char *)effect);")
        return source

    if not path.endswith("/src/game/arm9/spl_emitter.c"):
        return source

    emitter = (
        "typedef struct SPLEmitter {\n"
        "    struct SPLEmitter *next;")
    source = _need(
        source, emitter,
        "typedef struct SPLCompatInner {\n"
        "    u8 pad00[4];\n"
        "    VecFx32 pos;\n"
        "} SPLCompatInner;\n\n"
        "typedef struct SPLCompatEnt {\n"
        "    void *fn;\n"
        "    void *data;\n"
        "} SPLCompatEnt;\n\n"
        "typedef struct SPLCompatBlock {\n"
        "    SPLCompatInner *inner;\n"
        "    void *optional[5];\n"
        "    SPLCompatEnt *ents;\n"
        "    u16 count;\n"
        "} SPLCompatBlock;\n\n"
        "typedef struct SPLCompatObj {\n"
        "    void *next, *prev;\n"
        "    struct { void *first; int count; void *last; } particles[2];\n"
        "    SPLCompatBlock *blk;\n"
        "    u8 pad24[4];\n"
        "    VecFx32 emitPos;\n"
        "    VecFx32 pos;\n"
        "    u8 pad40[0x10];\n"
        "    VecFx16 rot;\n"
        "    u8 pad56[6];\n"
        "    s32 scaleX, scaleY, offsetX, offsetY, angle;\n"
        "    u16 alpha;\n"
        "    u8 pad72[0x1e];\n"
        "    void (*callback)(void *, int);\n"
        "    void *userData;\n"
        "    struct SPLEmitter *native;\n"
        "} SPLCompatObj;\n"
        "typedef char eidos_spl_compat_blk_offset[__builtin_offsetof(SPLCompatObj, blk) == 0x40 ? 1 : -1];\n"
        "typedef char eidos_spl_compat_emit_pos_offset[__builtin_offsetof(SPLCompatObj, emitPos) == 0x4c ? 1 : -1];\n"
        "typedef char eidos_spl_compat_pos_offset[__builtin_offsetof(SPLCompatObj, pos) == 0x58 ? 1 : -1];\n"
        "typedef char eidos_spl_compat_rot_offset[__builtin_offsetof(SPLCompatObj, rot) == 0x74 ? 1 : -1];\n"
        "typedef char eidos_spl_compat_scale_offset[__builtin_offsetof(SPLCompatObj, scaleX) == 0x80 ? 1 : -1];\n"
        "typedef char eidos_spl_compat_callback_offset[__builtin_offsetof(SPLCompatObj, callback) == 0xb8 ? 1 : -1];\n"
        "typedef char eidos_spl_compat_ents_offset[__builtin_offsetof(SPLCompatBlock, ents) == 0x30 ? 1 : -1];\n"
        "typedef char eidos_spl_header_pos_alias[__builtin_offsetof(SPLResourceHeader, emitterBasePos) == __builtin_offsetof(SPLCompatInner, pos) ? 1 : -1];\n"
        "typedef char eidos_spl_header_ptr_alias[__builtin_offsetof(SPLResource, header) == __builtin_offsetof(SPLCompatBlock, inner) ? 1 : -1];\n"
        "typedef char eidos_spl_scale_anim_alias[__builtin_offsetof(SPLResource, scaleAnim) == __builtin_offsetof(SPLCompatBlock, optional[0]) ? 1 : -1];\n"
        "typedef char eidos_spl_color_anim_alias[__builtin_offsetof(SPLResource, colorAnim) == __builtin_offsetof(SPLCompatBlock, optional[1]) ? 1 : -1];\n"
        "typedef char eidos_spl_alpha_anim_alias[__builtin_offsetof(SPLResource, alphaAnim) == __builtin_offsetof(SPLCompatBlock, optional[2]) ? 1 : -1];\n"
        "typedef char eidos_spl_tex_anim_alias[__builtin_offsetof(SPLResource, texAnim) == __builtin_offsetof(SPLCompatBlock, optional[3]) ? 1 : -1];\n"
        "typedef char eidos_spl_child_alias[__builtin_offsetof(SPLResource, childResource) == __builtin_offsetof(SPLCompatBlock, optional[4]) ? 1 : -1];\n"
        "typedef char eidos_spl_behaviors_alias[__builtin_offsetof(SPLResource, behaviors) == __builtin_offsetof(SPLCompatBlock, ents) ? 1 : -1];\n"
        "typedef char eidos_spl_behavior_count_alias[__builtin_offsetof(SPLResource, behaviorCount) == __builtin_offsetof(SPLCompatBlock, count) ? 1 : -1];\n"
        "typedef char eidos_spl_behavior_callback_alias[__builtin_offsetof(SPLBehavior, applyFunc) == __builtin_offsetof(SPLCompatEnt, fn) ? 1 : -1];\n"
        "typedef char eidos_spl_behavior_data_alias[__builtin_offsetof(SPLBehavior, object) == __builtin_offsetof(SPLCompatEnt, data) ? 1 : -1];\n\n"
        "typedef struct SPLEmitter {\n"
        "    struct SPLEmitter *next;")
    source = _need(
        source,
        "    union {\n"
        "        u32 u32;\n"
        "        u16 u16[2];\n"
        "        u8 u8[4];\n"
        "    } userData;\n"
        "} SPLEmitter;",
        "    union {\n"
        "        u32 u32;\n"
        "        u16 u16[2];\n"
        "        u8 u8[4];\n"
        "    } userData;\n"
        "    SPLCompatObj gameObj;\n"
        "    SPLCompatBlock gameBlock;\n"
        "    SPLCompatInner gameInner;\n"
        "} SPLEmitter;\n"
        "typedef char eidos_spl_resource_alias[__builtin_offsetof(SPLEmitter, resource) == __builtin_offsetof(SPLCompatObj, blk) ? 1 : -1];\n"
        "typedef char eidos_spl_position_alias[__builtin_offsetof(SPLEmitter, position) == __builtin_offsetof(SPLCompatObj, emitPos) ? 1 : -1];\n"
        "typedef char eidos_spl_velocity_alias[__builtin_offsetof(SPLEmitter, velocity) == __builtin_offsetof(SPLCompatObj, pos) ? 1 : -1];\n"
        "typedef char eidos_spl_axis_alias[__builtin_offsetof(SPLEmitter, axis) == __builtin_offsetof(SPLCompatObj, rot) ? 1 : -1];\n"
        "typedef char eidos_spl_radius_alias[__builtin_offsetof(SPLEmitter, radius) == __builtin_offsetof(SPLCompatObj, scaleX) ? 1 : -1];\n"
        "typedef char eidos_spl_length_alias[__builtin_offsetof(SPLEmitter, length) == __builtin_offsetof(SPLCompatObj, scaleY) ? 1 : -1];\n"
        "typedef char eidos_spl_pos_amp_alias[__builtin_offsetof(SPLEmitter, initVelPositionAmplifier) == __builtin_offsetof(SPLCompatObj, offsetX) ? 1 : -1];\n"
        "typedef char eidos_spl_axis_amp_alias[__builtin_offsetof(SPLEmitter, initVelAxisAmplifier) == __builtin_offsetof(SPLCompatObj, offsetY) ? 1 : -1];\n"
        "typedef char eidos_spl_scale_alias[__builtin_offsetof(SPLEmitter, baseScale) == __builtin_offsetof(SPLCompatObj, angle) ? 1 : -1];\n"
        "typedef char eidos_spl_lifetime_alias[__builtin_offsetof(SPLEmitter, particleLifeTime) == __builtin_offsetof(SPLCompatObj, alpha) ? 1 : -1];")
    source = _need(
        source,
        "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
        "    return SPL_StartNativeEmitter((struct VramNodeHeap *)p, b, c, NULL);",
        "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
        "    return SPLCompatHandle(SPL_StartNativeEmitter((struct VramNodeHeap *)p, b, c, NULL));")
    source = _need(
        source,
        "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
        "    const VecFx32 position = { 0, 0, 0 };\n"
        "    return SPL_StartNativeEmitter((struct VramNodeHeap *)p, b, &position, fn);",
        "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
        "    const VecFx32 position = { 0, 0, 0 };\n"
        "    return SPLCompatHandle(SPL_StartNativeEmitter((struct VramNodeHeap *)p, b, &position, fn));")
    source = _need(
        source,
        "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
        "static fx16 SPL_TextureExtent(unsigned tiles, int flip)",
        "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
        "static SPLEmitter *SPLCompatHandle(SPLEmitter *emitter)\n"
        "{\n"
        "    return emitter == NULL ? NULL : (SPLEmitter *)&emitter->gameObj;\n"
        "}\n\n"
        "static void SPLCompatSync(SPLEmitter *emitter)\n"
        "{\n"
        "    SPLCompatObj *obj = &emitter->gameObj;\n"
        "    emitter->position = obj->emitPos;\n"
        "    emitter->velocity = obj->pos;\n"
        "    emitter->axis.x = (fx16)obj->rot.x;\n"
        "    emitter->axis.y = (fx16)obj->rot.y;\n"
        "    emitter->axis.z = (fx16)obj->rot.z;\n"
        "    emitter->radius = obj->scaleX;\n"
        "    emitter->length = obj->scaleY;\n"
        "    emitter->initVelPositionAmplifier = obj->offsetX;\n"
        "    emitter->initVelAxisAmplifier = obj->offsetY;\n"
        "    emitter->baseScale = obj->angle;\n"
        "    emitter->particleLifeTime = obj->alpha;\n"
        "}\n\n"
        "static void SPLCompatUpdate(SPLEmitter *emitter, enum SPLUpdateCallbackType type)\n"
        "{\n"
        "    SPLCompatObj *obj = &emitter->gameObj;\n"
        "    if (type != SPL_CALLBACK_POST_UPDATE) return;\n"
        "    if (obj->callback != NULL)\n"
        "        obj->callback(obj, emitter->state.terminate ? 0 : 1);\n"
        "    SPLCompatSync(emitter);\n"
        "}\n\n"
        "void SPL_EMITTER_SetGamePosition(SPLEmitter *emitter, const VecFx32 *position)\n"
        "{\n"
        "    emitter->position = *position;\n"
        "}\n\n"
        "static fx16 SPL_TextureExtent(unsigned tiles, int flip)")
    source = _need(
        source,
        "    if (callback != NULL)\n"
        "        callback(emitter);\n"
        "    SPLList_PushFront(&heap->activeEmitters, (SPLNode *)emitter);",
        "    emitter->gameObj.native = emitter;\n"
        "    emitter->gameObj.blk = &emitter->gameBlock;\n"
        "    emitter->gameObj.emitPos = emitter->position;\n"
        "    emitter->gameObj.pos = emitter->velocity;\n"
        "    emitter->gameObj.rot.x = (u16)emitter->axis.x;\n"
        "    emitter->gameObj.rot.y = (u16)emitter->axis.y;\n"
        "    emitter->gameObj.rot.z = (u16)emitter->axis.z;\n"
        "    emitter->gameObj.scaleX = emitter->radius;\n"
        "    emitter->gameObj.scaleY = emitter->length;\n"
        "    emitter->gameObj.offsetX = emitter->initVelPositionAmplifier;\n"
        "    emitter->gameObj.offsetY = emitter->initVelAxisAmplifier;\n"
        "    emitter->gameObj.angle = emitter->baseScale;\n"
        "    emitter->gameObj.alpha = emitter->particleLifeTime;\n"
        "    emitter->gameBlock.inner = &emitter->gameInner;\n"
        "    emitter->gameInner.pos = header->emitterBasePos;\n"
        "    emitter->gameBlock.optional[0] = resource->scaleAnim;\n"
        "    emitter->gameBlock.optional[1] = resource->colorAnim;\n"
        "    emitter->gameBlock.optional[2] = resource->alphaAnim;\n"
        "    emitter->gameBlock.optional[3] = resource->texAnim;\n"
        "    emitter->gameBlock.optional[4] = resource->childResource;\n"
        "    emitter->gameBlock.ents = (SPLCompatEnt *)resource->behaviors;\n"
        "    emitter->gameBlock.count = resource->behaviorCount;\n"
        "    emitter->updateCallback = SPLCompatUpdate;\n"
        "    if (callback != NULL)\n"
        "        callback(&emitter->gameObj);\n"
        "    SPLCompatSync(emitter);\n"
        "    SPLList_PushFront(&heap->activeEmitters, (SPLNode *)emitter);")
    return source


def native_wordwin_thumb_row(source: str, path: str) -> str:
    """Define the row result for every thumb coordinate in the word window.

    The thumb starts at y=18 and every writer clamps it to [18, 149]. The
    caller's row count is the u16 maxTopRow. Clamp again at this consumer
    boundary and give the theoretically unreachable interval miss a stable
    endpoint result, without changing any covered row mapping.
    """
    if not path.replace("\\", "/").endswith(
            "/src/game/ov110/pmsiv_wordwin.c"):
        return source
    source = _need(
        source,
        "        y = pos.y;\n        do {",
        "        y = pos.y;\n"
        "        if (y < 18) y = 18;\n"
        "        else if (y > 149) y = 149;\n"
        "        do {")
    return _need(
        source,
        "                    if (lo <= y && y <= hi) { result = (int)i; break; }\n"
        "                }\n"
        "            }\n"
        "            goto end;",
        "                    if (lo <= y && y <= hi) { result = (int)i; break; }\n"
        "                }\n"
        "                if (i > n) result = n;\n"
        "            }\n"
        "            goto end;")


def native_wifi_report_modes(source: str, path: str) -> str:
    """Do not submit wireless reports after an invalid peer-mode panic.

    The recovered switches panic for unsupported peer records but then fall
    through to report construction if the panic routine returns. Terminate
    that malformed-input path with a nonzero report error; valid enum mappings
    and the fatal panic behavior are unchanged.
    """
    if not path.replace("\\", "/").endswith(
            "/src/game/ov175/wifibattlematch_net.c"):
        return source
    source = _need(
        source,
        "#endif\n            break;\n        }\n    }\n"
        "    if ((result = DWC_ScReportSetPlayerData(ctx->report, 0, ctx->connectionId, 0, mode,",
        "#endif\n            return -1;\n        }\n    }\n"
        "    if ((result = DWC_ScReportSetPlayerData(ctx->report, 0, ctx->connectionId, 0, mode,")
    return _need(
        source,
        "#endif\n                break;\n            }\n        }\n"
        "        if ((result = DWC_ScReportSetPlayerData(ctx->report, 1, other->connectionId, 0, mode2,",
        "#endif\n                return -1;\n            }\n        }\n"
        "        if ((result = DWC_ScReportSetPlayerData(ctx->report, 1, other->connectionId, 0, mode2,")


def native_itemmenu_control_domains(source: str, path: str) -> str:
    """Give item-menu loop, button, and resource-selection paths defined behavior.

    The caller domain is a two-valued player sex and documented button/tab
    values. Preserve valid paths and keep invalid inputs from reaching the
    recovered code's indeterminate locals.
    """
    if not path.replace("\\", "/").endswith("/src/game/ov070/itemmenu.c"):
        return source

    edits = (
        (
            "    u32 step;\n\n    if (TOUCHPANEL_GetPointCont(&touchX, &touchY) == 1) {",
            "    u32 step = 0;\n\n    if (TOUCHPANEL_GetPointCont(&touchX, &touchY) == 1) {",
        ),
        (
            "    int animSeq;\n    if (button == 4) {",
            "    int animSeq;\n"
            "    if (button != 0 && button != 1 && button != 3 && button != 4)\n"
            "        return;\n"
            "    if (button == 4) {",
        ),
        (
            "    } else if (button == 0) {\n"
            "        GFL_USE_PlaySeDefaultVolume(0x7D9);\n"
            "        animSeq = 0xC;\n"
            "    }\n"
            "    work->fadeStep = button;",
            "    } else if (button == 0) {\n"
            "        GFL_USE_PlaySeDefaultVolume(0x7D9);\n"
            "        animSeq = 0xC;\n"
            "    } else {\n"
            "        return;\n"
            "    }\n"
            "    work->fadeStep = button;",
        ),
        (
            "    int animSeq;\n"
            "    ITEMMENU_SwitchPocketCursor(work, previousPocket, work->currentPocket);",
            "    int animSeq;\n"
            "    if (isNextTab != 0 && isNextTab != 1)\n"
            "        return;\n"
            "    ITEMMENU_SwitchPocketCursor(work, previousPocket, work->currentPocket);",
        ),
        (
            "    } else if (isNextTab == 0) {\n"
            "        GFL_USE_PlaySeDefaultVolume(0x7D9);\n"
            "        animSeq = 0xC;\n"
            "    }\n"
            "    work->fadeStep = isNextTab;",
            "    } else {\n"
            "        GFL_USE_PlaySeDefaultVolume(0x7D9);\n"
            "        animSeq = 0xC;\n"
            "    }\n"
            "    work->fadeStep = isNextTab;",
        ),
        (
            "    } else if (gender == 1) {\n"
            "        paletteFileId = 1;",
            "    } else {\n"
            "        paletteFileId = 1;",
        ),
        (
            "    } else if (gender == 1) {\n"
            "        paletteFileId = 0xc;",
            "    } else {\n"
            "        paletteFileId = 0xc;",
        ),
    )
    for old, new in edits:
        source = _need(source, old, new)
    return source


def native_mystery_gift_pid_domain(source: str, path: str) -> str:
    """Reject undefined derived personality modes in mystery gift records.

    A supplied PID bypasses pidType. Otherwise the recovered creator defines
    only modes 0, 1, and 2. Preserve those mappings and reject other record
    values before allocation or party mutation.
    """
    if not path.replace("\\", "/").endswith(
            "/src/game/ov010/mystery_gift_mon.c"):
        return source

    source = _need(
        source,
        "    if (gift->formatVersion != 1) {\n"
        "        result = 0;\n"
        "        goto out;\n"
        "    }\n"
        "    if (species > SPECIES_LAST) {",
        "    if (gift->formatVersion != 1) {\n"
        "        result = 0;\n"
        "        goto out;\n"
        "    }\n"
        "    if (gift->pid == 0 && gift->pidType > 2) {\n"
        "        result = 0;\n"
        "        goto out;\n"
        "    }\n"
        "    if (species > SPECIES_LAST) {")
    return _need(
        source,
        "    } else if (gift->pidType == 2) {\n"
        "        personalRnd = POKE_TOOL_CreatePersonalRnd(otId, (u16)species, "
        "(u8)gift->form, gender, abilitySlot, 1);\n"
        "    }\n\n"
        "    POKE_TOOL_SetupPartyParamEx(mon, gift->species, level, otId64, packedIvs, personalRnd);",
        "    } else if (gift->pidType == 2) {\n"
        "        personalRnd = POKE_TOOL_CreatePersonalRnd(otId, (u16)species, "
        "(u8)gift->form, gender, abilitySlot, 1);\n"
        "    } else {\n"
        "        GFL_HEAP_Free(mon);\n"
        "        result = 0;\n"
        "        goto out;\n"
        "    }\n\n"
        "    POKE_TOOL_SetupPartyParamEx(mon, gift->species, level, otId64, packedIvs, personalRnd);")


def native_bg_screen_dimensions(source: str, path: str) -> str:
    """Give invalid native BG size codes empty dimensions at the shared boundary.

    The recovered ARM routine writes neither out-parameter for codes above
    five. Native callers otherwise read indeterminate widths and heights in
    tile fill, blit, and map paths. Zero dimensions clip those paths safely.
    """
    if path.replace("\\", "/").endswith("/src/game/arm9/bg_sys.c"):
        source = _need(
            source,
            "    case 5:\n        *a = 0x80;\n        *b = 0x80;\n        break;\n    }\n}",
            "    case 5:\n        *a = 0x80;\n        *b = 0x80;\n        break;\n"
            "    default:\n        *a = 0;\n        *b = 0;\n        break;\n    }\n}",
        )
    return source


def native_namein_mode_conversion(source: str, path: str) -> str:
    """Enforce the naming grid converter's native call contract.

    Its sole caller converts only between the symbol grid and a text grid.
    The recovered ARM body falls through with four indeterminate locals for
    any other pair. Make that impossible path a defined no-op in native code.
    """
    if path.replace("\\", "/").endswith(
            "/src/game/ov194/namein_graphic_field.c"):
        source = _need(
            source,
            "    } else if (newmode == NAMEIN_GRAPHIC_MODE_SYMBOL) {\n"
            "        from = NAMEIN_GRAPHIC_GridValue;\n"
            "        to = NAMEIN_GRAPHIC_SymbolGetValue;\n"
            "        width = 11;\n"
            "        height = 4;\n"
            "    }\n"
            "    result = from(p, 0);",
            "    } else if (newmode == NAMEIN_GRAPHIC_MODE_SYMBOL) {\n"
            "        from = NAMEIN_GRAPHIC_GridValue;\n"
            "        to = NAMEIN_GRAPHIC_SymbolGetValue;\n"
            "        width = 11;\n"
            "        height = 4;\n"
            "    } else {\n"
            "        return;\n"
            "    }\n"
            "    result = from(p, 0);",
        )
    return source


def native_field_player_attributes(source: str, path: str) -> str:
    """Return the map's absent-tile sentinel for an invalid movement kind.

    The recovered controller table maps its four valid controller types to
    grid, nogrid, or the hybrid selector, and normal hybrid transitions write
    only grid/nogrid. A malformed saved hybrid mode can still escape that
    domain, leaving these recovered locals indeterminate. 0xFFFFFFFF is the
    map-attribute subsystem's established no-tile value: IsPresent rejects it
    and IsBlocked treats it as blocked, so it is the fail-closed native result.
    """
    if path.replace("\\", "/").endswith("/src/game/ov021/field_player.c"):
        source = _need(
            source,
            "u32 FIELD_PLAYER_GetNowAttribute(FieldPlayer *player)\n"
            "{\n"
            "    u32 attr;",
            "u32 FIELD_PLAYER_GetNowAttribute(FieldPlayer *player)\n"
            "{\n"
            "    u32 attr = 0xFFFFFFFFu;",
        )
        source = _need(
            source,
            "u32 FIELD_PLAYER_GetFrontAttribute(FieldPlayer *player, u32 dir)\n"
            "{\n"
            "    u32 attr;",
            "u32 FIELD_PLAYER_GetFrontAttribute(FieldPlayer *player, u32 dir)\n"
            "{\n"
            "    u32 attr = 0xFFFFFFFFu;",
        )
    return source


def native_field_model_lookup(source: str, path: str) -> str:
    """Return NULL when a zone has no eligible field model with the given ID.

    The recovered DS function returns an indeterminate stack value after an
    exhaustive miss. Both callers pass a nonzero NPC-header count and test
    the result against NULL before pausing the newly added model, establishing
    NULL as the native not-found contract.
    """
    if path.replace("\\", "/").endswith("/src/game/ov010/fldmmdl.c"):
        source = _need(
            source,
            "Mmdl *FLDMMDL_AddMmdlHeaderById(MmdlSys *sys, const MmdlHeader *header, int zoneId, int count, void *evWork, u32 objId)\n"
            "{\n"
            "    Mmdl *mmdl;",
            "Mmdl *FLDMMDL_AddMmdlHeaderById(MmdlSys *sys, const MmdlHeader *header, int zoneId, int count, void *evWork, u32 objId)\n"
            "{\n"
            "    Mmdl *mmdl = 0;",
        )
    return source


def native_script_talk_target(source: str, path: str) -> str:
    """Resolve the reserved talk target ID through the script's target model.

    Other field script commands use SCRIPT_WORK_GetTargetObj for this model.
    The recovered 0xF1 branch discarded the ScriptWork pointer and returned
    an uninitialized local, breaking movement scripts aimed at the speaker.
    """
    if path.replace("\\", "/").endswith("/src/game/ov021/scrcmd_fldmmdl.c"):
        source = _need(
            source,
            "    } else if (objId == 0xf1) {\n"
            "        SCRCMD_WORK_GetScriptWork(cmdWork);\n"
            "    } else {\n"
            "        mmdl = FLDMMDL_SysSearchObjId(mmdlSys, objId);",
            "    } else if (objId == 0xf1) {\n"
            "        mmdl = SCRIPT_WORK_GetTargetObj(SCRCMD_WORK_GetScriptWork(cmdWork));\n"
            "    } else {\n"
            "        mmdl = FLDMMDL_SysSearchObjId(mmdlSys, objId);",
        )
    return source


def native_script_event_direction(source: str, path: str) -> str:
    """Do not turn or wait for animation when the direction search misses."""
    if path.replace("\\", "/").endswith("/src/game/ov021/scrcmd_fldmmdl.c"):
        source = _need(
            source,
            "    playerFacing = FIELD_PLAYER_GetDirDisp(player);\n"
            "    if (playerFacing != found) {",
            "    if (i == 4) {\n        return 0;\n    }\n"
            "    playerFacing = FIELD_PLAYER_GetDirDisp(player);\n"
            "    if (playerFacing != found) {",
        )
    return source


def native_matched_types(source: str, path: str, pointer_width: int) -> str:
    """Keep recovered DS scalar names fixed-width in generated host copies."""
    if pointer_width >= 8:
        # These are runtime NitroFS objects, not serialized game records.
        # On the DS, FSFile is 0x48 bytes. The reconstructed FSFile contains
        # native pointers on a 64-bit port and occupies 0x80 bytes, so widen
        # the matched stack/storage placeholders before following fields or
        # SDK calls can address beyond them. Keep the Aletheia source intact.
        source = re.sub(
            r"(struct Arc(?:File|Handle)\s*\{[^}]*?\bu8\s+(?:file|raw)\s*)\[0x48\]",
            r"\g<1>[0x80]", source, flags=re.S)
    if path.replace("\\", "/").endswith("/src/matched/arm9/func_02049578.c"):
        # The game creator embeds native FSFile. A fixed 0x48-byte matched
        # placeholder reads metadata from inside that larger file object.
        root = path.replace("\\", "/").split("/src/matched/", 1)[0]
        header = root + "/src/game/arm9/g3d_util_shared_types.h"
        source = _need_re(r"struct ArcFile\s*\{.*?\};",
                          "", source, flags=re.S)
        source = source.replace("struct ArcFile", "struct ArcHandle")
        source = '#include "' + header + '"\n' + source
    source = re.sub(
        r"(?m)^([ \t]*typedef[ \t]+(?:volatile[ \t]+)?(?:unsigned[ \t]+|signed[ \t]+)?)"
        r"long([ \t]+(?:u32|s32|vu32|vs32)[ \t]*;)", r"\1int\2", source)
    # convert.o spells these shared SDK fields directly rather than as u32.
    source = re.sub(r"typedef struct (RTCDate|RTCTime)\b.*?\} \1;",
                    lambda m: re.sub(r"\bunsigned\s+long\b(?!\s+long)",
                                     "unsigned int", m.group()), source, flags=re.S)
    if path.replace("\\", "/").endswith("/src/matched/arm9/func_02035F38.c"):
        # KEY_MainSys's getter returns the native Key object, not an integer.
        source = _need(source, "extern u32 func_0203521C(u32 *p);",
                                "extern void *func_0203521C(u32 *p);")
    if pointer_width >= 8:
        source = native_ds_wire_arguments(source)
    return source


def native_ds_wire_arguments(source: str) -> str:
    """Keep native pointers intact at PROCSYS_PushGlobal's DS-word boundary.

    Its third argument is a 32-bit DS address. Matched callers commonly cast
    a native object pointer to u32, which silently drops the upper half on
    LP64. bw_ds_wire_addr accepts either an existing DS address or a native
    pointer registered in the DS address space and returns the correct wire
    value (or fails loudly if the pointer has no DS representation).
    """
    masked = mask(source)
    edits = []
    for call in re.finditer(r"\bPROCSYS_PushGlobal\s*\(", masked):
        opening = masked.find("(", call.start())
        closing = _match_fwd(masked, opening)
        if closing < 0:
            continue
        args = _split_args(masked, opening, closing)
        if len(args) != 3:
            continue
        for index in (1, 2):
            start, end = args[index]
            arg = source[start:end]
            match = re.match(r"^(\s*)\(\s*u32\s*\)\s*(.+?)\s*$", arg, re.S)
            if match is None:
                continue
            expr = match.group(2)
            # Procedure descriptors named d_<DS address> are native data
            # objects bound into the DS address space. Do not infer that an
            # arbitrary C function pointer can be represented by this data
            # mapping; code-address translation needs its own registry.
            if index == 1 and re.fullmatch(r"\s*d_[0-9A-Fa-f]{8}\s*", expr) is None:
                continue
            edits.append((start, end,
                          match.group(1) + "bw_ds_wire_addr((uintptr_t)(" + expr + "))"))
    if not edits:
        return source
    for start, end, replacement in reversed(edits):
        source = source[:start] + replacement + source[end:]
    return "#include <stdint.h>\nextern unsigned int bw_ds_wire_addr(uintptr_t);\n" + source


def native_game_allocations(source: str, path: str) -> str:
    """Replace DS-sized native object allocations in generated game copies.

    Aletheia's original source remains the byte-matching ARM input. Generated
    native copies allocate from their native declaration, not a historical
    DS byte count.
    """
    normalized = path.replace("\\", "/")
    if normalized.endswith("/src/game/ov009/gpibuddy.c"):
        # GPRecvBuddyStatusArg is currently three 32-bit scalar fields, but it
        # is a native callback record. A fixed 0x0c extent would become an
        # overflow as soon as any member becomes native-width.
        source = _need(
            source,
            "anArg = (GPRecvBuddyStatusArg *)gsimalloc(0xc);",
            "anArg = (GPRecvBuddyStatusArg *)gsimalloc(sizeof(*anArg));",
        )
    return source


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("inputs", nargs="*")
    ap.add_argument("-o", "--output")
    ap.add_argument("--name", help="path the #line directive names (default: the input)")
    ap.add_argument("--pointer-width", type=int, choices=(4, 8), default=4,
                    help="native pointer width for runtime SDK handle layouts")
    ap.add_argument("--survey", metavar="DIR")
    ap.add_argument("--report", metavar="DIR",
                    help="write the residue report for DIR (to -o, or stdout)")
    ap.add_argument("--json", metavar="FILE")
    ap.add_argument("--show", type=int, default=4, metavar="N",
                    help="--survey: example sites per residue group (0: none)")
    ap.add_argument("--cut-list", metavar="FILE",
                    help="src/game: lines `<path>\t<name>,<name>...` naming the "
                         "function definitions to cut from this file's copy "
                         "(tools/gamecut.py, docs/game-tree.md)")
    ap.add_argument("--cut-decls", action="store_true",
                    help="with --cut-list: the cut functions leave no "
                         "declaration (a port patch defines them with "
                         "another type)")
    ap.add_argument("--cut-asm", action="store_true",
                    help="src/game: cut every mwcc asm body from the copy")
    ap.add_argument("--check", action="store_true",
                    help="exit 1 if any input would be rewritten")
    a = ap.parse_args(argv)
    if a.survey:
        return survey(a.survey, a.json, a.show)
    if a.report:
        text = build_report(a.report)
        if a.output:
            with open(a.output, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        else:
            sys.stdout.write(text)
        return 0
    if a.check:
        bad = 0
        for p in a.inputs:
            _, rw, _ = rewrite(_read(p), p)
            for s in rw:
                print("%s:%d: 0x%08X (%s)" % (p, s.line, s.value, s.type))
            bad += bool(rw)
        return 1 if bad else 0
    if len(a.inputs) != 1 or not a.output:
        ap.error("give one input and -o OUTPUT, or --survey DIR, or --check")
    src_path = a.inputs[0]
    name = a.name or os.path.abspath(src_path)
    source = _read(src_path)
    source = native_game_allocations(source, src_path)
    source = native_arcutil_character_upload(source, src_path, a.pointer_width)
    source = native_nns_snd_sequence_extent(source, src_path, a.pointer_width)
    source = native_mystery_palette_resource(source, src_path, a.pointer_width)
    source = native_mystery_util_layouts(source, src_path, a.pointer_width)
    source = native_mystery_graphic_layouts(source, src_path, a.pointer_width)
    source = native_mystery_album_descriptors(source, src_path, a.pointer_width)
    source = native_nns_cell_draw(source, src_path, a.pointer_width)
    source = native_nns_renderer_views(source, src_path, a.pointer_width)
    source = native_particle_callback_view(source, src_path, a.pointer_width)
    source = native_variadic_abi(source, src_path)
    source = native_defined_locals(source, src_path)
    source = native_musical_camera_target(source, src_path)
    if a.pointer_width and a.pointer_width > 4:
        source = native_lp64_pointer_arrays(source, src_path)
        source = native_symbol_map_calls(source, src_path)
    source = native_wordwin_thumb_row(source, src_path)
    source = native_wifi_report_modes(source, src_path)
    source = native_itemmenu_control_domains(source, src_path)
    source = native_mystery_gift_pid_domain(source, src_path)
    source = native_bg_screen_dimensions(source, src_path)
    source = native_namein_mode_conversion(source, src_path)
    source = native_field_player_attributes(source, src_path)
    source = native_field_model_lookup(source, src_path)
    source = native_script_talk_target(source, src_path)
    source = native_script_event_direction(source, src_path)
    if "/src/matched/" in os.path.abspath(src_path).replace("\\", "/"):
        source = native_matched_types(source, src_path, a.pointer_width)
    # convert.c defines GAME_TYPES_U32_LONG, which makes u32/s32 = unsigned/
    # signed long for mwccarm binary matching.  On LP64 `long` is 8 bytes, so
    # this TU reads RTCDate's u32 fields at 8-byte strides while every other
    # TU lays the struct out with 4-byte u32 -- an ASAN-confirmed stack
    # overflow in RTC_GetDayOfWeek.  Strip the define here so convert.o agrees
    # with the shared RTCDate layout.  (The other arm9 TUs that set this define
    # keep it: stripping globally mismatches the heap carve and faults boot.)
    if (a.pointer_width and a.pointer_width > 4
            and src_path.replace("\\", "/").endswith("/src/game/arm9/convert.c")):
        source = source.replace("#define GAME_TYPES_U32_LONG\n", "")
        source = source.replace("#define GAME_TYPES_S32_LONG\n", "")
    if (a.pointer_width and a.pointer_width > 4
            and src_path.replace("\\", "/").endswith("/src/game/ov093/btl_client.c")):
        source = _need(source, "extern const CodeEntry gServerCommandHandlers[];",
            "extern const CodeEntry gServerCommandHandlers[];\n"
            "extern void (*bw_ds_code_word(const void *, unsigned long))(void);")
        # Server command rows pair one DS opcode word with one code word.
        source = _need(source,
            "        for (tableIndex = 0; tableIndex < 0x5D; tableIndex++) {\n"
            "            if (commandCode == gServerCommandHandlers[tableIndex].code) break;",
            "        for (tableIndex = 0; tableIndex < 0x5D; tableIndex++) {\n"
            "            const u32 *codes = (const void *)gServerCommandHandlers;\n"
            "            if ((u32)commandCode == codes[tableIndex * 2u]) break;")
        source = _need(source,
            "client->seqFn = gServerCommandHandlers[tableIndex].fn;",
            "client->seqFn = (BtlClientSeqFn)bw_ds_code_word(\n"
            "            gServerCommandHandlers, tableIndex * 2u + 1u);")
    if (a.pointer_width and a.pointer_width > 4
            and src_path.replace("\\", "/").endswith("/src/game/arm9/gfl_heap.c")):
        # The end-only DS mirror has end at 0x20 on LP64, whereas the
        # canonical native header owns heapEnd at 0x38 (SDK layout dump).
        # Use the owner type, not a replacement native byte offset.
        source = '#include "nns_fnd_types.h"\n' + source
        source = _need(source,
            "struct ExpHeapHead {\n    u32 head[7];\n    u32 *end;\n};",
            "/* Arena header is owned by NNSiFndHeapHead. */")
        source = _need(source, "struct ExpHeapHead *heap;", "NNSiFndHeapHead *heap;")
        source = _need(source, "u32 end = (uptr)heap->end;",
                       "uptr end = (uptr)heap->heapEnd;")
    if (a.pointer_width and a.pointer_width > 4
            and src_path.replace("\\", "/").endswith("/src/game/ov093/btl_main.c")):
        # Both the work allocation and its clear must cover the native type.
        source = _need(source,
            "main = PROCSYS_AllocProcWork((struct Proc *)proc, 0x474, 0x12);",
            "main = PROCSYS_AllocProcWork((struct Proc *)proc, sizeof(*main), 0x12);")
        source = _need(source, "MIi_CpuClear32(0, main, 0x474);",
                       "MIi_CpuClear32(0, main, sizeof(*main));")
    if (a.pointer_width and a.pointer_width > 4
            and src_path.replace("\\", "/").endswith("/src/game/ov094/btlv_mcss.c")):
        # GetVoiceOfSlot writes a native pointer, not a DS word. Keep its
        # typed output separate from PM_VOICE_Play's void-pointer input so
        # neither call aliases a pointer through an incompatible slot type.
        source = _need(source, "    u32 buf;\n    u32 *out;",
            "    struct PerapVoice *buf = 0;\n"
            "    struct PerapVoice **out;\n"
            "    void *recordedVoice;")
        source = _need(source,
            "BTL_MAIN_GetVoiceOfSlot(main, pos, (struct PerapVoice **)out)",
            "BTL_MAIN_GetVoiceOfSlot(main, pos, out)")
        source = _need(source,
            "    voice = PM_VOICE_Play(work->sprites[idx].identity.species,",
            "    recordedVoice = buf;\n"
            "    voice = PM_VOICE_Play(work->sprites[idx].identity.species,")
        source = _need(source, "chorusParamC, (void **)out);",
            "chorusParamC, out != 0 ? &recordedVoice : 0);")
    if (a.pointer_width and a.pointer_width > 4
            and src_path.replace("\\", "/").endswith("/src/game/ov093/btlv_core.c")):
        # Opening-step rows are a DS state word followed by a DS code word.
        source = _need(source,
            "void BTLV_CORE_StartOpening(struct BtlvCore *core, u32 state)\n{",
            "extern void (*bw_ds_code_word(const void *, unsigned long))(void);\n"
            "void BTLV_CORE_StartOpening(struct BtlvCore *core, u32 state)\n{")
        source = _need(source,
            "        if (state == gBtlvOpeningStepTable[i].state) {\n"
            "            core->state = state;\n"
            "            core->stepFn = gBtlvOpeningStepTable[i].step;",
            "        const u32 *row = (const u32 *)(const void *)gBtlvOpeningStepTable + i * 2u;\n"
            "        if (state == row[0]) {\n"
            "            core->state = state;\n"
            "            core->stepFn = (BtlvCoreStepFn)bw_ds_code_word(row, 1u);")
    if (a.pointer_width and a.pointer_width > 4
            and src_path.replace("\\", "/").endswith("/src/game/ov021/fld3d_ci.c")):
        # The native matrix shim accepts the full address of the destination.
        source = _need(source, "extern u32 MTX_Identity33_(u32);",
                       "extern void MTX_Identity33_(void *);")
        source = _need(source, "MTX_Identity33_((uptr)&ci->status.rotate);",
                       "MTX_Identity33_(&ci->status.rotate);")
        # NCGR and TTLP retain their 32-bit offsets after unpacking.
        source = _need(source, "chrSrc = ci->chr->raw;",
            "chrSrc = (u8 *)ci->chr + *(const u32 *)((const u8 *)ci->chr + 0x14);")
        source = _need(source, "ci->pltt->raw, 0x20);",
            "(u8 *)ci->pltt + *(const u32 *)((const u8 *)ci->pltt + 0x0C), 0x20);")
    if (a.pointer_width and a.pointer_width > 4
            and src_path.replace("\\", "/").endswith("/src/game/ov093/btl_event.c")):
        # These private DS objects are adjacent. Native pointers enlarge
        # each of them, so keep them in native storage owned by this TU.
        source = _need(source,
            "extern struct BtlEventFactor gBtlEventFactorStorage[BTL_EVENT_FACTOR_MAX];",
            "#undef gBtlEventFactorStorage\n"
            "static struct BtlEventFactor gBtlEventFactorStorage[BTL_EVENT_FACTOR_MAX];")
        source = _need(source, "extern struct BtlEventFactorList gBtlEventFactorList;",
            "#undef gBtlEventFactorList\n"
            "struct BtlEventFactorList bw_native_ov093_gBtlEventFactorList;\n"
            "#define gBtlEventFactorList bw_native_ov093_gBtlEventFactorList")
        source = _need(source,
            "extern struct BtlEventFactor *gBtlEventFactorFreePool[BTL_EVENT_FACTOR_MAX];",
            "#undef gBtlEventFactorFreePool\n"
            "#define gBtlEventFactorFreePool (gBtlEventFactorList.freePool)")
        source = _need(source, "extern struct BtlEventVarStack gBtlEventVarStack;",
            "#undef gBtlEventVarStack\n"
            "struct BtlEventVarStack bw_native_ov093_gBtlEventVarStack;\n"
            "#define gBtlEventVarStack bw_native_ov093_gBtlEventVarStack")
    if (a.pointer_width and a.pointer_width > 4
            and src_path.replace("\\", "/").endswith("/src/game/ov093/btl_msg.c")):
        source = _need(source, "extern struct BtlMsgState gBtlMsgState;",
            "#undef gBtlMsgState\nstatic struct BtlMsgState gBtlMsgState;")
        source = _need(source, "extern struct BtlMsgBuilder sBtlMsgBuilders[];",
            "extern struct BtlMsgBuilder sBtlMsgBuilders[];\n"
            "extern void (*bw_ds_code_word(const void *, unsigned long))(void);")
        source = _need(source,
            "        if (msgId == sBtlMsgBuilders[i].tag) {\n"
            "            sBtlMsgBuilders[i].build(dest, msgId, args);",
            "        const u8 *row = (const u8 *)sBtlMsgBuilders + i * 8u;\n"
            "        if (msgId == (u16)(row[0] | ((u16)row[1] << 8))) {\n"
            "            __typeof__(sBtlMsgBuilders[0].build) build =\n"
            "                (__typeof__(sBtlMsgBuilders[0].build))bw_ds_code_word(row, 1u);\n"
            "            build(dest, msgId, args);")
    if (a.pointer_width and a.pointer_width > 4
            and src_path.replace("\\", "/").endswith("/src/game/ov096/tr_ai.c")):
        # Script jumps are signed 32-bit offsets from the cursor.  On the DS
        # a u32 offset added to a 32-bit pointer wraps, so a backward jump
        # works; added to a 64-bit pointer it lands 4 GiB ahead.
        import re as _re
        source, _n = _re.subn(r"vm->pc \+ (\w+Offset)\b", r"vm->pc + (int)\1", source)
        if _n == 0:
            raise SystemExit("dsaddr: tr_ai.c has no cursor-relative offsets to widen")
    if a.pointer_width and a.pointer_width > 4:
        # ov095's field and position registries have two DS words per
        # record. The side registry also stores a third word, maxLayers.
        for kind, words in (("field", 2), ("pos", 2), ("side", 3)):
            if src_path.replace("\\", "/").endswith("/src/game/ov095/hand_" + kind + ".c"):
                table = "gHand" + kind.title() + "EffectTable"
                source = '#include "battle_registry.h"\n' + source
                source = _need(source, table + "[i].effectId",
                               f"BW_BTL_KEY({table}, i, {words}u, effectId)")
                source = _need(source, table + "[i].getHandlers",
                               f"BW_BTL_GETTER({table}, i, {words}u)")
                if kind == "side":
                    source = _need(source, table + "[i].maxLayers",
                                   f"bw_btl_registry_word({table}, i * 3u + 2u)")
        # The effect and trainer AI VMs share an inline DS parameter table.
        vm_param_sources = {
            "/src/game/ov094/btlv_effvm.c": "(const struct ScriptVmParams *)d_02209DCC",
            "/src/game/ov096/tr_ai.c": "&gTrAiVmParams",
        }
        for suffix, table in vm_param_sources.items():
            if not src_path.replace("\\", "/").endswith(suffix):
                continue
            source = _need(source, '#include "../arm9/vm.h"',
                '#include "../arm9/vm.h"\n'
                "extern void *bw_ds_ptr(unsigned int);\n"
                "static ScriptVm *bw_vm_create_from_ds(u32 heapId, const void *table)\n"
                "{\n"
                "    const u32 *words = table;\n"
                "    const ScriptVmParams params = {\n"
                "        (u16)words[0], (u16)(words[0] >> 16),\n"
                "        bw_ds_ptr(words[1]), words[2]\n"
                "    };\n"
                "    return VM_Create(heapId, &params);\n"
                "}")
            source = _need(source, f"VM_Create(heapId, {table})",
                           f"bw_vm_create_from_ds(heapId, {table})")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/nns_fnd_expheap.c"):
        # NNSi_FndGetListAllocatableSize views the heap through a simplified
        # `struct Heap { u8 pad_00[0x24]; struct HeapBlock *head; }` that
        # pins .head at the DS offset 0x24.  On LP64 the real ExpHeap's
        # freeList.head is at offset 0x48 (NNSiFndHeapHead grows), so
        # heap->head reads junk (gdb at the first trainer battle: 0x80000)
        # and the alignment math faults.  The companion GetListTotalSize
        # already casts (struct ExpHeap *) and uses `freeList.head`; mirror
        # that here, then widen the per-iteration address math to uptr so
        # the pointer-size arithmetic doesn't truncate.
        source = _need(source,
            "s32 NNSi_FndGetListAllocatableSize(struct Heap *heap, s32 x)\n"
            "{\n"
            "    s32 size = abs(x);\n"
            "    u32 best = 0;\n"
            "    u32 ofs = -1;\n"
            "    struct HeapBlock *blk = heap->head;\n"
            "\n"
            "    for (; blk != 0; blk = blk->next) {\n"
            "        u32 data = (uptr)blk + 0x10;\n"
            "        u32 start = ((size - 1) + data) & ~(size - 1);\n"
            "        u32 end = blk->size + data;\n"
            "\n"
            "        if (start < end) {\n"
            "            u32 amt = end - start;\n"
            "            u32 off = start - data;\n",
            "s32 NNSi_FndGetListAllocatableSize(struct Heap *heap, s32 x)\n"
            "{\n"
            "    s32 size = abs(x);\n"
            "    u32 best = 0;\n"
            "    u32 ofs = -1;\n"
            "    struct MBlock *blk = (struct MBlock *)\n"
            "        ((struct ExpHeap *)heap)->freeList.head;\n"
            "\n"
            "    for (; blk != 0; blk = blk->next) {\n"
            "        uptr data = (uptr)blk + sizeof(*blk);\n"
            "        uptr start = ((size - 1) + data) & ~(uptr)(size - 1);\n"
            "        uptr end = blk->size + data;\n"
            "\n"
            "        if (start < end) {\n"
            "            uptr amt = end - start;\n"
            "            uptr off = start - data;\n")
    if (a.pointer_width and a.pointer_width > 4
            and src_path.replace("\\", "/").endswith((
                "/src/game/arm9/gfl_heap_wrap.c",
                "/src/matched/arm9/sub_02030958.c"))):
        # The library still supplies the matched reporter and cuts the game
        # copy. Instrument whichever representation is actually compiled.
        source = '#include <stdio.h>\n' + source
        source = _need(source,
            "void GFL_HEAP_ReportOutOfMemory(u32 heapId, u32 size, const char *site, int tag)\n{",
            "void GFL_HEAP_ReportOutOfMemory(u32 heapId, u32 size, const char *site, int tag)\n{\n"
            '    fprintf(stderr, "heap allocation failed: heap=%u bytes=%u site=%p tag=%d\\n",\n'
            "            (unsigned)heapId, (unsigned)size, (const void *)site, tag);")
    # Aletheia keeps a few pointer globals out of the DS's 4-byte slot on LP64
    # by shadowing them with a static in the defining TU.  That works while
    # the global is bound BW_DATA_BIND_DS, but the port owns these symbols
    # (armdata_exclusions.txt) and the shadow then hides the real storage
    # from cross-TU readers (watchpoint at GAME_BEACON_Work: zero writes to
    # the port global while the arm9 TU was writing its shadow).  Replace
    # each shadow block with a plain extern of the game's own type so this
    # TU writes the host global.
    _BEACON_SHADOW = (
        "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
        "/* This pointer is a 32-bit game global at 0x02146940. Keep the native work\n"
        " * allocation out of that fixed-width slot on LP64. */\n"
        "static GameBeaconWork *sGameBeaconWorkNative;\n"
        "#undef GAME_BEACON_Work\n"
        "#define GAME_BEACON_Work sGameBeaconWorkNative\n"
        "#else\n"
        "extern GameBeaconWork *GAME_BEACON_Work;\n"
        "#endif")
    _MT_SHADOW = (
        "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
        "/* The DS global is a four-byte pointer slot; keep the allocated MT state\n"
        " * pointer in native storage on LP64. The Mt payload itself is fixed-width. */\n"
        "static struct Mt *sMtStateNative;\n"
        "#undef g_021469F8\n"
        "#define g_021469F8 sMtStateNative\n"
        "#else\n"
        "extern struct Mt *g_021469F8;\n"
        "#endif")
    _ZONE_SHADOW = (
        "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
        "/* The original manager pointer occupies a four-byte DS global. */\n"
        "static struct ZoneDataMgr *sZoneDataMgrNative;\n"
        "#undef g_ZoneDataMgr\n"
        "#define g_ZoneDataMgr sZoneDataMgrNative\n"
        "#else\n"
        "extern struct ZoneDataMgr *g_ZoneDataMgr;\n"
        "#endif")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/game_beacon.c"):
        source = _need(source, _BEACON_SHADOW, "extern GameBeaconWork *GAME_BEACON_Work;")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/gf_standard.c"):
        source = _need(source, _MT_SHADOW, "extern struct Mt *g_021469F8;")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/zonedata.c"):
        source = _need(source, _ZONE_SHADOW, "extern struct ZoneDataMgr *g_ZoneDataMgr;")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/btl_setup.c"):
        # BTL_SETUP_SetTrainer indexes param->trainerData, an array of
        # BattleTrainerData pointers, by byte arithmetic with the DS's
        # pointer stride (`off = client * 4`, the shape mwccarm matched).
        # The store through it is pointer-width, so on LP64 client 1 lands
        # at +4 and straddles entries 0 and 1; the reader then sees junk.
        source = _need(source,
                       "off = client * 4;\n    slots = (u8 *)param->trainerData;",
                       "off = client * sizeof(struct BattleTrainerData *);\n"
                       "    slots = (u8 *)param->trainerData;")
    if (a.pointer_width and a.pointer_width > 4
            and src_path.replace("\\", "/").endswith("/src/game/arm9/gf_font.c")):
        # gFontState (the text colours and the glyph decoder's bit reader) is
        # a 16-byte DS object at 0x02146578, directly before the 512-byte
        # glyph expansion table at 0x02146588.  The bit reader holds a
        # pointer: natively the object is 24 bytes, and the decoder's writes
        # fell on the table's first entries, so every blank pixel group of a
        # glyph came out as colour 8 (yellow dashes above and below all text).
        source = _need(source, "extern struct FontState gFontState;",
            "#undef gFontState\n"
            "static struct FontState gFontState;")
    if a.pointer_width and a.pointer_width > 4:
        path = src_path.replace("\\", "/")
        # Blocks sized for the DS's 32-bit pointers hold the native structs
        # they are cast to only by luck: the writes ran into the next
        # block's header (a heap error on the console, ASan on the host).
        if path.endswith("/src/game/arm9/iss_switch_set.c"):
            # struct IssSwitchSet is 0x3c on the DS (bgmNo, 9 zones, 9
            # pointers): 0x60 with 8-byte pointers
            source = _need(source,
                "GFL_HEAP_Alloc(heapId, 0x3c, 0, IssSwitchSetFileName, 0x12a)",
                "GFL_HEAP_Alloc(heapId, sizeof(struct IssSwitchSet), 0, IssSwitchSetFileName, 0x12a)")
        if path.endswith("/src/game/arm9/printsys.c"):
            # TCBL_DeleteTask frees the task together with its work area, and
            # the printer IS that work area: clearing printer->task after the
            # delete is a write into freed memory (harmless on the DS, a
            # corrupted free block in the console's libc: "A heap error is
            # detected" on the next allocation).
            source = _need(source,
                "        TCBL_DeleteTask((struct TcblTask *)printer->task);\n"
                "        printer->task = 0;",
                "        struct TcblTask *bw_task = (struct TcblTask *)printer->task;\n"
                "        printer->task = 0;\n"
                "        TCBL_DeleteTask(bw_task);")
            # the print stream's task work is a struct TextPrinter (0x50 on
            # the DS) holding pointers, a function pointer and the job
            source = _need(source,
                "TCBL_AddTask((struct TcblSystem *)tcbl, PRINTSYS_Task, 0x50, priority)",
                "TCBL_AddTask((struct TcblSystem *)tcbl, PRINTSYS_Task, sizeof(struct TextPrinter), priority)")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/tcb_list.c"):
        source = "#include <stddef.h>\n" + source
        source = _need(source, "return (idx << 5) + 0x38;",
                                "return offsetof(struct TcbSystem, freeStackStorage) + "
                                "idx * (sizeof(struct TcbTask *) + sizeof(struct TcbTask));")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/card_backup.c"):
        # ARM7 consumes the original 32-bit command protocol. Native buffer
        # pointers must cross that boundary as registered DS addresses.
        source = "#include <stdint.h>\nextern unsigned int bw_ds_wire_addr(uintptr_t);\n" + source
        source = _need(source, "const u32 arg = (uptr)p->cmd;",
                                "const u32 arg = bw_ds_wire_addr((uintptr_t)p->cmd);")
        source = _need_re(r"(p->cmd->(?:src|dst)\s*=\s*)([^;]+);",
                        r"\1bw_ds_wire_addr((uintptr_t)(\2));", source)
    if 'include/G_EnvModule.h"' in source and "struct EnvEntry {" in source:
        # The heap manager and its readers must agree with src/game's
        # pointer-typed HeapRecord at every host pointer width.
        source = _need_re(r"\bu32\s+field04;", "void *field04;", source)
        source = _need_re(r"\bu32\s+field08;", "void *field08;", source)
        source = source.replace("u32 GFL_HEAP_GetParentHeap(", "void *GFL_HEAP_GetParentHeap(")
        source = source.replace("u32 GFL_HEAP_GetBlock(", "void *GFL_HEAP_GetBlock(")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/nns_fnd_expheap.c"):
        # The native common header grows with its link and child-list
        # pointers. Its recovered aliases must use those same offsets.
        source = "#include <stddef.h>\n" + source
        source = _need(source, "pad_00[0x18]", "pad_00[offsetof(NNSiFndHeapHead, heapStart)]")
        source = _need(source, "pad00[0x0c]", "pad00[offsetof(NNSiFndHeapHead, childList)]")
        source = _need(source, "u32 min_val;", "uptr min_val;")
        source = _need(source, "u32 max_val;", "uptr max_val;")
        source = _need(source, "struct DList *list, u32 val", "struct DList *list, uptr val")
        source = _need(source, "NNSi_FndFindListContainHeap(u32 a)", "NNSi_FndFindListContainHeap(uptr a)")
        source = _need(source, "NNSi_FndInitMBlock(int *p", "NNSi_FndInitMBlock(sptr *p")
        # NNSi_FndGetMBlockRegion writes pointer-arithmetic (sptr) values
        # into its output pair.  The parameter, the struct, and every local
        # that receives the two words must be pointer-width on LP64.
        source = _need(source, "struct MemRegion {\n    int start;\n    int end;\n};",
                                "struct MemRegion {\n    sptr start;\n    sptr end;\n};")
        source = _need(source, "NNSi_FndGetMBlockRegion(int *out, int *blk)",
                                "NNSi_FndGetMBlockRegion(sptr *out, int *blk)")
        source = source.replace("NNSi_FndGetMBlockRegion(int *out, int *blk);",
                                "NNSi_FndGetMBlockRegion(sptr *out, int *blk);")
        source = source.replace("NNSi_FndGetMBlockRegion((int *)(&rgnFree)",
                                "NNSi_FndGetMBlockRegion((sptr *)(&rgnFree)")
        source = source.replace("    int            start;\n",
                                "    sptr           start;\n")
        source = _need(source, "int  pair[2];", "sptr pair[2];")
        # MemRegion contains native-width addresses after the structure
        # promotion above.  Preserve the DS source casts, but make every
        # region passed to the widened helper use its native element type.
        source = source.replace("NNSi_FndInitMBlock((int *)&", "NNSi_FndInitMBlock((sptr *)&")
        source = source.replace("NNSi_FndInitMBlock((int *)(&", "NNSi_FndInitMBlock((sptr *)(&")
        source = source.replace("NNSi_FndInitMBlock((int *)r,", "NNSi_FndInitMBlock((sptr *)r,")
        source = _need(source, "(u8 *)heap + 0x38", "(u8 *)heap + sizeof(struct ExpHeap)")
        source = _need(source, "(char *)q + 0x10", "(char *)q + sizeof(struct MBlock)")
        source = _need(source, "NNS_FndInitList(&pHeapHd->childList, 4)",
                                "NNS_FndInitList(&pHeapHd->childList, offsetof(NNSiFndHeapHead, link))")
        source = _need(source, "NNS_FndInitList(&sRootList, 4)",
                                "NNS_FndInitList(&sRootList, offsetof(NNSiFndHeapHead, link))")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/msl_printf.c"):
        # On SysV x86-64 va_list is an array type.  A function parameter of
        # that type has already decayed to the pointer parse_format needs;
        # taking its address creates a pointer-to-pointer.  Adapt only the
        # generated native copy and leave aletheia's scalar ARM va_list form
        # untouched for matching builds.
        source = _need(source,
                       "parse_format(const uchar *format_string, va_list *arg",
                       "parse_format(const uchar *format_string, va_list arg")
        source = source.replace("va_arg(*arg,", "va_arg(arg,")
        source = _need(source,
                       "parse_format(format_ptr, &arg, &format)",
                       "parse_format(format_ptr, arg, &format)")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/dwc_memfunc.c"):
        # This prefix is a fixed 32-byte allocation record. LP64 long would
        # grow it to 40 bytes while GetAllocateHeader still subtracts 32.
        source = _need(source, "unsigned long magic;", "u32 magic;")
        source = _need(source, "unsigned long size;", "u32 size;")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/net.c"):
        source = _need(source, "((uptr)rawBlock + 0x20) & ~0x1fu",
                       "((uptr)rawBlock + 0x20) & ~(uptr)0x1fu")
        source = _need(source, "alignedBlock - 4", "alignedBlock - sizeof(void *)")
        source = _need(source, "(u8 *)block - 4", "(u8 *)block - sizeof(void *)")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/backup_system.c"):
        # SaveAreaDesc is serialized as six DS words. The first word is a
        # DS address, not an in-process pointer; preserve the following count
        # and flash offsets at their original positions on every host ABI.
        source = "extern void *bw_ds_ptr(unsigned int);\n" + source
        source = _need(source, "const void *table_def;", "u32 table_def;")
        source = _need(source, "(struct SaveBlockDef *)param->table_def",
                       "(struct SaveBlockDef *)bw_ds_ptr(param->table_def)")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/nvram.c"):
        # NVRAMi_Read/Write/Erase pass (OSMessage *)&result to
        # OS_ReceiveMessage.  OSMessage is void * (8 bytes on LP64), but
        # NVRAMResult is u32 (4 bytes) — the receive writes 8 bytes into 4,
        # overflowing the stack.  Receive into a pointer-width local.
        source = "#include <stdint.h>\n" + source
        source = source.replace(
            "    NVRAMResult result;\n"
            "    OSMessageQueue msgQ;\n"
            "    OSMessage msg[1];",
            "    NVRAMResult result;\n"
            "    OSMessageQueue msgQ;\n"
            "    OSMessage msg[1];\n"
            "    OSMessage _msg_rcv;")
        source = source.replace(
            "OS_ReceiveMessage(&msgQ, (OSMessage *)&result, 1)",
            "OS_ReceiveMessage(&msgQ, &_msg_rcv, 1)")
        # After each receive block, truncate the pointer-width message
        # back to NVRAMResult before the caller reads `result`.
        source = source.replace(
            "if (!OS_ReceiveMessage(&msgQ, &_msg_rcv, 1)) {\n"
            "            OS_Terminate();\n"
            "        }\n"
            "    }\n"
            "    return result;",
            "if (!OS_ReceiveMessage(&msgQ, &_msg_rcv, 1)) {\n"
            "            OS_Terminate();\n"
            "        }\n"
            "        result = (NVRAMResult)(uintptr_t)_msg_rcv;\n"
            "    }\n"
            "    return result;")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/arc_tool.c"):
        # FSFile expands with native pointer fields. Both disk-backed and
        # memory-backed archive handles must reserve the complete object.
        source = _need(source,
                       "GFL_HEAP_Alloc(heapID, sizeof(struct ArcHandle), 0,",
                       "GFL_HEAP_Alloc(heapID, sizeof(struct ArcHandle), 0,")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/pm.c"):
        # DS aliases name fields by byte offset. Native PM callbacks must
        # use the same widened PmBss members as initialization/execution.
        source = _need(source, "(PMGenCallbackInfo **)g_0215301C",
                       "&g_02153000.preSleepCallbackList")
        source = _need(source, "(PMGenCallbackInfo **)g_02153004",
                       "&g_02153000.postSleepCallbackList")
        source = _need(source, "&PMi_PostSleepCallbackList, info",
                       "&g_02153000.preSleepCallbackList, info")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/nns_fnd_frameheap.c"):
        # Address masks must retain all pointer bits. The native common
        # header and frame header also grow with their pointer fields.
        source = _need(source, "& ~amask", "& ~(uptr)amask")
        source = _need(source, "& ~(align - 1)", "& ~(uptr)(align - 1)")
        source = _need(source, "(size + (uptr)mem) & ~3u",
                       "(size + (uptr)mem) & ~(uptr)(sizeof(void *) - 1)")
        source = _need(source, "((uptr)mem + 3) & ~3u",
                       "((uptr)mem + sizeof(void *) - 1) & ~(uptr)(sizeof(void *) - 1)")
        source = _need(source, "end - start < 0x30",
                       "end - start < sizeof(NNSiFndHeapHead) + sizeof(NNSiFndFrmHeapHead)")
        source = _need(source, "p += 0x24;", "p += sizeof(NNSiFndHeapHead);")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/nns_snd_arc.c"):
        # The sound heap's four-byte alignment expression is a 32-bit DS
        # pointer operation in the source.  The native boot process passes a
        # real host pointer, so keep the complement at pointer width.
        source = _need(source, "((uptr)start + 3) & ~3u",
                       "((uptr)start + 3) & ~(uptr)3u")
        # NNSSndHeap and its saved-level list embed NNSFndList/NNSFndLink,
        # which widen on LP64. Size and link offsets must follow those native
        # records or frame-heap state changes overwrite the heap header.
        source = source.replace("if (rest < 0x10) return 0;",
                                "if (rest < sizeof(NNSSndHeap)) return 0;")
        source = source.replace("alignedStart + 0x10), rest - 0x10",
                                "alignedStart + sizeof(NNSSndHeap)), rest - sizeof(NNSSndHeap)")
        source = source.replace("NNS_FndInitList(&heap->levelList, 0xc);",
                                "NNS_FndInitList(&heap->levelList, sizeof(NNSFndList));")
        source = source.replace("NNS_FndAllocFromFrmHeapEx((char *)heap->handle, 0x14, 4)",
                                "NNS_FndAllocFromFrmHeapEx((char *)heap->handle, sizeof(NNSiSndHeapLevel), sizeof(void *))")
        source = source.replace("(u8 *)block + 0x20",
                                "(u8 *)block + sizeof(*block)")
        source = source.replace(
            "void *NNS_SndArcGetFileAddress(u32 fileId)\n{",
            """#include <stdlib.h>
typedef struct BwSndLoadedAddress {
    NNSSndArc *arc;
    u32 count;
    void **entries;
    struct BwSndLoadedAddress *next;
} BwSndLoadedAddress;
static BwSndLoadedAddress *sBwSndLoadedAddresses;
static void *bw_snd_loaded_address(NNSSndArc *arc, u32 fileId, void *value, int writeValue)
{
    BwSndLoadedAddress *item;
    if (sizeof(void *) == 4) {
        if (writeValue) arc->fatBlock->entries[fileId].loadedData = (u32)(uptr)value;
        return writeValue ? value : (void *)(uptr)arc->fatBlock->entries[fileId].loadedData;
    }
    for (item = sBwSndLoadedAddresses; item != 0; item = item->next)
        if (item->arc == arc) break;
    if (item == 0) {
        item = (BwSndLoadedAddress *)calloc(1, sizeof(*item));
        if (item == 0) return 0;
        item->count = arc->fatBlock->count;
        item->entries = (void **)calloc(item->count, sizeof(*item->entries));
        if (item->entries == 0) { free(item); return 0; }
        item->arc = arc;
        item->next = sBwSndLoadedAddresses;
        sBwSndLoadedAddresses = item;
    }
    if (fileId >= item->count) return 0;
    if (writeValue) item->entries[fileId] = value;
    return item->entries[fileId];
}

void *NNS_SndArcGetFileAddress(u32 fileId)
{""")
        source = _need(source,
                       "return (void *)(uptr)fileTable->entries[fileId].loadedData;",
                       "return bw_snd_loaded_address(arc, fileId, 0, 0);")
        source = _need(source,
                       "fileTable->entries[fileId].loadedData = (uptr)address;",
                       "(void)bw_snd_loaded_address(arc, fileId, address, 1);")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/nns_snd_player.c"):
        # NNS_FndList stores the offset to the owning object's link member.
        # The recovered DS constants describe 12-byte pointers and therefore
        # miss the native link fields after pointer-bearing members widen.
        source = "#include <stddef.h>\n" + source
        source = source.replace("NNS_FndInitList(&gSndActiveSeqList, 0x14);",
                                "NNS_FndInitList(&gSndActiveSeqList, offsetof(SndSeqPlayer, activeLink));")
        source = source.replace("NNS_FndInitList(&gSndFreeSeqList, 0x14);",
                                "NNS_FndInitList(&gSndFreeSeqList, offsetof(SndSeqPlayer, activeLink));")
        source = source.replace("NNS_FndInitList(&player->seqList, 0xc);",
                                "NNS_FndInitList(&player->seqList, offsetof(SndSeqPlayer, playerLink));")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/snd_bank.c"):
        # Keep native pointers out of the serialized 8-byte DS bank link records.
        source = "#include <stdlib.h>\n" + source
        helper = r"""typedef struct BwNativeBankWaveLink {
    SNDBankData *bank;
    int index;
    SNDWaveArc *waveArc;
    struct BwNativeBankWaveLink *next;
} BwNativeBankWaveLink;
typedef struct BwNativeWaveArcTop {
    SNDWaveArc *waveArc;
    BwNativeBankWaveLink *head;
    struct BwNativeWaveArcTop *next;
} BwNativeWaveArcTop;
static BwNativeWaveArcTop *sBwNativeWaveArcTops;
extern void bw_panic(const char *, unsigned int, const char *);
static BwNativeWaveArcTop *bw_native_wave_top(SNDWaveArc *waveArc, int create)
{
    BwNativeWaveArcTop *top;
    for (top = sBwNativeWaveArcTops; top; top = top->next)
        if (top->waveArc == waveArc) return top;
    if (!create) return 0;
    top = (BwNativeWaveArcTop *)calloc(1, sizeof(*top));
    if (!top) bw_panic("snd_bank.c", 0, "wave-arc sidecar allocation failed");
    top->waveArc = waveArc; top->next = sBwNativeWaveArcTops; sBwNativeWaveArcTops = top;
    return top;
}
static BwNativeBankWaveLink *bw_native_bank_link(SNDBankData *bank, int index)
{
    BwNativeWaveArcTop *top; BwNativeBankWaveLink *link;
    for (top = sBwNativeWaveArcTops; top; top = top->next)
        for (link = top->head; link; link = link->next)
            if (link->bank == bank && link->index == index) return link;
    return 0;
}
extern unsigned int bw_ds_addr_of(const void *);
/* The sound driver (sdk/arm7/snd_driver.c, bank_of) finds a bank's wave
 * archives in the bank FILE: waveArcLink[i].waveArc is a 32-bit DS address
 * at +0x18 + 8 * i.  The native links above live outside the file, so the
 * slot is kept in step with them. */
static void bw_bank_ds_slot(SNDBankData *bank, int index, unsigned int value)
{
    unsigned char *p = (unsigned char *)bank + 0x18 + 8u * (unsigned int)index;
    p[0] = (unsigned char)value; p[1] = (unsigned char)(value >> 8);
    p[2] = (unsigned char)(value >> 16); p[3] = (unsigned char)(value >> 24);
}
static void bw_native_unlink_bank(BwNativeBankWaveLink *link)
{
    BwNativeWaveArcTop *top = bw_native_wave_top(link->waveArc, 0);
    BwNativeBankWaveLink **cursor;
    if (top) for (cursor = &top->head; *cursor; cursor = &(*cursor)->next)
        if (*cursor == link) { *cursor = link->next; break; }
    link->waveArc = 0; link->next = 0;
}
"""
        source = source.replace("void SND_AssignWaveArc(SNDBankData *bank, int index, SNDWaveArc *waveArc)\n{",
                                helper + "\nvoid SND_AssignWaveArc(SNDBankData *bank, int index, SNDWaveArc *waveArc)\n{")
        source = _replace_body(source, "void SND_AssignWaveArc(SNDBankData *bank, int index, SNDWaveArc *waveArc)", r"""    if (sizeof(void *) == 4) {
        SNDWaveArcLink *prev, *next;
        SNDi_LockMutex();
        if (bank->waveArcLink[index].waveArc) {
            if (waveArc == bank->waveArcLink[index].waveArc) { SNDi_UnlockMutex(); return; }
            if (&bank->waveArcLink[index] == bank->waveArcLink[index].waveArc->topLink) {
                bank->waveArcLink[index].waveArc->topLink = bank->waveArcLink[index].next;
                DC_StoreRange(bank->waveArcLink[index].waveArc, sizeof(SNDWaveArc));
            } else {
                for (prev = bank->waveArcLink[index].waveArc->topLink; prev; prev = prev->next)
                    if (&bank->waveArcLink[index] == prev->next) break;
                prev->next = bank->waveArcLink[index].next; DC_StoreRange(prev, sizeof(SNDWaveArcLink));
            }
        }
        next = waveArc->topLink; waveArc->topLink = &bank->waveArcLink[index];
        bank->waveArcLink[index].next = next; bank->waveArcLink[index].waveArc = waveArc;
        SNDi_UnlockMutex(); DC_StoreRange(bank, sizeof(SNDBankData)); DC_StoreRange(waveArc, sizeof(SNDWaveArc));
        return;
    }
    BwNativeBankWaveLink *link;
    BwNativeWaveArcTop *top;
    if (index < 0 || index >= 4) bw_panic("snd_bank.c", (unsigned int)index, "invalid bank wave-link index");
    SNDi_LockMutex(); link = bw_native_bank_link(bank, index);
    if (link && link->waveArc == waveArc) { SNDi_UnlockMutex(); return; }
    if (link) bw_native_unlink_bank(link);
    bw_bank_ds_slot(bank, index, 0);
    if (!waveArc) { free(link); SNDi_UnlockMutex(); return; }
    if (!link) {
        link = (BwNativeBankWaveLink *)calloc(1, sizeof(*link));
        if (!link) bw_panic("snd_bank.c", (unsigned int)index, "bank wave-link allocation failed");
        link->bank = bank; link->index = index;
    }
    top = bw_native_wave_top(waveArc, 1); link->waveArc = waveArc;
    link->next = top->head; top->head = link;
    bw_bank_ds_slot(bank, index, bw_ds_addr_of(waveArc));
    SNDi_UnlockMutex();""")
        source = _replace_body(source, "void SND_DestroyBank(SNDBankData *bank)", r"""    int i;
    if (sizeof(void *) == 4) {
        SNDWaveArc *waveArc; SNDWaveArcLink *prev;
        SNDi_LockMutex();
        for (i = 0; i < 4; i++) {
            waveArc = bank->waveArcLink[i].waveArc; if (!waveArc) continue;
            if (&bank->waveArcLink[i] == waveArc->topLink) {
                waveArc->topLink = bank->waveArcLink[i].next; DC_StoreRange(waveArc, sizeof(SNDWaveArc));
            } else {
                for (prev = waveArc->topLink; prev; prev = prev->next)
                    if (&bank->waveArcLink[i] == prev->next) break;
                prev->next = bank->waveArcLink[i].next; DC_StoreRange(prev, sizeof(SNDWaveArcLink));
            }
        }
        SNDi_UnlockMutex(); return;
    }
    SNDi_LockMutex();
    for (i = 0; i < 4; i++) {
        BwNativeBankWaveLink *link = bw_native_bank_link(bank, i);
        bw_bank_ds_slot(bank, i, 0);
        if (link) { bw_native_unlink_bank(link); free(link); }
    }
    SNDi_UnlockMutex();""")
        source = _replace_body(source, "void SND_DestroyWaveArc(SNDWaveArc *waveArc)", r"""    if (sizeof(void *) == 4) {
        SNDWaveArcLink *link, *next;
        SNDi_LockMutex();
        for (link = waveArc->topLink; link; link = next) {
            next = link->next; link->waveArc = 0; link->next = 0;
            DC_StoreRange(link, sizeof(SNDWaveArcLink));
        }
        SNDi_UnlockMutex(); return;
    }
    BwNativeWaveArcTop **cursor;
    BwNativeWaveArcTop *top;
    SNDi_LockMutex(); top = bw_native_wave_top(waveArc, 0);
    if (top) {
        BwNativeBankWaveLink *link = top->head;
        while (link) { BwNativeBankWaveLink *next = link->next; free(link); link = next; }
        for (cursor = &sBwNativeWaveArcTops; *cursor; cursor = &(*cursor)->next)
            if (*cursor == top) { *cursor = top->next; free(top); break; }
    }
    SNDi_UnlockMutex();""")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/gfl_use.c"):
        # _SndStack and _SndSlots are adjacent objects in the same DS data
        # image: the latter begins exactly 12 bytes after the former. Keep
        # the DS object layout intact and hold its native pointer separately.
        source = "struct SndHeap;\nstatic struct SndHeap **sBwNativeSndStackHeap;\n" + source
        source = _need(source, "_SndStack.heapPtr = heapPtr;",
                       "sBwNativeSndStackHeap = heapPtr;")
        source = source.replace("(*_SndStack.heapPtr)",
                                "(*sBwNativeSndStackHeap)")
        source = source.replace("(NNSSndHeap *)*_SndStack.heapPtr",
                                "(NNSSndHeap *)*sBwNativeSndStackHeap")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/snd_command.c"):
        source = _need(source,
                       "/* snd_command.o's .bss statics from sFreeList on, in their laid-out order */\ntypedef struct {\n    SNDCommand *freeList;\n    u32 finishedTag;\n    SNDCommand *reserveList;\n    SNDCommand *reserveListEnd;\n    SNDCommand *freeListEnd;\n    int waitingCommandListQueueRead;\n    int waitingCommandListQueueWrite;\n    int waitingCommandListCount;\n    u32 currentTag;\n} SNDCommandState;",
                       "#include <snd_command_native.h>")
        source = _need(source, "#include <snd_command_native.h>",
                       "#include <snd_command_native.h>\n#include <stddef.h>\nextern void bw_arm7_snd_bind_pool(void *, unsigned int, size_t);")
        source = _need(source,
                       "sFreeList.freeListEnd = &sCommandArray[SND_COMMAND_NUM - 1];",
                       "sFreeList.freeListEnd = &sCommandArray[SND_COMMAND_NUM - 1];\n    bw_arm7_snd_bind_pool(sCommandArray, SND_COMMAND_NUM, sizeof(sCommandArray[0]));")
    if (a.pointer_width and a.pointer_width > 4
            and src_path.replace("\\", "/").endswith("/src/game/arm9/particle.c")):
        # Obj3D is a view of the native SPLEmitter in spl_emitter.c.
        # Its resource follows two link pointers and two particle lists.
        source = _need(source, "struct Obj3D {\n    u8      pad00[0x20];",
            "struct Obj3D {\n"
            "    void *next, *prev;\n"
            "    struct { void *first; int count; void *last; } particles[2];")
        # The behavior array follows the resource header and five optional
        # animation/child pointers in SPLResource.
        source = _need(source, "u8               pad04[0x14];",
                       "void            *optional[5];")
    if (a.pointer_width and a.pointer_width > 4
            and src_path.replace("\\", "/").endswith("/src/game/arm9/palanm.c")):
        # The unpacker leaves TTLP's 32-bit block-relative data offset intact.
        source = _need(source, "    u16 *data;\n};\n\n#include \"os_tick.h\"",
            "    u32 dataOffset;\n};\n\n"
            "static const u16 *bw_palanm_data(const struct PalAnmRes *res)\n"
            "{\n"
            "    return (const u16 *)((const u8 *)res + res->dataOffset);\n"
            "}\n\n"
            "#include \"os_tick.h\"")
        source = source.replace("res->data + srcOffset", "bw_palanm_data(res) + srcOffset")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/arc_util.c"):
        source = _need(source, "    void *data;\n};\n\nstruct UnpackedPalette",
                       "    u32 data;\n};\n\nstatic void *bw_unpacked_gfx_data(const struct UnpackedGfxBlock *res)\n{\n    if (sizeof(void *) == 4) return (void *)(uptr)res->data;\n    return (u8 *)res + res->data;\n}\n\nstruct UnpackedPalette")
        source = source.replace("(const void *)res->data",
                                "(const void *)bw_unpacked_gfx_data(res)")
        source = source.replace("DC_FlushRange(res->data, size)",
                                "DC_FlushRange(bw_unpacked_gfx_data(res), size)")
        source = source.replace("ARC_UTIL_gScreenLoadFns[kind](res->data, dest, size)",
                                "ARC_UTIL_gScreenLoadFns[kind](bw_unpacked_gfx_data(res), dest, size)")
        # TTLP palette data stores a 32-bit self-relative offset at +0x0c.
        # A native pointer there would overwrite the following bytes in the
        # packed resource. Resolve it at the upload boundary on LP64.
        source = source.replace("void ARC_UTIL_UploadPalette(void *file, u32 kind, u32 offset, u32 dest, u32 size)\n{",
                                "static void *bw_palette_raw_data(const NNSG2dPaletteData *pltt)\n{\n    if (sizeof(void *) == 4) return pltt->pRawData;\n    return (u8 *)pltt + (u32)(uptr)pltt->pRawData;\n}\n\nvoid ARC_UTIL_UploadPalette(void *file, u32 kind, u32 offset, u32 dest, u32 size)\n{")
        source = source.replace("pltt->pRawData = (u8 *)pltt->pRawData + offset;",
                                "if (sizeof(void *) == 4) pltt->pRawData = (u8 *)pltt->pRawData + offset;\n        else bw_raw = (u8 *)bw_palette_raw_data(pltt) + offset;")
        source = source.replace("DC_FlushRange(pltt->pRawData, size);",
                                "DC_FlushRange(sizeof(void *) == 4 ? pltt->pRawData : bw_raw, size);")
        source = source.replace("ARC_UTIL_gPaletteLoadFns[kind](pltt->pRawData, dest, size)",
                                "ARC_UTIL_gPaletteLoadFns[kind](sizeof(void *) == 4 ? pltt->pRawData : file, dest, size)")
        source = source.replace("static void *bw_palette_raw_data(const NNSG2dPaletteData *pltt)\n{",
                                "struct BwDataImage;\nextern const struct BwDataImage *bw_data_installed(void);\nextern void (*bw_arm9_code_entry(const struct BwDataImage *, unsigned int))(void);\nextern void bw_panic(const char *, unsigned int, const char *);\n\nstatic void bw_palette_load(u32 kind, const void *data, u32 dest, u32 size)\n{\n    GfxLoadFn fn;\n    if (sizeof(void *) == 4) { ARC_UTIL_gPaletteLoadFns[kind](data, dest, size); return; }\n    fn = (GfxLoadFn)bw_arm9_code_entry(bw_data_installed(), ((const u32 *)(const void *)ARC_UTIL_gPaletteLoadFns)[kind]);\n    if (fn == 0) bw_panic(\"arc_util.c\", kind, \"unresolved palette loader\");\n    fn(data, dest, size);\n}\n\nstatic void *bw_palette_raw_data(const NNSG2dPaletteData *pltt)\n{")
        source = source.replace("ARC_UTIL_gPaletteLoadFns[kind](sizeof(void *) == 4 ? pltt->pRawData : file, dest, size)",
                                "bw_palette_load(kind, sizeof(void *) == 4 ? pltt->pRawData : bw_raw, dest, size)")
        source = source.replace("return (u8 *)pltt + (u32)(uptr)pltt->pRawData;",
                                "return (u8 *)pltt + *(const u32 *)((const u8 *)pltt + 0x0c);")
        source = source.replace("    int cmp;\n\n    if (file == 0)",
                                "    int cmp;\n    void *bw_raw = 0;\n\n    if (file == 0)")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/nns_g2d_anim_bank.c"):
        source = _need(source,
                       "((NNSG2dPaletteData *)block)->pRawData = (void *)((uptr)((NNSG2dPaletteData *)block)->pRawData + (uptr)block);",
                       "if (sizeof(void *) == 4)\n        ((NNSG2dPaletteData *)block)->pRawData = (void *)((uptr)((NNSG2dPaletteData *)block)->pRawData + (uptr)block);")
    if src_path.replace("\\", "/").endswith("/src/matched/arm9/func_02062B20.c"):
        # Keep the DS self-relative field intact on LP64. Consumers resolve
        # the offset against the palette body; 32-bit builds retain the exact
        # original pointer fixup.
        source = _need(source,
                       "((struct Obj11521 *)block)->fC = ((struct Obj11521 *)block)->fC + (u32)block;",
                       "if (sizeof(void *) == 4)\n        ((struct Obj11521 *)block)->fC = ((struct Obj11521 *)block)->fC + (u32)block;")
    if src_path.replace("\\", "/").endswith("/src/matched/arm9/func_02062A88.c"):
        # G2d character blocks contain a 32-bit self-relative data offset.
        # Keep that cartridge field fixed-width on LP64; consumers translate
        # it relative to the block instead of writing a truncated native ptr.
        source = _need(source,
                       "((struct Obj11517 *)block)->f14 = ((struct Obj11517 *)block)->f14 + (u32)block;",
                       "if (sizeof(void *) == 4)\n        ((struct Obj11517 *)block)->f14 = ((struct Obj11517 *)block)->f14 + (u32)block;")
    if src_path.replace("\\", "/").endswith("/src/matched/arm9_sdk/func_02089F00.c"):
        source = _need(source,
                       "/* snd_command.o's .bss statics from sFreeList on, in their laid-out order */\ntypedef struct {\n    SNDCommand *freeList;\n    u32 finishedTag;\n    SNDCommand *reserveList;\n    SNDCommand *reserveListEnd;\n    SNDCommand *freeListEnd;\n    u32 unk14;\n    int waitingCommandListQueueWrite;\n    int waitingCommandListCount;\n    u32 currentTag;\n} SNDCommandState;",
                       "#include <snd_command_native.h>")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/procsys.c"):
        source = _need(source, "u32 PROCSYS_StepProc(Proc *proc)\n{",
                       """struct BwDataImage;
extern const struct BwDataImage *bw_data_installed(void);
extern void (*bw_arm9_code_entry(const struct BwDataImage *, unsigned int))(void);
extern void (*bw_ovl_code_entry(unsigned int))(void);
extern void bw_panic(const char *, unsigned int, const char *);

static ProcFunc bw_proc_callback(const ProcData *data, unsigned int slot)
{
    unsigned int address;
    void (*entry)(void);
    if (sizeof(void *) == 4) return ((const ProcFunc *)data)[slot];
    address = ((const unsigned int *)data)[slot];
    entry = bw_arm9_code_entry(bw_data_installed(), address);
    if (entry == 0) entry = bw_ovl_code_entry(address);
    if (entry == 0) bw_panic("procsys.c", address, "unresolved ProcData callback");
    return (ProcFunc)entry;
}

u32 PROCSYS_StepProc(Proc *proc)
{""")
        source = _need(source,
                       "proc->data->init(proc, &proc->subSeq, proc->procWork, proc->work)",
                       "bw_proc_callback(proc->data, 0)(proc, &proc->subSeq, proc->procWork, proc->work)")
        source = _need(source,
                       "proc->data->main(proc, &proc->subSeq, proc->procWork, proc->work)",
                       "bw_proc_callback(proc->data, 1)(proc, &proc->subSeq, proc->procWork, proc->work)")
        source = _need(source,
                       "proc->data->end(proc, &proc->subSeq, proc->procWork, proc->work)",
                       "bw_proc_callback(proc->data, 2)(proc, &proc->subSeq, proc->procWork, proc->work)")
    if src_path.replace("\\", "/").endswith("/src/game/ov179/cdemo_wipe.c"):
        source = _need(source,
                       "int CDEMO_WIPE_RunScript(char *p)\n{",
                       "extern void (*bw_ovl_code_entry(unsigned int))(void);\nextern void bw_panic(const char *, unsigned int, const char *);\n\nstatic int bw_cdemo_wipe_script_step(unsigned int index, char *state)\n{\n    unsigned int address;\n    int (*entry)(char *);\n    if (sizeof(void *) == 4) return d_021B6A04[index](state);\n    address = ((const unsigned int *)(const void *)d_021B6A04)[index];\n    entry = (int (*)(char *))bw_ovl_code_entry(address);\n    if (entry == 0) bw_panic(\"cdemo_wipe.c\", address, \"unresolved cinematic script callback\");\n    return entry(state);\n}\n\nint CDEMO_WIPE_RunScript(char *p)\n{")
        source = _need(source,
                       "d_021B6A04[((struct CdemoState *)p)->result](p)",
                       "bw_cdemo_wipe_script_step(((struct CdemoState *)p)->result, p)")
    if src_path.replace("\\", "/").endswith("/src/game/ov179/cdemo_scene.c"):
        source = source.replace("if (**(int * *)&((struct CdemoState *)p)->scriptCursor == 20) {",
                                "if (*(int *)bw_ds_ptr((unsigned int)((struct CdemoState *)p)->scriptCursor) == 20) {")
        source = _need(source,
                       "int CDEMO_SCENE_DispatchCommand(char *p) {\n int *q; int result; q=*(int * *)&((struct CdemoState *)p)->scriptCursor;\n result=d_021B6A40[q[0]](p,q);\n if(result) {\n  q=*(int * *)&((struct CdemoState *)p)->scriptCursor;\n  *(int * *)&((struct CdemoState *)p)->scriptCursor=q+d_021B6A90[q[0]];\n }\n return result;\n}",
                       "extern void *bw_ds_ptr(unsigned int);\nextern void (*bw_ovl_code_entry(unsigned int))(void);\nextern void bw_panic(const char *, unsigned int, const char *);\nstatic int bw_cdemo_scene_command(unsigned int index, char *state, int *args)\n{\n int address;\n int (*entry)(char *, int *);\n if (sizeof(void *) == 4) return d_021B6A40[index](state, args);\n address = ((const unsigned int *)(const void *)d_021B6A40)[index];\n entry = (int (*)(char *, int *))bw_ovl_code_entry((unsigned int)address);\n if (!entry) bw_panic(\"cdemo_scene.c\", (unsigned int)address, \"unresolved cinematic command callback\");\n return entry(state, args);\n}\nint CDEMO_SCENE_DispatchCommand(char *p) {\n struct CdemoState *state = (struct CdemoState *)p;\n int *q = (int *)bw_ds_ptr((unsigned int)state->scriptCursor);\n int result = bw_cdemo_scene_command((unsigned int)q[0], p, q);\n if (result) state->scriptCursor += (int)(d_021B6A90[q[0]] * sizeof(*q));\n return result;\n}")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/wipe.c"):
        source = _need(source,
                       "u32 WIPE_SYS_CallPattern(void *p)\n{",
                       "struct BwDataImage;\nextern const struct BwDataImage *bw_data_installed(void);\nextern void (*bw_arm9_code_entry(const struct BwDataImage *, unsigned int))(void);\nextern void bw_panic(const char *, unsigned int, const char *);\n\nstatic u32 bw_wipe_pattern_call(unsigned int index, void *arg)\n{\n    unsigned int address;\n    FuncPtr entry;\n    if (sizeof(void *) == 4) return g_wipePatternHandlers[index](arg);\n    address = ((const unsigned int *)(const void *)g_wipePatternHandlers)[index];\n    entry = (FuncPtr)bw_arm9_code_entry(bw_data_installed(), address);\n    if (entry == 0) bw_panic(\"wipe.c\", address, \"unresolved wipe pattern callback\");\n    return entry(arg);\n}\n\nu32 WIPE_SYS_CallPattern(void *p)\n{")
        source = _need(source,
                       "return g_wipePatternHandlers[idx](p);",
                       "return bw_wipe_pattern_call(idx, p);")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/savedata.c"):
        # SaveBlockDef is cartridge data: ID, size callback, init callback,
        # each one DS word. Resolve callbacks at the call boundary on LP64.
        source = _need(source, "BlockSizeFunc size_func;\n    BlockInitFunc init_func;",
                       "u32 size_func;\n    u32 init_func;")
        source = _need(source, "table[i].init_func(buffer + offset);",
                       "((BlockInitFunc)bw_save_callback(table[i].init_func))(buffer + offset);")
        source = _need(source, "size_func = table[id].size_func;",
                       "size_func = (BlockSizeFunc)bw_save_callback(table[id].size_func);")
        source = """struct BwDataImage;
extern const struct BwDataImage *bw_data_installed(void);
extern void (*bw_arm9_code_entry(const struct BwDataImage *, unsigned int))(void);
extern void (*bw_ovl_code_entry(unsigned int))(void);
extern void bw_panic(const char *, unsigned int, const char *);
static void (*bw_save_callback(unsigned int address))(void)
{
    void (*callback)(void);
    if (sizeof(void *) == 4)
        return (void (*)(void))(__UINTPTR_TYPE__)address;
    callback = bw_arm9_code_entry(bw_data_installed(), address);
    if (!callback)
        callback = bw_ovl_code_entry(address);
    if (!callback)
        bw_panic("save callback", address, "unresolved native save callback");
    return callback;
}
""" + source
    if src_path.replace("\\", "/").endswith("/src/game/arm9/os_arena.c"):
        # The recovered host form widened the arena pointer but left its
        # unsigned alignment mask at 32 bits, clearing the high address.
        source = _need(source, "u32 inv;", "uptr inv;")
        source = _need(source, "u32 mask;", "uptr mask;")
        source = _need(source, "(u32)(n)", "(uptr)(n)")
    if src_path.replace("\\", "/").endswith("/src/game/arm9/tcbl.c"):
        # src/game has real pointers, but these two row-stride literals
        # still count DS header bytes. Adapt only the generated host copy.
        source = _need(source, "tcbl->workSize + 0x18",
                                "tcbl->workSize + sizeof(struct TcblTask)")
        source = _need(source, "(((workSize + 3) & ~3) + 0x18)",
                                "(((workSize + sizeof(void *) - 1) & ~(sizeof(void *) - 1)) + sizeof(struct TcblTask))")
        source = _need(source, "tcbl->workSize = workSize;",
                                "tcbl->workSize = (workSize + sizeof(void *) - 1) & ~(sizeof(void *) - 1);")
        source = "#define tcbl_File sub_0203101C_File\n" + source
    if a.cut_list or a.cut_asm:
        import gamecut
        drop = set()
        keep = set()
        renames = {}
        if a.cut_list and os.path.exists(a.cut_list):
            key = os.path.normcase(os.path.abspath(src_path)).replace("\\", "/")
            with open(a.cut_list, encoding="utf-8") as fh:
                for line in fh:
                    cols = line.rstrip("\n").split("\t")
                    path, names = cols[0], cols[1] if len(cols) > 1 else ""
                    if os.path.normcase(os.path.abspath(path)).replace("\\", "/") == key:
                        drop.update(n for n in names.split(",") if n)
                        # the third column: definitions renamed, so the
                        # unit's own calls reach the name's slot
                        # (tools/ovlink.py, self_calls)
                        for pair in (cols[2] if len(cols) > 2 else "").split(","):
                            old, _, new = pair.partition("=")
                            if old and new:
                                renames[old] = new
                        # the fourth: cut names whose prototypes stay (a
                        # patch that keeps the game's signature)
                        keep.update(n for n in (cols[3] if len(cols) > 3 else "").split(",") if n)
        source, _cut = gamecut.cut(source, drop, a.cut_asm, a.cut_decls, keep)
        if renames:
            source = gamecut.rename_defs(source, renames)
        spath = os.path.abspath(src_path).replace("\\", "/")
        if "/src/game/" in spath:
            # declarations that widen an 8/16-bit return (gamecut.fix_returns)
            source = gamecut.fix_returns(source, gamecut.narrow_returns(
                spath[:spath.rindex("/src/game/")]))
            # functions that fall off their end (tools/gamereturns.txt)
            source = gamecut.add_returns(source, gamecut.returns_table())
            # mwcc's hand-written va_start/va_arg (gamecut.fix_va_macros)
            source = gamecut.fix_va_macros(source)
            _rewrite_local_headers(src_path, a.output, set())
            # Make a newly introduced host header a visible source change.
            # Otherwise Ninja's old depfile still names the original header,
            # and an unchanged .c can keep an object built with its old ABI.
            out_dir = os.path.dirname(os.path.abspath(a.output))

            def _host_include(m):
                header = os.path.normpath(os.path.join(out_dir, m.group(1)))
                if os.path.isfile(header):
                    return m.group(0).replace('"%s"' % m.group(1),
                                              '"%s"' % header.replace("\\", "/"))
                return m.group(0)

            source = _LOCAL_INCLUDE_RE.sub(_host_include, source)
            text = _rewrite_with_defines(source, name, src_path)
            _write(a.output, _ds_fntables(a, text, name))
            return 0
    text, _, _ = rewrite(source, name)
    _write(a.output, _ds_fntables(a, text, name))
    return 0


def _ds_fntables(a, text: str, name: str) -> str:
    if not (a.pointer_width and a.pointer_width > 4):
        return text
    if name.replace("\\", "/").endswith("/src/game/arm9/button_man.c"):
        # This two-entry DS data table is a code-dispatch table, not game
        # state.  Build a real native table from the handlers declared in
        # this translation unit.  The DS image's 4-byte addresses remain
        # serialized data and are never indexed as LP64 function pointers.
        text = _need(text,
            "extern s32 (*const g_020A15E8[])(struct ButtonSlot *, s32, s32);",
            "typedef s32 (*ButtonManHandler)(struct ButtonSlot *, s32, s32);\n"
            "static s32 ButtonMan_IdleNative(struct ButtonSlot *slot, s32 touch, s32 selected)\n"
            "{\n"
            "    return BUTTON_MAN_SlotHandlerIdle(slot, touch, selected);\n"
            "}\n"
            "static s32 ButtonMan_PressedNative(struct ButtonSlot *slot, s32 touch, s32 selected)\n"
            "{\n"
            "    (void)selected;\n"
            "    return BUTTON_MAN_SlotHandlerPressed(slot, (u32)touch);\n"
            "}\n"
            "static ButtonManHandler const sButtonManHandlers[] = {\n"
            "    ButtonMan_IdleNative, ButtonMan_PressedNative\n"
            "};")
        text = _need(text,
            "g_020A15E8[c->slots[i].kind](&c->slots[i], h, sel)",
            "sButtonManHandlers[c->slots[i].kind](&c->slots[i], h, sel)")
    if name.replace("\\", "/").endswith("/src/game/ov068/option_menu.c"):
        # NCBR/TTLP resource bodies retain their 32-bit self-relative offsets
        # in LP64 builds.  Decode both through the shared G2D wire helpers;
        # native pointer members in these views do not overlap the wire words.
        text = _need(text,
            '#include "../arm9/arc_util.h"',
            '#include "../arm9/arc_util.h"\n#include "../arm9/nns_g2d_res_types.h"')
        text = _need(text,
            "void OPTION_MENU_InitGfx(OptionMenuGfx *gfx, u16 heapId)\n{",
            "static const u8 *bw_option_menu_palette_colors(const OptionMenuPaletteResource *pltt)\n"
            "{\n"
            "    return (const u8 *)NNSG2d_PaletteColors((void *)pltt);\n"
            "}\n\n"
            "typedef char option_menu_palette_wire_offset[\n"
            "    (sizeof(void *) > 4 ? __builtin_offsetof(OptionMenuPaletteResource, colors) == 0x10\n"
            "                        : __builtin_offsetof(OptionMenuPaletteResource, colors) == 0x0c) ? 1 : -1];\n\n"
            "void OPTION_MENU_InitGfx(OptionMenuGfx *gfx, u16 heapId)\n{")
        text = _need(text,
            "MI_CpuCopy8(pltt->colors + 0xe0, gfx->palette, 0x20);",
            "MI_CpuCopy8(bw_option_menu_palette_colors(pltt) + 0xe0, gfx->palette, 0x20);")
        text = _need(text,
            "charData = gfx->screenData->charData;",
            "charData = (u8 *)NNSG2d_CharacterPixels(gfx->screenData);")
        text = _need(text,
            "    MIi_CpuCopy32((uptr)charData, (uptr)BMP_GetPixels((struct Bmp *)(BMP_WIN_GetBmp((struct BmpWin *)gfx->windows[OPTION_WINDOW_TITLE]))), 0x600);",
            "#if defined(__SIZEOF_POINTER__) && __SIZEOF_POINTER__ > 4\n"
            "    MI_CpuCopy8(charData, BMP_GetPixels((struct Bmp *)(BMP_WIN_GetBmp((struct BmpWin *)gfx->windows[OPTION_WINDOW_TITLE]))), 0x600);\n"
            "#else\n"
            "    MIi_CpuCopy32((uptr)charData, (uptr)BMP_GetPixels((struct Bmp *)(BMP_WIN_GetBmp((struct BmpWin *)gfx->windows[OPTION_WINDOW_TITLE]))), 0x600);\n"
            "#endif")
    if name.replace("\\", "/").endswith("src/game/ov070/itemmenu.c"):
        # The one local alias to a DS record is not a direct `.member` read.
        # Keep the range scan in wire bytes, before the generic member pass.
        text = _need(text, "    const ItemUseRange *range;\n",
                     "    const u8 *range;\n")
        text = _need(text,
            "        range = &gItemMenuUseRanges[rangeIndex];\n"
            "        if (itemId >= range->firstItemId && itemId < range->firstItemId + range->itemCount)",
            "        range = (const u8 *)gItemMenuUseRanges + rangeIndex * 8u;\n"
            "        if (itemId >= bw_ds_wire_u16(range) && itemId < bw_ds_wire_u16(range) + bw_ds_wire_u16(range + 2u))")
    text, _record_count = _ds_record_rewrite(text, a.output, name)
    text, _n, skipped = _ds_fntable_rewrite(text, a.output, name)
    for sym in sorted(set(skipped)):
        sys.stderr.write("dsaddr.py: %s: call through DS table %s not rewritten "
                         "(no array declaration in the file)\n" % (name, sym))
    return text


_NUM_DEFINE_RE = re.compile(r"(?m)^[ \t]*#[ \t]*define[ \t]+[A-Za-z_]\w*[ \t]+\(?\s*0[xX][0-9A-Fa-f]+[uUlL]*\s*\)?[ \t]*$")
_IOREG_DEFINE_RE = re.compile(
    r"(?m)^[ \t]*#[ \t]*define[ \t]+([A-Za-z_]\w*)[ \t]+"
    r"IOREG_ADDR\([ \t]*(0[xX][0-9A-Fa-f]+[uUlL]*)[ \t]*\)[ \t]*$")
_PREFIX_BEGIN = "/* tools/dsaddr.py: address constants of the included headers */\n"
_PREFIX_END = "/* tools/dsaddr.py: end of the included constants */\n"


def _header_defines(path, seen):
    """The `#define NAME 0x...` lines of the headers `path` includes with
    quotes, recursively (src/game/sdk_ioreg.h's REG_DISPCNT_ADDR), so a cast
    of such a name to a pointer (`(*(vu32 *)REG_DISPCNT_ADDR)`, in the unit
    or in sdk_ioreg_reg.h) is seen as the fixed address it is."""
    out = []
    base = os.path.dirname(os.path.abspath(path))
    for inc in _LOCAL_INCLUDE_RE.findall(_read(path)):
        hp = os.path.normpath(os.path.join(base, inc))
        if hp in seen or not os.path.isfile(hp):
            continue
        seen.add(hp)
        text = _IOREG_ADDR_RE.sub(r"\1", _read(hp))
        out.extend(m.group(0) for m in _NUM_DEFINE_RE.finditer(text))
        # Aletheia's pointer-sized address wrapper still denotes the same
        # DS register. Feed its numeric value to the address rewriter.
        out.extend("#define %s %s" % m.groups()
                   for m in _IOREG_DEFINE_RE.finditer(text))
        out.extend(_header_defines(hp, seen))
    return out


def _rewrite_with_defines(text, name, path):
    """rewrite(text) with the address constants of `path`'s headers known;
    the constants themselves are not part of the result."""
    defs = _header_defines(path, set())
    if not defs:
        return rewrite(text, name)[0]
    prefix = _PREFIX_BEGIN + "\n".join(defs) + "\n" + _PREFIX_END
    out, _, _ = rewrite(prefix + text, name)
    i = out.find(_PREFIX_BEGIN)
    j = out.find(_PREFIX_END)
    if i < 0 or j < i:
        return rewrite(text, name)[0]
    return out[:i] + out[j + len(_PREFIX_END):]


_LOCAL_INCLUDE_RE = re.compile(r'^[ \t]*#[ \t]*include[ \t]*"([^"]+)"', re.M)


def _header_text(hp):
    """The header at hp as its copy holds it (the fixed addresses rewritten),
    and whether that differs from the header."""
    own = _read(hp)
    text = _rewrite_with_defines(own, hp, hp)
    if hp.replace("\\", "/").endswith("/src/game/arm9/net_types.h"):
        # These are unused callback slots, not serialized byte padding.
        # Keep their slot count when the surrounding function pointers grow.
        text = _need(text, "u8    unusedSlots7To9[0x28 - 0x1C];",
                     "uptr  unusedSlots7To9[3];")
        text = _need(text, "u8    unusedSlots12To13[0x38 - 0x30];",
                     "uptr  unusedSlots12To13[2];")
        text = _need(text, "u8    wifiOnlySlots37To38[0x9C - 0x94];",
                     "uptr  wifiOnlySlots37To38[2];")
    if hp.replace("\\", "/").endswith("/src/game/arm9/card_common.h"):
        # Only the shared command is wire data. CARDiCommon's working
        # pointers remain pointer-sized on the host.
        text = _need_re(r"(typedef struct CARDiCommandArg\b.*?} CARDiCommandArg;)",
                        lambda m: m.group(0).replace("uptr src;", "u32 src;")
                                                 .replace("uptr dst;", "u32 dst;"),
                        text, flags=re.S)
    return text, text != own


_NEEDS_COPY = {}


def _needs_copy(hp, stack=None):
    """Whether the header at hp needs a copy in the copy tree: it holds a
    fixed address itself, or a header it includes needs one.  The answer
    depends on the header alone (cached), never on the order a unit's
    includes reach it: every dsaddr.py run then agrees on every copy, and
    no run removes a copy another needs (a unit reaching a header through
    an include already walked once took it for one without a copy)."""
    if hp in _NEEDS_COPY:
        return _NEEDS_COPY[hp]
    stack = set() if stack is None else stack
    if hp in stack:
        return False                    # an include cycle: decided further up
    stack.add(hp)
    need = _header_text(hp)[1]
    hdir = os.path.dirname(hp)
    for inc in _LOCAL_INCLUDE_RE.findall(_read(hp)):
        cp = os.path.normpath(os.path.join(hdir, inc))
        if os.path.isfile(cp) and _needs_copy(cp, stack):
            need = True
    stack.discard(hp)
    _NEEDS_COPY[hp] = need
    return need


def _rewrite_local_headers(src_path, out_path, seen):
    """Rewrite the quoted headers of a src/game unit that hold fixed DS
    addresses (nns_g3d_sbc_types.h's GXFIFO, `*(volatile u32 *)0x04000400`)
    to the copy's tree, at the path the include names relative to the copy.
    A quoted include looks in the including file's directory first, so the
    copy compiles against them and the hardware writes reach bw_ds_ptr;
    otherwise they land in plain memory and the 3D engine never sees them.
    A header on the way to one is copied too (_needs_copy).  Returns True
    when a header src_path includes has a copy."""
    src_dir = os.path.dirname(os.path.abspath(src_path))
    out_dir = os.path.dirname(os.path.abspath(out_path))
    wrote_any = False
    for inc in _LOCAL_INCLUDE_RE.findall(_read(src_path)):
        hp = os.path.normpath(os.path.join(src_dir, inc))
        if not os.path.isfile(hp):
            continue
        oh = os.path.normpath(os.path.join(out_dir, inc))
        need = _needs_copy(hp)
        wrote_any = wrote_any or need
        if hp in seen:
            continue
        seen.add(hp)
        _rewrite_local_headers(hp, oh, seen)    # its own copies first
        if need:
            # The copy's own quoted includes: one the copy tree holds now
            # resolves next to it; any other names the original by its full
            # path, which the copy's directory would not find
            # (sdk_ioreg_reg.h's "sdk_ioreg.h").
            text = _header_text(hp)[0]
            hdir, odir = os.path.dirname(hp), os.path.dirname(oh)

            def _abs(m):
                cp = os.path.normpath(os.path.join(hdir, m.group(1)))
                if os.path.isfile(cp) and _needs_copy(cp):
                    return m.group(0)
                full = cp.replace("\\", "/")
                return m.group(0).replace('"%s"' % m.group(1), '"%s"' % full)
            text = _LOCAL_INCLUDE_RE.sub(_abs, text)
            _write_atomic(oh, text)
        elif os.path.isfile(oh) and os.path.normcase(oh) != os.path.normcase(hp):
            # A copy an earlier aletheia revision needed (the header held an
            # address then, ov102/irc_screen_types.h): it would shadow the
            # header the unit includes now.
            try:
                os.remove(oh)
            except OSError:
                pass
    return wrote_any


def _write_atomic(path, text):
    """_write for a file several dsaddr.py runs may produce at once."""
    data = text.encode("latin-1")
    try:
        with open(path, "rb") as f:
            if f.read() == data:
                return
    except OSError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "wb") as f:
        f.write(data)
    # On Windows the replace fails while another run has the file open (it
    # is reading it, or replacing it with the same bytes): wait and retry,
    # and stop once the file holds these bytes.
    for attempt in range(50):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            try:
                with open(path, "rb") as f:
                    if f.read() == data:
                        os.remove(tmp)
                        return
            except OSError:
                pass
            time.sleep(0.05 * (attempt + 1) if attempt < 10 else 0.5)
    os.replace(tmp, path)


if __name__ == "__main__":
    sys.exit(main())
