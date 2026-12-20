"""AES-128-CBC helpers for Dark Souls III SL2 saves.

Uses Windows bcrypt.dll when available. Falls back to a compact pure-Python
implementation so the tool stays dependency-free.
"""

from __future__ import annotations

import ctypes
from ctypes import byref, c_ulong, c_void_p, create_string_buffer
import sys

DS3_SAVE_KEY = bytes.fromhex("FD464D695E69A39A10E319A7ACE8B7FA")
AES_BLOCK = 16


class CryptoError(RuntimeError):
    """Raised when save decryption fails."""


_SBOX = (
    0x63, 0x7C, 0x77, 0x7B, 0xF2, 0x6B, 0x6F, 0xC5, 0x30, 0x01, 0x67, 0x2B, 0xFE, 0xD7, 0xAB, 0x76,
    0xCA, 0x82, 0xC9, 0x7D, 0xFA, 0x59, 0x47, 0xF0, 0xAD, 0xD4, 0xA2, 0xAF, 0x9C, 0xA4, 0x72, 0xC0,
    0xB7, 0xFD, 0x93, 0x26, 0x36, 0x3F, 0xF7, 0xCC, 0x34, 0xA5, 0xE5, 0xF1, 0x71, 0xD8, 0x31, 0x15,
    0x04, 0xC7, 0x23, 0xC3, 0x18, 0x96, 0x05, 0x9A, 0x07, 0x12, 0x80, 0xE2, 0xEB, 0x27, 0xB2, 0x75,
    0x09, 0x83, 0x2C, 0x1A, 0x1B, 0x6E, 0x5A, 0xA0, 0x52, 0x3B, 0xD6, 0xB3, 0x29, 0xE3, 0x2F, 0x84,
    0x53, 0xD1, 0x00, 0xED, 0x20, 0xFC, 0xB1, 0x5B, 0x6A, 0xCB, 0xBE, 0x39, 0x4A, 0x4C, 0x58, 0xCF,
    0xD0, 0xEF, 0xAA, 0xFB, 0x43, 0x4D, 0x33, 0x85, 0x45, 0xF9, 0x02, 0x7F, 0x50, 0x3C, 0x9F, 0xA8,
    0x51, 0xA3, 0x40, 0x8F, 0x92, 0x9D, 0x38, 0xF5, 0xBC, 0xB6, 0xDA, 0x21, 0x10, 0xFF, 0xF3, 0xD2,
    0xCD, 0x0C, 0x13, 0xEC, 0x5F, 0x97, 0x44, 0x17, 0xC4, 0xA7, 0x7E, 0x3D, 0x64, 0x5D, 0x19, 0x73,
    0x60, 0x81, 0x4F, 0xDC, 0x22, 0x2A, 0x90, 0x88, 0x46, 0xEE, 0xB8, 0x14, 0xDE, 0x5E, 0x0B, 0xDB,
    0xE0, 0x32, 0x3A, 0x0A, 0x49, 0x06, 0x24, 0x5C, 0xC2, 0xD3, 0xAC, 0x62, 0x91, 0x95, 0xE4, 0x79,
    0xE7, 0xC8, 0x37, 0x6D, 0x8D, 0xD5, 0x4E, 0xA9, 0x6C, 0x56, 0xF4, 0xEA, 0x65, 0x7A, 0xAE, 0x08,
    0xBA, 0x78, 0x25, 0x2E, 0x1C, 0xA6, 0xB4, 0xC6, 0xE8, 0xDD, 0x74, 0x1F, 0x4B, 0xBD, 0x8B, 0x8A,
    0x70, 0x3E, 0xB5, 0x66, 0x48, 0x03, 0xF6, 0x0E, 0x61, 0x35, 0x57, 0xB9, 0x86, 0xC1, 0x1D, 0x9E,
    0xE1, 0xF8, 0x98, 0x11, 0x69, 0xD9, 0x8E, 0x94, 0x9B, 0x1E, 0x87, 0xE9, 0xCE, 0x55, 0x28, 0xDF,
    0x8C, 0xA1, 0x89, 0x0D, 0xBF, 0xE6, 0x42, 0x68, 0x41, 0x99, 0x2D, 0x0F, 0xB0, 0x54, 0xBB, 0x16,
)
_INV_SBOX = tuple(_SBOX.index(i) for i in range(256))
_RCON = (0x00, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36)


def _xtime(a: int) -> int:
    return ((a << 1) ^ 0x1B) & 0xFF if (a & 0x80) else (a << 1)


