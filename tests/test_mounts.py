from whisperx_transcriber.mounts import Mount, parse_fstab, parse_mounts, to_linux, to_windows

PROC = r"""drivers on /x type 9p
none /usr/lib/modules overlay rw 0 0
/dev/sdd / ext4 rw,relatime 0 0
drivers /usr/lib/wsl/drivers 9p ro,nosuid,aname=drivers;fmask=222 0 0
C:\134 /mnt/c 9p rw,noatime,aname=drvfs;path=C:\;uid=1000;gid=1000,trans=fd 0 0
\134\134nas\134media /media/media 9p rw,relatime,aname=drvfs;path=UNC\nas\media;uid=1000,trans=fd 0 0
\134\134nas\134media\134Films /media/films 9p rw,relatime,aname=drvfs;path=UNC\nas\media\Films,trans=fd 0 0
\134\134nas\134My\040Books /media/My\040Books 9p rw,aname=drvfs;path=UNC\nas\My\040Books,trans=fd 0 0
"""
MOUNTS = parse_mounts(PROC)


def test_only_windows_mounts_are_kept():
    assert MOUNTS == [Mount("C:\\", "/mnt/c"), Mount(r"\\nas\media", "/media/media"),
                      Mount(r"\\nas\media\Films", "/media/films"), Mount(r"\\nas\My Books", "/media/My Books")]


def test_drive():
    assert to_linux(r"C:\Users\me\été #1.mp3", MOUNTS) == "/mnt/c/Users/me/été #1.mp3"
    assert to_linux("c:/Users/me/a.mp3", MOUNTS) == "/mnt/c/Users/me/a.mp3"
    assert to_linux("C:\\", MOUNTS) == "/mnt/c"


def test_share_and_longest_match():
    assert to_linux(r"\\NAS\media\French\a.mp3", MOUNTS) == "/media/media/French/a.mp3"
    assert to_linux(r"\\nas\media\Films\a.mkv", MOUNTS) == "/media/films/a.mkv"
    assert to_linux(r"\\nas\My Books\a.m4b", MOUNTS) == "/media/My Books/a.m4b"


def test_similar_share_does_not_match():
    assert to_linux(r"\\nas\media2\a.mp3", MOUNTS) is None
    assert to_linux(r"G:\My Drive\a.mp3", MOUNTS) is None


def test_back_to_windows():
    for path in (r"C:\a\b.mp3", r"\\nas\media\French\a.mp3", r"\\nas\media\Films\a.mkv"):
        assert to_windows(to_linux(path, MOUNTS), MOUNTS) == path
    assert to_windows("/media/media", MOUNTS) == r"\\nas\media"
    assert to_windows("/home/me/a.mp3", MOUNTS) is None


def test_fstab():
    text = "# comment\nLABEL=root / ext4 defaults 0 1\n\n" \
           "\\\\100.64.0.1\\media /media/media drvfs defaults,uid=1000 0 0\n" \
           "//nas/My\\040Books /media/books drvfs defaults 0 0\nD: /mnt/d drvfs defaults 0 0\n"
    assert parse_fstab(text) == [Mount(r"\\100.64.0.1\media", "/media/media"),
                                 Mount(r"\\nas\My Books", "/media/books"), Mount("D:\\", "/mnt/d")]
