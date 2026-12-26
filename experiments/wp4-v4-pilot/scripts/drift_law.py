#!/usr/bin/env python3
"""Drift correction that assumes no form of the drift and sets no weight by hand (rule 23.40).

One pose graph holds everything: the measured relative poses (neighbouring images and loops) and the input itself.  What has to be known is how large the error of each is.
  images   Their measurements agree with one another much better than with the truth (what all of them share does not show).  Their true error is a property of the camera and of the
           matching.  It is measured once, like that of any sensor, on OTHER recordings of the same camera whose poses are known (drift_law_calibrate.py).  In a new recording it may be
           larger, never smaller, and then it is read there.  A camera that is turned a little and moved a little sees almost the same, so the two errors of a measurement belong together:
           in the graph its position error counts at the middle of its matched points, not at the camera.
  input    If poses are right, two images that see the same place disagree with their measured relative pose by an amount that depends on the change of view only, no matter how far the
           camera went in between; if poses drift, the disagreement GROWS along the path.  The growth is read from the recording, first of the rotation, then of the position given what the
           rotation has shown (a turned camera also moves in the wrong direction).  It may have the two parts that every odometry error has (Borenstein and Feng 1996): random (every metre
           adds an independent error) and systematic (every metre adds the same error, whose direction is fixed in the room or in the camera).
             whether   Growth counts only if it makes the disagreements so much more probable that this pays for its additional numbers (Bayesian information criterion).
             how much  No explanation is picked: the sizes are averages over all of them, weighted with their probabilities.
           In the graph the input gives its steps, each with the error that it has by this law.  If its single poses had errors of their own (jitter), it gives its poses instead, with both
           errors at once: their own, whose size is read as well, and the drift that has added up to them.  Then they also say where the whole trajectory lies.
The recording is read once and the graph is solved once.  No growth at all: the input comes back as it is.  An input whose position and rotation drift so much that even its single steps are
worse than the images is not used, everything is measured again.  Only input poses and image measurements are read."""
import copy
import math

import numpy as np
import scipy.linalg as sl
from scipy.optimize import nnls

import real_errors_v2 as R2
from robust3dgs.v4p import fastpg as F

HUBER = 3.5                                                       # as in real_errors_v2.py
UNIT = np.array([0.01] * 3 + [math.pi / 180] * 3)                 # below everything is in cm and deg
H6 = np.eye(6) * 1e-6
AXES = (slice(0, 3), slice(3, 6))
LAGS = (1, 3, 10, 30, 100)                                        # images apart at which the input is compared with the chain of neighbour measurements
NEAR = 10                                                         # images apart at which neighbours are measured
FLOOR = 1e-3                                                      # cm, deg: error of the whole path where nothing grows; only keeps the numbers finite
NONE = {"walk": 0.0, "rate": 0.0, "room": True}                   # nothing grows
SIGN = np.array([[0, 1, -1], [-1, 0, 1], [1, -1, 0]])             # of the cross product: component a of e x q gets SIGN[a, b] e_b q_(the third)
MATCHED = 0.1                                                     # m: matched points that far apart after the measured motion are wrong matches


def log6(M):
    return F.se3_log(M) / UNIT


def exp6(x):
    return F.se3_exp(np.asarray(x) * UNIT)


def right(f, M):
    """derivative of f(M exp(x)) at x = 0"""
    P, Q = exp6(H6), exp6(-H6)
    return np.stack([(f(M @ P[a]) - f(M @ Q[a])) / 2e-6 for a in range(6)], -1)


def errors(P, I, J, Zi):
    """disagreement of poses P with relative poses, position (cm) and rotation (deg), as vectors in the room"""
    e = log6(Zi @ F.inv(P[J]) @ P[I])
    return [np.einsum("nij,nj->ni", P[I, :3, :3], e[:, a]) for a in AXES]


def squares(P, I, J, Zi):
    return [(e ** 2).sum(1) for e in errors(P, I, J, Zi)]


def unpack(terms):
    return np.array([q[0] for q in terms], int), np.array([q[1] for q in terms], int), F.inv(np.array([q[2] for q in terms]).reshape(-1, 4, 4))


# ------------------------------------------------------------------------------------------------ errors that add up along the path
def shared(ds, tau):
    """covariance of the errors of the steps (lengths ds) if the error per metre has variance 1 and memory tau (metres)"""
    s = np.concatenate([[0], np.cumsum(ds)])
    x = -np.expm1(-ds / tau)
    gap = np.abs(s[:-1][:, None] - s[1:][None])                   # from the end of one step to the start of the other
    gap = np.where(np.arange(len(ds))[:, None] > np.arange(len(ds))[None], gap, gap.T)
    C = tau ** 2 * np.exp(-gap / tau) * x[:, None] * x[None]
    q = ds / tau
    C[np.diag_indices(len(ds))] = 2 * tau ** 2 * np.where(q > 1e-3, q - x, q ** 2 / 2 - q ** 3 / 6)
    return C


def chained(q, ds):
    """covariance of the steps of the chain of the neighbour measurements"""
    return q["walk"] ** 2 * np.diag(ds) + q["bias"] ** 2 * shared(ds, q["memory"])


