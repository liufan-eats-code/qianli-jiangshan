#!/usr/bin/env python3
"""色场索引字节流的压缩编解码：BWT → MTF → (零游程/非零符号) 双流 → raw deflate。

编码在构建期（python）做，解码在浏览器里用 scInflate + 这几步的 JS 版做。
选它的原因（R9 实测，256 色 / 4096×1462 索引图，5.99 MB）：
  raw deflate(索引)                    2.90 MB
  deflate(paeth 残差, huffman)         2.51 MB
  bz2(索引)                            2.05 MB
  BWT+MTF+双流+deflate（本文件）        1.92 MB
"""
import zlib
import numpy as np
import pydivsufsort


def _suffix_array(data: bytes) -> np.ndarray:
    return pydivsufsort.divsufsort(data)


def bwt_encode(data: bytes):
    """循环 BWT：L[i] = a[(sa[i]-1) mod n]，返回 (L, primary)。"""
    a = np.frombuffer(data, dtype=np.uint8)
    n = len(a)
    # 循环 BWT：对 s+s 求后缀数组，取起点 < n 的那些即得「循环移位」的字典序
    sa = _suffix_array(data + data)
    rot = sa[sa < n].astype(np.int64)
    L = np.empty(n, dtype=np.uint8)
    L[:] = a[(rot - 1) % n]
    primary = int(np.nonzero(rot == 0)[0][0])
    return L.tobytes(), primary


def bwt_decode(L: bytes, primary: int) -> bytes:
    """逆 BWT（LF 映射）。JS 版同名逻辑见 scene.src.js 的 scInvBWT。"""
    b = np.frombuffer(L, dtype=np.uint8)
    n = len(b)
    order = np.argsort(b, kind="stable").astype(np.int64)
    LF = np.empty(n, dtype=np.int64)
    LF[order] = np.arange(n, dtype=np.int64)   # LF[i] = C[L[i]] + Occ(L[i], i)（稳定排序的秩）
    out = np.empty(n, dtype=np.uint8)
    j = primary
    for i in range(n - 1, -1, -1):
        out[i] = b[j]
        j = LF[j]
    return out.tobytes()


def mtf_encode(data: bytes) -> bytes:
    a = np.frombuffer(data, dtype=np.uint8)
    tbl = list(range(256))
    out = bytearray(len(a))
    for i, ch in enumerate(a.tolist()):
        j = tbl.index(ch)
        out[i] = j
        if j:
            tbl.pop(j)
            tbl.insert(0, ch)
    return bytes(out)


def mtf_decode(data):
    tbl = list(range(256))
    out = bytearray(len(data))
    for i, j in enumerate(data):
        ch = tbl[j]
        out[i] = ch
        if j:
            tbl.pop(j)
            tbl.insert(0, ch)
    return bytes(out)


def split_runs(m: bytes):
    """MTF 流 → 记号流 tok（0 = 后面跟一段零游程；1..255 = 非零符号本身）+ 游程长度流 runs。"""
    tok = bytearray()
    runs = bytearray()
    run = 0
    for v in m:
        if v == 0:
            run += 1
            continue
        if run:
            tok.append(0)
            while run >= 255:
                runs.append(255)
                run -= 255
            runs.append(run)
            run = 0
        tok.append(v)
    if run:
        tok.append(0)
        while run >= 255:
            runs.append(255)
            run -= 255
        runs.append(run)
    return bytes(tok), bytes(runs)


def join_runs(tok: bytes, runs: bytes, n: int) -> bytes:
    out = bytearray()
    ti = ri = 0
    ln = len(tok)
    while len(out) < n and ti < ln:
        t = tok[ti]; ti += 1
        if t == 0:
            r = 0
            while True:
                g = runs[ri]; ri += 1
                r += g
                if g != 255:
                    break
            out.extend(bytes(r))
        else:
            out.append(t)
    return bytes(out)


def deflate(data: bytes) -> bytes:
    c = zlib.compressobj(9, zlib.DEFLATED, -15, 9, zlib.Z_DEFAULT_STRATEGY)
    return c.compress(data) + c.flush()


def inflate(data: bytes) -> bytes:
    return zlib.decompressobj(-15).decompress(data)


def encode(idx: np.ndarray):
    """idx: (H,W) uint8 → (gz, gs, primary)"""
    raw = idx.tobytes()
    L, primary = bwt_encode(raw)
    m = mtf_encode(L)
    gaps, syms = split_runs(m)
    return deflate(gaps), deflate(syms), primary


def decode(gz, gs, primary, n) -> bytes:
    gaps = inflate(gz)
    syms = inflate(gs)
    m = join_runs(gaps, syms, n)
    return bwt_decode(mtf_decode(m), primary)


def deflate_huff(data: bytes) -> bytes:
    """Huffman-only 的 raw deflate（MTF 输出最优：实测 2.13MB vs dynamic 2.37MB）。"""
    c = zlib.compressobj(9, zlib.DEFLATED, -15, 9, zlib.Z_HUFFMAN_ONLY)
    return c.compress(data) + c.flush()


def encode_blocks(idx: np.ndarray, nb: int = 4) -> bytes:
    """分块 BWT（每块自带 primary），返回二进制容器：{len:u32, primary:u32, deflate...}×nb。

    分块是为了浏览器里逆 BWT 的 T 表能塞进缓存（4×1.5M×4B=6MB/块，整块 24MB）。
    代价很小：整块 2131805 B → 4 块 2143813 B（+0.6%）。
    """
    raw = idx.tobytes()
    n = len(raw)
    bs = (n + nb - 1) // nb
    body = bytearray()
    for k in range(nb):
        blk = raw[k * bs:(k + 1) * bs]
        if not blk:
            break
        L, primary = bwt_encode(blk)
        z = deflate_huff(mtf_encode(L))
        body += len(z).to_bytes(4, "little") + primary.to_bytes(4, "little") + z
    return bytes(body)
