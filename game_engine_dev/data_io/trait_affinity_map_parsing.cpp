//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include <cstdlib>
#include <cstring>

#include "trait_affinity_map_parsing.h"

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static void trim_part (StringManager& parts, u32 i) {
    parts.trim_head_char(i, ' ');
    parts.trim_head_char(i, '\t');
    parts.trim_head_char(i, '\r');
    parts.trim_head_char(i, '\n');
    parts.trim_tail_char(i, ' ');
    parts.trim_tail_char(i, '\t');
    parts.trim_tail_char(i, '\r');
    parts.trim_tail_char(i, '\n');
}

static u16 parse_u16 (cstr s) {
    if (!s || s[0] == '\0') {
        return 0;
    }
    return static_cast<u16>(std::strtoul(s, nullptr, 10));
}

static bool parse_weight_part (
    cstr raw,
    const CivTraitParser& civ_trait_parser,
    TraitAffinityRowStruct* row,
    bool* saw_all
) {
    if (!raw || !row || !saw_all) {
        return false;
    }
    StringManager tok;
    tok.load_cstr_content(raw);
    trim_part(tok, 0);
    tok.split_string_by_char(0, '(');
    if (tok.get_string_count() < 2u) {
        return false;
    }
    trim_part(tok, 0);
    if (std::strcmp(tok.get_string_content(0), "weight") != 0) {
        return false;
    }
    StringManager inside;
    inside.load_cstr_content(tok.get_string_content(1));
    inside.split_string_by_char(0, ')');
    inside.cull_empty_strings();
    if (inside.get_string_count() == 0) {
        return false;
    }
    trim_part(inside, 0);
    StringManager args;
    args.load_cstr_content(inside.get_string_content(0));
    args.split_string_by_char(0, ',');
    for (u32 i = 0; i < args.get_string_count(); ++i) {
        trim_part(args, i);
    }
    args.cull_empty_strings();
    if (args.get_string_count() < 2u) {
        return false;
    }
    cstr key = args.get_string_content(0);
    const u16 w = parse_u16(args.get_string_content(1));
    if (std::strcmp(key, "All") == 0) {
        row->m_base = w;
        *saw_all = true;
        return true;
    }
    if (std::strcmp(key, "Lucky") == 0) {
        row->m_lucky = w;
        return true;
    }
    const u16 trait_idx = civ_trait_parser.name_to_idx(key);
    if (trait_idx == U16_KEY_NULL) {
        return false;
    }
    if (row->m_trait_n >= TRAIT_AFFINITY_ROW_TRAIT_MAX) {
        return false;
    }
    row->m_traits[row->m_trait_n] = trait_idx;
    row->m_trait_w[row->m_trait_n] = w;
    ++row->m_trait_n;
    return true;
}

static bool parse_row_body (
    StringManager& parts,
    const CivTraitParser& civ_trait_parser,
    TraitAffinityRowStruct* out_row
) {
    const u32 part_n = parts.get_string_count();
    for (u32 i = 0; i < part_n; ++i) {
        trim_part(parts, i);
    }
    parts.cull_empty_strings();
    if (parts.get_string_count() < 3u) {
        return false;
    }
    cstr token = parts.get_string_content(0);
    if (!token || token[0] == '\0') {
        return false;
    }
    TraitAffinityRowStruct row = {};
    bool saw_all = false;
    const u32 n = parts.get_string_count();
    for (u32 i = 1; i < n; ++i) {
        if (!parse_weight_part(parts.get_string_content(i), civ_trait_parser, &row, &saw_all)) {
            return false;
        }
    }
    if (!saw_all || row.m_trait_n == 0) {
        return false;
    }
    *out_row = row;
    return true;
}

static bool parse_row (
    const StringManager& items,
    u32 line,
    const CivTraitParser& civ_trait_parser,
    TraitAffinityRowStruct* out_row,
    u32* out_char_n
) {
    StringManager parts;
    parts.load_cstr_content(items.get_string_content(line));
    parts.split_string_by_char(0, ':');
    if (!parse_row_body(parts, civ_trait_parser, out_row)) {
        return false;
    }
    *out_char_n = (u32)std::strlen(parts.get_string_content(0));
    return true;
}

static bool fill_row_and_token (
    const StringManager& items,
    u32 line,
    const CivTraitParser& civ_trait_parser,
    TraitAffinityRowStruct* out_row,
    StringManager& token_out
) {
    token_out.load_cstr_content(items.get_string_content(line));
    token_out.split_string_by_char(0, ':');
    if (!parse_row_body(token_out, civ_trait_parser, out_row)) {
        return false;
    }
    return true;
}

//================================================================================================================================
//=> - TraitAffinityMapParsing -
//================================================================================================================================

bool TraitAffinityMapParsing::load_cfg (
    TraitAffinityMap& out,
    const StringManager& items,
    const CivTraitParser& civ_trait_parser
) {
    const u32 line_n = items.get_string_count();
    if (line_n == 0) {
        return false;
    }
    u16 row_n = 0;
    u32 char_n = 0;
    for (u32 line = 0; line < line_n; ++line) {
        TraitAffinityRowStruct row = {};
        u32 token_n = 0;
        if (!parse_row(items, line, civ_trait_parser, &row, &token_n)) {
            continue;
        }
        char_n += token_n;
        ++row_n;
    }
    if (row_n == 0) {
        return false;
    }
    TraitAffinityRowStruct* rows = new TraitAffinityRowStruct[row_n];
    StaticStringPool pool(row_n, char_n);
    StringManager token_parts;
    u16 row_i = 0;
    for (u32 line = 0; line < line_n; ++line) {
        TraitAffinityRowStruct row = {};
        if (!fill_row_and_token(items, line, civ_trait_parser, &row, token_parts)) {
            continue;
        }
        rows[row_i] = row;
        u16 k = 0;
        if (!pool.add(token_parts.get_string_content(0), &k) || k != row_i) {
            delete[] rows;
            return false;
        }
        ++row_i;
    }
    out.set_rows(rows, row_n, pool);
    return true;
}

//================================================================================================================================
//=> - End -
//================================================================================================================================
