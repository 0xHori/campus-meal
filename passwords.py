"""Both implementations use the standard PHC Argon2id string format."""
try:
    from argon2 import PasswordHasher
    from argon2.exceptions import VerificationError, InvalidHashError
    ph = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=1)
    encode = ph.hash
    def verify(encoded, password):
        try:
            return ph.verify(encoded, password)
        except (VerificationError,InvalidHashError):
            return False
except ImportError:
    import ctypes as c
    from ctypes.util import find_library
    path = find_library('sodium')
    if not path:
        raise RuntimeError('Install argon2-cffi or libsodium')
    lib = c.CDLL(path)
    if lib.sodium_init()<0:
        raise RuntimeError('libsodium init failed')
    def encode(password):
        buf = c.create_string_buffer(128)
        raw = password.encode()
        if lib.crypto_pwhash_str_alg(buf,raw,c.c_ulonglong(len(raw)),c.c_ulonglong(3),c.c_size_t(67108864),2):
            raise RuntimeError('Argon2id failed')
        return buf.value.decode()
    def verify(encoded,password):
        raw=password.encode()
        return lib.crypto_pwhash_str_verify(encoded.encode(),raw,c.c_ulonglong(len(raw)))==0
