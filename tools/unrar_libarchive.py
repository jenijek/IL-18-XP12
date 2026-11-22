import ctypes, sys, os
la = ctypes.CDLL("libarchive.so.13")
la.archive_read_new.restype = ctypes.c_void_p
la.archive_entry_pathname_w.restype = ctypes.c_wchar_p
la.archive_entry_pathname.restype = ctypes.c_char_p
la.archive_entry_size.restype = ctypes.c_int64
la.archive_entry_filetype.restype = ctypes.c_uint
la.archive_error_string.restype = ctypes.c_char_p
for f in ("archive_read_support_format_all","archive_read_support_filter_all","archive_read_next_header","archive_read_data","archive_read_open_filename","archive_read_data_skip","archive_read_free"):
    getattr(la,f).argtypes=None
src, dst, mode = sys.argv[1], sys.argv[2], sys.argv[3]  # mode: list | extract
prefix = sys.argv[4] if len(sys.argv)>4 else ""
a = ctypes.c_void_p(la.archive_read_new())
la.archive_read_support_format_all(a); la.archive_read_support_filter_all(a)
if la.archive_read_open_filename(a, src.encode(), 1<<20) != 0:
    print(la.archive_error_string(a)); sys.exit(1)
e = ctypes.c_void_p()
buf = ctypes.create_string_buffer(1<<20)
while True:
    r = la.archive_read_next_header(a, ctypes.byref(e))
    if r == 1: break
    if r < -10: print("ERR", la.archive_error_string(a)); break
    p = la.archive_entry_pathname_w(e) or la.archive_entry_pathname(e).decode("cp866","replace")
    p = p.replace("\\","/")
    sz = la.archive_entry_size(e); ft = la.archive_entry_filetype(e)
    if mode == "list":
        print(f"{sz:>12} {p}"); la.archive_read_data_skip(a); continue
    if not p.startswith(prefix) or ft == 0o040000:
        la.archive_read_data_skip(a); continue
    out = os.path.join(dst, p)
    if os.path.relpath(os.path.abspath(out), os.path.abspath(dst)).startswith(".."): la.archive_read_data_skip(a); continue
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out,"wb") as fh:
        while True:
            n = la.archive_read_data(a, buf, len(buf))
            if n <= 0: break
            fh.write(buf.raw[:n])
la.archive_read_free(a)
