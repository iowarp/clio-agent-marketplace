"""Find interior pores in a CT slice stack and write one label block per pore.

Labels in each block: 0 outside the body, 1 material, 2 void. NRRD header carries
segments for the mesher. Every scan-specific value is an argument.
"""
import argparse, glob, gzip, json, os, time
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from concurrent.futures import ThreadPoolExecutor

ap = argparse.ArgumentParser()
ap.add_argument("--src", required=True, help="folder of TIFF slices")
ap.add_argument("--pixel_size", type=float, required=True, help="micrometres")
ap.add_argument("--part_thr", type=float, required=True, help="grey level separating part from air")
ap.add_argument("--nworkers", type=int, default=8)
ap.add_argument("--frac", type=float, default=0.7)
ap.add_argument("--frac_delta", type=float, default=0.1)
ap.add_argument("--min_voxels", type=int, default=27)
ap.add_argument("--min_depth", type=int, default=10)
ap.add_argument("--half", type=int, default=40)
ap.add_argument("--out", default=".")
a = ap.parse_args()
t0 = time.time()
os.makedirs(a.out, exist_ok=True)


def log(*x):
    print(round(time.time() - t0, 1), *x, flush=True)


files = sorted(glob.glob(os.path.join(a.src, "*.tif*")))
if not files:
    raise SystemExit("no TIFF slices in " + a.src)
first = np.array(Image.open(files[0]))
vol = np.empty((len(files),) + first.shape, dtype=first.dtype)


def rd(i):
    vol[i] = np.array(Image.open(files[i]))


with ThreadPoolExecutor(a.nworkers) as ex:
    list(ex.map(rd, range(len(files))))
Z, Y, X = vol.shape
log("loaded", vol.shape, vol.dtype)
STEP = 32
med = np.empty_like(vol)


def medwork(z0):
    z1 = min(z0 + STEP, Z); lo = max(z0 - 1, 0); hi = min(z1 + 1, Z)
    r = ndi.median_filter(vol[lo:hi], size=3, mode="nearest")
    med[z0:z1] = r[z0 - lo:z1 - lo]


with ThreadPoolExecutor(a.nworkers) as ex:
    list(ex.map(medwork, range(0, Z, STEP)))
log("median3d done")

# body mask and depth on a 2x downsampled copy
md = med[::2, ::2, ::2]
ti = md > a.part_thr
lab2, n2 = ndi.label(ti)
sz = np.bincount(lab2.ravel()); sz[0] = 0
ti = ndi.binary_fill_holes(lab2 == sz.argmax()); del lab2
depth2 = np.clip(ndi.distance_transform_edt(ti) * 2.0, 0, 250).astype(np.uint8)
depthfull = depth2.repeat(2, 0).repeat(2, 1).repeat(2, 2)[:Z, :Y, :X]
del depth2
bm = ((md > a.part_thr) & ti & (depthfull[::2, ::2, ::2][:md.shape[0], :md.shape[1], :md.shape[2]] >= 3)).astype(np.float32)
num = ndi.gaussian_filter(md.astype(np.float32) * bm, 6.0)
den = ndi.gaussian_filter(bm, 6.0)
glob_level = float(np.median(md[bm > 0]))
level2 = np.where(den > 0.05, num / np.maximum(den, 1e-3), glob_level).astype(np.float32)
del num, den, bm, md


