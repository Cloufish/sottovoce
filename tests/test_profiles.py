from whisperx_transcriber.profiles import Profile, owner_of_folder, path_key, profile_for

FR = Profile("French", "fr", [r"\\nas\media\French", r"C:\Books\French"])
MIXED = Profile("Mixed", None, [r"\\nas\media\French\Course"])


def test_most_specific_folder_wins():
    assert profile_for(r"\\nas\media\French\a.mp3", [FR, MIXED]) is FR
    assert profile_for(r"\\nas\media\French\Course\1\a.mp3", [FR, MIXED]) is MIXED
    assert profile_for(r"\\nas\media\French\Course\1\a.mp3", [MIXED, FR]) is MIXED


def test_similar_folder_name_is_not_inside():
    assert profile_for(r"C:\Books\French2\a.mp3", [FR]) is None


def test_case_and_slashes_do_not_matter():
    assert profile_for("//NAS/media/french/a.mp3", [FR]) is FR
    assert path_key("C:/Books/French/") == path_key(r"c:\books\french")


def test_drive_root_as_folder():
    root = Profile("All", "de", ["D:\\"])
    assert profile_for(r"D:\x\a.mp3", [root]) is root


def test_owner_of_folder_is_exact():
    assert owner_of_folder("c:/books/french", [FR, MIXED]) is FR
    assert owner_of_folder(r"C:\Books\French\Sub", [FR, MIXED]) is None
