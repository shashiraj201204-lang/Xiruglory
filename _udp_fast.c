#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <string.h>
#include <math.h>

static const uint8_t CRC7_TABLE[256] = {
    0, 9, 18, 27, 36, 45, 54, 63, 72, 65, 90, 83, 108, 101, 126, 119,
    25, 16, 11, 2, 61, 52, 47, 38, 81, 88, 67, 74, 117, 124, 103, 110,
    50, 59, 32, 41, 22, 31, 4, 13, 122, 115, 104, 97, 94, 87, 76, 69,
    43, 34, 57, 48, 15, 6, 29, 20, 99, 106, 113, 120, 71, 78, 85, 92,
    100, 109, 118, 127, 64, 73, 82, 91, 44, 37, 62, 55, 8, 1, 26, 19,
    125, 116, 111, 102, 89, 80, 75, 66, 53, 60, 39, 46, 17, 24, 3, 10,
    86, 95, 68, 77, 114, 123, 96, 105, 30, 23, 12, 5, 58, 51, 40, 33,
    79, 70, 93, 84, 107, 98, 121, 112, 7, 14, 21, 28, 35, 42, 49, 56,
    65, 72, 83, 90, 101, 108, 119, 126, 9, 0, 27, 18, 45, 36, 63, 54,
    88, 81, 74, 67, 124, 117, 110, 103, 16, 25, 2, 11, 52, 61, 38, 47,
    115, 122, 97, 104, 87, 94, 69, 76, 59, 50, 41, 32, 31, 22, 13, 4,
    106, 99, 120, 113, 78, 71, 92, 85, 34, 43, 48, 57, 6, 15, 20, 29,
    37, 44, 55, 62, 1, 8, 19, 26, 109, 100, 127, 118, 73, 64, 91, 82,
    60, 53, 46, 39, 24, 17, 10, 3, 116, 125, 102, 111, 80, 89, 66, 75,
    23, 30, 5, 12, 51, 58, 33, 40, 95, 86, 77, 68, 123, 114, 105, 96,
    14, 7, 28, 21, 42, 35, 56, 49, 70, 79, 84, 93, 98, 107, 112, 121
};

static inline uint8_t c_crc7(uint8_t c, const uint8_t *buf, Py_ssize_t len) {
    c &= 127;
    for (Py_ssize_t i = 0; i < len; i++) {
        c = CRC7_TABLE[((c << 1) ^ buf[i]) & 255];
    }
    return c & 127;
}

static inline uint32_t read_u32_le(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static inline void write_u32_le(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 255);
    p[1] = (uint8_t)((v >> 8) & 255);
    p[2] = (uint8_t)((v >> 16) & 255);
    p[3] = (uint8_t)((v >> 24) & 255);
}

static inline Py_ssize_t write_uleb(uint8_t *out, uint64_t n) {
    Py_ssize_t i = 0;
    for (;;) {
        uint8_t b = (uint8_t)(n & 127ULL);
        n >>= 7;
        if (n) {
            out[i++] = b | 128;
        } else {
            out[i++] = b;
            break;
        }
    }
    return i;
}

static inline Py_ssize_t write_zigzag(uint8_t *out, int64_t v) {
    uint64_t zz = ((uint64_t)v << 1) ^ (v < 0 ? ~0ULL : 0ULL);
    return write_uleb(out, zz);
}

static PyObject *py_crc7_buff(PyObject *self, PyObject *args) {
    long crc_in;
    Py_buffer view;
    if (!PyArg_ParseTuple(args, "ly*", &crc_in, &view)) {
        return NULL;
    }
    uint8_t res = c_crc7((uint8_t)(crc_in & 127), (const uint8_t *)view.buf, view.len);
    PyBuffer_Release(&view);
    return PyLong_FromUnsignedLong(res);
}

