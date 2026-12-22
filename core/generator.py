"""Generator stage: insert OpenMP pragmas bottom-up into the original C code."""


def generate(code: str, decisions: list[dict], includes: list[str] | None = None) -> str:
    if not code:
        return code

    lines = code.splitlines()

    # 1. Collect (line_number, pragma) pairs to insert
    insertions: list[tuple[int, str]] = []
    any_parallelized = False

    for d in decisions:
        if not d.get("parallelize") or not d.get("pragma"):
            continue
        any_parallelized = True

        pair = (d["line"], d["pragma"])
        if pair not in insertions:
            insertions.append(pair)

        for atomic_line, atomic_pragma in d.get("atomic_pragmas", []):
            atomic_pair = (atomic_line, atomic_pragma)
            if atomic_pair not in insertions:
                insertions.append(atomic_pair)

    for line_no, pragma in insertions:
        if line_no < 1 or line_no > len(lines):
            raise ValueError(f"Line {line_no} is out of range for pragma {pragma!r}")

    # Check if any stripped #include lines need to be restored
    existing = {line.strip() for line in lines if line.strip().startswith("#include")}
    missing_includes = []
    if includes:
        for inc in includes:
            clean = inc.strip()
            if clean and clean not in existing and clean not in missing_includes:
                missing_includes.append(clean)

    if not any_parallelized and not missing_includes:
        return code

    # 2. Insert pragmas from bottom to top so earlier line numbers don't shift
    insertions.sort(key=lambda item: item[0], reverse=True)
    for line_no, pragma in insertions:
        idx = line_no - 1
        if idx > 0 and lines[idx - 1].strip() == pragma.strip():
            continue
        indent = lines[idx][: len(lines[idx]) - len(lines[idx].lstrip(" \t"))]
        lines.insert(idx, f"{indent}{pragma}")

    # 3. Restore any stripped #include lines at the top
    if missing_includes:
        lines = missing_includes + lines

    # 4. Add #include <omp.h> once (after the last #include) if anything was parallelized
    has_omp = any(line.strip().startswith("#include") and "omp.h" in line for line in lines)
    if any_parallelized and not has_omp:
        last_inc = max(
            (i for i, line in enumerate(lines) if line.strip().startswith("#include")),
            default=-1,
        )
        lines.insert(last_inc + 1, "#include <omp.h>")

    return "\n".join(lines) + ("\n" if code.endswith("\n") else "")
