def merge_program_lists(winget_programs: list[dict], registry_programs: list[dict]) -> list[dict]:
    merged = []
    winget_names = {}

    for prog in winget_programs:
        winget_names[prog["name"].lower()] = len(merged)
        merged.append(prog)

    for reg_prog in registry_programs:
        reg_name = reg_prog["name"].lower()

        matched_idx = None
        for wname, idx in winget_names.items():
            if reg_name == wname or reg_name in wname or wname in reg_name:
                matched_idx = idx
                break

        if matched_idx is not None:
            merged[matched_idx]["registry_info"] = reg_prog["registry_info"]
        else:
            merged.append(reg_prog)

    merged.sort(key=lambda p: p["name"].lower())
    return merged