static PyObject *py_tea_cbc_encrypt(PyObject *self, PyObject *args) {
    Py_buffer padded, key;
    if (!PyArg_ParseTuple(args, "y*y*", &padded, &key)) {
        return NULL;
    }
    if (key.len < 16 || (padded.len % 8) != 0) {
        PyBuffer_Release(&padded);
        PyBuffer_Release(&key);
        PyErr_SetString(PyExc_ValueError, "Invalid TEA buffer/key length");
        return NULL;
    }
    const uint8_t *kb = (const uint8_t *)key.buf;
    uint32_t k0 = read_u32_le(kb);
    uint32_t k1 = read_u32_le(kb + 4);
    uint32_t k2 = read_u32_le(kb + 8);
    uint32_t k3 = read_u32_le(kb + 12);

    PyObject *out_obj = PyBytes_FromStringAndSize(NULL, padded.len);
    if (!out_obj) {
        PyBuffer_Release(&padded);
        PyBuffer_Release(&key);
        return NULL;
    }
    const uint8_t *in_b = (const uint8_t *)padded.buf;
    uint8_t *out_b = (uint8_t *)PyBytes_AS_STRING(out_obj);

    uint32_t pc0 = 0, pc1 = 0, pi0 = 0, pi1 = 0;
    const uint32_t delta = 2654435769U;
    for (Py_ssize_t i = 0; i < padded.len; i += 8) {
        uint32_t p0 = read_u32_le(in_b + i);
        uint32_t p1 = read_u32_le(in_b + i + 4);
        uint32_t x0 = p0 ^ pc0;
        uint32_t x1 = p1 ^ pc1;
        uint32_t v0 = x0, v1 = x1, s = 0;
        for (int r = 0; r < 16; r++) {
            s += delta;
            v0 += (((v1 << 4) + k0) ^ (v1 + s) ^ ((v1 >> 5) + k1));
            v1 += (((v0 << 4) + k2) ^ (v0 + s) ^ ((v0 >> 5) + k3));
        }
        uint32_t o0 = v0 ^ pi0;
        uint32_t o1 = v1 ^ pi1;
        write_u32_le(out_b + i, o0);
        write_u32_le(out_b + i + 4, o1);
        pc0 = o0; pc1 = o1;
        pi0 = x0; pi1 = x1;
    }
    PyBuffer_Release(&padded);
    PyBuffer_Release(&key);
    return out_obj;
}

static PyObject *py_tea_cbc_decrypt(PyObject *self, PyObject *args) {
    Py_buffer body, key;
    if (!PyArg_ParseTuple(args, "y*y*", &body, &key)) {
        return NULL;
    }
    if (key.len < 16 || (body.len % 8) != 0) {
        PyBuffer_Release(&body);
        PyBuffer_Release(&key);
        PyErr_SetString(PyExc_ValueError, "Invalid TEA buffer/key length");
        return NULL;
    }
    const uint8_t *kb = (const uint8_t *)key.buf;
    uint32_t k0 = read_u32_le(kb);
    uint32_t k1 = read_u32_le(kb + 4);
    uint32_t k2 = read_u32_le(kb + 8);
    uint32_t k3 = read_u32_le(kb + 12);

    PyObject *out_obj = PyBytes_FromStringAndSize(NULL, body.len);
    if (!out_obj) {
        PyBuffer_Release(&body);
        PyBuffer_Release(&key);
        return NULL;
    }
    const uint8_t *in_b = (const uint8_t *)body.buf;
    uint8_t *out_b = (uint8_t *)PyBytes_AS_STRING(out_obj);

    uint32_t pi0 = 0, pi1 = 0, pc0 = 0, pc1 = 0;
    const uint32_t delta = 2654435769U;
    const uint32_t s_init = delta * 16U;
    for (Py_ssize_t i = 0; i < body.len; i += 8) {
        uint32_t b0 = read_u32_le(in_b + i);
        uint32_t b1 = read_u32_le(in_b + i + 4);
        uint32_t v0 = b0 ^ pi0;
        uint32_t v1 = b1 ^ pi1;
        uint32_t s = s_init;
        for (int r = 0; r < 16; r++) {
            v1 -= (((v0 << 4) + k2) ^ (v0 + s) ^ ((v0 >> 5) + k3));
            v0 -= (((v1 << 4) + k0) ^ (v1 + s) ^ ((v1 >> 5) + k1));
            s -= delta;
        }
        write_u32_le(out_b + i, v0 ^ pc0);
        write_u32_le(out_b + i + 4, v1 ^ pc1);
        pc0 = b0; pc1 = b1;
        pi0 = v0; pi1 = v1;
    }
    PyBuffer_Release(&body);
    PyBuffer_Release(&key);
    return out_obj;
}

static int parse_spec_tuple(PyObject *tup, int *out) {
    if (!PyTuple_Check(tup) || PyTuple_GET_SIZE(tup) != 6) return 0;
    for (int i = 0; i < 6; i++) {
        out[i] = (int)PyLong_AsLong(PyTuple_GET_ITEM(tup, i));
    }
    return !PyErr_Occurred();
}

