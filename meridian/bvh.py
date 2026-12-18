"""Small surface area heuristic BVH builder. Threaded nodes can be walked on the GPU without a local stack."""

import numpy as np
from numba import njit


@njit(cache=True)
def build_bvh(lo, hi):
    K = 14
    N = len(lo)
    centers = (lo + hi) * 0.5
    idx = np.arange(N, dtype=np.int32)
    tree = np.zeros((2 * N, 8), np.float32)
    stack = np.zeros((128, 4), np.int32)
    stack[0, 1] = N
    sp = 1
    used = 0
    left = np.empty((K, 3), np.float32)
    right = left.copy()
    counts = np.empty(K, np.int32)
    costs = np.empty(K, np.float32)
    m = np.empty(3, np.float32)
    M = m.copy()
    c0 = m.copy()
    c1 = m.copy()
    while sp:
        sp -= 1
        st = stack[sp, 0]
        end = stack[sp, 1]
        num = end - st
        if st < 0:
            tree[end, 7] = used
            continue
        node = used
        used += 1
        for a in range(3):
            tree[node, a] = 1e8
            tree[node, a + 4] = -1e8
            c0[a] = 1e8
            c1[a] = -1e8
        for k in range(st, end):
            i = idx[k]
            for a in range(3):
                tree[node, a] = min(tree[node, a], lo[i, a])
                tree[node, a + 4] = max(tree[node, a + 4], hi[i, a])
                c0[a] = min(c0[a], centers[i, a])
                c1[a] = max(c1[a], centers[i, a])
        dx = tree[node, 4] - tree[node, 0]
        dy = tree[node, 5] - tree[node, 1]
        dz = tree[node, 6] - tree[node, 2]
        best = (dx * dy + dy * dz + dz * dx) * (num - 1.11) if num < 12 else 1e30
        choose = -1
        threshold = 0.0
        if num > 4:
            for a in range(3):
                if c1[a] - c0[a] < 1e-7:
                    continue
                fac = (K - 0.0001) / (c1[a] - c0[a])
                left[:] = 1e8
                right[:] = -1e8
                counts[:] = 0
                for k in range(st, end):
                    j = idx[k]
                    ix = int((centers[j, a] - c0[a]) * fac)
                    counts[ix] += 1
                    for b in range(3):
                        left[ix, b] = min(left[ix, b], lo[j, b])
                        right[ix, b] = max(right[ix, b], hi[j, b])
                m[:] = 1e8
                M[:] = -1e8
                n = 0
                for q in range(K - 1):
                    n += counts[q]
                    for b in range(3):
                        m[b] = min(m[b], left[q, b])
                        M[b] = max(M[b], right[q, b])
                    x = M[0] - m[0]
                    y = M[1] - m[1]
                    z = M[2] - m[2]
                    costs[q] = (x * y + y * z + z * x) * n
                m[:] = 1e8
                M[:] = -1e8
                n = 0
                for q in range(K - 1, 0, -1):
                    n += counts[q]
                    for b in range(3):
                        m[b] = min(m[b], left[q, b])
                        M[b] = max(M[b], right[q, b])
                    x = M[0] - m[0]
                    y = M[1] - m[1]
                    z = M[2] - m[2]
                    c = costs[q - 1] + (x * y + y * z + z * x) * n
                    if c < best and n > 0 and n < num:
                        best = c
                        choose = a
                        threshold = c0[a] + q / fac
        if choose != -1:
            mid = st
            for k in range(st, end):
                if centers[idx[k], choose] < threshold:
                    idx[k], idx[mid] = idx[mid], idx[k]
                    mid += 1
            if mid == st or mid == end:
                choose = -1
        if choose == -1:
            tree[node, 3] = st
            tree[node, 7] = -num
        else:
            if sp + 3 > len(stack):
                raise ValueError("BVH stack exceeded")
            stack[sp, 0] = -1
            stack[sp, 1] = node
            stack[sp + 1, 0] = mid
            stack[sp + 1, 1] = end
            stack[sp + 2, 0] = st
            stack[sp + 2, 1] = mid
            sp += 3
    return tree[:used].copy(), idx


@njit(cache=True)
def clear_sphere(nodes, models, eye):
    """Lower bound on lens clearance, nearest leaf box over all rigid bodies.

    The stackless walk is deliberately conservative. A useful near plane on a
    300 m tracking shot can be hundreds of times farther than on a macro.
    """
    best = 150.0**2
    for model in models:
        p = np.empty(3, np.float64)
        for k in range(3):
            p[k] = model[k] * eye[0] + model[4 + k] * eye[1] + model[8 + k] * eye[2] + model[12 + k]
        index = int(model[19])
        stop = int(model[23])
        while index < stop:
            n = nodes[index]
            sq = 0.0
            for k in range(3):
                d = max(0.0, max(n[k] - p[k], p[k] - n[k + 4]))
                sq += d * d
            end = int(n[7])
            if end > 0:
                index = index + 1 if sq < best else end
            else:
                index += 1
                best = min(sq, best)
    return np.sqrt(best)