def _expand_key_128(key: bytes) -> list[bytes]:
    if len(key) != 16:
        raise CryptoError("AES-128 key must be 16 bytes")
    w = [list(key[i : i + 4]) for i in range(0, 16, 4)]
    for i in range(4, 44):
        temp = list(w[i - 1])
        if i % 4 == 0:
            temp = [_SBOX[temp[1]] ^ _RCON[i // 4], _SBOX[temp[2]], _SBOX[temp[3]], _SBOX[temp[0]]]
        w.append([w[i - 4][j] ^ temp[j] for j in range(4)])
    return [bytes(b for word in w[r * 4 : r * 4 + 4] for b in word) for r in range(11)]


def _add_round_key(state: list[int], rk: bytes) -> None:
    for i in range(16):
        state[i] ^= rk[i]


def _inv_shift_rows(s: list[int]) -> None:
    s[1], s[5], s[9], s[13] = s[13], s[1], s[5], s[9]
    s[2], s[6], s[10], s[14] = s[10], s[14], s[2], s[6]
    s[3], s[7], s[11], s[15] = s[7], s[11], s[15], s[3]


def _inv_sub_bytes(s: list[int]) -> None:
    for i in range(16):
        s[i] = _INV_SBOX[s[i]]


def _gmul(a: int, b: int) -> int:
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        a = _xtime(a)
        b >>= 1
    return p


def _inv_mix_columns(s: list[int]) -> None:
    for c in range(4):
        i = c * 4
        a, b, d, e = s[i], s[i + 1], s[i + 2], s[i + 3]
        s[i] = _gmul(a, 0x0E) ^ _gmul(b, 0x0B) ^ _gmul(d, 0x0D) ^ _gmul(e, 0x09)
        s[i + 1] = _gmul(a, 0x09) ^ _gmul(b, 0x0E) ^ _gmul(d, 0x0B) ^ _gmul(e, 0x0D)
        s[i + 2] = _gmul(a, 0x0D) ^ _gmul(b, 0x09) ^ _gmul(d, 0x0E) ^ _gmul(e, 0x0B)
        s[i + 3] = _gmul(a, 0x0B) ^ _gmul(b, 0x0D) ^ _gmul(d, 0x09) ^ _gmul(e, 0x0E)


def _decrypt_block(block: bytes, round_keys: list[bytes]) -> bytes:
    state = list(block)
    _add_round_key(state, round_keys[10])
    for r in range(9, 0, -1):
        _inv_shift_rows(state)
        _inv_sub_bytes(state)
        _add_round_key(state, round_keys[r])
        _inv_mix_columns(state)
    _inv_shift_rows(state)
    _inv_sub_bytes(state)
    _add_round_key(state, round_keys[0])
    return bytes(state)


def aes128_cbc_decrypt_pure(key: bytes, iv: bytes, ciphertext: bytes) -> bytes:
    if len(iv) != AES_BLOCK:
        raise CryptoError("IV must be 16 bytes")
    if len(ciphertext) % AES_BLOCK != 0:
        raise CryptoError("Ciphertext length must be a multiple of 16")
    rks = _expand_key_128(key)
    out = bytearray(len(ciphertext))
    prev = iv
    for i in range(0, len(ciphertext), AES_BLOCK):
        block = ciphertext[i : i + AES_BLOCK]
        pt = _decrypt_block(block, rks)
        out[i : i + AES_BLOCK] = bytes(a ^ b for a, b in zip(pt, prev))
        prev = block
    return bytes(out)


def _windows_bcrypt_decrypt(key: bytes, iv: bytes, data: bytes) -> bytes:
    bcrypt = ctypes.WinDLL("bcrypt.dll")
    h_alg = c_void_p()
    h_key = c_void_p()
    status = bcrypt.BCryptOpenAlgorithmProvider(byref(h_alg), ctypes.c_wchar_p("AES"), None, c_ulong(0))
    if status != 0:
        raise CryptoError(f"BCryptOpenAlgorithmProvider failed: 0x{status & 0xFFFFFFFF:08X}")
    try:
        mode = ctypes.create_unicode_buffer("ChainingModeCBC")
        status = bcrypt.BCryptSetProperty(
            h_alg, ctypes.c_wchar_p("ChainingMode"), mode, c_ulong(ctypes.sizeof(mode)), c_ulong(0)
        )
        if status != 0:
            raise CryptoError("BCryptSetProperty(ChainingModeCBC) failed")
        obj_len = c_ulong()
        cb = c_ulong()
        status = bcrypt.BCryptGetProperty(
            h_alg, ctypes.c_wchar_p("ObjectLength"), byref(obj_len), c_ulong(ctypes.sizeof(obj_len)), byref(cb), c_ulong(0)
        )
        if status != 0:
            raise CryptoError("BCryptGetProperty(ObjectLength) failed")
        key_obj = create_string_buffer(obj_len.value)
        key_buf = create_string_buffer(key, len(key))
        status = bcrypt.BCryptGenerateSymmetricKey(
            h_alg, byref(h_key), key_obj, obj_len, key_buf, c_ulong(len(key)), c_ulong(0)
        )
        if status != 0:
            raise CryptoError("BCryptGenerateSymmetricKey failed")
        try:
            iv_buf = create_string_buffer(iv, AES_BLOCK)
            in_buf = create_string_buffer(data, len(data))
            out_buf = create_string_buffer(len(data))
            out_len = c_ulong()
            status = bcrypt.BCryptDecrypt(
                h_key, in_buf, c_ulong(len(data)), None, iv_buf, c_ulong(AES_BLOCK),
                out_buf, c_ulong(len(data)), byref(out_len), c_ulong(0),
            )
            if status != 0:
                raise CryptoError(f"BCryptDecrypt failed: 0x{status & 0xFFFFFFFF:08X}")
            return out_buf.raw[: out_len.value]
        finally:
            bcrypt.BCryptDestroyKey(h_key)
    finally:
        bcrypt.BCryptCloseAlgorithmProvider(h_alg, c_ulong(0))


def aes128_cbc_decrypt(key: bytes, iv: bytes, ciphertext: bytes) -> bytes:
    if sys.platform == "win32":
        try:
            return _windows_bcrypt_decrypt(key, iv, ciphertext)
        except OSError:
            pass
    return aes128_cbc_decrypt_pure(key, iv, ciphertext)