static PyObject *py_fast_parse_match_pkt(PyObject *self, PyObject *args) {
    Py_buffer view;
    int k_in, v80_in;
    PyObject *ru_obj, *nr_obj;
    if (!PyArg_ParseTuple(args, "y*iiOO", &view, &k_in, &v80_in, &ru_obj, &nr_obj)) {
        return NULL;
    }
    Py_ssize_t n = view.len;
    if (n < 8) {
        PyBuffer_Release(&view);
        Py_RETURN_NONE;
    }
    int specs[2][6];
    if (!parse_spec_tuple(ru_obj, specs[0]) || !parse_spec_tuple(nr_obj, specs[1])) {
        PyBuffer_Release(&view);
        return NULL;
    }
    const uint8_t *data = (const uint8_t *)view.buf;
    uint8_t k = (uint8_t)(k_in & 255);
    uint16_t v80 = (uint16_t)(v80_in & 65535);

    for (int idx = 0; idx < 2; idx++) {
        int base_len = specs[idx][0];
        int off_so = specs[idx][1];
        int off_cmd = specs[idx][2];
        int off_oid = specs[idx][3];
        int off_flags = specs[idx][4];
        int off_len = specs[idx][5];
        if (n < base_len) continue;
        uint8_t flags = data[off_flags] ^ k;
        if (flags > 7) continue;
        uint8_t so = data[off_so] ^ k;
        if (so > 7) continue;
        Py_ssize_t hdr_len;
        if (flags & 4) {
            if (base_len + 3 > n) continue;
            hdr_len = base_len + 3 + (data[base_len + 2] ^ k);
        } else {
            hdr_len = base_len;
        }
        uint16_t plen = (uint16_t)(((uint16_t)data[off_len] | ((uint16_t)data[off_len + 1] << 8)) ^ v80);
        if (hdr_len + (Py_ssize_t)plen != n) continue;
        uint16_t cmd = (uint16_t)(((uint16_t)data[off_cmd] | ((uint16_t)data[off_cmd + 1] << 8)) ^ v80);
        long oid = (off_oid >= 0) ? (long)(((uint16_t)data[off_oid] | ((uint16_t)data[off_oid + 1] << 8)) ^ v80) : -1L;
        PyBuffer_Release(&view);
        return Py_BuildValue("(Oiiilni)", (idx == 0) ? Py_True : Py_False, (int)cmd, (int)flags, (int)so, oid, hdr_len, (int)plen);
    }
    PyBuffer_Release(&view);
    Py_RETURN_NONE;
}

static int extract_3_round(PyObject *seq, int64_t *out) {
    PyObject *fast = PySequence_Fast(seq, "expected sequence");
    if (!fast) return 0;
    if (PySequence_Fast_GET_SIZE(fast) < 3) {
        Py_DECREF(fast);
        PyErr_SetString(PyExc_ValueError, "sequence too short");
        return 0;
    }
    for (int i = 0; i < 3; i++) {
        double d = PyFloat_AsDouble(PySequence_Fast_GET_ITEM(fast, i));
        if (PyErr_Occurred()) {
            Py_DECREF(fast);
            return 0;
        }
        out[i] = (int64_t)llround(d);
    }
    Py_DECREF(fast);
    return 1;
}

static int extract_2_round(PyObject *seq, int64_t *out) {
    PyObject *fast = PySequence_Fast(seq, "expected sequence");
    if (!fast) return 0;
    if (PySequence_Fast_GET_SIZE(fast) < 2) {
        Py_DECREF(fast);
        PyErr_SetString(PyExc_ValueError, "sequence too short");
        return 0;
    }
    for (int i = 0; i < 2; i++) {
        double d = PyFloat_AsDouble(PySequence_Fast_GET_ITEM(fast, i));
        if (PyErr_Occurred()) {
            Py_DECREF(fast);
            return 0;
        }
        out[i] = (int64_t)llround(d);
    }
    Py_DECREF(fast);
    return 1;
}