class Pairs:
    """pairs of images (I, J) on a trajectory P: what errors of the single steps add up to, three axes together"""

    def __init__(self, P, I, J):
        self.I, self.J, self.R = I, J, P[:, :3, :3]
        p = self.p = 100 * P[:, :3, 3]
        self.arm = [0.5 * (p[i + 1:j + 1] + p[i:j]) - p[i] for i, j in zip(I, J)]

    def sum(self, K, M=None):
        """squares for steps with covariance K (per axis); M: weights of the input after smoothing (smoothed)"""
        S = np.zeros((len(K) + 1,) * 2)
        S[1:, 1:] = K.cumsum(0).cumsum(1)
        return self.apart(S if M is None else M @ S @ M.T)

    def apart(self, S):
        """squares for poses with covariance S (per axis)"""
        return 3 * (S[self.J, self.J] - S[self.I, self.J] - S[self.J, self.I] + S[self.I, self.I])

    def turned(self, K):
        """squares of the position error (cm^2) that rotation errors of the steps cause (covariance K, deg^2): every turned step moves all later positions"""
        return 2 * UNIT[3] ** 2 * np.array([(K[i:j, i:j] * (q @ q.T)).sum() for i, j, q in zip(self.I, self.J, self.arm)])


def fit(y, A, known, rounds=80):
    """nonnegative c so that the squares y (sums over three axes) are most probable with mean A c + known; squares beyond HUBER^2 times the mean count as that.
    -> (c, minus twice the log likelihood)"""
    known = np.zeros(len(y)) + known
    p, u = np.maximum(known, np.median(y)) + 1e-9, np.abs(A).max(0) + 1e-30
    for _ in range(rounds):
        z = np.minimum(y, HUBER ** 2 * p)
        c = nnls(A / u / p[:, None], np.maximum(z - known, -p) / p)[0] / u
        q = np.maximum(A @ c + known, 1e-9)
        if np.abs(q / p - 1).max() < 1e-4:
            p = q
            break
        p = np.sqrt(p * q)
    return c, 3 * float((np.log(p) + np.minimum(y / p, HUBER ** 2)).sum())


# ------------------------------------------------------------------------------------------------ the image measurements
def middles(terms, z, K):
    """{(i, j): middle of the matched points of a measurement (cm, in the camera of image i)}; terms = measured relative poses, z = the stored matches, K = fx, fy, cx, cy"""
    back, have, out = lambda u, d: np.stack([(u[:, 0] - K[2]) / K[0] * d, (u[:, 1] - K[3]) / K[1] * d, d], 1), set(z.files), {}
    for i, j, Z in terms:
        if "uvi_%d_%d" % (i, j) in have:
            ui, uj, di, dj = (np.asarray(z["%s_%d_%d" % (q, i, j)], float) for q in ("uvi", "uvj", "di", "dj"))
            x, y = back(ui, di), back(uj, dj)
            ok = (di > 0) & (dj > 0) & np.isfinite(x).all(1) & np.isfinite(y).all(1)
            ok &= np.linalg.norm(x @ Z[:3, :3].T + Z[:3, 3] - y, axis=1) < MATCHED
            if ok.sum() >= 3:
                out[i, j] = 100 * x[ok].mean(0)
    return out


def lengths(X, gap):
    """length of every step (m), from the image measurements where there are any"""
    Z = {(i, j): z for i, j, z in gap}
    d = np.array([np.linalg.norm((Z[i, i + 1] if (i, i + 1) in Z else F.inv(X[i + 1]) @ X[i])[:3, 3]) for i in range(len(X) - 1)])
    return np.maximum(d, 1e-3)