def level_slab(z0, z1):
    l = level2[z0 // 2:(z1 + 1) // 2 + 1].repeat(2, 0)[:z1 - z0]
    return l.repeat(2, 1).repeat(2, 2)[:, :Y, :X]


log("body and level done")


def candidates(frac):
    void = np.zeros(vol.shape, bool)
    for z0 in range(0, Z, STEP):
        z1 = min(z0 + STEP, Z)
        void[z0:z1] = (med[z0:z1] < frac * level_slab(z0, z1)) & (depthfull[z0:z1] >= 2)
    return void


def kept_count(void):
    lab_, n_ = ndi.label(void)
    s_ = np.bincount(lab_.ravel(), minlength=n_ + 1); s_[0] = 0
    m_ = np.asarray(ndi.minimum(depthfull, lab_, index=np.arange(1, n_ + 1)))
    k_ = (m_ >= a.min_depth) & (s_[1:] >= a.min_voxels)
    return int(k_.sum()), int(s_[1:][k_].sum())


sens = {}
for fr in (a.frac - a.frac_delta, a.frac + a.frac_delta):
    n_k, v_k = kept_count(candidates(fr))
    sens["%.2f" % fr] = dict(kept_pores=n_k, void_voxels=v_k)
    log("sensitivity frac", fr, n_k, v_k)

void = candidates(a.frac)
lab, n = ndi.label(void)
sizes = np.bincount(lab.ravel(), minlength=n + 1); sizes[0] = 0
mind = np.asarray(ndi.minimum(depthfull, lab, index=np.arange(1, n + 1)))
keep = (mind >= a.min_depth) & (sizes[1:] >= a.min_voxels)
ids = [int(i) + 1 for i in np.nonzero(keep)[0]]
log("components", n, "kept", len(ids))
objs = ndi.find_objects(lab)

# preprocessing check image: three depths, body outline green, candidate voids red
tiles = []
for zi in (Z // 4, Z // 2, 3 * Z // 4):
    g_ = np.clip(vol[zi].astype(np.float32) / max(float(np.percentile(vol[zi], 99.5)), 1.0), 0, 1)
    rgb = np.stack([g_] * 3, -1)
    bd = depthfull[zi] > 0
    rgb[bd ^ ndi.binary_erosion(bd)] = [0, 1, 0]
    rgb[void[zi]] = [1, 0, 0]
    s = max(1, max(Y, X) // 400)
    tiles.append((rgb[::s, ::s] * 255).astype(np.uint8))
h_ = min(t.shape[0] for t in tiles); w_ = min(t.shape[1] for t in tiles)
Image.fromarray(np.concatenate([t[:h_, :w_] for t in tiles], 1)).save(os.path.join(a.out, "preprocess_check.png"))
del void


def write_nrrd(path, arr_zyx, sp):
    h = ("NRRD0004\ntype: uint8\ndimension: 3\nspace: left-posterior-superior\nsizes: %d %d %d\n"
         "space directions: (%g,0,0) (0,%g,0) (0,0,%g)\nkinds: domain domain domain\nendian: little\n"
         "encoding: gzip\nspace origin: (0,0,0)\n"
         "segments:={\"1\": \"material\", \"2\": \"void\"}\n\n") % (arr_zyx.shape[2], arr_zyx.shape[1], arr_zyx.shape[0], sp, sp, sp)
    with open(path, "wb") as f:
        f.write(h.encode())
        f.write(gzip.compress(np.ascontiguousarray(arr_zyx).tobytes(), 3))


grey_max = float(np.percentile(vol[Z // 2], 99.5))


def render(plane, m, up=4):
    g_ = np.clip(plane / grey_max, 0, 1); rgb = np.stack([g_] * 3, -1)
    rgb[m ^ ndi.binary_erosion(m)] = [1, 0, 0]
    return (rgb.repeat(up, 0).repeat(up, 1) * 255).astype(np.uint8)


sp_mm = a.pixel_size / 1000.0
rows = []; gallery = []
ids.sort(key=lambda L: -sizes[L])
for k, L in enumerate(ids):
    sl = objs[L - 1]
    mk = lab[sl] == L
    cz, cy, cx = [float(c) + s.start for c, s in zip(ndi.center_of_mass(mk), sl)]
    zc, yc, xc = int(round(cz)), int(round(cy)), int(round(cx))
    ext = max(s.stop - s.start for s in sl)
    dmin = int(mind[L - 1])
    half = int(max(min(a.half, dmin + ext // 2 - 2), ext // 2 + 8))
    lo = [max(c - half, 0) for c in (zc, yc, xc)]
    hi = [min(c + half, d) for c, d in zip((zc, yc, xc), (Z, Y, X))]
    bs = tuple(slice(l, h) for l, h in zip(lo, hi))
    body = depthfull[bs] > 0
    blk = np.where(body, 1, 0).astype(np.uint8)
    pore = lab[bs] > 0
    blk[pore & body] = 2
    own = lab[bs] == L
    name = "pore%02d_L%d" % (k, L)
    write_nrrd(os.path.join(a.out, name + ".nrrd"), blk, sp_mm)
    rows.append(dict(name=name, label=L, voxels=int(sizes[L]), eqdiam_um=float((6 * sizes[L] / np.pi) ** (1 / 3) * a.pixel_size),
                     min_depth_vox=dmin, centre_zyx=[cz, cy, cx], block_lo_zyx=lo, block_shape_zyx=list(blk.shape),
                     outside_body_frac=float(1 - body.mean()),
                     pores_in_block=int(len(np.unique(lab[bs][pore]))),
                     mean_raw_grey=float(vol[sl][mk].mean())))
    if k < 20:
        sv = vol[bs]
        zi, yi, xi = zc - lo[0], yc - lo[1], xc - lo[2]

        def crop(p, m, c0, c1):
            r0 = int(min(max(c0 - 24, 0), max(p.shape[0] - 48, 0))); r1 = int(min(max(c1 - 24, 0), max(p.shape[1] - 48, 0)))
            return render(p[r0:r0 + 48, r1:r1 + 48], m[r0:r0 + 48, r1:r1 + 48])

        t3 = [crop(sv[zi], own[zi], yi, xi), crop(sv[:, yi, :], own[:, yi, :], zi, xi), crop(sv[:, :, xi], own[:, :, xi], zi, yi)]
        gallery.append(np.concatenate([np.pad(t[:192, :192], ((0, 192 - min(t.shape[0], 192)), (0, 192 - min(t.shape[1], 192)), (0, 0))) for t in t3], 1))
if gallery:
    cols = []
    for i in range(0, len(gallery), 5):
        grp = gallery[i:i + 5]
        while len(grp) < 5:
            grp.append(np.zeros_like(gallery[0]))
        cols.append(np.concatenate(grp, 0))
    Image.fromarray(np.concatenate(cols, 1)).save(os.path.join(a.out, "kept_pores_gallery.png"))
json.dump(dict(shape_zyx=[Z, Y, X], pixel_size_um=a.pixel_size, part_thr=a.part_thr, frac=a.frac, frac_delta=a.frac_delta,
               min_voxels=a.min_voxels, min_depth=a.min_depth, global_level=glob_level, n_components=int(n), n_kept=len(ids),
               sensitivity=sens, pores=rows, runtime_s=round(time.time() - t0, 1)),
          open(os.path.join(a.out, "pore_blocks.json"), "w"))
log("done")