static PyObject *py_build_2001(PyObject *self, PyObject *args) {
    Py_buffer key_buf;
    PyObject *nr_seq, *pos_obj, *stick_obj, *mi_obj, *vel_obj, *facing_obj, *ack_obj;
    int msg_key;
    long long slot, physx_state, physx_pose, net_tick, counter_ms;

    if (!PyArg_ParseTuple(
            args, "y*OiLOOOOLLOLLO",
            &key_buf, &nr_seq, &msg_key, &slot,
            &pos_obj, &stick_obj, &mi_obj, &vel_obj,
            &physx_state, &physx_pose, &facing_obj,
            &net_tick, &counter_ms, &ack_obj)) {
        return NULL;
    }
    if (key_buf.len < 1) {
        PyBuffer_Release(&key_buf);
        PyErr_SetString(PyExc_ValueError, "empty key");
        return NULL;
    }

    int64_t vals[11];
    if (!extract_3_round(pos_obj, vals) ||
        !extract_3_round(stick_obj, vals + 3) ||
        !extract_2_round(mi_obj, vals + 6) ||
        !extract_3_round(vel_obj, vals + 8)) {
        PyBuffer_Release(&key_buf);
        return NULL;
    }

    PyObject *f_fast = PySequence_Fast(facing_obj, "facing must be sequence");
    if (!f_fast || PySequence_Fast_GET_SIZE(f_fast) < 3) {
        Py_XDECREF(f_fast);
        PyBuffer_Release(&key_buf);
        PyErr_SetString(PyExc_ValueError, "facing too short");
        return NULL;
    }
    double f0d = PyFloat_AsDouble(PySequence_Fast_GET_ITEM(f_fast, 0));
    double f2d = PyFloat_AsDouble(PySequence_Fast_GET_ITEM(f_fast, 2));
    Py_DECREF(f_fast);
    if (PyErr_Occurred()) {
        PyBuffer_Release(&key_buf);
        return NULL;
    }
    float f0 = (float)f0d + 0.0f;
    float f2 = (float)f2d + 0.0f;
    uint32_t fu0, fu2;
    memcpy(&fu0, &f0, 4);
    memcpy(&fu2, &f2, 4);

    int has_ack = (ack_obj != Py_None);
    long ack_val = has_ack ? PyLong_AsLong(ack_obj) : 0;
    if (has_ack && PyErr_Occurred()) {
        PyBuffer_Release(&key_buf);
        return NULL;
    }

    PyObject *nr_fast = PySequence_Fast(nr_seq, "nr_layout must be sequence");
    if (!nr_fast) {
        PyBuffer_Release(&key_buf);
        return NULL;
    }
    Py_ssize_t nr_len = PySequence_Fast_GET_SIZE(nr_fast);
    int nr_codes[8];
    if (nr_len > 8) nr_len = 8;
    for (Py_ssize_t i = 0; i < nr_len; i++) {
        nr_codes[i] = (int)PyLong_AsLong(PySequence_Fast_GET_ITEM(nr_fast, i));
    }
    Py_DECREF(nr_fast);
    if (PyErr_Occurred()) {
        PyBuffer_Release(&key_buf);
        return NULL;
    }

    uint8_t body[256];
    Py_ssize_t blen = 0;
    blen += write_uleb(body + blen, (5ULL << 24) | (uint64_t)slot);
    for (int i = 0; i < 11; i++) {
        blen += write_zigzag(body + blen, vals[i]);
    }
    blen += write_uleb(body + blen, (uint64_t)physx_state);
    blen += write_uleb(body + blen, (uint64_t)physx_pose);
    write_u32_le(body + blen, fu0); blen += 4;
    write_u32_le(body + blen, fu2); blen += 4;
    blen += write_uleb(body + blen, (uint64_t)net_tick);
    body[blen++] = 0;
    body[blen++] = 0;
    body[blen++] = 0;
    blen += write_uleb(body + blen, (uint64_t)counter_ms);

    uint8_t k = ((const uint8_t *)key_buf.buf)[0];
    PyBuffer_Release(&key_buf);
    uint16_t v80 = ((uint16_t)k << 8) | (uint16_t)k;
    uint16_t flags = has_ack ? 4 : 0;

    uint8_t pkt[300];
    Py_ssize_t p = 0;
    pkt[p++] = (uint8_t)(msg_key & 255);
    pkt[p++] = 0;
    for (Py_ssize_t i = 0; i < nr_len; i++) {
        int code = nr_codes[i];
        uint16_t val = (code == 0) ? 0 : (code == 1) ? 2001 : (code == 3) ? flags : (uint16_t)blen;
        if (code == 0 || code == 3) {
            pkt[p++] = (uint8_t)((val & 255) ^ k);
        } else {
            uint16_t ev = (uint16_t)((val ^ v80) & 65535);
            pkt[p++] = (uint8_t)(ev & 255);
            pkt[p++] = (uint8_t)((ev >> 8) & 255);
        }
    }
    if (has_ack) {
        uint16_t a = (uint16_t)(((uint16_t)(ack_val & 65535) ^ v80) & 65535);
        pkt[p++] = (uint8_t)(a & 255);
        pkt[p++] = (uint8_t)((a >> 8) & 255);
        pkt[p++] = k;
    }
    memcpy(pkt + p, body, (size_t)blen);
    p += blen;
    pkt[1] = c_crc7(0, pkt + 2, p - 2) & 127;
    return PyBytes_FromStringAndSize((const char *)pkt, p);
}

static PyMethodDef Methods[] = {
    {"crc7_buff", py_crc7_buff, METH_VARARGS, "Fast CRC7"},
    {"tea_cbc_encrypt", py_tea_cbc_encrypt, METH_VARARGS, "Fast TEA-CBC encrypt"},
    {"tea_cbc_decrypt", py_tea_cbc_decrypt, METH_VARARGS, "Fast TEA-CBC decrypt"},
    {"fast_parse_match_pkt", py_fast_parse_match_pkt, METH_VARARGS, "Fast UDP header parser"},
    {"build_2001", py_build_2001, METH_VARARGS, "Fast 2001 packet builder"},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef moduledef = {
    PyModuleDef_HEAD_INIT,
    "_udp_fast",
    NULL,
    -1,
    Methods
};

PyMODINIT_FUNC PyInit__udp_fast(void) {
    return PyModule_Create(&moduledef);
}