class Images:
    """what the measurements say: noise that they show themselves, the chain of the neighbour measurements, and the squares that this noise adds up to"""

    def __init__(self, X, gap, loops, points):
        n, self.points = len(X), points
        near, loop = (np.array(q) / UNIT[[0, 3]] for q in R2.measured_noise(n, gap, loops))                 # cm and deg per axis
        self.near, self.loop, self.gap, self.loops = near, loop, gap, loops
        s, Z = np.repeat(near * UNIT[[0, 3]], 3) * HUBER, {(i, j): z for i, j, z in gap}
        C = [X[0]]
        for i in range(n - 1):
            C.append(C[-1] @ (F.inv(Z[i, i + 1]) if (i, i + 1) in Z else F.inv(X[i]) @ X[i + 1]))
        self.C = F.solve(np.array(C), [(i, j, z, s) for i, j, z in gap], priors=(), fixed=(0,), max_iters=30)[0]
        self.open, self.ds = np.array(R2.open_steps(n, gap), int), lengths(X, gap)
        whole = lambda i, j: ~((self.open[:, None] >= i) & (self.open[:, None] < j)).any(0)                 # images that the chain connects
        a, b = np.concatenate([np.stack([np.arange(n - q), np.arange(q, n)]) for q in LAGS if q < n], 1)
        k = whole(a, b)
        self.a, self.b, self.whole = a[k], b[k], whole
        self.I, self.J, self.Zi = unpack(loops)
        self.Zc = F.inv(self.C[self.b]) @ self.C[self.a]          # the same for the pairs of the chain
        self.first = np.arange(len(self.I) + len(self.a)) < len(self.I)                                     # the loops come first
        W = np.zeros((n, n))                                      # covariance of the steps of the chain for measurements with variance 1
        for i, j in [q[:2] for q in gap]:
            W[[i, j], [i, j]] += 1
            W[[i, j], [j, i]] -= 1
        for i in self.open:
            W[[i, i + 1], [i, i + 1]] += 1e-6
            W[[i, i + 1], [i + 1, i]] -= 1e-6
        D = np.eye(n)[1:] - np.eye(n)[:-1]
        self.K = D[:, 1:] @ np.linalg.inv(W[1:, 1:]) @ D[:, 1:].T
        P = Pairs(self.C, self.a, self.b)
        o, v = np.ones(len(self.I)), P.sum(self.K)
        self.seen = [np.concatenate([3 * loop[0] ** 2 * o, near[0] ** 2 * v + near[1] ** 2 * P.turned(self.K)]), np.concatenate([3 * loop[1] ** 2 * o, near[1] ** 2 * v])]
        k = whole(self.I, self.J)                                 # what adds up along the chain shows against the loops
        P, y, rest, self.own = Pairs(self.C, self.I[k], self.J[k]), squares(self.C, self.I[k], self.J[k], self.Zi[k]), 0.0, [None, None]
        for h in (1, 0):
            best = None
            for t in np.geomspace(self.ds.sum() / 64, 16 * self.ds.sum(), 6):
                c, v = fit(y[h], np.stack([np.ones(k.sum()), P.sum(np.diag(self.ds)), P.sum(shared(self.ds, t))], 1), 3 * loop[h] ** 2 + rest)
                if best is None or v < best[0]:
                    best = v, {"walk": math.sqrt(c[1]), "bias": math.sqrt(c[2]), "memory": float(t)}
            self.own[h] = best[1]
            rest = P.turned(chained(best[1], self.ds))

    def pairs(self, X):
        return Pairs(X, np.r_[self.I, self.a], np.r_[self.J, self.b])

    def compare(self, X):
        """squared disagreement of poses X with the loops and with the chain, position and rotation"""
        return [np.concatenate(q) for q in zip(squares(X, self.I, self.J, self.Zi), squares(X, self.a, self.b, F.inv(self.C[self.a]) @ self.C[self.b]))]


def view(Zi):
    """change of view: 1, squared translation (cm^2), squared chord of the rotation (deg^2)"""
    return np.stack([np.ones(len(Zi)), 1e4 * (Zi[:, :3, 3] ** 2).sum(1), (2 / UNIT[3] * np.sin(F.rot_angle_deg(Zi[:, :3, :3]) * UNIT[3] / 2)) ** 2], 1)


def expected(im, law, M=(None, None), still=(0.0, 0.0)):
    """squares in im.compare() for right poses, position and rotation: (caused by the error of the images, caused by errors of the single poses).  Every comparison of two images has an error
    that depends on the change of view (law, from other recordings); along the chain errors add up (im.own, from this recording).  M: the poses are M times the input plus (1 - M) times the
    chain (smoothed), still: the size of the errors that the single poses of the input have"""
    n, one = len(im.ds) + 1, np.eye(len(im.ds) + 1)
    L, D, P, V = np.tri(n, n - 1, -1), one[1:] - one[:-1], (Pairs(im.C, im.I, im.J), Pairs(im.C, im.a, im.b)), (view(im.Zi), view(im.Zc))
    images, single, turns = [None, None], [None, None], None
    for h in (1, 0):
        m, K = one if M[h] is None else M[h], L @ chained(im.own[h], im.ds) @ L.T
        S, W = [(one - m) @ K @ (one - m).T, m @ K @ m.T], still[h] ** 2 * m @ m.T
        images[h] = np.concatenate([v @ np.r_[law[h]["still"], law[h]["view"]] + p.apart(s) for v, p, s in zip(V, P, S)])
        single[h] = np.concatenate([p.apart(W) for p in P])
        if h:
            turns = [D @ s @ D.T for s in (*S, W)]
        else:                                                     # a turned pose moves the steps that follow
            images[0] += np.concatenate([p.turned(s) for p, s in zip(P, turns)])
            single[0] += np.concatenate([p.turned(turns[2]) for p in P]) if still[1] else 0.0
    return images, single


def smoothed(X, im, still, kappa):
    """the input X, whose single poses have errors of size still (cm, deg per axis), smoothed with the neighbour measurements; no loop is used.  -> (poses, weights of the input)"""
    n, still = len(X), np.maximum(still, FLOOR)
    s = np.repeat(kappa * im.near * UNIT[[0, 3]], 3)
    T = F.solve(X, [(i, j, z, s) for i, j, z in im.gap], priors=[(i, X[i], np.repeat(still * UNIT[[0, 3]], 3)) for i in range(n)], max_iters=30)[0]
    D = np.eye(n)[1:] - np.eye(n)[:-1]
    Q = D.T @ np.linalg.inv(im.K) @ D
    return T, [np.linalg.inv(np.eye(n) / w ** 2 + Q / (k * e) ** 2) / w ** 2 for w, k, e in zip(still, kappa, im.near)]


