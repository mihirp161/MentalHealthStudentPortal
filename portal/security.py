"""Password hashing and the small helpers around sessions.

On a normal Python the standard library's PBKDF2 does the work. Inside the browser build of Python there is no
OpenSSL, so `hashlib.pbkdf2_hmac` does not exist and a slower pure Python version takes over. The stored value
carries its own iteration count, so a hash made by one can be checked by the other.
"""
import hashlib
import hmac
import secrets

DEFAULT_ITERATIONS = 600_000        # OWASP's 2023 guidance for PBKDF2 with HMAC-SHA256


def _pbkdf2(password, salt, iterations):
    if hasattr(hashlib, "pbkdf2_hmac"):
        return hashlib.pbkdf2_hmac("sha256", password, salt, iterations, 32)
    prf = hmac.new(password, digestmod=hashlib.sha256)
    h = prf.copy()
    h.update(salt + b"\x00\x00\x00\x01")
    u = h.digest()
    acc = int.from_bytes(u, "big")
    for _ in range(iterations - 1):
        h = prf.copy()
        h.update(u)
        u = h.digest()
        acc ^= int.from_bytes(u, "big")
    return acc.to_bytes(32, "big")


def hash_password(password, iterations=DEFAULT_ITERATIONS):
    salt = secrets.token_bytes(16)
    digest = _pbkdf2(password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password, stored):
    try:
        scheme, iterations, salt, digest = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        candidate = _pbkdf2(password.encode(), bytes.fromhex(salt), int(iterations))
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(candidate.hex(), digest)


def new_token():
    return secrets.token_urlsafe(24)


# Short, common words that are hard to mishear on a phone line. Two of them make a call-back code.
CODE_WORDS = """amber apple arrow aspen badge banjo basil beacon birch bison bloom brook cabin cactus candle canoe
cedar cello cherry clover comet copper coral cotton crane daisy delta dune ember falcon fern fiddle flint forest
garden ginger glacier harbor hazel heron honey island ivory jasmine kettle lantern lemon lily lotus maple meadow
mango marble meteor mint nectar oak ocean olive orchard otter panda pebble pepper pine planet plum pond poppy prairie
quartz rabbit raven river robin saddle sage salmon sparrow spruce summit sunset thistle tiger tulip valley velvet
violet walnut willow window winter zebra""".split()


def callback_code():
    """Two words that a counselor says at the start of a call, so the student knows the call is real."""
    first = secrets.choice(CODE_WORDS)
    second = secrets.choice([w for w in CODE_WORDS if w != first])
    return first + " " + second
