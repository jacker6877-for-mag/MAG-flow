"""2D quasi-static FD solver for (coupled) microstrip over a ground plane.
Half-domain with symmetry: odd mode -> V=0 on symmetry line, even -> Neumann.
Units mm. Returns Z0 (single), Zodd/Zeven/Zdiff (pair).
shortcut: uniform grid + closed box, error ~1-3 %, confirm with fab calculator before ordering.
"""
import sys
import numpy as np

C0 = 299792458.0
EPS0 = 8.854187817e-12


def solve(eps_map, cond_mask, cond_v, sym, iters=20000, tol=2e-6):
    ny, nx = eps_map.shape
    V = np.where(cond_mask, cond_v, 0.0)
    # face permittivities
    eE = np.zeros_like(eps_map); eW = np.zeros_like(eps_map)
    eN = np.zeros_like(eps_map); eS = np.zeros_like(eps_map)
    eE[:, :-1] = 0.5 * (eps_map[:, :-1] + eps_map[:, 1:])
    eW[:, 1:] = eE[:, :-1]
    eN[:-1, :] = 0.5 * (eps_map[:-1, :] + eps_map[1:, :])  # row+1 = up
    eS[1:, :] = eN[:-1, :]
    if sym == 'even':  # Neumann at column 0: mirror
        eW[:, 0] = eE[:, 0]
    den = eE + eW + eN + eS
    den[den == 0] = 1
    free = ~cond_mask
    free[0, :] = False  # ground plane row (y=0) V=0
    free[-1, :] = False  # top box V=0
    free[:, -1] = False  # right box V=0
    if sym == 'odd':
        free[:, 0] = False  # symmetry line V=0
    yy, xx = np.indices(V.shape)
    red = free & ((yy + xx) % 2 == 0)
    blk = free & ((yy + xx) % 2 == 1)
    w = 1.95
    for it in range(iters):
        maxd = 0.0
        for m in (red, blk):
            Vp = np.pad(V, 1, mode='edge')
            VE = Vp[1:-1, 2:]
            VW = Vp[1:-1, :-2]
            if sym == 'even':
                VW = VW.copy(); VW[:, 0] = V[:, 1]
            VN = Vp[2:, 1:-1]
            VS = Vp[:-2, 1:-1]
            new = (eE * VE + eW * VW + eN * VN + eS * VS) / den
            d = (new - V)[m]
            V[m] += w * d
            maxd = max(maxd, np.abs(d).max())
        if maxd < tol:
            break
    return V, eE, eN


def energy(V, eE, eN, dx):
    # W per unit length (J/m) with V in volts; dx cancels in 2D (grad^2 * area)
    gx = (V[:, 1:] - V[:, :-1])
    gy = (V[1:, :] - V[:-1, :])
    return 0.5 * EPS0 * ((eE[:, :-1] * gx ** 2).sum() + (eN[:-1, :] * gy ** 2).sum())


def build(W, S, h, t, er, mask_t, mask_er, dx, half_w=2.0, top=1.5, single=False):
    nx = int(round(half_w / dx)); ny = int(round(top / dx))
    eps = np.ones((ny, nx))
    nh = int(round(h / dx)); nt = max(1, int(round(t / dx)))
    eps[:nh, :] = er
    # trace columns
    if single:
        x0 = 0; x1 = int(round(W / 2 / dx))
    else:
        x0 = int(round(S / 2 / dx)); x1 = x0 + int(round(W / dx))
    cond = np.zeros((ny, nx), bool)
    cond[nh:nh + nt + 1, x0:x1 + 1] = True
    nm = int(round(mask_t / dx))
    if nm > 0:
        m = np.zeros((ny, nx), bool)
        m[nh:nh + nt + 1 + nm, :] = True  # conformal-ish slab over traces and gaps
        eps[m & ~cond] = mask_er
    return eps, cond


def z_mode(W, S, h, t, er, mask_t, mask_er, dx, sym, single=False):
    eps, cond = build(W, S, h, t, er, mask_t, mask_er, dx, single=single)
    Vd, eE, eN = solve(eps, cond, 1.0, sym)
    Cd = 2 * energy(Vd, eE, eN, dx) * 2  # x2 for mirrored half -> per line (both halves), then /1V^2
    epsa = np.ones_like(eps)
    Va, eEa, eNa = solve(epsa, cond, 1.0, sym)
    Ca = 2 * energy(Va, eEa, eNa, dx) * 2
    # For pair: energy over full domain counts both lines -> per-line C = full/2
    if not single:
        Cd /= 2; Ca /= 2
    Z = 1 / (C0 * np.sqrt(Cd * Ca))
    return Z, Cd / Ca


if __name__ == '__main__':
    h, t, er = 0.2104, 0.035, 4.4  # JLC04161H-7628 L1->L2
    mask_t, mask_er = float(sys.argv[1]), 3.8
    W, S = float(sys.argv[2]), float(sys.argv[3])
    dx = 0.005
    Zo, _ = z_mode(W, S, h, t, er, mask_t, mask_er, dx, 'odd')
    Ze, _ = z_mode(W, S, h, t, er, mask_t, mask_er, dx, 'even')
    print(f'mask={mask_t} W={W} S={S}: Zodd={Zo:.1f} Zeven={Ze:.1f} Zdiff={2*Zo:.1f} Zcm={Ze/2:.1f}', flush=True)