# ------------------------------------------------------------------------------------------------ the input
PARTS = 10                                                        # of the path, as for the loops that are left out (heldout_decide.py)


class Rows:
    """The loops between the same two tenths of the path see the same places with the same errors: they count as one measurement, their median.  The same for the chain of the neighbour
    measurements, from every tenth to the next.  Every row is a difference of errors of poses: rows of B times the errors, D the lever arms with which a turned pose moves the other one"""

    def __init__(self, X, im):
        n, p, e6 = len(X), 100 * X[:, :3, 3], len(X) // PARTS
        part = np.minimum(np.arange(n) * PARTS // n, PARTS - 1)
        a = np.arange(n - e6)
        a = a[im.whole(a, a + e6)]
        I, J, Zi = np.r_[im.I, a], np.r_[im.J, a + e6], np.concatenate([im.Zi, F.inv(im.C[a]) @ im.C[a + e6]])
        e, V, key = errors(X, I, J, Zi), view(Zi), np.r_[part[im.I] * PARTS + part[im.J], PARTS ** 2 + part[a]]
        groups = [g for g in (np.nonzero(key == k)[0] for k in np.unique(key)) if len(g) >= 3]
        self.y, self.view = [np.array([np.median(q[g], 0) for g in groups]) for q in e], np.array([V[g].mean(0) for g in groups])
        self.chain, self.B, self.D = np.array([key[g[0]] >= PARTS ** 2 for g in groups]), np.zeros((len(groups), n)), np.zeros((3, len(groups), n))
        for c, g in enumerate(groups):
            np.add.at(self.B[c], J[g], 1 / len(g))
            np.add.at(self.B[c], I[g], -1 / len(g))
            for d in range(3):
                np.add.at(self.D[d, c], J[g], (p[J[g], d] - p[I[g], d]) / len(g))
        self.s, self.p, self.path = np.concatenate([[0], np.cumsum(im.ds)]), p, paths(X, im.ds)


def caused(parts, rates):
    """covariance of the rows that rotation errors of the poses cause: position with position (3 axes one after the other), position with rotation, rotation with rotation.
    parts: (lever arms Q of the three directions, weights G, covariance of the errors per axis): position rows are the sums of error x Q, rotation rows those of -G error
    rates: (Q, G, path, size): one error per metre, path[k] = metres up to image k along its three axes, seen in the room"""
    m = len(parts[0][1])
    C00, C01, C11 = np.zeros((3, m, 3, m)), np.zeros((3, m, 3, m)), np.zeros((3, m, 3, m))
    for Q, G, S in parts:
        QS = [q @ S for q in Q]
        X, own = [[a @ b.T for b in Q] for a in QS], G @ S @ G.T
        for a in range(3):
            C11[a, :, a] += own
            C00[a, :, a] += X[0][0] + X[1][1] + X[2][2]
            for b in range(3):
                C00[a, :, b] -= X[b][a]
                if a != b:
                    C01[a, :, b] -= SIGN[a, b] * QS[3 - a - b] @ G.T
    for Q, G, path, size in rates:
        T = np.array([[q @ path[:, b] for b in range(3)] for q in Q])                                       # lever arm, axis of the error, rows, number
        F0 = np.stack([T[(a + 2) % 3, (a + 1) % 3] - T[(a + 1) % 3, (a + 2) % 3] for a in range(3)])
        F1 = -np.stack([G @ path[:, b] for b in range(3)])
        for C, a, b in ((C00, F0, F0), (C01, F0, F1), (C11, F1, F1)):
            C += size ** 2 * np.einsum("acr,bdr->acbd", a, b)
    return [C.reshape(3 * m, 3 * m) for C in (C00, C01, C11)]


def growth(W, h, im, law, M=(None, None), still=(0.0, 0.0), rotation=None):
    """what grows in one quantity (h: 0 position, 1 rotation): {"evidence", "walk", "rate", "room", "worse", "share"}.  The two parts that every odometry error has:
      random      every metre adds an independent error (walk, one number)
      systematic  every metre adds the same error, whose direction is fixed in the room or in the camera (rate, three numbers)
    Everything is linear in the errors, so the rows have one normal distribution; in all explanations the images may be worse than on the other recordings ("worse" >= 1 times their squares).
      whether     evidence > 0: one of the parts or both explain the rows better than none, by the Bayesian information criterion
      how much    no explanation is picked: walk and rate are mean squares over all explanations, weighted with their probabilities (share), and within each over all sizes of the walk that the
                  rows allow (all equally likely before, Gelman 2006).  With these mean squares the pose graph has the smallest expected square of the error
    A turned pose sees the other one elsewhere and moves the steps that follow: the positions are read given what the rotation rows say (rotation: their reading), so that a drift of the
    rotation is not taken for one of the position.  M, still: as in expected()"""
    n, one, ds, m = len(W.s), np.eye(len(W.s)), im.ds, len(W.B)
    L, m0, m1 = np.tri(n, n - 1, -1), *(one if q is None else q for q in M)
    loops, Sh = ~W.chain[:, None], [L @ chained(q, ds) @ L.T for q in im.own]
    noise = lambda k: np.tile(W.view @ np.r_[law[k]["still"], law[k]["view"]] / 3, 3)
    G = [W.B @ q for q in (m0, m1)]
    H = [np.where(loops, W.B - g, -g) for g in G]                 # weights of the input's and of the chain's errors
    three = lambda C: np.kron(np.eye(3), C)
    known, y = three(still[h] ** 2 * G[h] @ G[h].T + H[h] @ Sh[h] @ H[h].T), W.y[h].T.ravel()
    if h == 0:
        T = [np.tri(n, n, -1) * np.r_[np.diff(W.p[:, d]), 0] * UNIT[3] for d in range(3)]                  # a turned pose moves all later positions
        U = [W.D[d] * UNIT[3] - W.B @ (one - m0) @ T[d] for d in range(3)]
        Q = [u @ m1 - W.B @ m0 @ v for u, v in zip(U, T)]         # errors that also move the positions of the input
        C = [np.where(loops, u - u @ m1, -q) for u, q in zip(U, Q)]                                         # those of the chain
        S = np.minimum(W.s[:, None], W.s[None]) * rotation["walk"] ** 2
        C00, C01, C11 = caused([(Q, G[1], S), (C, H[1], Sh[1]), ([u @ m1 for u in U], G[1], still[1] ** 2 * one)], [(Q, G[1], W.path[rotation["room"]], rotation["rate"])])
        F1 = sl.cho_factor(C11 + np.diag(rotation["worse"] * noise(1)), lower=True, check_finite=False)
        known, y = known + C00 - C01 @ sl.cho_solve(F1, C01.T, check_finite=False), y - C01 @ sl.cho_solve(F1, W.y[1].T.ravel(), check_finite=False)
    walks, pay, noise = three(G[h] @ np.minimum(W.s[:, None], W.s[None]) @ G[h].T), math.log(3 * m), noise(h)
    A = [np.einsum("ci,iab->acb", G[h], W.path[room]).reshape(3 * m, 3) for room in (True, False)]
    size, sizes = np.geomspace(1, 100, 13), np.r_[0, np.geomspace(1e-3, 1e2, 61)] * math.sqrt(np.median((W.y[h] ** 2).mean(1) + 1e-9) / np.median(np.diag(walks)))
    V, r2 = np.zeros((len(size), len(sizes), 3)), np.zeros((len(size), len(sizes), 3))
    for i, a in enumerate(size):
        c = np.linalg.cholesky(np.diag(a * noise) + known)        # in these coordinates the covariance is diagonal for every size of the walk
        to = lambda b: sl.solve_triangular(c, b, lower=True, check_finite=False)
        lam, E = np.linalg.eigh(to(to(walks).T))
        q, Z = E.T @ to(y), [E.T @ to(b) for b in A]
        for j, w in enumerate(sizes):
            d = 1 + w ** 2 * np.maximum(lam, 0)
            V[i, j] = 2 * np.log(np.diag(c)).sum() + np.log(d).sum() + (q ** 2 / d).sum()                   # minus twice the log likelihood without a rate
            for k in (1, 2):                                      # with a rate in the room, in the camera
                g = Z[k - 1].T @ (q / d)
                r = np.linalg.solve(Z[k - 1].T @ (Z[k - 1] / d[:, None]), g)
                V[i, j, k], r2[i, j, k] = V[i, j, k] - g @ r, r @ r / 3
    i = V.argmin(0)                                               # images as bad as fits best
    V, r2 = (np.take_along_axis(q, i[None], 0)[0] for q in (V, r2))
    out = [(V[0, k] + 3 * pay * (k > 0), 0.0, r2[0, k]) for k in range(3)]                                               # nothing, a rate
    for k in range(3):                                            # a walk, both
        p = np.exp((V[1:, k].min() - V[1:, k]) / 2) * np.gradient(sizes)[1:]
        out.append((V[1:, k].min() + pay + 3 * pay * (k > 0), p @ sizes[1:] ** 2 / p.sum(), p @ r2[1:, k] / p.sum()))
    value, walk, rate = np.array(out).T
    p = np.exp((value.min() - value) / 2)
    each = [{"p": float(q), "walk": math.sqrt(w), "rate": math.sqrt(r), "room": k not in (2, 5)} for k, (q, w, r) in enumerate(zip(p / p.sum(), walk, rate))]            # for drift_mean.py
    room = bool(p[1] + p[4] >= p[2] + p[5])
    p[[2, 5] if room else [1, 4]] = 0
    p /= p.sum()
    return {"evidence": float(value[0] - value[1:].min()), "walk": float(math.sqrt(p @ walk)), "rate": float(math.sqrt(p @ rate)), "room": room, "worse": float(size[i[np.unravel_index(V.argmin(), V.shape)]]),
            "share": np.round(p, 3).tolist(), "all": np.round(value - value[0], 1)[[0, 3, 1, 2, 4, 5]].tolist(), "each": each}


def apart(y, known, rest, P, im, M):
    """evidence that images disagree the more the longer the path between them is, from the single pairs.  Cautious: a constant part, and whatever the images may be worse at than on the other
    recordings, in the loops or along the chain, is taken out first.  The pairs overlap, together they hold no more than one independent number per image and axis"""
    n = len(im.ds) + 1
    first, grow = [np.ones(len(y)), known * im.first, known * ~im.first], [P.sum(np.diag(im.ds), M), P.sum(np.outer(im.ds, im.ds), M)]
    value = lambda c: fit(y, np.stack(first + c, 1), known + rest)[1] * n / len(y) + math.log(n) * len(c)
    return value([]) - min(value(grow[:1]), value(grow[1:]), value(grow))


def paths(X, ds):
    """metres up to every image along the three axes of an error that keeps its direction in the room (True) or in the camera (False), seen in the room"""
    s, R = np.concatenate([[0], np.cumsum(ds)]), X[:, :3, :3]
    return {True: s[:, None, None] * np.eye(3), False: np.concatenate([np.zeros((1, 3, 3)), np.cumsum(ds[:, None, None] * (R[1:] + R[:-1]) / 2, 0)])}


def covariance(q, ds):
    """of the errors of the steps, per axis"""
    return q["walk"] ** 2 * np.diag(ds) + q["rate"] ** 2 * np.outer(ds, ds)


def read(X, im, camera, M=(None, None), still=(0.0, 0.0)):
    """growth of the error of X in position and rotation, and the drift over the loops in units of the error of the images there ("grown").  Growth counts if both readings show it"""
    W, P, y, (known, rest), out, K = Rows(X, im), im.pairs(X), im.compare(X), expected(im, camera, M, still), [None, None], None
    for h in (1, 0):                                              # rotation first: its error moves the positions too
        moved = 0.0 if K is None else P.turned(K)
        q = out[h] = growth(W, h, im, camera, M, still, out[1] if h or out[1]["evidence"] > 0 else {**out[1], **NONE})
        q["pairs"] = apart(y[h], known[h], rest[h] + moved, P, im, M[h])
        if M[h] is None:                                          # an input with jitter does not come back as it is anyway
            q["evidence"] = min(q["evidence"], q["pairs"])
        K = covariance(q, im.ds) if q["evidence"] > 0 else np.zeros((len(im.ds),) * 2)
        q["grown"] = math.sqrt((P.sum(K, M[h]) + moved)[im.first].mean() / known[h][im.first].mean())
    return out


def at_points(I, J, points):
    """turns the error (position, rotation) of a measured relative pose at the camera into the error at the middle of its matched points (cm, in the camera of image I).  A camera that is turned
    a little and moved a little sees almost the same, so the two errors belong together: only there, where the points are, the position error does not depend on the rotation error"""
    c, own = np.zeros((len(I), 3)), {}
    for (i, _), p in points.items():
        own.setdefault(i, []).append(p)
    for k, (i, j) in enumerate(zip(I.tolist(), J.tolist())):      # no points stored (bridges): the middle of what the image sees elsewhere
        c[k] = points[i, j] if (i, j) in points else np.mean(own[i], 0) if i in own else 0.0
    T = np.tile(np.eye(6), (len(I), 1, 1))
    T[:, 0, 4], T[:, 0, 5], T[:, 1, 3], T[:, 1, 5], T[:, 2, 3], T[:, 2, 4] = (UNIT[3] * q for q in (c[:, 2], -c[:, 1], -c[:, 2], c[:, 0], c[:, 1], -c[:, 0]))
    return T


def precision(X, V, ds, law, still):
    """inverse covariance (6n x 6n) of the errors of the poses of an input with jitter, position (cm) and rotation (deg) in the room: every pose has an error of its own (size still), and the
    drift has added up since the first one.  A turned pose moves all later positions; lever arms: the steps, halfway between the input without its jitter (X) and the result (V)"""
    n, step, C = len(X), 50 * np.diff(X[:, :3, 3] + V[:, :3, 3], axis=0), []
    s, path = np.concatenate([[0], np.cumsum(ds)]), paths(X, ds)
    for q in law:
        p = path[q["room"]].reshape(-1, 3)
        C.append(q["walk"] ** 2 * np.kron(np.minimum(s[:, None], s[None]), np.eye(3)) + q["rate"] ** 2 * p @ p.T)
    A = np.zeros((n, 3, n, 3))
    for a in range(3):
        for b in range(3):
            if a != b:
                A[:, a, :, b] = UNIT[3] * SIGN[a, b] * np.tri(n, n, -1) * np.r_[step[:, 3 - a - b], 0]
    T = np.concatenate([A.reshape(3 * n, 3 * n), np.eye(3 * n)])
    K = T @ C[1] @ T.T + np.diag(np.repeat(np.maximum(still, FLOOR) ** 2, 3 * n))
    K[:3 * n, :3 * n] += C[0]
    return np.linalg.inv(K).reshape(2, n, 3, 2, n, 3).transpose(1, 0, 2, 4, 3, 5).reshape(6 * n, 6 * n)                                               # image by image


def solve(X, im, law, kappa, start, raw=None, still=None, iters=60, tol=1e-4):
    """the pose graph; law: what grows in position and rotation.  The image terms keep the weights that they have among themselves, together they are as strong as their true error
    allows (kappa).  The input X enters with its steps; a step that is further off than HUBER times what its law allows is an outlier and loses its weight (jumps).  If its single poses
    had errors of their own (raw: with them, still: their size, X: without), the poses of raw enter instead, with both errors, and they also say where the whole trajectory lies"""
    n, ds, (I, J, Zi), world = len(X), im.ds, unpack(im.gap + im.loops), [q["room"] for q in law]           # an error keeps its direction in the room (or as seen from the camera)
    s2 = np.repeat([im.near ** 2, im.loop ** 2], [len(im.gap), len(im.loops)], axis=0)
    at, row, fixed = at_points(I, J, im.points), 6 * np.arange(n)[:, None] + np.arange(6), 6 if raw is None else 0                                 # the first pose stays without jitter
    U = F.inv(F.inv(X[1:]) @ X[:-1])
    own = [q["walk"] ** 2 * ds + FLOOR ** 2 / n for q in law]
    both = [q["rate"] ** 2 * np.outer(ds, ds) for q in law]
    extra = [np.zeros(n - 1), np.zeros(n - 1)]
    inverse = lambda: [np.linalg.inv(np.diag(own[h] + extra[h]) + both[h]) for h in (0, 1)]

    def turn(Y, e, h):                                            # a step's error seen in the room
        return np.einsum("nij,nj...->ni...", Y[:-1, :3, :3], e) if world[h] else e

    def poses(Y):                                                 # errors of the poses of the input, position and rotation, seen in the room
        return np.concatenate([100 * (raw[:, :3, 3] - Y[:, :3, 3]), F.so3_log(raw[:, :3, :3] @ Y[:, :3, :3].transpose(0, 2, 1)) / UNIT[3]], 1)

    def input_of(Y):                                              # errors of the input: of its steps, position and rotation, or of its poses, all in one
        if raw is not None:
            return [poses(Y).reshape(-1, 1)]
        e = log6(U @ F.inv(Y[1:]) @ Y[:-1])
        return [turn(Y, e[:, a], h) for h, a in enumerate(AXES)]

    def terms_of(Y):
        es, m = input_of(Y), np.einsum("nab,nb->na", at, log6(Zi @ F.inv(Y[J]) @ Y[I]))
        q = np.sqrt((m[:, :3] ** 2).sum(1) / s2[:, 0] + (m[:, 3:] ** 2).sum(1) / s2[:, 1])
        r = np.sqrt((m[:, :3] ** 2).sum(1) / s2[:, 0] / kappa[0] ** 2 + (m[:, 3:] ** 2).sum(1) / s2[:, 1] / kappa[1] ** 2)
        c = HUBER * r / np.maximum(q, 1e-12)                       # outliers are judged as before, against the noise that the images show themselves
        cost = sum(np.einsum("ka,kl,la->", e, P, e) for e, P in zip(es, Pr)) + np.where(q > HUBER, 2 * c * r - c ** 2, r ** 2).sum()
        return es, m, np.where(q > HUBER, HUBER / np.maximum(q, 1e-12), 1.0), float(cost)

    def loosen(es):                                               # variance of the steps that do not follow the law
        for h, e in enumerate(es):
            usual = own[h] + kappa[h] ** 2 * im.near[h] ** 2       # what a step may be off by itself: its law and the error of the images there
            rest = ((e - both[h] @ np.linalg.solve(np.diag(usual + extra[h]) + both[h], e)) ** 2).sum(1)    # without the part that the neighbouring steps share
            extra[h] = np.where(rest > HUBER ** 2 * usual, rest / HUBER ** 2, 0.0)
        return inverse()

    def add_input(Y, es, H, g):
        if raw is not None:
            a = right(poses, Y)
            Q = np.einsum("iab,iajc->ibjc", a, Pr[0].reshape(n, 6, n, 6))
            H += np.einsum("ibjc,jcd->ibjd", Q, a).reshape(6 * n, 6 * n)
            g += np.einsum("ibjc,jc->ib", Q, es[0].reshape(n, 6)).ravel()
            return
        a, b = right(lambda M: log6(U @ F.inv(Y[1:]) @ M), Y[:-1]), right(lambda M: log6(U @ F.inv(M) @ Y[:-1]), Y[1:])
        for h, s in enumerate(AXES):
            a_, b_, P6, Pe = turn(Y, a[:, s], h), turn(Y, b[:, s], h), np.repeat(np.repeat(Pr[h], 6, 0), 6, 1), Pr[h] @ es[h]
            for v in range(3):                                    # step k touches the images k (u) and k + 1 (t)
                u, t = a_[:, v].ravel(), b_[:, v].ravel()
                uP, tP = u[:, None] * P6, t[:, None] * P6
                H[:-6, :-6] += uP * u
                H[:-6, 6:] += uP * t
                H[6:, :-6] += tP * u
                H[6:, 6:] += tP * t
                g[:-6] += u * np.repeat(Pe[:, v], 6)
                g[6:] += t * np.repeat(Pe[:, v], 6)
    Y = start.copy()
    Pr = [precision(X, Y, ds, law, still)] if raw is not None else loosen(input_of(Y))
    es, m, w, cost = terms_of(Y)
    lam = 1e-6
    for k in range(iters):
        H, g = np.zeros((6 * n, 6 * n)), np.zeros(6 * n)
        a, b = (at @ q for q in (right(lambda M: log6(Zi @ F.inv(Y[J]) @ M), Y[I]), right(lambda M: log6(Zi @ F.inv(M) @ Y[I]), Y[J])))
        p = w[:, None] / (s2 * np.asarray(kappa) ** 2)[:, [0, 0, 0, 1, 1, 1]]
        for i, x, j, y in ((I, a, I, a), (I, a, J, b), (J, b, I, a), (J, b, J, b)):
            np.add.at(H, (row[i][:, :, None], row[j][:, None, :]), np.einsum("nk,nki,nkj->nij", p, x, y))
        np.add.at(g, row[I], np.einsum("nk,nki,nk->ni", p, a, m))
        np.add.at(g, row[J], np.einsum("nk,nki,nk->ni", p, b, m))
        add_input(Y, es, H, g)
        H, g = H[fixed:, fixed:], g[fixed:]
        while True:
            M = H.copy()
            M[np.diag_indices(len(M))] *= 1 + lam
            d = -sl.cho_solve(sl.cho_factor(M, lower=True, check_finite=False), g, check_finite=False).reshape(-1, 6)
            Yn = Y.copy()
            Yn[fixed // 6:] = Y[fixed // 6:] @ exp6(d)
            new = terms_of(Yn)
            if new[3] <= cost * (1 + 1e-10) or lam > 1e6:
                break
            lam *= 10
        gain = cost - new[3]
        if gain >= 0:
            Y, (es, m, w, cost) = Yn, new
        lam = max(lam / 10, 1e-9)
        if np.abs(d).max() < tol or gain < 1e-6 * cost:
            break
        if k < 10 and raw is None:
            Pr = loosen(es)
            es, m, w, cost = terms_of(Y)
        elif k == 2:                                              # once more with the lever arms of the result
            Pr = [precision(X, Y, ds, law, still)]
            es, m, w, cost = terms_of(Y)
    return Y, {"iterations": k + 1, "cost": cost, "jumps": [int((v > 0).sum()) for v in extra]}


def short(squares, known, im):
    """mean squares over the distances at which neighbours are measured (1, 3, 10 images), in units of the usual error of the images there, position and rotation"""
    first, d = np.zeros(len(im.I), bool), im.b - im.a
    at = [np.concatenate([first, d == q]) for q in LAGS if q <= NEAR and (d == q).any()]
    return [float(np.mean([y[k].mean() / v[k].mean() for k in at])) for y, v in zip(squares, known)]


def correct(X, gap, loops, points, camera, start, raw=None, graph=True):
    """(poses, numbers); camera = law of the images' error, start = everything measured again from the images (the graph of the fifth version), which is the result if the steps of the
    input are worse than the images.  raw: the input before the errors of its single poses were corrected; the growth is read there, because that correction has used the loops.
    graph=False: only the reading, without the graph (for drift_mean.py, which solves its own)"""
    im = Images(X, gap, loops, points)
    usual, given = expected(im, camera)[0], X if raw is None else raw
    kappa = lambda k=slice(None): np.array([math.sqrt(np.median((q / v)[k])) for q, v in zip(usual, im.seen)])
    base, M, still = X, (None, None), (0.0, 0.0)
    if raw is not None:
        y, P, one = im.compare(raw), im.pairs(raw), np.ones(len(usual[0]))
        A = np.stack([one, P.sum(np.diag(im.ds)), P.sum(np.outer(im.ds, im.ds))], 1)
        still = [math.sqrt(fit(q, A, v)[0][0] / 6) for q, v in zip(y, usual)]                               # two poses, three axes
        base, M = smoothed(raw, im, still, kappa(~im.first))
    z = read(base, im, camera, M, still)
    grows = [q["evidence"] > 0 for q in z]
    P = im.pairs(given)
    n = {"read": z, "ratio": short(im.compare(given), usual, im), "share": short([P.sum(covariance(q, im.ds)) for q in z], usual, im), "still": None if raw is None else list(still), "again": False}
    if not any(grows):
        return X.copy(), n
    # Position and rotation drift, and one of them is worse than the images over short distances too: the drift that was read (share) is larger there than the usual error of the images, and it is
    # more than half of the disagreement with the neighbour measurements (ratio; the rest belongs to the images, which may be worse than usual).  Then everything is measured again
    if raw is None and all(grows) and any(s > max(1, r / 2) for r, s in zip(n["ratio"], n["share"])):
        n["again"] = True
        return start, n
    n["law"], n["kappa"] = [q if g else NONE for g, q in zip(grows, z)], kappa()
    n.update(im=im, raw=raw)
    if not graph:
        return X, n
    V, c = solve(X, im, n["law"], n["kappa"], start, raw, still)
    n.update(c)
    return V, n


def again(X, n, loops, start, iters):
    """the same graph with other loops, a few steps from its solution"""
    im = copy.copy(n["im"])
    im.loops = loops
    return solve(X, im, n["law"], n["kappa"], start, n["raw"], n["still"], iters)[0]
