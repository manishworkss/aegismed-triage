#!/usr/bin/env python3
"""
Project Aid — Deduplication Tool
Detects exact duplicates (SHA-256) and perceptual near-duplicates (rotation/flip-aware dHash)
across dataset images.

Enforces PDF Rule (Page 6):
"No duplicate or similar images. If a reviewer placed your new image next to one already
in the dataset and could not quickly tell them apart, it is too similar and will be rejected."
"""

import argparse
import hashlib
import os
import sys
from typing import Any, Dict, List, Optional, Tuple
from PIL import Image


def compute_sha256(filepath: str) -> str:
    """Computes SHA-256 hash of a file for exact duplicate detection."""
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _dhash_from_image(img: Image.Image, hash_size: int = 8) -> int:
    resized = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(resized.getdata())
    decimal_value = 0
    bit_idx = 0
    for row in range(hash_size):
        row_pixels = pixels[row * (hash_size + 1) : (row + 1) * (hash_size + 1)]
        for col in range(hash_size):
            if row_pixels[col] > row_pixels[col + 1]:
                decimal_value |= 1 << bit_idx
            bit_idx += 1
    return decimal_value


def compute_dhash(filepath: str, hash_size: int = 8) -> Optional[int]:
    """
    Computes difference hash (dHash) of an image.
    Returns a 64-bit integer, or None if the image cannot be opened/decoded.
    """
    try:
        with Image.open(filepath) as img:
            return _dhash_from_image(img, hash_size=hash_size)
    except Exception as e:
        print(f"Warning: Failed to compute dHash for {filepath}: {e}")
        return None


def compute_variant_dhashes(filepath: str, hash_size: int = 8) -> List[int]:
    """Computes dHashes across 90-degree rotations and horizontal flips to catch edited variants."""
    try:
        with Image.open(filepath) as img:
            base = img.convert("L")
            variants = [
                base,
                base.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
                base.transpose(Image.Transpose.ROTATE_90),
                base.transpose(Image.Transpose.ROTATE_180),
                base.transpose(Image.Transpose.ROTATE_270),
            ]
            return [_dhash_from_image(v, hash_size=hash_size) for v in variants]
    except Exception as e:
        print(f"Warning: Failed to compute variant dHashes for {filepath}: {e}")
        return []


def hamming_distance(h1: int, h2: int) -> int:
    """Computes the Hamming distance (number of differing bits) between two 64-bit hashes."""
    return bin(h1 ^ h2).count("1")


def scan_images(dataset_dir: str) -> List[str]:
    """Finds all image files in the dataset directory."""
    valid_exts = {".jpg", ".jpeg", ".png", ".webp"}
    images: List[str] = []
    for root, _, files in os.walk(dataset_dir):
        for fname in files:
            if os.path.splitext(fname)[1].lower() in valid_exts:
                images.append(os.path.join(root, fname))
    return sorted(images)


def check_duplicates(dataset_dir: str, threshold: int = 6) -> Dict[str, Any]:
    """Checks for exact SHA-256 duplicates and orientation-invariant near-duplicates."""
    images = scan_images(dataset_dir)
    print(f"Scanning {len(images)} images in '{dataset_dir}' for exact and near duplicates...")

    sha_map: Dict[str, List[str]] = {}
    sha_by_path: Dict[str, str] = {}
    dhash_variants: Dict[str, List[int]] = {}
    unreadable_files: List[str] = []

    for img_path in images:
        sha = compute_sha256(img_path)
        sha_by_path[img_path] = sha
        sha_map.setdefault(sha, []).append(img_path)

        variants = compute_variant_dhashes(img_path)
        if not variants:
            unreadable_files.append(img_path)
        else:
            dhash_variants[img_path] = variants

    exact_duplicates = [paths for paths in sha_map.values() if len(paths) > 1]

    near_duplicates: List[Tuple[str, str, int]] = []
    img_list = list(dhash_variants.keys())
    for i in range(len(img_list)):
        for j in range(i + 1, len(img_list)):
            p1, p2 = img_list[i], img_list[j]
            if sha_by_path[p1] == sha_by_path[p2]:
                continue
            base_hash = dhash_variants[p1][0]
            min_dist = min(hamming_distance(base_hash, h2) for h2 in dhash_variants[p2])
            if min_dist <= threshold:
                near_duplicates.append((p1, p2, min_dist))

    return {
        "total_images": len(images),
        "exact_duplicates": exact_duplicates,
        "near_duplicates": near_duplicates,
        "unreadable_files": unreadable_files,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Find duplicate and visually similar images in Project Aid dataset.")
    parser.add_argument("--dir", default="datasets", help="Directory containing dataset images")
    parser.add_argument(
        "--threshold",
        type=int,
        default=6,
        help="Hamming distance threshold for near-duplicates (default: 6)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Return non-zero exit code if near-duplicates are also flagged",
    )
    args = parser.parse_args()

    if not os.path.exists(args.dir):
        print(f"Directory {args.dir} does not exist.")
        return 1

    report = check_duplicates(args.dir, threshold=args.threshold)

    print("\n========================================================")
    print("             Deduplication Audit Results                ")
    print("========================================================")
    print(f"Total Images Evaluated: {report['total_images']}")
    print(f"Exact Duplicate Clusters: {len(report['exact_duplicates'])}")
    print(f"Near-Duplicate Pairs Flagged (Hamming <= {args.threshold}): {len(report['near_duplicates'])}")
    if report["unreadable_files"]:
        print(f"Unreadable Images: {len(report['unreadable_files'])}")
    print("--------------------------------------------------------")

    if report["exact_duplicates"]:
        print("\n❌ EXACT DUPLICATES FOUND (Must remove all but one):")
        for cluster in report["exact_duplicates"]:
            print(f"  Cluster: {cluster}")

    if report["near_duplicates"]:
        print("\n⚠️  NEAR-DUPLICATES FLAGGED FOR HUMAN REVIEW:")
        for p1, p2, dist in report["near_duplicates"]:
            print(f"  [Dist: {dist}/64] Pair:")
            print(f"    - {p1}")
            print(f"    - {p2}")
            print("    Action: Verify visual distinctness across body site / presentation per PDF page 6.")
    else:
        print("\n✅ No near-duplicates detected below threshold.")

    print("\n========================================================\n")
    if report["exact_duplicates"] or report["unreadable_files"]:
        return 1
    if args.strict and report["near_duplicates"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
