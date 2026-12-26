#!/usr/bin/env python3
"""Shrink the exported model: 4-bit weights in the acoustic decoder, 8-bit in the other large layers, 16-bit in what is left.

    uv run --no-project --with onnx --with numpy python scripts/kecilkan_model.py export/model.onnx export/model-q4.onnx

Only the stored weights change. ONNX Runtime still computes in 32-bit. The other parts stay at 8 bits because 4 bits there
lowered the UTMOS of the voices.
"""
import argparse
from pathlib import Path

import numpy as np
import onnx
from onnx import helper, numpy_helper

BESAR = 4096         # smaller tensors are kept as they are
BLOK = 32            # weights that share one 4-bit scale


def empat_bit(w):
    """Values and scales as MatMulNBits stores them, with the scale of every block chosen for the least squared error."""
    masuk, keluar = w.shape
    x = np.pad(w, ((0, -masuk % BLOK), (0, 0))).T.reshape(keluar, -1, BLOK).astype(np.float32)
    puncak = np.take_along_axis(x, np.abs(x).argmax(-1, keepdims=True), -1)
    awal = np.where(puncak == 0, 1e-9, puncak / -8)
    galat = np.full(awal.shape, np.inf)
    nilai, skala = np.zeros_like(x), awal
    for faktor in np.linspace(0.6, 1.05, 19):
        s = awal * faktor
        q = np.clip(np.round(x / s), -8, 7)
        g = ((q * s - x) ** 2).sum(-1, keepdims=True)
        baik = g < galat
        galat, nilai, skala = np.where(baik, g, galat), np.where(baik, q, nilai), np.where(baik, s, skala)
    u = (nilai + 8).astype(np.uint8)
    return u[..., ::2] | (u[..., 1::2] << 4), skala.ravel().astype(np.float16)


def delapan_bit(w, sumbu):
    lain = tuple(i for i in range(w.ndim) if i != sumbu)
    skala = np.maximum(np.abs(w).max(axis=lain, keepdims=True), 1e-12) / 127
    return np.clip(np.round(w / skala), -127, 127).astype(np.int8), skala.astype(np.float32)


def kecilkan(model):
    graf = model.graph
    for simpul in graf.node:
        simpul.doc_string = ""
    graf.doc_string = model.doc_string = ""
    del graf.value_info[:]
    pemakai = {nama: simpul for simpul in graf.node for nama in simpul.input}
    tensor, kembali16, kembali8, ganti = [], [], [], {}
    for t in graf.initializer:
        if t.data_type != onnx.TensorProto.FLOAT or np.prod(t.dims) < BESAR:
            tensor.append(t)
            continue
        w, simpul = numpy_helper.to_array(t), pemakai[t.name]
        if simpul.op_type == "MatMul" and simpul.name.startswith("/acoustic"):
            nilai, skala = empat_bit(w)
            tensor += [numpy_helper.from_array(nilai, t.name + "_4"), numpy_helper.from_array(skala, t.name + "_s16")]
            kembali8.append(helper.make_node("Cast", [t.name + "_s16"], [t.name + "_s"], to=onnx.TensorProto.FLOAT))
            ganti[simpul.name] = helper.make_node(
                "MatMulNBits", [simpul.input[0], t.name + "_4", t.name + "_s"], list(simpul.output), name=simpul.name,
                domain="com.microsoft", K=w.shape[0], N=w.shape[1], bits=4, block_size=BLOK)
        elif simpul.op_type in ("MatMul", "Conv"):
            nilai, skala = delapan_bit(w, 0 if simpul.op_type == "Conv" else 1)
            tensor += [numpy_helper.from_array(nilai, t.name + "_8"), numpy_helper.from_array(skala, t.name + "_s")]
            kembali8 += [helper.make_node("Cast", [t.name + "_8"], [t.name + "_f"], to=onnx.TensorProto.FLOAT),
                         helper.make_node("Mul", [t.name + "_f", t.name + "_s"], [t.name])]
        else:
            tensor.append(numpy_helper.from_array(w.astype(np.float16), t.name + "_fp16"))
            kembali16.append(helper.make_node("Cast", [t.name + "_fp16"], [t.name], to=onnx.TensorProto.FLOAT, name=t.name + "_to_fp32"))
    simpul = kembali16 + kembali8 + [ganti.get(s.name, s) for s in graf.node]
    del graf.initializer[:], graf.node[:]
    graf.initializer.extend(tensor)
    graf.node.extend(simpul)
    model.opset_import.append(helper.make_opsetid("com.microsoft", 1))
    return model


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("asal", type=Path)
    p.add_argument("keluar", type=Path)
    a = p.parse_args()
    onnx.save(kecilkan(onnx.load(a.asal)), a.keluar)
    print(f"{a.asal.stat().st_size / 1e6:.1f} MB menjadi {a.keluar.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
