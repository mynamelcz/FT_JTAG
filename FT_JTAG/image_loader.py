"""
Image parsing helpers for AI-driven program download workflows.

This module keeps image parsing independent from transport logic so the same
workflow can be used from Python scripts, the HTTP API, or future agents.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


ELF_MAGIC = b"\x7fELF"
PT_LOAD = 1


@dataclass
class ImageSegment:
    address: int
    data: bytes
    flags: int = 0

    @property
    def size(self) -> int:
        return len(self.data)

    def to_dict(self) -> dict:
        return {
            "address": self.address,
            "address_hex": f"0x{self.address:08x}",
            "size": self.size,
            "flags": self.flags,
        }


@dataclass
class ImagePlan:
    path: str
    format: str
    segments: List[ImageSegment]
    entry_point: Optional[int] = None

    @property
    def total_size(self) -> int:
        return sum(segment.size for segment in self.segments)

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "format": self.format,
            "entry_point": self.entry_point,
            "entry_point_hex": None if self.entry_point is None else f"0x{self.entry_point:08x}",
            "total_size": self.total_size,
            "segments": [segment.to_dict() for segment in self.segments],
        }


def load_image_file(path: str, image_format: Optional[str] = None, base_address: Optional[int] = None) -> ImagePlan:
    file_path = Path(path).expanduser().resolve()
    if not file_path.exists():
        raise FileNotFoundError(f"image file not found: {file_path}")

    fmt = _normalize_image_format(file_path, image_format)
    if fmt == "bin":
        return _load_bin_file(file_path, base_address)
    if fmt == "elf":
        return _load_elf_file(file_path)
    raise ValueError(f"unsupported image format: {fmt}")


def _normalize_image_format(path: Path, image_format: Optional[str]) -> str:
    if image_format is not None:
        fmt = image_format.strip().lower()
        if fmt in {"binary", "raw"}:
            return "bin"
        return fmt

    suffix = path.suffix.lower()
    if suffix in {".bin", ".img"}:
        return "bin"
    if suffix in {".elf", ".axf", ".out"}:
        return "elf"
    raise ValueError("image format could not be inferred from file extension")


def _load_bin_file(path: Path, base_address: Optional[int]) -> ImagePlan:
    if base_address is None:
        raise ValueError("base_address is required when loading a binary image")
    data = path.read_bytes()
    return ImagePlan(
        path=str(path),
        format="bin",
        segments=[ImageSegment(address=base_address, data=data)],
        entry_point=base_address,
    )


def _load_elf_file(path: Path) -> ImagePlan:
    blob = path.read_bytes()
    if len(blob) < 0x34 or blob[:4] != ELF_MAGIC:
        raise ValueError("invalid ELF file")

    elf_class = blob[4]
    endian = blob[5]
    if endian != 1:
        raise ValueError("only little-endian ELF images are supported")

    if elf_class == 1:
        return _load_elf32(path, blob)
    if elf_class == 2:
        return _load_elf64(path, blob)
    raise ValueError("unsupported ELF class")


def _load_elf32(path: Path, blob: bytes) -> ImagePlan:
    header = struct.unpack_from("<HHIIIIIHHHHHH", blob, 16)
    entry_point = header[3]
    program_header_offset = header[4]
    program_header_size = header[8]
    program_header_count = header[9]

    segments = []
    for index in range(program_header_count):
        ph_offset = program_header_offset + (index * program_header_size)
        p_type, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_flags, _ = struct.unpack_from(
            "<IIIIIIII", blob, ph_offset
        )
        segment = _build_loadable_segment(blob, p_type, p_offset, p_paddr or p_vaddr, p_filesz, p_memsz, p_flags)
        if segment is not None:
            segments.append(segment)

    if not segments:
        raise ValueError("ELF image does not contain PT_LOAD segments")
    return ImagePlan(path=str(path), format="elf", segments=_merge_segments(segments), entry_point=entry_point)


def _load_elf64(path: Path, blob: bytes) -> ImagePlan:
    header = struct.unpack_from("<HHIQQQIHHHHHH", blob, 16)
    entry_point = header[3]
    program_header_offset = header[4]
    program_header_size = header[8]
    program_header_count = header[9]

    segments = []
    for index in range(program_header_count):
        ph_offset = program_header_offset + (index * program_header_size)
        p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, _ = struct.unpack_from(
            "<IIQQQQQQ", blob, ph_offset
        )
        segment = _build_loadable_segment(blob, p_type, p_offset, p_paddr or p_vaddr, p_filesz, p_memsz, p_flags)
        if segment is not None:
            segments.append(segment)

    if not segments:
        raise ValueError("ELF image does not contain PT_LOAD segments")
    return ImagePlan(path=str(path), format="elf", segments=_merge_segments(segments), entry_point=entry_point)


def _build_loadable_segment(
    blob: bytes,
    p_type: int,
    p_offset: int,
    address: int,
    file_size: int,
    memory_size: int,
    flags: int,
) -> Optional[ImageSegment]:
    if p_type != PT_LOAD or memory_size == 0:
        return None
    segment_bytes = blob[p_offset:p_offset + file_size]
    if len(segment_bytes) != file_size:
        raise ValueError("ELF segment exceeds file size")
    if memory_size > file_size:
        segment_bytes += b"\x00" * (memory_size - file_size)
    return ImageSegment(address=address, data=segment_bytes, flags=flags)


def _merge_segments(segments: List[ImageSegment]) -> List[ImageSegment]:
    if not segments:
        return []

    ordered = sorted(segments, key=lambda segment: segment.address)
    merged = [ordered[0]]
    for segment in ordered[1:]:
        previous = merged[-1]
        if previous.address + previous.size == segment.address and previous.flags == segment.flags:
            merged[-1] = ImageSegment(
                address=previous.address,
                data=previous.data + segment.data,
                flags=previous.flags,
            )
        else:
            merged.append(segment)
    return merged
