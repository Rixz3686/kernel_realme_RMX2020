#!/usr/bin/env python3
"""Patch Realme C3 (RMX2020) 4.14 kernel source for KernelSU Next manual hooks."""

from pathlib import Path
import re


def patch_file(path: Path, marker: str, replacements: list[tuple[str, str]]) -> None:
    """Apply idempotent anchor replacements to a kernel source file."""
    text = path.read_text(encoding="utf-8")
    if marker in text:
        print(f"[skip] {path} already patched")
        return

    for anchor, updated in replacements:
        if anchor not in text:
            raise RuntimeError(f"Anchor not found in {path}: {anchor!r}")
        text = text.replace(anchor, updated, 1)

    path.write_text(text, encoding="utf-8")
    print(f"[ok] patched {path}")


def patch_exec() -> None:
    patch_file(
        Path("fs/exec.c"),
        "ksu_handle_execveat",
        [
            (
                "static int do_execveat_common(int fd, struct filename *filename,",
                "#ifdef CONFIG_KSU\n"
                "extern bool ksu_execveat_hook __read_mostly;\n"
                "extern int ksu_handle_execveat(int *fd, struct filename **filename_ptr,\n"
                "\t\t\t       void *argv, void *envp, int *flags);\n"
                "extern int ksu_handle_execveat_sucompat(int *fd, struct filename **filename_ptr,\n"
                "\t\t\t\t\tvoid *argv, void *envp, int *flags);\n"
                "#endif\n"
                "static int do_execveat_common(int fd, struct filename *filename,",
            ),
            (
                "\tif (IS_ERR(filename))\n\t\treturn PTR_ERR(filename);",
                "\tif (IS_ERR(filename))\n\t\treturn PTR_ERR(filename);\n\n"
                "#ifdef CONFIG_KSU\n"
                "\tif (unlikely(ksu_execveat_hook))\n"
                "\t\tksu_handle_execveat(&fd, &filename, &argv, &envp, &flags);\n"
                "\telse\n"
                "\t\tksu_handle_execveat_sucompat(&fd, &filename, &argv, &envp, &flags);\n"
                "#endif",
            ),
        ],
    )


def patch_open() -> None:
    patch_file(
        Path("fs/open.c"),
        "ksu_handle_faccessat",
        [
            (
                "SYSCALL_DEFINE3(faccessat, int, dfd, const char __user *, filename, int, mode)",
                "#ifdef CONFIG_KSU\n"
                "extern int ksu_handle_faccessat(int *dfd, const char __user **filename_user,\n"
                "\t\t\t\tint *mode, int *flags);\n"
                "#endif\n"
                "SYSCALL_DEFINE3(faccessat, int, dfd, const char __user *, filename, int, mode)",
            ),
            (
                "\tif (mode & ~S_IRWXO)\t/* where's F_OK, X_OK, W_OK, R_OK? */",
                "#ifdef CONFIG_KSU\n"
                "\tksu_handle_faccessat(&dfd, &filename, &mode, NULL);\n"
                "#endif\n\n"
                "\tif (mode & ~S_IRWXO)\t/* where's F_OK, X_OK, W_OK, R_OK? */",
            ),
        ],
    )


def patch_read_write() -> None:
    patch_file(
        Path("fs/read_write.c"),
        "ksu_handle_vfs_read",
        [
            (
                "ssize_t vfs_read(struct file *file, char __user *buf, size_t count, loff_t *pos)",
                "#ifdef CONFIG_KSU\n"
                "extern bool ksu_vfs_read_hook __read_mostly;\n"
                "extern int ksu_handle_vfs_read(struct file **file_ptr, char __user **buf_ptr,\n"
                "\t\t\t       size_t *count_ptr, loff_t **pos);\n"
                "#endif\n"
                "ssize_t vfs_read(struct file *file, char __user *buf, size_t count, loff_t *pos)",
            ),
            (
                "ssize_t vfs_read(struct file *file, char __user *buf, size_t count, loff_t *pos)\n{\n\tssize_t ret;",
                "ssize_t vfs_read(struct file *file, char __user *buf, size_t count, loff_t *pos)\n{\n\tssize_t ret;\n\n"
                "#ifdef CONFIG_KSU\n"
                "\tif (unlikely(ksu_vfs_read_hook))\n"
                "\t\tksu_handle_vfs_read(&file, &buf, &count, &pos);\n"
                "#endif",
            ),
        ],
    )


def patch_stat() -> None:
    patch_file(
        Path("fs/stat.c"),
        "ksu_handle_stat",
        [
            (
                "int vfs_statx(int dfd, const char __user *filename, int flags,",
                "#ifdef CONFIG_KSU\n"
                "extern int ksu_handle_stat(int *dfd, const char __user **filename_user, int *flags);\n"
                "#endif\n"
                "int vfs_statx(int dfd, const char __user *filename, int flags,",
            ),
            (
                "\tunsigned int lookup_flags = LOOKUP_FOLLOW | LOOKUP_AUTOMOUNT;",
                "\tunsigned int lookup_flags = LOOKUP_FOLLOW | LOOKUP_AUTOMOUNT;\n\n"
                "#ifdef CONFIG_KSU\n"
                "\tksu_handle_stat(&dfd, &filename, &flags);\n"
                "#endif",
            ),
        ],
    )


