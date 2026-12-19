import os
import sys
from math import gcd, isqrt

# Primes below 1000, sieved once at start-up (bytearray slice tricks keep
# this in C and it costs well under a millisecond).
def _primes_below(limit):
    sieve = bytearray(b"\x01") * limit
    sieve[0:2] = b"\x00\x00"
    for i in range(2, isqrt(limit) + 1):
        if sieve[i]:
            sieve[i * i :: i] = b"\x00" * ((limit - 1 - i * i) // i + 1)
    return [i for i in range(limit) if sieve[i]]

_SMALL = _primes_below(1000)
# Primorial of the small primes: one C-level gcd against this tells us
# whether a number has any prime factor below 1000 at all, which is far
# cheaper than 168 Python-level trial divisions for large primes and
# hard semiprimes (the common expensive cases).
_PRIMORIAL = 1
for _p in _SMALL:
    _PRIMORIAL *= _p

# Deterministic Miller-Rabin bases.  Weak small-base sets are fooled by
# the strong pseudoprimes in the tests, so every set used here is proven
# for its range: (2, 7, 61) decides n < 4,759,123,141; (2, 3, 5, 7, 11)
# decides n < 2,152,302,898,747 (the smallest strong pseudoprime to those
# bases); Jim Sinclair's seven bases decide every n < 2**64.  Smaller
# numbers therefore pay for fewer modular exponentiations.
_BASES_BIG = (2, 325, 9375, 28178, 450775, 9780504, 1795265022)
_prime_cache = {}


def _is_prime(n):
    # Caller guarantees n is odd, > 1000, and coprime to all primes < 1000.
    cached = _prime_cache.get(n)
    if cached is not None:
        return cached
    if n < 4759123141:
        bases = (2, 7, 61)
    elif n < 2152302898747:
        bases = (2, 3, 5, 7, 11)
    else:
        bases = _BASES_BIG
    d = n - 1
    s = (d & -d).bit_length() - 1
    d >>= s
    result = True
    for a in bases:
        a %= n
        if a == 0:
            continue
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = (x * x) % n
            if x == n - 1:
                break
        else:
            result = False
            break
    _prime_cache[n] = result
    return result


def _pollard_brent(n):
    """Return a non-trivial factor of composite n (no small factors)."""
    if n % 2 == 0:
        return 2
    c = 1
    while True:
        y = 2
        r = 1
        q = 1
        g = 1
        x = ys = 0
        while g == 1:
            x = y
            for _ in range(r):
                y = (y * y + c) % n
            k = 0
            while k < r and g == 1:
                ys = y
                m = r - k
                if m > 128:
                    m = 128
                for _ in range(m):
                    y = (y * y + c) % n
                    q = q * (x - y) % n
                g = gcd(q, n)
                k += m
            r <<= 1
        if g == n:
            # Batch overshot: replay the last block one step at a time.
            g = 1
            while g == 1:
                ys = (ys * ys + c) % n
                g = gcd(x - ys, n)
            if g == n:
                # This polynomial/start pair closes without a factor
                # (the tests include such numbers): try the next c.
                c += 1
                continue
        return g


def _factor_into(n, out):
    """Add prime factors of n (with multiplicity) to dict out."""
    stack = [n]
    while stack:
        m = stack.pop()
        if m == 1:
            continue
        # Strip small prime factors.  g is the product of the distinct
        # primes below 1000 that divide m (squarefree, and usually tiny),
        # so factor g itself to learn exactly which primes to strip:
        # a number like 2 * (large prime) then costs one small step
        # instead of trial-dividing the large leftover by all 168 primes.
        g = gcd(m, _PRIMORIAL)
        while g > 1:
            for p in _SMALL:
                if p * p > g:
                    p = g  # g itself is prime (and below 1000)
                    break
                if g % p == 0:
                    break
            e = 0
            while m % p == 0:
                m //= p
                e += 1
            out[p] = out.get(p, 0) + e
            g //= p
            if m == 1:
                break
        if m == 1:
            continue
        # Perfect square fast path: factor the root once, double exponents.
        r = isqrt(m)
        if r * r == m:
            sub = {}
            _factor_into(r, sub)
            for p, e in sub.items():
                out[p] = out.get(p, 0) + 2 * e
            continue
        if _is_prime(m):
            out[m] = out.get(m, 0) + 1
            continue
        d = _pollard_brent(m)
        stack.append(d)
        stack.append(m // d)


def sigma(x):
    if x == 1:
        return 1
    factors = {}
    _factor_into(x, factors)
    result = 1
    for p, e in factors.items():
        # (p**(e+1) - 1) // (p - 1), exact big ints throughout.
        result *= (pow(p, e + 1) - 1) // (p - 1)
    return result


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    name = None
    try:
        for entry in os.listdir(in_dir):
            if entry.endswith(".in"):
                name = entry
                break
    except OSError:
        name = None
    if name is None:
        data = sys.stdin.buffer.read()
        out = None
    else:
        with open(os.path.join(in_dir, name), "rb") as fh:
            data = fh.read()
        out = os.path.join(out_dir, name[:-3] + ".out")
    nums = list(map(int, data.split()))
    if not nums:
        return
    cache = {}
    lines = []
    for x in nums[1 : 1 + nums[0]]:
        v = cache.get(x)
        if v is None:
            v = sigma(x)
            cache[x] = v
        lines.append(str(v))
    text = "\n".join(lines) + "\n"
    if out is None:
        sys.stdout.write(text)
    else:
        os.makedirs(out_dir, exist_ok=True)
        with open(out, "w") as fh:
            fh.write(text)


if __name__ == "__main__":
    main()
