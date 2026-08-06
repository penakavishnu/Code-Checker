from git import Repo


def get_repo():
    #Returns the current Git repository.
    return Repo(search_parent_directories=True)


def get_previous_version(file_path):
    #Returns the file content from the previous commit (HEAD).

    repo = get_repo()

    try:
        return repo.git.show(f"HEAD:{file_path}")
    except Exception as e:
        raise Exception(
            f"Unable to read previous version of {file_path}\n{e}"
        )


def get_diff(file_path):
    #Returns git's actual unified diff for a file (changed lines + a few lines of surrounding context) instead of the full file content.This keeps large files cheap to review -- only the changed hunks are sent, not the whole file. Falls back to treating the whole file as new content if it isn't tracked in HEAD yet.

    repo = get_repo()

    try:
        diff_text = repo.git.diff("HEAD", "--", file_path)
    except Exception as e:
        raise Exception(
            f"Unable to diff {file_path}\n{e}"
        )

    if diff_text:
        return diff_text

    # No diff against HEAD -- likely a new/untracked file.
    # Treat the entire current content as the "diff" in that case.
    try:
        current_content = get_current_version(file_path)
        return f"[New file, not present in previous commit]\n{current_content}"
    except Exception:
        return ""


def get_current_version(file_path):
    #Returns the current working copy.


    with open(file_path, "r", encoding="utf-8") as file:
        return file.read()


def get_modified_files():
    #Returns all modified files.

    repo = get_repo()

    return [
        item.a_path
        for item in repo.index.diff(None)
    ]