def patch_input() -> None:
    patch_file(
        Path("drivers/input/input.c"),
        "ksu_handle_input_handle_event",
        [
            (
                "void input_event(struct input_dev *dev,",
                "#ifdef CONFIG_KSU\n"
                "extern bool ksu_input_hook __read_mostly;\n"
                "extern int ksu_handle_input_handle_event(unsigned int *type, unsigned int *code,\n"
                "\t\t\t\t\t int *value);\n"
                "#endif\n"
                "void input_event(struct input_dev *dev,",
            ),
            (
                "void input_event(struct input_dev *dev,\n"
                "\t\t unsigned int type, unsigned int code, int value)\n"
                "{\n"
                "\tunsigned long flags;",
                "void input_event(struct input_dev *dev,\n"
                "\t\t unsigned int type, unsigned int code, int value)\n"
                "{\n"
                "\tunsigned long flags;\n\n"
                "#ifdef CONFIG_KSU\n"
                "\tif (unlikely(ksu_input_hook))\n"
                "\t\tksu_handle_input_handle_event(&type, &code, &value);\n"
                "#endif",
            ),
        ],
    )


def patch_reboot() -> None:
    patch_file(
        Path("kernel/reboot.c"),
        "ksu_handle_sys_reboot",
        [
            (
                "SYSCALL_DEFINE4(reboot, int, magic1, int, magic2, unsigned int, cmd,",
                "#ifdef CONFIG_KSU\n"
                "extern int ksu_handle_sys_reboot(int magic1, int magic2, unsigned int cmd,\n"
                "\t\t\t\t void __user **arg);\n"
                "#endif\n"
                "SYSCALL_DEFINE4(reboot, int, magic1, int, magic2, unsigned int, cmd,",
            ),
            (
                "\t/* We only trust the superuser with rebooting the system. */",
                "#ifdef CONFIG_KSU\n"
                "\tksu_handle_sys_reboot(magic1, magic2, cmd, &arg);\n"
                "#endif\n\n"
                "\t/* We only trust the superuser with rebooting the system. */",
            ),
        ],
    )


def patch_namespace() -> None:
    patch_file(
        Path("fs/namespace.c"),
        "int path_umount(",
        [
            (
                "SYSCALL_DEFINE2(umount, char __user *, name, int, flags)",
                "static int can_umount(const struct path *path, int flags)\n"
                "{\n"
                "\tstruct mount *mnt = real_mount(path->mnt);\n\n"
                "\tif (!may_mount())\n"
                "\t\treturn -EPERM;\n"
                "\tif (path->dentry != path->mnt->mnt_root)\n"
                "\t\treturn -EINVAL;\n"
                "\tif (!check_mnt(mnt))\n"
                "\t\treturn -EINVAL;\n"
                "\tif (mnt->mnt.mnt_flags & MNT_LOCKED)\n"
                "\t\treturn -EINVAL;\n"
                "\tif (flags & MNT_FORCE && !capable(CAP_SYS_ADMIN))\n"
                "\t\treturn -EPERM;\n"
                "\treturn 0;\n"
                "}\n\n"
                "int path_umount(struct path *path, int flags)\n"
                "{\n"
                "\tstruct mount *mnt = real_mount(path->mnt);\n"
                "\tint ret;\n\n"
                "\tret = can_umount(path, flags);\n"
                "\tif (!ret)\n"
                "\t\tret = do_umount(mnt, flags);\n\n"
                "\tdput(path->dentry);\n"
                "\tmntput_no_expire(mnt);\n"
                "\treturn ret;\n"
                "}\n\n"
                "SYSCALL_DEFINE2(umount, char __user *, name, int, flags)",
            ),
        ],
    )


def patch_defconfig() -> None:
    defconfig = Path("arch/arm64/configs/RMX2020_defconfig")
    text = defconfig.read_text(encoding="utf-8")

    localversion = 'CONFIG_LOCALVERSION="-S.T.R.O.M.-V1"'
    if re.search(r"^CONFIG_LOCALVERSION=.*$", text, flags=re.MULTILINE):
        text = re.sub(r"^CONFIG_LOCALVERSION=.*$", localversion, text, count=1, flags=re.MULTILINE)
    else:
        if not text.endswith("\n"):
            text += "\n"
        text += localversion + "\n"

    text = re.sub(
        r"^CONFIG_LOCALVERSION_AUTO=y$",
        "# CONFIG_LOCALVERSION_AUTO is not set",
        text,
        flags=re.MULTILINE,
    )

    additions = []
    for opt in ("CONFIG_KSU=y", "CONFIG_KSU_KPROBES_HOOK=n"):
        if opt not in text:
            additions.append(opt)
    if additions:
        if not text.endswith("\n"):
            text += "\n"
        text += "\n".join(additions) + "\n"

    defconfig.write_text(text, encoding="utf-8")
    print(f"[ok] updated {defconfig}")


def main() -> None:
    patch_exec()
    patch_open()
    patch_read_write()
    patch_stat()
    patch_input()
    patch_reboot()
    patch_namespace()
    patch_defconfig()


if __name__ == "__main__":
    main()
