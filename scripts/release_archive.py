"""Assemble and verify the allowlisted, relocatable AMR release archive."""

import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import stat
import tarfile

MANIFEST = "release-manifest.json"
VERSION = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*)?"
ROS_PACKAGES = ("amr_bringup", "amr_description", "amr_simulation")
ROS_COMMANDS = {
    "amr_web_gateway",
    "command_gate",
    "hardware_feedback",
    "laptop_mapping",
    "laptop_mapping_operator",
    "physical_mapping",
    "simulation_profile",
    "simulation_operator",
}
FIXED_PAYLOADS = {
    "firmware/amr_robot_controller.bin",
    "docs/COMMISSIONING.md",
    "docs/release-packaging.md",
}
REQUIRED_PAYLOADS = FIXED_PAYLOADS | {
    "ros/setup.bash",
    "ros/lib/amr_bringup/simulation_profile",
    "ros/lib/amr_bringup/physical_mapping",
    "ros/lib/amr_bringup/amr_web_gateway",
    "ros/share/amr_bringup/web_static/index.html",
    "ros/share/amr_bringup/web_static/asset-manifest.json",
}


def _archive_version(path):
    match = re.fullmatch(rf"amr-({VERSION})\.tar\.gz", path.name)
    if not match:
        raise ValueError("archive name must use amr-<version>.tar.gz")
    return match[1]


def _allowed(name):
    if name in FIXED_PAYLOADS | {"README.md", "firmware/bootloader.bin", "firmware/partition-table.bin"}:
        return True
    if re.fullmatch(
        r"ros/(?:\.colcon_install_layout|(?:local_)?setup\.(?:sh|bash|zsh|ps1)|_local_setup_util_(?:sh|ps1)\.py)",
        name,
    ):
        return True
    if name.startswith("ros/lib/amr_bringup/"):
        return name.removeprefix("ros/lib/amr_bringup/") in ROS_COMMANDS
    if re.fullmatch(r"ros/lib/libamr_(?:mode_profile|bumper_state)\.so(?:\.[0-9]+)*", name):
        return True
    if re.fullmatch(r"ros/lib/python3\.[0-9]+/site-packages/amr_bringup/(?:web_control/)?[A-Za-z0-9_]+\.py", name):
        return True
    if re.fullmatch(r"ros/lib/python3\.[0-9]+/site-packages/config/laptop_mapping\.yaml", name):
        return True
    if re.fullmatch(
        r"ros/lib/python3\.[0-9]+/site-packages/"
        r"amr_bringup-[A-Za-z0-9.-]+\.egg-info/(?:PKG-INFO|zip-safe|[A-Za-z_]+\.txt)",
        name,
    ):
        return True
    parts = PurePosixPath(name).parts
    if parts[:2] != ("ros", "share"):
        return False
    if parts[-1] in ROS_PACKAGES and parts[2:-1] in {
        ("ament_index", "resource_index", "packages"),
        ("ament_index", "resource_index", "parent_prefix_path"),
        ("ament_index", "resource_index", "package_run_dependencies"),
        ("colcon-core", "packages"),
    }:
        return True
    if len(parts) < 4 or parts[2] not in ROS_PACKAGES:
        return False
    remainder = "/".join(parts[3:])
    if re.fullmatch(r"(?:package\.(?:xml|bash|dsv|sh|zsh|ps1)|local_setup\.(?:bash|dsv|fish|sh|zsh|ps1))", remainder):
        return True
    if re.fullmatch(r"(?:hook|environment)/[A-Za-z0-9_]+\.(?:dsv|sh|ps1)", remainder):
        return True
    if re.fullmatch(r"cmake/[A-Za-z0-9_.-]+\.cmake", remainder):
        return True
    if re.fullmatch(r"(?:launch|urdf|worlds|meshes)/[A-Za-z0-9_.-]+\.(?:launch\.py|xacro|urdf|sdf|stl|dae)", remainder):
        return True
    if parts[2] == "amr_bringup" and re.fullmatch(r"web_static/[A-Za-z0-9_.-]+", remainder):
        return True
    return remainder in {
        "config/bridge.yaml",
        "config/hardware.yaml",
        "config/laptop_mapping.yaml",
        "config/laptop_mapping_fixtures.yaml",
        "config/mapping.rviz",
        "config/nav2_planner.yaml",
        "config/physical_mapping.template.yaml",
        "config/slam.yaml",
    }


def _canonical_member(name):
    parts = PurePosixPath(name).parts
    return (
        bool(parts)
        and not PurePosixPath(name).is_absolute()
        and "/".join(parts) == name
        and all(part != ".." for part in parts)
        and "\\" not in name
        and not any(ord(char) < 32 or ord(char) == 127 for char in name)
    )


