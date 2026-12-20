"""s06t: snapshot of every file under the WP4 v2 output root, for the before/after comparison around the test scoring.
Files <= 64 MB: sha256; larger files (checkpoints, plys): size + mtime_ns.  Follows the outputs/ link, not links inside it
(links are recorded with their target).  Usage: python s06t_snapshot.py <outputs> <out.json>"""
import hashlib, json, os, sys, time

LIMIT = 64 << 20


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main(root, out):
    root = os.path.realpath(root)
    t0 = time.time()
    files, links = {}, {}
    for d, dirs, fs in os.walk(root):
        for x in list(dirs):
            if os.path.islink(os.path.join(d, x)):
                links[os.path.relpath(os.path.join(d, x), root)] = os.readlink(os.path.join(d, x))
                dirs.remove(x)
        for f in fs:
            p = os.path.join(d, f)
            rel = os.path.relpath(p, root)
            if os.path.islink(p):
                links[rel] = os.readlink(p)
                continue
            st = os.stat(p)
            files[rel] = sha(p) if st.st_size <= LIMIT else "size=%d,mtime_ns=%d" % (st.st_size, st.st_mtime_ns)
    with open(out, "w") as fh:
        json.dump({"root": root, "time": time.strftime("%F %T"), "limit_bytes": LIMIT, "files": files, "links": links}, fh)
    print("snapshot: %d files, %d links, %.0f s" % (len(files), len(links), time.time() - t0))


if __name__ == "__main__":
    main(*sys.argv[1:3])