def _validate_layout(entries):
    missing = REQUIRED_PAYLOADS.difference(entries)
    if missing:
        raise ValueError(f"missing required archive payloads: {', '.join(sorted(missing))}")
    for name, record in entries.items():
        parents = PurePosixPath(name).parents
        if any(str(parent) in entries for parent in parents):
            raise ValueError(f"archive member has a non-directory parent: {name}")
        target = record.get("linkTarget")
        if target is None:
            continue
        if (
            not target
            or posixpath.isabs(target)
            or "\\" in target
            or any(ord(char) < 32 or ord(char) == 127 for char in target)
        ):
            raise ValueError(f"unsafe link in archive: {name}")
        destination = posixpath.normpath(posixpath.join(posixpath.dirname(name), target))
        if destination == ".." or destination.startswith("../"):
            raise ValueError(f"unsafe link in archive: {name}")
        if destination not in entries or "linkTarget" in entries[destination]:
            raise ValueError(f"archive link does not reference an included target file: {name}")
        # Disallow links whose unnormalized traversal would pass through a
        # symlink, a file, or an implicit directory absent from the bundle.
        current = PurePosixPath(name).parent
        for component in target.split("/")[:-1]:
            if component == "..":
                current = current.parent
            elif component not in ("", "."):
                current /= component
            if str(current) != "." and (
                str(current) in entries or not any(candidate.startswith(f"{current}/") for candidate in entries)
            ):
                raise ValueError(f"unsafe link traversal in archive: {name}")


def _digest(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def _file_record(path, mode):
    with path.open("rb") as stream:
        return {"sha256": _digest(stream), "executable": bool(mode & 0o111)}


def _staged_payloads(root):
    entries = {}
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        if not _allowed(name):
            continue
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode):
            entries[name] = {"linkTarget": str(path.readlink())}
        elif stat.S_ISREG(mode):
            entries[name] = _file_record(path, mode)
        else:
            raise ValueError(f"unsupported staged payload type: {name}")
    _validate_layout(entries)
    return entries


def _member(name, mode, size=0):
    entry = tarfile.TarInfo(name)
    entry.mode = mode
    entry.size = size
    return entry


def write_archive(staging_dir, archive, release_inputs):
    """Write a new archive with its internal manifest and return digest evidence."""
    staging = Path(staging_dir)
    archive = Path(archive)
    version = _archive_version(archive)
    entries = _staged_payloads(staging)
    manifest = {
        "version": version,
        "sourceRevision": release_inputs["C4"]["sourceRevision"],
        "providers": release_inputs,
        "payloads": entries,
    }
    manifest_bytes = json.dumps(manifest, sort_keys=True, indent=2).encode() + b"\n"
    with tarfile.open(archive, "x:gz") as output:
        for name, record in entries.items():
            path = staging / name
            if "linkTarget" in record:
                item = _member(name, 0o777)
                item.type = tarfile.SYMTYPE
                item.linkname = record["linkTarget"]
                output.addfile(item)
            else:
                with path.open("rb") as stream:
                    mode = 0o755 if record["executable"] else 0o644
                    output.addfile(_member(name, mode, path.stat().st_size), stream)
        output.addfile(_member(MANIFEST, 0o644, len(manifest_bytes)), io.BytesIO(manifest_bytes))
    with archive.open("rb") as stream:
        return {
            "archiveSha256": _digest(stream),
            "manifestSha256": hashlib.sha256(manifest_bytes).hexdigest(),
        }


def _scan(contents):
    members = {}
    entries = {}
    for member in contents:
        name = member.name
        if not _canonical_member(name) or (name != MANIFEST and not _allowed(name)):
            raise ValueError(f"unsafe member or unapproved payload: {name!r}")
        if name in members:
            raise ValueError(f"duplicate member in archive: {name}")
        members[name] = member
        if member.type == tarfile.SYMTYPE and name != MANIFEST and member.size == 0:
            entries[name] = {"linkTarget": member.linkname}
        elif member.type == tarfile.REGTYPE and member.mode in {0o644, 0o755}:
            if name != MANIFEST:
                with contents.extractfile(member) as stream:
                    entries[name] = {"sha256": _digest(stream), "executable": member.mode == 0o755}
        else:
            raise ValueError(f"unsupported archive member type or mode: {name}")
    _validate_layout(entries)
    if MANIFEST not in members:
        raise ValueError("internal release manifest is missing")
    return members, entries


def verify_archive(archive, evidence, *, destination=None):
    """Verify the archive and its manifest before optionally extracting it."""
    archive = Path(archive)
    with archive.open("rb") as stream:
        if _digest(stream) != evidence.get("archiveSha256"):
            raise ValueError("archive digest mismatch")
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r:gz") as contents:
            members, entries = _scan(contents)
            with contents.extractfile(members[MANIFEST]) as manifest_stream:
                data = manifest_stream.read()
            if hashlib.sha256(data).hexdigest() != evidence.get("manifestSha256"):
                raise ValueError("manifest digest mismatch")
            manifest = json.loads(data)
            if (
                not isinstance(manifest, dict)
                or manifest.get("version") != _archive_version(archive)
                or manifest.get("payloads") != entries
            ):
                raise ValueError("release manifest does not describe the verified archive payloads")
            if destination is not None:
                target = Path(destination)
                target.mkdir()
                contents.extractall(target, members.values(), filter="data")
    return manifest
